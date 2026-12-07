import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

/** Two equalities on the same TIMESERIES tag in one AND, under the aggregation push-down and without it. */
public class TagTwice {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final Database db = new DatabaseFactory(a[0]).create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE)");
    db.transaction(() -> {
      for (int i = 1; i <= 4; i++) // ts 1000 a, 2000 b, 3000 a, 4000 b
        db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = ?", i * 1000L, i % 2 == 1 ? "a" : "b", (double) i);
    });
    for (String q : new String[] {
        "SELECT ts.timeBucket('1h', ts) AS b, count(*) AS c, sum(v) AS s FROM T WHERE host = 'a' AND host = 'b' GROUP BY b",
        "SELECT ts.timeBucket('1h', ts) AS b, count(*) AS c, sum(v) AS s FROM T WHERE host = 'a' AND host = 'b' AND v > 0 GROUP BY b",
        "SELECT count(*) AS c, sum(v) AS s FROM T WHERE host = 'a' AND host = 'b'" }) {
      final StringBuilder sb = new StringBuilder();
      try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) { final Result r = rs.next(); sb.append("{c=").append((Object) r.getProperty("c")).append(", s=").append((Object) r.getProperty("s")).append("}"); } }
      System.out.println(q + " -> [" + sb + "]");
    }
    db.close();
  }
}
