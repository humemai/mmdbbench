import io.github.jbellis.jvector.disk.ReaderSupplierFactory;
import io.github.jbellis.jvector.disk.SimpleWriter;
import io.github.jbellis.jvector.graph.GraphIndexBuilder;
import io.github.jbellis.jvector.graph.GraphSearcher;
import io.github.jbellis.jvector.graph.ImmutableGraphIndex;
import io.github.jbellis.jvector.graph.ListRandomAccessVectorValues;
import io.github.jbellis.jvector.graph.RandomAccessVectorValues;
import io.github.jbellis.jvector.graph.SearchResult;
import io.github.jbellis.jvector.graph.disk.OnDiskGraphIndex;
import io.github.jbellis.jvector.graph.disk.OnDiskSequentialGraphIndexWriter;
import io.github.jbellis.jvector.graph.disk.feature.Feature;
import io.github.jbellis.jvector.graph.disk.feature.FeatureId;
import io.github.jbellis.jvector.graph.disk.feature.InlineVectors;
import io.github.jbellis.jvector.graph.similarity.BuildScoreProvider;
import io.github.jbellis.jvector.graph.similarity.DefaultSearchScoreProvider;
import io.github.jbellis.jvector.graph.similarity.ScoreFunction;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;
import org.apache.lucene.codecs.Codec;
import org.apache.lucene.codecs.KnnVectorsFormat;
import org.apache.lucene.codecs.KnnVectorsReader;
import org.apache.lucene.codecs.KnnVectorsWriter;
import org.apache.lucene.codecs.hnsw.FlatVectorScorerUtil;
import org.apache.lucene.codecs.hnsw.FlatVectorsScorer;
import org.apache.lucene.codecs.hnsw.HnswGraphProvider;
import org.apache.lucene.codecs.lucene104.Lucene104Codec;
import org.apache.lucene.codecs.lucene99.Lucene99HnswVectorsFormat;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.KnnFloatVectorField;
import org.apache.lucene.index.CodecReader;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.FloatVectorValues;
import org.apache.lucene.index.IndexWriter;
import org.apache.lucene.index.IndexWriterConfig;
import org.apache.lucene.index.LeafReader;
import org.apache.lucene.index.LeafReaderContext;
import org.apache.lucene.index.SegmentReadState;
import org.apache.lucene.index.SegmentWriteState;
import org.apache.lucene.index.SerialMergeScheduler;
import org.apache.lucene.index.TieredMergePolicy;
import org.apache.lucene.search.AcceptDocs;
import org.apache.lucene.search.IndexSearcher;
import org.apache.lucene.search.KnnFloatVectorQuery;
import org.apache.lucene.search.ScoreDoc;
import org.apache.lucene.search.TopDocs;
import org.apache.lucene.search.TopKnnCollector;
import org.apache.lucene.search.knn.KnnCollectorManager;
import org.apache.lucene.store.MMapDirectory;
import org.apache.lucene.util.hnsw.HnswGraph;
import org.apache.lucene.util.hnsw.HnswGraphSearcher;
import org.apache.lucene.util.hnsw.RandomVectorScorer;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.ForkJoinPool;
import java.util.function.IntFunction;
import java.util.stream.IntStream;
import java.util.stream.Stream;

/**
 * Standalone repro: what does one fp32 similarity computation cost in a jvector search, compared with Lucene's HNSW search over the same vectors?
 * No other code is needed: two jars from Maven Central (jvector 4.0.1, lucene-core 10.5.2) and their dependencies. See README.md in this folder.
 *
 * Run (JDK 21 or 25):  java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx4g -cp "JARS" JvectorLuceneWork.java base.fvecs query.fvecs [options]
 *   --n N          use the first N base vectors (default all)          --nq Q       use the first Q queries (default all)
 *   --ef E         beam width of the search for both engines (default 50)
 *   --work DIR     where the jvector graph file and the Lucene index are written (default ./work)
 *   --phase P      all (default) | build | work | time | micro. build writes into --work; work, time and micro reopen what build wrote (each phase is meant to be its own JVM, like a JMH fork)
 *   --path P       with --phase time: jv-cos | jv-dot | lu-searcher | lu-direct     --warm W / --passes K: warm-up and measured passes over the queries (default 3 and 7)
 *
 * What it builds (matching the arms of our benchmark, vq.JvArm and vq.LuArm):
 *   jvector: GraphIndexBuilder(M 32, beamWidth 100, neighborOverflow 1.2, alpha 1.2, addHierarchy false, refineFinalGraph true), written with InlineVectors(0) (topology only) and reopened with OnDiskGraphIndex.load.
 *            Search: GraphSearcher.search over that graph, the fp32 vectors on the Java heap, scored through an ExactScoreFunction that calls VectorSimilarityFunction.COSINE.compare.
 *   Lucene:  Lucene99HnswVectorsFormat(maxConn 32, beamWidth 100), DOT_PRODUCT, one segment (forceMerge(1)), non-compound, serial merge, the vectors read from the mapped .vec file.
 * Vectors are normalised to unit length on reading (so COSINE and DOT_PRODUCT rank alike). Exit code 3 when a CHECK fails.
 */
public final class JvectorLuceneWork {
  private JvectorLuceneWork() { }

  static final int M = 32, BEAM = 100;
  static final float OVERFLOW = 1.2f, ALPHA = 1.2f;
  static final String F = "v";
  static final VectorTypeSupport VTS = VectorizationProvider.getInstance().getVectorTypeSupport();
  static volatile Object sink;
  static volatile float fsink;
  static int failed = 0, checks = 0;
  /** values collected for the DERIVED lines of phase all */
  static final Map<String, Double> R = new HashMap<>();

  // ------------------------------------------------------------------ small helpers
  static String f(final double v, final int d) { return String.format(Locale.ROOT, "%." + d + "f", v); }

  static void check(final String name, final boolean ok, final String detail) {
    checks++;
    if (!ok) failed++;
    System.out.println("CHECK " + name + (ok ? " OK " : " FAIL ") + detail);
  }

  static double pct(final double[] sorted, final double p) { return sorted[Math.min(sorted.length - 1, (int) Math.floor(p * (sorted.length - 1) + 0.5))]; }

  static double[] sorted(final long[] v) { final double[] d = new double[v.length]; for (int i = 0; i < v.length; i++) d[i] = v[i]; Arrays.sort(d); return d; }

  static double mean(final double[] v) { double s = 0; for (final double x : v) s += x; return s / v.length; }

  static String stat(final String label, final long[] v) {
    final double[] s = sorted(v);
    return label + " min=" + f(s[0], 0) + " median=" + f(pct(s, 0.5), 0) + " mean=" + f(mean(s), 2) + " p95=" + f(pct(s, 0.95), 0) + " max=" + f(s[s.length - 1], 0);
  }

  // ------------------------------------------------------------------ .fvecs
  static float[][] readFvecs(final Path p, final int limit) throws IOException {
    final List<float[]> out = new ArrayList<>();
    try (DataInputStream in = new DataInputStream(new BufferedInputStream(Files.newInputStream(p), 1 << 20))) {
      byte[] buf = null;
      while (limit <= 0 || out.size() < limit) {
        final int b0 = in.read();
        if (b0 < 0) break;
        final byte[] h = new byte[4];
        h[0] = (byte) b0;
        in.readFully(h, 1, 3);
        final int dim = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN).getInt();
        if (dim <= 0 || dim > 100_000) throw new IOException(p + ": bad dimension " + dim + " at vector " + out.size());
        if (buf == null || buf.length != dim * 4) buf = new byte[dim * 4];
        in.readFully(buf);
        final float[] v = new float[dim];
        ByteBuffer.wrap(buf).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(v);
        double s = 0;
        for (final float x : v) s += (double) x * x;
        final double nrm = Math.sqrt(s);
        if (nrm == 0) throw new IOException(p + ": zero vector at " + out.size());
        for (int i = 0; i < dim; i++) v[i] = (float) (v[i] / nrm);
        out.add(v);
      }
    }
    if (out.isEmpty()) throw new IOException(p + ": no vectors");
    return out.toArray(new float[0][]);
  }

  static List<VectorFloat<?>> wrap(final float[][] a) {
    final List<VectorFloat<?>> l = new ArrayList<>(a.length);
    for (final float[] r : a) l.add(VTS.createFloatVector(r));
    return l;
  }

  // ------------------------------------------------------------------ build
  static void buildJvector(final float[][] base, final Path gpath) throws Exception {
    final int n = base.length, dim = base[0].length;
    final List<VectorFloat<?>> vs = wrap(base);
    final RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(vs, dim);
    final int cpus = Runtime.getRuntime().availableProcessors();
    final ForkJoinPool pool = new ForkJoinPool(cpus);
    Files.deleteIfExists(gpath);
    final long t0 = System.nanoTime();
    final BuildScoreProvider bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VectorSimilarityFunction.COSINE);
    final GraphIndexBuilder builder = new GraphIndexBuilder(bsp, dim, M, BEAM, OVERFLOW, ALPHA, false, true, pool, pool);
    pool.submit(() -> IntStream.range(0, n).parallel().forEach(i -> builder.addGraphNode(i, vs.get(i)))).join();
    pool.submit(builder::cleanup).join();
    final ImmutableGraphIndex graph = builder.getGraph();
    try (SimpleWriter w = new SimpleWriter(gpath)) {
      final OnDiskSequentialGraphIndexWriter.Builder wb = new OnDiskSequentialGraphIndexWriter.Builder(graph, w);
      final Map<FeatureId, IntFunction<Feature.State>> st = new HashMap<>();
      wb.with(new InlineVectors(0));
      final VectorFloat<?> empty = VTS.createFloatVector(0);
      st.put(FeatureId.INLINE_VECTORS, o -> new InlineVectors.State(empty));
      try (OnDiskSequentialGraphIndexWriter iw = wb.build()) { iw.write(st); }
    }
    pool.shutdown();
    System.out.println("BUILD jvector build_s=" + f((System.nanoTime() - t0) / 1e9, 1) + " threads=" + cpus + " graph_bytes=" + Files.size(gpath));
  }

  /** Lucene refuses more than 1024 dimensions by default; the wrapper only raises that limit and delegates writing and reading (the same wrapper as our benchmark's LuArm). */
  static KnnVectorsFormat maxDims(final KnnVectorsFormat fmt) {
    return new KnnVectorsFormat(fmt.getName()) {
      @Override public KnnVectorsWriter fieldsWriter(final SegmentWriteState st) throws IOException { return fmt.fieldsWriter(st); }
      @Override public KnnVectorsReader fieldsReader(final SegmentReadState st) throws IOException { return fmt.fieldsReader(st); }
      @Override public int getMaxDimensions(final String field) { return 4096; }
      @Override public String toString() { return fmt.toString(); }
    };
  }

  static void deleteTree(final Path dir) throws IOException {
    if (!Files.exists(dir)) return;
    try (Stream<Path> s = Files.walk(dir)) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
  }

  static void buildLucene(final float[][] base, final Path dirP) throws Exception {
    deleteTree(dirP);
    Files.createDirectories(dirP);
    final KnnVectorsFormat fmt = maxDims(new Lucene99HnswVectorsFormat(M, BEAM));
    final Codec codec = new Lucene104Codec() { @Override public KnnVectorsFormat getKnnVectorsFormatForField(final String field) { return fmt; } };
    final long t0 = System.nanoTime();
    // 60% of the heap, capped below Lucene's 1945 MB per-thread flush limit: at 100000 x 1536 the whole segment (about 700 MB with the graph) is flushed once, which is the one-segment path our benchmark takes
    final TieredMergePolicy tmp = new TieredMergePolicy();
    tmp.setNoCFSRatio(0.0);
    final IndexWriterConfig cfg = new IndexWriterConfig().setCodec(codec).setUseCompoundFile(false)
        .setRAMBufferSizeMB(Math.min(1900.0, Runtime.getRuntime().maxMemory() / 1048576.0 * 0.6)).setMergeScheduler(new SerialMergeScheduler()).setMergePolicy(tmp);
    try (MMapDirectory dir = new MMapDirectory(dirP); IndexWriter w = new IndexWriter(dir, cfg)) {
      for (final float[] v : base) {
        final Document doc = new Document();
        doc.add(new KnnFloatVectorField(F, v, org.apache.lucene.index.VectorSimilarityFunction.DOT_PRODUCT));
        w.addDocument(doc);
      }
      w.forceMerge(1);
      w.commit();
    }
    try (MMapDirectory dir = new MMapDirectory(dirP); DirectoryReader rd = DirectoryReader.open(dir)) {
      if (rd.leaves().size() != 1 || rd.maxDoc() != base.length) throw new IllegalStateException("segments " + rd.leaves().size() + " maxDoc " + rd.maxDoc());
    }
    long bytes = 0;
    try (Stream<Path> s = Files.list(dirP)) { for (final Path p : (Iterable<Path>) s::iterator) bytes += Files.size(p); }
    System.out.println("BUILD lucene build_s=" + f((System.nanoTime() - t0) / 1e9, 1) + " threads=1 index_bytes=" + bytes + " docId_equals_row=assumed_one_segment_added_in_order");
  }

  // ------------------------------------------------------------------ Lucene reopened
  static final class Lu implements AutoCloseable {
    final MMapDirectory dir; final DirectoryReader rd; final IndexSearcher is; final HnswGraph graph; final FloatVectorValues fvv;
    final org.apache.lucene.index.VectorSimilarityFunction sim;
    final FlatVectorsScorer flat = FlatVectorScorerUtil.getLucene99FlatVectorsScorer();

    Lu(final Path indexDir, final int n) throws IOException {
      dir = new MMapDirectory(indexDir);
      rd = DirectoryReader.open(dir);
      if (rd.leaves().size() != 1 || rd.maxDoc() != n) throw new IllegalStateException("segments " + rd.leaves().size() + " maxDoc " + rd.maxDoc() + " n " + n);
      final LeafReader leaf = rd.leaves().get(0).reader();
      is = new IndexSearcher(rd);
      fvv = leaf.getFloatVectorValues(F);
      sim = leaf.getFieldInfos().fieldInfo(F).getVectorSimilarityFunction();
      KnnVectorsReader kr = ((CodecReader) leaf).getVectorReader();
      if (kr instanceof org.apache.lucene.codecs.perfield.PerFieldKnnVectorsFormat.FieldsReader) {
        kr = ((org.apache.lucene.codecs.perfield.PerFieldKnnVectorsFormat.FieldsReader) kr).getFieldReader(F);
      }
      graph = ((HnswGraphProvider) kr).getGraph(F);
    }

    RandomVectorScorer scorer(final float[] q) throws IOException { return flat.getRandomVectorScorer(sim, fvv, q); }

    @Override public void close() throws IOException { rd.close(); dir.close(); }
  }

  /** Records the leaf search's TopDocs.totalHits, which is the number of nodes Lucene visited (= scored). */
  static final class VisitQuery extends KnnFloatVectorQuery {
    long visited = -1;
    VisitQuery(final String field, final float[] target, final int k) { super(field, target, k); }
    @Override protected TopDocs approximateSearch(final LeafReaderContext ctx, final AcceptDocs acceptDocs, final int visitedLimit, final KnnCollectorManager m) throws IOException {
      final TopDocs r = super.approximateSearch(ctx, acceptDocs, visitedLimit, m);
      visited = r.totalHits.value();
      return r;
    }
  }

  /** Counts scorer calls (score and bulkScore sizes) and passes everything on. */
  static final class CountingScorer implements RandomVectorScorer {
    final RandomVectorScorer d; long scoreCalls, bulkCalls, bulkNodes;
    CountingScorer(final RandomVectorScorer d) { this.d = d; }
    @Override public float score(final int node) throws IOException { scoreCalls++; return d.score(node); }
    @Override public float bulkScore(final int[] nodes, final float[] scores, final int numNodes) throws IOException { bulkCalls++; bulkNodes += numNodes; return d.bulkScore(nodes, scores, numNodes); }
    @Override public int maxOrd() { return d.maxOrd(); }
    @Override public int ordToDoc(final int ord) { return d.ordToDoc(ord); }
    @Override public org.apache.lucene.util.Bits getAcceptOrds(final org.apache.lucene.util.Bits b) { return d.getAcceptOrds(b); }
    long scored() { return scoreCalls + bulkNodes; }
  }

  /** Counts seek calls on level 0 (one seek = one expanded node). */
  static final class CountingGraph extends HnswGraph {
    final HnswGraph d; long seeks0;
    CountingGraph(final HnswGraph d) { this.d = d; }
    @Override public void seek(final int level, final int target) throws IOException { if (level == 0) seeks0++; d.seek(level, target); }
    @Override public int size() { return d.size(); }
    @Override public int maxNodeId() { return d.maxNodeId(); }
    @Override public int nextNeighbor() throws IOException { return d.nextNeighbor(); }
    @Override public int numLevels() throws IOException { return d.numLevels(); }
    @Override public int maxConn() { return d.maxConn(); }
    @Override public int entryNode() throws IOException { return d.entryNode(); }
    @Override public HnswGraph.NodesIterator getNodesOnLevel(final int level) throws IOException { return d.getNodesOnLevel(level); }
    @Override public int neighborCount() { return d.neighborCount(); }
  }

  // ------------------------------------------------------------------ ground truth and recall
  static int[][] bruteForce(final List<VectorFloat<?>> baseV, final VectorFloat<?>[] qv) {
    final int[][] gt = new int[qv.length][];
    IntStream.range(0, qv.length).parallel().forEach(qi -> {
      final float[] bs = new float[10];
      final int[] bi = new int[10];
      Arrays.fill(bs, Float.NEGATIVE_INFINITY);
      for (int i = 0; i < baseV.size(); i++) {
        final float s = VectorSimilarityFunction.DOT_PRODUCT.compare(qv[qi], baseV.get(i));
        if (s > bs[9]) {
          int j = 9;
          while (j > 0 && bs[j - 1] < s) { bs[j] = bs[j - 1]; bi[j] = bi[j - 1]; j--; }
          bs[j] = s; bi[j] = i;
        }
      }
      gt[qi] = bi;
    });
    return gt;
  }

  static double recall(final int[][] ids, final int[][] gt) {
    double hit = 0;
    for (int q = 0; q < ids.length; q++) {
      final Set<Integer> g = new HashSet<>();
      for (final int x : gt[q]) g.add(x);
      for (int j = 0; j < Math.min(10, ids[q].length); j++) if (g.contains(ids[q][j])) hit++;
    }
    return hit / (10.0 * ids.length);
  }

  static int[] jvIds(final SearchResult r) {
    final SearchResult.NodeScore[] ns = r.getNodes().clone();
    Arrays.sort(ns, (x, y) -> Float.compare(y.score, x.score));
    final int[] out = new int[Math.min(10, ns.length)];
    for (int i = 0; i < out.length; i++) out[i] = ns[i].node;
    return out;
  }

  // ------------------------------------------------------------------ phase work
  static void work(final float[][] base, final float[][] queries, final int ef, final Path work) throws Exception {
    final int nq = queries.length, n = base.length;
    final List<VectorFloat<?>> baseV = wrap(base);
    final VectorFloat<?>[] qv = new VectorFloat<?>[nq];
    for (int i = 0; i < nq; i++) qv[i] = VTS.createFloatVector(queries[i]);
    final long t0 = System.nanoTime();
    final int[][] gt = bruteForce(baseV, qv);
    System.out.println("INFO brute force ground truth: " + nq + " queries over " + n + " vectors in " + f((System.nanoTime() - t0) / 1e9, 1) + " s");

    // jvector, COSINE (the arm of our benchmark) and DOT_PRODUCT on the same graph
    final long[] jvScored = new long[nq], jvVisited = new long[nq], jvExpanded = new long[nq];
    final int[][] jvI = new int[nq][], jvDotI = new int[nq][];
    int idDiff = 0, visitedDiff = 0;
    try (OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(work.resolve("jv.vecgraph"))); GraphSearcher gs = new GraphSearcher(disk)) {
      final long[] cnt = new long[1];
      for (int qi = 0; qi < nq; qi++) {
        final VectorFloat<?> q = qv[qi];
        cnt[0] = 0;
        final ScoreFunction.ExactScoreFunction fp = o -> { cnt[0]++; return VectorSimilarityFunction.COSINE.compare(q, baseV.get(o)); };
        final SearchResult sr = gs.search(new DefaultSearchScoreProvider(fp), 10, ef, 0.0f, 0.0f, io.github.jbellis.jvector.util.Bits.ALL);
        jvScored[qi] = cnt[0]; jvVisited[qi] = sr.getVisitedCount(); jvExpanded[qi] = sr.getExpandedCount(); jvI[qi] = jvIds(sr);
        final ScoreFunction.ExactScoreFunction fd = o -> VectorSimilarityFunction.DOT_PRODUCT.compare(q, baseV.get(o));
        final SearchResult sd = gs.search(new DefaultSearchScoreProvider(fd), 10, ef, 0.0f, 0.0f, io.github.jbellis.jvector.util.Bits.ALL);
        jvDotI[qi] = jvIds(sd);
        final int[] x = jvI[qi].clone(), y = jvDotI[qi].clone();
        Arrays.sort(x); Arrays.sort(y);
        if (!Arrays.equals(x, y)) idDiff++;
        if (sd.getVisitedCount() != sr.getVisitedCount()) visitedDiff++;
      }
    }

    // Lucene: the IndexSearcher path (visited = leaf totalHits) and a replay with HnswGraphSearcher and a counting scorer and graph
    final long[] luVisited = new long[nq], luScored = new long[nq], luBulkCalls = new long[nq], luExpanded = new long[nq];
    final int[][] luI = new int[nq][], luReplayI = new int[nq][];
    int luVisitedDiff = 0, luIdDiff = 0;
    try (Lu lu = new Lu(work.resolve("lu"), n)) {
      final CountingGraph cg = new CountingGraph(lu.graph);
      for (int qi = 0; qi < nq; qi++) {
        final float[] q = queries[qi];
        final VisitQuery vq = new VisitQuery(F, q, ef);
        final ScoreDoc[] sd = lu.is.search(vq, ef).scoreDocs;
        luI[qi] = new int[Math.min(10, sd.length)];
        for (int j = 0; j < luI[qi].length; j++) luI[qi][j] = sd[j].doc;
        luVisited[qi] = vq.visited;
        final CountingScorer cs = new CountingScorer(lu.scorer(q));
        cg.seeks0 = 0;
        final TopKnnCollector coll = new TopKnnCollector(ef, Integer.MAX_VALUE);
        HnswGraphSearcher.search(cs, coll, cg, null);
        final ScoreDoc[] rd = coll.topDocs().scoreDocs;
        luReplayI[qi] = new int[Math.min(10, rd.length)];
        for (int j = 0; j < luReplayI[qi].length; j++) luReplayI[qi][j] = rd[j].doc;
        luScored[qi] = cs.scored(); luBulkCalls[qi] = cs.bulkCalls; luExpanded[qi] = cg.seeks0;
        if (coll.visitedCount() != luScored[qi] || luVisited[qi] != luScored[qi]) luVisitedDiff++;
        if (!Arrays.equals(luI[qi], luReplayI[qi])) luIdDiff++;
      }
    }

    System.out.println("WORK settings ef=" + ef + " topK=10 jvector rerankK=" + ef + " lucene k=" + ef + " n=" + n + " dim=" + base[0].length + " nq=" + nq);
    final double rj = recall(jvI, gt), rl = recall(luI, gt);
    System.out.println("WORK recall@10 jvector(COSINE)=" + f(rj, 4) + " jvector(DOT_PRODUCT)=" + f(recall(jvDotI, gt), 4) + " lucene=" + f(rl, 4));
    System.out.println(stat("WORK jvector similarity_computations", jvScored));
    System.out.println(stat("WORK lucene similarity_computations", luScored));
    System.out.println(stat("WORK jvector expanded", jvExpanded));
    System.out.println(stat("WORK lucene expanded_level0", luExpanded));
    System.out.println(stat("WORK lucene bulkScore_calls", luBulkCalls));
    final double jm = mean(sorted(jvScored)), lm = mean(sorted(luScored));
    System.out.println("RATIO jvector/lucene similarity_computations mean=" + f(jm / lm, 3) + " median=" + f(pct(sorted(jvScored), 0.5) / pct(sorted(luScored), 0.5), 3));
    R.put("jv_comp", jm); R.put("lu_comp", lm);
    int off = 0;
    for (int qi = 0; qi < nq; qi++) if (jvScored[qi] != jvVisited[qi] + 1) off++;
    check("jvector_counter_equals_visited_plus_entry", off == 0, "queries where counter != getVisitedCount()+1: " + off);
    check("jvector_cosine_and_dot_walks_equal", idDiff == 0 && visitedDiff == 0, "queries with a different top-10 set: " + idDiff + ", with a different visited count: " + visitedDiff + " (unit vectors, only float rounding can differ)");
    check("lucene_visited_equals_scorer_calls", luVisitedDiff == 0, "queries where totalHits, collector.visitedCount() and scorer calls differ: " + luVisitedDiff);
    check("lucene_searcher_ids_equal_replay_ids", luIdDiff == 0, "queries with a different top-10 list: " + luIdDiff);
    check("recall_sane", rj > 0.5 && rl > 0.5, "recall@10 jvector " + f(rj, 4) + " lucene " + f(rl, 4));
    System.out.println("CHECKS total=" + checks + " failed=" + failed);
  }

  // ------------------------------------------------------------------ phase time
  interface Run { Object one(int qi) throws Exception; }

  static void time(final float[][] base, final float[][] queries, final int ef, final Path work, final String path, final int warm, final int meas) throws Exception {
    final int nq = queries.length, n = base.length;
    final List<AutoCloseable> toClose = new ArrayList<>();
    final Run run;
    final List<VectorFloat<?>> baseV = path.startsWith("jv-") ? wrap(base) : null;
    final VectorFloat<?>[] qv = new VectorFloat<?>[nq];
    for (int i = 0; i < nq; i++) qv[i] = VTS.createFloatVector(queries[i]);
    switch (path) {
      case "jv-cos":
      case "jv-dot": {
        final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(work.resolve("jv.vecgraph")));
        toClose.add(disk);
        final GraphSearcher gs = new GraphSearcher(disk);
        toClose.add(gs);
        final VectorSimilarityFunction vsf = path.equals("jv-cos") ? VectorSimilarityFunction.COSINE : VectorSimilarityFunction.DOT_PRODUCT;
        run = qi -> { final VectorFloat<?> q = qv[qi]; return gs.search(new DefaultSearchScoreProvider((ScoreFunction.ExactScoreFunction) o -> vsf.compare(q, baseV.get(o))), 10, ef, 0.0f, 0.0f, io.github.jbellis.jvector.util.Bits.ALL); };
        break;
      }
      case "lu-searcher": {
        final Lu lu = new Lu(work.resolve("lu"), n);
        toClose.add(lu);
        run = qi -> lu.is.search(new KnnFloatVectorQuery(F, queries[qi], ef), ef);
        break;
      }
      case "lu-direct": {
        final Lu lu = new Lu(work.resolve("lu"), n);
        toClose.add(lu);
        run = qi -> { final TopKnnCollector c = new TopKnnCollector(ef, Integer.MAX_VALUE); HnswGraphSearcher.search(lu.scorer(queries[qi]), c, lu.graph, null); return c.topDocs(); };
        break;
      }
      default: throw new IllegalArgumentException("path " + path);
    }
    final double[] passMeans = new double[meas];
    for (int p = 0; p < warm + meas; p++) {
      long tot = 0;
      for (int qi = 0; qi < nq; qi++) { final long t = System.nanoTime(); sink = run.one(qi); tot += System.nanoTime() - t; }
      if (p >= warm) passMeans[p - warm] = tot / 1e3 / nq;
    }
    final double[] pm = passMeans.clone();
    Arrays.sort(pm);
    final StringBuilder sb = new StringBuilder();
    for (final double x : passMeans) sb.append(sb.length() == 0 ? "" : ",").append(f(x, 1));
    final double med = pct(pm, 0.5);
    System.out.println("TIME path=" + path + " nq=" + nq + " warm_passes=" + warm + " measured_passes=" + meas + " mean_us_per_pass=" + sb + " median_of_pass_means_us=" + f(med, 1));
    R.put("t_" + path, med);
    for (final AutoCloseable c : toClose) { try { c.close(); } catch (final Exception e) { /* nothing to do */ } }
  }

  // ------------------------------------------------------------------ phase micro
  static void micro(final float[][] base, final float[][] queries, final Path work) throws Exception {
    final int n = base.length, len = 200_000, rounds = 6;
    final List<VectorFloat<?>> baseV = wrap(base);
    final VectorFloat<?> q = VTS.createFloatVector(queries[0]);
    final Random rnd = new Random(1);
    final int[] rand = new int[len], hot = new int[len], hot64 = new int[64];
    for (int i = 0; i < len; i++) rand[i] = rnd.nextInt(n);
    for (int i = 0; i < 64; i++) hot64[i] = rnd.nextInt(n);
    for (int i = 0; i < len; i++) hot[i] = hot64[i & 63];
    System.out.println("MICRO info n=" + n + " dim=" + base[0].length + " compares_per_round=" + len + " rounds=" + rounds + " (first round dropped)");
    for (final VectorSimilarityFunction v : new VectorSimilarityFunction[] {VectorSimilarityFunction.COSINE, VectorSimilarityFunction.DOT_PRODUCT}) {
      for (final String pat : new String[] {"random", "hot64"}) {
        final int[] ids = pat.equals("random") ? rand : hot;
        final double[] r = new double[rounds - 1];
        for (int k = 0; k < rounds; k++) {
          float acc = 0;
          final long t = System.nanoTime();
          for (int i = 0; i < len; i++) acc += v.compare(q, baseV.get(ids[i]));
          final long dt = System.nanoTime() - t;
          fsink = acc;
          if (k > 0) r[k - 1] = (double) dt / len;
        }
        Arrays.sort(r);
        System.out.println("MICRO jvector " + v + " " + pat + " ns_per_compare_median=" + f(r[r.length / 2], 1) + " min=" + f(r[0], 1));
      }
    }
    try (Lu lu = new Lu(work.resolve("lu"), n)) {
      final RandomVectorScorer sc = lu.scorer(queries[0]);
      final int[] chunk = new int[32];
      final float[] sco = new float[32];
      for (final String pat : new String[] {"random", "hot64"}) {
        final int[] ids = pat.equals("random") ? rand : hot;
        final double[] r1 = new double[rounds - 1], r2 = new double[rounds - 1];
        for (int k = 0; k < rounds; k++) {
          float acc = 0;
          long t = System.nanoTime();
          for (int i = 0; i < len; i++) acc += sc.score(ids[i]);
          final long dt1 = System.nanoTime() - t;
          fsink = acc; acc = 0;
          t = System.nanoTime();
          for (int i = 0; i + 32 <= len; i += 32) { System.arraycopy(ids, i, chunk, 0, 32); acc += sc.bulkScore(chunk, sco, 32); }
          final long dt2 = System.nanoTime() - t;
          fsink = acc;
          if (k > 0) { r1[k - 1] = (double) dt1 / len; r2[k - 1] = (double) dt2 / (len / 32 * 32); }
        }
        Arrays.sort(r1); Arrays.sort(r2);
        System.out.println("MICRO lucene " + lu.sim + " score(node) " + pat + " ns_per_compare_median=" + f(r1[r1.length / 2], 1) + " min=" + f(r1[0], 1));
        System.out.println("MICRO lucene " + lu.sim + " bulkScore(32 nodes) " + pat + " ns_per_compare_median=" + f(r2[r2.length / 2], 1) + " min=" + f(r2[0], 1));
      }
    }
  }

  static void derived() {
    if (R.containsKey("t_jv-cos") && R.containsKey("t_lu-searcher") && R.containsKey("jv_comp")) {
      System.out.println("DERIVED time per query: jv-cos " + f(R.get("t_jv-cos"), 1) + " us, lu-searcher " + f(R.get("t_lu-searcher"), 1) + " us, ratio lu/jv " + f(R.get("t_lu-searcher") / R.get("t_jv-cos"), 3));
      System.out.println("DERIVED us per similarity computation (median pass mean / mean computations): jv " + f(R.get("t_jv-cos") / R.get("jv_comp"), 4) + ", lu " + f(R.get("t_lu-searcher") / R.get("lu_comp"), 4));
    }
  }

  // ------------------------------------------------------------------ main
  public static void main(final String[] a) throws Exception {
    final List<String> pos = new ArrayList<>();
    final Map<String, String> o = new HashMap<>();
    for (int i = 0; i < a.length; i++) {
      if (a[i].startsWith("--")) { if (i + 1 >= a.length) throw new IllegalArgumentException(a[i] + " needs a value"); o.put(a[i].substring(2), a[++i]); } else pos.add(a[i]);
    }
    if (pos.size() != 2) throw new IllegalArgumentException("usage: JvectorLuceneWork.java base.fvecs query.fvecs [--n N] [--nq Q] [--ef E] [--work DIR] [--phase all|build|work|time|micro] [--path P] [--warm W] [--passes K]");
    final int nLim = Integer.parseInt(o.getOrDefault("n", "0")), nqLim = Integer.parseInt(o.getOrDefault("nq", "0")), ef = Integer.parseInt(o.getOrDefault("ef", "50"));
    final int warm = Integer.parseInt(o.getOrDefault("warm", "3")), meas = Integer.parseInt(o.getOrDefault("passes", "7"));
    final Path work = Paths.get(o.getOrDefault("work", "work")).toAbsolutePath();
    final String phase = o.getOrDefault("phase", "all");
    final float[][] base = readFvecs(Paths.get(pos.get(0)), nLim), queries = readFvecs(Paths.get(pos.get(1)), nqLim);
    if (base[0].length != queries[0].length) throw new IllegalArgumentException("dimension mismatch " + base[0].length + " vs " + queries[0].length);
    System.out.println("INFO java=" + System.getProperty("java.version") + " jvector=" + VectorizationProvider.getInstance().getClass().getSimpleName() + " lucene=" + org.apache.lucene.util.Version.LATEST
        + " n=" + base.length + " dim=" + base[0].length + " nq=" + queries.length + " ef=" + ef + " cpus=" + Runtime.getRuntime().availableProcessors() + " heap_mb=" + Runtime.getRuntime().maxMemory() / 1048576);
    Files.createDirectories(work);
    final boolean all = phase.equals("all");
    if (all || phase.equals("build")) { buildJvector(base, work.resolve("jv.vecgraph")); buildLucene(base, work.resolve("lu")); }
    if (all || phase.equals("work")) work(base, queries, ef, work);
    if (all) for (final String p : new String[] {"jv-cos", "jv-dot", "lu-searcher", "lu-direct"}) time(base, queries, ef, work, p, warm, meas);
    else if (phase.equals("time")) time(base, queries, ef, work, o.getOrDefault("path", "jv-cos"), warm, meas);
    if (all || phase.equals("micro")) micro(base, queries, work);
    if (all) derived();
    if (failed > 0) { System.out.println("RESULT FAIL checks failed=" + failed); System.exit(3); }
    System.out.println("RESULT OK phase=" + phase);
  }
}
