// Minimal repro for the upstream report: jvector's own GraphIndexBuilder, no other code. One build per JVM; compare the same program with
// -Djvector.enable_native_vectorization=false (Panama) and without it (Highway/native by default in 4.0.2).
//   java --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED [-Djvector.enable_native_vectorization=false] -cp jvector-4.0.2.jar:agrona-1.20.0.jar:slf4j-api.jar JvRepro.java 100000 random
//   java ...                                                                                                                                    JvRepro.java 100000 /path/sift_base.fvecs
import io.github.jbellis.jvector.graph.GraphIndexBuilder;
import io.github.jbellis.jvector.graph.ListRandomAccessVectorValues;
import io.github.jbellis.jvector.graph.similarity.BuildScoreProvider;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

import java.io.DataInputStream;
import java.io.BufferedInputStream;
import java.io.FileInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class JvRepro {
  static final int DIM = 128;

  public static void main(final String[] a) throws Exception {
    final int n = Integer.parseInt(a[0]);
    final VectorizationProvider vp = VectorizationProvider.getInstance();
    final VectorTypeSupport vts = vp.getVectorTypeSupport();
    System.out.println("provider " + vp.getClass().getSimpleName() + ", float vector " + vts.createFloatVector(DIM).getClass().getSimpleName() + ", cpus "
        + Runtime.getRuntime().availableProcessors() + ", java " + System.getProperty("java.version"));
    final List<VectorFloat<?>> vecs = new ArrayList<>(n);
    if (a[1].equals("random")) {
      final Random r = new Random(42);
      for (int i = 0; i < n; i++) {
        final float[] v = new float[DIM];
        for (int j = 0; j < DIM; j++)
          v[j] = (float) r.nextGaussian();
        vecs.add(vts.createFloatVector(v));
      }
    } else {
      // .fvecs: per vector a little-endian int dimension (128) followed by that many little-endian floats
      try (DataInputStream in = new DataInputStream(new BufferedInputStream(new FileInputStream(a[1]), 1 << 20))) {
        final byte[] rec = new byte[4 + DIM * 4];
        for (int i = 0; i < n; i++) {
          in.readFully(rec);
          final ByteBuffer b = ByteBuffer.wrap(rec).order(ByteOrder.LITTLE_ENDIAN);
          if (b.getInt() != DIM)
            throw new IllegalStateException("expected 128-d vectors");
          final float[] v = new float[DIM];
          for (int j = 0; j < DIM; j++)
            v[j] = b.getFloat();
          vecs.add(vts.createFloatVector(v));
        }
      }
    }
    final var ravv = new ListRandomAccessVectorValues(vecs, DIM);
    final BuildScoreProvider bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VectorSimilarityFunction.EUCLIDEAN);
    final long t0 = System.nanoTime();
    // M 32, beamWidth (efConstruction) 100, neighborOverflow 1.2, alpha 1.2, hierarchy on
    try (GraphIndexBuilder builder = new GraphIndexBuilder(bsp, DIM, 32, 100, 1.2f, 1.2f, true)) {
      final var graph = builder.build(ravv);
      System.out.printf("build %.3f s, %d nodes%n", (System.nanoTime() - t0) / 1e9, graph.size());
    }
    System.exit(0);
  }
}
