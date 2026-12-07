import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** A TIMESERIES WHERE whose time range sits on one OR branch: the same SQL over the same rows in a document type is the reference. */
public class OrTimeRange {
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final Database db = new DatabaseFactory(a[0]).create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE)");
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.transaction(() -> {
      for (int i = 1; i <= 4; i++) { // ts 1000 a, 2000 b, 3000 a, 4000 b
        db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = ?", i * 1000L, i % 2 == 1 ? "a" : "b", (double) i);
        db.command("sql", "INSERT INTO D SET ts = ?, host = ?, v = ?", i * 1000L, i % 2 == 1 ? "a" : "b", (double) i);
      }
    });
    for (String w : new String[] { "ts >= 3000 OR host = 'a'", "ts < 2000 OR ts >= 4000" })
      for (String t : new String[] { "T", "D" }) {
        final List<Object> vs = new ArrayList<>();
        try (ResultSet rs = db.query("sql", "SELECT v FROM " + t + " WHERE " + w + " ORDER BY v")) { while (rs.hasNext()) vs.add(rs.next().getProperty("v")); }
        System.out.println("SELECT v FROM " + t + " WHERE " + w + " -> " + vs);
      }
    db.close();
  }
}
