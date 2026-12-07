import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** count(v) over a TIMESERIES type where some v are null: push-down vs generic vs a document twin. */
public class CountNull {
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final Database db = new DatabaseFactory(a[0]).create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE, n LONG)");
    db.command("sql", "CREATE DOCUMENT TYPE Dc");
    final long t0 = 1_790_812_800_000L;
    db.transaction(() -> {
      for (int i = 0; i < 4; i++) {
        final Double v = i % 2 == 0 ? null : (double) i; // two of four values are null
        db.command("sql", "INSERT INTO T SET ts = ?, host = 'h', v = ?, n = 1", t0 + i * 1000L, v);
        db.command("sql", "INSERT INTO Dc SET ts = ?, host = 'h', v = ?, n = 1", new java.util.Date(t0 + i * 1000L), v);
      }
    });
    for (String state : new String[] { "unsealed", "compacted" }) {
      if (state.equals("compacted")) db.command("sql", "COMPACT TIMESERIES TYPE T");
      for (String q : new String[] {
          "SELECT ts.timeBucket('1h', ts) AS b, count(v) AS cv, count(*) AS c FROM T GROUP BY b",
          "SELECT ts.timeBucket('1h', ts) AS b, count(v) AS cv, count(*) AS c FROM T WHERE n > 0 GROUP BY b",
          "SELECT ts.timeBucket('1h', ts) AS b, count(v) AS cv, count(*) AS c FROM Dc GROUP BY b",
          "SELECT count(v) AS cv, count(*) AS c FROM T" }) {
        try (ResultSet rs = db.query("sql", q)) {
          while (rs.hasNext()) { final Result r = rs.next(); System.out.println("RESULT " + state + " | " + q + " -> cv=" + r.getProperty("cv") + " c=" + r.getProperty("c")); }
        }
      }
    }
    db.close();
  }
}
