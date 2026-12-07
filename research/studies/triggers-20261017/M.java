import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class M {
  static String q(Database db, String s) { try (ResultSet rs = db.query("sql", s)) { return rs.hasNext() ? String.valueOf(rs.next().toMap().values().iterator().next()) : "-"; } }
  static Database mk(String n) {
    DatabaseFactory df = new DatabaseFactory(System.getProperty("root", "/work/db") + "/" + n);
    if (df.exists()) df.open().drop();
    Database db = df.create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE VERTEX TYPE S EXTENDS P");
    db.command("sql", "CREATE DOCUMENT TYPE Audit");
    db.command("sql", "CREATE DOCUMENT TYPE Src");
    db.command("sql", "CREATE EDGE TYPE E");
    return db;
  }
  static void w(Database db, String s) { db.begin(); try { db.command("sql", s); db.commit(); } finally { if (db.isTransactionActive()) db.rollback(); } }
  public static void main(String[] a) {
    // A: subtype does not fire the parent type's triggers
    Database db = mk("A");
    db.command("sql", "CREATE TRIGGER ta AFTER CREATE ON TYPE P EXECUTE SQL 'INSERT INTO Audit SET tag=\"ac\"'");
    w(db, "INSERT INTO P SET x=1"); w(db, "INSERT INTO S SET x=1");
    System.out.println("A  firings after 1 insert into P and 1 into S (expected 2): " + q(db, "SELECT count(*) FROM Audit"));
    System.out.println("A  SELECT FROM P counts S rows too: " + q(db, "SELECT count(*) FROM P"));
    db.close();
    // B: BEFORE veto is silent
    db = mk("B");
    db.command("sql", "CREATE TRIGGER tb BEFORE CREATE ON TYPE P EXECUTE JAVASCRIPT 'false'");
    db.begin();
    try (ResultSet rs = db.command("sql", "INSERT INTO P SET x=1")) {
      int n = 0; while (rs.hasNext()) { rs.next(); n++; }
      System.out.println("B  vetoed INSERT returned normally, result rows=" + n);
    } catch (Throwable t) { System.out.println("B  threw " + t); }
    db.commit();
    System.out.println("B  P rows (expected 0): " + q(db, "SELECT count(*) FROM P"));
    db.begin(); db.newVertex("P").set("x", 1).save(); db.commit();
    System.out.println("B  Java save() of vetoed vertex returned normally; P rows: " + q(db, "SELECT count(*) FROM P"));
    db.close();
    // C: INSERT ... SELECT fires UPDATE as well as CREATE
    db = mk("C");
    db.begin(); for (int i = 0; i < 3; i++) db.newDocument("Src").set("x", i).save(); db.commit();
    db.command("sql", "CREATE TRIGGER tc1 AFTER CREATE ON TYPE P EXECUTE SQL 'INSERT INTO Audit SET tag=\"create\"'");
    db.command("sql", "CREATE TRIGGER tc2 AFTER UPDATE ON TYPE P EXECUTE SQL 'INSERT INTO Audit SET tag=\"update\"'");
    w(db, "INSERT INTO P SET x=9");
    System.out.println("C  plain INSERT: create=" + q(db, "SELECT count(*) FROM Audit WHERE tag='create'") + " update=" + q(db, "SELECT count(*) FROM Audit WHERE tag='update'"));
    w(db, "DELETE FROM Audit");
    w(db, "INSERT INTO P FROM SELECT x FROM Src");
    System.out.println("C  INSERT..SELECT of 3 rows (expected create=3 update=0): create=" + q(db, "SELECT count(*) FROM Audit WHERE tag='create'") + " update=" + q(db, "SELECT count(*) FROM Audit WHERE tag='update'"));
    db.close();
    // D: creating an edge fires UPDATE on both endpoint vertices
    db = mk("D");
    db.begin(); db.command("sql", "INSERT INTO P SET x=1"); db.command("sql", "INSERT INTO P SET x=2"); db.commit();
    db.command("sql", "CREATE TRIGGER td AFTER UPDATE ON TYPE P EXECUTE SQL 'INSERT INTO Audit SET tag=\"update\"'");
    w(db, "CREATE EDGE E FROM (SELECT FROM P WHERE x=1) TO (SELECT FROM P WHERE x=2)");
    System.out.println("D  CREATE EDGE, no property of any P changed; UPDATE firings: " + q(db, "SELECT count(*) FROM Audit"));
    db.close();
    System.exit(0);
  }
}
