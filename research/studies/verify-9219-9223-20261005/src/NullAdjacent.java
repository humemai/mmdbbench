import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// #9048 adjacent cases (PR #9223): each method with a null argument against the same method with no argument (the PR
// says they read null as an absent argument), the null coming from a parameter and from a missing property instead of a
// literal, and the error type and message of vectorNeighbors(null, ...).
public class NullAdjacent {
  static Database db;

  static String run(String q, Object... params) {
    try (ResultSet rs = db.query("sql", q, params)) {
      int n = 0; String first = "";
      while (rs.hasNext()) { Result r = rs.next(); if (n++ == 0) first = r.toJSON().toString(); }
      return "OK " + first;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      String where = ""; for (StackTraceElement e : root.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { where = " at " + e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1) + "." + e.getMethodName() + ":" + e.getLineNumber(); break; }
      return t.getClass().getSimpleName() + (root != t ? " <- " + root.getClass().getSimpleName() : "") + ": " + String.valueOf(root.getMessage()).split("\n")[0] + where;
    }
  }

  static void show(String q, Object... params) {
    System.out.println(q + (params.length > 0 ? "   params=" + java.util.Arrays.toString(params) : "") + "\n      -> " + run(q, params));
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.transaction(() -> db.command("sql", "INSERT INTO T SET s = 'abc'"));
    String[] pairs = {
        "SELECT 'abc'.hash() AS r", "SELECT 'abc'.hash(null) AS r",
        "SELECT 'abc'.normalize() AS r", "SELECT 'abc'.normalize(null) AS r",
        "SELECT '2024-01-15'.asDate() AS r", "SELECT '2024-01-15'.asDate(null) AS r",
        "SELECT '2024-01-15 10:00:00'.asDateTime() AS r", "SELECT '2024-01-15 10:00:00'.asDateTime(null) AS r"};
    for (String q : pairs) show(q);
    show("SELECT randomInt(?) AS r", (Object) null);
    show("SELECT encode('hello', ?) AS r", (Object) null);
    show("SELECT 'abc'.hash(?) AS r", (Object) null);
    show("SELECT randomInt(missing) AS r FROM T");
    show("SELECT encode(s, missing) AS r FROM T");
    show("SELECT s.hash(missing) AS r FROM T");
    show("SELECT s.normalize(missing) AS r FROM T");
    show("SELECT vectorNeighbors(null, null, 3) AS r");
    show("SELECT vectorNeighbors(?, ?, 3) AS r", null, null);
    db.close();
  }
}
