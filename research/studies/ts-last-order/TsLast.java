import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * The time-series lane's ArcadeDB q_last (l4_tsbs.py ArcadeTS): Point(host STRING, ts LONG, uu DOUBLE), a UNIQUE index on
 * (host, ts), and SELECT ts, uu FROM Point WHERE host = ? ORDER BY ts DESC LIMIT 1. N points over H hosts, ts ascending
 * per host. Prints the plan, the answer against the known last ts, and the p50 over RUNS after WARM.
 *
 *   java TsLast <dbDir> <n> <hosts>
 */
public class TsLast {
  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), hosts = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", hosts " + hosts);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Point");
    db.command("sql", "CREATE PROPERTY Point.host STRING");
    db.command("sql", "CREATE PROPERTY Point.ts LONG");
    db.command("sql", "CREATE PROPERTY Point.uu DOUBLE");
    db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE");
    final Random rnd = new Random(5);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newDocument("Point").set("host", "host_" + (i % hosts), "ts", (long) (i / hosts) * 10, "uu", rnd.nextDouble()).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final long lastTs = (long) ((n - 1) / hosts) * 10;
    final String[][] qs = {
        { "q_last as the lane sends it", "SELECT ts, uu FROM Point WHERE host = 'host_7' ORDER BY ts DESC LIMIT 1" },
        { "ascending (first point)", "SELECT ts, uu FROM Point WHERE host = 'host_7' ORDER BY ts ASC LIMIT 1" },
        { "max(ts) for the host", "SELECT max(ts) AS ts FROM Point WHERE host = 'host_7'" } };
    for (String[] q : qs) {
      try (ResultSet rs = db.query("sql", "EXPLAIN " + q[1])) {
        final String plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("\nRESULT plan [" + q[0] + "]: " + plan.replace("\n", " | ").replaceAll("\\s+", " "));
      }
      final double[] ms = new double[15];
      long got = -1;
      for (int i = 0; i < 20; i++) {
        final long t0 = System.nanoTime();
        try (ResultSet rs = db.query("sql", q[1])) {
          got = ((Number) rs.next().getProperty("ts")).longValue();
        }
        if (i >= 5)
          ms[i - 5] = (System.nanoTime() - t0) / 1e6;
      }
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-30s p50 %9.3f ms  ts %d (last %d)%n", q[0], ms[7], got, lastTs);
    }
    db.close();
  }
}
