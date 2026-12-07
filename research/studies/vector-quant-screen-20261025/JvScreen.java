// JvScreen: jvector 4.0.1 DIRECTLY (the jar the pinned ArcadeDB wheel ships), no ArcadeDB, for the quantization screen. UNTIMED: seconds are information only.
// Same graph parameters as LSMVectorIndex (read from the source, main cec5eb8a19): M (maxConnections) 32, beamWidth 100, neighborOverflowFactor 1.2, alphaDiversityRelaxation 1.2,
// addHierarchy false, concurrent updates true, one ForkJoinPool for SIMD and parallel work; PQ: 256 clusters, centred globally, trained on a fixed-seed random sample of
// min(N, 128000) vectors; the graph file is written with InlineVectors(0) (topology only, as ArcadeDB writes it).
//   --arm FP32  graph built on exact scores, walk on exact fp32 (= ArcadeDB NONE)
//   --arm PQ    --sub S: graph built on PQ scores (BuildScoreProvider.pqBuildScoreProvider, = ArcadeDB PRODUCT), walk on resident PQ codes; R = 0: PQ scores alone, R > 0: re-rank on fp32
//   --arm BQ    graph built on exact scores, walk on resident BinaryQuantization codes (hamming), R = 0: BQ scores alone, R > 0: overquery max(10 R, E) candidates re-ranked on fp32
//   --arm NVQ   --sub S: the PQ graph and PQ walk of the PQ arm, but the nodes of the graph file carry NVQ vectors (NVQuantization.create(mean, 2), 8 bits) and the re-rank
//               uses view.rerankerFor (jvector's intended on-disk use); R = 0 is not defined (NVQ is a re-ranker)
// Search: rerankK = max(10 * max(R, 1), E) as ArcadeDB's PRODUCT path (k * rerankOversample vs efSearch); E = 0 means "unset": ArcadeDB's default beam, 100 below 10,000 vectors, else 20.
// Output: one `RESULT {json}` per (E, R) and a mem row. Usage: java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx.. -cp classes:jars JvScreen
//   --arm A --dir DATASETDIR --work WORKDIR [--sub S] [--efs 0,20,..] [--rerank 0,10]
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
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.ForkJoinPool;
import java.util.function.IntFunction;
import java.util.regex.*;
import java.util.stream.IntStream;

public class JvScreen {
  static final VectorTypeSupport VTS = VectorizationProvider.getInstance().getVectorTypeSupport();
  static int rows, cols; static long off; static String descr;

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
  static List<VectorFloat<?>> floats(final Path p) throws IOException {
    npy(p); if (!descr.equals("<f4")) throw new IOException("float32 expected: " + descr);
    final int n = rows, dim = cols; final List<VectorFloat<?>> out = new ArrayList<>(n);
    try (FileChannel ch = FileChannel.open(p)) {
      final int chunk = 20000; final ByteBuffer b = ByteBuffer.allocate(chunk * dim * 4).order(ByteOrder.LITTLE_ENDIAN);
      for (int s = 0; s < n; s += chunk) {
        final int c = Math.min(chunk, n - s); b.clear(); b.limit(c * dim * 4); ch.read(b, off + (long) s * dim * 4); b.flip();
        for (int i = 0; i < c; i++) { final float[] r = new float[dim]; b.asFloatBuffer().get(r); b.position(b.position() + dim * 4); out.add(VTS.createFloatVector(r)); }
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
  static long vmHwmMb() {
    try { for (final String l : Files.readAllLines(Paths.get("/proc/self/status"))) if (l.startsWith("VmHWM")) return Long.parseLong(l.replaceAll("\\D+", "")) / 1024; } catch (final IOException e) { }
    return -1;
  }
  static String json(final Object... kv) {
    final StringBuilder sb = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) { if (i > 0) sb.append(','); sb.append('"').append(kv[i]).append("\":"); final Object v = kv[i + 1]; sb.append(v instanceof String ? "\"" + v + "\"" : String.valueOf(v)); }
    return sb.append('}').toString();
  }

  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>(); for (int i = 0; i + 1 < args.length; i += 2) a.put(args[i].substring(2), args[i + 1]);
    final String arm = a.getOrDefault("arm", "FP32"); final Path dir = Paths.get(a.get("dir")), work = Paths.get(a.get("work")); Files.createDirectories(work);
    final int[] efs = Arrays.stream(a.getOrDefault("efs", "0,20,50,100,200,400").split(",")).mapToInt(Integer::parseInt).toArray();
    final int[] rrs = Arrays.stream(a.getOrDefault("rerank", arm.equals("FP32") ? "0" : arm.equals("NVQ") ? "5,10" : "0,5,10").split(",")).mapToInt(Integer::parseInt).toArray();
    final VectorSimilarityFunction VSF = VectorSimilarityFunction.valueOf(meta(dir, "similarity"));
    final String dataset = meta(dir, "dataset");
    final List<VectorFloat<?>> base = floats(dir.resolve("base.npy")); final int dim = cols, n = base.size();
    final List<VectorFloat<?>> queries = floats(dir.resolve("q.npy")); final int[][] gt = ints(dir.resolve("gt.npy"));
    final int subs = Integer.parseInt(a.getOrDefault("sub", "0")); final String name = arm.equals("FP32") || arm.equals("BQ") ? arm : arm + subs;
    final int cpus = Runtime.getRuntime().availableProcessors();
    System.out.printf("INFO jvector-direct arm=%s dataset=%s n=%d dim=%d sim=%s cpus=%d maxHeapMB=%d jvector=4.0.1 java=%s vectorization=%s%n", name, dataset, n, dim, VSF, cpus,
        Runtime.getRuntime().maxMemory() >> 20, System.getProperty("java.version"), VectorizationProvider.getInstance().getClass().getSimpleName());
    final RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(base, dim);
    final ForkJoinPool pool = new ForkJoinPool(cpus);

    // ---- quantizers and the build score provider
    final long t0 = System.nanoTime();
    MutablePQVectors pqv = null; BQVectors bqv = null; BuildScoreProvider bsp;
    if (arm.equals("PQ") || arm.equals("NVQ")) {
      final int sample = Math.min(n, 128000); final List<VectorFloat<?>> train;
      if (sample >= n) train = base; else { final int[] ord = new Random(42).ints(0, n).distinct().limit(sample).toArray(); train = new ArrayList<>(sample); for (final int o : ord) train.add(base.get(o)); }
      if (subs < 1 || dim % subs != 0) throw new IllegalArgumentException("--sub must divide dim: " + subs + " " + dim);
      final ProductQuantization pq = ProductQuantization.compute(new ListRandomAccessVectorValues(train, dim), subs, 256, true);
      pqv = new MutablePQVectors(pq); for (int i = 0; i < n; i++) pqv.encodeAndSet(i, base.get(i));
      bsp = BuildScoreProvider.pqBuildScoreProvider(VSF, pqv);
    } else {
      bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VSF);
      if (arm.equals("BQ")) bqv = (BQVectors) BinaryQuantization.compute(ravv, pool).encodeAll(ravv, pool);
    }
    // ---- graph (the engine's constructor call, parameter for parameter)
    final GraphIndexBuilder builder = new GraphIndexBuilder(bsp, dim, 32, 100, 1.2f, 1.2f, false, true, pool, pool);
    pool.submit(() -> IntStream.range(0, n).parallel().forEach(i -> builder.addGraphNode(i, base.get(i)))).join();
    pool.submit(builder::cleanup).join();
    final ImmutableGraphIndex graph = builder.getGraph();
    NVQuantization nvq = null;
    if (arm.equals("NVQ")) {
      final VectorFloat<?> mean = VTS.createFloatVector(dim); final double[] sum = new double[dim];
      for (final VectorFloat<?> v : base) for (int d = 0; d < dim; d++) sum[d] += v.get(d);
      for (int d = 0; d < dim; d++) mean.set(d, (float) (sum[d] / n));
      nvq = NVQuantization.create(mean, 2);
    }
    final Path gpath = work.resolve(name + ".vecgraph"), ppath = work.resolve(name + ".vecpq"); Files.deleteIfExists(gpath); Files.deleteIfExists(ppath);
    final NVQuantization nvqF = nvq;
    try (SimpleWriter w = new SimpleWriter(gpath)) {
      final OnDiskSequentialGraphIndexWriter.Builder wb = new OnDiskSequentialGraphIndexWriter.Builder(graph, w);
      final Map<FeatureId, IntFunction<Feature.State>> st = new HashMap<>();
      if (nvqF != null) { wb.with(new NVQ(nvqF)); st.put(FeatureId.NVQ_VECTORS, o -> new NVQ.State(nvqF.encode(base.get(o)))); }
      else { wb.with(new InlineVectors(0)); final VectorFloat<?> empty = VTS.createFloatVector(0); st.put(FeatureId.INLINE_VECTORS, o -> new InlineVectors.State(empty)); }
      try (OnDiskSequentialGraphIndexWriter iw = wb.build()) { iw.write(st); }
    }
    long codesBytes = 0;
    if (pqv != null) { try (SimpleWriter pw = new SimpleWriter(ppath)) { pqv.write(pw); } codesBytes = Files.size(ppath); }
    if (bqv != null) codesBytes = (long) n * ((dim + 63) / 64) * 8;
    final double buildS = (System.nanoTime() - t0) / 1e9;
    System.gc(); System.gc();
    final Runtime rt = Runtime.getRuntime(); final long heapMb = (rt.totalMemory() - rt.freeMemory()) >> 20;
    final long graphBytes = Files.size(gpath), fp32Bytes = (long) n * dim * 4;
    System.out.printf("RESULT %s%n", json("engine", "jvector", "phase", "build", "arm", name, "dataset", dataset, "n", n, "dim", dim, "build_s", Math.round(buildS * 10) / 10.0, "graph_bytes", graphBytes,
        "codes_bytes", codesBytes, "nvq_bytes", nvq == null ? 0 : (long) nvq.compressedVectorSize() * n, "fp32_bytes", fp32Bytes, "heap_used_gc_mb", heapMb, "vmhwm_mb", vmHwmMb()));

    // ---- search: a fresh reader over the written graph file (what a reopened index walks)
    final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(gpath));
    for (final int ef : efs) {
      final int efEff = ef != 0 ? ef : (n < 10_000 ? 100 : 20);
      for (final int rr : rrs) {
        if (arm.equals("NVQ") && rr == 0) continue;
        final int rerankK = Math.max(10 * Math.max(rr, 1), efEff); long hit = 0; final long ts = System.nanoTime();
        try (GraphSearcher s = new GraphSearcher(disk)) {
          for (int qi = 0; qi < queries.size(); qi++) {
            final VectorFloat<?> q = queries.get(qi);
            final ScoreFunction.ExactScoreFunction fp = o -> VSF.compare(q, base.get(o));
            final SearchScoreProvider ssp;
            if (arm.equals("FP32")) ssp = new DefaultSearchScoreProvider(fp);
            else {
              final ScoreFunction.ApproximateScoreFunction approx = pqv != null ? pqv.precomputedScoreFunctionFor(q, VSF) : bqv.precomputedScoreFunctionFor(q, VSF);
              if (rr == 0) ssp = new DefaultSearchScoreProvider(approx);
              else ssp = new DefaultSearchScoreProvider(approx, arm.equals("NVQ") ? ((OnDiskGraphIndex.View) s.getView()).rerankerFor(q, VSF) : fp);
            }
            final SearchResult r = s.search(ssp, 10, rerankK, 0.0f, 0.0f, Bits.ALL);
            final Set<Integer> want = new HashSet<>(); for (int j = 0; j < 10; j++) want.add(gt[qi][j]);
            for (final SearchResult.NodeScore ns : r.getNodes()) if (want.contains(ns.node)) hit++;
          }
        }
        System.out.printf("RESULT %s%n", json("engine", "jvector", "phase", "query", "arm", name, "dataset", dataset, "n", n, "dim", dim, "ef", ef, "ef_eff", efEff, "rerank", rr, "rerankK", rerankK,
            "recall10", Math.round(100000.0 * hit / (10.0 * queries.size())) / 100000.0, "nq", queries.size(), "info_total_s", Math.round((System.nanoTime() - ts) / 1e7) / 100.0));
      }
    }
    System.gc(); System.gc();
    System.out.printf("RESULT %s%n", json("engine", "jvector", "phase", "mem", "arm", name, "dataset", dataset, "n", n, "dim", dim, "heap_used_gc_mb", (rt.totalMemory() - rt.freeMemory()) >> 20, "vmhwm_mb", vmHwmMb(),
        "graph_bytes", graphBytes, "codes_bytes", codesBytes));
    System.out.println("JV ok");
    pool.shutdown();
  }
}
