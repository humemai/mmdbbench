import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Index-served reads against a scan that cannot use the index, on indexes built by many small commits (the condition
 * of #8806). One document type per index shape, 300,000 documents each, committed every 1,000:
 *   A3  UNIQUE (a, b, c): a in 10 values, b in 10, c unique within (a, b); read by a, by (a, b), by (a, b) with c >= x
 *   NU  NOTUNIQUE (host, ts), every (host, ts) written twice: read by host
 *   U1  UNIQUE (k) LONG: read k >= x, k BETWEEN x AND y
 *   S1  UNIQUE (name) STRING 'n_<host>_<seq>': read name LIKE 'n_7_%', name >= 'n_7_' AND name < 'n_7`'
 * Prints index count / scan count per read and "ok" or "WRONG".
 *
 *   java IndexShapes <dbDir>
 */
public class IndexShapes {
  static final int N = 300_000, COMMIT = 1_000;

  public static void main(String[] a) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE DOCUMENT TYPE A3", "CREATE PROPERTY A3.a STRING", "CREATE PROPERTY A3.b STRING", "CREATE PROPERTY A3.c LONG",
        "CREATE INDEX ON A3 (a, b, c) UNIQUE", "CREATE DOCUMENT TYPE NU", "CREATE PROPERTY NU.host STRING", "CREATE PROPERTY NU.ts LONG",
        "CREATE INDEX ON NU (host, ts) NOTUNIQUE", "CREATE DOCUMENT TYPE U1", "CREATE PROPERTY U1.k LONG", "CREATE INDEX ON U1 (k) UNIQUE",
        "CREATE DOCUMENT TYPE S1", "CREATE PROPERTY S1.name STRING", "CREATE INDEX ON S1 (name) UNIQUE" })
      db.command("sql", ddl);
    db.begin();
    for (int i = 0; i < N; i++) {
      db.newDocument("A3").set("a", "a_" + (i % 10), "b", "b_" + ((i / 10) % 10), "c", (long) (i / 100)).save();
      db.newDocument("NU").set("host", "host_" + (i % 10), "ts", (long) (i / 20) * 10).save(); // each (host, ts) twice
      db.newDocument("U1").set("k", (long) i).save();
      db.newDocument("S1").set("name", String.format("n_%d_%07d", i % 10, i / 10)).save();
      if ((i + 1) % COMMIT == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] reads = {
        // label, index-served query, the same predicate written so no index can serve it
        { "A3 by a", "SELECT count(*) AS c FROM A3 WHERE a = 'a_7'", "SELECT count(*) AS c FROM A3 WHERE a.toUpperCase() = 'A_7'" },
        { "A3 by (a, b)", "SELECT count(*) AS c FROM A3 WHERE a = 'a_7' AND b = 'b_3'",
          "SELECT count(*) AS c FROM A3 WHERE a.toUpperCase() = 'A_7' AND b.toUpperCase() = 'B_3'" },
        { "A3 by (a, b), c >= 1500", "SELECT count(*) AS c FROM A3 WHERE a = 'a_7' AND b = 'b_3' AND c >= 1500",
          "SELECT count(*) AS c FROM A3 WHERE a.toUpperCase() = 'A_7' AND b.toUpperCase() = 'B_3' AND c + 0 >= 1500" },
        { "NU by host", "SELECT count(*) AS c FROM NU WHERE host = 'host_7'", "SELECT count(*) AS c FROM NU WHERE host.toUpperCase() = 'HOST_7'" },
        { "U1 k >= 150000", "SELECT count(*) AS c FROM U1 WHERE k >= 150000", "SELECT count(*) AS c FROM U1 WHERE k + 0 >= 150000" },
        { "U1 k BETWEEN 1000 AND 250000", "SELECT count(*) AS c FROM U1 WHERE k BETWEEN 1000 AND 250000",
          "SELECT count(*) AS c FROM U1 WHERE k + 0 >= 1000 AND k + 0 <= 250000" },
        { "S1 LIKE 'n_7_%'", "SELECT count(*) AS c FROM S1 WHERE name LIKE 'n_7_%'", "SELECT count(*) AS c FROM S1 WHERE name.toUpperCase() LIKE 'N_7_%'" },
        { "S1 range ['n_7_', 'n_7`')", "SELECT count(*) AS c FROM S1 WHERE name >= 'n_7_' AND name < 'n_7`'",
          "SELECT count(*) AS c FROM S1 WHERE name.toUpperCase() >= 'N_7_' AND name.toUpperCase() < 'N_7`'" } };
    for (String[] r : reads) {
      final long viaIndex = count(db, r[1]), viaScan = count(db, r[2]);
      String plan;
      try (ResultSet rs = db.query("sql", "EXPLAIN " + r[1])) {
        plan = rs.next().<String>getProperty("executionPlanAsString").contains("FETCH FROM INDEX") ? "index" : "no index";
      }
      System.out.printf("%nRESULT %-30s %-8s index-served %7d, scan %7d  %s%n", r[0], plan, viaIndex, viaScan, viaIndex == viaScan ? "ok" : "WRONG");
    }
    db.close();
  }

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }
}
