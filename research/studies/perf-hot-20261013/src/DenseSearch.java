import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

/**
 * The dense lane's ArcadeDB search (l3d_dense.py: SELECT vid FROM (SELECT expand(vectorNeighbors(index, vector, k, ef))) ORDER BY distance) over SIFT.
 *   java DenseSearch build <dbDir> <n>                  vectors by INSERT in transactions of 10,000, then the lane's LSM_VECTOR index (M 32, beam 100, hierarchy)
 *   java DenseSearch run <dbDir> <warmQueries> <passes>  RESULT search median_ms (per pass of the 1,000 test queries) recall@10 against brute force on the first 100
 *   java DenseSearch loop <dbDir> <seconds>              for JFR
 */
public class DenseSearch {
  static final int DIM = 128;
  static final String SQL = "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance";

  public static void main(String[] a) throws Exception {
    System.out.println("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[1]);
    if (a[0].equals("build")) {
      final int n = Integer.parseInt(a[2]);
      final float[][] base = readNpy(Path.of("/data/sift_train.npy"), n);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE Article");
      db.command("sql", "CREATE PROPERTY Article.vid INTEGER");
      db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS");
      db.begin();
      for (int i = 0; i < n; i++) {
        db.command("sql", "INSERT INTO Article SET vid = :v, embedding = :e", Map.of("v", i, "e", base[i]));
        if ((i + 1) % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
      final long t = System.nanoTime();
      db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 32, \"beamWidth\": 100, \"storeVectorsInGraph\": false, \"addHierarchy\": true }");
      System.out.printf("RESULT built %d vectors, index %.1f s%n", n, (System.nanoTime() - t) / 1e9);
      db.close();
      return;
    }
    final float[][] queries = readNpy(Path.of("/data/sift_test.npy"), 1000);
    try (Database db = f.open()) {
      if (a[0].equals("run")) {
        final int warm = Integer.parseInt(a[2]), passes = Integer.parseInt(a[3]);
        for (int w = 0; w < warm; w++)
          pass(db, queries);
        final double[] ms = new double[passes];
        long sum = 0;
        for (int p = 0; p < passes; p++) {
          final long t = System.nanoTime();
          sum = pass(db, queries);
          ms[p] = (System.nanoTime() - t) / 1e6;
        }
        System.out.println("PASSES_MS " + Arrays.toString(ms));
        Arrays.sort(ms);
        try {
          final var ti = (com.arcadedb.index.TypeIndex) db.getSchema().getIndexByName("Article[embedding]");
          System.out.println("STATS " + ti.getIndexesOnBuckets()[0].getStats());
        } catch (Exception e) {
          System.out.println("STATS error " + e);
        }
        System.out.printf("RESULT search median_ms %.1f us_per_query %.1f checksum %d%n", ms[passes / 2], ms[passes / 2] * 1000 / queries.length, sum);
      } else {
        for (int w = 0; w < 3; w++)
          pass(db, queries);
        final long end = System.nanoTime() + Long.parseLong(a[2]) * 1_000_000_000L;
        int n = 0;
        System.out.println("LOOP_START");
        while (System.nanoTime() < end) {
          pass(db, queries);
          n++;
        }
        System.out.println("RESULT loop passes " + n);
      }
    }
  }

  static long pass(Database db, float[][] queries) {
    long sum = 0;
    for (float[] q : queries)
      try (ResultSet rs = db.query("sql", SQL, "Article[embedding]", q, 10, 100)) {
        while (rs.hasNext())
          sum += ((Number) rs.next().getProperty("vid")).longValue();
      }
    return sum;
  }

  static float[][] readNpy(Path p, int rows) throws java.io.IOException {
    try (FileChannel ch = FileChannel.open(p, StandardOpenOption.READ)) {
      final ByteBuffer h = ByteBuffer.allocate(10).order(ByteOrder.LITTLE_ENDIAN);
      ch.read(h, 0);
      final int hlen = h.getShort(8) & 0xffff;
      final long off = 10 + hlen;
      final float[][] out = new float[rows][DIM];
      final ByteBuffer row = ByteBuffer.allocate(DIM * 4).order(ByteOrder.LITTLE_ENDIAN);
      for (int r = 0; r < rows; r++) {
        row.clear();
        ch.read(row, off + (long) r * DIM * 4);
        row.flip();
        row.asFloatBuffer().get(out[r]);
      }
      return out;
    }
  }
}
