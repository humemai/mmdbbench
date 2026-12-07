// REMOVE WHEN: PR ArcadeData/arcadedb#10343 is merged or closed. Copy of TsAlterDelete.java plus TRUNCATE TYPE.
// REMOVE WHEN: the TIMESERIES ALTER-order and DELETE/UPDATE findings are filed or ruled out (2026-10-19).
// Three cases on a TIMESERIES type, each statement's outcome and a read-back:   java TsAlterDelete.java <dir>
//  A: a STRING field left out of an INSERT, then ALTER PROPERTY ... MIN 2 / REGEXP; and the same in the other order.
//  B: DELETE FROM <type> WHERE ts = 1000, then count(*).   C: UPDATE <type> SET i = 6 WHERE ts = 1000, then the row.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class TsAlterDelete2 {
  static Database db;
  static String run(String s) {
    try (ResultSet rs = db.command("sql", s)) { List<String> o = new ArrayList<>(); while (rs.hasNext()) o.add(rs.next().toJSON().toString()); return "ok " + o; }
    catch (Exception e) { return "REFUSED " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replaceAll("\\s+", " ").substring(0, Math.min(600, String.valueOf(e.getMessage()).length())); }
  }
  static String rows(String t) { List<String> o = new ArrayList<>(); try (ResultSet rs = db.query("sql", "SELECT ts, t, s, i FROM " + t + " ORDER BY ts")) { while (rs.hasNext()) o.add(rs.next().toJSON().toString()); } return o.toString(); }
  static void p(String s) { System.out.println("RESULT " + s + " -> " + run(s)); }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("RESULT java=" + System.getProperty("java.version"));
    for (String c : new String[] { "W1", "A1" }) p("CREATE TIMESERIES TYPE " + c + " TIMESTAMP ts TAGS (t STRING) FIELDS (s STRING, i INTEGER)");
    p("INSERT INTO W1 SET ts = 1000, t = 'h', i = 1"); p("ALTER PROPERTY W1.s MIN 2"); p("ALTER PROPERTY W1.s REGEXP '[a-z]+'");
    System.out.println("RESULT   W1 rows: " + rows("W1"));
    p("ALTER PROPERTY A1.s MIN 2"); p("ALTER PROPERTY A1.s REGEXP '[a-z]+'"); p("INSERT INTO A1 SET ts = 1000, t = 'h', i = 1");
    System.out.println("RESULT   A1 rows: " + rows("A1"));
    p("CREATE TIMESERIES TYPE D1 TIMESTAMP ts TAGS (t STRING) FIELDS (s STRING, i INTEGER)");
    p("INSERT INTO D1 SET ts = 1000, t = 'h', s = 'ab', i = 1"); p("INSERT INTO D1 SET ts = 2000, t = 'h', s = 'cd', i = 2");
    p("DELETE FROM D1 WHERE ts = 1000"); System.out.println("RESULT   D1 rows: " + rows("D1"));
    p("UPDATE D1 SET i = 6 WHERE ts = 2000"); System.out.println("RESULT   D1 rows: " + rows("D1"));
    p("TRUNCATE TYPE D1"); System.out.println("RESULT   D1 rows after truncate: " + rows("D1"));
    db.close(); db = f.open(); System.out.println("RESULT   after reopen D1 rows: " + rows("D1") + " | W1 " + rows("W1") + " | A1 " + rows("A1"));
    db.close();
  }
}
