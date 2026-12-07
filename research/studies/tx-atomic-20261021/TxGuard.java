// REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
// java TxGuard.java DBDIR   (engine jars on the classpath). Two findings about the "refuse the commit of a half-applied statement" guard (#10194, #10379).
// 1. a failed UPDATE of a record the same transaction already updated keeps the refused values and the guard does not see it
// 2. a statement that took its own records back (mandatory property, #7945) still makes the guard refuse the commit
import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.event.BeforeRecordUpdateListener;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class TxGuard {
  static volatile boolean veto;
  static String errOf(Throwable t) { Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause(); return r.getClass().getSimpleName(); }
  static void schema(Database db) {
    for (String s : new String[]{"CREATE VERTEX TYPE U", "CREATE PROPERTY U.u INTEGER", "CREATE PROPERTY U.w INTEGER", "ALTER PROPERTY U.w MAX 5", "CREATE INDEX ON U (u) UNIQUE",
        "CREATE VERTEX TYPE T", "CREATE VERTEX TYPE V", "CREATE EDGE TYPE R", "CREATE PROPERTY V.p STRING", "ALTER PROPERTY V.p MANDATORY true"}) db.command("sql", s).close();
    db.transaction(() -> {
      db.command("sql", "INSERT INTO U SET u = 1, w = 0, s = 's'").close(); db.command("sql", "INSERT INTO U SET u = 2, w = 0, s = 's'").close();
      db.command("sql", "CREATE VERTEX T SET k = 1").close();
    });
  }
  static String row(Database db, String q) { try (ResultSet rs = db.query("sql", q)) { return rs.hasNext() ? rs.next().toJSON().toString() : "none"; } }
  static void run(DatabaseFactory f, String dir, String label, String lang, String a, String b, boolean listener) {
    Database db = open(f);
    String berr = "-", cerr = "ok";
    db.begin();
    try {
      db.command(lang, a).close();
      veto = listener;
      try { db.command(lang, b).close(); berr = "no error"; } catch (Throwable t) { berr = errOf(t); } finally { veto = false; }
      db.commit();
    } catch (Throwable t) { cerr = errOf(t); if (db.isTransactionActive()) db.rollback(); }
    db.close();
    db = open(f);
    System.out.println("RESULT " + label + " | `" + a + "` then `" + b + "` | statement: " + berr + ", commit: " + cerr + " | u=1 afterwards: " + row(db, "SELECT w, s FROM U WHERE u = 1"));
    db.close();
  }
  /** A database is opened again for each scenario, and a listener lives as long as the instance, so it is registered at every open. */
  static Database open(DatabaseFactory f) {
    Database db = f.open();
    db.getEvents().registerListener((BeforeRecordUpdateListener) r -> { if (veto) throw new IllegalStateException("VETO"); return true; });
    return db;
  }
  static void reset(DatabaseFactory f) {
    if (f.exists()) f.open().drop();
    Database db = f.create(); schema(db); db.close();
  }
  public static void main(String[] a) throws Exception {
    System.setProperty("java.util.logging.level", "WARNING");
    System.out.println("engine " + Constants.getVersion());
    String dir = a[0]; DatabaseFactory f = new DatabaseFactory(dir);
    for (String[] s : new String[][]{
        {"sql", "UPDATE U SET s = 'A' WHERE u = 1", "UPDATE U SET w = 99 WHERE u = 1", "MAX 5 violated"},
        {"opencypher", "MATCH (m:U {u: 1}) SET m.s = 'A'", "MATCH (m:U {u: 1}) SET m.w = 99", "MAX 5 violated"},
        {"sql", "UPDATE U SET s = 'A' WHERE u = 2", "UPDATE U SET w = 99 WHERE u = 1", "MAX 5 violated, B on another record"},
        {"sql", "UPDATE U SET s = 'A' WHERE u = 1", "UPDATE U SET s = 'B' WHERE u = 1", "listener throws"},
        {"opencypher", "MATCH (m:U {u: 1}) SET m.s = 'A'", "MATCH (m:U {u: 1}) SET m.s = 'B'", "listener throws"},
        {"sql", "UPDATE U SET s = 'A' WHERE u = 2", "UPDATE U SET s = 'B' WHERE u = 1", "listener throws, B on another record"}}) {
      reset(f);
      run(f, dir, s[3], s[0], s[1], s[2], s[3].startsWith("listener"));
    }
    // finding 2
    String[] stmts = {"CREATE (:V {k: 1})", "MATCH (m:T {k: 1}) CREATE (m)-[:R {w: 1}]->(:V {k: 2})", "CREATE (v:V {k: 3})-[:R {w: 1}]->(v)", "MATCH (m:T {k: 1}) CREATE (:V {k: 4})-[:R {w: 1}]->(m)"};
    for (String q : stmts) {
      reset(f);
      Database db = open(f); String berr = "-", cerr = "ok";
      db.begin();
      try {
        db.command("sql", "UPDATE U SET s = 'A' WHERE u = 1").close();
        try { db.command("opencypher", q).close(); berr = "no error"; } catch (Throwable t) { berr = errOf(t); }
        db.commit();
      } catch (Throwable t) { cerr = errOf(t); if (db.isTransactionActive()) db.rollback(); }
      String res = row(db, "SELECT (SELECT count(*) FROM V) AS v, (SELECT count(*) FROM R) AS r, (SELECT s FROM U WHERE u = 1) AS s");
      Object chk = "?"; try (ResultSet rs = db.command("sql", "CHECK DATABASE")) { chk = rs.next().getProperty("totalErrors"); }
      db.close();
      System.out.println("RESULT2 `UPDATE U SET s = 'A' WHERE u = 1` then `" + q + "` | statement: " + berr + ", commit: " + cerr + " | " + res + " | CHECK DATABASE errors: " + chk);
    }
    System.exit(0);
  }
}
