import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Extras for #9051 beyond the filed CypherNestSoe.java, printed in its format: COUNT { } nesting (named in the closing
 * comment), the new arcadedb.cypher.maxClauses boundary (MATCH + 498 WITH + RETURN = 500 clauses, then 501), a long
 * UNION ALL chain (each branch has its own clause budget), and the clause chains at 1,000 and 10,000 again, so a run
 * with -Darcadedb.cypher.maxClauses=20000 shows what raising the setting gives. Same default-stack worker thread.
 */
public class Extra9051 {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static void run(String label, String q) {
    String out;
    try (ResultSet rs = db.query("opencypher", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } out = "OK rows=" + n; }
    catch (Throwable t) {
      StringBuilder sb = new StringBuilder();
      for (Throwable c = t; c != null; c = c.getCause()) { sb.append(c.getClass().getName()).append(" [").append(String.valueOf(c.getMessage()).split("\n")[0].replaceAll("(.{70}).*", "$1...")).append("]"); if (c.getCause() == null || c.getCause() == c) break; sb.append(" <- "); }
      out = sb.toString();
    }
    System.out.printf("%-34s chars=%-7d %s%n", label, q.length(), out);
  }

  static String setting(String key) {
    GlobalConfiguration c = GlobalConfiguration.findByKey(key);
    return c == null ? "(no such setting)" : String.valueOf((Object) db.getConfiguration().getValue(c));
  }

  public static void main(String[] a) throws Exception {
    Thread t = new Thread(null, () -> { try { body(a); } catch (Exception e) { throw new RuntimeException(e); } }, "worker", 0);
    t.start(); t.join();
  }

  static void body(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version")
        + " maxClauses=" + setting("arcadedb.cypher.maxClauses") + " maxExpressionDepth=" + setting("arcadedb.cypher.maxExpressionDepth"));
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE EDGE TYPE Knows");
    db.transaction(() -> { db.command("sql", "CREATE VERTEX Person SET id = 1").close(); });
    for (int d : new int[] {100, 1000}) run("COUNT { RETURN COUNT { x" + d, "RETURN " + rep("COUNT { RETURN ", d) + "1" + rep(" }", d) + " AS x");
    run("MATCH + 498 WITH + RETURN (500)", "MATCH (n:Person) " + rep("WITH n ", 498) + "RETURN n.id");
    run("MATCH + 499 WITH + RETURN (501)", "MATCH (n:Person) " + rep("WITH n ", 499) + "RETURN n.id");
    run("RETURN 1 UNION ALL ... x10000", "RETURN 1 AS x" + rep(" UNION ALL RETURN 1 AS x", 10000));
    for (int d : new int[] {1000, 10000}) run("WITH n WITH n ... x" + d, "MATCH (n:Person {id: 1}) " + rep("WITH n ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("OPTIONAL MATCH ... x" + d, "MATCH (n:Person {id: 1}) " + rep("OPTIONAL MATCH (n)-[:Knows]->(m) ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("MATCH (n:Person {id: 1}) ... x" + d, rep("MATCH (n:Person {id: 1}) ", d) + "RETURN n.id");
    db.close();
  }
}
