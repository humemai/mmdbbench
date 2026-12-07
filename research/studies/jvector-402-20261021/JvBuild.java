// REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.GraphBatch;

import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

/** JvBuild DBDIR QUANT(NONE|INT8) N: ArcadeDB LSM_VECTOR build only (no search), SIFT train first N, same settings as Jv402. */
public class JvBuild {
  static final int DIM = 128;

  static float[][] load(final String p, final int n) throws Exception {
    try (RandomAccessFile f = new RandomAccessFile(p, "r"); FileChannel c = f.getChannel()) {
      final ByteBuffer b = ByteBuffer.allocate(n * DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      c.position(128);
      while (b.hasRemaining() && c.read(b) > 0) { }
      b.flip();
      final float[][] r = new float[n][DIM];
      for (int i = 0; i < n; i++)
        for (int j = 0; j < DIM; j++)
          r[i][j] = b.getFloat();
      return r;
    }
  }

  public static void main(final String[] a) throws Exception {
    final boolean int8 = a[1].equals("INT8");
    final int n = Integer.parseInt(a[2]);
    final var vp = com.arcadedb.utility.VectorApiSupport.jvectorProvider();
    System.out.println("RESULT provider " + vp.getClass().getSimpleName() + " floatvec " + vp.getVectorTypeSupport().createFloatVector(DIM).getClass().getSimpleName() + " cpus "
        + Runtime.getRuntime().availableProcessors());
    final float[][] train = load("/data/dense1m/sift_train.npy", n);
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
    db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 32, \"beamWidth\": 100, "
        + (int8 ? "\"quantization\": \"INT8\", " : "") + "\"storeVectorsInGraph\": false, \"addHierarchy\": true }");
    final long b2 = System.nanoTime();
    // the graph is built lazily after the index is created; one search forces and waits for it (not timed separately)
    try (var rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Article[embedding]", train[0], 10, 100)) {
      while (rs.hasNext()) rs.next();
    }
    final long b3 = System.nanoTime();
    System.out.printf("RESULT build load_s=%.3f index_s=%.3f graph_s=%.3f%n", (b1 - b0) / 1e9, (b2 - b1) / 1e9, (b3 - b2) / 1e9);
    db.close();
    System.out.println("RESULT done");
    System.exit(0);
  }
}
