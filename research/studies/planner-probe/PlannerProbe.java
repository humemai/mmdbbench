import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Which questions an index could answer in O(log n) does the planner answer by scanning? N vertices of type D:
 *   x   INTEGER, uniform in [0, 10,000,000), NOTUNIQUE index
 *   s   STRING, 8 random hex characters, NOTUNIQUE index
 *   grp INTEGER in [0, 100), no index
 * Each query: 2 warm-up + 7 timed runs, p50, the row count or value, and the first operator lines of its plan.
 * The baseline is a count over grp, which no index serves (a full scan).
 *
 *   java PlannerProbe <dbDir> <n>
 */
public class PlannerProbe {
  public static void main(String[] a) {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.x INTEGER");
    db.command("sql", "CREATE PROPERTY D.s STRING");
    db.command("sql", "CREATE PROPERTY D.grp INTEGER");
    final Random rnd = new Random(11);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("D").set("id", (long) i).set("x", rnd.nextInt(10_000_000)).set("s", String.format("%08x", rnd.nextInt()))
          .set("grp", rnd.nextInt(100)).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON D (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON D (s) NOTUNIQUE");
    final int present;
    try (ResultSet rs = db.query("sql", "SELECT x FROM D LIMIT 1")) {
      present = rs.next().getProperty("x");
    }

    final Object[][] qs = {
        { "sql", "baseline: count over an unindexed column", "SELECT count(*) AS n FROM D WHERE grp = 5" },
        { "sql", "count(*) of the type", "SELECT count(*) AS n FROM D" },
        { "sql", "ORDER BY x LIMIT 10", "SELECT id, x FROM D ORDER BY x LIMIT 10" },
        { "sql", "ORDER BY x DESC LIMIT 10", "SELECT id, x FROM D ORDER BY x DESC LIMIT 10" },
        { "sql", "min(x)", "SELECT min(x) AS v FROM D" },
        { "sql", "max(x)", "SELECT max(x) AS v FROM D" },
        { "sql", "count WHERE x = ?", "SELECT count(*) AS n FROM D WHERE x = " + present },
        { "sql", "count WHERE x BETWEEN (1,000 wide)", "SELECT count(*) AS n FROM D WHERE x BETWEEN 5000000 AND 5001000" },
        { "sql", "count WHERE x >= half", "SELECT count(*) AS n FROM D WHERE x >= 5000000" },
        { "sql", "WHERE x > v ORDER BY x LIMIT 10", "SELECT id, x FROM D WHERE x > 5000000 ORDER BY x LIMIT 10" },
        { "sql", "WHERE grp = 5 ORDER BY x LIMIT 10", "SELECT id, x FROM D WHERE grp = 5 ORDER BY x LIMIT 10" },
        { "sql", "ORDER BY x SKIP 100000 LIMIT 10", "SELECT id, x FROM D ORDER BY x SKIP 100000 LIMIT 10" },
        { "sql", "s LIKE 'abc%'", "SELECT id FROM D WHERE s LIKE 'abc%'" },
        { "sql", "s >= 'abc' AND s < 'abd'", "SELECT id FROM D WHERE s >= 'abc' AND s < 'abd'" },
        { "opencypher", "cypher ORDER BY d.x LIMIT 10", "MATCH (d:D) RETURN d.id AS id, d.x AS x ORDER BY d.x LIMIT 10" },
        { "opencypher", "cypher min(d.x)", "MATCH (d:D) RETURN min(d.x) AS v" },
        { "opencypher", "cypher count WHERE d.x = ?", "MATCH (d:D) WHERE d.x = " + present + " RETURN count(*) AS n" },
        { "opencypher", "cypher STARTS WITH 'abc'", "MATCH (d:D) WHERE d.s STARTS WITH 'abc' RETURN d.id AS id" },
        { "opencypher", "cypher x > v ORDER BY LIMIT 10", "MATCH (d:D) WHERE d.x > 5000000 RETURN d.id AS id, d.x AS x ORDER BY d.x LIMIT 10" },
    };
    for (Object[] q : qs) {
      final String lang = (String) q[0], label = (String) q[1], text = (String) q[2];
      final double[] ms = new double[7];
      String answer = "";
      try {
        for (int it = -2; it < 7; it++) {
          final long t0 = System.nanoTime();
          long rows = 0;
          Object first = null;
          try (ResultSet rs = db.query(lang, text)) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              if (rows++ == 0)
                first = r.getPropertyNames().size() == 1 ? r.getProperty(r.getPropertyNames().iterator().next()) : r.toMap();
            }
          }
          if (it >= 0)
            ms[it] = (System.nanoTime() - t0) / 1e6;
          answer = rows == 1 ? String.valueOf(first) : rows + " rows";
        }
      } catch (Exception e) {
        answer = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
      }
      final double[] s = ms.clone();
      Arrays.sort(s);
      System.out.printf("%nRESULT %-36s p50 %9.2f ms  -> %-14s | %s%n", label, s[3], answer.length() > 14 ? answer.substring(0, 14) : answer,
          plan(db, lang, text));
    }
    db.close();
  }

  static String plan(Database db, String lang, String text) {
    try (ResultSet rs = db.query(lang, "EXPLAIN " + text)) {
      final Result r = rs.next();
      Object p = r.getProperty("executionPlanAsString");
      if (p == null)
        p = r.getProperty("executionPlan");
      final StringBuilder b = new StringBuilder();
      int k = 0;
      for (String line : String.valueOf(p).split("\n")) {
        final String t = line.trim();
        if (t.startsWith("+ ") || t.startsWith("FETCH") || t.contains("INDEX") || t.contains("ORDER") || t.contains("Scan")
            || t.contains("Seek") || t.contains("Sort") || t.contains("Limit")) {
          b.append(t.startsWith("+ ") ? t.substring(2) : t).append(" / ");
          if (++k == 4)
            break;
        }
      }
      return b.toString().replaceAll("\\s+", " ");
    } catch (Exception e) {
      return "no plan: " + e.getClass().getSimpleName();
    }
  }
}
