// How does LSM_VECTOR's async graph rebuild scale on upstream main, and is it FULL or incremental? (2026-10-28; evidence for an upstream proposal: incremental
// inserts into the live graph, rebuild only when deletes pile up, reuse the PQ codebook instead of retraining.) Untimed study: the numbers are seconds of ONE
// rebuild per run, information for a scaling table, not an A/B claim.
//
// args: DBDIR BASE_NPY QUERY_NPY N QUANT(NONE|PRODUCT) PARALLELISM TAG
//   loads the first N rows of BASE_NPY (float32 C-order npy) into one vertex-less document type, CREATE INDEX LSM_VECTOR (EUCLIDEAN; PRODUCT = pqSubspaces 16,
//   pqClusters 256), buildVectorGraphNow() (timed = the initial build), then churn: rounds of 1000 random deletes + 1000 inserts (a perturbed copy of a random
//   live vector, 5% of its norm), one transaction per 1000 changes, until the stat mutationsSinceRebuild reaches effectiveMutationsThreshold. No reader runs
//   during the churn. When the churn stops, a reader thread queries all the time (a search is what fires the engine's trigger) and the main thread polls the
//   stats every 50 ms until graphRebuildCount has incremented and asyncRebuildInProgress is 0. The engine log is captured through a java.util.logging handler on
//   the root logger, with the wall-clock time of each line, to read FULL vs incremental (the vector count of "Building JVector graph index with N vectors" against
//   the live count) and the PQ training time ("PQ computed in X ms"), and the thread count ("with T build threads") against the requested parallelism.
//   recall@10 (100 queries, brute force over the live set, double arithmetic) before the churn and after the rebuild; query p50/p99 before, during the rebuild, after
//   (information only). Prints RES {json} lines, LOG lines and CHECK lines; exits 1 when no rebuild was seen (empty runs fail loudly).
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.utility.Pair;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.*;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.logging.Level;
import java.util.regex.*;
import java.util.stream.IntStream;

public class RebuildScaling10904 {
  static final long T0 = System.currentTimeMillis();
  static final List<long[]> dummy = null;
  static final class Rec { final long ms; final String msg; Rec(long ms, String msg) { this.ms = ms; this.msg = msg; } }
  static volatile List<Rec> cur = new CopyOnWriteArrayList<>();
  static volatile long rbStart = -1, rbEnd = -1;

  static float[][] npyRows(final String path, final int n) throws Exception {   // first n rows of a float32 little-endian C-order 2-D npy, streamed
    try (RandomAccessFile raf = new RandomAccessFile(path, "r"); FileChannel ch = raf.getChannel()) {
      final ByteBuffer hb = ByteBuffer.allocate(10); ch.read(hb, 0); final byte[] b = hb.array(); final int hl = (b[8] & 0xff) | ((b[9] & 0xff) << 8);
      final ByteBuffer h2 = ByteBuffer.allocate(hl); ch.read(h2, 10); final String h = new String(h2.array(), java.nio.charset.StandardCharsets.ISO_8859_1);
      if (!h.contains("<f4") || h.contains("True")) throw new IllegalArgumentException("not a float32 C-order npy: " + h);
      final Matcher m = Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!m.find()) throw new IllegalArgumentException(h);
      final int rows = Integer.parseInt(m.group(1)), cols = Integer.parseInt(m.group(2)); if (n > rows) throw new IllegalArgumentException("npy has " + rows + " rows, need " + n);
      final float[][] out = new float[n][cols]; final ByteBuffer rb = ByteBuffer.allocate(cols * 4 * 4096).order(ByteOrder.LITTLE_ENDIAN); long pos = 10 + hl; int i = 0;
      while (i < n) { final int take = Math.min(4096, n - i); rb.clear(); rb.limit(take * cols * 4); while (rb.hasRemaining()) { final int r = ch.read(rb, pos + rb.position()); if (r < 0) throw new IllegalStateException("eof"); }
        rb.flip(); final java.nio.FloatBuffer fb = rb.asFloatBuffer(); for (int j = 0; j < take; j++) fb.get(out[i + j]); pos += (long) take * cols * 4; i += take; }
      return out;
    }
  }

  static long st(final LSMVectorIndex idx, final String k) { try { final Long v = idx.getStats().get(k); return v == null ? -1 : v; } catch (final Exception e) { return -1; } }
  static double pct(final List<Long> l, final double p) { if (l.isEmpty()) return -1; final long[] a = l.stream().mapToLong(Long::longValue).sorted().toArray(); return a[(int) Math.min(a.length - 1, Math.floor(p * a.length))] / 1e6; }
  static String r3(final double d) { return String.format(Locale.ROOT, "%.3f", d); }
  static void res(final Object... kv) {
    final StringBuilder sb = new StringBuilder("\nRES {"); for (int i = 0; i < kv.length; i += 2) { if (i > 0) sb.append(", "); sb.append('"').append(kv[i]).append("\": ");
      final Object v = kv[i + 1]; if (v instanceof Number || v instanceof Boolean) sb.append(v); else sb.append('"').append(String.valueOf(v).replace("\\", "\\\\").replace("\"", "'")).append('"'); }
    System.out.println(sb.append('}')); System.out.flush();
  }
  static long rssMb() { try { for (final String l : java.nio.file.Files.readAllLines(java.nio.file.Paths.get("/proc/self/status"))) if (l.startsWith("VmRSS:")) return Long.parseLong(l.replaceAll("[^0-9]", "")) / 1024; } catch (final Exception e) { } return -1; }

  static float norm(final float[] v) { double s = 0; for (final float x : v) s += (double) x * x; return (float) Math.sqrt(s); }
  static final Random rnd = new Random(11);
  static final ArrayList<float[]> vecs = new ArrayList<>(); static final ArrayList<RID> rids = new ArrayList<>(); static final BitSet live = new BitSet(); static final HashMap<RID, Integer> ridToId = new HashMap<>();
  static int liveCount;
  static Database db; static final String TYPE = "Doc";

  static float[] perturb(final float[] v, final double rel) { final double sd = rel * norm(v) / Math.sqrt(v.length); final float[] o = new float[v.length]; for (int i = 0; i < o.length; i++) o[i] = (float) (v[i] + rnd.nextGaussian() * sd); return o; }
  static int randomLive() { int i; do { i = rnd.nextInt(vecs.size()); } while (!live.get(i)); return i; }
  static void deleteBatch(final int k) {
    final List<Integer> ids = new ArrayList<>(); final Set<Integer> seen = new HashSet<>(); while (ids.size() < k) { final int i = randomLive(); if (seen.add(i)) ids.add(i); }
    db.begin(); for (final int id : ids) db.deleteRecord(db.lookupByRID(rids.get(id), true)); db.commit(); for (final int id : ids) { live.clear(id); liveCount--; }
  }
  static void insertBatch(final int k) {
    final float[][] vs = new float[k][]; for (int j = 0; j < k; j++) vs[j] = perturb(vecs.get(randomLive()), 0.05);
    final int[] ids = new int[k]; db.begin();
    for (int j = 0; j < k; j++) { final int id = vecs.size(); final MutableDocument d = db.newDocument(TYPE); d.set("id", (long) id); d.set("embedding", vs[j]); d.save(); ids[j] = id; vecs.add(vs[j]); rids.add(d.getIdentity()); }
    db.commit(); for (final int id : ids) { live.set(id); ridToId.put(rids.get(id), id); liveCount++; }
  }

  static int[][] truth(final float[][] q) {
    final int[] L = live.stream().toArray(); final int[][] out = new int[q.length][];
    IntStream.range(0, q.length).parallel().forEach(qi -> {
      final double[] sc = new double[10]; final int[] id = new int[10]; Arrays.fill(sc, -Double.MAX_VALUE); Arrays.fill(id, -1); final float[] qq = q[qi];
      for (final int i : L) { final float[] v = vecs.get(i); double s = 0; for (int j = 0; j < v.length; j++) { final double z = v[j] - qq[j]; s -= z * z; }
        if (s > sc[9]) { int p = 9; while (p > 0 && sc[p - 1] < s) { sc[p] = sc[p - 1]; id[p] = id[p - 1]; p--; } sc[p] = s; id[p] = i; } }
      out[qi] = id; });
    return out;
  }
  static double recall(final LSMVectorIndex idx, final float[][] q, final int ef, final List<Long> lat, final int passes) {
    final int[][] tr = truth(q); long hit = 0;
    for (int ps = 0; ps < passes; ps++) for (int qi = 0; qi < q.length; qi++) {
      final long t = System.nanoTime(); final List<Pair<RID, Float>> r = idx.findNeighborsFromVector(q[qi], 10, ef); lat.add(System.nanoTime() - t);
      if (ps == 0) { final Set<Integer> want = new HashSet<>(); for (final int x : tr[qi]) want.add(x); for (final Pair<RID, Float> p : r) { final Integer id = ridToId.get(p.getFirst()); if (id != null && live.get(id) && want.contains(id)) hit++; } } }
    return hit / (10.0 * q.length);
  }

  // 2026-10-29 copy for the #10904 check (PR head 6c9e03ec73 against its parent 021c7c61ed). The log lines that PR emits (LSMVectorIndex.java at the head):
  //   :4085 INFO "PQ-accelerated graph build: computing PQ codebooks before graph construction for index: X"            (the PQ path of a build was entered)
  //   :4098 INFO "PQ computed in %d ms (%d vectors, %d encoded, %d subspaces). Using PQ scores for graph build."        (head; the parent says "(%d vectors encoded, %d subspaces)")
  //   :4990 INFO "PQ codebook of index X kept (trained at T vectors, now N): C codes carried over, E vectors encoded[, reconstruction error a against b]"   (REUSE)
  //   :4996 INFO "PQ codebook of index X trained again: the vectors added since it was trained are encoded with a reconstruction error of a against b, past the ratio r of KEY"   (RETRAIN by error)
  //   :5000 FINE "PQ codebook of index X trained: <reason>"   (retrain by growth / config / no codebook / ratio 0: FINE, NOT captured here; a PQ line with no 'kept' line = trained)
  //   :5541 INFO "PQ encoding completed in %d ms (%d vectors, %d encoded, %d codes carried over)"   (the standalone PQ build, not the graph-build path)
  // The PR adds no key to getStats(); the reuse is visible through the package-private getLastPqReusedCodes() / pqCodesForTest() (read by reflection below; -2 = absent, i.e. the parent).
  static final Pattern P_KEPT = Pattern.compile("PQ codebook of index \\S+ kept \\(trained at (\\d+) vectors, now (\\d+)\\): (\\d+) codes carried over, (\\d+) vectors encoded(?:, reconstruction error (\\S+) against (\\S+))?"),
      P_RETRAIN_ERR = Pattern.compile("PQ codebook of index \\S+ trained again: .*reconstruction error of (\\S+) against (\\S+), past the ratio"),
      P_PQENC = Pattern.compile("PQ encoding completed in (\\d+) ms \\((\\d+) vectors, (\\d+) encoded, (\\d+) codes carried over\\)"), P_PQENTER = Pattern.compile("PQ-accelerated graph build: computing PQ");
  /** Reflection on the package-private test hooks of the PR head: {quantization object (identity), trainedAtCount, lastPqReusedCodes}; the parent has neither hook. */
  static Object[] pqSnap(final LSMVectorIndex idx) {
    Object q = null; long trainedAt = -2, reused = -2;
    try { final java.lang.reflect.Method m = LSMVectorIndex.class.getDeclaredMethod("getLastPqReusedCodes"); m.setAccessible(true); reused = ((Number) m.invoke(idx)).longValue(); } catch (final Throwable e) { }
    try { final java.lang.reflect.Method m = LSMVectorIndex.class.getDeclaredMethod("pqCodesForTest"); m.setAccessible(true); final Object codes = m.invoke(idx);
      if (codes != null) { final java.lang.reflect.Method mq = codes.getClass().getDeclaredMethod("quantization"); mq.setAccessible(true); q = mq.invoke(codes);
        final java.lang.reflect.Method ms = codes.getClass().getDeclaredMethod("stats"); ms.setAccessible(true); final Object st = ms.invoke(codes);
        if (st != null) { final java.lang.reflect.Method mt = st.getClass().getDeclaredMethod("trainedAtCount"); mt.setAccessible(true); trainedAt = ((Number) mt.invoke(st)).longValue(); } } } catch (final Throwable e) { }
    return new Object[] {q, trainedAt, reused};
  }
  static Object[] pqBefore;

  static final Pattern P_START = Pattern.compile("Starting async graph rebuild \\(accumulated (\\d+) mutations, threshold: (\\d+)"), P_PAGES = Pattern.compile("Graph build from pages: (\\d+) total entries, (\\d+) deleted, (\\d+) active"),
      P_BUILD = Pattern.compile("Building JVector graph index with (\\d+) vectors"), P_PQ = Pattern.compile("PQ computed in (\\d+) ms \\((\\d+) vectors(?:, (\\d+) encoded,| encoded,)"),
      P_INS = Pattern.compile("Graph insertion completed for index \\S+: (\\d+) vectors inserted in (\\d+) ms with (\\d+) build threads"), P_OPT = Pattern.compile("Graph optimization completed for index \\S+ in (\\d+) ms \\(insertion (\\d+) ms, total (\\d+) ms\\)");
  /** Summarise the captured engine lines of one phase as RES key/values and print the lines themselves. */
  static Map<String, Object> parse(final String phase, final List<Rec> recs) {
    final Map<String, Object> m = new LinkedHashMap<>(); m.put("phase", phase); int builds = 0; boolean pqSeen = false, kept = false, retrainErr = false;
    for (final Rec r : recs) {
      System.out.println("LOG " + phase + " +" + r3((r.ms - T0) / 1000.0) + "s " + r.msg.substring(0, Math.min(190, r.msg.length())).replace('\n', ' '));
      Matcher x;
      if ((x = P_START.matcher(r.msg)).find()) { m.put("log_accumulated_mutations", Long.parseLong(x.group(1))); m.put("log_threshold", Long.parseLong(x.group(2))); }
      if ((x = P_PAGES.matcher(r.msg)).find()) { m.put("log_entries_total", Long.parseLong(x.group(1))); m.put("log_entries_deleted", Long.parseLong(x.group(2))); m.put("log_entries_active", Long.parseLong(x.group(3))); }
      if ((x = P_BUILD.matcher(r.msg)).find()) { builds++; m.put("log_build_vectors", Long.parseLong(x.group(1))); }
      if ((x = P_PQ.matcher(r.msg)).find()) { pqSeen = true; m.put("log_pq_ms", Long.parseLong(x.group(1))); m.put("log_pq_vectors", Long.parseLong(x.group(2))); m.put("log_pq_encoded", Long.parseLong(x.group(3) != null ? x.group(3) : x.group(2))); m.put("log_pq_format", x.group(3) != null ? "head" : "parent"); }
      if (P_PQENTER.matcher(r.msg).find()) m.put("log_pq_path_entered", true);
      if ((x = P_KEPT.matcher(r.msg)).find()) { kept = true; m.put("log_pq_kept", true); m.put("log_kept_trained_at", Long.parseLong(x.group(1))); m.put("log_kept_now", Long.parseLong(x.group(2))); m.put("log_kept_carried_over", Long.parseLong(x.group(3))); m.put("log_kept_encoded", Long.parseLong(x.group(4)));
        if (x.group(5) != null) { m.put("log_kept_error", x.group(5)); m.put("log_kept_baseline", x.group(6)); } }
      if ((x = P_RETRAIN_ERR.matcher(r.msg)).find()) { retrainErr = true; m.put("log_pq_retrain_by_error", true); m.put("log_retrain_error", x.group(1)); m.put("log_retrain_baseline", x.group(2)); }
      if ((x = P_PQENC.matcher(r.msg)).find()) { m.put("log_pqenc_ms", Long.parseLong(x.group(1))); m.put("log_pqenc_encoded", Long.parseLong(x.group(3))); m.put("log_pqenc_carried_over", Long.parseLong(x.group(4))); }
      if ((x = P_INS.matcher(r.msg)).find()) { m.put("log_insert_vectors", Long.parseLong(x.group(1))); m.put("log_insert_ms", Long.parseLong(x.group(2))); m.put("log_threads", Long.parseLong(x.group(3))); }
      if ((x = P_OPT.matcher(r.msg)).find()) { m.put("log_optimize_ms", Long.parseLong(x.group(1))); m.put("log_graph_total_ms", Long.parseLong(x.group(3))); }
    }
    m.put("log_build_count", builds); m.put("pq_path_seen", pqSeen);
    m.put("pq_trained", pqSeen && !kept);   // a PQ line without a 'kept' line: a codebook was trained (parent: always; head: first build, growth, error, config)
    m.put("pq_trained_reason", !pqSeen ? "no PQ line" : kept ? "kept" : retrainErr ? "error ratio" : "not kept (growth, config, or no codebook in hand: FINE lines are not captured)");
    return m;
  }
  static void resMap(final Map<String, Object> m) { final List<Object> kv = new ArrayList<>(); m.forEach((k, v) -> { kv.add(k); kv.add(v); }); res(kv.toArray()); }

  public static void main(final String[] a) throws Exception {
    final String dir = a[0], basePath = a[1], qPath = a[2]; final int n = Integer.parseInt(a[3]); final String quant = a[4]; final int par = Integer.parseInt(a[5]); final String tag = a[6];
    final long timeoutS = Long.parseLong(System.getenv().getOrDefault("REBUILD_TIMEOUT_S", "10800")); final int ef = Integer.parseInt(System.getenv().getOrDefault("EF", "100"));
    // capture the engine's own log: wrap its Logger (DefaultLogger keeps a console handler per class logger, a JUL root handler never sees the lines)
    final com.arcadedb.log.Logger delegate = com.arcadedb.log.LogManager.instance().getLogger();
    com.arcadedb.log.LogManager.instance().setLogger(new com.arcadedb.log.Logger() {
      void cap(final Level lv, final String m, final Object[] args) { if (lv.intValue() < Level.INFO.intValue() || m == null) return; String msg; try { msg = args == null || args.length == 0 ? m : String.format(m, args); } catch (final Exception e) { msg = m; }
        final long now = System.currentTimeMillis(); cur.add(new Rec(now, msg)); if (msg.contains("Starting async graph rebuild")) rbStart = now; if (msg.contains("Async graph rebuild completed")) rbEnd = now; }
      @Override public void log(final Object r, final Level lv, final String m, final Throwable e, final String c, final Object a1, final Object a2, final Object a3, final Object a4, final Object a5, final Object a6, final Object a7, final Object a8, final Object a9,
          final Object a10, final Object a11, final Object a12, final Object a13, final Object a14, final Object a15, final Object a16, final Object a17) {
        cap(lv, m, new Object[] {a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16, a17}); delegate.log(r, lv, m, e, c, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16, a17); }
      @Override public void log(final Object r, final Level lv, final String m, final Throwable e, final String c, final Object... args) { cap(lv, m, args); delegate.log(r, lv, m, e, c, args); }
      @Override public boolean isLoggable(final Object r, final Level lv) { return delegate.isLoggable(r, lv); }
      @Override public void flush() { delegate.flush(); }
    });
    if (par > 0) GlobalConfiguration.VECTOR_INDEX_GRAPH_BUILD_PARALLELISM.setValue(par);
    final float[][] base = npyRows(basePath, n), qs = npyRows(qPath, 100); final int dim = base[0].length;
    res("phase", "config", "tag", tag, "n", n, "dim", dim, "quant", quant, "parallelism_requested", par, "cores", Runtime.getRuntime().availableProcessors(), "java", System.getProperty("java.version"), "heap_max_mb", Runtime.getRuntime().maxMemory() >> 20,
        "engine_commit_note", System.getenv().getOrDefault("ENGINE_NOTE", ""), "ef", ef);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      db = f.create();
      try {
        db.command("sql", "CREATE DOCUMENT TYPE " + TYPE + " BUCKETS 1"); db.command("sql", "CREATE PROPERTY " + TYPE + ".id LONG"); db.command("sql", "CREATE PROPERTY " + TYPE + ".embedding ARRAY_OF_FLOATS");
        long t = System.nanoTime();
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) { final MutableDocument d = db.newDocument(TYPE); d.set("id", (long) i); d.set("embedding", base[i]); d.save(); rids.add(d.getIdentity()); } }); }
        for (int i = 0; i < n; i++) { vecs.add(base[i]); live.set(i); ridToId.put(rids.get(i), i); } liveCount = n; final double ingestS = (System.nanoTime() - t) / 1e9;
        cur = new CopyOnWriteArrayList<>();
        String md = "{\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"quantization\": \"" + quant + "\""; if (quant.equals("PRODUCT")) md += ", \"pqSubspaces\": 16, \"pqClusters\": 256"; md += "}";
        t = System.nanoTime(); db.command("sql", "CREATE INDEX ON " + TYPE + " (embedding) LSM_VECTOR METADATA " + md); final double createS = (System.nanoTime() - t) / 1e9;
        final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName(TYPE + "[embedding]")).getIndexesOnBuckets()[0];
        final List<Rec> createLogs = new ArrayList<>(cur); cur = new CopyOnWriteArrayList<>();
        resMap(parse("create-index", createLogs));
        // CREATE INDEX on existing records already builds the graph (the initial build: create-index phase); buildVectorGraphNow() only when it did not
        final boolean builtByCreate = st(idx, "graphNodeCount") >= n; t = System.nanoTime(); if (!builtByCreate) idx.buildVectorGraphNow(); final double buildS = builtByCreate ? -1 : (System.nanoTime() - t) / 1e9;
        final Map<String, Object> bm = parse("initial-build", new ArrayList<>(cur)); bm.put("ingest_s", Double.parseDouble(r3(ingestS))); bm.put("create_index_s", Double.parseDouble(r3(createS))); bm.put("graph_built_by_create_index", builtByCreate); bm.put("build_graph_now_s", Double.parseDouble(r3(buildS)));
        bm.put("create_index_log_lines", createLogs.size()); bm.put("rss_mb", rssMb()); bm.put("stats", new TreeMap<>(idx.getStats())); resMap(bm); cur = new CopyOnWriteArrayList<>();
        final long thr = st(idx, "effectiveMutationsThreshold"), cnt0 = st(idx, "graphRebuildCount");
        final List<Long> latBefore = new ArrayList<>(); final double recBefore = recall(idx, qs, ef, latBefore, 3);
        res("phase", "before", "live", liveCount, "recall10", Double.parseDouble(r3(recBefore)), "p50_ms_info", Double.parseDouble(r3(pct(latBefore, 0.5))), "p99_ms_info", Double.parseDouble(r3(pct(latBefore, 0.99))), "effective_threshold", thr, "graph_rebuild_count", cnt0,
            "async_rebuild", st(idx, "asyncRebuildInProgress"), "mutations_since_rebuild", st(idx, "mutationsSinceRebuild"), "graph_nodes", st(idx, "graphNodeCount"));
        cur = new CopyOnWriteArrayList<>();
        pqBefore = pqSnap(idx); res("phase", "pq-before-churn", "pq_codebook_present", pqBefore[0] != null, "pq_trained_at_count", pqBefore[1], "last_pq_reused_codes", pqBefore[2], "note", "-2 = hook absent (the parent)");
        // churn until the mutation counter reaches the effective threshold (no reader: nothing can fire the trigger before the churn has stopped)
        int rounds = 0, dels = 0, ins = 0; final long c0 = System.nanoTime(); final int maxRounds = (int) (2L * thr / 1000 + 20);
        while (st(idx, "mutationsSinceRebuild") < thr && rounds < maxRounds) { deleteBatch(1000); dels += 1000; insertBatch(1000); ins += 1000; rounds++; }
        final double churnS = (System.nanoTime() - c0) / 1e9; final long tCross = System.currentTimeMillis();
        res("phase", "churn", "rounds", rounds, "deleted", dels, "inserted", ins, "tx_size", 1000, "churn_s", Double.parseDouble(r3(churnS)), "live", liveCount, "mutations_since_rebuild", st(idx, "mutationsSinceRebuild"), "effective_threshold", thr,
            "async_rebuild", st(idx, "asyncRebuildInProgress"), "graph_rebuild_count", st(idx, "graphRebuildCount"), "delta_vectors", st(idx, "deltaVectorsCount"), "deleted_vectors", st(idx, "deletedVectors"), "graph_nodes", st(idx, "graphNodeCount"));
        // reader: a search fires the trigger; its latencies are classified by the rebuild start/end seen in the log
        final List<long[]> samples = Collections.synchronizedList(new ArrayList<>()); final boolean[] stop = {false};
        final Thread reader = new Thread(() -> { final Random r = new Random(5); while (!stop[0]) { final float[] q = qs[r.nextInt(qs.length)]; final long s = System.nanoTime();
          try { idx.findNeighborsFromVector(q, 10, ef); samples.add(new long[] {System.currentTimeMillis(), System.nanoTime() - s}); } catch (final Throwable e) { System.out.println("INFO reader error " + e); try { Thread.sleep(20); } catch (final InterruptedException x) { return; } } } });
        reader.setDaemon(true); reader.start();
        long seenStart = -1; boolean timedOut = false; final long w0 = System.currentTimeMillis();
        while (true) {
          final long cnt = st(idx, "graphRebuildCount"), asy = st(idx, "asyncRebuildInProgress");
          if (seenStart < 0 && asy > 0) seenStart = System.currentTimeMillis();
          if (cnt > cnt0 && asy <= 0) break;
          if (System.currentTimeMillis() - w0 > timeoutS * 1000) { timedOut = true; break; }
          if (seenStart < 0 && System.currentTimeMillis() - w0 > 600_000 && rbStart < 0) { timedOut = true; break; }   // no rebuild started within 10 min of the crossing
          Thread.sleep(50);
        }
        final long tEndSeen = System.currentTimeMillis(); stop[0] = true; reader.join(60_000);
        final List<Long> lb = new ArrayList<>(), ld = new ArrayList<>(), la = new ArrayList<>();
        for (final long[] s : new ArrayList<>(samples)) { if (rbStart < 0 || s[0] < rbStart) lb.add(s[1]); else if (rbEnd < 0 || s[0] <= rbEnd) ld.add(s[1]); else la.add(s[1]); }
        final Map<String, Object> rm = parse("rebuild", new ArrayList<>(cur));
        rm.put("trigger_seen", rbStart > 0); rm.put("timed_out", timedOut); rm.put("crossing_to_start_s", rbStart > 0 ? Double.parseDouble(r3((rbStart - tCross) / 1000.0)) : -1);
        rm.put("rebuild_s_log", rbStart > 0 && rbEnd > 0 ? Double.parseDouble(r3((rbEnd - rbStart) / 1000.0)) : -1);
        rm.put("rebuild_s_poll", seenStart > 0 ? Double.parseDouble(r3((tEndSeen - seenStart) / 1000.0)) : -1); rm.put("crossing_to_count_incremented_s", Double.parseDouble(r3((tEndSeen - tCross) / 1000.0)));
        rm.put("reader_queries_before_start", lb.size()); rm.put("reader_queries_during", ld.size()); rm.put("reader_p50_during_ms_info", Double.parseDouble(r3(pct(ld, 0.5)))); rm.put("reader_p99_during_ms_info", Double.parseDouble(r3(pct(ld, 0.99))));
        rm.put("reader_p50_before_start_ms_info", Double.parseDouble(r3(pct(lb, 0.5)))); rm.put("reader_p99_before_start_ms_info", Double.parseDouble(r3(pct(lb, 0.99))));
        rm.put("graph_rebuild_count_before", cnt0); rm.put("graph_rebuild_count_after", st(idx, "graphRebuildCount")); rm.put("live_at_rebuild_end", liveCount);
        final Object[] pqAfter = pqSnap(idx); final boolean sameBook = pqBefore[0] != null && pqBefore[0] == pqAfter[0];
        rm.put("pq_codebook_same_object_as_before_churn", sameBook); rm.put("pq_trained_at_count_before", pqBefore[1]); rm.put("pq_trained_at_count_after", pqAfter[1]); rm.put("last_pq_reused_codes_after", pqAfter[2]);
        rm.put("stats_keys_added_by_pr", "none (the PR adds no getStats key; reuse is read through the package-private hooks above)");
        rm.put("rss_mb", rssMb()); rm.put("stats_after", new TreeMap<>(idx.getStats())); resMap(rm); cur = new CopyOnWriteArrayList<>();
        final long finalRebuildCount = st(idx, "graphRebuildCount");
        Thread.sleep(5000); final long cntFinal = st(idx, "graphRebuildCount");
        final List<Long> latAfter = new ArrayList<>(); final double recAfter = recall(idx, qs, ef, latAfter, 3);
        res("phase", "after", "live", liveCount, "recall10", Double.parseDouble(r3(recAfter)), "recall10_before", Double.parseDouble(r3(recBefore)), "p50_ms_info", Double.parseDouble(r3(pct(latAfter, 0.5))), "p99_ms_info", Double.parseDouble(r3(pct(latAfter, 0.99))),
            "graph_rebuild_count_final", cntFinal, "async_rebuild", st(idx, "asyncRebuildInProgress"), "mutations_since_rebuild", st(idx, "mutationsSinceRebuild"), "delta_vectors", st(idx, "deltaVectorsCount"), "deleted_vectors", st(idx, "deletedVectors"), "graph_nodes", st(idx, "graphNodeCount"), "rss_mb", rssMb());
        // verdicts
        final Object bv = rm.get("log_build_vectors"); final long builtV = bv == null ? -1 : (Long) bv; final Object th = rm.get("log_threads");
        final boolean full = builtV >= 0.95 * liveCount; final boolean thOk = th != null && ((Long) th) == (par > 0 ? par : Math.max(1, Runtime.getRuntime().availableProcessors() - 1));
        final Object pqt = rm.get("pq_trained"), pqe = rm.get("log_pq_encoded"), pqms = rm.get("log_pq_ms"), rbs = rm.get("rebuild_s_log");
        System.out.println("RESULT pr10904 rebuild: trained=" + pqt + " (" + rm.get("pq_trained_reason") + ") vectors_encoded=" + pqe + " of " + rm.get("log_pq_vectors") + " pq_s=" + (pqms == null ? "n/a" : r3(((Long) pqms) / 1000.0)) + " rebuild_s=" + rbs
            + " codebook_same_object=" + sameBook + " last_pq_reused_codes=" + pqAfter[2] + " carried_over_in_log=" + rm.get("log_kept_carried_over") + " recall10 " + r3(recBefore) + " -> " + r3(recAfter) + " live=" + liveCount + " rebuild_count " + cnt0 + " -> " + finalRebuildCount);
        System.out.println((rbStart > 0 && !timedOut ? "CHECK ok   " : "CHECK FAIL ") + "rebuild seen and finished (trigger " + (rbStart > 0) + ", timed out " + timedOut + ")");
        System.out.println("CHECK " + (th == null ? "FAIL" : thOk ? "ok  " : "FAIL") + " build threads in the log " + th + " vs requested " + par);
        System.out.println("RESULT rebuild " + (builtV < 0 ? "UNKNOWN (no 'Building JVector graph index' line)" : full ? "FULL (re-indexes " + builtV + " of " + liveCount + " live vectors)" : "PARTIAL/INCREMENTAL (" + builtV + " of " + liveCount + " live vectors)") + "; rebuild_s_log=" + rm.get("rebuild_s_log") + " pq_ms=" + rm.get("log_pq_ms")
            + " recall " + r3(recBefore) + " -> " + r3(recAfter) + " rebuild count " + cnt0 + " -> " + cntFinal);
        if (rbStart < 0 || timedOut) { System.out.println("RESULT java=" + System.getProperty("java.version")); db.close(); System.exit(1); }
      } finally { if (db.isOpen()) db.close(); }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version")); System.exit(0);
  }
}
