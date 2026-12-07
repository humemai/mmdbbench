import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

public class MvMin {
  static Database db;
  static String q(String sql) {
    List<String> l = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) { while (rs.hasNext()) { Result r = rs.next(); TreeMap<String,Object> m = new TreeMap<>();
      for (String p : r.getPropertyNames()) if (!p.startsWith("@")) m.put(p, r.getProperty(p)); l.add(m.toString()); } }
    Collections.sort(l); return l.toString();
  }
  static void check(String label, String view, String direct) {
    String a = q("SELECT FROM " + view), b = q(direct);
    System.out.println((a.equals(b) ? "ok       " : "MISMATCH ") + label + " | view=" + a + " | direct=" + b
      + " | status=" + q("SELECT status FROM schema:materializedViews WHERE name = '" + view + "'"));
  }
  public static void main(String[] args) throws Exception {
    String path = "/tmp/mvmin"; new File(path).mkdirs();
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine=" + com.arcadedb.Constants.getVersion());
    db.command("sql", "CREATE DOCUMENT TYPE Item");
    db.command("sql", "CREATE PROPERTY Item.grp STRING");
    db.command("sql", "CREATE DOCUMENT TYPE ItemB EXTENDS Item");
    db.transaction(() -> { db.command("sql", "INSERT INTO Item SET grp='a'"); });
    // S1: subtype
    String s1 = "SELECT count(*) AS c FROM Item";
    db.command("sql", "CREATE MATERIALIZED VIEW S1 AS " + s1 + " REFRESH INCREMENTAL");
    check("S1 initial", "S1", s1);
    db.transaction(() -> db.command("sql", "INSERT INTO Item SET grp='a'"));
    check("S1 after insert into Item", "S1", s1);
    db.transaction(() -> db.command("sql", "INSERT INTO ItemB SET grp='a'"));
    check("S1 after insert into ItemB (subtype)", "S1", s1);
    db.transaction(() -> db.command("sql", "DELETE FROM ItemB"));
    check("S1 after delete from ItemB", "S1", s1);
    db.transaction(() -> db.command("sql", "INSERT INTO ItemB SET grp='a'"));
    db.command("sql", "REFRESH MATERIALIZED VIEW S1");
    check("S1 after manual REFRESH", "S1", s1);
    db.transaction(() -> db.command("sql", "UPDATE ItemB SET grp='b'"));
    String s1b = "SELECT grp, count(*) AS c FROM Item GROUP BY grp";
    db.command("sql", "CREATE MATERIALIZED VIEW S1b AS " + s1b + " REFRESH INCREMENTAL");
    db.transaction(() -> db.command("sql", "UPDATE ItemB SET grp='c'"));
    check("S1b after update of ItemB (subtype)", "S1b", s1b);
    // S2: subquery in FROM
    String s2 = "SELECT grp, c FROM (SELECT grp, count(*) AS c FROM Item GROUP BY grp)";
    db.command("sql", "CREATE MATERIALIZED VIEW S2 AS " + s2 + " REFRESH INCREMENTAL");
    check("S2 initial", "S2", s2);
    db.transaction(() -> db.command("sql", "INSERT INTO Item SET grp='z'"));
    check("S2 after insert into Item", "S2", s2);
    db.close(); f.close();
  }
}
