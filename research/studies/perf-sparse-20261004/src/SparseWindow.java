import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.sparsevector.LSMSparseVectorIndex;
import com.arcadedb.index.sparsevector.BmwScorer;
import com.arcadedb.index.sparsevector.DimCursor;
import com.arcadedb.index.sparsevector.PaginatedDimMetadata;
import com.arcadedb.index.sparsevector.PaginatedSegmentDimCursor;
import com.arcadedb.index.sparsevector.PaginatedSegmentReader;
import com.arcadedb.index.sparsevector.PaginatedSparseVectorEngine;
import com.arcadedb.index.sparsevector.RidScore;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.serializer.json.JSONObject;

import java.io.*;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

/**
 * SparseHunt plus one op, wmax: a window-based MaxScore prototype on the engine's own cursors.
 * Where does a sparse top-10 spend its time on the l3s tiny tier (BigANN base_small, 100k SPLADE documents, the first
 * 1,000 dev queries)? The index is built the way our lane builds it (LSM_SPARSE_VECTOR, dimensions 30109, engine
 * default quantization unless SPARSE_META says otherwise, 500-document commits, a blocking compact()).
 *
 * Ops, interleaved round by round in one JVM (round 0 is a warm-up and is dropped):
 *   idx       LSMSparseVectorIndex.topK(q, w, 10, null), the engine's adaptive split (maxPartitions 0)
 *   serial    the same call with arcadedb.sparseVectorScoringMaxPartitions = 1 (read per query, set per round)
 *   lane      SELECT expand(vector.sparseNeighbors(?, ?, ?, ?)) serialized exactly as the Python bindings'
 *             RowBatcher.nextJsonBatch does it (a JSONObject per row over every property), as our lane calls it
 *   rid       the same SQL, reading only @rid of each row (what every comparator returns: ids)
 *   fixed     topK with a 1-term query on a dim of document frequency 1..20: the per-query fixed cost
 *   bmw       BmwScorer.topK on DimCursors this program opens over the compacted segments: the engine's serial scorer
 *             with no pool, no rescoring, and no index wrapper
 *   walk      CONTROL on the engine's storage: every posting of every query dim decoded through the same DimCursors
 *             (start, advance, isTombstone, currentWeight, currentPosition) and folded into one scalar; no accumulator
 *   taatcur   term-at-a-time over the same DimCursors: every posting decoded, accumulated by RID position, 10-slot
 *             selection (an alternative traversal on the engine's own storage; no rescoring)
 *   count     CONTROL through public API only: PaginatedSparseVectorEngine.countDim(d) summed over the query's dims, which
 *             walks every posting of each dim through the engine's merged cursor (isTombstone per posting)
 *   taatpos   CONTROL: the taat accumulator indexed by the records' real RID positions instead of dense ordinals
 *   taat      CONTROL, not the engine: an exhaustive exact term-at-a-time accumulator over the same postings held in
 *             plain Java arrays (float[100000] accumulator, then a 10-slot selection), single thread
 *
 *   java SparseHunt <dbPath> <dataDir> <nDocs> <rounds> <ops,...> [jfrOp [jfrRounds]]
 *
 * Per round and op it prints p50/p99/mean, the GC count and time, the split count (engine.partitionedQueryCount()),
 * and the delta of this container's memory.pressure "some total". Per query it writes q, latency of every timed
 * round, and whether the query was split, to /out/<tag>-<op>.tsv when OUT_TAG is set.
 */
public class SparseWindow {
  static final int K = 10, NQ = 1000;

  record Csr(long[] indptr, int[] idx, float[] val, int ncol) {
    int[] rowIdx(int r) { return Arrays.copyOfRange(idx, (int) indptr[r], (int) indptr[r + 1]); }
    float[] rowVal(int r) { return Arrays.copyOfRange(val, (int) indptr[r], (int) indptr[r + 1]); }
    int rows() { return indptr.length - 1; }
  }

  static Csr read(String path, int limit) throws IOException {
    try (FileChannel ch = FileChannel.open(Path.of(path))) {
      ByteBuffer h = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0); h.flip();
      long nrow = h.getLong(), ncol = h.getLong(), nnz = h.getLong();
      int n = (int) Math.min(limit, nrow);
      ByteBuffer ip = ByteBuffer.allocate((int) (8 * (nrow + 1))).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ip, 24); ip.flip();
      long[] indptr = new long[n + 1];
      for (int i = 0; i <= n; i++) indptr[i] = ip.getLong(8 * i);
      long idxBase = 24 + 8 * (nrow + 1), datBase = idxBase + 4 * nnz, used = indptr[n];
      ByteBuffer ib = ByteBuffer.allocate((int) (4 * used)).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(ib, idxBase); ib.flip();
      ByteBuffer db = ByteBuffer.allocate((int) (4 * used)).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(db, datBase); db.flip();
      int[] idx = new int[(int) used]; float[] val = new float[(int) used];
      ib.asIntBuffer().get(idx); db.asFloatBuffer().get(val);
      return new Csr(indptr, idx, val, (int) ncol);
    }
  }

  static int[][] gt(String path) throws IOException {
    ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Path.of(path))).order(ByteOrder.LITTLE_ENDIAN);
    int nq = b.getInt(), k = b.getInt();
    int[][] out = new int[nq][k];
    for (int q = 0; q < nq; q++) for (int j = 0; j < k; j++) out[q][j] = b.getInt();
    return out;
  }

  /** The control: postings by dim in plain arrays, scored exhaustively into a dense accumulator. */
  static final class Taat {
    final int[][] docs; final float[][] w; final float[] acc; final int n;
    Taat(Csr base) {
      n = base.rows();
      int[] df = new int[base.ncol()];
      for (int i : base.idx()) df[i]++;
      docs = new int[base.ncol()][]; w = new float[base.ncol()][];
      for (int d = 0; d < df.length; d++) { docs[d] = new int[df[d]]; w[d] = new float[df[d]]; }
      int[] fill = new int[base.ncol()];
      for (int r = 0; r < n; r++)
        for (long p = base.indptr()[r]; p < base.indptr()[r + 1]; p++) {
          int d = base.idx()[(int) p];
          docs[d][fill[d]] = r; w[d][fill[d]++] = base.val()[(int) p];
        }
      acc = new float[n];
    }
    int[] topK(int[] qd, float[] qw, int k) {
      Arrays.fill(acc, 0f);
      for (int t = 0; t < qd.length; t++) {
        final int[] ds = docs[qd[t]]; final float[] ws = w[qd[t]]; final float x = qw[t];
        for (int i = 0; i < ds.length; i++) acc[ds[i]] += x * ws[i];
      }
      // 10-slot selection: keep the k best (score desc), insertion into a tiny sorted array
      final float[] bs = new float[k]; final int[] bd = new int[k]; Arrays.fill(bs, -1f); Arrays.fill(bd, -1);
      for (int i = 0; i < n; i++) {
        final float s = acc[i];
        if (s <= bs[k - 1]) continue;
        int j = k - 1;
        while (j > 0 && bs[j - 1] < s) { bs[j] = bs[j - 1]; bd[j] = bd[j - 1]; j--; }
        bs[j] = s; bd[j] = i;
      }
      return bd;
    }
  }

  interface Op { Object run(int q) throws Exception; }

  static long memSomeTotal() {
    try {
      for (String l : Files.readAllLines(Path.of("/sys/fs/cgroup/memory.pressure")))
        if (l.startsWith("some")) return Long.parseLong(l.substring(l.indexOf("total=") + 6).trim());
    } catch (Exception e) { }
    return -1;
  }

  static long pswpin() {
    try {
      for (String l : Files.readAllLines(Path.of("/proc/vmstat")))
        if (l.startsWith("pswpin ")) return Long.parseLong(l.substring(7).trim());
    } catch (Exception e) { }
    return -1;
  }

  static long[] gc() {
    long c = 0, t = 0;
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) { c += Math.max(0, b.getCollectionCount()); t += Math.max(0, b.getCollectionTime()); }
    return new long[] { c, t };
  }

  static double pct(double[] sorted, double p) { return sorted[Math.min(sorted.length - 1, (int) (sorted.length * p))]; }

  public static void main(String[] a) throws Exception {
    final String dbPath = a[0], data = a[1];
    final int nDocs = Integer.parseInt(a[2]), rounds = Integer.parseInt(a[3]);
    final List<String> opNames = List.of(a[4].split(","));
    final String jfrOp = a.length > 5 ? a[5] : null;
    final int jfrRounds = a.length > 6 ? Integer.parseInt(a[6]) : 3;
    final String tag = System.getenv().getOrDefault("OUT_TAG", "");
    final Csr base = read(data + "/base_small.csr", nDocs), qs = read(data + "/queries.dev.csr", NQ);
    final int[][] truth = gt(data + "/base_small.dev.gt");

    // document frequency per dim, for the fixed-cost probe and the per-query posting mass
    final int[] df = new int[base.ncol()];
    for (int i : base.idx()) df[i]++;
    int rare = -1;
    for (int d = 0; d < df.length; d++) if (df[d] >= 1 && df[d] <= 20) { rare = d; break; }
    final int[] rareDim = { rare };
    final float[] rareW = { 1.0f };

    try (DatabaseFactory f = new DatabaseFactory(dbPath)) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
          + " java " + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors()
          + " maxPartitions " + GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.getValueAsInteger()
          + " poolThreads " + GlobalConfiguration.SPARSE_VECTOR_SCORING_POOL_THREADS.getValueAsInteger()
          + " minPostings " + GlobalConfiguration.SPARSE_VECTOR_SCORING_MIN_POSTINGS_FOR_PARTITIONING.getValueAsLong()
          + " profile " + GlobalConfiguration.PROFILE.getValueAsString());
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      final String meta = "{\"dimensions\": 30109" + System.getenv().getOrDefault("SPARSE_META", "") + "}";
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA " + meta);
      long t0 = System.nanoTime();
      db.begin();
      for (int i = 0; i < nDocs; i++) {
        db.newDocument("Doc").set("id", (long) i, "tokens", base.rowIdx(i), "weights", base.rowVal(i)).save();
        if (i % 500 == 499) { db.commit(); db.begin(); }
      }
      db.commit();
      long t1 = System.nanoTime();
      final List<LSMSparseVectorIndex> sparse = new ArrayList<>();
      for (Index idx : db.getSchema().getIndexes())
        if (idx instanceof LSMSparseVectorIndex s) sparse.add(s);
      for (LSMSparseVectorIndex s : sparse) s.compact();
      long t2 = System.nanoTime();
      System.out.printf("RESULT meta %s loaded %,d docs in %.1f s, compacted %d sub-index(es) in %.1f s, stats %s%n", meta, nDocs,
          (t1 - t0) / 1e9, sparse.size(), (t2 - t1) / 1e9, sparse.get(0).getStats());
      final String name = "Doc[tokens,weights]";
      final LSMSparseVectorIndex idx0 = sparse.get(0);
      final Taat taat = opNames.contains("taat") || opNames.contains("taatpos") || "taat".equals(jfrOp) || "taatpos".equals(jfrOp) ? new Taat(base) : null;

      final int[][] qd = new int[NQ][]; final float[][] qw = new float[NQ][]; final long[] mass = new long[NQ];
      for (int q = 0; q < NQ; q++) { qd[q] = qs.rowIdx(q); qw[q] = qs.rowVal(q); for (int d : qd[q]) mass[q] += df[d]; }

      // The engine's compacted segments (one after compact()), read through reflection for the bmw/walk/blocks probes.
      final java.lang.reflect.Field segF = PaginatedSparseVectorEngine.class.getDeclaredField("segments");
      segF.setAccessible(true);
      @SuppressWarnings("unchecked")
      final AtomicReference<PaginatedSegmentReader[]> segRef = (AtomicReference<PaginatedSegmentReader[]>) segF.get(idx0.getEngine());
      long maxPos = 0;
      final int[] ordToPos = new int[nDocs];
      for (var it = db.iterateType("Doc", false); it.hasNext(); ) {
        final var d = it.next().asDocument();
        maxPos = Math.max(maxPos, d.getIdentity().getPosition());
        ordToPos[((Number) d.get("id")).intValue()] = (int) d.getIdentity().getPosition();
      }
      final float[] wacc = new float[(int) maxPos + 1];
      final int[] touched = new int[(int) maxPos + 1];
      final boolean[] seen = new boolean[(int) maxPos + 1];
      System.out.printf("RESULT segments %d, max RID position %,d%n", segRef.get().length, maxPos);
      final List<PaginatedSegmentDimCursor> opened = new ArrayList<>();
      final java.util.function.IntFunction<DimCursor[]> openCursors = q -> {
        try {
          final PaginatedSegmentReader[] segs = segRef.get();
          final DimCursor[] cs = new DimCursor[qd[q].length];
          opened.clear();
          for (int t = 0; t < cs.length; t++) {
            final List<PaginatedSegmentDimCursor> src = new ArrayList<>(segs.length);
            for (PaginatedSegmentReader r : segs) { final PaginatedSegmentDimCursor c = r.openCursor(qd[q][t]); if (c != null) { src.add(c); opened.add(c); } }
            cs[t] = src.isEmpty() ? null : new DimCursor(qd[q][t], src);
          }
          return cs;
        } catch (IOException e) { throw new UncheckedIOException(e); }
      };

      final LinkedHashMap<String, Op> all = new LinkedHashMap<>();
      all.put("idx", q -> idx0.topK(qd[q], qw[q], K, null));
      all.put("serial", q -> idx0.topK(qd[q], qw[q], K, null));
      all.put("lane", q -> {
        final StringBuilder sb = new StringBuilder(64 * 1024);
        sb.append('[');
        int n = 0;
        try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", name, qd[q], qw[q], K)) {
          while (rs.hasNext()) {
            final Result row = rs.next();
            if (n++ > 0) sb.append(',');
            final JSONObject obj = new JSONObject();
            for (final String p : row.getPropertyNames()) obj.put(p, (Object) row.getProperty(p));
            sb.append(obj);
          }
        }
        return sb.append(']').toString();
      });
      all.put("rid", q -> {
        final List<Object> out = new ArrayList<>(K);
        try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", name, qd[q], qw[q], K)) {
          while (rs.hasNext()) out.add(rs.next().getProperty("@rid"));
        }
        return out;
      });
      all.put("fixed", q -> idx0.topK(rareDim, rareW, K, null));
      all.put("taat", q -> taat.topK(qd[q], qw[q], K));
      all.put("bmw", q -> {
        final DimCursor[] cs = openCursors.apply(q);
        try { return BmwScorer.topK(qd[q], qw[q], cs, K); } finally { for (DimCursor c : cs) if (c != null) c.close(); }
      });
      all.put("walk", q -> {
        final DimCursor[] cs = openCursors.apply(q);
        double sum = 0; long xr = 0;
        try {
          for (int t = 0; t < cs.length; t++) {
            final DimCursor c = cs[t];
            if (c == null) continue;
            final float x = qw[q][t];
            c.start();
            while (!c.isExhausted()) {
              if (!c.isTombstone()) { sum += x * c.currentWeight(); xr ^= c.currentPosition(); }
              c.advance();
            }
          }
        } finally { for (DimCursor c : cs) if (c != null) c.close(); }
        return sum + xr;
      });
      // term-at-a-time over the engine's own cursors: every posting decoded, accumulated by RID position, 10-slot selection
      all.put("taatcur", q -> {
        final DimCursor[] cs = openCursors.apply(q);
        int nt = 0;
        try {
          for (int t = 0; t < cs.length; t++) {
            final DimCursor c = cs[t];
            if (c == null) continue;
            final float x = qw[q][t];
            c.start();
            while (!c.isExhausted()) {
              if (!c.isTombstone()) {
                final int p = (int) c.currentPosition();
                if (!seen[p]) { seen[p] = true; touched[nt++] = p; }
                wacc[p] += x * c.currentWeight();
              }
              c.advance();
            }
          }
        } finally { for (DimCursor c : cs) if (c != null) c.close(); }
        final float[] bs = new float[K]; final int[] bd = new int[K]; Arrays.fill(bs, -1f); Arrays.fill(bd, -1);
        for (int i = 0; i < nt; i++) {
          final int p = touched[i]; final float sc = wacc[p];
          wacc[p] = 0f; seen[p] = false;
          if (sc <= bs[K - 1]) continue;
          int j = K - 1;
          while (j > 0 && bs[j - 1] < sc) { bs[j] = bs[j - 1]; bd[j] = bd[j - 1]; j--; }
          bs[j] = sc; bd[j] = p;
        }
        return bd;
      });
      // PROTOTYPE, not the engine: window-based MaxScore over the same DimCursors (the shape of Lucene's
      // MaxScoreBulkScorer). Terms ordered by sigma = queryWeight * the dim's maximum weight; the non-essential prefix is
      // the longest whose summed sigma stays at or below the current 10th-best score. Per window of WIN RID positions:
      // every essential term's postings are added term-at-a-time into a window array (no per-posting heap), then each
      // window document, in position order, that could still beat the threshold probes the non-essential terms from the
      // largest sigma down (seekTo), abandoning as soon as it cannot; the split is recomputed after each window. Exact
      // on the stored weights (same answers as BmwScorer at k=10, no rescoring). Single bucket only.
      final int WIN = Integer.getInteger("wmax.window", 65536);
      final float[] wsc = new float[WIN];
      final long[] wbits = new long[WIN / 64];
      all.put("wmax", q -> {
        final DimCursor[] cs = openCursors.apply(q);
        try {
          int n = 0;
          for (DimCursor c : cs) if (c != null) n++;
          final DimCursor[] tc = new DimCursor[n];
          final float[] tw = new float[n], sig = new float[n];
          int m = 0;
          for (int t = 0; t < cs.length; t++) if (cs[t] != null) {
            cs[t].start();
            tc[m] = cs[t]; tw[m] = qw[q][t]; sig[m] = qw[q][t] * cs[t].upperBoundRemaining(); m++;
          }
          final Integer[] ord = new Integer[n];
          for (int i = 0; i < n; i++) ord[i] = i;
          Arrays.sort(ord, (x, y) -> Float.compare(sig[x], sig[y]));
          final DimCursor[] c = new DimCursor[n]; final float[] w = new float[n]; final float[] pre = new float[n + 1];
          for (int i = 0; i < n; i++) { c[i] = tc[ord[i]]; w[i] = tw[ord[i]]; pre[i + 1] = pre[i] + sig[ord[i]]; }
          final float[] hs = new float[K]; final int[] hp = new int[K]; int hn = 0;  // min-heap on score
          float thr = Float.NEGATIVE_INFINITY;
          int split = 0, bucket = -1;
          while (true) {
            while (split < n && pre[split + 1] <= thr) split++;
            if (split >= n) break;
            long w0 = Long.MAX_VALUE;
            for (int i = split; i < n; i++) if (!c[i].isExhausted()) { w0 = Math.min(w0, c[i].currentPosition()); bucket = c[i].currentBucketId(); }
            if (w0 == Long.MAX_VALUE) break;
            final long w1 = w0 + WIN;
            for (int i = split; i < n; i++) {
              final DimCursor ci = c[i];
              final float x = w[i];
              while (!ci.isExhausted() && ci.currentPosition() < w1) {
                if (!ci.isTombstone()) {
                  final int o = (int) (ci.currentPosition() - w0);
                  wsc[o] += x * ci.currentWeight();
                  wbits[o >>> 6] |= 1L << o;
                }
                ci.advance();
              }
            }
            final float nonEss = pre[split];
            for (int b = 0; b < wbits.length; b++) {
              long bits = wbits[b];
              if (bits == 0) continue;
              wbits[b] = 0;
              while (bits != 0) {
                final int o = (b << 6) + Long.numberOfTrailingZeros(bits);
                bits &= bits - 1;
                float sc = wsc[o];
                wsc[o] = 0f;
                if (sc + nonEss <= thr) continue;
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
                if (hn < K) {  // sift up
                  int j = hn++;
                  while (j > 0 && hs[(j - 1) / 2] > sc) { hs[j] = hs[(j - 1) / 2]; hp[j] = hp[(j - 1) / 2]; j = (j - 1) / 2; }
                  hs[j] = sc; hp[j] = (int) pos;
                } else {  // replace root, sift down
                  int j = 0;
                  while (true) {
                    int l = 2 * j + 1;
                    if (l >= K) break;
                    if (l + 1 < K && hs[l + 1] < hs[l]) l++;
                    if (hs[l] >= sc) break;
                    hs[j] = hs[l]; hp[j] = hp[l]; j = l;
                  }
                  hs[j] = sc; hp[j] = (int) pos;
                }
                if (hn == K) thr = hs[0];
              }
            }
          }
          final int[] out = new int[hn];
          final Integer[] o2 = new Integer[hn];
          for (int i = 0; i < hn; i++) o2[i] = i;
          Arrays.sort(o2, (x, y) -> Float.compare(hs[y], hs[x]));
          for (int i = 0; i < hn; i++) out[i] = hp[o2[i]];
          return out;
        } finally { for (DimCursor c : cs) if (c != null) c.close(); }
      });
      // public API only: PaginatedSparseVectorEngine.countDim(d) walks every posting of d through the merged cursor
      all.put("count", q -> { long n = 0; for (int d : qd[q]) n += idx0.getEngine().countDim(d); return n; });
      // in-memory accumulator indexed by the records' real RID positions (sparse: max position >> record count)
      all.put("taatpos", q -> {
        int nt = 0;
        for (int t = 0; t < qd[q].length; t++) {
          final int[] ds = taat.docs[qd[q][t]]; final float[] ws = taat.w[qd[q][t]]; final float x = qw[q][t];
          for (int i = 0; i < ds.length; i++) {
            final int p = ordToPos[ds[i]];
            if (!seen[p]) { seen[p] = true; touched[nt++] = p; }
            wacc[p] += x * ws[i];
          }
        }
        final float[] bs = new float[K]; final int[] bd = new int[K]; Arrays.fill(bs, -1f); Arrays.fill(bd, -1);
        for (int i = 0; i < nt; i++) {
          final int p = touched[i]; final float sc = wacc[p];
          wacc[p] = 0f; seen[p] = false;
          if (sc <= bs[K - 1]) continue;
          int j = K - 1;
          while (j > 0 && bs[j - 1] < sc) { bs[j] = bs[j - 1]; bd[j] = bd[j - 1]; j--; }
          bs[j] = sc; bd[j] = p;
        }
        return bd;
      });

      // recall from the index layer, untimed; and the lane payload size
      double rec = 0;
      for (int q = 0; q < NQ; q++) {
        final Set<Integer> want = new HashSet<>(); for (int v : truth[q]) want.add(v);
        int hit = 0;
        for (RidScore rs : idx0.topK(qd[q], qw[q], K, null))
          if (want.contains((int) ((Number) rs.rid().asDocument().get("id")).longValue())) hit++;
        rec += hit / (double) K;
      }
      double recT = 0;
      if (taat != null) for (int q = 0; q < NQ; q++) {
        final Set<Integer> want = new HashSet<>(); for (int v : truth[q]) want.add(v);
        int hit = 0; for (int d : taat.topK(qd[q], qw[q], K)) if (want.contains(d)) hit++;
        recT += hit / (double) K;
      }
      // Untimed: blocks the serial scorer decodes per query against the blocks its dims hold, and the walk's recall.
      {
        long dec = 0, tot = 0, res = 0;
        final long[] qDec = new long[NQ], qTot = new long[NQ], qRes = new long[NQ];
        for (int q = 0; q < NQ; q++) {
          final DimCursor[] cs = openCursors.apply(q);
          final List<PaginatedSegmentDimCursor> mine = new ArrayList<>(opened);
          try { BmwScorer.topK(qd[q], qw[q], cs, K); } finally { for (DimCursor c : cs) if (c != null) c.close(); }
          for (PaginatedSegmentDimCursor c : mine) { qDec[q] += c.decodedBlockCount(); qRes[q] += c.resolvedWeightCount(); }
          for (PaginatedSegmentReader r : segRef.get()) for (int d : qd[q]) { final PaginatedDimMetadata md = r.dimMetadata(d); if (md != null) qTot[q] += md.blockCount(); }
          dec += qDec[q]; tot += qTot[q]; res += qRes[q];
        }
        long massAll = 0; for (long m : mass) massAll += m;
        System.out.printf("RESULT serial scorer resolves %,d posting weights of a posting mass of %,d (%.1f%%); mean %.0f of %.0f per query%n", res, massAll,
            100.0 * res / massAll, res / (double) NQ, massAll / (double) NQ);
        System.out.printf("RESULT serial scorer decodes %,d of %,d blocks over %d queries (%.1f%%); mean %.0f of %.0f per query%n", dec, tot, NQ,
            100.0 * dec / tot, dec / (double) NQ, tot / (double) NQ);
        if (!tag.isEmpty()) try (PrintWriter w = new PrintWriter(new FileWriter("/out/" + tag + "-blocks.tsv"))) {
          w.println("q\tnnz\tposting_mass\tblocks_decoded\tblocks_total\tweights_resolved");
          for (int q = 0; q < NQ; q++) w.println(q + "\t" + qd[q].length + "\t" + mass[q] + "\t" + qDec[q] + "\t" + qTot[q] + "\t" + qRes[q]);
        }
      }
      {
        final Map<Integer, Integer> posToId = new HashMap<>();
        for (int i = 0; i < nDocs; i++) posToId.put(ordToPos[i], i);
        double rc = 0;
        for (int q = 0; q < NQ; q++) {
          final Set<Integer> want = new HashSet<>(); for (int v : truth[q]) want.add(v);
          int hit = 0; for (int p : (int[]) all.get("taatcur").run(q)) if (p >= 0 && want.contains(posToId.get(p))) hit++;
          rc += hit / (double) K;
        }
        System.out.printf("RESULT recall@10 taatcur (stored int8 or fp32 weights, no rescoring) %.4f%n", rc / NQ);
      }
      if (opNames.contains("wmax")) {
        final Map<Integer, Integer> p2i = new HashMap<>();
        for (int i = 0; i < nDocs; i++) p2i.put(ordToPos[i], i);
        double rw = 0; int same = 0;
        for (int q = 0; q < NQ; q++) {
          final Set<Integer> want = new HashSet<>(); for (int v : truth[q]) want.add(v);
          final int[] got = (int[]) all.get("wmax").run(q);
          int hit = 0; for (int p : got) if (want.contains(p2i.get(p))) hit++;
          rw += hit / (double) K;
          @SuppressWarnings("unchecked") final List<RidScore> ref = (List<RidScore>) all.get("bmw").run(q);
          final Set<Long> a1 = new HashSet<>(), a2 = new HashSet<>();
          for (RidScore r : ref) a1.add(r.rid().getPosition());
          for (int p : got) a2.add((long) p);
          if (a1.equals(a2)) same++;
        }
        System.out.printf("RESULT recall@10 wmax %.4f; same top-10 set as BmwScorer (k=10) on %d of %d queries; window %d positions%n", rw / NQ, same, NQ, WIN);
      }
      final String sample = (String) all.get("lane").run(0);
      System.out.printf("RESULT recall@10 index %.4f taat %.4f; lane JSON for query 0: %,d chars, rare dim %d (df %d)%n", rec / NQ,
          recT / NQ, sample.length(), rare, rare >= 0 ? df[rare] : -1);
      System.out.println("RESULT lane row 0 keys: " + sample.substring(0, Math.min(sample.length(), 300)).replaceAll("\\[[-0-9.,E ]{40,}\\]", "[...]"));

      final Map<String, double[][]> per = new LinkedHashMap<>();
      final Map<String, boolean[]> splitPer = new LinkedHashMap<>();
      for (String op : opNames) { per.put(op, new double[rounds][NQ]); splitPer.put(op, new boolean[NQ]); }
      final PrintStream o = System.out;
      for (int r = 0; r < rounds; r++)
        for (String op : opNames) {
          final Op fn = all.get(op);
          GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue("serial".equals(op) ? 1 : 0);
          final long[] g0 = gc(); final long m0 = memSomeTotal(), s0 = pswpin();
          final long split0 = idx0.getEngine().partitionedQueryCount();
          final double[] t = per.get(op)[r];
          final boolean[] sp = splitPer.get(op);
          for (int q = 0; q < NQ; q++) {
            final long sb = idx0.getEngine().partitionedQueryCount();
            final long b = System.nanoTime();
            fn.run(q);
            t[q] = (System.nanoTime() - b) / 1e6;
            if (r == rounds - 1) sp[q] = idx0.getEngine().partitionedQueryCount() > sb;
          }
          final long[] g1 = gc(); final long m1 = memSomeTotal(), s1 = pswpin();
          final double[] s = t.clone(); Arrays.sort(s);
          o.printf("ROUND %d %-7s p50 %8.3f p99 %8.3f mean %8.3f ms | gc %d (%d ms) split %d memstall_us %d pswpin %d%n", r, op,
              pct(s, 0.5), pct(s, 0.99), Arrays.stream(t).average().orElse(0), g1[0] - g0[0], g1[1] - g0[1],
              idx0.getEngine().partitionedQueryCount() - split0, m1 - m0, s1 - s0);
        }
      GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue(0);
      for (String op : opNames) {
        final double[][] t = per.get(op);
        final double[] p50 = new double[rounds - 1], p99 = new double[rounds - 1], mean = new double[rounds - 1];
        for (int r = 1; r < rounds; r++) {
          final double[] s = t[r].clone(); Arrays.sort(s);
          p50[r - 1] = pct(s, 0.5); p99[r - 1] = pct(s, 0.99); mean[r - 1] = Arrays.stream(s).average().orElse(0);
        }
        Arrays.sort(p50); Arrays.sort(p99); Arrays.sort(mean);
        o.printf("RESULT %-7s p50 %8.3f ms  p99 %8.3f ms  mean %8.3f ms  p99/p50 %.2f  (median of %d rounds after a warm-up round)%n", op,
            p50[p50.length / 2], p99[p99.length / 2], mean[mean.length / 2], p99[p99.length / 2] / p50[p50.length / 2], rounds - 1);
        if (!tag.isEmpty()) {
          try (PrintWriter w = new PrintWriter(new FileWriter("/out/" + tag + "-" + op + ".tsv"))) {
            w.print("q\tnnz\tposting_mass\tsplit_last_round");
            for (int r = 1; r < rounds; r++) w.print("\tms_r" + r);
            w.println();
            for (int q = 0; q < NQ; q++) {
              w.print(q + "\t" + qd[q].length + "\t" + mass[q] + "\t" + (splitPer.get(op)[q] ? 1 : 0));
              for (int r = 1; r < rounds; r++) w.printf("\t%.4f", t[r][q]);
              w.println();
            }
          }
        }
      }

      if (jfrOp != null && all.containsKey(jfrOp)) {
        final Op fn = all.get(jfrOp);
        GlobalConfiguration.SPARSE_VECTOR_SCORING_MAX_PARTITIONS.setValue("serial".equals(jfrOp) ? 1 : 0);
        final jdk.jfr.Recording rj = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
        rj.enable("jdk.ExecutionSample").withPeriod(java.time.Duration.ofMillis(1));
        rj.start();
        final long b = System.nanoTime();
        for (int r = 0; r < jfrRounds; r++) for (int q = 0; q < NQ; q++) fn.run(q);
        final double secs = (System.nanoTime() - b) / 1e9;
        rj.stop();
        final String jf = "/out/" + (tag.isEmpty() ? "sparse" : tag) + "-" + jfrOp + ".jfr";
        rj.dump(Path.of(jf)); rj.close();
        System.out.printf("JFR %s %d rounds of %s in %.1f s%n", jf, jfrRounds, jfrOp, secs);
      }
      db.drop();
    }
  }
}
