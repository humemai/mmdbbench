import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Random;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * A search on an LSM_VECTOR index waits for the whole of an explicit buildVectorGraphNow(), although the index
 * already has a graph in memory. Nothing writes during the build. Args: DB_DIR [N=20000] [DIM=128]
 */
public class ExplicitBuildStallsSearch {
  public static void main(final String[] a) throws Exception {
    final int n = a.length > 1 ? Integer.parseInt(a[1]) : 20000, dim = a.length > 2 ? Integer.parseInt(a[2]) : 128;
    final DatabaseFactory factory = new DatabaseFactory(a[0]);
    if (factory.exists())
      factory.open().drop();
    try (Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE V BUCKETS 1");
      db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS");
      final Random r = new Random(7);
      db.transaction(() -> {
        for (int i = 0; i < n; i++)
          db.newDocument("V").set("vec", unit(r, dim)).save();
      });
      db.command("sql", "CREATE INDEX ON V (vec) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"}");
      final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("V[vec]")).getIndexesOnBuckets()[0];
      idx.buildVectorGraphNow(); // the graph is now in memory
      final float[] q = unit(r, dim);
      try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors('V[vec]', ?, 10)))", (Object) q)) {
        int rows = 0;
        while (rs.hasNext()) {
          rs.next();
          rows++;
        }
        System.out.println("search before the rebuild: " + rows + " rows");
      }

      final AtomicInteger done = new AtomicInteger();
      final AtomicLong longestNs = new AtomicLong();
      final AtomicLong inFlightSince = new AtomicLong(); // start of the search running now, 0 between searches
      final java.util.concurrent.atomic.AtomicBoolean stop = new java.util.concurrent.atomic.AtomicBoolean();
      final Thread searcher = new Thread(() -> {
        while (!stop.get()) {
          final long t0 = System.nanoTime();
          inFlightSince.set(t0);
          try (ResultSet rs = db.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors('V[vec]', ?, 10)))", (Object) q)) {
            while (rs.hasNext())
              rs.next();
          }
          inFlightSince.set(0);
          longestNs.accumulateAndGet(System.nanoTime() - t0, Math::max);
          done.incrementAndGet();
        }
      }, "searcher");
      searcher.setDaemon(true);
      searcher.start();
      Thread.sleep(500);
      final int before = done.get();
      final long b0 = System.nanoTime();
      idx.buildVectorGraphNow(); // second, explicit rebuild while the searcher runs
      final long b1 = System.nanoTime();
      final double buildS = (b1 - b0) / 1e9;
      final int during = done.get() - before;
      final long since = inFlightSince.get(); // a search still waiting when the rebuild returned
      final long stuckNs = since == 0 ? 0 : b1 - Math.max(since, b0);
      stop.set(true);
      searcher.join(60_000);
      System.out.printf("engine %s, java %s: %d searches completed during a %.1f s rebuild; a search was waiting for %.2f s of it when it returned; longest completed search %.2f s%n",
          com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber(), System.getProperty("java.version"),
          during, buildS, stuckNs / 1e9, longestNs.get() / 1e9);
    }
  }

  static float[] unit(final Random r, final int dim) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += v[i] * v[i];
    }
    final float k = (float) (1 / Math.sqrt(s));
    for (int i = 0; i < dim; i++)
      v[i] *= k;
    return v;
  }
}
