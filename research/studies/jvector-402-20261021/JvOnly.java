// REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
import io.github.jbellis.jvector.graph.GraphIndexBuilder;
import io.github.jbellis.jvector.graph.ListRandomAccessVectorValues;
import io.github.jbellis.jvector.graph.similarity.BuildScoreProvider;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.ArrayList;
import java.util.List;

/** JvOnly N: jvector's own GraphIndexBuilder on the first N SIFT train vectors (EUCLIDEAN, M 32, beamWidth 100, overflow 1.2, alpha 1.2, hierarchy), no ArcadeDB code. */
public class JvOnly {
  static final int DIM = 128;

  public static void main(final String[] a) throws Exception {
    final int n = Integer.parseInt(a[0]);
    final VectorizationProvider vp = VectorizationProvider.getInstance();
    final VectorTypeSupport vts = vp.getVectorTypeSupport();
    System.out.println("RESULT provider " + vp.getClass().getSimpleName() + " floatvec " + vts.createFloatVector(DIM).getClass().getSimpleName() + " cpus "
        + Runtime.getRuntime().availableProcessors());
    final List<VectorFloat<?>> vecs = new ArrayList<>(n);
    try (RandomAccessFile f = new RandomAccessFile("/data/dense1m/sift_train.npy", "r"); FileChannel c = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate(n * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      c.position(128);
      while (b.hasRemaining() && c.read(b) > 0) { }
      b.flip();
      for (int i = 0; i < n; i++) {
        final float[] v = new float[DIM];
        for (int j = 0; j < DIM; j++)
          v[j] = b.getFloat();
        vecs.add(vts.createFloatVector(v));
      }
    }
    final var ravv = new ListRandomAccessVectorValues(vecs, DIM);
    final BuildScoreProvider bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VectorSimilarityFunction.EUCLIDEAN);
    final long t0 = System.nanoTime();
    try (GraphIndexBuilder builder = new GraphIndexBuilder(bsp, DIM, 32, 100, 1.2f, 1.2f, true)) {
      final var graph = builder.build(ravv);
      System.out.printf("RESULT build index_s=%.3f nodes=%d%n", (System.nanoTime() - t0) / 1e9, graph.size());
    }
    System.out.println("RESULT done");
    System.exit(0);
  }
}
