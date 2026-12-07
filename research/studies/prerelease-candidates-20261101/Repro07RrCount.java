// REMOVE WHEN: the 26.11.1 pre-release regression check of #10712 (README.md here) is read.
// E-07 / #10712 (our comment of 2026-10-25, fixed by #10793 in 26.11.1, verified on d37fed8ee2): under REPEATABLE_READ, count(*) and countType()
// must stay at the transaction's snapshot while another thread commits (they followed the committed bucket counters before #10793).
//
// One transaction at the level under test: scan the type (pins its pages), read the counts; ANOTHER thread commits +50 inserts, 1 update, 1 delete;
// read again in the same transaction; then one own insert on top. Both levels run in this JVM (own database directory each).
//   REPEATABLE_READ expected after the foreign commit: count(*) = countType = 100 (snapshot); with one own insert 101.
//   READ_COMMITTED  expected after the foreign commit: 149 (follows commits) - a sanity row, not part of the verdict.
// REPRODUCED when, at REPEATABLE_READ, count(*) or countType() after the foreign commit is not the count before it (100), or the own insert gives
// something other than 101 on top of it.
//
//   java -cp 'LIB/*:.' Repro07RrCount DIR      (exit 0 REPRODUCED/NOT-REPRODUCED, 3 INCONCLUSIVE)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

public class Repro07RrCount {
  static Database db;

  static long q(final String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static long scan() {
    long c = 0;
    try (ResultSet rs = db.query("sql", "SELECT id FROM T")) {
      while (rs.hasNext()) {
        rs.next();
        c++;
      }
    }
    return c;
  }

  /** {scan, count(*), countType, count(id), count(*) WHERE id >= 0}; the scan goes first, so the pages are read (and, under REPEATABLE_READ, pinned). */
  static long[] snap() {
    final long sc = scan();
    return new long[] { sc, q("SELECT count(*) AS c FROM T"), db.countType("T", true), q("SELECT count(id) AS c FROM T"), q("SELECT count(*) AS c FROM T WHERE id >= 0") };
  }

  static String fmt(final long[] s) {
    return "scan=" + s[0] + " count(*)=" + s[1] + " countType=" + s[2] + " count(id)=" + s[3] + " count(*)WHERE=" + s[4];
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("Repro07RrCount: ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java " + System.getProperty("java.version"));
    String verdict = "INCONCLUSIVE";
    String detail = "";
    try {
      long[] rrBefore = null, rrAfter = null, rrOwn = null;
      for (final String level : new String[] { "REPEATABLE_READ", "READ_COMMITTED" }) {
        final DatabaseFactory f = new DatabaseFactory(a[0] + "/" + level);
        if (f.exists())
          f.open().drop();
        db = f.create();
        db.command("sql", "CREATE DOCUMENT TYPE T").close();
        db.command("sql", "CREATE PROPERTY T.id INTEGER").close();
        db.command("sql", "CREATE INDEX ON T (id) UNIQUE").close();
        db.transaction(() -> {
          for (int i = 0; i < 100; i++)
            db.command("sql", "INSERT INTO T SET id = ?, v = 0", i).close();
        });
        db.begin(Database.TRANSACTION_ISOLATION_LEVEL.valueOf(level));
        final long[] before = snap();
        System.out.println("RESULT " + level + " | in tx, before the foreign commit | " + fmt(before));
        final Throwable[] err = new Throwable[1];
        final Thread w = new Thread(() -> {
          try {
            db.begin();
            for (int i = 100; i < 150; i++)
              db.command("sql", "INSERT INTO T SET id = ?, v = 0", i).close();
            db.command("sql", "UPDATE T SET v = 1 WHERE id = 5").close();
            db.command("sql", "DELETE FROM T WHERE id = 6").close();
            db.commit();
          } catch (final Throwable t) {
            err[0] = t;
          }
        });
        w.start();
        w.join();
        if (err[0] != null)
          throw new IllegalStateException("foreign commit failed: " + err[0]);
        final long[] after = snap();
        System.out.println("RESULT " + level + " | in tx, after the foreign commit (+50, id 5 updated, id 6 deleted) | " + fmt(after));
        db.command("sql", "INSERT INTO T SET id = 1000, v = 0").close();
        final long[] own = snap();
        System.out.println("RESULT " + level + " | in tx, after one own insert | " + fmt(own));
        db.rollback();
        System.out.println("RESULT " + level + " | after rollback (committed state) | " + fmt(snap()));
        db.close();
        if (level.equals("REPEATABLE_READ")) {
          rrBefore = before;
          rrAfter = after;
          rrOwn = own;
        }
      }
      final boolean moved = rrAfter[1] != rrBefore[1] || rrAfter[2] != rrBefore[2];
      final boolean ownWrong = rrOwn[1] != rrBefore[1] + 1 || rrOwn[2] != rrBefore[2] + 1;
      verdict = (moved || ownWrong) ? "REPRODUCED" : "NOT-REPRODUCED";
      detail = "REPEATABLE_READ count(*) " + rrBefore[1] + " -> " + rrAfter[1] + " -> " + rrOwn[1] + " (own insert), countType " + rrBefore[2] + " -> " + rrAfter[2] + " -> " + rrOwn[2]
          + ", scan " + rrBefore[0] + " -> " + rrAfter[0];
    } catch (final Throwable t) {
      detail = t.toString();
    }
    System.out.println("RESULT E07 " + verdict + " engine=" + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + ") jdk="
        + System.getProperty("java.version") + " " + detail);
    System.exit(verdict.equals("INCONCLUSIVE") ? 3 : 0);
  }
}
