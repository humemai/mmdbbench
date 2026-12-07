import com.arcadedb.database.*;
import com.arcadedb.engine.Bucket;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

/**
 * A sliding window: LIVE documents stay live, and each round deletes the oldest TURN of them and inserts TURN new
 * ones, so the live data never grows. What do the type's bucket files do over the rounds?
 *
 *   java SlidingWindow <dbDir> <live> <turn> <rounds> <pauseMs> [reopenEvery]
 *
 * pauseMs is the idle time between rounds: the bucket re-gathers its free-space statistics at most once every 5 s
 * (LocalBucket.MAX_TIMEOUT_GATHER_STATS), so a round loop faster than that sees fewer gathers than an application
 * whose writes are spread over time. reopenEvery closes and reopens the database every that many rounds (0 = never).
 */
public class SlidingWindow {
  static final String PAD = "x".repeat(100);

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int live = Integer.parseInt(a[1]), turn = Integer.parseInt(a[2]), rounds = Integer.parseInt(a[3]);
    final long pauseMs = Long.parseLong(a[4]);
    final int reopenEvery = a.length > 5 ? Integer.parseInt(a[5]) : 0;
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", live=" + live + ", turn=" + turn + ", rounds=" + rounds
        + ", pauseMs=" + pauseMs + ", reopenEvery=" + reopenEvery);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE W");
    db.command("sql", "CREATE PROPERTY W.id LONG");
    db.command("sql", "CREATE PROPERTY W.pad STRING");
    db.command("sql", "CREATE INDEX ON W (id) NOTUNIQUE");
    final int buckets = db.getSchema().getType("W").getBuckets(false).size();
    System.out.println("\nRESULT bucketReuseSpaceMode=" + db.getConfiguration().getValueAsString(
        com.arcadedb.GlobalConfiguration.BUCKET_REUSE_SPACE_MODE) + ", buckets of W: " + buckets + ", page size "
        + db.getConfiguration().getValueAsInteger(com.arcadedb.GlobalConfiguration.BUCKET_DEFAULT_PAGE_SIZE));
    insert(db, 0, live);
    long next = live, oldest = 0;
    final double base = mb(dir);
    System.out.printf("%nRESULT round %4d  live %,9d  W buckets %8.1f MB  (x%.2f of round 0)%n", 0, count(db), base, 1.0);
    final long t0 = System.nanoTime();
    for (int r = 1; r <= rounds; r++) {
      final long from = oldest, to = oldest + turn;
      final Database cur = db;
      cur.transaction(() -> cur.command("sql", "DELETE FROM W WHERE id >= ? AND id < ?", from, to));
      oldest = to;
      insert(db, next, next + turn);
      next += turn;
      if (reopenEvery > 0 && r % reopenEvery == 0) {
        db.close();
        db = f.open();
      }
      if (r % Math.max(1, rounds / 10) == 0 || r == rounds) {
        final double m = mb(dir);
        System.out.printf("%nRESULT round %4d  live %,9d  W buckets %8.1f MB  (x%.2f of round 0)  %.0f s%n", r, count(db), m,
            m / base, (System.nanoTime() - t0) / 1e9);
      }
      if (pauseMs > 0)
        Thread.sleep(pauseMs);
    }
    db.close();
  }

  static void insert(Database db, long from, long to) {
    db.begin();
    for (long i = from; i < to; i++) {
      db.newDocument("W").set("id", i).set("pad", PAD).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static long count(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM W")) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  // bucket files only (W_<n>.<fileId>...), not the id index (W_<n>_<ts>...)
  static double mb(String dir) {
    long b = 0;
    final File[] fs = new File(dir).listFiles();
    if (fs != null)
      for (File x : fs)
        if (x.getName().matches("W_\\d+\\..*"))
          b += x.length();
    return b / 1048576.0;
  }
}
