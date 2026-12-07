import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * SQL: SQL_MAX_EXPRESSION_DEPTH (200) refuses nested parentheses with a clear CommandSQLParsingException, but other ways of nesting or chaining
 * reach the parser's stack limit: the StackOverflowError is wrapped into a CommandSQLParsingException with a null message (and takes seconds to unwind),
 * and a long chain of property accesses, array selectors or method calls is parsed and then overflows the stack while the plan is built, as a raw StackOverflowError.
 */
public class SqlNestGuard {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static void run(String label, String q) {
    long t0 = System.nanoTime();
    String out;
    try (ResultSet rs = db.query("sql", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } out = "OK rows=" + n; }
    catch (Throwable t) {
      StringBuilder sb = new StringBuilder();
      for (Throwable c = t; c != null; c = c.getCause()) { sb.append(c.getClass().getName()).append(c == t ? "" : "").append(" [").append(String.valueOf(c.getMessage()).split("\n")[0].replaceAll("(.{60}).*", "$1...")).append("]"); if (c.getCause() == null || c.getCause() == c) break; sb.append(" <- "); }
      out = sb.toString();
    }
    long ms = (System.nanoTime() - t0) / 1_000_000;
    System.out.printf("%-34s chars=%-7d %6d ms  %s%n", label, q.length(), ms, out);
  }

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
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET name = 'x', tags = ['a'], m = {'k': 1}").close());
    System.out.println("-- parse time: the guard, and the nesting it does not cover");
    for (int d : new int[] {100, 1000}) run("parentheses x" + d + " (guarded)", "SELECT " + rep("(", d) + "1" + rep(")", d) + " AS x");
    for (int d : new int[] {100, 1000, 10000}) run("list [ x" + d, "SELECT " + rep("[", d) + "1" + rep("]", d) + " AS x");
    for (int d : new int[] {100, 1000}) run("map {\"a\": x" + d, "SELECT " + rep("{\"a\":", d) + "1" + rep("}", d) + " AS x");
    for (int d : new int[] {100, 1000}) run("CASE WHEN true THEN x" + d, "SELECT " + rep("CASE WHEN true THEN ", d) + "1" + rep(" END", d) + " AS x");
    for (int d : new int[] {1000, 10000}) run("1 + 1 + ... x" + d, "SELECT " + rep("1 + ", d) + "1 AS x");
    for (int d : new int[] {1000, 10000}) run("- - - ... 1 x" + d, "SELECT " + rep("- ", d) + "1 AS x");
    System.out.println("-- execution time: parsed, then overflows while the plan is built");
    for (int d : new int[] {1000, 5000, 10000}) run("m.k.k.k... x" + d, "SELECT m" + rep(".k", d) + " AS x FROM T");
    for (int d : new int[] {1000, 5000, 10000}) run("tags[0][0]... x" + d, "SELECT tags" + rep("[0]", d) + " AS x FROM T");
    for (int d : new int[] {1000, 5000, 10000}) run("name.toLowerCase()... x" + d, "SELECT name" + rep(".toLowerCase()", d) + " AS x FROM T");
    db.close();
  }
}
