// REMOVE WHEN: the quant-matrix verdicts are read and written into DECISIONS.md.
// JvBuildMem: jvector DIRECTLY (the 4.0.1 jar of the engine), no ArcadeDB. Builds one index over the first N SIFT train vectors with ArcadeDB's PRODUCT settings (graph M 32, beam 100, overflow 1.2, alpha 1.2, no hierarchy,
// built on PQ scores; PQ 32 x 256, centred globally, trained on a fixed-seed sample of 128,000), writes the graph file and the PQ codes file, and measures recall@10 against the exact neighbours.
//   --arm PQ   graph file with InlineVectors(0) (topology only, what ArcadeDB writes), PQ codes file; walk on the resident PQ codes, re-rank on the fp32 vectors (ArcadeDB: the records)
//   --arm NVQ  graph file with the NVQ feature (jvector NVQuantization.create(mean, 2), 8 bits), PQ codes file; walk on the resident PQ codes, re-rank with jvector's view.rerankerFor on the NVQ vectors in the nodes
// NVQ is NOT reachable through ArcadeDB today (unfiled draft repros/nvq-fusedpq-20261022). Untimed: no speed figure is derived. Memory is measured by memwatch.py around this process (RSS, cgroup) and by the GC log (-Xlog:gc).
// Prints PHASE lines (wall epoch + JVM uptime, for the windows of the memory summary), SIZE, RES (recall per rerankK) and "JV ok".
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
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.ForkJoinPool;
import java.util.function.IntFunction;
import java.util.regex.*;
import java.util.stream.IntStream;

public class JvBuildMem {
  static final VectorTypeSupport VTS = VectorizationProvider.getInstance().getVectorTypeSupport();
  static final VectorSimilarityFunction VSF = VectorSimilarityFunction.EUCLIDEAN;
  static int rows, cols; static long off; static String descr;

  static void phase(final String name) {
    System.out.printf("PHASE %s %.3f %d%n", name, System.currentTimeMillis() / 1000.0, ManagementFactory.getRuntimeMXBean().getUptime());
    System.out.flush();
  }

  static void npyHeader(final Path p) throws IOException {
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer b = ByteBuffer.allocate(512).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(b, 0); b.flip();
      final int major = b.get(6);
      final int hl = major == 1 ? (b.getShort(8) & 0xffff) : b.getInt(8);
      final int hs = major == 1 ? 10 : 12;
      final byte[] h = new byte[hl]; b.position(hs); b.get(h);
      final String s = new String(h);
      final Matcher d = Pattern.compile("'descr':\\s*'([^']+)'").matcher(s); if (!d.find()) throw new IOException("descr " + s);
      descr = d.group(1);
      final Matcher sh = Pattern.compile("\\((\\d+),\\s*(\\d+)\\)").matcher(s); if (!sh.find()) throw new IOException("shape " + s);
      rows = Integer.parseInt(sh.group(1)); cols = Integer.parseInt(sh.group(2)); off = hs + hl;
    }
  }

  static List<VectorFloat<?>> floats(final Path p, final int max) throws IOException {
    npyHeader(p);
    if (!descr.equals("<f4")) throw new IOException("float32 expected: " + descr);
    final int n = Math.min(rows, max), dim = cols;
    final List<VectorFloat<?>> out = new ArrayList<>(n);
    try (FileChannel ch = FileChannel.open(p)) {
      final int chunk = 20000;
      final ByteBuffer b = ByteBuffer.allocate(chunk * dim * 4).order(ByteOrder.LITTLE_ENDIAN);
      for (int s = 0; s < n; s += chunk) {
        final int c = Math.min(chunk, n - s);
        b.clear(); b.limit(c * dim * 4); ch.read(b, off + (long) s * dim * 4); b.flip();
        for (int i = 0; i < c; i++) { final float[] r = new float[dim]; b.asFloatBuffer().get(r); b.position(b.position() + dim * 4); out.add(VTS.createFloatVector(r)); }
      }
    }
    return out;
  }

  static int[][] gtFile(final Path p) throws IOException {
    npyHeader(p);
    final int bytes = descr.equals("<i4") ? 4 : descr.equals("<i8") ? 8 : -1; if (bytes < 0) throw new IOException("gt dtype " + descr);
    final int[][] g = new int[rows][cols];
    try (FileChannel ch = FileChannel.open(p)) {
      final ByteBuffer b = ByteBuffer.allocate(rows * cols * bytes).order(ByteOrder.LITTLE_ENDIAN); ch.read(b, off); b.flip();
      for (int i = 0; i < rows; i++) for (int j = 0; j < cols; j++) g[i][j] = bytes == 4 ? b.getInt() : (int) b.getLong();
    }
    return g;
  }

  static int[][] bruteForce(final List<VectorFloat<?>> base, final List<VectorFloat<?>> q, final int k) {
    final int[][] g = new int[q.size()][k];
    for (int qi = 0; qi < q.size(); qi++) {
      final float[] d = new float[base.size()]; final Integer[] idx = new Integer[base.size()];
      for (int i = 0; i < d.length; i++) { d[i] = -VSF.compare(q.get(qi), base.get(i)); idx[i] = i; }   // EUCLIDEAN compare = 1/(1+d2): larger is nearer
      Arrays.sort(idx, Comparator.comparingDouble(i -> d[i]));
      for (int j = 0; j < k; j++) g[qi][j] = idx[j];
    }
    return g;
  }

  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>();
    for (int i = 0; i + 1 < args.length; i += 2) a.put(args[i].substring(2), args[i + 1]);
    final String arm = a.getOrDefault("arm", "PQ"); final int n = Integer.parseInt(a.getOrDefault("n", "1000000"));
    final int nq = Integer.parseInt(a.getOrDefault("nq", "1000")); final Path work = Paths.get(a.get("work"));
    Files.createDirectories(work);
    final int cpus = Runtime.getRuntime().availableProcessors();
    System.out.printf("INFO jvector-direct arm=%s n=%d cpus=%d maxHeapMB=%d jvector=4.0.1 java=%s%n", arm, n, cpus, Runtime.getRuntime().maxMemory() >> 20, System.getProperty("java.version"));
    phase("load_start");
    final List<VectorFloat<?>> base = floats(Paths.get(a.get("data"), "sift_train.npy"), n);
    final int dim = cols; final int size = base.size();
    final List<VectorFloat<?>> queries = floats(Paths.get(a.get("q"), "q_timed.npy"), nq);
    final int[][] gt = a.containsKey("gt") && size == 1_000_000 ? gtFile(Paths.get(a.get("gt"))) : bruteForce(base, queries, 10);
    phase("load_end");
    final RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(base, dim);

    phase("index_start");
    // PQ: fixed-seed sample of min(N, 128000) vectors, 32 subspaces, 256 clusters, centred globally (ArcadeDB defaults)
    final int sample = Math.min(size, 128000);
    final List<VectorFloat<?>> train;
    if (sample >= size) train = base; else {
      final int[] ord = new Random(42).ints(0, size).distinct().limit(sample).toArray(); train = new ArrayList<>(sample); for (final int o : ord) train.add(base.get(o));
    }
    final int subspaces = Math.min(32, dim);
    final ProductQuantization pq = ProductQuantization.compute(new ListRandomAccessVectorValues(train, dim), subspaces, 256, true);
    final MutablePQVectors pqv = new MutablePQVectors(pq);
    for (int i = 0; i < size; i++) pqv.encodeAndSet(i, base.get(i));
    phase("pq_done");
    final ForkJoinPool pool = new ForkJoinPool(cpus);
    final GraphIndexBuilder builder = new GraphIndexBuilder(BuildScoreProvider.pqBuildScoreProvider(VSF, pqv), dim, 32, 100, 1.2f, 1.2f, false, true, pool, pool);
    pool.submit(() -> IntStream.range(0, size).parallel().forEach(i -> builder.addGraphNode(i, base.get(i)))).join();
    pool.submit(builder::cleanup).join();
    final ImmutableGraphIndex graph = builder.getGraph();
    phase("graph_done");
    NVQuantization nvq = null;
    if (arm.equals("NVQ")) {
      final VectorFloat<?> mean = VTS.createFloatVector(dim);
      final double[] sum = new double[dim];
      for (final VectorFloat<?> v : base) for (int d = 0; d < dim; d++) sum[d] += v.get(d);
      for (int d = 0; d < dim; d++) mean.set(d, (float) (sum[d] / size));
      nvq = NVQuantization.create(mean, dim <= 3 ? 1 : 2);
    }
    final Path gpath = work.resolve(arm + ".vecgraph"), ppath = work.resolve(arm + ".vecpq");
    Files.deleteIfExists(gpath); Files.deleteIfExists(ppath);
    final NVQuantization nvqF = nvq;
    try (SimpleWriter w = new SimpleWriter(gpath)) {
      final OnDiskSequentialGraphIndexWriter.Builder wb = new OnDiskSequentialGraphIndexWriter.Builder(graph, w);
      final Map<FeatureId, IntFunction<Feature.State>> st = new HashMap<>();
      if (nvqF != null) { wb.with(new NVQ(nvqF)); st.put(FeatureId.NVQ_VECTORS, o -> new NVQ.State(nvqF.encode(base.get(o)))); }
      else { wb.with(new InlineVectors(0)); final VectorFloat<?> empty = VTS.createFloatVector(0); st.put(FeatureId.INLINE_VECTORS, o -> new InlineVectors.State(empty)); }
      try (OnDiskSequentialGraphIndexWriter iw = wb.build()) { iw.write(st); }
    }
    try (SimpleWriter pw = new SimpleWriter(ppath)) { pqv.write(pw); }
    phase("index_end");
    System.gc(); System.gc();
    final Runtime rt = Runtime.getRuntime();
    System.out.printf("INFO heap_after_gc_mb %.1f%n", (rt.totalMemory() - rt.freeMemory()) / 1048576.0);
    System.out.printf("SIZE arm=%s graph_bytes=%d pq_bytes=%d total_bytes=%d nvq_bytes_per_node=%d nvq_bytes_total=%d fp32_bytes=%d%n", arm, Files.size(gpath), Files.size(ppath),
        Files.size(gpath) + Files.size(ppath), nvq == null ? 0 : nvq.compressedVectorSize(), nvq == null ? 0 : (long) nvq.compressedVectorSize() * size, (long) size * dim * 4);

    // search: fresh reader over the written file (what a reopened index walks)
    final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(gpath));
    System.out.printf("INFO features=%s nodes=%d%n", disk.getFeatureSet(), disk.size());
    phase("search_start");
    for (final int rerankK : new int[] {100, 200, 400}) {
      long hit = 0;
      try (GraphSearcher s = new GraphSearcher(disk)) {
        for (int qi = 0; qi < queries.size(); qi++) {
          final VectorFloat<?> q = queries.get(qi);
          final ScoreFunction.ApproximateScoreFunction approx = pqv.precomputedScoreFunctionFor(q, VSF);
          final ScoreFunction.ExactScoreFunction rr = nvq != null ? ((OnDiskGraphIndex.View) s.getView()).rerankerFor(q, VSF) : (o -> VSF.compare(q, base.get(o)));
          final SearchResult r = s.search(new DefaultSearchScoreProvider(approx, rr), 10, rerankK, 0.0f, 0.0f, Bits.ALL);
          final Set<Integer> want = new HashSet<>(); for (int j = 0; j < 10; j++) want.add(gt[qi][j]);
          for (final SearchResult.NodeScore ns : r.getNodes()) if (want.contains(ns.node)) hit++;
        }
      }
      System.out.printf("RES arm=%s n=%d queries=%d rerankK=%d recall10=%.5f%n", arm, size, queries.size(), rerankK, hit / (10.0 * queries.size()));
    }
    phase("search_end");
    System.out.println("JV ok");
  }
}
