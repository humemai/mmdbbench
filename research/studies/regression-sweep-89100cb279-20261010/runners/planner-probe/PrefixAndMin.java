import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Three questions an index answers, asked two ways each: the way a user writes them, and a rewrite that the planner
 * serves from the same index. N vertices of type D, x INTEGER uniform in [0, 10,000,000) and s an 8-character hex
 * string, each with a NOTUNIQUE index. p50 of 7 runs after 2 warm-ups, the answer, and the plan's first operators.
 *
 *   java PrefixAndMin <dbDir> <n>
 */
public class PrefixAndMin {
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
    db.command("sql", "CREATE PROPERTY D.x INTEGER");
    db.command("sql", "CREATE PROPERTY D.s STRING");
    final Random rnd = new Random(11);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("D").set("x", rnd.nextInt(10_000_000)).set("s", String.format("%08x", rnd.nextInt())).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON D (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON D (s) NOTUNIQUE");

    final String[][] qs = {
        { "sql", "SELECT count(*) AS n FROM D WHERE s LIKE 'abc%'" },
        { "sql", "SELECT count(*) AS n FROM D WHERE s >= 'abc' AND s < 'abd'" },
        { "opencypher", "MATCH (d:D) WHERE d.s STARTS WITH 'abc' RETURN count(*) AS n" },
        { "opencypher", "MATCH (d:D) WHERE d.s >= 'abc' AND d.s < 'abd' RETURN count(*) AS n" },
        { "sql", "SELECT min(x) AS v FROM D" },
        { "opencypher", "MATCH (d:D) RETURN min(d.x) AS v" },
        { "opencypher", "MATCH (d:D) RETURN max(d.x) AS v" },
        { "opencypher", "MATCH (d:D) RETURN d.x AS v ORDER BY d.x LIMIT 1" },
    };
    for (String[] q : qs) {
      final double[] ms = new double[7];
      Object v = null;
      for (int it = -2; it < 7; it++) {
        final long t0 = System.nanoTime();
        try (ResultSet rs = db.query(q[0], q[1])) {
          final Result r = rs.next();
          v = r.getProperty(r.getPropertyNames().iterator().next());
        }
        if (it >= 0)
          ms[it] = (System.nanoTime() - t0) / 1e6;
      }
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-10s %-72s p50 %8.2f ms  -> %-8s | %s%n", q[0], q[1], ms[3], v, plan(db, q[0], q[1]));
    }
    db.close();
  }

  static String plan(Database db, String lang, String text) {
    try (ResultSet rs = db.query(lang, "EXPLAIN " + text)) {
      final Object plan = rs.next().getProperty("executionPlanAsString");
      final String p = String.valueOf(plan);
      for (String line : p.split("\n")) {
        final String t = line.trim();
        if (t.startsWith("+ FETCH") || t.startsWith("+ MIN") || t.startsWith("+ MAX") || t.startsWith("+ CALCULATE") || t.contains("Scan")
            || t.contains("Seek"))
          return (t.startsWith("+ ") ? t.substring(2) : t).replaceAll("\\s+", " ");
      }
      return "?";
    } catch (Exception e) {
      return "no plan: " + e.getClass().getSimpleName();
    }
  }
}
