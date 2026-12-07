package vqprobe;

import io.github.jbellis.jvector.disk.ReaderSupplierFactory;
import io.github.jbellis.jvector.graph.GraphSearcher;
import io.github.jbellis.jvector.graph.ImmutableGraphIndex;
import io.github.jbellis.jvector.graph.NodesIterator;
import io.github.jbellis.jvector.graph.NodeQueue;
import io.github.jbellis.jvector.graph.SearchResult;
import io.github.jbellis.jvector.graph.disk.OnDiskGraphIndex;
import io.github.jbellis.jvector.graph.similarity.DefaultSearchScoreProvider;
import io.github.jbellis.jvector.graph.similarity.ScoreFunction;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import org.apache.lucene.codecs.KnnVectorsReader;
import org.apache.lucene.codecs.hnsw.FlatVectorScorerUtil;
import org.apache.lucene.codecs.hnsw.FlatVectorsScorer;
import org.apache.lucene.codecs.hnsw.HnswGraphProvider;
import org.apache.lucene.index.CodecReader;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.FloatVectorValues;
import org.apache.lucene.index.LeafReader;
import org.apache.lucene.index.LeafReaderContext;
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
import vq.Arms;
import vq.U;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Per-query work probe for the jv-FP32 vs lu-FP32 gap (OPEN-ITEMS 117, DECISIONS 236). Reuses the harness classes (vq.Arms, vq.U from java-layer/target-lucene/classes), the harness's index files
 * and the arms' timed settings; builds nothing. Phases (first argument):
 *   work   per query and engine: nodes visited, nodes expanded, similarity computations, recall@10; graph shape; CHECK lines (exit 3 when one fails)
 *   time   one timed path in a fresh JVM (--path jv-cos | jv-dot | lu-harness | lu-direct), indicative per-query time, not a ab.py figure
 *   micro  cost of one fp32 similarity computation per engine, random nodes (memory) and 64 hot nodes (compute)
 * Everything runs on the thread that calls it; nothing is written outside --out.
 */
public final class WorkProbe {
  private WorkProbe() { }

  static final String F = "v";
  static int failed = 0, checks = 0;
  static volatile Object sink;
  static volatile float fsink;

  // ------------------------------------------------------------------ small helpers
  static Map<String, String> args(final String[] a) {
    final Map<String, String> m = new HashMap<>();
    for (int i = 1; i + 1 < a.length; i += 2) m.put(a[i].substring(2), a[i + 1]);
    return m;
  }

  static String need(final Map<String, String> o, final String k) {
    final String v = o.get(k);
    if (v == null) throw new IllegalArgumentException("missing --" + k);
    return v;
  }

  static void check(final String name, final boolean ok, final String detail) {
    checks++;
    if (!ok) failed++;
    System.out.println("CHECK " + name + " " + (ok ? "OK" : "FAIL") + " " + detail);
  }

  static String f(final double v, final int d) { return String.format(Locale.ROOT, "%." + d + "f", v); }

  static double pct(final double[] sorted, final double p) {
    if (sorted.length == 0) return Double.NaN;
    final int i = Math.max(0, (int) Math.ceil(p * sorted.length) - 1);
    return sorted[Math.min(i, sorted.length - 1)];
  }

  static double[] sortedCopy(final long[] v) { final double[] d = new double[v.length]; for (int i = 0; i < v.length; i++) d[i] = v[i]; Arrays.sort(d); return d; }
  static double[] sortedCopy(final int[] v) { final double[] d = new double[v.length]; for (int i = 0; i < v.length; i++) d[i] = v[i]; Arrays.sort(d); return d; }
  static double mean(final double[] v) { double s = 0; for (final double x : v) s += x; return v.length == 0 ? Double.NaN : s / v.length; }

  /** One line: min, median, mean, p95, max of an integer series. */
  static String stat(final String label, final int[] v) {
    final double[] s = sortedCopy(v);
    return label + " min=" + f(s[0], 0) + " median=" + f(pct(s, 0.5), 0) + " mean=" + f(mean(s), 2) + " p95=" + f(pct(s, 0.95), 0) + " max=" + f(s[s.length - 1], 0);
  }

  static String stat(final String label, final long[] v) {
    final int[] x = new int[v.length]; for (int i = 0; i < v.length; i++) x[i] = (int) v[i];
    return stat(label, x);
  }

  static double med(final int[] v) { return pct(sortedCopy(v), 0.5); }
  static double med(final long[] v) { return pct(sortedCopy(v), 0.5); }

  static Set<Integer> top10(final int[] ids) {
    final Set<Integer> s = new HashSet<>();
    for (int j = 0; j < Math.min(10, ids.length); j++) s.add(ids[j]);
    return s;
  }

  static int hits(final int[] ids, final int[] gt) {
    final Set<Integer> want = new HashSet<>();
    for (int j = 0; j < 10; j++) want.add(gt[j]);
    int h = 0;
    for (int j = 0; j < Math.min(10, ids.length); j++) if (want.contains(ids[j])) h++;
    return h;
  }

  static double recall(final int[][] ids, final int[][] gt) {
    long h = 0;
    for (int qi = 0; qi < ids.length; qi++) h += hits(ids[qi], gt[qi]);
    return h / (10.0 * ids.length);
  }

  // ------------------------------------------------------------------ settings read from the cell's files
  static final class Calib { int ef = -1, rr = -1; double recall = Double.NaN; }

  static Map<String, Calib> readResult(final Path p) throws IOException {
    final Map<String, Calib> m = new HashMap<>();
    final Pattern re = Pattern.compile("^- (jv-FP32|lu-FP32): calibrated ef (\\d+) rerank (\\d+) recall@10 ([0-9.]+)");
    for (final String l : Files.readAllLines(p)) {
      final Matcher x = re.matcher(l);
      if (x.find()) { final Calib c = new Calib(); c.ef = Integer.parseInt(x.group(2)); c.rr = Integer.parseInt(x.group(3)); c.recall = Double.parseDouble(x.group(4)); m.put(x.group(1), c); }
    }
    return m;
  }

  /** arms.txt: "calib ARM ef,rerank = E R" lines; also the cell header line (nq, cores). */
  static Map<String, Calib> readArms(final Path p, final int[] nqOut) throws IOException {
    final Map<String, Calib> m = new HashMap<>();
    final Pattern re = Pattern.compile("^calib (jv-FP32|lu-FP32) ef,rerank = (\\d+) (\\d+)");
    final Pattern nq = Pattern.compile(", nq (\\d+)");
    for (final String l : Files.readAllLines(p)) {
      final Matcher x = re.matcher(l);
      if (x.find()) { final Calib c = new Calib(); c.ef = Integer.parseInt(x.group(2)); c.rr = Integer.parseInt(x.group(3)); m.put(x.group(1), c); }
      final Matcher y = nq.matcher(l);
      if (nqOut[0] < 0 && l.startsWith("cell ") && y.find()) nqOut[0] = Integer.parseInt(y.group(1));
    }
    return m;
  }

  // ------------------------------------------------------------------ jvector side (4.0.1, the harness's search call, copied from vq.JvArm.open)
  static int efEff(final int ef, final int n) { return ef != 0 ? ef : (n < 10_000 ? 100 : 20); }   // vq.JvArm / vq.LuArm rule

  static List<VectorFloat<?>> wrap(final float[][] base) {
    final List<VectorFloat<?>> l = new ArrayList<>(base.length);
    for (final float[] r : base) l.add(U.vec(r));
    return l;
  }

  static VectorFloat<?>[] wrapQ(final float[][] q) {
    final VectorFloat<?>[] out = new VectorFloat<?>[q.length];
    for (int i = 0; i < q.length; i++) out[i] = U.vec(q[i]);
    return out;
  }

  static int[] jvIds(final SearchResult r) {
    final SearchResult.NodeScore[] ns = r.getNodes().clone();
    Arrays.sort(ns, (x, y) -> Float.compare(y.score, x.score));
    final int[] out = new int[ns.length];
    for (int i = 0; i < ns.length; i++) out[i] = ns[i].node;
    return out;
  }

  static final class JvRun { int[] visited, expanded, expandedL0, rerankedCount; long[] scored; int[][] ids; }

  /** jvector exact-fp32 search over the on-disk graph, one query at a time, with a similarity counter around the score function. */
  static JvRun jvCounted(final OnDiskGraphIndex disk, final List<VectorFloat<?>> baseV, final VectorFloat<?>[] qv, final VectorSimilarityFunction vsf, final int ef, final int rr, final int n) throws Exception {
    final int nq = qv.length, rerankK = Math.max(10 * Math.max(rr, 1), efEff(ef, n));
    final JvRun r = new JvRun();
    r.visited = new int[nq]; r.expanded = new int[nq]; r.expandedL0 = new int[nq]; r.rerankedCount = new int[nq]; r.scored = new long[nq]; r.ids = new int[nq][];
    final long[] cnt = new long[1];
    try (GraphSearcher gs = new GraphSearcher(disk)) {
      for (int qi = 0; qi < nq; qi++) {
        final VectorFloat<?> q = qv[qi]; cnt[0] = 0;
        final ScoreFunction.ExactScoreFunction fp = o -> { cnt[0]++; return vsf.compare(q, baseV.get(o)); };
        final SearchResult sr = gs.search(new DefaultSearchScoreProvider(fp), 10, rerankK, 0.0f, 0.0f, io.github.jbellis.jvector.util.Bits.ALL);
        r.visited[qi] = sr.getVisitedCount(); r.expanded[qi] = sr.getExpandedCount(); r.expandedL0[qi] = sr.getExpandedCountBaseLayer(); r.rerankedCount[qi] = sr.getRerankedCount();
        r.scored[qi] = cnt[0]; r.ids[qi] = jvIds(sr);
      }
    }
    return r;
  }

  /** Exposes the visited/expanded counters of the base class (protected there). */
  static final class ProbeSearcher extends GraphSearcher {
    ProbeSearcher(final ImmutableGraphIndex g) { super(g); }
    int visitedNow() { return getVisitedCount(); }
    int expandedNow() { return getExpandedCount(); }
  }

  /** EXTRA experiment: the same layer-0 beam walk as GraphSearcher.search, but with a chosen entry node: mode "stored" = the graph's own entry (must reproduce jvCounted), "oracle" = the exact nearest neighbour of the query (gt[qi][0]). */
  static JvRun jvEntry(final OnDiskGraphIndex disk, final List<VectorFloat<?>> baseV, final VectorFloat<?>[] qv, final int[][] gt, final VectorSimilarityFunction vsf, final int ef, final int rr, final int n, final String mode) throws Exception {
    final int nq = qv.length, rerankK = Math.max(10 * Math.max(rr, 1), efEff(ef, n));
    final JvRun r = new JvRun();
    r.visited = new int[nq]; r.expanded = new int[nq]; r.expandedL0 = new int[nq]; r.rerankedCount = new int[nq]; r.scored = new long[nq]; r.ids = new int[nq][];
    final long[] cnt = new long[1];
    final int stored;
    try (ImmutableGraphIndex.View v = disk.getView()) { stored = v.entryNode().node; }
    try (ProbeSearcher ps = new ProbeSearcher(disk)) {
      for (int qi = 0; qi < nq; qi++) {
        final VectorFloat<?> q = qv[qi]; cnt[0] = 0;
        final ScoreFunction.ExactScoreFunction fp = o -> { cnt[0]++; return vsf.compare(q, baseV.get(o)); };
        final DefaultSearchScoreProvider ssp = new DefaultSearchScoreProvider(fp);
        final int start = mode.equals("oracle") ? gt[qi][0] : stored;
        ps.initializeInternal(ssp, new ImmutableGraphIndex.NodeAtLevel(0, start), io.github.jbellis.jvector.util.Bits.ALL);
        ps.searchOneLayer(ssp, rerankK, 0.0f, 0, io.github.jbellis.jvector.util.Bits.ALL);
        final List<float[]> got = new ArrayList<>();
        final NodeQueue.NodeConsumer c = (node, score) -> got.add(new float[] {node, score});
        ps.approximateResults().foreach(c);
        got.sort((x, y) -> Float.compare(y[1], x[1]));
        final int[] ids = new int[Math.min(10, got.size())]; for (int j = 0; j < ids.length; j++) ids[j] = (int) got.get(j)[0];
        r.ids[qi] = ids; r.visited[qi] = ps.visitedNow(); r.expanded[qi] = ps.expandedNow(); r.scored[qi] = cnt[0];
      }
    }
    return r;
  }

  // ------------------------------------------------------------------ Lucene side
  /** The harness's query (KnnFloatVectorQuery, k = max(10 max(R,1), E)) with the leaf's TopDocs.totalHits recorded: it is the collector's visitedCount (TopKnnCollector.topDocs). */
  static final class VisitQuery extends KnnFloatVectorQuery {
    long visited = -1; String relation = "?"; int calls = 0;
    VisitQuery(final String field, final float[] target, final int k) { super(field, target, k); }
    @Override protected TopDocs approximateSearch(final LeafReaderContext ctx, final AcceptDocs acceptDocs, final int visitedLimit, final KnnCollectorManager m) throws IOException {
      final TopDocs r = super.approximateSearch(ctx, acceptDocs, visitedLimit, m);
      visited = r.totalHits.value(); relation = r.totalHits.relation().toString(); calls++;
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

  /** Counts seek calls per level (one seek = one expanded node) and neighbours handed out (edges scanned). */
  static final class CountingGraph extends HnswGraph {
    final HnswGraph d; final long[] seeks = new long[32]; long edges;
    CountingGraph(final HnswGraph d) { this.d = d; }
    @Override public void seek(final int level, final int target) throws IOException { seeks[Math.min(level, 31)]++; d.seek(level, target); }
    @Override public int size() { return d.size(); }
    @Override public int maxNodeId() { return d.maxNodeId(); }
    @Override public int nextNeighbor() throws IOException { final int x = d.nextNeighbor(); if (x != Integer.MAX_VALUE) edges++; return x; }
    @Override public int numLevels() throws IOException { return d.numLevels(); }
    @Override public int maxConn() { return d.maxConn(); }
    @Override public int entryNode() throws IOException { return d.entryNode(); }
    @Override public HnswGraph.NodesIterator getNodesOnLevel(final int level) throws IOException { return d.getNodesOnLevel(level); }
    @Override public int neighborCount() { return d.neighborCount(); }
    long upperSeeks() { long s = 0; for (int i = 1; i < seeks.length; i++) s += seeks[i]; return s; }
    void reset() { Arrays.fill(seeks, 0); edges = 0; }
  }

  /** Everything the Lucene side needs from the one-segment index of the cell. */
  static final class Lu implements AutoCloseable {
    final MMapDirectory dir; final DirectoryReader rd; final LeafReader leaf; final IndexSearcher is; final HnswGraph graph; final FloatVectorValues fvv;
    final org.apache.lucene.index.VectorSimilarityFunction sim; final FlatVectorsScorer flat = FlatVectorScorerUtil.getLucene99FlatVectorsScorer();
    Lu(final Path indexDir, final int n) throws IOException {
      dir = new MMapDirectory(indexDir); rd = DirectoryReader.open(dir);
      if (rd.leaves().size() != 1 || rd.maxDoc() != n) throw new IllegalStateException("segments " + rd.leaves().size() + " maxDoc " + rd.maxDoc() + " n " + n);
      leaf = rd.leaves().get(0).reader(); is = new IndexSearcher(rd); fvv = leaf.getFloatVectorValues(F);
      sim = leaf.getFieldInfos().fieldInfo(F).getVectorSimilarityFunction();
      KnnVectorsReader kr = ((CodecReader) leaf).getVectorReader();
      if (kr instanceof org.apache.lucene.codecs.perfield.PerFieldKnnVectorsFormat.FieldsReader) kr = ((org.apache.lucene.codecs.perfield.PerFieldKnnVectorsFormat.FieldsReader) kr).getFieldReader(F);
      graph = ((HnswGraphProvider) kr).getGraph(F);
    }
    RandomVectorScorer scorer(final float[] q) throws IOException { return flat.getRandomVectorScorer(sim, fvv, q); }
    @Override public void close() throws IOException { rd.close(); dir.close(); }
  }

  static final class LuRun { long[] visitedQuery, visitedReplay, scored, bulkCalls; int[] expandedL0, expandedUp; long[] edges; int[][] idsQuery, idsReplay; String[] relation; }

  static LuRun luCounted(final Lu lu, final float[][] queries, final int ef, final int rr, final int n) throws Exception {
    final int nq = queries.length, cand = Math.max(10 * Math.max(rr, 1), efEff(ef, n));
    final LuRun r = new LuRun();
    r.visitedQuery = new long[nq]; r.visitedReplay = new long[nq]; r.scored = new long[nq]; r.bulkCalls = new long[nq]; r.expandedL0 = new int[nq]; r.expandedUp = new int[nq]; r.edges = new long[nq];
    r.idsQuery = new int[nq][]; r.idsReplay = new int[nq][]; r.relation = new String[nq];
    final CountingGraph cg = new CountingGraph(lu.graph);
    for (int qi = 0; qi < nq; qi++) {
      final float[] q = queries[qi];
      // (1) the harness's path: IndexSearcher + KnnFloatVectorQuery, visited = leaf TopDocs.totalHits.value()
      final VisitQuery vq = new VisitQuery(F, q, cand);
      final ScoreDoc[] sd = lu.is.search(vq, cand).scoreDocs;
      final int[] a = new int[Math.min(10, sd.length)]; for (int j = 0; j < a.length; j++) a[j] = sd[j].doc;
      r.idsQuery[qi] = a; r.visitedQuery[qi] = vq.visited; r.relation[qi] = vq.relation;
      // (2) replay of the same leaf search with a counting scorer and graph: HnswGraphSearcher.search over the reader's own graph and the format's own flat scorer
      final CountingScorer cs = new CountingScorer(lu.scorer(q)); cg.reset();
      final TopKnnCollector coll = new TopKnnCollector(cand, Integer.MAX_VALUE);
      HnswGraphSearcher.search(cs, coll, cg, null);
      final ScoreDoc[] rd = coll.topDocs().scoreDocs;
      final int[] b = new int[Math.min(10, rd.length)]; for (int j = 0; j < b.length; j++) b[j] = rd[j].doc;
      r.idsReplay[qi] = b; r.visitedReplay[qi] = coll.visitedCount(); r.scored[qi] = cs.scored(); r.bulkCalls[qi] = cs.bulkCalls;
      r.expandedL0[qi] = (int) cg.seeks[0]; r.expandedUp[qi] = (int) cg.upperSeeks(); r.edges[qi] = cg.edges;
    }
    return r;
  }

  // ------------------------------------------------------------------ graph shape
  static String degStats(final int[] deg, final int cap) {
    int atCap = 0; for (final int d : deg) if (d >= cap) atCap++;
    return stat("degree", deg) + " at_or_above_cap(" + cap + ")=" + atCap + " (" + f(100.0 * atCap / deg.length, 1) + "%)";
  }

  static void shapeJv(final OnDiskGraphIndex disk) {
    final int ub = disk.getIdUpperBound(); final int[] deg = new int[ub], indeg = new int[ub]; int nn = 0;
    try (ImmutableGraphIndex.View view = disk.getView()) {
      final NodesIterator it = disk.getNodes(0);
      while (it.hasNext()) {
        final int node = it.nextInt(); final NodesIterator nb = view.getNeighborsIterator(0, node); deg[node] = nb.size(); nn++;
        while (nb.hasNext()) indeg[nb.nextInt()]++;
      }
      final ImmutableGraphIndex.NodeAtLevel ep = view.entryNode();
      System.out.println("SHAPE jvector size(0)=" + disk.size(0) + " idUpperBound=" + ub + " maxLevel=" + disk.getMaxLevel() + " hierarchical=" + disk.isHierarchical() + " maxDegrees=" + disk.maxDegrees()
          + " entry=" + (ep == null ? "none" : "node " + ep.node + " level " + ep.level));
    } catch (final Exception e) { throw new IllegalStateException(e); }
    final int[] d = Arrays.copyOf(deg, ub), in = Arrays.copyOf(indeg, ub);
    System.out.println("SHAPE jvector level0 nodes=" + nn + " " + degStats(d, disk.getDegree(0)));
    int zero = 0; for (final int x : in) if (x == 0) zero++;
    System.out.println("SHAPE jvector level0 " + stat("in-degree", in) + " in_degree_zero=" + zero);
  }

  static void shapeLu(final HnswGraph g) throws IOException {
    final int levels = g.numLevels();
    System.out.println("SHAPE lucene size=" + g.size() + " numLevels=" + levels + " maxConn(M)=" + g.maxConn() + " level0_cap=" + (2 * g.maxConn()) + " entry=node " + g.entryNode() + " level " + (levels - 1));
    for (int lv = 0; lv < levels; lv++) {
      final HnswGraph.NodesIterator it = g.getNodesOnLevel(lv); final int cnt = it.size(); final int[] deg = new int[cnt]; final int[] indeg = lv == 0 ? new int[g.size()] : null; int i = 0, mismatch = 0;
      while (it.hasNext()) {
        final int node = it.nextInt(); g.seek(lv, node); int c = 0, x;
        while ((x = g.nextNeighbor()) != Integer.MAX_VALUE) { c++; if (indeg != null) indeg[x]++; }
        if (c != g.neighborCount()) mismatch++;
        deg[i++] = c;
      }
      System.out.println("SHAPE lucene level" + lv + " nodes=" + cnt + " " + degStats(deg, lv == 0 ? 2 * g.maxConn() : g.maxConn()) + (mismatch > 0 ? " neighborCount_mismatch=" + mismatch : ""));
      if (indeg != null) { int zero = 0; for (final int y : indeg) if (y == 0) zero++; System.out.println("SHAPE lucene level0 " + stat("in-degree", indeg) + " in_degree_zero=" + zero); }
    }
  }

  // ------------------------------------------------------------------ phase work
  static void work(final Map<String, String> o) throws Exception {
    final Path dir = Paths.get(need(o, "dir")), work = Paths.get(need(o, "work")), out = Paths.get(need(o, "out"));
    final int nqArg = Integer.parseInt(o.getOrDefault("nq", "0"));
    final Map<String, Calib> res = readResult(Paths.get(need(o, "result")));
    final int[] nqArms = {-1}; final Map<String, Calib> arms = readArms(Paths.get(need(o, "arms")), nqArms);
    Files.createDirectories(out);
    for (final String arm : new String[] {"jv-FP32", "lu-FP32"}) {
      final Calib r = res.get(arm), a = arms.get(arm);
      check("settings_found_" + arm, r != null && a != null, "result.txt=" + (r == null ? "none" : r.ef + "/" + r.rr + "/" + r.recall) + " arms.txt=" + (a == null ? "none" : a.ef + "/" + a.rr));
      if (r == null || a == null) { finish(); return; }
      check("settings_agree_" + arm, r.ef == a.ef && r.rr == a.rr, "ef/rerank result.txt " + r.ef + "/" + r.rr + " arms.txt " + a.ef + "/" + a.rr);
    }
    final U.Data d = U.load(dir, true, nqArg);
    check("nq_matches_arms_txt", nqArms[0] == d.nq, "arms.txt nq " + nqArms[0] + ", loaded " + d.nq);
    System.out.println("INFO cell dataset=" + d.dataset + " n=" + d.n + " dim=" + d.dim + " sim=" + d.similarity + " nq=" + d.nq + " java=" + System.getProperty("java.version") + " jvector=" + U.vectorization());
    final Calib cj = arms.get("jv-FP32"), cl = arms.get("lu-FP32");
    final List<VectorFloat<?>> baseV = wrap(d.base); final VectorFloat<?>[] qv = wrapQ(d.queries);
    final VectorSimilarityFunction vsfHarness = VectorSimilarityFunction.valueOf(d.similarity);

    // ---- jvector: instrumented path with the harness's similarity (COSINE), and the same walk scored with DOT_PRODUCT
    final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(work.resolve("jv-FP32.vecgraph")));
    final JvRun jv = jvCounted(disk, baseV, qv, vsfHarness, cj.ef, cj.rr, d.n);
    final JvRun jvDot = jvCounted(disk, baseV, qv, VectorSimilarityFunction.DOT_PRODUCT, cj.ef, cj.rr, d.n);
    final double rJv = recall(jv.ids, d.gt), rJvDot = recall(jvDot.ids, d.gt);
    JvRun jvStored = null, jvOracle = null; String extraErr = null;
    try {
      jvStored = jvEntry(disk, baseV, qv, d.gt, vsfHarness, cj.ef, cj.rr, d.n, "stored");
      jvOracle = jvEntry(disk, baseV, qv, d.gt, vsfHarness, cj.ef, cj.rr, d.n, "oracle");
    } catch (final Exception | LinkageError e) { extraErr = e.toString(); }

    // ---- the harness's own searcher for jv-FP32 (same ids expected)
    int jvIdDiff = 0;
    try (Arms.Searcher hs = Arms.open(Arms.spec("jv-FP32"), d, work)) {
      for (int qi = 0; qi < d.nq; qi++) { final int[] h = hs.ids(hs.search(qi, cj.ef, cj.rr)); if (!top10(h).equals(top10(jv.ids[qi]))) jvIdDiff++; }
    }
    long cntBad = 0; for (int qi = 0; qi < d.nq; qi++) if (jv.scored[qi] != jv.visited[qi] + 1L) cntBad++;

    // ---- Lucene
    final Path luDir = work.resolve("lu-FP32");
    try (Lu lu = new Lu(luDir, d.n)) {
      final LuRun L = luCounted(lu, d.queries, cl.ef, cl.rr, d.n);
      final double rLu = recall(L.idsQuery, d.gt);
      int luIdDiffH = 0, luIdDiffR = 0, visDiff = 0, scoredDiff = 0, relNonEq = 0;
      try (Arms.Searcher hs = Arms.open(Arms.spec("lu-FP32"), d, work)) {
        for (int qi = 0; qi < d.nq; qi++) { final int[] h = hs.ids(hs.search(qi, cl.ef, cl.rr)); if (!top10(h).equals(top10(L.idsQuery[qi]))) luIdDiffH++; }
      }
      for (int qi = 0; qi < d.nq; qi++) {
        if (!top10(L.idsReplay[qi]).equals(top10(L.idsQuery[qi]))) luIdDiffR++;
        if (L.visitedReplay[qi] != L.visitedQuery[qi]) visDiff++;
        if (L.scored[qi] != L.visitedReplay[qi]) scoredDiff++;
        if (!"EQUAL_TO".equals(L.relation[qi])) relNonEq++;
      }

      // ---- report
      System.out.println("WORK settings jv-FP32 ef=" + cj.ef + " rerank=" + cj.rr + " (rerankK=" + Math.max(10 * Math.max(cj.rr, 1), efEff(cj.ef, d.n)) + ", topK 10); lu-FP32 ef=" + cl.ef + " rerank=" + cl.rr + " (KnnFloatVectorQuery k=" + Math.max(10 * Math.max(cl.rr, 1), efEff(cl.ef, d.n)) + ", first 10 hits)");
      System.out.println("WORK recall@10 jv-FP32(COSINE)=" + f(rJv, 4) + " jv-FP32(DOT_PRODUCT walk)=" + f(rJvDot, 4) + " lu-FP32=" + f(rLu, 4));
      System.out.println("WORK " + stat("jv-FP32 visited[SearchResult.getVisitedCount]", jv.visited));
      System.out.println("WORK " + stat("jv-FP32 expanded[SearchResult.getExpandedCount]", jv.expanded));
      System.out.println("WORK " + stat("jv-FP32 similarity_computations[counter+0]", jv.scored));
      System.out.println("WORK " + stat("jv-FP32(DOT_PRODUCT) visited", jvDot.visited));
      System.out.println("WORK " + stat("jv-FP32(DOT_PRODUCT) expanded", jvDot.expanded));
      if (extraErr != null) System.out.println("EXTRA entry-point experiment skipped: " + extraErr);
      else {
        int repro = 0; for (int qi = 0; qi < d.nq; qi++) if (jvStored.visited[qi] == jv.visited[qi] && top10(jvStored.ids[qi]).equals(top10(jv.ids[qi]))) repro++;
        System.out.println("EXTRA jv-FP32 entry=stored node reproduces the normal search (same visited and top-10) in " + repro + " of " + d.nq + " queries (the experiment is valid when this is all of them)");
        System.out.println("EXTRA jv-FP32 entry=oracle(exact nearest neighbour of the query) recall@10=" + f(recall(jvOracle.ids, d.gt), 4));
        System.out.println("EXTRA " + stat("jv-FP32 entry=oracle visited", jvOracle.visited));
        System.out.println("EXTRA " + stat("jv-FP32 entry=oracle expanded", jvOracle.expanded));
        System.out.println("EXTRA oracle/stored visited median=" + f(med(jvOracle.visited) / med(jv.visited), 3) + " mean=" + f(mean(sortedCopy(jvOracle.visited)) / mean(sortedCopy(jv.visited)), 3));
      }
      System.out.println("WORK " + stat("lu-FP32 visited[leaf TopDocs.totalHits.value()]", L.visitedQuery));
      System.out.println("WORK " + stat("lu-FP32 visited[replay collector.visitedCount]", L.visitedReplay));
      System.out.println("WORK " + stat("lu-FP32 similarity_computations[score+bulkScore counter]", L.scored));
      System.out.println("WORK " + stat("lu-FP32 expanded_level0[graph.seek(0,..) calls]", L.expandedL0));
      System.out.println("WORK " + stat("lu-FP32 expanded_upper_levels[graph.seek(>0,..) calls]", L.expandedUp));
      System.out.println("WORK " + stat("lu-FP32 edges_scanned[nextNeighbor calls]", L.edges));
      System.out.println("WORK " + stat("lu-FP32 bulkScore_calls", L.bulkCalls));
      final double[] jvS = sortedCopy(jv.scored), luS = sortedCopy(L.scored);
      System.out.println("RATIO jv/lu similarity_computations median=" + f(pct(jvS, 0.5) / pct(luS, 0.5), 3) + " mean=" + f(mean(jvS) / mean(luS), 3) + " p95=" + f(pct(jvS, 0.95) / pct(luS, 0.95), 3));
      System.out.println("RATIO jv/lu expanded_level0 median=" + f(med(jv.expandedL0) / med(L.expandedL0), 3) + " mean=" + f(mean(sortedCopy(jv.expandedL0)) / mean(sortedCopy(L.expandedL0)), 3));
      System.out.println("RATIO per expanded node: jv similarity_computations/expanded mean=" + f(mean(jvS) / mean(sortedCopy(jv.expanded)), 2) + "; lu similarity_computations/expanded_level0 mean=" + f(mean(luS) / mean(sortedCopy(L.expandedL0)), 2));
      int same = 0; for (int qi = 0; qi < d.nq; qi++) if (jv.visited[qi] == jvDot.visited[qi] && top10(jv.ids[qi]).equals(top10(jvDot.ids[qi]))) same++;
      System.out.println("INFO jv COSINE vs DOT_PRODUCT walk: identical visited and top-10 in " + same + " of " + d.nq + " queries (unit vectors, so only float rounding can differ)");
      System.out.println("INFO lu leaf TopDocs relation: EQUAL_TO in " + (d.nq - relNonEq) + " of " + d.nq + " queries");

      // ---- checks
      check("jv_recall_matches_result_txt_3dp", Math.abs(rJv - res.get("jv-FP32").recall) <= 0.0005 + 1e-9, "probe " + f(rJv, 4) + " result.txt " + f(res.get("jv-FP32").recall, 4));
      check("lu_recall_matches_result_txt_3dp", Math.abs(rLu - res.get("lu-FP32").recall) <= 0.0005 + 1e-9, "probe " + f(rLu, 4) + " result.txt " + f(res.get("lu-FP32").recall, 4));
      check("jv_probe_ids_equal_harness_searcher", jvIdDiff == 0, "queries with a different top-10 set: " + jvIdDiff);
      check("lu_probe_ids_equal_harness_searcher", luIdDiffH == 0, "queries with a different top-10 set: " + luIdDiffH);
      check("jv_counter_equals_visited_plus_entry", cntBad == 0, "queries where counter != getVisitedCount()+1: " + cntBad);
      check("lu_replay_visited_equals_query_visited", visDiff == 0, "queries with a different visited count: " + visDiff);
      check("lu_replay_counter_equals_visited", scoredDiff == 0, "queries where scorer calls != collector.visitedCount(): " + scoredDiff);
      check("lu_replay_ids_equal_query_ids", luIdDiffR == 0, "queries with a different top-10 set: " + luIdDiffR);

      // ---- per-query file
      try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out.resolve("perquery.tsv")))) {
        w.println("engine\tqi\tvisited\texpanded_l0\texpanded_upper\tsimilarity_computations\thits10");
        for (int qi = 0; qi < d.nq; qi++) w.println("jv-FP32\t" + qi + "\t" + jv.visited[qi] + "\t" + jv.expandedL0[qi] + "\t" + (jv.expanded[qi] - jv.expandedL0[qi]) + "\t" + jv.scored[qi] + "\t" + hits(jv.ids[qi], d.gt[qi]));
        for (int qi = 0; qi < d.nq; qi++) w.println("jv-FP32-dot\t" + qi + "\t" + jvDot.visited[qi] + "\t" + jvDot.expandedL0[qi] + "\t" + (jvDot.expanded[qi] - jvDot.expandedL0[qi]) + "\t" + jvDot.scored[qi] + "\t" + hits(jvDot.ids[qi], d.gt[qi]));
        for (int qi = 0; qi < d.nq; qi++) w.println("lu-FP32\t" + qi + "\t" + L.visitedQuery[qi] + "\t" + L.expandedL0[qi] + "\t" + L.expandedUp[qi] + "\t" + L.scored[qi] + "\t" + hits(L.idsQuery[qi], d.gt[qi]));
      }

      // ---- graph shape
      shapeJv(disk);
      shapeLu(lu.graph);
    } finally { disk.close(); }
    finish();
  }

  static void finish() {
    System.out.println("CHECKS total=" + checks + " failed=" + failed);
    System.out.flush();
    if (failed > 0) System.exit(3);
  }

  // ------------------------------------------------------------------ phase time (one path per JVM, like a JMH fork; indicative, not an ab.py figure)
  interface Run { Object one(int qi) throws Exception; }

  static void time(final Map<String, String> o) throws Exception {
    final Path dir = Paths.get(need(o, "dir")), work = Paths.get(need(o, "work"));
    final String path = need(o, "path"); final String round = o.getOrDefault("round", "1");
    final int warm = Integer.parseInt(o.getOrDefault("warm", "3")), meas = Integer.parseInt(o.getOrDefault("meas", "7")), nqArg = Integer.parseInt(o.getOrDefault("nq", "0"));
    final int[] nqArms = {-1}; final Map<String, Calib> arms = readArms(Paths.get(need(o, "arms")), nqArms);
    final Calib cj = arms.get("jv-FP32"), cl = arms.get("lu-FP32");
    if (cj == null || cl == null) throw new IllegalStateException("no calib lines in arms.txt");
    final U.Data d = U.load(dir, !path.startsWith("lu-"), nqArg);
    final int nq = d.nq;
    final List<AutoCloseable> toClose = new ArrayList<>(); final Run run;
    switch (path) {
      case "jv-cos": { final Arms.Searcher s = Arms.open(Arms.spec("jv-FP32"), d, work); toClose.add(s); run = qi -> s.search(qi, cj.ef, cj.rr); break; }
      case "lu-harness": { final Arms.Searcher s = Arms.open(Arms.spec("lu-FP32"), d, work); toClose.add(s); run = qi -> s.search(qi, cl.ef, cl.rr); break; }
      case "jv-dot": {
        final OnDiskGraphIndex disk = OnDiskGraphIndex.load(ReaderSupplierFactory.open(work.resolve("jv-FP32.vecgraph"))); toClose.add(disk);
        final List<VectorFloat<?>> baseV = wrap(d.base); final VectorFloat<?>[] qv = wrapQ(d.queries); final GraphSearcher gs = new GraphSearcher(disk); toClose.add(gs);
        final int rerankK = Math.max(10 * Math.max(cj.rr, 1), efEff(cj.ef, d.n));
        run = qi -> { final VectorFloat<?> q = qv[qi]; final ScoreFunction.ExactScoreFunction fp = x -> VectorSimilarityFunction.DOT_PRODUCT.compare(q, baseV.get(x));
          return gs.search(new DefaultSearchScoreProvider(fp), 10, rerankK, 0.0f, 0.0f, io.github.jbellis.jvector.util.Bits.ALL); };
        break;
      }
      case "lu-direct": {
        final Lu lu = new Lu(work.resolve("lu-FP32"), d.n); toClose.add(lu); final int cand = Math.max(10 * Math.max(cl.rr, 1), efEff(cl.ef, d.n));
        run = qi -> { final TopKnnCollector c = new TopKnnCollector(cand, Integer.MAX_VALUE); HnswGraphSearcher.search(lu.scorer(d.queries[qi]), c, lu.graph, null); return c.topDocs(); };
        break;
      }
      default: throw new IllegalArgumentException("path " + path);
    }
    final double[] passMeans = new double[meas]; final long[] pooled = new long[meas * nq];
    for (int p = 0; p < warm + meas; p++) {
      final long[] ns = new long[nq]; long tot = 0;
      for (int qi = 0; qi < nq; qi++) { final long t = System.nanoTime(); sink = run.one(qi); ns[qi] = System.nanoTime() - t; tot += ns[qi]; }
      if (p >= warm) { passMeans[p - warm] = tot / 1e3 / nq; System.arraycopy(ns, 0, pooled, (p - warm) * nq, nq); }
    }
    final double[] pm = passMeans.clone(); Arrays.sort(pm); final double[] pl = sortedCopy(pooled);
    final StringBuilder sb = new StringBuilder(); for (final double x : passMeans) sb.append(sb.length() == 0 ? "" : ",").append(f(x, 1));
    System.out.println("TIME path=" + path + " round=" + round + " nq=" + nq + " warm_passes=" + warm + " measured_passes=" + meas + " mean_us_per_pass=" + sb + " median_of_pass_means_us=" + f(pct(pm, 0.5), 1)
        + " pooled_p50_us=" + f(pct(pl, 0.5) / 1e3, 1) + " pooled_p95_us=" + f(pct(pl, 0.95) / 1e3, 1) + " pooled_p99_us=" + f(pct(pl, 0.99) / 1e3, 1));
    for (final AutoCloseable c : toClose) { try { c.close(); } catch (final Exception e) { /* nothing to do */ } }
  }

  // ------------------------------------------------------------------ phase micro (cost of one fp32 similarity computation)
  static double nsPer(final int reps, final long totalNs, final int len) { return (double) totalNs / ((double) reps * len); }

  static void micro(final Map<String, String> o) throws Exception {
    final Path dir = Paths.get(need(o, "dir")), work = Paths.get(need(o, "work"));
    final int len = Integer.parseInt(o.getOrDefault("len", "200000")), rounds = 6;
    final U.Data d = U.load(dir, true, 1);
    final List<VectorFloat<?>> baseV = wrap(d.base); final VectorFloat<?> q = U.vec(d.queries[0]); final float[] qf = d.queries[0];
    final Random rnd = new Random(1); final int[] rand = new int[len], hot = new int[len]; final int[] hot64 = new int[64];
    for (int i = 0; i < len; i++) rand[i] = rnd.nextInt(d.n);
    for (int i = 0; i < 64; i++) hot64[i] = rnd.nextInt(d.n);
    for (int i = 0; i < len; i++) hot[i] = hot64[i & 63];
    System.out.println("MICRO info n=" + d.n + " dim=" + d.dim + " compares_per_round=" + len + " rounds=" + rounds + " (first round dropped)");
    for (final VectorSimilarityFunction v : new VectorSimilarityFunction[] {VectorSimilarityFunction.valueOf(d.similarity), VectorSimilarityFunction.DOT_PRODUCT}) {
      for (final String pat : new String[] {"random", "hot64"}) {
        final int[] ids = pat.equals("random") ? rand : hot; final double[] r = new double[rounds - 1];
        for (int k = 0; k < rounds; k++) {
          float acc = 0; final long t = System.nanoTime();
          for (int i = 0; i < len; i++) acc += v.compare(q, baseV.get(ids[i]));
          final long dt = System.nanoTime() - t; fsink = acc; if (k > 0) r[k - 1] = nsPer(1, dt, len);
        }
        Arrays.sort(r); System.out.println("MICRO jvector " + v + " " + pat + " ns_per_compare_median=" + f(r[r.length / 2], 1) + " min=" + f(r[0], 1));
      }
    }
    try (Lu lu = new Lu(work.resolve("lu-FP32"), d.n)) {
      final RandomVectorScorer sc = lu.scorer(qf); final int[] chunk = new int[32]; final float[] sco = new float[32];
      for (final String pat : new String[] {"random", "hot64"}) {
        final int[] ids = pat.equals("random") ? rand : hot;
        final double[] r1 = new double[rounds - 1], r2 = new double[rounds - 1];
        for (int k = 0; k < rounds; k++) {
          float acc = 0; long t = System.nanoTime();
          for (int i = 0; i < len; i++) acc += sc.score(ids[i]);
          final long dt1 = System.nanoTime() - t; fsink = acc; acc = 0;
          t = System.nanoTime();
          for (int i = 0; i + 32 <= len; i += 32) { System.arraycopy(ids, i, chunk, 0, 32); acc += sc.bulkScore(chunk, sco, 32); }
          final long dt2 = System.nanoTime() - t; fsink = acc;
          if (k > 0) { r1[k - 1] = nsPer(1, dt1, len); r2[k - 1] = nsPer(1, dt2, len / 32 * 32); }
        }
        Arrays.sort(r1); Arrays.sort(r2);
        System.out.println("MICRO lucene " + lu.sim + " score(node) " + pat + " ns_per_compare_median=" + f(r1[r1.length / 2], 1) + " min=" + f(r1[0], 1));
        System.out.println("MICRO lucene " + lu.sim + " bulkScore(32 nodes) " + pat + " ns_per_compare_median=" + f(r2[r2.length / 2], 1) + " min=" + f(r2[0], 1));
      }
    }
  }

  public static void main(final String[] a) throws Exception {
    if (a.length < 1) throw new IllegalArgumentException("work|time|micro --dir D --work W ...");
    final Map<String, String> o = args(a);
    switch (a[0]) {
      case "work": work(o); break;
      case "time": time(o); break;
      case "micro": micro(o); break;
      default: throw new IllegalArgumentException("phase " + a[0]);
    }
  }
}
