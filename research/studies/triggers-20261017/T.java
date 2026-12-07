import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.io.File;

public class T {
  static final String ROOT = System.getProperty("root", "/work/db");
  static DatabaseFactory f = new DatabaseFactory(ROOT + "/x");
  static int n = 0;
  static Database fresh(String name) {
    String p = ROOT + "/" + name;
    new DatabaseFactory(p).open().drop();
    return null;
  }
  static Database mk(String name, boolean triggers) {
    DatabaseFactory df = new DatabaseFactory(ROOT + "/" + name);
    if (df.exists()) { Database o = df.open(); o.drop(); }
    Database db = df.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE VERTEX TYPE Sub EXTENDS Person");
    w(db, "sql", "CREATE EDGE TYPE Knows");
    db.command("sql", "CREATE DOCUMENT TYPE Audit");
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE PROPERTY Person.x INTEGER");
    if (triggers) {
      for (String[] t : new String[][]{{"BEFORE","CREATE","bc"},{"AFTER","CREATE","ac"},{"BEFORE","UPDATE","bu"},{"AFTER","UPDATE","au"},{"BEFORE","DELETE","bd"},{"AFTER","DELETE","ad"}})
        db.command("sql", "CREATE TRIGGER t_" + t[2] + " " + t[0] + " " + t[1] + " ON TYPE Person EXECUTE SQL 'INSERT INTO Audit SET tag=\"" + t[2] + "\"'");
      db.command("sql", "CREATE TRIGGER k_c AFTER CREATE ON TYPE Knows EXECUTE SQL 'INSERT INTO Audit SET tag=\"kc\"'");
      db.command("sql", "CREATE TRIGGER k_d AFTER DELETE ON TYPE Knows EXECUTE SQL 'INSERT INTO Audit SET tag=\"kd\"'");
    }
    return db;
  }
  static String counts(Database db) {
    TreeMap<String, Long> m = new TreeMap<>();
    try (ResultSet rs = db.query("sql", "SELECT tag, count(*) AS c FROM Audit GROUP BY tag")) {
      while (rs.hasNext()) { Result r = rs.next(); m.put(r.getProperty("tag"), ((Number) r.getProperty("c")).longValue()); }
    }
    return m.toString();
  }
  static void w(Database db, String lang, String s) {
    boolean mine = !db.isTransactionActive();
    if (mine) db.begin();
    try { db.command(lang, s); if (mine) db.commit(); } finally { if (mine && db.isTransactionActive()) db.rollback(); }
  }
  static void clear(Database db) { db.begin(); w(db, "sql", "DELETE FROM Audit"); db.commit(); }
  static void report(String c, String exp, String act) {
    System.out.println((exp.equals(act) ? "OK   " : "CAND ") + c + " | expected " + exp + " | actual " + act);
  }
  static String q(Database db, String s) { try (ResultSet rs = db.query("sql", s)) { return rs.hasNext() ? String.valueOf(rs.next().toMap().values().iterator().next()) : "-"; } }

  public static void main(String[] a) throws Exception {
    // 1 direct SQL
    for (String type : new String[]{"Person", "Sub"}) {
      Database db = mk("d_" + type, true);
      w(db, "sql", "INSERT INTO " + type + " SET x=1");
      String c = counts(db);
      w(db, "sql", "UPDATE " + type + " SET x=2");
      String u = counts(db);
      w(db, "sql", "DELETE FROM " + type);
      String d = counts(db);
      report("sql-direct-" + type + " create", "{ac=1, bc=1}", c);
      report("sql-direct-" + type + " update(cum)", "{ac=1, au=1, bc=1, bu=1}", u);
      report("sql-direct-" + type + " delete(cum)", "{ac=1, ad=1, au=1, bc=1, bd=1, bu=1}", d);
      db.close();
    }
    // 2 java API
    for (String type : new String[]{"Person", "Sub"}) {
      Database db = mk("j_" + type, true);
      db.begin();
      MutableVertex v = db.newVertex(type).set("x", 1); v.save(); db.commit();
      String c = counts(db);
      db.begin(); v = v.modify().set("x", 2); v.save(); db.commit();
      String u = counts(db);
      db.begin(); v.delete(); db.commit();
      String d = counts(db);
      report("java-" + type + " create", "{ac=1, bc=1}", c);
      report("java-" + type + " update(cum)", "{ac=1, au=1, bc=1, bu=1}", u);
      report("java-" + type + " delete(cum)", "{ac=1, ad=1, au=1, bc=1, bd=1, bu=1}", d);
      db.close();
    }
    // 3 cypher
    for (String type : new String[]{"Person", "Sub"}) {
      Database db = mk("c_" + type, true);
      try {
        w(db, "opencypher", "CREATE (:" + type + " {x:1})");
        String c = counts(db);
        w(db, "opencypher", "MATCH (n:" + type + ") SET n.x = 2");
        String u = counts(db);
        w(db, "opencypher", "MATCH (n:" + type + ") DELETE n");
        String d = counts(db);
        report("cypher-" + type + " create", "{ac=1, bc=1}", c);
        report("cypher-" + type + " update(cum)", "{ac=1, au=1, bc=1, bu=1}", u);
        report("cypher-" + type + " delete(cum)", "{ac=1, ad=1, au=1, bc=1, bd=1, bu=1}", d);
      } catch (Throwable t) { System.out.println("ERR cypher-" + type + " " + t); }
      db.close();
    }
    // 4 bulk
    {
      Database db = mk("bulk", true);
      db.command("sql", "CREATE DOCUMENT TYPE Src");
      db.begin(); for (int i = 0; i < 100; i++) db.newDocument("Src").set("x", i).save(); db.commit();
      w(db, "sql", "INSERT INTO Person FROM SELECT x FROM Src");
      report("bulk insert-select create", "{ac=100, bc=100}", counts(db));
      clear(db);
      w(db, "sql", "UPDATE Person SET x = x + 1");
      report("bulk update", "{au=100, bu=100}", counts(db));
      clear(db);
      w(db, "sql", "UPDATE Sub SET x = 1");
      report("bulk update Sub (none exist)", "{}", counts(db));
      clear(db);
      w(db, "sql", "DELETE FROM Person");
      report("bulk delete", "{ad=100, bd=100}", counts(db));
      w(db, "sql", "INSERT INTO Person FROM SELECT x FROM Src"); clear(db);
      w(db, "sql", "DELETE FROM Person WHERE x < 10");
      report("bulk delete where", "{ad=10, bd=10}", counts(db));
      db.close();
    }
    // 5 rollback / failure
    {
      Database db = mk("rb", true);
      db.begin(); w(db, "sql", "INSERT INTO Person SET x=1"); db.rollback();
      report("rollback insert audit", "{}", counts(db));
      w(db, "sql", "INSERT INTO Person SET x=1"); clear(db);
      db.begin(); w(db, "sql", "UPDATE Person SET x=5"); w(db, "sql", "DELETE FROM Person"); db.rollback();
      report("rollback update+delete audit", "{}", counts(db));
      report("rollback person count", "1", q(db, "SELECT count(*) FROM Person"));
      // failing commit: unique violation
      db.command("sql", "CREATE DOCUMENT TYPE U"); db.command("sql", "CREATE PROPERTY U.k INTEGER"); db.command("sql", "CREATE INDEX ON U (k) UNIQUE");
      db.command("sql", "CREATE TRIGGER u_c AFTER CREATE ON TYPE U EXECUTE SQL 'INSERT INTO Audit SET tag=\"uc\"'");
      w(db, "sql", "INSERT INTO U SET k=1"); clear(db);
      try { db.begin(); w(db, "sql", "INSERT INTO U SET k=2"); w(db, "sql", "INSERT INTO U SET k=1"); db.commit(); System.out.println("no exception"); }
      catch (Throwable t) { System.out.println("  dup threw " + t.getClass().getSimpleName()); if (db.isTransactionActive()) db.rollback(); }
      report("failed statement/commit audit", "{}", counts(db));
      report("failed: U rows", "1", q(db, "SELECT count(*) FROM U"));
      db.close();
    }
    // 6 reject
    {
      Database db = mk("rej", false);
      db.command("sql", "CREATE TRIGGER rej BEFORE CREATE ON TYPE Person EXECUTE JAVASCRIPT 'false'");
      Database dbx = db;
      try { w(db, "sql", "INSERT INTO Person SET x=1"); System.out.println("  sql insert: no exception"); } catch (Throwable t) { System.out.println("  sql insert threw " + t.getClass().getSimpleName() + ": " + t.getMessage()); }
      report("reject sql insert count", "0", q(db, "SELECT count(*) FROM Person"));
      try { db.begin(); db.newVertex("Person").set("x", 1).save(); db.commit(); System.out.println("  java save: no exception"); } catch (Throwable t) { System.out.println("  java save threw " + t.getClass().getSimpleName()); if (db.isTransactionActive()) db.rollback(); }
      report("reject java count", "0", q(db, "SELECT count(*) FROM Person"));
      try { w(db, "opencypher", "CREATE (:Person {x:1})"); System.out.println("  cypher: no exception"); } catch (Throwable t) { System.out.println("  cypher threw " + t.getClass().getSimpleName()); }
      report("reject cypher count", "0", q(db, "SELECT count(*) FROM Person"));
      try { w(db, "sql", "INSERT INTO Sub SET x=1"); System.out.println("  sub insert: no exception"); } catch (Throwable t) { System.out.println("  sub insert threw"); }
      report("reject Sub count (parent trigger)", "0", q(db, "SELECT count(*) FROM Sub"));
      db.command("sql", "DROP TRIGGER rej");
      w(db, "sql", "INSERT INTO Person SET x=1");
      report("after drop reject: count", "1", q(db, "SELECT count(*) FROM Person"));
      // BEFORE UPDATE reject, BEFORE DELETE reject
      db.command("sql", "CREATE TRIGGER rej2 BEFORE UPDATE ON TYPE Person EXECUTE JAVASCRIPT 'false'");
      db.command("sql", "CREATE TRIGGER rej3 BEFORE DELETE ON TYPE Person EXECUTE JAVASCRIPT 'false'");
      try { w(db, "sql", "UPDATE Person SET x=9"); System.out.println("  update: no exception"); } catch (Throwable t) { System.out.println("  update threw " + t.getClass().getSimpleName()); }
      report("reject update x", "1", q(db, "SELECT x FROM Person"));
      try { w(db, "sql", "DELETE FROM Person"); System.out.println("  delete: no exception"); } catch (Throwable t) { System.out.println("  delete threw " + t.getClass().getSimpleName()); }
      report("reject delete count", "1", q(db, "SELECT count(*) FROM Person"));
      db.close();
    }
    // 7 edges
    {
      Database db = mk("edge", true);
      db.begin();
      MutableVertex a1 = db.newVertex("Person").set("x", 1).save(), b = db.newVertex("Person").set("x", 2).save(), c = db.newVertex("Person").set("x", 3).save();
      a1.newEdge("Knows", b); a1.newEdge("Knows", c);
      db.commit();
      report("edge create via API", "{ac=3, bc=3, kc=2}", counts(db));
      clear(db);
      w(db, "sql", "DELETE VERTEX FROM Person WHERE x = 1");
      report("delete vertex w/ 2 edges", "{ad=1, bd=1, kd=2}", counts(db));
      clear(db);
      w(db, "sql", "CREATE EDGE Knows FROM (SELECT FROM Person WHERE x=2) TO (SELECT FROM Person WHERE x=3)");
      report("sql create edge", "{kc=1}", counts(db));
      clear(db);
      w(db, "sql", "DELETE FROM Knows");
      report("delete edge sql", "{kd=1}", counts(db));
      clear(db);
      try { w(db, "opencypher", "MATCH (p:Person {x:2}), (q:Person {x:3}) CREATE (p)-[:Knows]->(q)"); report("cypher create edge", "{kc=1}", counts(db)); } catch (Throwable t) { System.out.println("ERR cypher edge " + t); }
      clear(db);
      try { w(db, "opencypher", "MATCH (p:Person {x:2}) DETACH DELETE p"); report("cypher detach delete (1 edge in, p=2)", "{ad=1, bd=1, kd=1}", counts(db)); } catch (Throwable t) { System.out.println("ERR cypher detach " + t); }
      db.close();
    }
    // 8 recursion
    {
      Database db = mk("rec", false);
      db.command("sql", "CREATE TRIGGER rec AFTER CREATE ON TYPE Doc EXECUTE SQL 'INSERT INTO Doc SET n=1'");
      Thread t = new Thread(() -> { try { w(db, "sql", "INSERT INTO Doc SET n=0"); System.out.println("  recursion: returned"); } catch (Throwable e) { System.out.println("  recursion threw " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).substring(0, Math.min(120, String.valueOf(e.getMessage()).length()))); } });
      t.setDaemon(true); t.start(); t.join(30000);
      System.out.println((t.isAlive() ? "CAND recursion HANG >30s" : "OK   recursion terminated"));
      if (!t.isAlive()) System.out.println("  Doc rows: " + q(db, "SELECT count(*) FROM Doc"));
      if (t.isAlive()) { System.out.flush(); Runtime.getRuntime().halt(0); }
      db.close();
    }
    // 9 reopen + drop
    {
      Database db = mk("ro", true); db.close();
      DatabaseFactory df = new DatabaseFactory(ROOT + "/ro"); db = df.open();
      w(db, "sql", "INSERT INTO Person SET x=1");
      w(db, "sql", "INSERT INTO Sub SET x=1");
      report("reopen create Person+Sub", "{ac=2, bc=2}", counts(db));
      clear(db);
      for (String t : new String[]{"t_bc","t_ac","t_bu","t_au","t_bd","t_ad","k_c","k_d"}) db.command("sql", "DROP TRIGGER " + t);
      w(db, "sql", "INSERT INTO Person SET x=1");
      w(db, "sql", "UPDATE Person SET x=2"); w(db, "sql", "DELETE FROM Person");
      report("after drop (live)", "{}", counts(db));
      db.close();
      db = df.open();
      w(db, "sql", "INSERT INTO Person SET x=1");
      report("after drop+reopen", "{}", counts(db));
      db.close();
      // drop on reopened db, then fire
      db = mk("ro2", true); db.close(); db = df.open(); // other db
      Database d2 = new DatabaseFactory(ROOT + "/ro2").open();
      d2.command("sql", "DROP TRIGGER t_ac"); w(d2, "sql", "INSERT INTO Person SET x=1");
      report("drop after reopen then insert", "{bc=1}", counts(d2));
      d2.close(); db.close();
    }
    System.exit(0);
  }
}
