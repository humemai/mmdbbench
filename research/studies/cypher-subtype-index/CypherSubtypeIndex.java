import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Two openCypher index-planning defects, each next to the same question asked without the index (a + 0) and in SQL:
 * 1. a label that is a subtype (Q EXTENDS P, index declared on P) answers a range or equality on the indexed property with
 *    the parent's vertices; 2. a range on a property whose only index is a hash index throws instead of scanning.
 *
 *   java CypherSubtypeIndex <dbDir>
 */
public class CypherSubtypeIndex {
  static Database db;

  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    // Q and R are created before the index on P, S after it
    for (String ddl : new String[] { "CREATE VERTEX TYPE P", "CREATE VERTEX TYPE Q EXTENDS P", "CREATE VERTEX TYPE R EXTENDS P",
        "CREATE PROPERTY P.a LONG", "CREATE PROPERTY P.h LONG", "CREATE INDEX ON P (a) NOTUNIQUE", "CREATE INDEX ON P (h) NOTUNIQUE_HASH",
        "CREATE VERTEX TYPE S EXTENDS P" })
      db.command("sql", ddl);
    db.transaction(() -> {
      db.newVertex("P").set("a", 1000L, "h", 1000L).save();
      db.newVertex("Q").set("a", -1L, "h", -1L).save();
      db.newVertex("R").set("a", 2000L, "h", 2000L).save();
      db.newVertex("S").set("a", 3000L, "h", 3000L).save();
    });
    System.out.println("RESULT data: P a=1000, Q a=-1, R a=2000, S a=3000 (Q, R, S extend P; index on P(a) after Q and R, before S)");
    for (String label : new String[] { "Q", "R", "S", "P" }) {
      show("opencypher", "MATCH (n:" + label + ") WHERE n.a > 500 RETURN n.a AS a, labels(n) AS l ORDER BY a");
      show("opencypher", "MATCH (n:" + label + ") WHERE n.a + 0 > 500 RETURN n.a AS a, labels(n) AS l ORDER BY a");
      show("sql", "SELECT a, @type AS l FROM " + label + " WHERE a > 500 ORDER BY a");
    }
    show("opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v");
    show("opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n.a AS v, labels(n) AS l");
    show("opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN n");
    show("opencypher", "MATCH (n:R) WHERE n.a > 500 RETURN n.a AS v");
    show("opencypher", "MATCH (n:S) WHERE n.a > 500 RETURN n.a AS v");
    show("opencypher", "MATCH (n:Q) WHERE n.a = 1000 RETURN n.a AS a, labels(n) AS l");
    show("opencypher", "MATCH (n:Q {a: 1000}) RETURN n.a AS a, labels(n) AS l");
    show("opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN count(n) AS c");
    show("opencypher", "MATCH (n:Q) WHERE n.a > 500 RETURN min(n.a) AS m");
    show("opencypher", "MATCH (n:P) WHERE n.h > 500 RETURN n.h AS h ORDER BY h");
    show("opencypher", "MATCH (n:P) WHERE n.h + 0 > 500 RETURN n.h AS h ORDER BY h");
    show("sql", "SELECT h FROM P WHERE h > 500 ORDER BY h");
    show("opencypher", "MATCH (n:P) WHERE n.h = 1000 RETURN n.h AS h");
    db.close();
  }

  static void show(String lang, String q) {
    final List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final StringBuilder b = new StringBuilder();
        for (String p : r.getPropertyNames())
          b.append(p).append('=').append(r.<Object>getProperty(p)).append(' ');
        rows.add(b.toString().trim());
      }
      System.out.printf("RESULT %-10s %-75s -> %s%n", lang.equals("sql") ? "sql" : "cypher", q, rows);
    } catch (Exception e) {
      System.out.printf("RESULT %-10s %-75s -> %s: %s%n", lang.equals("sql") ? "sql" : "cypher", q, e.getClass().getSimpleName(),
          String.valueOf(e.getMessage()).split("\n")[0]);
    }
  }
}
