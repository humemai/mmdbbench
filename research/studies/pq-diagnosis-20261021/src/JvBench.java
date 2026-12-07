// REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
import io.github.jbellis.jvector.graph.*;
import io.github.jbellis.jvector.graph.disk.OnDiskGraphIndex;
import io.github.jbellis.jvector.graph.similarity.*;
import io.github.jbellis.jvector.quantization.*;
import io.github.jbellis.jvector.util.Bits;
import io.github.jbellis.jvector.util.PhysicalCoreExecutor;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;
import java.nio.file.*;
import java.util.*;

/** args: trainNpy testNpy gtNpy out.jsonl workDir. Same graph parameters as ArcadeDB's index in ArcadeRun
 *  (M=32 beam=100 overflow=1.2 alpha=1.2, no hierarchy, EUCLIDEAN). */
public class JvBench {
  static final VectorTypeSupport vts = VectorizationProvider.getInstance().getVectorTypeSupport();
  static final VectorSimilarityFunction VSF = VectorSimilarityFunction.EUCLIDEAN;
  static final int K = 10, DIM = 128;
  static java.io.PrintStream out;
  static String jl(Object... kv) {
    StringBuilder sb = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) {
      if (i > 0) sb.append(',');
      sb.append('"').append(kv[i]).append("\":");
      Object v = kv[i + 1];
      sb.append(v instanceof String ? "\"" + v + "\"" : String.valueOf(v));
    }
    return sb.append('}').toString();
  }
  static long used() { System.gc(); Runtime r = Runtime.getRuntime(); return (r.totalMemory() - r.freeMemory()) >> 20; }

  public static void main(String[] a) throws Exception {
    Npy tr = new Npy(a[0]), te = new Npy(a[1]), gt = new Npy(a[2]);
    out = new java.io.PrintStream(new java.io.FileOutputStream(a[3], true), true);
    Path work = Path.of(a[4]);
    int n = tr.rows, NQ = te.rows;
    List<VectorFloat<?>> list = new ArrayList<>(n);
    for (int i = 0; i < n; i++) list.add(vts.createFloatVector(tr.floats(i)));
    RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(list, DIM);
    int[][] truth = new int[NQ][];
    VectorFloat<?>[] qs = new VectorFloat<?>[NQ];
    for (int i = 0; i < NQ; i++) { truth[i] = gt.ints(i, K); qs[i] = vts.createFloatVector(te.floats(i)); }
    out.println(jl("event", "loaded", "n", n, "heap_live_mb", used(), "vmhwm_mb", Npy.vmKb("VmHWM") >> 10));

    // reference graph: exact scores at build time
    long t0 = System.nanoTime();
    GraphIndexBuilder gb = new GraphIndexBuilder(BuildScoreProvider.randomAccessScoreProvider(ravv, VSF), DIM, 32, 100, 1.2f, 1.2f, false);
    ImmutableGraphIndex gExact = gb.build(ravv);
    double bs = (System.nanoTime() - t0) / 1e9;
    out.println(jl("event", "graph_build", "graph", "exact_build", "build_s", bs, "vmhwm_mb", Npy.vmKb("VmHWM") >> 10, "heap_live_mb", used()));
    Path gp = work.resolve("exact.graph");
    Files.deleteIfExists(gp);
    OnDiskGraphIndex.write(gExact, ravv, gp);
    out.println(jl("event", "disk", "what", "jvector OnDiskGraphIndex of exact graph incl. inline fp32 vectors", "bytes", Files.size(gp)));
    Files.delete(gp);
    sweep("exact_build", "exact", gExact, ravv, null, qs, truth);

    int[][] cfg = { {32, 1}, {16, 1}, {64, 1}, {32, 0} }; // {subspaces, centerGlobally}
    for (int[] c : cfg) {
      int m = c[0]; boolean center = c[1] == 1;
      String tag = "pq" + m + (center ? "" : "_nocenter");
      long t1 = System.nanoTime();
      ProductQuantization pq = ProductQuantization.compute(ravv, m, 256, center);
      double trainS = (System.nanoTime() - t1) / 1e9;
      long t2 = System.nanoTime();
      PQVectors pqv = PQVectors.encodeAndBuild(pq, n, ravv, PhysicalCoreExecutor.pool());
      double encS = (System.nanoTime() - t2) / 1e9;
      out.println(jl("event", "pq", "tag", tag, "m", m, "center", center, "train_s", trainS, "encode_s", encS,
          "codes_bytes", (long) n * m, "codebook_bytes", 256L * DIM * 4, "vmhwm_mb", Npy.vmKb("VmHWM") >> 10));
      // search the exact-built graph through PQ
      sweep("exact_build", tag, gExact, ravv, pqv, qs, truth);
      if (center) { // graph built from PQ scores, the way ArcadeDB builds it
        long t3 = System.nanoTime();
        GraphIndexBuilder gb2 = new GraphIndexBuilder(BuildScoreProvider.pqBuildScoreProvider(VSF, pqv), DIM, 32, 100, 1.2f, 1.2f, false);
        ImmutableGraphIndex gPq = gb2.build(ravv);
        out.println(jl("event", "graph_build", "graph", "pq_build_" + tag, "build_s", (System.nanoTime() - t3) / 1e9,
            "vmhwm_mb", Npy.vmKb("VmHWM") >> 10, "heap_live_mb", used()));
        sweep("pq_build_" + tag, "exact", gPq, ravv, null, qs, truth);
        sweep("pq_build_" + tag, tag, gPq, ravv, pqv, qs, truth);
      }
    }
    out.println(jl("event", "final", "vmhwm_mb", Npy.vmKb("VmHWM") >> 10, "heap_live_mb", used()));
  }

  /** pqv == null: exact search. Otherwise two modes: pq_only (ArcadeDB-style, reranker = PQ score) and pq_rerank (fp32 rerank). */
  static void sweep(String graphTag, String pqTag, ImmutableGraphIndex g, RandomAccessVectorValues ravv, PQVectors pqv,
      VectorFloat<?>[] qs, int[][] truth) throws Exception {
    String[] modes = pqv == null ? new String[] {"exact"} : new String[] {"pq_only", "pq_rerank"};
    for (String mode : modes) {
      for (int beam : new int[] {10, 50, 100, 200, 400}) {
        double rec = 0;
        long t = System.nanoTime();
        try (GraphSearcher s = new GraphSearcher(g)) {
          for (int i = 0; i < qs.length; i++) {
            VectorFloat<?> q = qs[i];
            SearchScoreProvider ssp;
            if (pqv == null) ssp = DefaultSearchScoreProvider.exact(q, VSF, ravv);
            else {
              ScoreFunction.ApproximateScoreFunction approx = pqv.precomputedScoreFunctionFor(q, VSF);
              ScoreFunction.ExactScoreFunction rr = mode.equals("pq_only") ? o -> approx.similarityTo(o)
                  : o -> VSF.compare(q, ravv.getVector(o));
              ssp = new DefaultSearchScoreProvider(approx, rr);
            }
            SearchResult r = s.search(ssp, K, beam, 0.0f, 0.0f, Bits.ALL);
            int h = 0;
            for (SearchResult.NodeScore ns : r.getNodes()) for (int tt : truth[i]) if (ns.node == tt) { h++; break; }
            rec += h / (double) K;
          }
        }
        out.println(jl("event", "recall", "graph", graphTag, "search", pqTag, "mode", mode, "beam", beam,
            "recall10", rec / qs.length, "ms_per_query_indicative", (System.nanoTime() - t) / 1e6 / qs.length));
      }
    }
  }
}
