import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class CountDistinct {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE P");
      db.command("sql", "CREATE PROPERTY P.b INTEGER");
      db.command("sql", "CREATE PROPERTY P.g STRING");
      db.transaction(() -> {
        final Object[][] rows = { { "x", 1 }, { "x", 1 }, { "x", 2 }, { "y", 3 } };
        for (Object[] r : rows)
          db.newDocument("P").set("g", r[0], "b", r[1]).save();
      });
      for (String q : new String[] { "SELECT count(DISTINCT b) AS n FROM P", "SELECT count(distinct(b)) AS n FROM P", "SELECT distinct(b) AS n FROM P",
          "SELECT g, count(DISTINCT b) AS n FROM P GROUP BY g", "SELECT count(*) AS n FROM (SELECT DISTINCT b FROM P)",
          "SELECT g, count(*) AS n FROM (SELECT DISTINCT g, b FROM P) GROUP BY g ORDER BY g" })
        try (ResultSet rs = db.query("sql", q)) {
          System.out.println("RESULT " + q + " -> " + rs.stream().map(r -> (r.hasProperty("g") ? r.getProperty("g") + "=" : "") + r.<Object>getProperty("n")).toList());
        } catch (Exception e) {
          System.out.println("RESULT " + q + " -> " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
        }
    }
  }
}
