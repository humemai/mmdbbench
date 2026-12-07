// REMOVE WHEN: the E-07 re-verification (this folder, README.md) is read or its comment on ArcadeData/arcadedb#10712 is posted or dropped.
// E07RrCount: inside one REPEATABLE_READ (or READ_COMMITTED) transaction, read a type (scan first, so the pages are pinned), let ANOTHER thread
// commit (+50 inserts, 1 update, 1 delete), read again in the same transaction. Run: java -cp "JARS/*" E07RrCount.java DIR LEVEL
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class E07RrCount {
  static Database db;
  static long q(String sql) { try (ResultSet rs = db.query("sql", sql)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  static long scan() { long c = 0; try (ResultSet rs = db.query("sql", "SELECT id FROM T")) { while (rs.hasNext()) { rs.next(); c++; } } return c; }
  static String snap() {
    long sc = scan();   // the scan first: it reads (and under REPEATABLE_READ pins) the pages
    return "scan(SELECT id)=" + sc + " count(*)=" + q("SELECT count(*) AS c FROM T") + " countType=" + db.countType("T", true)
        + " count(id)=" + q("SELECT count(id) AS c FROM T") + " count(*) WHERE id>=0=" + q("SELECT count(*) AS c FROM T WHERE id >= 0")
        + " id=120 by index=" + q("SELECT count(*) AS c FROM T WHERE id = 120") + " v of id 5=" + q("SELECT v AS c FROM T WHERE id = 5")
        + " id=6 present=" + q("SELECT count(*) AS c FROM T WHERE id = 6");
  }
  public static void main(String[] a) throws Exception {
    String dir = a[0]; String level = a[1];
    db = new DatabaseFactory(dir).create();
    db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE PROPERTY T.id INTEGER"); db.command("sql", "CREATE INDEX ON T (id) UNIQUE");
    db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "INSERT INTO T SET id = ?, v = 0", i); });
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " level " + level);
    db.begin(Database.TRANSACTION_ISOLATION_LEVEL.valueOf(level));
    System.out.println("RESULT " + level + " | in tx, before the foreign commit | " + snap());
    Thread w = new Thread(() -> {
      db.begin();
      for (int i = 100; i < 150; i++) db.command("sql", "INSERT INTO T SET id = ?, v = 0", i);
      db.command("sql", "UPDATE T SET v = 1 WHERE id = 5"); db.command("sql", "DELETE FROM T WHERE id = 6");
      db.commit();
    });
    w.start(); w.join();
    System.out.println("RESULT " + level + " | in tx, after the foreign commit (+50 rows, v of id 5 -> 1, id 6 deleted) | " + snap());
    db.rollback();
    System.out.println("RESULT " + level + " | after rollback (committed state) | " + snap());
    db.close();
  }
}
