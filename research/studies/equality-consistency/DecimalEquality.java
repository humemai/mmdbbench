import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

/**
 * What "equal" means for two DECIMALs that differ only in scale (19.9 and 19.90), feature by feature: a UNIQUE index
 * (LSM and hash) accepting both or refusing the second; GROUP BY, DISTINCT and count(DISTINCT) over both; lookups by
 * each value through an index and through a scan; Cypher DISTINCT and count(DISTINCT).
 *
 *   java DecimalEquality <dbDir>
 */
public class DecimalEquality {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final BigDecimal v1 = new BigDecimal("19.9"), v2 = new BigDecimal("19.90");
    try (Database db = f.create()) {
      for (String kind : new String[] { "UNIQUE", "UNIQUE_HASH" }) {
        final String t = "U_" + kind;
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".p DECIMAL");
        db.command("sql", "CREATE INDEX ON " + t + " (p) " + kind);
        db.transaction(() -> db.newDocument(t).set("p", v1).save());
        String second;
        try {
          db.transaction(() -> db.newDocument(t).set("p", v2).save());
          second = "accepted";
        } catch (Exception e) {
          second = "refused (" + e.getClass().getSimpleName() + ")";
        }
        System.out.printf("RESULT %-11s index: 19.9 stored, then 19.90 %s; records %d%n", kind, second, count(db, "SELECT count(*) AS n FROM " + t));
      }
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE PROPERTY P.a DECIMAL");
      db.command("sql", "CREATE PROPERTY P.b DECIMAL");
      db.command("sql", "CREATE INDEX ON P (a) NOTUNIQUE");
      db.transaction(() -> {
        db.newVertex("P").set("a", v1, "b", v1).save();
        db.newVertex("P").set("a", v2, "b", v2).save();
      });
      System.out.println("RESULT two records holding 19.9 and 19.90:");
      System.out.println("RESULT   GROUP BY b: " + count(db, "SELECT count(*) AS n FROM (SELECT b, count(*) FROM P GROUP BY b)") + " groups");
      System.out.println("RESULT   GROUP BY a: " + count(db, "SELECT count(*) AS n FROM (SELECT a, count(*) FROM P GROUP BY a)") + " groups");
      System.out.println("RESULT   SELECT DISTINCT b: " + count(db, "SELECT count(*) AS n FROM (SELECT DISTINCT b FROM P)") + " rows");
      System.out.println("RESULT   count(DISTINCT b): " + count(db, "SELECT count(DISTINCT b) AS n FROM P"));
      System.out.println("RESULT   Cypher RETURN DISTINCT n.b: " + count(db, "opencypher", "MATCH (n:P) WITH DISTINCT n.b AS b RETURN count(*) AS n"));
      System.out.println("RESULT   Cypher count(DISTINCT n.b): " + count(db, "opencypher", "MATCH (n:P) RETURN count(DISTINCT n.b) AS n"));
      for (BigDecimal v : new BigDecimal[] { v1, v2 }) {
        System.out.printf("RESULT   WHERE a = %s (index) %d, WHERE b = %s (scan) %d, Cypher n.b = $v %d%n", v, count(db, "SELECT count(*) AS n FROM P WHERE a = ?", v), v,
            count(db, "SELECT count(*) AS n FROM P WHERE b = ?", v), count(db, "opencypher", "MATCH (n:P) WHERE n.b = $v RETURN count(n) AS n", Map.of("v", v)));
      }
    }
  }

  static long count(Database db, String q, Object... args) {
    return count(db, "sql", q, args);
  }

  static long count(Database db, String lang, String q, Object... args) {
    try (ResultSet rs = args.length == 1 && args[0] instanceof Map<?, ?> m ? db.query(lang, q, (Map<String, Object>) m) : db.query(lang, q, args)) {
      return rs.next().<Number>getProperty("n").longValue();
    } catch (Exception e) {
      return -1;
    }
  }
}
