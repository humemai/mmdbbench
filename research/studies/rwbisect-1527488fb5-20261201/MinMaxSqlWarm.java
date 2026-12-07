import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Index-answerable aggregates, SQL against openCypher. V(a LONG MANDATORY NOTNULL, NOTUNIQUE index; b LONG, no index),
 * N vertices. Each query: plan (index or scan), p50 of 15 after 5, answer; the same with a + 0 (no index) as the check.
 *
 *   java MinMaxSqlWarm <dbDir> <n> [executions=20]
 *
 * rwbisect-1527488fb5-20261201 copy of ../minmax-sql/MinMaxSql.java, changed only in the execution count: 20 executions give the sweep's figure
 * (p50 of executions 5 to 19); E executions give the p50 of executions E/2 to E-1. The BETWEEN walk and the index API take min(E, 200) (time).
 */
public class MinMaxSqlWarm {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    final int execs = args.length > 2 ? Integer.parseInt(args[2]) : 20;
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n);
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
        { "count(*) WHERE a = 777", "sql", "SELECT count(*) AS c FROM V WHERE a = 777", "SELECT count(*) AS c FROM V WHERE a + 0 = 777" },
        { "count(*) WHERE a < 1000", "sql", "SELECT count(*) AS c FROM V WHERE a < 1000", "SELECT count(*) AS c FROM V WHERE a + 0 < 1000" },
        { "count(*) WHERE a BETWEEN 1000 AND 50000", "sql", "SELECT count(*) AS c FROM V WHERE a BETWEEN 1000 AND 50000",
          "SELECT count(*) AS c FROM V WHERE a + 0 >= 1000 AND a + 0 <= 50000" },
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
        { "Cypher ORDER BY LIMIT 1 WHERE a > 500000", "opencypher", "MATCH (v:V) WHERE v.a > 500000 RETURN v.a AS c ORDER BY v.a ASC LIMIT 1",
          "MATCH (v:V) WHERE v.a + 0 > 500000 RETURN min(v.a + 0) AS c" },
        { "Cypher min(a)", "opencypher", "MATCH (v:V) RETURN min(v.a) AS c", "MATCH (v:V) RETURN min(v.a + 0) AS c" },
        { "Cypher max(a)", "opencypher", "MATCH (v:V) RETURN max(v.a) AS c", "MATCH (v:V) RETURN max(v.a + 0) AS c" },
        { "Cypher count WHERE a = 777", "opencypher", "MATCH (v:V) WHERE v.a = 777 RETURN count(*) AS c",
          "MATCH (v:V) WHERE v.a + 0 = 777 RETURN count(*) AS c" },
        { "Cypher count WHERE a < 1000", "opencypher", "MATCH (v:V) WHERE v.a < 1000 RETURN count(*) AS c",
          "MATCH (v:V) WHERE v.a + 0 < 1000 RETURN count(*) AS c" } };
    for (String[] q : qs) {
      String plan;
      try (ResultSet rs = db.query(q[1], "EXPLAIN " + q[2])) {
        final Result r = rs.next();
        final Object po = r.getProperty("executionPlanAsString") != null ? r.getProperty("executionPlanAsString") : r.toJSON().toString();
        plan = po.toString().toUpperCase().contains("INDEX") ? "index" : "SCAN";
        if (Boolean.getBoolean("plans"))
          System.out.println("\nRESULT plan " + q[0] + ": " + po.toString().replace("\n", " | ").replaceAll("\\s+", " "));
      }
      final int e = q[0].contains("BETWEEN") ? Math.min(execs, 200) : execs, w = e == 20 ? 5 : e / 2;
      final double[] ms = new double[e - w];
      String v = null;
      for (int i = 0; i < e; i++) {
        final long t0 = System.nanoTime();
        v = one(db, q[1], q[2]);
        if (i >= w)
          ms[i - w] = (System.nanoTime() - t0) / 1e6;
      }
      Arrays.sort(ms);
      final String check = one(db, q[1], q[3]);
      System.out.printf("%nRESULT %-40s %-6s p50 %9.3f ms  %-8s check %-8s %s%n", q[0], plan, ms[ms.length / 2], v, check, v.equals(check) ? "ok" : "WRONG");
    }
    // The same answers through the index API, without loading a record: entries counted, and the first key past a bound
    final com.arcadedb.index.TypeIndex idx = (com.arcadedb.index.TypeIndex) db.getSchema().getType("V").getIndexesByProperties("a").iterator().next();
    final int ea = Math.min(execs, 200), wa = ea == 20 ? 5 : ea / 2;
    final double[] ms = new double[ea - wa], ms2 = new double[ea - wa];
    long cnt = 0;
    Object first = null;
    for (int i = 0; i < ea; i++) {
      long t0 = System.nanoTime();
      cnt = 0;
      final com.arcadedb.index.IndexCursor c = idx.range(true, new Object[] { 1000L }, true, new Object[] { 50000L }, true);
      while (c.hasNext()) {
        c.next();
        cnt++;
      }
      if (i >= wa)
        ms[i - wa] = (System.nanoTime() - t0) / 1e6;
      t0 = System.nanoTime();
      final com.arcadedb.index.IndexCursor c2 = idx.range(true, new Object[] { 500000L }, false, null, false);
      if (c2.hasNext()) {
        c2.next();
        first = c2.getKeys()[0];
      }
      if (i >= wa)
        ms2[i - wa] = (System.nanoTime() - t0) / 1e6;
    }
    Arrays.sort(ms);
    Arrays.sort(ms2);
    System.out.printf("%nRESULT index API: entries in [1000, 50000] %d in p50 %.3f ms; first key > 500000: %s in p50 %.3f ms%n", cnt, ms[ms.length / 2], first, ms2[ms2.length / 2]);
    db.close();
  }

  static String one(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      final Result r = rs.next();
      final Object o = r.hasProperty("c") ? r.getProperty("c") : r.getProperty("a");
      return o == null ? "null" : String.valueOf(((Number) o).longValue());
    }
  }
}
