// REMOVE WHEN: the schema-change candidate of 2026-10-17 is filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;

/** PropertyOverMismatchedData DIR: declares a property over stored values of another type, indexes it, compares index and scan answers, before and after reopen. */
public class PropertyOverMismatchedData {
  static Database db;
  static String q(String sql) {
    try (ResultSet rs = db.query("sql", sql)) { final List<String> l = new ArrayList<>(); while (rs.hasNext()) { final var r = rs.next(); final List<String> v = new ArrayList<>(); for (String p : r.getPropertyNames()) v.add(String.valueOf((Object) r.getProperty(p))); l.add(String.join(",", v)); } return l.toString(); }
    catch (Exception e) { return "error " + e.getClass().getSimpleName(); }
  }
  static String cmd(String sql) { try { db.command("sql", sql).close(); return "accepted"; } catch (Exception e) { return "refused (" + e.getClass().getSimpleName() + ")"; } }
  static void checks(String when) {
    System.out.println("RESULT " + when + " | stored value type: " + db.query("sql", "SELECT FROM T WHERE id = 5").next().toElement().get("n").getClass().getSimpleName());
    System.out.println("RESULT " + when + " | SELECT count(*) FROM T WHERE n >= 20 AND n < 100 -> " + q("SELECT count(*) AS c FROM T WHERE n >= 20 AND n < 100"));
    System.out.println("RESULT " + when + " | same, forced scan (n + 0) -> " + q("SELECT count(*) AS c FROM T WHERE n + 0 >= 20 AND n + 0 < 100"));
    System.out.println("RESULT " + when + " | SELECT n FROM T ORDER BY n LIMIT 6 -> " + q("SELECT n FROM T ORDER BY n LIMIT 6"));
    System.out.println("RESULT " + when + " | SELECT count(*) FROM T WHERE n = 150 -> " + q("SELECT count(*) AS c FROM T WHERE n = 150") + ", WHERE n = '150' -> " + q("SELECT count(*) AS c FROM T WHERE n = '150'"));
  }
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE T").close();
    db.command("sql", "CREATE DOCUMENT TYPE U").close();
    db.transaction(() -> { for (int i = 1; i <= 200; i++) db.newDocument("T").set("id", i, "n", i).save(); db.newDocument("U").set("s", "abc").save(); });
    System.out.println("RESULT setup | 200 documents T with n = 1..200 stored as integers (no property declared); U with s = 'abc'");
    System.out.println("RESULT contrast | CREATE PROPERTY U.s INTEGER over 'abc' -> " + cmd("CREATE PROPERTY U.s INTEGER"));
    System.out.println("RESULT change | CREATE PROPERTY T.n STRING -> " + cmd("CREATE PROPERTY T.n STRING"));
    System.out.println("RESULT change | CREATE INDEX ON T (n) NOTUNIQUE -> " + cmd("CREATE INDEX ON T (n) NOTUNIQUE"));
    checks("after the change");
    db.close(); db = f.open();
    checks("after reopen");
    db.drop(); System.exit(0);
  }
}
