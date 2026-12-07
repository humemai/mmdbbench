// REMOVE WHEN: the materialized view candidates of 2026-10-17 are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;

/** MatViewIncremental DIR: REFRESH INCREMENTAL views compared with their defining query after writes to a subtype and to a second type. */
public class MatViewIncremental {
  static Database db;
  static String rows(String sql) {
    try (ResultSet rs = db.query("sql", sql)) { final List<String> l = new ArrayList<>(); while (rs.hasNext()) { final var r = rs.next(); final List<String> v = new ArrayList<>(); for (String p : r.getPropertyNames()) if (!p.startsWith("@")) v.add(p + "=" + r.getProperty(p)); Collections.sort(v); l.add(String.join(" ", v)); } Collections.sort(l); return l.toString(); }
  }
  static void check(String step, String view, String def) {
    final String v = rows("SELECT FROM " + view), d = rows(def);
    String status;
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:materializedViews WHERE name = '" + view + "'")) { status = rs.hasNext() ? String.valueOf((Object) rs.next().getProperty("status")) : "?"; } catch (Exception e) { status = "?"; }
    System.out.println("RESULT " + step + " | view " + view + " " + v + " | defining query " + d + " | " + (v.equals(d) ? "same" : "DIFFERENT") + " | status " + status);
  }
  public static void main(String[] a) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(new File(a[0], "db").getPath());
    if (f.exists()) f.open().drop();
    db = f.create();
    for (String s : new String[] { "CREATE DOCUMENT TYPE Item", "CREATE DOCUMENT TYPE ItemB EXTENDS Item", "CREATE DOCUMENT TYPE Owner" }) db.command("sql", s).close();
    db.transaction(() -> { db.command("sql", "INSERT INTO Item SET grp = 'x'").close(); db.command("sql", "INSERT INTO ItemB SET grp = 'y'").close(); db.command("sql", "INSERT INTO Owner SET name = 'x'").close(); });
    final String c = "SELECT count(*) AS c FROM Item", g = "SELECT grp, count(*) AS c FROM (SELECT grp FROM Item) GROUP BY grp", o = "SELECT grp FROM Item WHERE grp IN (SELECT name FROM Owner)";
    db.command("sql", "CREATE MATERIALIZED VIEW Vc AS " + c + " REFRESH INCREMENTAL").close();
    db.command("sql", "CREATE MATERIALIZED VIEW Vg AS " + g + " REFRESH INCREMENTAL").close();
    db.command("sql", "CREATE MATERIALIZED VIEW Vo AS " + o + " REFRESH INCREMENTAL").close();
    check("after create", "Vc", c);
    db.transaction(() -> db.command("sql", "INSERT INTO Item SET grp = 'x'").close());
    check("after INSERT INTO Item", "Vc", c);
    db.transaction(() -> db.command("sql", "INSERT INTO ItemB SET grp = 'y'").close());
    check("after INSERT INTO ItemB (a subtype of Item)", "Vc", c);
    db.transaction(() -> db.command("sql", "INSERT INTO Item SET grp = 'z'").close());
    check("after INSERT INTO Item grp = 'z'", "Vg", g);
    db.transaction(() -> db.command("sql", "INSERT INTO Owner SET name = 'z'").close());
    check("after INSERT INTO Owner name = 'z'", "Vo", o);
    for (String v : new String[] { "Vc", "Vg", "Vo" }) db.command("sql", "REFRESH MATERIALIZED VIEW " + v).close();
    check("after REFRESH", "Vc", c); check("after REFRESH", "Vg", g); check("after REFRESH", "Vo", o);
    db.drop(); System.exit(0);
  }
}
