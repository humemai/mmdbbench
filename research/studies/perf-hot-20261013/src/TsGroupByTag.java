import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * GROUP BY a tag plus ts.timeBucket on a compacted TIMESERIES type. HOSTS series, 12 hours at one sample every 10 seconds.
 * Prints the plan head and the median of 7 runs for the grouping by the bucket alone, which the engine answers from the
 * time-series engine (AGGREGATE FROM TIMESERIES), and for the grouping by the host and the bucket.
 *
 *   java TsGroupByTag <dbDir> <hosts>
 */
public class TsGroupByTag {
  public static void main(String[] a) throws Exception {
    final int hosts = Integer.parseInt(a[1]);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", hosts=" + hosts);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE R TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE) COMPACTION_INTERVAL 1 HOURS");
    final long T0 = 1_767_225_600_000L;
    final Random rnd = new Random(1);
    db.begin();
    int n = 0;
    for (int s = 0; s < 4320; s++)
      for (int h = 0; h < hosts; h++) {
        db.command("sql", "INSERT INTO R SET ts = ?, host = ?, uu = ?", new Date(T0 + s * 10_000L), "host_" + h, (double) rnd.nextInt(101));
        if (++n % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();
    ((com.arcadedb.schema.LocalTimeSeriesType) db.getSchema().getType("R")).getEngine().compactAll();
    final long hi = T0 + 43_200_000L;
    final String where = " FROM R WHERE ts >= " + T0 + " AND ts < " + hi;
    final String byBucket = "SELECT ts.timeBucket('1h', ts) AS h, avg(uu) AS v" + where + " GROUP BY h ORDER BY h";
    final String byHostBucket = "SELECT host, ts.timeBucket('1h', ts) AS h, avg(uu) AS v" + where + " GROUP BY host, h ORDER BY host, h";
    for (String q : new String[] { byBucket, byHostBucket }) {
      try (ResultSet rs = db.query("sql", "EXPLAIN " + q)) {
        final String plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("\nRESULT plan head: " + plan.lines().filter(l -> !l.isBlank()).findFirst().orElse(""));
      }
      final double[] ms = new double[7];
      int rows = 0;
      for (int i = 0; i < 7 + 1; i++) {
        final long t = System.nanoTime();
        rows = 0;
        try (ResultSet rs = db.query("sql", q)) {
          while (rs.hasNext()) {
            rs.next();
            rows++;
          }
        }
        if (i > 0)
          ms[i - 1] = (System.nanoTime() - t) / 1e6;
      }
      Arrays.sort(ms);
      System.out.printf("RESULT %s: %d rows, median %.2f ms over %d samples%n", q.contains("host,") ? "GROUP BY host, h" : "GROUP BY h", rows, ms[3], n);
    }
    db.close();
  }
}
