// REMOVE WHEN: PR #10259 lazy-polyglot probe (issue #10245) is closed or its findings are filed upstream.
import com.arcadedb.database.*;
import com.arcadedb.query.QueryEngineManager;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

public class Poly {
  static String r(ResultSet rs) { StringBuilder b = new StringBuilder(); while (rs.hasNext()) { Result x = rs.next(); Object o = x.toJSON().toString(); b.append(o); } return b.toString(); }
  static void out(String c, String o) { System.out.println("RESULT " + c + " | " + o); }
  static String run(Database db, String lang, String q) { try { return r(db.command(lang, q)); } catch (Throwable t) { return "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0]; } }
  static final String DEF = "DEFINE FUNCTION my.add 'return a + b' PARAMETERS [a, b] LANGUAGE js";
  static List<String> langs() { return new ArrayList<>(new TreeSet<>(QueryEngineManager.getInstance().getAvailableLanguages())); }

  public static void main(String[] a) throws Exception {
    String c = a[1]; String path = a[0];
    DatabaseFactory f = new DatabaseFactory(path);
    Database db = c.startsWith("c_") ? f.open() : f.create();
    switch (c) {
      case "setup": db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", DEF); db.command("sql", "CREATE DOCUMENT TYPE P");
        db.command("sql", "CREATE TRIGGER guard BEFORE CREATE ON TYPE P EXECUTE JAVASCRIPT 'record.get(\"x\") == null || record.get(\"x\") >= 0'"); break;
      case "c_first": out(c, run(db, "sql", "SELECT `my.add`(1,2) AS v")); break;
      case "c_after": run(db, "sql", "INSERT INTO T SET x=1"); run(db, "sql", "SELECT FROM T"); run(db, "opencypher", "RETURN 1"); out(c, run(db, "sql", "SELECT `my.add`(1,2) AS v")); break;
      case "c_cypher": out(c, run(db, "opencypher", "RETURN `my.add`(1,2) AS v")); break;
      case "c_langs": { String b = langs().toString(); out(c, "before=" + b + " call=" + run(db, "sql", "SELECT `my.add`(1,2) AS v") + " after=" + langs()); break; }
      case "c_trigger": { db.begin(); String ok = run(db, "sql", "INSERT INTO P SET x = 1"); db.commit(); db.begin(); String bad = run(db, "sql", "INSERT INTO P SET x = -1"); out(c, "ok=" + ok + " bad=" + bad.substring(0, Math.min(90, bad.length()))); break; }
      case "c_race": {
        final Database d = db;
        int n = 8; CountDownLatch go = new CountDownLatch(1); ExecutorService ex = Executors.newFixedThreadPool(n); List<Future<String>> fs = new ArrayList<>();
        for (int i = 0; i < n; i++) { final int k = i; fs.add(ex.submit(() -> { go.await(); try { Object o = d.query("sql", "SELECT `my.add`(" + k + ",100) AS v").next().getProperty("v"); return String.valueOf(o).equals(String.valueOf(k + 100)) ? "ok" : "WRONG " + o + " for " + k; } catch (Throwable t) { return "EXC " + t; } })); }
        go.countDown(); Map<String, Integer> m = new TreeMap<>(); for (Future<String> x : fs) m.merge(x.get(60, TimeUnit.SECONDS).split("\n")[0], 1, Integer::sum);
        ex.shutdown(); out(c, m.toString()); break; }
      case "1first": db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", DEF);
        db.close(); db = f.open(); out(c, run(db, "sql", "SELECT `my.add`(1,2) AS v")); break;
      case "1after": db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", DEF);
        db.close(); db = f.open();
        run(db, "sql", "INSERT INTO T SET x=1"); run(db, "sql", "SELECT FROM T"); run(db, "opencypher", "RETURN 1");
        out(c, run(db, "sql", "SELECT `my.add`(1,2) AS v")); break;
      case "2cypher": db.command("sql", DEF);
        out(c, run(db, "opencypher", "RETURN `my.add`(1,2) AS v")); break;
      case "2jsquery": out(c, run(db, "js", "1+2") + " ; sqlscript=" + run(db, "sqlscript", "LET $x = 1; RETURN $x;")); break;
      case "3reopen": db.command("sql", DEF); db.close(); db = f.open();
        out(c, run(db, "sql", "SELECT `my.add`(3,4) AS v")); db.close(); db = f.open(); out(c + "-2nd", run(db, "sql", "SELECT `my.add`(5,6) AS v")); break;
      case "3samejvm": db.command("sql", DEF); db.close(); db = f.open();
        out(c, "api=" + String.valueOf((Object) db.getSchema().getFunction("my", "add").execute(3, 4))); break;
      case "5langs": { String before = langs().toString(); String j = run(db, "sql", "DEFINE FUNCTION q.z 'return 1' LANGUAGE js") + run(db, "sql", "SELECT `q.z`() AS v");
        out(c, "before=" + before + " after=" + langs() + " call=" + j); break; }
      case "5sql": { out(c, "sqlSchemaQuery=" + run(db, "sql", "SELECT FROM schema:types")); out(c + "-langs", langs().toString()); break; }
      case "6trigger": db.command("sql", "CREATE DOCUMENT TYPE P");
        run(db, "sql", "CREATE TRIGGER guard BEFORE CREATE ON TYPE P EXECUTE JAVASCRIPT 'record.get(\"x\") == null || record.get(\"x\") >= 0'");
        db.begin(); String ok = run(db, "sql", "INSERT INTO P SET x = 1"); db.commit(); db.begin(); String bad = run(db, "sql", "INSERT INTO P SET x = -1");
        out(c, "ok=" + ok + " bad=" + bad.substring(0, Math.min(90, bad.length()))); break;
      case "4race": {
        db.command("sql", DEF);
        db.close(); db = f.open(); final Database d = db;
        int n = 8; CountDownLatch go = new CountDownLatch(1); ExecutorService ex = Executors.newFixedThreadPool(n); List<Future<String>> fs = new ArrayList<>();
        for (int i = 0; i < n; i++) { final int k = i; fs.add(ex.submit(() -> { go.await(); try { Object o = d.query("sql", "SELECT `my.add`(" + k + ",100) AS v").next().getProperty("v"); return String.valueOf(o).equals(String.valueOf(k + 100)) ? "ok" : "WRONG " + o + " for " + k; } catch (Throwable t) { return "EXC " + t; } })); }
        go.countDown(); Map<String, Integer> m = new TreeMap<>(); for (Future<String> x : fs) m.merge(x.get(60, TimeUnit.SECONDS).split("\n")[0], 1, Integer::sum);
        ex.shutdown(); out(c, m.toString()); break; }
    }
    try { db.close(); } catch (Throwable t) {}
    System.exit(0);
  }
}
