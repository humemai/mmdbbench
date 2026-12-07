import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Probe: what a hash index (UNIQUE_HASH, NOTUNIQUE_HASH) and the sorted LSM index (UNIQUE, NOTUNIQUE) do with STRING keys of growing length, with many duplicates
 * of one key, and with DOUBLE keys (NaN, -0.0). One transaction per insert, so the failing commit is the one printed.
 *   java HashProbe <empty directory>
 */
public class HashProbe {
  static String chain(final Throwable t) {
    final StringBuilder b = new StringBuilder();
    for (Throwable c = t; c != null; c = c.getCause())
      b.append(c.getClass().getSimpleName()).append(": ").append(String.valueOf(c.getMessage()).replaceAll("\\s+", " ")).append(" <- ");
    return b.toString();
  }

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (final String idx : new String[] { "UNIQUE_HASH", "UNIQUE", "NOTUNIQUE_HASH", "NOTUNIQUE" }) {
      final String t = "S_" + idx;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".s STRING");
      db.command("sql", "CREATE INDEX ON " + t + " (s) " + idx);
      for (final int len : new int[] { 10, 100, 250, 1000, 4000, 10000, 20000, 30000, 40000, 60000, 65000, 70000, 100000, 200000 }) {
        final String key = "k".repeat(len - 1) + "z";
        String res;
        try {
          db.transaction(() -> db.newDocument(t).set("s", key).save());
          try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t + " WHERE s = :k", Map.of("k", key))) {
            res = "inserted; lookup count=" + rs.next().getProperty("n");
          }
        } catch (final Throwable e) {
          res = "FAILED " + chain(e);
        }
        System.out.println(idx + " key length " + len + ": " + res.substring(0, Math.min(400, res.length())));
      }
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t)) {
        System.out.println(idx + " rows after the length series: " + rs.next().getProperty("n"));
      }
    }
    // many duplicates of one key
    for (final String idx : new String[] { "NOTUNIQUE_HASH", "NOTUNIQUE" }) {
      final String t = "D_" + idx;
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".x DOUBLE");
      db.command("sql", "CREATE INDEX ON " + t + " (x) " + idx);
      int ok = 0;
      String firstFail = null;
      for (int i = 0; i < 5000; i++) {
        final int fi = i;
        try {
          db.transaction(() -> db.newDocument(t).set("x", 0.3).set("i", fi).save());
          ok++;
        } catch (final Throwable e) {
          if (firstFail == null)
            firstFail = "at insert " + i + ": " + chain(e);
        }
      }
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t + " WHERE x = 0.3")) {
        System.out.println(idx + " 5000 duplicates of one DOUBLE key: committed " + ok + ", count via index " + rs.next().getProperty("n") + (firstFail == null ? "" : ", first failure " + firstFail));
      }
    }
    // bulk async duplicates, as the load op does
    for (final String idx : new String[] { "NOTUNIQUE_HASH", "NOTUNIQUE" }) {
      final String t = "B_" + idx;
      db.command("sql", "CREATE DOCUMENT TYPE " + t + " BUCKETS 3");
      db.command("sql", "CREATE PROPERTY " + t + ".x DOUBLE");
      db.command("sql", "CREATE INDEX ON " + t + " (x) " + idx);
      final java.util.concurrent.atomic.AtomicInteger fails = new java.util.concurrent.atomic.AtomicInteger();
      final String[] first = new String[1];
      db.async().setParallelLevel(3);
      for (int i = 0; i < 20000; i++)
        db.async().createRecord(db.newDocument(t).set("x", (double) (i % 19)), (com.arcadedb.database.async.NewRecordCallback) null, (com.arcadedb.database.async.ErrorCallback) e -> {
          fails.incrementAndGet();
          if (first[0] == null)
            first[0] = chain(e);
        });
      db.async().waitCompletion();
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t)) {
        System.out.println(idx + " async 20000 rows over 19 DOUBLE keys: failures " + fails.get() + ", stored " + rs.next().getProperty("n") + (first[0] == null ? "" : ", first " + first[0]));
      }
    }
    db.close();
  }
}
