// REMOVE WHEN: candidates filed or dropped. PR 10179: a taken schema name answers a conflict; a setting change clears the query caches. Probes IF NOT EXISTS across kinds and the cached vs uncached text after a setting change.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import java.util.*;

public class P10179_SchemaNames {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static String run(String s) { try { db.command("sql", s).close(); return "ok"; } catch (Exception e) { return "EXC " + e.getClass().getSimpleName(); } }
  static String detail(String s) { try { db.command("sql", s).close(); return "ok"; } catch (Exception e) { return "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(110, String.valueOf(e.getMessage()).length())); } }
  static String kindOf(String name) {
    var t = db.getSchema().existsType(name) ? db.getSchema().getType(name) : null;
    if (t == null) return db.getSchema().existsMaterializedView(name) ? "materialized view" : "none";
    return t.getClass().getSimpleName();
  }

  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    sql("CREATE DOCUMENT TYPE Src"); sql("CREATE PROPERTY Src.a INTEGER");
    // kind A owns the name N; then kind B asks for N, plainly and with IF NOT EXISTS
    String[] kinds = {"VERTEX TYPE", "EDGE TYPE", "DOCUMENT TYPE", "MATERIALIZED VIEW"};
    int n = 0;
    for (String ka : kinds) for (String kb : kinds) {
      String N = "N" + (n++);
      String create = ka.equals("MATERIALIZED VIEW") ? "CREATE MATERIALIZED VIEW " + N + " AS SELECT a, count(*) AS c FROM Src GROUP BY a" : "CREATE " + ka + " " + N;
      String ra = run(create);
      if (!ra.equals("ok")) { System.out.println("CASE setup " + ka + " " + N + " | actual=" + ra + " | expected=ok"); continue; }
      String before = kindOf(N);
      String plainB = kb.equals("MATERIALIZED VIEW") ? "CREATE MATERIALIZED VIEW " + N + " AS SELECT a, count(*) AS c FROM Src GROUP BY a" : "CREATE " + kb + " " + N;
      String ifB = kb.equals("MATERIALIZED VIEW") ? "CREATE MATERIALIZED VIEW IF NOT EXISTS " + N + " AS SELECT a, count(*) AS c FROM Src GROUP BY a" : "CREATE " + kb + " " + N + " IF NOT EXISTS";
      String plain = detail(plainB), ifne = detail(ifB);
      String after = kindOf(N);
      boolean same = ka.equals(kb);
      line("name taken by " + ka + ", plain CREATE " + kb, plain.startsWith("EXC") ? "refused" : "accepted", "refused");
      line("name taken by " + ka + ", CREATE " + kb + " IF NOT EXISTS", ifne.startsWith("EXC") ? "refused" : "no-op", same ? "no-op" : "refused");
      line("name taken by " + ka + ": schema entry unchanged after " + kb + " attempts", after, before);
      if (!same && !ifne.startsWith("EXC")) System.out.println("INFO silent success: " + ifB + " -> " + ifne);
    }
    // other namespaces: index, trigger, bucket with a name that a type holds
    sql("CREATE VERTEX TYPE Held"); sql("CREATE PROPERTY Held.k INTEGER");
    line("CREATE BUCKET Held (a type's name)", run("CREATE BUCKET Held").startsWith("EXC") ? "refused" : "accepted", "info");
    line("CREATE BUCKET Held_0 (the bucket of the type)", run("CREATE BUCKET Held_0").startsWith("EXC") ? "refused" : "accepted", "refused");
    line("CREATE BUCKET Held_0 IF NOT EXISTS", run("CREATE BUCKET Held_0 IF NOT EXISTS"), "ok");
    line("CREATE TRIGGER twice", run("CREATE TRIGGER trg1 AFTER CREATE ON TYPE Held EXECUTE SQL 'SELECT 1'") + "/" + (run("CREATE TRIGGER trg1 AFTER CREATE ON TYPE Held EXECUTE SQL 'SELECT 1'").startsWith("EXC") ? "refused" : "accepted"), "ok/refused");
    line("CREATE INDEX twice (same columns)", run("CREATE INDEX ON Held (k) NOTUNIQUE").equals("ok") + "/" + (run("CREATE INDEX ON Held (k) NOTUNIQUE").startsWith("EXC") ? "refused" : "accepted"), "true/refused");
    line("CREATE INDEX IF NOT EXISTS twice", run("CREATE INDEX IF NOT EXISTS ON Held (k) NOTUNIQUE"), "ok");
    line("CREATE PROPERTY twice", run("CREATE PROPERTY Held.k INTEGER").startsWith("EXC") ? "refused" : "accepted", "refused");
    line("CREATE PROPERTY IF NOT EXISTS with another type must not claim success silently", run("CREATE PROPERTY Held.k STRING IF NOT EXISTS").startsWith("EXC") ? "refused" : "no-op", "refused");
    System.out.println("INFO property type after that: " + db.getSchema().getType("Held").getProperty("k").getType());

    // caches: a cached statement, a setting change, then the same text vs a text no cache has seen
    String[] sqlq = {"SELECT sysdate('z') AS r", "SELECT sysdate('yyyy-MM-dd HH:mm:ss z').length() AS r"};
    for (String q : sqlq) cached(q);
    db.command("sql", "ALTER DATABASE TIMEZONE 'Asia/Seoul'").close();
    int i = 0;
    for (String q : sqlq) { line("after ALTER DATABASE TIMEZONE: cached `" + q + "` vs a fresh text", cached(q), fresh(q, i++)); }
    db.getConfiguration().setValue(com.arcadedb.GlobalConfiguration.DATE_IMPLEMENTATION, java.time.LocalDate.class);
    db.getConfiguration().setValue(com.arcadedb.GlobalConfiguration.DATE_IMPLEMENTATION, java.util.Date.class);
    for (String q : sqlq) { line("after DATE_IMPLEMENTATION flip: cached `" + q + "` vs a fresh text", cached(q), fresh(q, i++)); }
    db.command("sql", "ALTER DATABASE TIMEZONE 'UTC'").close();
    for (String q : sqlq) { line("after ALTER DATABASE TIMEZONE back: cached `" + q + "` vs a fresh text", cached(q), fresh(q, i++)); }
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
  static void sql(String s) { db.command("sql", s).close(); }
  static String cached(String q) { try (var rs = db.query("sql", q)) { Object o = rs.next().getProperty("r"); return String.valueOf(o); } catch (Exception e) { return "EXC " + e.getClass().getSimpleName(); } }
  static String fresh(String q, int salt) { return cached(q.replace(" AS r", " AS r" + salt).replace("r" + salt, "r").replaceFirst("SELECT ", "SELECT /* " + salt + " */ ")); }
}
