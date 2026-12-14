// QuantScreen: the Java layer of the vector quantization screen (humemai/mmdbbench#106). RECALL AND COUNTERS ONLY: seconds are written to the rows but no table prints them
// and nothing here is a timing claim. Runs on the jars of the released arcadedb-jvm wheel (the engine and the jvector jar the engine ships), single source file.
//
//   arcade-build  --arm NONE|INT8|BINARY|PQ<S> --dir DATA --db DBDIR --rep a|b      ArcadeDB through its Java API: documents, CREATE INDEX ... LSM_VECTOR, buildVectorGraphNow
//   arcade-query  --arm ...                --dir DATA --db DBDIR --rep a|b      a FRESH process: reopen, one warm-up pass, every (efSearch, rerank) setting, memory
//   jvector       --arm FP32|PQ<S>|BQ|NVQ<S> --dir DATA --work WORK --rep a|b   jvector directly (no ArcadeDB): build and search in one process; NVQ and BQ exist only here
//
// DATA holds base.npy q.npy gt.npy meta.json (prep_data.py). Output: lines "RESULT {json}", one per setting; the per-query hit counts ("hits") are in the row, so report.py
// can pair the two replicas query by query. Env: QS_EFS (default 0,20,50,100,200,400; 0 = option omitted), QS_RERANKS (default "d,0,5,10"; d = option omitted),
// QS_FAULT=aa makes replica b answer the NEXT query's question (a deliberate fault: the A/A arm must then say INVALID).
// The graph settings are the engine defaults (maxConnections 32, beamWidth 100, neighborOverflowFactor 1.2, alphaDiversityRelaxation 1.2, addHierarchy false), and the
// jvector arms use the same values, so the two layers build the same graph from the same vectors.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.index.Index;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.DocumentType;
import io.github.jbellis.jvector.disk.ReaderSupplierFactory;
import io.github.jbellis.jvector.disk.SimpleWriter;
import io.github.jbellis.jvector.graph.*;
import io.github.jbellis.jvector.graph.disk.*;
import io.github.jbellis.jvector.graph.disk.feature.*;
import io.github.jbellis.jvector.graph.similarity.*;
import io.github.jbellis.jvector.quantization.*;
import io.github.jbellis.jvector.util.Bits;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

import java.io.*;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.ForkJoinPool;
import java.util.function.BiFunction;
import java.util.function.IntFunction;
import java.util.regex.*;
import java.util.stream.IntStream;

public class QuantScreen {
  static final int K = 10;
  static int rows, cols; static long off; static String descr;
  static Map<String, String> a = new HashMap<>();

  static void npy(final Path p) throws IOException {
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer b = ByteBuffer.allocate(512).order(ByteOrder.LITTLE_ENDIAN); ch.read(b, 0); b.flip();
      final int major = b.get(6); final int hl = major == 1 ? (b.getShort(8) & 0xffff) : b.getInt(8); final int hs = major == 1 ? 10 : 12;
      final byte[] h = new byte[hl]; b.position(hs); b.get(h); final String s = new String(h);
      final Matcher d = Pattern.compile("'descr':\\s*'([^']+)'").matcher(s); if (!d.find()) throw new IOException("descr " + s); descr = d.group(1);
      final Matcher sh = Pattern.compile("\\((\\d+),\\s*(\\d+)\\)").matcher(s); if (!sh.find()) throw new IOException("shape " + s);
      rows = Integer.parseInt(sh.group(1)); cols = Integer.parseInt(sh.group(2)); off = hs + hl;
    }
  }
  static float[][] floats(final Path p) throws IOException {
    npy(p); if (!descr.equals("<f4")) throw new IOException("float32 expected: " + descr);
    final int n = rows, dim = cols; final float[][] out = new float[n][];
    try (FileChannel ch = FileChannel.open(p)) {
      final int chunk = 20000; final ByteBuffer b = ByteBuffer.allocate(chunk * dim * 4).order(ByteOrder.LITTLE_ENDIAN);
      for (int s = 0; s < n; s += chunk) {
        final int c = Math.min(chunk, n - s); b.clear(); b.limit(c * dim * 4); ch.read(b, off + (long) s * dim * 4); b.flip();
        for (int i = 0; i < c; i++) { final float[] r = new float[dim]; b.asFloatBuffer().get(r); b.position(b.position() + dim * 4); out[s + i] = r; }
      }
    }
    return out;
  }
  static int[][] ints(final Path p) throws IOException {
    npy(p); if (!descr.equals("<i4")) throw new IOException("int32 expected: " + descr);
    final int[][] g = new int[rows][cols];
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer b = ByteBuffer.allocate(rows * cols * 4).order(ByteOrder.LITTLE_ENDIAN); ch.read(b, off); b.flip();
      for (int i = 0; i < rows; i++) for (int j = 0; j < cols; j++) g[i][j] = b.getInt();
    }
    return g;
  }
  static String meta(final Path dir, final String key) throws IOException {
    final Matcher m = Pattern.compile("\"" + key + "\":\\s*\"?([A-Za-z0-9_.-]+)\"?").matcher(Files.readString(dir.resolve("meta.json"))); if (!m.find()) throw new IOException("meta " + key); return m.group(1);
  }
  static long vm(final String key) {
    try { for (final String l : Files.readAllLines(Paths.get("/proc/self/status"))) if (l.startsWith(key)) return Long.parseLong(l.replaceAll("\\D+", "")) / 1024; } catch (final IOException e) { }
    return -1;
  }
  static String q(final String s) { return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\""; }
  static String json(final Object... kv) {
    final StringBuilder sb = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) {
      if (i > 0) sb.append(','); sb.append(q(String.valueOf(kv[i]))).append(':'); final Object v = kv[i + 1];
      if (v instanceof Raw) sb.append(((Raw) v).s()); else if (v instanceof String) sb.append(q((String) v)); else if (v instanceof int[]) sb.append(Arrays.toString((int[]) v).replace(" ", "")); else sb.append(v);
    }
    return sb.append('}').toString();
  }
  static void emit(final String kind, final String arm, final String phase, final Object... kv) {
    final List<Object> all = new ArrayList<>(Arrays.asList("layer", "java", "kind", kind, "arm", arm, "rep", a.getOrDefault("rep", "a"), "phase", phase, "dataset", a.get("dataset"), "n", Integer.parseInt(a.get("n")), "dim", Integer.parseInt(a.get("dim"))));
    all.addAll(Arrays.asList(kv)); System.out.println("\nRESULT " + json(all.toArray()));
  }
  static String arg(final String k) { final String v = a.get(k); if (v == null) throw new IllegalArgumentException("missing --" + k); return v; }
  /** the question asked for query i: the fault of the A/A test asks replica b the next query's question */
  static int ask(final int i, final int nq) { return "aa".equals(System.getenv("QS_FAULT")) && "b".equals(a.getOrDefault("rep", "a")) ? (i + 1) % nq : i; }
  static Map<String, Long> files(final Path dir) throws IOException {
    final Map<String, Long> by = new TreeMap<>();
    try (var s = Files.walk(dir)) { for (final Path p : (Iterable<Path>) s.filter(Files::isRegularFile)::iterator) { final String n = p.getFileName().toString(); final String e = n.contains(".") ? n.substring(n.lastIndexOf('.') + 1) : "other"; by.merge(e, Files.size(p), Long::sum); } }
    return by;
  }
  static Raw filesJson(final Map<String, Long> f) { final List<Object> kv = new ArrayList<>(); f.forEach((k, v) -> { kv.add(k); kv.add(v); }); return new Raw(json(kv.toArray())); }
  record Raw(String s) { }
  static int[] ints(final String csv, final boolean allowD) { // "d" = option omitted = -1
    return Arrays.stream(csv.split(",")).mapToInt(s -> s.equals("d") ? -1 : Integer.parseInt(s)).toArray();
  }

  public static void main(final String[] args) throws Exception {
    for (int i = 1; i + 1 < args.length; i += 2) a.put(args[i].substring(2), args[i + 1]);
    final String mode = args[0]; final Path dir = Paths.get(arg("dir"));
    a.put("dataset", meta(dir, "dataset")); a.put("n", meta(dir, "n")); a.put("dim", meta(dir, "dim"));
    switch (mode) {
      case "arcade-build": arcadeBuild(dir); break;
      case "arcade-query": arcadeQuery(dir); break;
      case "jvector": jvector(dir); break;
      default: throw new IllegalArgumentException("mode " + mode);
    }
  }

  // ---------------------------------------------------------------- ArcadeDB through the Java API
  static String metadata(final String arm, final String sim, final int dim) {
    if (arm.equals("NONE") || arm.equals("INT8") || arm.equals("BINARY")) return "{\"dimensions\":" + dim + ",\"similarity\":\"" + sim + "\",\"quantization\":\"" + arm + "\"}";
    final Matcher m = Pattern.compile("PQ(\\d+)").matcher(arm); if (!m.matches()) throw new IllegalArgumentException("arm " + arm);
    return "{\"dimensions\":" + dim + ",\"similarity\":\"" + sim + "\",\"quantization\":\"PRODUCT\",\"pqSubspaces\":" + m.group(1) + ",\"pqClusters\":256}";
  }
  static void arcadeBuild(final Path dir) throws Exception {
    final String arm = arg("arm"); final Path dbdir = Paths.get(arg("db")); final int dim = Integer.parseInt(a.get("dim")), n = Integer.parseInt(a.get("n"));
    final String sim = meta(dir, "similarity"); final float[][] base = floats(dir.resolve("base.npy"));
    if (base.length != n) throw new IllegalStateException("rows " + base.length + " != meta n " + n);
    if (Files.exists(dbdir)) try (var s = Files.walk(dbdir)) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
    Files.createDirectories(dbdir.getParent());
    final Database db = new DatabaseFactory(dbdir.toString()).create();
    long created = 0;
    try {
      db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
      final long t0 = System.nanoTime();
      for (int s = 0; s < n; s += 5000) {
        db.begin();
        for (int i = s; i < Math.min(n, s + 5000); i++) { final MutableDocument d = db.newDocument("Doc"); d.set("id", (long) i); d.set("embedding", base[i]); d.save(); }
        db.commit();
      }
      final double loadS = (System.nanoTime() - t0) / 1e9;
      final long t1 = System.nanoTime();
      db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + metadata(arm, sim, dim));
      final double createS = (System.nanoTime() - t1) / 1e9; final long t2 = System.nanoTime();
      int built = 0;
      final DocumentType t = db.getSchema().getType("Doc");
      for (final Index idx : t.getAllIndexes(true)) {
        if (idx instanceof LSMVectorIndex) { ((LSMVectorIndex) idx).buildVectorGraphNow(); built++; }
        else if (idx instanceof TypeIndex) for (final Object sub : ((TypeIndex) idx).getSubIndexes()) if (sub instanceof LSMVectorIndex) { ((LSMVectorIndex) sub).buildVectorGraphNow(); built++; }
      }
      if (built == 0) throw new IllegalStateException("no LSMVectorIndex found");
      final double graphS = (System.nanoTime() - t2) / 1e9;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM Doc")) { created = ((Number) rs.next().getProperty("c")).longValue(); }
      if (created != n) throw new IllegalStateException("count " + created + " != " + n);
      emit("arcadedb", arm, "build", "metadata", metadata(arm, sim, dim), "load_s", Math.round(loadS * 100) / 100.0, "create_index_s", Math.round(createS * 100) / 100.0, "graph_s", Math.round(graphS * 100) / 100.0);
    } finally { db.close(); }
    final Map<String, Long> f = files(dbdir); long tot = 0; for (final long v : f.values()) tot += v;
    emit("arcadedb", arm, "buildfiles", "db_bytes", tot, "files", filesJson(f), "vmhwm_mb", vm("VmHWM"));
    System.out.println("BUILD ok");
  }

  static void arcadeQuery(final Path dir) throws Exception {
    final String arm = arg("arm"); final Path dbdir = Paths.get(arg("db"));
    final float[][] Q = floats(dir.resolve("q.npy")); final int[][] gt = ints(dir.resolve("gt.npy")); final int nq = Q.length;
    final int[] efs = ints(a.getOrDefault("efs", System.getenv().getOrDefault("QS_EFS", "0,20,50,100,200,400")), false);
    final int[] rrs = ints(a.getOrDefault("reranks", System.getenv().getOrDefault("QS_RERANKS", "d,0,5,10")), true);
    final boolean quantized = !arm.equals("NONE");   // a rerank option has no meaning for NONE: one column, option omitted
    final long tOpen = System.nanoTime();
    final Database db = new DatabaseFactory(dbdir.toString()).open();
    final double openS = (System.nanoTime() - tOpen) / 1e9;
    try {
      final String eng = String.valueOf(com.arcadedb.Constants.getVersion()) + "@" + String.valueOf(com.arcadedb.Constants.getBuildNumber()).substring(0, 10);
      emit("arcadedb", arm, "engine", "engine", eng);
      final long tWarm = System.nanoTime();
      run(db, Q, gt, 0, -1, nq, arm);   // warm-up: the first query loads the graph
      final double warmS = (System.nanoTime() - tWarm) / 1e9;
      // timing rows (#106, timed kit): reopen = open_s (database open) + first_query_s of the warm-up pass (nq queries, the first loads the graph); seconds, never recall
      emit("arcadedb", arm, "reopen", "open_s", Math.round(openS * 1000) / 1000.0, "warmup_s", Math.round(warmS * 1000) / 1000.0, "nq", nq);
      for (final int ef : efs) for (final int rr : quantized ? rrs : new int[] { -1 }) {
        final long tq = System.nanoTime();
        final int[] hits = run(db, Q, gt, ef, rr, nq, arm); long tot = 0; for (final int h : hits) tot += h;
        final double queryS = (System.nanoTime() - tq) / 1e9;
        emit("arcadedb", arm, "query", "query_s", Math.round(queryS * 1000) / 1000.0, "ef", ef, "rerank", rr < 0 ? "default" : String.valueOf(rr), "recall10", Math.round(100000.0 * tot / (K * (double) nq)) / 100000.0, "nq", nq, "hits", hits);
      }
      System.gc(); Thread.sleep(300); System.gc();
      final Runtime rt = Runtime.getRuntime(); long direct = -1;
      for (final BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) if (b.getName().equals("direct")) direct = b.getMemoryUsed() >> 20;
      final Map<String, Long> f = files(dbdir); long tot = 0; for (final long v : f.values()) tot += v;
      emit("arcadedb", arm, "mem", "heap_used_gc_mb", (rt.totalMemory() - rt.freeMemory()) >> 20, "direct_mb", direct, "vmhwm_mb", vm("VmHWM"), "db_bytes", tot, "files", filesJson(f));
    } finally { db.close(); }
    System.out.println("QUERY ok");
  }
  static int[] run(final Database db, final float[][] Q, final int[][] gt, final int ef, final int rr, final int nq, final String arm) {
    final List<String> opts = new ArrayList<>(); if (ef > 0) opts.add("efSearch: " + ef); if (rr >= 0) opts.add("rerank: " + rr);
    final String sql = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + (opts.isEmpty() ? "" : ", { " + String.join(", ", opts) + " }") + ")))";
    final int[] hits = new int[nq];
    for (int i = 0; i < nq; i++) {
      final int w = ask(i, nq); final Set<Integer> want = new HashSet<>(); for (int j = 0; j < K; j++) want.add(gt[i][j]);
      try (ResultSet rs = db.query("sql", sql, (Object) Q[w])) { while (rs.hasNext()) { final Result r = rs.next(); if (want.contains(((Number) r.getProperty("id")).intValue())) hits[i]++; } }
    }
    return hits;
  }

  // ---------------------------------------------------------------- jvector directly (the jar the engine ships)
  static void jvector(final Path dir) throws Exception {
    final String arm = arg("arm"); final Path work = Paths.get(arg("work")); Files.createDirectories(work);
    final VectorTypeSupport VTS = VectorizationProvider.getInstance().getVectorTypeSupport();
    final int[] efs = ints(a.getOrDefault("efs", System.getenv().getOrDefault("QS_EFS", "0,20,50,100,200,400")), false);
    final int[] rrs = ints(a.getOrDefault("reranks", System.getenv().getOrDefault("QS_JV_RERANKS", "0,5,10")), false);
    final VectorSimilarityFunction VSF = VectorSimilarityFunction.valueOf(meta(dir, "similarity"));
    final float[][] baseF = floats(dir.resolve("base.npy")); final float[][] qF = floats(dir.resolve("q.npy")); final int[][] gt = ints(dir.resolve("gt.npy"));
    final int n = baseF.length, dim = baseF[0].length, nq = qF.length;
    final List<VectorFloat<?>> base = new ArrayList<>(n); for (final float[] r : baseF) base.add(VTS.createFloatVector(r));
    final List<VectorFloat<?>> queries = new ArrayList<>(nq); for (final float[] r : qF) queries.add(VTS.createFloatVector(r));
    final Matcher sm = Pattern.compile("(FP32|BQ|PQ|NVQ)(\\d*)").matcher(arm); if (!sm.matches()) throw new IllegalArgumentException("arm " + arm);
    final String kindArm = sm.group(1); final int subs = sm.group(2).isEmpty() ? 0 : Integer.parseInt(sm.group(2));
    final int cpus = Runtime.getRuntime().availableProcessors();
    final long tBuild = System.nanoTime();   // timed kit (#106): build_s covers training, graph build and the write of the graph and codes
    final RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(base, dim);
    final ForkJoinPool pool = new ForkJoinPool(cpus);
    MutablePQVectors pqv = null; BQVectors bqv = null; BuildScoreProvider bsp;
    if (kindArm.equals("PQ") || kindArm.equals("NVQ")) {
      if (subs < 1 || dim % subs != 0) throw new IllegalArgumentException("subspaces must divide dim: " + subs + " " + dim);
      final int sample = Math.min(n, 128000); final List<VectorFloat<?>> train;
      if (sample >= n) train = base; else { final int[] ord = new Random(42).ints(0, n).distinct().limit(sample).toArray(); train = new ArrayList<>(sample); for (final int o : ord) train.add(base.get(o)); }
      final ProductQuantization pq = ProductQuantization.compute(new ListRandomAccessVectorValues(train, dim), subs, 256, true);
      pqv = new MutablePQVectors(pq); for (int i = 0; i < n; i++) pqv.encodeAndSet(i, base.get(i));
      bsp = BuildScoreProvider.pqBuildScoreProvider(VSF, pqv);
    } else {
      bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VSF);
      if (kindArm.equals("BQ")) bqv = (BQVectors) BinaryQuantization.compute(ravv, pool).encodeAll(ravv, pool);
    }
    final GraphIndexBuilder builder = new GraphIndexBuilder(bsp, dim, 32, 100, 1.2f, 1.2f, false, true, pool, pool);
    pool.submit(() -> IntStream.range(0, n).parallel().forEach(i -> builder.addGraphNode(i, base.get(i)))).join();
    pool.submit(builder::cleanup).join();
    final ImmutableGraphIndex graph = builder.getGraph();
    NVQuantization nvq = null;
    if (kindArm.equals("NVQ")) {
      final VectorFloat<?> mean = VTS.createFloatVector(dim); final double[] sum = new double[dim];
      for (final VectorFloat<?> v : base) for (int d = 0; d < dim; d++) sum[d] += v.get(d);
      for (int d = 0; d < dim; d++) mean.set(d, (float) (sum[d] / n));
      nvq = NVQuantization.create(mean, 2);
    }
    final Path gpath = work.resolve(arm + ".vecgraph"), ppath = work.resolve(arm + ".vecpq"); Files.deleteIfExists(gpath); Files.deleteIfExists(ppath);
    final NVQuantization nvqF = nvq;
    try (SimpleWriter w = new SimpleWriter(gpath)) {
      final OnDiskSequentialGraphIndexWriter.Builder wb = new OnDiskSequentialGraphIndexWriter.Builder(graph, w);
      final Map<FeatureId, IntFunction<Feature.State>> st = new HashMap<>();
      if (nvqF != null) { wb.with(new NVQ(nvqF)); st.put(FeatureId.NVQ_VECTORS, o -> new NVQ.State(nvqF.encode(base.get(o)))); }
      else { wb.with(new InlineVectors(0)); final VectorFloat<?> empty = VTS.createFloatVector(0); st.put(FeatureId.INLINE_VECTORS, o -> new InlineVectors.State(empty)); }
      try (OnDiskSequentialGraphIndexWriter iw = wb.build()) { iw.write(st); }
    }
    long codes = 0;
    if (pqv != null) { try (SimpleWriter pw = new SimpleWriter(ppath)) { pqv.write(pw); } codes = Files.size(ppath); }
    if (bqv != null) codes = (long) n * ((dim + 63) / 64) * 8;
    final double buildS = (System.nanoTime() - tBuild) / 1e9;
    System.gc(); System.gc(); final Runtime rt = Runtime.getRuntime();
    emit("jvector", arm, "build", "build_s", Math.round(buildS * 100) / 100.0, "cpus", cpus, "graph_bytes", Files.size(gpath), "codes_bytes", codes, "nvq_bytes", nvq == null ? 0 : (long) nvq.compressedVectorSize() * n, "fp32_bytes", (long) n * dim * 4,
        "heap_used_gc_mb", (rt.totalMemory() - rt.freeMemory()) >> 20, "vmhwm_mb", vm("VmHWM"), "jvector", String.valueOf(GraphIndexBuilder.class.getPackage().getImplementationVersion()));
    final long tLoad = System.nanoTime();
    final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(gpath));
    final double openS = (System.nanoTime() - tLoad) / 1e9;
    final boolean exact = kindArm.equals("FP32");
    final MutablePQVectors pqvF = pqv; final BQVectors bqvF = bqv;
    // one pass of nq queries at (efEff, rr): the hits per query; used for the warm-up pass after the reopen and for every measured setting
    final BiFunction<Integer, Integer, int[]> pass = (efEff, rr) -> {
      final int rerankK = Math.max(K * Math.max(rr, 1), efEff); final int[] hits = new int[nq];
      try (GraphSearcher s = new GraphSearcher(disk)) {
        for (int qi = 0; qi < nq; qi++) {
          final VectorFloat<?> qv = queries.get(ask(qi, nq));
          final ScoreFunction.ExactScoreFunction fp = o -> VSF.compare(qv, base.get(o));
          final SearchScoreProvider ssp;
          if (exact) ssp = new DefaultSearchScoreProvider(fp);
          else {
            final ScoreFunction.ApproximateScoreFunction approx = pqvF != null ? pqvF.precomputedScoreFunctionFor(qv, VSF) : bqvF.precomputedScoreFunctionFor(qv, VSF);
            if (rr == 0) ssp = new DefaultSearchScoreProvider(approx);
            else ssp = new DefaultSearchScoreProvider(approx, kindArm.equals("NVQ") ? ((OnDiskGraphIndex.View) s.getView()).rerankerFor(qv, VSF) : fp);
          }
          final SearchResult r;
          try { r = s.search(ssp, K, rerankK, 0.0f, 0.0f, Bits.ALL); } catch (final Exception e) { throw new RuntimeException(e); }
          final Set<Integer> want = new HashSet<>(); for (int j = 0; j < K; j++) want.add(gt[qi][j]);
          for (final SearchResult.NodeScore ns : r.getNodes()) if (want.contains(ns.node)) hits[qi]++;
        }
      } catch (final Exception e) { throw new RuntimeException(e); }
      return hits;
    };
    // the warm-up pass after the reopen (loads the graph and the codes), timed apart from the measured sweep; NVQ has no rerank 0, so it warms at the first rerank above 0
    final long tWarm = System.nanoTime();
    int rrWarm = exact ? 0 : rrs[0]; if (kindArm.equals("NVQ") && rrWarm == 0) { rrWarm = 5; for (final int x : rrs) if (x > 0) { rrWarm = x; break; } }
    pass.apply(efs[0] != 0 ? efs[0] : 20, rrWarm);
    emit("jvector", arm, "reopen", "open_s", Math.round(openS * 1000) / 1000.0, "warmup_s", Math.round((System.nanoTime() - tWarm) / 1e6) / 1000.0, "nq", nq);
    for (final int ef : efs) {
      final int efEff = ef != 0 ? ef : 20;   // the engine's default beam at 10,000 vectors or more
      for (final int rr : exact ? new int[] { 0 } : rrs) {
        if (kindArm.equals("NVQ") && rr == 0) continue;   // NVQ is a re-ranker: no scores-alone setting
        final long tq = System.nanoTime();
        final int[] hits = pass.apply(efEff, rr); final int rerankK = Math.max(K * Math.max(rr, 1), efEff);
        final double queryS = (System.nanoTime() - tq) / 1e9;
        long tot = 0; for (final int h : hits) tot += h;
        emit("jvector", arm, "query", "query_s", Math.round(queryS * 1000) / 1000.0, "ef", ef, "rerank", String.valueOf(rr), "rerankK", rerankK, "recall10", Math.round(100000.0 * tot / (K * (double) nq)) / 100000.0, "nq", nq, "hits", hits);
      }
    }
    System.gc(); System.gc();
    emit("jvector", arm, "mem", "heap_used_gc_mb", (rt.totalMemory() - rt.freeMemory()) >> 20, "vmhwm_mb", vm("VmHWM"), "graph_bytes", Files.size(gpath), "codes_bytes", codes);
    System.out.println("JV ok");
    pool.shutdown();
  }
}
