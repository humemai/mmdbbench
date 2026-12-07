import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** SQL SELECT planner: malformed targets and LET clauses end in raw JDK exceptions out of SelectExecutionPlanner. */
public class PlannerRaw {
  static Database db;

  static void run(String q, Object... args) {
    String out;
    try (ResultSet rs = db.query("sql", q, args)) {
      int n = 0; while (rs.hasNext()) { rs.next(); n++; }
      out = "OK rows=" + n;
    } catch (Throwable t) {
      Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
      StringBuilder fr = new StringBuilder(); int k = 0;
      for (StackTraceElement e : root.getStackTrace()) if (e.getClassName().startsWith("com.arcadedb.")) { fr.append(" ").append(e.getClassName().substring(e.getClassName().lastIndexOf('.') + 1)).append(".").append(e.getMethodName()).append(":").append(e.getLineNumber()); if (++k == 2) break; }
      out = t.getClass().getName() + ": " + String.valueOf(t.getMessage()).split("\n")[0] + " |" + fr;
    }
    System.out.println(q + "\n      -> " + out);
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.transaction(() -> db.command("sql", "INSERT INTO Person SET name = 'a'").close());
    // controls: an unknown type, an unknown schema: name's cousin, and the valid forms
    run("SELECT FROM NoSuchType");
    run("SELECT FROM schema:types");
    run("SELECT distinct(name) FROM Person");
    run("SELECT name FROM Person WHERE name = 'a'");
    // the findings
    run("SELECT FROM schema:material");
    run("SELECT distinct() FROM Person");
    run("SELECT @rid FROM $parent");
    run("SELECT @rid FROM $parent WHERE name = 'a'");
    run("SELECT count(*) AS cnt FROM $parent Person");
    run("SELECT $x LET $x = {\"a\": 1}");
    run("SELECT $x LET $x = LET $x = {\"a\": 1}");
    db.close();
  }
}
