// REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
import io.github.jbellis.jvector.graph.*;
import io.github.jbellis.jvector.graph.similarity.BuildScoreProvider;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;
import java.util.*;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinTask;
import java.util.stream.IntStream;

/**
 * The raw jvector graph build with the parameters LSMVectorIndex passes for the lane's DDL (maxConnections 32, beamWidth 100, overflow 1.2,
 * alpha 1.2, addHierarchy true, concurrent updates, one ForkJoinPool of <threads> for SIMD and parallel work), over ListRandomAccessVectorValues,
 * with the same insertion (IntStream.range.parallel inside the pool) and cleanup() as the engine. No ArcadeDB code runs.
 *   java JvBuild <trainNpy> <n> <threads> <tag>
 */
public class JvBuild {
  static final VectorTypeSupport vts = VectorizationProvider.getInstance().getVectorTypeSupport();
  public static void main(String[] a) throws Exception {
    Npy tr = new Npy(a[0]); int n = Integer.parseInt(a[1]); int th = Integer.parseInt(a[2]);
    List<VectorFloat<?>> list = new ArrayList<>(n);
    for (int i = 0; i < n; i++) list.add(vts.createFloatVector(DenseTail.vec(tr, i)));
    RandomAccessVectorValues ravv = new ListRandomAccessVectorValues(list, tr.cols);
    ForkJoinPool pool = new ForkJoinPool(th);
    GraphIndexBuilder b = new GraphIndexBuilder(BuildScoreProvider.randomAccessScoreProvider(ravv, VectorSimilarityFunction.EUCLIDEAN),
        tr.cols, 32, 100, 1.2f, 1.2f, true, true, pool, pool);
    long t0 = System.nanoTime();
    ForkJoinTask<?> ins = pool.submit(() -> IntStream.range(0, n).parallel().forEach(i -> b.addGraphNode(i, ravv.getVector(i))));
    ins.join();
    double insS = (System.nanoTime() - t0) / 1e9;
    pool.submit(b::cleanup).join();
    double tot = (System.nanoTime() - t0) / 1e9;
    DenseTail.ev("event", "jvector_build", "tag", a[3], "n", n, "threads", th, "insert_s", insS, "total_s", tot, "vec_per_s", n / tot, "vec_per_s_insert_only", n / insS);
    b.close();
  }
}
