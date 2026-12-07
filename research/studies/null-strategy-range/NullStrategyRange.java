import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * A range on a property whose index stores nulls (NULL_STRATEGY INDEX): every query next to the same one with the index
 * out of the way (m), in SQL and openCypher. A comparison with null is never true, so no range may return a record
 * whose n is null. The reference is m, a property with no index holding the same values (n + 0 is no reference: SQL
 * evaluates null + 0 to 0).
 *
 *   java NullStrategyRange <dbDir> <values> <nulls>
 */
public class NullStrategyRange {
  static Database db;

  public static void main(String[] args) {
    final int values = Integer.parseInt(args[1]), nulls = Integer.parseInt(args[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n = 0.." + (values - 1) + " and " + nulls + " records with no n");
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE T", "CREATE PROPERTY T.n LONG", "CREATE PROPERTY T.k LONG", "CREATE PROPERTY T.m LONG",
        "CREATE INDEX ON T (n) NOTUNIQUE NULL_STRATEGY INDEX" })
      db.command("sql", ddl);
    db.transaction(() -> {
      for (int i = 0; i < values; i++)
        db.newVertex("T").set("n", (long) i, "m", (long) i, "k", (long) i).save();
      for (int i = 0; i < nulls; i++)
        db.newVertex("T").set("k", (long) (values + i)).save();
    });
    for (String w : new String[] { "n < 5", "n <= 0", "n < 0", "n > -1 AND n < 5", "n BETWEEN -1 AND 4", "n > " + (values - 3), "n >= 0" }) {
      final String scan = w.replace("n ", "m ");
      compare("sql", "SELECT count(*) AS c FROM T WHERE " + w, "SELECT count(*) AS c FROM T WHERE " + scan);
      compare("sql", "SELECT count(*) AS c FROM T WHERE " + w + " AND n IS NULL", "SELECT count(*) AS c FROM T WHERE " + scan + " AND n IS NULL");
    }
    compare("sql", "SELECT n FROM T WHERE n <= 0 ORDER BY n ASC LIMIT 1", "SELECT m AS n FROM T WHERE m <= 0 ORDER BY m ASC LIMIT 1");
    compare("sql", "SELECT n FROM T WHERE n < 5 ORDER BY n ASC LIMIT 1", "SELECT m AS n FROM T WHERE m < 5 ORDER BY m ASC LIMIT 1");
    compare("sql", "SELECT min(n) AS m FROM T WHERE n < 5", "SELECT min(m) AS m FROM T WHERE m < 5");
    compare("opencypher", "MATCH (x:T) WHERE x.n < 5 RETURN count(*) AS c", "MATCH (x:T) WHERE x.m < 5 RETURN count(*) AS c");
    // a composite index (k, n) with NULL_STRATEGY INDEX: an equality on k, then a bound on n (k = 1 AND n < 5 must skip (1, null))
    db.command("sql", "CREATE VERTEX TYPE C");
    db.command("sql", "CREATE PROPERTY C.k LONG");
    db.command("sql", "CREATE PROPERTY C.n LONG");
    db.command("sql", "CREATE PROPERTY C.m LONG");
    db.command("sql", "CREATE INDEX ON C (k, n) NOTUNIQUE NULL_STRATEGY INDEX");
    db.transaction(() -> {
      for (int i = 0; i < values; i++)
        db.newVertex("C").set("k", (long) (i % 3), "n", (long) i, "m", (long) i).save();
      for (int i = 0; i < nulls; i++)
        db.newVertex("C").set("k", (long) (i % 3)).save();
    });
    for (String w : new String[] { "k = 1 AND n < 50", "k = 1 AND n <= 1", "k = 1 AND n < 0", "k = 1 AND n > 990", "k = 1 AND n BETWEEN -5 AND 10" })
      compare("sql", "SELECT count(*) AS c FROM C WHERE " + w, "SELECT count(*) AS c FROM C WHERE " + w.replace("n ", "m "));
    compare("sql", "SELECT n FROM C WHERE k = 1 AND n < 50 ORDER BY k, n LIMIT 1", "SELECT m AS n FROM C WHERE k = 1 AND m < 50 ORDER BY m LIMIT 1");
    compare("opencypher", "MATCH (x:T) WHERE x.n <= 0 RETURN count(*) AS c", "MATCH (x:T) WHERE x.m <= 0 RETURN count(*) AS c");
    db.close();
  }

  static void compare(String lang, String q, String scan) {
    final String a = rows(lang, q), b = rows(lang, scan);
    System.out.printf("RESULT %-6s %-5s %-62s -> %-14s scan %s%n", lang.equals("sql") ? "sql" : "cypher", a.equals(b) ? "ok" : "WRONG", q, a, b);
  }

  static String rows(String lang, String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (String p : r.getPropertyNames())
          out.add(String.valueOf(r.<Object>getProperty(p)));
      }
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
    return out.toString();
  }
}
