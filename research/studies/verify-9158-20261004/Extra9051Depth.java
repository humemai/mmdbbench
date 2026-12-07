import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.function.IntFunction;

/**
 * For #9051: the deepest nesting of each kind the build still runs, up to 1,000, found by bisection on the same
 * default-stack worker thread as CypherNestSoe.java (the filed repro's EXISTS x100 and COLLECT x100 rows ran before the fix).
 * Prints, per kind, the largest depth that returns rows and the outcome one level deeper.
 */
public class Extra9051Depth {
  static Database db;
  static String rep(String s, int n) { StringBuilder sb = new StringBuilder(s.length() * n); for (int i = 0; i < n; i++) sb.append(s); return sb.toString(); }

  static String outcome(String q) {
    try (ResultSet rs = db.query("opencypher", q)) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } return "OK rows=" + n; }
    catch (Throwable t) {
      Throwable c = t; while (c.getCause() != null && c.getCause() != c && !(c instanceof StackOverflowError)) c = c.getCause();
      return t.getClass().getName() + (c != t ? " <- " + c.getClass().getName() : "") + " [" + String.valueOf(t.getMessage()).split("\n")[0].replaceAll("(.{60}).*", "$1...") + "]";
    }
  }

  static void probe(String label, IntFunction<String> q) {
    int lo = 0, hi = 1001; // largest OK depth is in [lo, hi)
    while (hi - lo > 1) { int mid = (lo + hi) >>> 1; if (outcome(q.apply(mid)).startsWith("OK")) lo = mid; else hi = mid; }
    System.out.printf("%-26s deepest that runs: %4d | %4d: %s%n", label, lo, lo + 1, lo >= 1000 ? "(not probed)" : outcome(q.apply(lo + 1)));
  }

  static String callNest(int d) { String s = "RETURN 1 AS x"; for (int i = 0; i < d; i++) s = "CALL { " + s + " } RETURN x"; return s; }

  public static void main(String[] a) throws Exception {
    Thread t = new Thread(null, () -> { try { body(a); } catch (Exception e) { throw new RuntimeException(e); } }, "worker", 0);
    t.start(); t.join();
  }

  static void body(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE EDGE TYPE Knows");
    db.transaction(() -> { db.command("sql", "CREATE VERTEX Person SET id = 1").close(); });
    probe("expression parentheses", d -> "RETURN " + rep("(", d) + "1" + rep(")", d) + " AS x");
    probe("CALL { CALL {", Extra9051Depth::callNest);
    probe("EXISTS { EXISTS {", d -> "MATCH (n:Person) WHERE " + rep("EXISTS { MATCH (n) WHERE ", d) + "true" + rep(" }", d) + " RETURN n.id");
    probe("COLLECT { RETURN COLLECT {", d -> "RETURN " + rep("COLLECT { RETURN ", d) + "1" + rep(" }", d) + " AS x");
    probe("COUNT { RETURN COUNT {", d -> "RETURN " + rep("COUNT { RETURN ", d) + "1" + rep(" }", d) + " AS x");
    probe("WITH n chain", d -> "MATCH (n:Person {id: 1}) " + rep("WITH n ", d) + "RETURN n.id");
    db.close();
  }
}
