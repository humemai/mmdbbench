import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * SUM over a window whose samples are all absent (NaN) in a native TIMESERIES type: through the bucket push-down and through the generic aggregate.
 *   java SumPaths <empty directory>
 */
public class SumPaths {
  static void run(final Database db, final String label, final String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      final StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        final Result r = rs.next();
        sb.append(" {");
        for (final String p : r.getPropertyNames()) {
          final Object v = r.getProperty(p);
          sb.append(p).append("=").append(v == null ? "null" : v.getClass().getSimpleName() + ":" + v).append(" ");
        }
        sb.append("}");
      }
      System.out.println(label + sb);
    }
  }

  public static void main(final String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE P TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE) SHARDS 1");
    final long hour0 = 1_767_225_600_000L, hour1 = hour0 + 3_600_000L, hour2 = hour1 + 3_600_000L;
    final int n = 20;
    final long[] ts = new long[n];
    final Object[] host = new Object[n];
    final Object[] v = new Object[n];
    for (int i = 0; i < n; i++) {
      ts[i] = (i < 10 ? hour0 : hour1) + (i % 10) * 60_000L;
      host[i] = "h1";
      v[i] = i < 10 ? (double) (i + 1) : Double.NaN;   // hour 0: 1..10, hour 1: ten absent samples
    }
    db.async().appendSamples("P", ts, host, v);
    db.async().waitCompletion();
    final String w = "ts >= " + hour1 + " AND ts < " + hour2;
    run(db, "push-down, bucketed        : ", "SELECT ts.timeBucket('1h', ts) AS h, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P GROUP BY h ORDER BY h");
    run(db, "generic, hour 1 only       : ", "SELECT sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w);
    run(db, "generic, hour 1, by host   : ", "SELECT host, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w + " GROUP BY host");
    db.close();
  }
}
