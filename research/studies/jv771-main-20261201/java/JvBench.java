// jv771: the JvRepro program of datastax/jvector#771 plus a provenance line before the build and a search phase after it. The data
// loading, the builder parameters and the timed build section are those of JvRepro; the build timer stops before any search code runs.
// Usage: JvBench N BASE.fvecs QUERY.fvecs GT.ivecs WARM_PASSES TIMED_PASSES THREADS   (-Djv.dim=128|768)
import io.github.jbellis.jvector.bench.Prov;
import io.github.jbellis.jvector.graph.GraphIndexBuilder;
import io.github.jbellis.jvector.graph.GraphSearcher;
import io.github.jbellis.jvector.graph.ImmutableGraphIndex;
import io.github.jbellis.jvector.graph.ListRandomAccessVectorValues;
import io.github.jbellis.jvector.graph.SearchResult;
import io.github.jbellis.jvector.graph.similarity.BuildScoreProvider;
import io.github.jbellis.jvector.graph.similarity.DefaultSearchScoreProvider;
import io.github.jbellis.jvector.util.Bits;
import io.github.jbellis.jvector.vector.VectorSimilarityFunction;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class JvBench {
  static final int DIM = Integer.getInteger("jv.dim", 128);
  static final int TOPK = 10, EF = 100;

  /** .fvecs / .ivecs: per row a little-endian int length followed by that many little-endian 4-byte values. */
  static List<ByteBuffer> rows(final String file, final int n, final int width) throws IOException {
    final List<ByteBuffer> out = new ArrayList<>(n);
    try (DataInputStream in = new DataInputStream(new BufferedInputStream(new FileInputStream(file), 1 << 20))) {
      final byte[] rec = new byte[4 + width * 4];
      for (int i = 0; i < n; i++) {
        in.readFully(rec);
        final ByteBuffer b = ByteBuffer.wrap(rec.clone()).order(ByteOrder.LITTLE_ENDIAN);
        if (b.getInt() != width)
          throw new IllegalStateException(file + ": expected rows of " + width);
        out.add(b);
      }
    }
    return out;
  }

  static List<VectorFloat<?>> vectors(final VectorTypeSupport vts, final String file, final int n) throws IOException {
    final List<VectorFloat<?>> vecs = new ArrayList<>(n);
    for (final ByteBuffer b : rows(file, n, DIM)) {
      final float[] v = new float[DIM];
      for (int j = 0; j < DIM; j++)
        v[j] = b.getFloat();
      vecs.add(vts.createFloatVector(v));
    }
    return vecs;
  }

  static SearchResult search(final GraphSearcher s, final VectorFloat<?> q, final ListRandomAccessVectorValues ravv) {
    return s.search(DefaultSearchScoreProvider.exact(q, VectorSimilarityFunction.EUCLIDEAN, ravv), TOPK, EF, 0.0f, 0.0f, Bits.ALL);
  }

  public static void main(final String[] a) throws Exception {
    final int n = Integer.parseInt(a[0]);
    final int nq = Integer.getInteger("jv.queries", 10000), ngt = Integer.getInteger("jv.gt", 1000);
    final int warm = Integer.parseInt(a[4]), passes = Integer.parseInt(a[5]), threads = Integer.parseInt(a[6]);
    Prov.print("jvbench", DIM);
    final VectorizationProvider vp = VectorizationProvider.getInstance();
    final VectorTypeSupport vts = vp.getVectorTypeSupport();
    final List<VectorFloat<?>> vecs = vectors(vts, a[1], n);
    final List<VectorFloat<?>> queries = vectors(vts, a[2], nq);
    final List<ByteBuffer> truth = rows(a[3], ngt, TOPK);
    final var ravv = new ListRandomAccessVectorValues(vecs, DIM);
    final BuildScoreProvider bsp = BuildScoreProvider.randomAccessScoreProvider(ravv, VectorSimilarityFunction.EUCLIDEAN);
    final long t0 = System.nanoTime();
    try (GraphIndexBuilder builder = new GraphIndexBuilder(bsp, DIM, 32, 100, 1.2f, 1.2f, true)) {
      final ImmutableGraphIndex graph = builder.build(ravv);
      System.out.printf("BUILD seconds=%.3f nodes=%d%n", (System.nanoTime() - t0) / 1e9, graph.size());

      // search phase: single thread for latency, then THREADS threads for throughput; every query is an exact-score search
      final long[] lat = new long[nq * passes];
      long hits = 0, sink = 0;
      try (GraphSearcher s = new GraphSearcher(graph)) {
        for (int p = 0; p < warm; p++)
          for (int i = 0; i < nq; i++)
            sink += search(s, queries.get(i), ravv).getNodes().length;
        for (int p = 0; p < passes; p++)
          for (int i = 0; i < nq; i++) {
            final long b = System.nanoTime();
            final SearchResult r = search(s, queries.get(i), ravv);
            lat[p * nq + i] = System.nanoTime() - b;
            sink += r.getNodes().length;
            if (p == 0 && i < ngt) {
              final int[] want = new int[TOPK];
              truth.get(i).duplicate().order(ByteOrder.LITTLE_ENDIAN).position(4).asIntBuffer().get(want);
              Arrays.sort(want);
              for (final var node : r.getNodes())
                if (Arrays.binarySearch(want, node.node) >= 0)
                  hits++;
            }
          }
      }
      final double mean = Arrays.stream(lat).average().orElseThrow() / 1e3;
      Arrays.sort(lat);
      final var pool = Executors.newFixedThreadPool(threads);
      final GraphSearcher[] searchers = new GraphSearcher[threads];
      for (int t = 0; t < threads; t++)
        searchers[t] = new GraphSearcher(graph);
      double qps = 0;
      for (int phase = 0; phase < 2; phase++) { // phase 0 warms the threads (one pass), phase 1 is timed
        final int total = nq * (phase == 0 ? 1 : passes);
        final AtomicInteger next = new AtomicInteger();
        final List<Future<Long>> futures = new ArrayList<>(threads);
        final long b = System.nanoTime();
        for (int t = 0; t < threads; t++) {
          final GraphSearcher s = searchers[t];
          futures.add(pool.submit(() -> {
            long c = 0;
            for (int i = next.getAndIncrement(); i < total; i = next.getAndIncrement())
              c += search(s, queries.get(i % nq), ravv).getNodes().length;
            return c;
          }));
        }
        for (final var f : futures)
          sink += f.get();
        qps = total / ((System.nanoTime() - b) / 1e9);
      }
      pool.shutdown();
      for (final GraphSearcher s : searchers)
        s.close();
      System.out.printf("SEARCH p50_us=%.2f mean_us=%.2f p99_us=%.2f qps_mt=%.1f recall=%.5f queries=%d passes=%d threads=%d sink=%d%n",
          lat[lat.length / 2] / 1e3, mean, lat[(int) (lat.length * 0.99)] / 1e3, qps, hits / (double) (ngt * TOPK), nq, passes, threads, sink);
    }
    System.out.println("DONE");
    System.exit(0);
  }
}
