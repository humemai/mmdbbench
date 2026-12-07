import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.Collection;
import java.util.Map;
import java.util.Random;

/**
 * A native TIMESERIES type loaded, settled (compacted into sealed blocks) and reopened; then 400 late samples go into already compacted hours, and the same two
 * aggregate reads are issued from one thread, back to back, while the engine's own maintenance works on the late data. Counts the reads that fail.
 *   java TsReadAfterLate <empty directory> [rounds] [seconds of reads per round] [late samples]
 */
public class TsReadAfterLate {
  static final long T0 = 1767225600000L, HOUR = 3600_000L;

  static long mutable(final Database db) {
    long total = 0;
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = 'Point'")) {
      while (rs.hasNext()) {
        final Object shards = rs.next().getProperty("shards");
        if (shards instanceof Collection<?> c)
          for (final Object sh : c)
            if (sh instanceof Map<?, ?> mm && mm.get("mutableSamples") != null)
              total += ((Number) mm.get("mutableSamples")).longValue();
      }
    }
    return total;
  }

  static void settle(final Database db) throws Exception {
    final long end = System.currentTimeMillis() + 150_000;
    while (System.currentTimeMillis() < end && mutable(db) > 0)
      Thread.sleep(200);
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    final int rounds = args.length > 1 ? Integer.parseInt(args[1]) : 10;
    final int secs = args.length > 2 ? Integer.parseInt(args[2]) : 3;
    final int late = args.length > 3 ? Integer.parseInt(args[3]) : 400;
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4 COMPACTION_INTERVAL 1 HOURS");
    final Random r = new Random(1);
    final int hosts = 100, n = 2160, chunk = 100_000;
    final long[] ts = new long[chunk];
    final Object[][] cols = new Object[4][chunk];
    int k = 0;
    for (int h = 0; h < hosts; h++)
      for (int i = 0; i < n; i++) {
        ts[k] = T0 + i * 10_000L;
        cols[0][k] = "host_" + h;
        for (int c = 1; c < 4; c++)
          cols[c][k] = (double) r.nextInt(101);
        if (++k == chunk || (h == hosts - 1 && i == n - 1)) {
          final int m = k;
          db.async().appendSamples("Point", java.util.Arrays.copyOf(ts, m), new Object[][] { java.util.Arrays.copyOf(cols[0], m), java.util.Arrays.copyOf(cols[1], m),
              java.util.Arrays.copyOf(cols[2], m), java.util.Arrays.copyOf(cols[3], m) });
          k = 0;
        }
      }
    db.async().waitCompletion();
    settle(db);
    int failed = 0, ok = 0;
    String lastMsg = null;
    for (int round = 0; round < rounds; round++) {
      db.close();
      db = f.open();
      final int m = late + 1;
      final long[] lt = new long[m];
      final Object[][] lc = new Object[4][m];
      for (int i = 0; i < m; i++) {
        lt[i] = i == late ? T0 + 5 * HOUR : T0 + r.nextInt(12) * HOUR + r.nextInt((int) HOUR);
        lc[0][i] = "host_" + r.nextInt(hosts);
        for (int c = 1; c < 4; c++)
          lc[c][i] = (double) r.nextInt(101);
      }
      db.async().appendSamples("Point", lt, lc);
      db.async().waitCompletion();
      final long end = System.currentTimeMillis() + secs * 1000L;
      while (System.currentTimeMillis() < end) {
        for (final String sql : new String[] { "SELECT count(*) AS n, avg(uu) AS a FROM Point WHERE ts BETWEEN 767225600000 AND 2767225600000",
            "SELECT host, ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= " + T0 + " AND ts < " + (T0 + 43200_000L) + " GROUP BY host, h ORDER BY host, h" }) {
          try (ResultSet rs = db.query("sql", sql)) {
            while (rs.hasNext())
              rs.next();
            ok++;
          } catch (final Exception e) {
            failed++;
            lastMsg = e.getClass().getSimpleName() + ": " + e.getMessage() + "\n  query: " + sql;
          }
        }
      }
      settle(db);
    }
    System.out.println("\nRESULT reads ok " + ok + ", failed " + failed);
    if (lastMsg != null)
      System.out.println("RESULT " + lastMsg);
    db.close();
  }
}
