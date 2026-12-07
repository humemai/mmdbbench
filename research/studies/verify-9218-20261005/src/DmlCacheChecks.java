import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Adjacent correctness cases of #9207 that PR #9218 claims: the cached WHERE plan of an UPDATE / DELETE by key is reused
 * across executions, stays right after DROP INDEX and CREATE INDEX (the plan must not keep a dropped index), and the
 * Halloween guard (#8814) still holds when an UPDATE that rewrites its own key is served from the cache. Every line
 * prints what the statement reported and what a SELECT reads back afterwards; the expected value is in brackets.
 *
 *   java DmlCacheChecks <dbDir>
 */
public class DmlCacheChecks {
  static Database db;

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Part");
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG");
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE");
    db.begin();
    for (long k = 0; k < 10_000; k++)
      db.newDocument("Part").set("p_partkey", k).set("stock", 1_000L).save();
    db.commit();

    final String upd = "UPDATE Part SET stock = stock - 1 WHERE p_partkey = :k";
    final String del = "DELETE FROM Part WHERE p_partkey = :k";
    for (int i = 0; i < 3; i++)
      p("1 UPDATE by key k=1, execution " + (i + 1), cmd(upd, 1L), "1");
    p("1 stock of k=1 after three UPDATEs", one("SELECT stock FROM Part WHERE p_partkey = 1", "stock"), "997");
    p("2 DELETE by key k=2", cmd(del, 2L), "1");
    p("2 DELETE by key k=3 (same statement)", cmd(del, 3L), "1");
    p("2 rows left with k in 2..3", one("SELECT count(*) AS c FROM Part WHERE p_partkey >= 2 AND p_partkey <= 3", "c"), "0");

    db.command("sql", "DROP INDEX `Part[p_partkey]`");
    p("3 after DROP INDEX: UPDATE by key k=1", cmd(upd, 1L), "1");
    p("3 after DROP INDEX: stock of k=1", one("SELECT stock FROM Part WHERE p_partkey = 1", "stock"), "996");
    p("3 after DROP INDEX: DELETE by key k=4", cmd(del, 4L), "1");
    p("3 after DROP INDEX: rows with k=4", one("SELECT count(*) AS c FROM Part WHERE p_partkey = 4", "c"), "0");

    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE");
    p("4 after CREATE INDEX: UPDATE by key k=5", cmd(upd, 5L), "1");
    p("4 after CREATE INDEX: stock of k=5", one("SELECT stock FROM Part WHERE p_partkey = 5", "stock"), "999");
    p("4 after CREATE INDEX: DELETE by key k=6", cmd(del, 6L), "1");
    p("4 after CREATE INDEX: EXPLAIN of the SELECT by key uses the index",
        String.valueOf(explain("SELECT FROM Part WHERE p_partkey = 7").contains("FETCH FROM INDEX")), "true");

    // Halloween (#8814): an UPDATE that moves the key it walks must visit each row once, also when its plan is cached
    final String hal = "UPDATE Part SET p_partkey = p_partkey + 100000 WHERE p_partkey >= :lo AND p_partkey < :hi";
    p("5 Halloween UPDATE range 100..199, execution 1", cmdRange(hal, 100L, 200L), "100");
    p("5 Halloween UPDATE range 200..299, execution 2", cmdRange(hal, 200L, 300L), "100");
    p("5 rows moved once (k in 100100..100299)",
        one("SELECT count(*) AS c FROM Part WHERE p_partkey >= 100100 AND p_partkey < 100300", "c"), "200");
    p("5 rows moved twice (k >= 200000)", one("SELECT count(*) AS c FROM Part WHERE p_partkey >= 200000", "c"), "0");
    p("5 total rows (10,000 minus the four deleted, k = 2, 3, 4, 6)", one("SELECT count(*) AS c FROM Part", "c"), "9996");
    db.close();
  }

  static void p(final String name, final String got, final String want) {
    System.out.printf("CHECK %-70s %-8s [%s] %s%n", name, got, want, got.equals(want) ? "OK" : "WRONG");
  }

  static String cmd(final String sql, final long k) {
    try {
      db.begin();
      String c;
      try (ResultSet rs = db.command("sql", sql, Map.of("k", k))) {
        c = String.valueOf(rs.next().<Object>getProperty("count"));
      }
      db.commit();
      return c;
    } catch (final Exception e) {
      if (db.isTransactionActive())
        db.rollback();
      return "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
  }

  static String cmdRange(final String sql, final long lo, final long hi) {
    try {
      db.begin();
      String c;
      try (ResultSet rs = db.command("sql", sql, Map.of("lo", lo, "hi", hi))) {
        c = String.valueOf(rs.next().<Object>getProperty("count"));
      }
      db.commit();
      return c;
    } catch (final Exception e) {
      if (db.isTransactionActive())
        db.rollback();
      return "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
  }

  static String one(final String sql, final String prop) {
    try (ResultSet rs = db.query("sql", sql)) {
      return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty(prop)) : "no row";
    }
  }

  static String explain(final String sql) {
    try (ResultSet rs = db.query("sql", "EXPLAIN " + sql)) {
      final Result r = rs.next();
      return String.valueOf(r.<Object>getProperty("executionPlanAsString"));
    }
  }
}
