import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeCypherDatetime {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getBuildNumber());
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String e : new String[] { "datetime('2026-10-03T10:20:30Z')", "datetime('2026-10-03T10:20:30+02:00')", "datetime('2026-10-03T10:20:30')",
          "localdatetime('2026-10-03T10:20:30')", "date('2026-10-03')", "datetime()" }) {
        try (ResultSet rs = db.query("opencypher", "RETURN " + e + " AS v")) {
          final Object v = rs.next().getProperty("v");
          System.out.println("RETURN " + e + " -> " + v.getClass().getName() + " " + v);
        }
        db.transaction(() -> db.command("opencypher", "CREATE (:X {e: $e, t: " + e + "})", Map.of("e", e)).close());
      }
      db.query("sql", "SELECT e, t FROM X").forEachRemaining(r -> {
        final Object t = r.getProperty("t");
        System.out.println("stored " + r.getProperty("e") + " -> " + t.getClass().getName() + " " + t);
      });
      System.out.println("MATCH (x:X) WHERE x.t > datetime('2026-01-01T00:00:00Z') -> " + db.query("opencypher",
          "MATCH (x:X) WHERE x.t > datetime('2026-01-01T00:00:00Z') RETURN count(x) AS c").next().getProperty("c"));
      System.out.println("SQL ORDER BY t: ");
      db.query("sql", "SELECT e, t FROM X ORDER BY t").forEachRemaining(r -> System.out.println("   " + r.getProperty("t") + "  <- " + r.getProperty("e")));
    }
  }
}
