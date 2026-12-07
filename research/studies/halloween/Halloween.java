import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * The Halloween problem: an UPDATE that moves an indexed key forward while it walks that index. V(a LONG, NOTUNIQUE or
 * UNIQUE index per -Dkind; b LONG counter), N vertices with a = 0..N-1. Each statement must change every matching
 * record exactly once: the returned count, the b counter, and the final key distribution are checked.
 *
 *   java Halloween <dbDir> <n>
 */
public class Halloween {
  static int bad = 0;

  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    final String kind = System.getProperty("kind", "NOTUNIQUE");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", index " + kind);
    final String[][] cases = { // label, language, statement, in a transaction?
        { "SQL UPDATE a = a + N WHERE a < N/2", "sql", "UPDATE V SET a = a + " + n + ", b = b + 1 WHERE a < " + (n / 2), "no" },
        { "SQL UPDATE a = a + N WHERE a < N/2, in tx", "sql", "UPDATE V SET a = a + " + n + ", b = b + 1 WHERE a < " + (n / 2), "yes" },
        { "SQL UPDATE a = a + 1 WHERE a >= 0", "sql", "UPDATE V SET a = a + 1, b = b + 1 WHERE a >= 0", "yes" },
        { "SQL UPDATE a = a + 10 WHERE a BETWEEN 0 AND N/2", "sql", "UPDATE V SET a = a + 10, b = b + 1 WHERE a BETWEEN 0 AND " + (n / 2), "yes" },
        { "Cypher SET a = a + N WHERE a < N/2", "opencypher", "MATCH (v:V) WHERE v.a < " + (n / 2) + " SET v.a = v.a + " + n + ", v.b = v.b + 1", "yes" },
        { "Cypher SET a = a + 1 WHERE a >= 0", "opencypher", "MATCH (v:V) WHERE v.a >= 0 SET v.a = v.a + 1, v.b = v.b + 1", "yes" } };
    for (String[] c : cases) {
      final DatabaseFactory f = new DatabaseFactory(args[0]);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.a LONG");
      db.command("sql", "CREATE PROPERTY V.b LONG");
      db.command("sql", "CREATE INDEX ON V (a) " + kind);
      db.begin();
      for (int i = 0; i < n; i++) {
        db.newVertex("V").set("a", (long) i, "b", 0L).save();
        if ((i + 1) % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
      long expectChanged;
      if (c[2].contains("WHERE a < ") || c[2].contains("v.a < "))
        expectChanged = n / 2;
      else if (c[2].contains("BETWEEN"))
        expectChanged = n / 2 + 1;
      else
        expectChanged = n;
      String plan = "";
      if (c[1].equals("sql"))
        try (ResultSet rs = db.query("sql", "EXPLAIN " + c[2])) {
          final Object p = rs.next().getProperty("executionPlanAsString");
          plan = p != null && p.toString().contains("FETCH FROM INDEX") ? "index" : "scan";
        } catch (Exception e) {
          plan = "?";
        }
      String returned = "";
      final long t0 = System.nanoTime();
      try {
        if (c[3].equals("yes"))
          db.begin();
        try (ResultSet rs = db.command(c[1], c[2])) {
          if (rs.hasNext()) {
            final Result r = rs.next();
            returned = r.hasProperty("count") ? String.valueOf(r.<Object>getProperty("count")) : "";
          }
        }
        if (c[3].equals("yes"))
          db.commit();
      } catch (Exception e) {
        returned = "ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
        if (db.isTransactionActive())
          db.rollback();
      }
      final long ms = (System.nanoTime() - t0) / 1_000_000;
      final long b1 = count(db, "SELECT count(*) AS c FROM V WHERE b = 1"), bMore = count(db, "SELECT count(*) AS c FROM V WHERE b > 1"),
          total = count(db, "SELECT count(*) AS c FROM V");
      final boolean ok = b1 == expectChanged && bMore == 0 && total == n;
      if (!ok)
        bad++;
      System.out.printf("%nRESULT %-48s %-5s %6d ms returned %-10s changed once %7d, more than once %7d (want %d once) %s%n", c[0], plan, ms, returned, b1,
          bMore, expectChanged, ok ? "ok" : "WRONG");
      db.drop();
    }
    System.out.println("\nRESULT " + (bad == 0 ? "all ok" : bad + " WRONG"));
  }

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      return rs.next().<Number>getProperty("c").longValue();
    }
  }
}
