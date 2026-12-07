import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * openCypher: the parser's depth guard (#5851) covers nested expressions and long operator chains. Nested pattern parentheses, nested CALL / EXISTS / COLLECT subqueries
 * and long chains of WITH / MATCH / OPTIONAL MATCH clauses are not covered: a raw StackOverflowError leaves db.query().
 */
public class CypherNestSoe {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static void run(String label, String q) {
    long t0 = System.nanoTime();
    String out;
    try (ResultSet rs = db.query("opencypher", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } out = "OK rows=" + n; }
    catch (Throwable t) {
      StringBuilder sb = new StringBuilder();
      for (Throwable c = t; c != null; c = c.getCause()) { sb.append(c.getClass().getName()).append(" [").append(String.valueOf(c.getMessage()).split("\n")[0].replaceAll("(.{70}).*", "$1...")).append("]"); if (c.getCause() == null || c.getCause() == c) break; sb.append(" <- "); }
      out = sb.toString();
    }
    long ms = (System.nanoTime() - t0) / 1_000_000;
    System.out.printf("%-30s chars=%-7d %6d ms  %s%n", label, q.length(), ms, out);
  }

  static String callNest(int d) { String s = "RETURN 1 AS x"; for (int i = 0; i < d; i++) s = "CALL { " + s + " } RETURN x"; return s; }

  public static void main(String[] a) throws Exception {
    // run on a thread with the JVM default stack size (the java launcher main thread has a larger one)
    Thread t = new Thread(null, () -> { try { body(a); } catch (Exception e) { throw new RuntimeException(e); } }, "worker", 0);
    t.start(); t.join();
  }

  static void body(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version") + " thread=" + Thread.currentThread().getName() + " (default stack size)");
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE EDGE TYPE Knows");
    db.transaction(() -> { db.command("sql", "CREATE VERTEX Person SET id = 1").close(); });
    System.out.println("-- parse time");
    run("expression parentheses x1000", "RETURN " + rep("(", 1000) + "1" + rep(")", 1000) + " AS x");
    for (int d : new int[] {100, 1000, 10000}) run("pattern parentheses x" + d, "MATCH " + rep("(", d) + "(n:Person)-[:Knows]->(m)" + rep(")", d) + " RETURN n.id");
    for (int d : new int[] {10, 100, 1000}) run("CALL { CALL { ... x" + d, callNest(d));
    for (int d : new int[] {100, 1000, 10000}) run("EXISTS { ... EXISTS { x" + d, "MATCH (n:Person) WHERE " + rep("EXISTS { MATCH (n) WHERE ", d) + "true" + rep(" }", d) + " RETURN n.id");
    for (int d : new int[] {100, 1000}) run("COLLECT { RETURN COLLECT { x" + d, "RETURN " + rep("COLLECT { RETURN ", d) + "1" + rep(" }", d) + " AS x");
    System.out.println("-- execution time");
    for (int d : new int[] {1000, 10000}) run("WITH n WITH n ... x" + d, "MATCH (n:Person {id: 1}) " + rep("WITH n ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("OPTIONAL MATCH ... x" + d, "MATCH (n:Person {id: 1}) " + rep("OPTIONAL MATCH (n)-[:Knows]->(m) ", d) + "RETURN n.id");
    for (int d : new int[] {1000, 10000}) run("MATCH (n:Person {id: 1}) ... x" + d, rep("MATCH (n:Person {id: 1}) ", d) + "RETURN n.id");
    db.close();
  }
}
