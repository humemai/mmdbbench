import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.sparsevector.DimCursor;
import com.arcadedb.index.sparsevector.LSMSparseVectorIndex;
import com.arcadedb.index.sparsevector.PaginatedSegmentDimCursor;
import com.arcadedb.index.sparsevector.PaginatedSegmentReader;
import com.arcadedb.index.sparsevector.PaginatedSparseVectorEngine;
import com.arcadedb.index.sparsevector.RidScore;

import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

/**
 * LSM_SPARSE_VECTOR top-10 on the BigANN sparse track's 100k SPLADE vectors (base_small.csr, the first 1,000 queries of
 * queries.dev.csr), indexed with dimensions 30109 and the default quantization in 500-document commits, then compact().
 * Six ways of answering the same 1,000 queries, interleaved round by round (round 0 is a warm-up and is dropped):
 *
 *   topK default    LSMSparseVectorIndex.topK(q, w, 10, null), sparseVectorScoringMaxPartitions 0 (adaptive split)
 *   topK serial     the same call with sparseVectorScoringMaxPartitions 1 (one thread, no split)
 *   cursor TAAT     the same top-10 term-at-a-time over the index's own posting cursors (DimCursor over each compacted
 *                   segment, every posting decoded), accumulated by RID position; like topK at its default
 *                   rescoreOversample 2, it keeps the best 20 by the stored weights and returns the best 10 of those by
 *                   the exact dot product computed from each record's own weights; one thread. The segment readers are read from the engine's private `segments` field (the only
 *                   reflection here); after compact() the memtable is empty, which the program checks.
 *   window MaxScore the same top-10 from a sketch of a window-based MaxScore over the same cursors (see the comment at
 *                   its definition), keeping 2k candidates and rescoring them like topK
 *   countDim walk   CONTROL: PaginatedSparseVectorEngine.countDim(d) for every dim of the query, which walks every
 *                   posting of each dim through the same merged cursor; no scoring, no top-K
 *   array TAAT      CONTROL: an exact term-at-a-time accumulator over the same postings held in plain Java arrays
 *                   (float[100000] by document ordinal, then a 10-slot selection), one thread
 *
 * Prints p50, p99, and mean per way (median over the timed rounds), recall@10 against the track's ground truth, and,
 * from the last round, the mean latency of topK serial, cursor TAAT, and window MaxScore by query width (number of query
 * dims, with the summed document frequency of those dims as "postings").
 *
 *   java -XX:FlightRecorderOptions:stackdepth=64 SparseScorerCost <base_small.csr> <queries.dev.csr> <base_small.dev.gt> \
 *        <dbPath> <rounds> [jfrFile]
 * With jfrFile, three more passes of "topK serial" run under a JFR recording (profile settings, 1 ms sampling) that
 * covers those passes only.
 */
public class SparseScorerCost {
  static final int K = 10, NQ = 1000, N = 100_000;

  static long[] indptr(FileChannel ch, long nrow, int n) throws IOException {
    final ByteBuffer ip = ByteBuffer.allocate((int) (8 * (nrow + 1))).order(ByteOrder.LITTLE_ENDIAN);
    ch.read(ip, 24);
    final long[] p = new long[n + 1];
    for (int i = 0; i <= n; i++) p[i] = ip.getLong(8 * i);
    return p;
  }

  /** Rows [0, limit) of a CSR file: int64 nrow, ncol, nnz; int64 indptr[nrow + 1]; int32 indices[nnz]; float32 data[nnz]. */
  static Object[] csr(String path, int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(Path.of(path))) {
      final ByteBuffer h = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0);
      h.flip();
      final long nrow = h.getLong(), ncol = h.getLong(), nnz = h.getLong();
      final int n = (int) Math.min(limit, nrow);
      final long[] p = indptr(ch, nrow, n);
      final int used = (int) p[n];
      final ByteBuffer ib = ByteBuffer.allocate(4 * used).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ib, 24 + 8 * (nrow + 1));
      ib.flip();
      final ByteBuffer vb = ByteBuffer.allocate(4 * used).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(vb, 24 + 8 * (nrow + 1) + 4 * nnz);
      vb.flip();
      final int[][] idx = new int[n][];
      final float[][] val = new float[n][];
      for (int r = 0; r < n; r++) {
        final int len = (int) (p[r + 1] - p[r]);
        idx[r] = new int[len];
        val[r] = new float[len];
        ib.asIntBuffer().position((int) p[r]).get(idx[r]);
        vb.asFloatBuffer().position((int) p[r]).get(val[r]);
      }
      return new Object[] { idx, val, (int) ncol };
    }
  }

  interface Way { Object run(int q) throws Exception; }

  /** The best K of the candidate RID positions (single bucket) by the exact dot product from each record's own weights. */
  static int[] rescore(Database db, int bucket, int[] positions, int[] qd, float[] qw) {
    final Map<Integer, Float> qmap = new HashMap<>();
    for (int t = 0; t < qd.length; t++) qmap.merge(qd[t], qw[t], Float::sum);
    final double[] ex = new double[positions.length];
    final int[] ids = new int[positions.length];
    int m = 0;
    for (int p : positions) {
      if (p < 0) continue;
      final Document d = (Document) db.lookupByRID(new RID(bucket, p), true);
      final int[] tk = ints(d.get("tokens"));
      final float[] wt = floats(d.get("weights"));
      double e = 0;
      for (int u = 0; u < tk.length; u++) { final Float w = qmap.get(tk[u]); if (w != null) e += w * wt[u]; }
      ex[m] = e; ids[m++] = ((Number) d.get("id")).intValue();
    }
    final Integer[] o = new Integer[m];
    for (int u = 0; u < m; u++) o[u] = u;
    Arrays.sort(o, (x1, x2) -> Double.compare(ex[x2], ex[x1]));
    final int[] out = new int[Math.min(K, m)];
    for (int u = 0; u < out.length; u++) out[u] = ids[o[u]];
    return out;
  }

  static int[] ints(Object o) {
    if (o instanceof int[] a) return a;
    final List<?> l = (List<?>) o;
    final int[] a = new int[l.size()];
    for (int i = 0; i < a.length; i++) a[i] = ((Number) l.get(i)).intValue();
    return a;
  }

  static float[] floats(Object o) {
    if (o instanceof float[] a) return a;
    final List<?> l = (List<?>) o;
    final float[] a = new float[l.size()];
    for (int i = 0; i < a.length; i++) a[i] = ((Number) l.get(i)).floatValue();
    return a;
  }

  public static void main(String[] a) throws Exception {
    final Object[] b = csr(a[0], N), qs = csr(a[1], NQ);
    final int[][] bi = (int[][]) b[0], qi = (int[][]) qs[0];
    final float[][] bv = (float[][]) b[1], qv = (float[][]) qs[1];
    final int ncol = (int) b[2], rounds = Integer.parseInt(a[4]);
    final ByteBuffer g = ByteBuffer.wrap(Files.readAllBytes(Path.of(a[2]))).order(ByteOrder.LITTLE_ENDIAN);
    final int gq = g.getInt(), gk = g.getInt();
    final int[][] truth = new int[gq][gk];
    for (int q = 0; q < gq; q++) for (int j = 0; j < gk; j++) truth[q][j] = g.getInt();

    // the control's postings: per dim, document ordinals and weights
    final int[] df = new int[ncol];
    for (int[] r : bi) for (int d : r) df[d]++;
    final int[][] pd = new int[ncol][];
    final float[][] pw = new float[ncol][];
    for (int d = 0; d < ncol; d++) { pd[d] = new int[df[d]]; pw[d] = new float[df[d]]; }
    final int[] fill = new int[ncol];
    for (int r = 0; r < N; r++) for (int j = 0; j < bi[r].length; j++) { final int d = bi[r][j]; pd[d][fill[d]] = r; pw[d][fill[d]++] = bv[r][j]; }
    final float[] acc = new float[N];

    try (DatabaseFactory f = new DatabaseFactory(a[3])) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
          + System.getProperty("java.version") + ", " + Runtime.getRuntime().availableProcessors() + " cpus");
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA {\"dimensions\": 30109}");
      db.begin();
      for (int i = 0; i < N; i++) {
        db.newDocument("Doc").set("id", (long) i, "tokens", bi[i], "weights", bv[i]).save();
        if (i % 500 == 499) { db.commit(); db.begin(); }
      }
      db.commit();
      LSMSparseVectorIndex idx = null;
      for (Index i : db.getSchema().getIndexes()) if (i instanceof LSMSparseVectorIndex s) { s.compact(); idx = s; }
      final LSMSparseVectorIndex sparse = idx;
      System.out.println("index stats " + sparse.getStats());

      if (sparse.getStats().get("memtablePostings") != 0L) throw new IllegalStateException("memtable not empty after compact()");
      final java.lang.reflect.Field segF = PaginatedSparseVectorEngine.class.getDeclaredField("segments");
      segF.setAccessible(true);
      @SuppressWarnings("unchecked")
      final AtomicReference<PaginatedSegmentReader[]> segs = (AtomicReference<PaginatedSegmentReader[]>) segF.get(sparse.getEngine());
      int mp = 0;
      for (var it = db.iterateType("Doc", false); it.hasNext(); ) mp = Math.max(mp, (int) it.next().getIdentity().getPosition());
      final int[] posToId = new int[mp + 1];
      for (var it = db.iterateType("Doc", false); it.hasNext(); ) {
        final var d = it.next().asDocument();
        posToId[(int) d.getIdentity().getPosition()] = ((Number) d.get("id")).intValue();
      }
      final int[] maxPos = { mp };
      final float[] pacc = new float[maxPos[0] + 1];
      final boolean[] seen = new boolean[maxPos[0] + 1];
      final int[] touched = new int[maxPos[0] + 1];

      final Map<String, Way> ways = new LinkedHashMap<>();
      ways.put("topK default", q -> sparse.topK(qi[q], qv[q], K, null));
      ways.put("topK serial", q -> sparse.topK(qi[q], qv[q], K, null));
      ways.put("cursor TAAT", q -> {
        int nt = 0, bucket = -1;
        for (int t = 0; t < qi[q].length; t++) {
          final List<PaginatedSegmentDimCursor> src = new ArrayList<>();
          for (PaginatedSegmentReader r : segs.get()) { final PaginatedSegmentDimCursor c = r.openCursor(qi[q][t]); if (c != null) src.add(c); }
          if (src.isEmpty()) continue;
          final float x = qv[q][t];
          try (DimCursor c = new DimCursor(qi[q][t], src)) {
            c.start();
            while (!c.isExhausted()) {
              if (!c.isTombstone()) {
                final int p = (int) c.currentPosition();
                bucket = c.currentBucketId();
                if (!seen[p]) { seen[p] = true; touched[nt++] = p; }
                pacc[p] += x * c.currentWeight();
              }
              c.advance();
            }
          }
        }
        // keep 2k by the stored (quantized) scores, as topK does at its default rescoreOversample 2, then rescore
        final int keep = 2 * K;
        final float[] bs = new float[keep]; final int[] bd = new int[keep];
        Arrays.fill(bs, -1f); Arrays.fill(bd, -1);
        for (int i = 0; i < nt; i++) {
          final int p = touched[i]; final float sc = pacc[p];
          pacc[p] = 0f; seen[p] = false;
          if (sc <= bs[keep - 1]) continue;
          int j = keep - 1;
          while (j > 0 && bs[j - 1] < sc) { bs[j] = bs[j - 1]; bd[j] = bd[j - 1]; j--; }
          bs[j] = sc; bd[j] = p;
        }
        return rescore(db, bucket, bd, qi[q], qv[q]);
      });
      // Window MaxScore: a sketch of a window-based scorer on the same cursors (the shape of Lucene's MaxScoreBulkScorer).
      // Terms in ascending sigma = query weight x the dim's maximum weight; the non-essential prefix is the longest whose
      // summed sigma stays at or below the current threshold (the 2k-th best score). Per window of 65,536 RID positions,
      // the essential terms' postings are added term-at-a-time into a window array, with no per-posting heap; then each
      // window document, in position order, that can still beat the threshold probes the non-essential terms from the
      // largest sigma down (seekTo) and stops as soon as it cannot. The split is recomputed after each window. Exact on
      // the stored weights; it keeps 2k candidates and rescores them like topK. Single bucket only.
      final int WIN = 65536;
      final float[] wsc = new float[WIN];
      final long[] wbits = new long[WIN / 64];
      ways.put("window MaxScore", q -> {
        final int keep = 2 * K;
        final List<DimCursor> opened = new ArrayList<>();
        try {
          final List<DimCursor> tc = new ArrayList<>();
          final List<Float> tw = new ArrayList<>(), sg = new ArrayList<>();
          for (int t = 0; t < qi[q].length; t++) {
            final List<PaginatedSegmentDimCursor> src = new ArrayList<>();
            for (PaginatedSegmentReader r : segs.get()) { final PaginatedSegmentDimCursor c = r.openCursor(qi[q][t]); if (c != null) src.add(c); }
            if (src.isEmpty()) continue;
            final DimCursor c = new DimCursor(qi[q][t], src);
            opened.add(c);
            c.start();
            tc.add(c); tw.add(qv[q][t]); sg.add(qv[q][t] * c.upperBoundRemaining());
          }
          final int n = tc.size();
          final Integer[] ord = new Integer[n];
          for (int i = 0; i < n; i++) ord[i] = i;
          Arrays.sort(ord, (x, y) -> Float.compare(sg.get(x), sg.get(y)));
          final DimCursor[] c = new DimCursor[n]; final float[] w = new float[n]; final float[] pre = new float[n + 1];
          for (int i = 0; i < n; i++) { c[i] = tc.get(ord[i]); w[i] = tw.get(ord[i]); pre[i + 1] = pre[i] + sg.get(ord[i]); }
          final float[] hs = new float[keep]; final int[] hp = new int[keep];
          int hn = 0, split = 0, bucket = -1;
          float thr = Float.NEGATIVE_INFINITY;
          while (true) {
            while (split < n && pre[split + 1] <= thr) split++;
            if (split >= n) break;
            long w0 = Long.MAX_VALUE;
            for (int i = split; i < n; i++)
              if (!c[i].isExhausted()) { w0 = Math.min(w0, c[i].currentPosition()); bucket = c[i].currentBucketId(); }
            if (w0 == Long.MAX_VALUE) break;
            final long w1 = w0 + WIN;
            for (int i = split; i < n; i++) {
              final DimCursor ci = c[i];
              while (!ci.isExhausted() && ci.currentPosition() < w1) {
                if (!ci.isTombstone()) {
                  final int o = (int) (ci.currentPosition() - w0);
                  wsc[o] += w[i] * ci.currentWeight();
                  wbits[o >>> 6] |= 1L << o;
                }
                ci.advance();
              }
            }
            for (int wb = 0; wb < wbits.length; wb++) {
              long bits = wbits[wb];
              if (bits == 0) continue;
              wbits[wb] = 0;
              while (bits != 0) {
                final int o = (wb << 6) + Long.numberOfTrailingZeros(bits);
                bits &= bits - 1;
                float sc = wsc[o];
                wsc[o] = 0f;
                if (sc + pre[split] <= thr) continue;
                final long pos = w0 + o;
                boolean alive = true;
                for (int i = split - 1; i >= 0; i--) {
                  if (sc + pre[i + 1] <= thr) { alive = false; break; }
                  final DimCursor ci = c[i];
                  if (ci.isExhausted()) continue;
                  if (ci.currentPosition() < pos) ci.seekTo(bucket, pos);
                  if (!ci.isExhausted() && ci.currentPosition() == pos && !ci.isTombstone()) sc += w[i] * ci.currentWeight();
                }
                if (!alive || sc <= thr) continue;
                int j;
                if (hn < keep) {
                  j = hn++;
                  while (j > 0 && hs[(j - 1) / 2] > sc) { hs[j] = hs[(j - 1) / 2]; hp[j] = hp[(j - 1) / 2]; j = (j - 1) / 2; }
                } else {
                  j = 0;
                  while (true) {
                    int l = 2 * j + 1;
                    if (l >= keep) break;
                    if (l + 1 < keep && hs[l + 1] < hs[l]) l++;
                    if (hs[l] >= sc) break;
                    hs[j] = hs[l]; hp[j] = hp[l]; j = l;
                  }
                }
                hs[j] = sc; hp[j] = (int) pos;
                if (hn == keep) thr = hs[0];
              }
            }
          }
          return rescore(db, bucket, Arrays.copyOf(hp, hn), qi[q], qv[q]);
        } finally {
          for (DimCursor c : opened) c.close();
        }
      });
      ways.put("countDim walk", q -> { long n = 0; for (int d : qi[q]) n += sparse.getEngine().countDim(d); return n; });
      ways.put("array TAAT", q -> {
        Arrays.fill(acc, 0f);
        for (int t = 0; t < qi[q].length; t++) {
          final int[] ds = pd[qi[q][t]]; final float[] ws = pw[qi[q][t]]; final float x = qv[q][t];
          for (int i = 0; i < ds.length; i++) acc[ds[i]] += x * ws[i];
        }
        final float[] bs = new float[K]; final int[] bd = new int[K];
        Arrays.fill(bs, -1f);
        for (int i = 0; i < N; i++) {
          final float s = acc[i];
          if (s <= bs[K - 1]) continue;
          int j = K - 1;
          while (j > 0 && bs[j - 1] < s) { bs[j] = bs[j - 1]; bd[j] = bd[j - 1]; j--; }
          bs[j] = s; bd[j] = i;
        }
        return bd;
      });

      double rTop = 0, rArr = 0, rCur = 0, rWin = 0;
      int sameCur = 0, sameWin = 0;
      for (int q = 0; q < NQ; q++) {
        final Set<Integer> want = new HashSet<>();
        for (int v : truth[q]) want.add(v);
        for (RidScore r : sparse.topK(qi[q], qv[q], K, null))
          if (want.contains(((Number) r.rid().asDocument().get("id")).intValue())) rTop += 1.0 / K;
        for (int d : (int[]) ways.get("array TAAT").run(q)) if (want.contains(d)) rArr += 1.0 / K;
        final List<Integer> top = new ArrayList<>();
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(1);
        for (RidScore r : sparse.topK(qi[q], qv[q], K, null)) top.add(((Number) r.rid().asDocument().get("id")).intValue());
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(0);
        final int[] cur = (int[]) ways.get("cursor TAAT").run(q), win = (int[]) ways.get("window MaxScore").run(q);
        for (int d : cur) if (want.contains(d)) rCur += 1.0 / K;
        for (int d : win) if (want.contains(d)) rWin += 1.0 / K;
        if (Arrays.equals(top.stream().mapToInt(x -> x).toArray(), cur)) sameCur++;
        if (Arrays.equals(top.stream().mapToInt(x -> x).toArray(), win)) sameWin++;
      }
      System.out.printf("recall@10: topK %.4f, cursor TAAT %.4f, window MaxScore %.4f, array TAAT %.4f%n", rTop / NQ, rCur / NQ, rWin / NQ,
          rArr / NQ);
      System.out.printf("same ids in the same order as topK serial: cursor TAAT %d of %d queries, window MaxScore %d of %d%n", sameCur, NQ,
          sameWin, NQ);

      final Map<String, double[][]> t = new LinkedHashMap<>();
      for (String w : ways.keySet()) t.put(w, new double[rounds][NQ]);
      for (int r = 0; r < rounds; r++)
        for (Map.Entry<String, Way> e : ways.entrySet()) {
          GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(e.getKey().equals("topK serial") ? 1 : 0);
          for (int q = 0; q < NQ; q++) {
            final long s = System.nanoTime();
            e.getValue().run(q);
            t.get(e.getKey())[r][q] = (System.nanoTime() - s) / 1e6;
          }
        }
      GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(0);

      System.out.printf("%-14s %9s %9s %9s   (ms, median of %d rounds after a warm-up round)%n", "way", "p50", "p99", "mean", rounds - 1);
      for (Map.Entry<String, double[][]> e : t.entrySet()) {
        final double[] p50 = new double[rounds - 1], p99 = new double[rounds - 1], mean = new double[rounds - 1];
        for (int r = 1; r < rounds; r++) {
          final double[] s = e.getValue()[r].clone();
          Arrays.sort(s);
          p50[r - 1] = s[NQ / 2]; p99[r - 1] = s[NQ * 99 / 100]; mean[r - 1] = Arrays.stream(s).average().orElse(0);
        }
        Arrays.sort(p50); Arrays.sort(p99); Arrays.sort(mean);
        System.out.printf("%-14s %9.3f %9.3f %9.3f%n", e.getKey(), p50[p50.length / 2], p99[p99.length / 2], mean[mean.length / 2]);
      }

      // last round, by query width: the serial scorer against the term-at-a-time pass and the window sketch, same cursors
      final double[] ser = t.get("topK serial")[rounds - 1], taat = t.get("cursor TAAT")[rounds - 1],
          win = t.get("window MaxScore")[rounds - 1];
      final Integer[] order = new Integer[NQ];
      for (int q = 0; q < NQ; q++) order[q] = q;
      Arrays.sort(order, Comparator.comparingInt(q -> qi[q].length));
      System.out.printf("%-22s %6s %10s %10s %10s %10s   (mean ms per query, last round)%n", "queries by width", "dims", "postings",
          "serial", "TAAT", "window");
      final int[][] bands = { { 0, 250 }, { 250, 500 }, { 500, 750 }, { 750, 990 }, { 990, 1000 } };
      final String[] names = { "narrowest quarter", "second quarter", "third quarter", "widest quarter less 1%", "widest 1%" };
      for (int k = 0; k < bands.length; k++) {
        double dims = 0, mass = 0, s1 = 0, s2 = 0, s3 = 0;
        final int n = bands[k][1] - bands[k][0];
        for (int i = bands[k][0]; i < bands[k][1]; i++) {
          final int q = order[i];
          dims += qi[q].length; s1 += ser[q]; s2 += taat[q]; s3 += win[q];
          for (int d : qi[q]) mass += df[d];
        }
        System.out.printf("%-22s %6.1f %10.0f %10.3f %10.3f %10.3f%n", names[k], dims / n, mass / n, s1 / n, s2 / n, s3 / n);
      }
      if (a.length > 5) {
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(1);
        final jdk.jfr.Recording rec = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
        rec.enable("jdk.ExecutionSample").withPeriod(java.time.Duration.ofMillis(1));
        rec.start();
        for (int r = 0; r < 3; r++) for (int q = 0; q < NQ; q++) sparse.topK(qi[q], qv[q], K, null);
        rec.stop();
        rec.dump(Path.of(a[5]));
        rec.close();
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(0);
        System.out.println("JFR of 3 passes of topK serial: " + a[5]);
      }
      db.drop();
    }
  }
}
