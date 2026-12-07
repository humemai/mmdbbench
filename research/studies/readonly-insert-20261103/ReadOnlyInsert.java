import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.ComponentFile;

import java.io.File;

/**
 * Writes on a database opened READ_ONLY, inside a begun transaction. Engine API only. Args: DB_DIR.
 * Case 1: begin(), newDocument("Note").set("n",3).save(), commit(). Case 2: begin(), db.command("sql","INSERT INTO Note SET n = 4"), commit().
 * Prints the engine version and one CHECK line per step. A step says RAISED (class and message) or NO-RAISE; "ok" means the database refused
 * a write somewhere and the row count is unchanged. Exit code is 0 whatever the outcome: the lines are the result.
 */
public class ReadOnlyInsert {
  static String attempt(final Runnable r) {
    try {
      r.run();
      return null;
    } catch (final Throwable t) {
      return t.getClass().getName() + ": " + t.getMessage();
    }
  }

  static long count(final String path) {
    final DatabaseFactory f = new DatabaseFactory(path);
    try (Database db = f.open(ComponentFile.MODE.READ_ONLY)) {
      return db.countType("Note", true);
    } finally {
      f.close();
    }
  }

  static void line(final String id, final String state, final String detail) {
    System.out.println("CHECK " + id + " " + state + ": " + detail);
  }

  public static void main(final String[] a) {
    final String path = a[0];
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory seed = new DatabaseFactory(path);
    if (seed.exists())
      seed.open().drop();
    try (Database db = seed.create()) {
      db.getSchema().createDocumentType("Note");
      db.transaction(() -> {
        db.newDocument("Note").set("n", 1).save();
        db.newDocument("Note").set("n", 2).save();
      });
    }
    seed.close();
    final long before = count(path);
    System.out.println("seed rows=" + before);

    // Case 1: Document.save() then commit() in a begun transaction.
    final DatabaseFactory f1 = new DatabaseFactory(path);
    final Database db1 = f1.open(ComponentFile.MODE.READ_ONLY);
    System.out.println("case1 mode=" + db1.getMode());
    final String b1 = attempt(db1::begin);
    line("c1_begin_raises", b1 == null ? "ok" : "RAISED", b1 == null ? "NO-RAISE (begin is not refused)" : b1);
    final String s1 = attempt(() -> db1.newDocument("Note").set("n", 3).save());
    line("c1_save_raises", s1 != null ? "ok" : "FAIL", s1 == null ? "NO-RAISE" : "RAISED " + s1);
    final String c1 = attempt(db1::commit);
    line("c1_commit_raises", c1 != null ? "ok" : "FAIL", c1 == null ? "NO-RAISE" : "RAISED " + c1);
    final String r1 = attempt(db1::rollback);
    line("c1_rollback_after", r1 == null ? "ok" : "RAISED", r1 == null ? "NO-RAISE (isTransactionActive=" + db1.isTransactionActive() + ")" : r1);
    db1.close();
    f1.close();
    final long after1 = count(path);
    line("c1_count_unchanged", after1 == before ? "ok" : "FAIL", "before=" + before + " after=" + after1);

    // Case 2: the same through SQL.
    final DatabaseFactory f2 = new DatabaseFactory(path);
    final Database db2 = f2.open(ComponentFile.MODE.READ_ONLY);
    final String b2 = attempt(db2::begin);
    line("c2_begin_raises", b2 == null ? "ok" : "RAISED", b2 == null ? "NO-RAISE (begin is not refused)" : b2);
    final String s2 = attempt(() -> db2.command("sql", "INSERT INTO Note SET n = 4").close());
    line("c2_sql_insert_raises", s2 != null ? "ok" : "FAIL", s2 == null ? "NO-RAISE" : "RAISED " + s2);
    final String c2 = attempt(db2::commit);
    line("c2_commit_raises", c2 != null ? "ok" : "FAIL", c2 == null ? "NO-RAISE" : "RAISED " + c2);
    attempt(db2::rollback);
    db2.close();
    f2.close();
    final long after2 = count(path);
    line("c2_count_unchanged", after2 == before ? "ok" : "FAIL", "before=" + before + " after=" + after2);
    line("count_unchanged", after2 == before ? "ok" : "FAIL", "before=" + before + " final=" + after2);
  }
}
