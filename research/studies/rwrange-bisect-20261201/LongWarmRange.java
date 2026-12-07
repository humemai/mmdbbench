import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Does the slowdown of the index-answered range statements survive a long warm-up? The statements of MinMaxSqlWarm.java
 * (../rwbisect-1527488fb5-20261201) that are slower on main with a range predicate, and the same without the predicate, in that
 * program's order, with its schema and data. Each statement runs warm + measured times in turn; two p50 are printed per statement:
 * "early" over executions 1,000 to 1,999 (the window of the confirmed figures, but after fewer other statements) and "warm" over the
 * measured executions that follow the warm-up. The last answer is checked against the same query on a + 0 (no index).
 *
 *   java LongWarmRange <dbDir> <n> <warm, at least 2000> <measured>
 */
public class LongWarmRange {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    final int warm = Integer.parseInt(args[2]);
    final int measured = Integer.parseInt(args[3]);
    if (warm < 2000 || measured < 1)
      throw new IllegalArgumentException("warm must be at least 2000 and measured at least 1");
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", warm-up executions " + warm + ", measured " + measured);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (String ddl : new String[] { "CREATE VERTEX TYPE V", "CREATE PROPERTY V.a LONG (mandatory true, notnull true)", "CREATE PROPERTY V.b LONG",
        "CREATE INDEX ON V (a) NOTUNIQUE" })
      db.command("sql", ddl);
    final Random rnd = new Random(31);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("a", (long) rnd.nextInt(1_000_000), "b", (long) rnd.nextInt(1000)).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] qs = { // label, lang, query, check query (no index)
        { "min(a)", "sql", "SELECT min(a) AS c FROM V", "SELECT min(a + 0) AS c FROM V" },
        { "max(a)", "sql", "SELECT max(a) AS c FROM V", "SELECT max(a + 0) AS c FROM V" },
        { "min(a) WHERE a > 500000", "sql", "SELECT min(a) AS c FROM V WHERE a > 500000", "SELECT min(a + 0) AS c FROM V WHERE a + 0 > 500000" },
        { "max(a) WHERE a < 500000", "sql", "SELECT max(a) AS c FROM V WHERE a < 500000", "SELECT max(a + 0) AS c FROM V WHERE a + 0 < 500000" },
        { "Cypher min(a) WHERE a > 500000", "opencypher", "MATCH (v:V) WHERE v.a > 500000 RETURN min(v.a) AS c",
          "MATCH (v:V) WHERE v.a + 0 > 500000 RETURN min(v.a + 0) AS c" },
        { "Cypher max(a) WHERE a < 500000", "opencypher", "MATCH (v:V) WHERE v.a < 500000 RETURN max(v.a) AS c",
          "MATCH (v:V) WHERE v.a + 0 < 500000 RETURN max(v.a + 0) AS c" },
        { "SQL ORDER BY a LIMIT 1 WHERE a > 500000", "sql", "SELECT a AS c FROM V WHERE a > 500000 ORDER BY a LIMIT 1",
          "SELECT min(a + 0) AS c FROM V WHERE a + 0 > 500000" },
        { "SQL a ORDER BY a LIMIT 1 WHERE a > 500000", "sql", "SELECT a FROM V WHERE a > 500000 ORDER BY a ASC LIMIT 1",
          "SELECT min(a + 0) AS c FROM V WHERE a + 0 > 500000" },
        { "Cypher min(a)", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c", "MATCH (v:V) RETURN min(v.a + 0) AS c" },
        { "Cypher max(a)", "opencypher", "MATCH (v:V) RETURN max(v.a) AS c", "MATCH (v:V) RETURN max(v.a + 0) AS c" } };
    for (String[] q : qs) {
      String plan;
      try (ResultSet rs = db.query(q[1], "EXPLAIN " + q[2])) {
        final Result r = rs.next();
        final Object po = r.getProperty("executionPlanAsString") != null ? r.getProperty("executionPlanAsString") : r.toJSON().toString();
        plan = po.toString().toUpperCase().contains("INDEX") ? "index" : "SCAN";
      }
      final int e = warm + measured;
      final double[] ms = new double[e];
      String v = null;
      for (int i = 0; i < e; i++) {
        final long t0 = System.nanoTime();
        v = one(db, q[1], q[2]);
        ms[i] = (System.nanoTime() - t0) / 1e6;
      }
      final String check = one(db, q[1], q[3]);
      System.out.printf("%nRESULT %-40s %-6s early p50 %10.5f ms%n", q[0], plan, p50(ms, 1000, 2000));
      System.out.printf("%nRESULT %-40s %-6s warm p50 %10.5f ms  %-8s check %-8s %s%n", q[0], plan, p50(ms, warm, e), v, check, v.equals(check) ? "ok" : "WRONG");
    }
    db.close();
  }

  static double p50(double[] ms, int from, int to) {
    final double[] w = Arrays.copyOfRange(ms, from, to);
    Arrays.sort(w);
    return w[w.length / 2];
  }

  static String one(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      final Result r = rs.next();
      final Object o = r.hasProperty("c") ? r.getProperty("c") : r.getProperty("a");
      return o == null ? "null" : String.valueOf(((Number) o).longValue());
    }
  }
}
