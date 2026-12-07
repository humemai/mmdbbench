import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL functions and methods: a null argument ends in a raw NullPointerException (a wrong argument count is checked since #5884/#5885, a null value is not). */
public class NullArgs {
  static Database db;

  static String run(String q) {
    try (ResultSet rs = db.query("sql", q)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      return "OK " + first;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      String where = ""; for (StackTraceElement e : root.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { where = " at " + e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1) + "." + e.getMethodName() + ":" + e.getLineNumber(); break; }
      return t.getClass().getSimpleName() + (root != t ? " <- " + root.getClass().getSimpleName() : "") + ": " + String.valueOf(root.getMessage()).split("\n")[0] + where;
    }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    String[] qs = {
        "SELECT abs(null) AS r", "SELECT randomInt(1) AS r > 0",
        "SELECT math_abs(null) AS r", "SELECT math_sqrt(null) AS r", "SELECT math_max(1, null) AS r",
        "SELECT randomInt(null) AS r", "SELECT encode('hello', null) AS r", "SELECT 'abc'.hash(null) AS r", "SELECT 'abc'.normalize(null) AS r",
        "SELECT '2024-01-15'.asDate(null) AS r", "SELECT '2024-01-15 10:00:00'.asDateTime(null) AS r",
        "SELECT 'abc'.format(null) AS r", "SELECT vectorNeighbors(null, null, 3) AS r", "SELECT distance(null, null) AS r"};
    for (String q : qs) { if (q.contains("> 0")) continue; System.out.println(q + "\n      -> " + run(q)); }
    db.close();
  }
}
