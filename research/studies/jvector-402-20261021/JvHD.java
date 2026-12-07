// REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Arrays;
import java.util.Random;

/**
 * JvHD DBDIR DIM N: ArcadeDB LSM_VECTOR build (FLAT, EUCLIDEAN, maxConnections 32, beamWidth 100, addHierarchy, as JvBuild) on SYNTHETIC CLUSTERED vectors, fixed seeds,
 * then search p50 at ef 100 over 300 queries (one warm-up pass first). Prints "RESULT build load_s= index_s= graph_s=" (same line as JvBuild) and "RESULT search p50_ms=".
 * Data: 64 centres ~ N(0,1)^DIM, each point = a random centre + 0.35 * N(0,1)^DIM noise (seed 42); queries the same way (seed 43), so they sit in the clusters.
 */
public class JvHD {
  static final int CENTRES = 64, NQ = 300, K = 10, EF = 100;

  static float[][] gen(final int n, final int dim, final long seed, final float[][] centres) {
    final Random r = new Random(seed);
    final float[][] v = new float[n][dim];
    for (int i = 0; i < n; i++) {
      final float[] c = centres[r.nextInt(CENTRES)];
      for (int j = 0; j < dim; j++)
        v[i][j] = c[j] + 0.35f * (float) r.nextGaussian();
    }
    return v;
  }

  public static void main(final String[] a) throws Exception {
    final int dim = Integer.parseInt(a[1]), n = Integer.parseInt(a[2]);
    final var vp = com.arcadedb.utility.VectorApiSupport.jvectorProvider();
    System.out.println("RESULT provider " + vp.getClass().getSimpleName() + " floatvec " + vp.getVectorTypeSupport().createFloatVector(dim).getClass().getSimpleName() + " cpus "
        + Runtime.getRuntime().availableProcessors() + " dim " + dim + " n " + n);
    final Random cr = new Random(41);
    final float[][] centres = new float[CENTRES][dim];
    for (final float[] c : centres)
      for (int j = 0; j < dim; j++)
        c[j] = (float) cr.nextGaussian();
    final float[][] train = gen(n, dim, 42, centres), qs = gen(NQ, dim, 43, centres);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    final Database db = f.create();
    db.getSchema().createVertexType("Article");
    db.getSchema().getType("Article").createProperty("vid", com.arcadedb.schema.Type.INTEGER);
    db.getSchema().getType("Article").createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    final long b0 = System.nanoTime();
    try (GraphBatch gb = db.batch().withBatchSize(10000).withCommitEvery(10000).withWAL(true).build()) {
      for (int s = 0; s < n; s += 10000) {
        final int e = Math.min(n, s + 10000);
        final Object[][] rows = new Object[e - s][];
        for (int i = s; i < e; i++)
          rows[i - s] = new Object[] { "vid", i, "embedding", train[i] };
        gb.createVertices("Article", rows);
      }
    }
    final long b1 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 32, \"beamWidth\": 100, "
        + "\"storeVectorsInGraph\": false, \"addHierarchy\": true }");
    final long b2 = System.nanoTime();
    search(db, train[0]); // the graph is built lazily after the index is created; one search forces and waits for it
    final long b3 = System.nanoTime();
    System.out.printf("RESULT build load_s=%.3f index_s=%.3f graph_s=%.3f%n", (b1 - b0) / 1e9, (b2 - b1) / 1e9, (b3 - b2) / 1e9);
    for (final float[] q : qs)
      search(db, q); // warm-up pass
    final double[] t = new double[NQ];
    for (int i = 0; i < NQ; i++) {
      final long s = System.nanoTime();
      search(db, qs[i]);
      t[i] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(t);
    System.out.printf("RESULT search p50_ms=%.3f p95_ms=%.3f ef=%d%n", t[NQ / 2], t[(int) (NQ * 0.95)], EF);
    db.close();
    System.out.println("RESULT done");
    System.exit(0);
  }

  static int search(final Database db, final float[] q) {
    int c = 0;
    try (ResultSet rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Article[embedding]", q, K, EF)) {
      while (rs.hasNext()) { rs.next(); c++; }
    }
    return c;
  }
}
