// REMOVE WHEN: candidates filed or dropped. PR 10118: renaming a type carries its materialized views and triggers. Probes views whose query names the type twice, a literal that spells the type, and a restart.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import java.util.*;

public class P10118_TypeRename {
  static Database db; static int bad = 0; static DatabaseFactory f;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static String run(String s) { try { db.transaction(() -> db.command("sql", s).close()); return "ok"; } catch (Exception e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(120, String.valueOf(e.getMessage()).length())); } }
  static void ddl(String s) { try { db.command("sql", s).close(); } catch (Exception e) { System.out.println("INFO ddl `" + s + "` EXC " + e.getClass().getSimpleName() + " " + e.getMessage()); } }
  static String rows(String q) {
    TreeSet<String> out = new TreeSet<>();
    try (var rs = db.query("sql", q)) { while (rs.hasNext()) { var r = rs.next(); out.add(r.getProperty("a") + ":" + r.getProperty("c")); } } catch (Exception e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(100, String.valueOf(e.getMessage()).length())); }
    return out.toString();
  }
  static long count(String q) { try (var rs = db.query("sql", q)) { return ((Number) rs.next().getProperty("c")).longValue(); } catch (Exception e) { return -1; } }

  public static void main(String[] args) {
    f = new DatabaseFactory(args[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    ddl("CREATE DOCUMENT TYPE Log"); ddl("CREATE PROPERTY Log.n INTEGER");
    String[] types = {"T1", "T2", "T3", "T4"};
    for (String t : types) { ddl("CREATE DOCUMENT TYPE " + t); ddl("CREATE PROPERTY " + t + ".a INTEGER"); ddl("CREATE PROPERTY " + t + ".b INTEGER"); ddl("CREATE PROPERTY " + t + ".tag STRING"); }
    db.transaction(() -> { for (String t : types) for (int i = 0; i < 6; i++) db.command("sql", "INSERT INTO " + t + " SET a = " + (i % 3) + ", b = " + i + ", tag = '" + (i % 2 == 0 ? t : "x") + "'").close(); });
    // view definitions: simple, type twice (subquery), type spelled in a literal, alias spelled like the type
    String[] defs = {
      "SELECT a, count(*) AS c FROM T1 GROUP BY a",
      "SELECT a, count(*) AS c FROM T2 WHERE b IN (SELECT b FROM T2 WHERE b > 1) GROUP BY a",
      "SELECT a, count(*) AS c FROM T3 WHERE tag = 'T3' GROUP BY a",
      "SELECT a, count(*) AS c FROM T4 WHERE b >= 0 GROUP BY a" };
    for (int i = 0; i < 4; i++) ddl("CREATE MATERIALIZED VIEW mv" + i + " AS " + defs[i] + " REFRESH INCREMENTAL");
    for (int i = 0; i < 4; i++) line("before rename: view mv" + i + " equals its query", rows("SELECT FROM mv" + i), rows(defs[i]));
    ddl("CREATE TRIGGER trg AFTER CREATE ON TYPE T1 EXECUTE SQL 'INSERT INTO Log SET n = 1'");
    long logs0 = count("SELECT count(*) AS c FROM Log");
    run("INSERT INTO T1 SET a = 9, b = 9, tag = 'x'");
    line("before rename: trigger fires on T1 insert", count("SELECT count(*) AS c FROM Log") - logs0, 1);

    String[] renamed = {"R1", "R2", "R3", "R4"};
    for (int i = 0; i < 4; i++) {
      String r = run("ALTER TYPE " + types[i] + " NAME " + renamed[i]);
      System.out.println("INFO rename " + types[i] + " -> " + renamed[i] + ": " + r);
    }
    for (int phase = 0; phase < 2; phase++) {
      String when = phase == 0 ? "after rename" : "after rename and restart";
      if (phase == 1) { db.close(); db = f.open(); }
      for (int i = 0; i < 4; i++) {
        if (!db.getSchema().existsType(renamed[i])) { System.out.println("INFO " + when + ": type " + renamed[i] + " missing (rename refused)"); continue; }
        String newDef = defs[i].replace(types[i], renamed[i]);
        // the view must still answer what its query answers over the renamed type
        run("REFRESH MATERIALIZED VIEW mv" + i);
        line(when + ": view mv" + i + " after REFRESH equals its query over " + renamed[i], rows("SELECT FROM mv" + i), rows(newDef.replace("'" + renamed[i] + "'", "'" + types[i] + "'")));
        // incremental view follows an insert into the renamed type
        String ins = run("INSERT INTO " + renamed[i] + " SET a = " + (7 + phase) + ", b = 50, tag = '" + types[i] + "'");
        if (!ins.equals("ok")) System.out.println("INFO " + when + ": insert into " + renamed[i] + " -> " + ins);
        line(when + ": INCREMENTAL view mv" + i + " follows an insert into " + renamed[i] + " (no REFRESH)", rows("SELECT FROM mv" + i), rows(newDef.replace("'" + renamed[i] + "'", "'" + types[i] + "'")));
      }
      long l0 = count("SELECT count(*) AS c FROM Log");
      String ins = run("INSERT INTO R1 SET a = 5, b = 5, tag = 'x'");
      line(when + ": trigger fires on R1 insert (" + ins + ")", count("SELECT count(*) AS c FROM Log") - l0, 1);
      if (db.getSchema().existsMaterializedView("mv0")) System.out.println("INFO " + when + ": mv0 query = " + db.getSchema().getMaterializedView("mv0").getQuery());
      for (int i = 1; i < 4; i++) if (db.getSchema().existsMaterializedView("mv" + i)) System.out.println("INFO " + when + ": mv" + i + " query = " + db.getSchema().getMaterializedView("mv" + i).getQuery() + " source=" + db.getSchema().getMaterializedView("mv" + i).getSourceTypeNames());
    }
    // dropping a renamed source type with the view still defined
    System.out.println("INFO drop R2 while mv1 depends on it: " + run("DROP TYPE R2"));
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
