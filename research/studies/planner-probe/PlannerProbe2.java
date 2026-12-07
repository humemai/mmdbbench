import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.function.*;

/**
 * Second planner sweep: OR, IN, composite-index prefixes, and the Cypher forms of the same, each checked against a
 * count computed in Java from the generated values. N vertices of type D:
 *   id  LONG, UNIQUE index
 *   x   INTEGER, uniform in [0, 10,000,000), NOTUNIQUE index
 *   s   STRING, 8 random hex characters, NOTUNIQUE index
 *   a,b INTEGER, a in [0, 1,000), b in [0, 1,000,000), one NOTUNIQUE index on (a, b)
 *   grp INTEGER in [0, 100), no index
 * Each query: 2 warm-up + 7 timed runs, p50, the answer (checked where a count is known), and the plan's first lines.
 *
 *   java PlannerProbe2 <dbDir> <n>
 */
public class PlannerProbe2 {
  public static void main(String[] args) {
    final String dir = args[0];
    final int n = Integer.parseInt(args[1]);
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
    db.command("sql", "CREATE PROPERTY D.a INTEGER");
    db.command("sql", "CREATE PROPERTY D.b INTEGER");
    db.command("sql", "CREATE PROPERTY D.grp INTEGER");
    final Random rnd = new Random(11);
    final int[] x = new int[n], a = new int[n], b = new int[n], grp = new int[n];
    final String[] s = new String[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      x[i] = rnd.nextInt(10_000_000);
      s[i] = String.format("%08x", rnd.nextInt());
      a[i] = rnd.nextInt(1_000);
      b[i] = rnd.nextInt(1_000_000);
      grp[i] = rnd.nextInt(100);
      db.newVertex("D").set("id", (long) i).set("x", x[i]).set("s", s[i]).set("a", a[i]).set("b", b[i]).set("grp", grp[i]).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
    db.command("sql", "CREATE INDEX ON D (x) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON D (s) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON D (a, b) NOTUNIQUE");

    final int v1 = x[17], v2 = x[4242];
    final String s1 = s[99];
    final int[] ten = new int[10];
    for (int k = 0; k < 10; k++)
      ten[k] = x[k * 1_000 + 3];
    final String tenList = Arrays.toString(ten);
    final IntPredicate inTen = v -> Arrays.stream(ten).anyMatch(t -> t == v);
    final Function<IntPredicate, Long> cnt = p -> (long) (int) java.util.stream.IntStream.range(0, n).filter(p).count();

    final Object[][] qs = {
        { "sql", "baseline: count grp = 5 (no index)", "SELECT count(*) AS n FROM D WHERE grp = 5", cnt.apply(i -> grp[i] == 5) },
        { "sql", "count id = ? (unique)", "SELECT count(*) AS n FROM D WHERE id = 12345", 1L },
        { "sql", "count x = v1 OR x = v2", "SELECT count(*) AS n FROM D WHERE x = " + v1 + " OR x = " + v2,
            cnt.apply(i -> x[i] == v1 || x[i] == v2) },
        { "sql", "count x = v1 OR s = s1 (two indexes)", "SELECT count(*) AS n FROM D WHERE x = " + v1 + " OR s = '" + s1 + "'",
            cnt.apply(i -> x[i] == v1 || s[i].equals(s1)) },
        { "sql", "count x IN [10 values]", "SELECT count(*) AS n FROM D WHERE x IN " + tenList, cnt.apply(i -> inTen.test(x[i])) },
        { "sql", "count x < 1000 OR x > 9999000", "SELECT count(*) AS n FROM D WHERE x < 1000 OR x > 9999000",
            cnt.apply(i -> x[i] < 1000 || x[i] > 9_999_000) },
        { "sql", "count x = v1 AND grp = 5", "SELECT count(*) AS n FROM D WHERE x = " + v1 + " AND grp = " + grp[17],
            cnt.apply(i -> x[i] == v1 && grp[i] == grp[17]) },
        { "sql", "count a = 7 (composite prefix)", "SELECT count(*) AS n FROM D WHERE a = 7", cnt.apply(i -> a[i] == 7) },
        { "sql", "count a = 7 AND b > 500000", "SELECT count(*) AS n FROM D WHERE a = 7 AND b > 500000",
            cnt.apply(i -> a[i] == 7 && b[i] > 500_000) },
        { "sql", "count a = 7 AND b = v", "SELECT count(*) AS n FROM D WHERE a = " + a[5] + " AND b = " + b[5],
            cnt.apply(i -> a[i] == a[5] && b[i] == b[5]) },
        { "sql", "count a IN [7, 8] AND b < 1000", "SELECT count(*) AS n FROM D WHERE a IN [7, 8] AND b < 1000",
            cnt.apply(i -> (a[i] == 7 || a[i] == 8) && b[i] < 1000) },
        { "sql", "a = 7 ORDER BY b LIMIT 10", "SELECT id, b FROM D WHERE a = 7 ORDER BY b LIMIT 10", null },
        { "sql", "a = 7 ORDER BY b DESC LIMIT 10", "SELECT id, b FROM D WHERE a = 7 ORDER BY b DESC LIMIT 10", null },
        { "sql", "count a = 7 OR a = 8 (composite)", "SELECT count(*) AS n FROM D WHERE a = 7 OR a = 8",
            cnt.apply(i -> a[i] == 7 || a[i] == 8) },
        { "opencypher", "cypher count(d) of the label", "MATCH (d:D) RETURN count(d) AS n", (long) n },
        { "opencypher", "cypher count(*) of the label", "MATCH (d:D) RETURN count(*) AS n", (long) n },
        { "opencypher", "cypher max(d.x)", "MATCH (d:D) RETURN max(d.x) AS v", null },
        { "opencypher", "cypher ORDER BY d.x DESC LIMIT 10", "MATCH (d:D) RETURN d.id AS id ORDER BY d.x DESC LIMIT 10", null },
        { "opencypher", "cypher count d.id = ? (unique)", "MATCH (d:D {id: 12345}) RETURN count(*) AS n", 1L },
        { "opencypher", "cypher count x = v1 OR x = v2", "MATCH (d:D) WHERE d.x = " + v1 + " OR d.x = " + v2 + " RETURN count(*) AS n",
            cnt.apply(i -> x[i] == v1 || x[i] == v2) },
        { "opencypher", "cypher count x = v1 OR s = s1", "MATCH (d:D) WHERE d.x = " + v1 + " OR d.s = '" + s1 + "' RETURN count(*) AS n",
            cnt.apply(i -> x[i] == v1 || s[i].equals(s1)) },
        { "opencypher", "cypher count x IN [10 values]", "MATCH (d:D) WHERE d.x IN " + tenList + " RETURN count(*) AS n",
            cnt.apply(i -> inTen.test(x[i])) },
        { "opencypher", "cypher count x in [5M, 5M+1000)", "MATCH (d:D) WHERE d.x >= 5000000 AND d.x < 5001000 RETURN count(*) AS n",
            cnt.apply(i -> x[i] >= 5_000_000 && x[i] < 5_001_000) },
        { "opencypher", "cypher count a = 7 (composite prefix)", "MATCH (d:D) WHERE d.a = 7 RETURN count(*) AS n", cnt.apply(i -> a[i] == 7) },
        { "opencypher", "cypher count a = 7 AND b > 500000", "MATCH (d:D) WHERE d.a = 7 AND d.b > 500000 RETURN count(*) AS n",
            cnt.apply(i -> a[i] == 7 && b[i] > 500_000) },
        { "opencypher", "cypher count {a: v, b: v}", "MATCH (d:D {a: " + a[5] + ", b: " + b[5] + "}) RETURN count(*) AS n",
            cnt.apply(i -> a[i] == a[5] && b[i] == b[5]) },
        { "opencypher", "cypher {a: 7} ORDER BY d.b LIMIT 10", "MATCH (d:D {a: 7}) RETURN d.id AS id, d.b AS b ORDER BY d.b LIMIT 10", null },
    };
    for (Object[] q : qs) {
      final String lang = (String) q[0], label = (String) q[1], text = (String) q[2];
      final Long expected = (Long) q[3];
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
          if (expected != null && !(rows == 1 && first instanceof Number && ((Number) first).longValue() == expected))
            answer = "WRONG " + answer + " (expected " + expected + ")";
        }
      } catch (Exception e) {
        answer = "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
      }
      final double[] sorted = ms.clone();
      Arrays.sort(sorted);
      System.out.printf("%nRESULT %-38s p50 %9.2f ms  -> %-14s | %s%n", label, sorted[3], answer.length() > 40 ? answer.substring(0, 40) : answer,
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
      final StringBuilder sb = new StringBuilder();
      int k = 0;
      for (String line : String.valueOf(p).split("\n")) {
        final String t = line.trim();
        if (t.startsWith("+ ") || t.startsWith("FETCH") || t.contains("INDEX") || t.contains("ORDER") || t.contains("Scan")
            || t.contains("Seek") || t.contains("Sort") || t.contains("Limit") || t.contains("Union") || t.contains("UNION")) {
          sb.append(t.startsWith("+ ") ? t.substring(2) : t).append(" / ");
          if (++k == 5)
            break;
        }
      }
      return sb.toString().replaceAll("\\s+", " ");
    } catch (Exception e) {
      return "no plan: " + e.getClass().getSimpleName();
    }
  }
}
