import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.lang.management.ManagementFactory;
import java.util.*;

/**
 * Whole-type aggregates, SQL against openCypher, outside a transaction. N vertices of type V in BUCKETS buckets,
 * grp uniform in [0, 100), x uniform in [0, 1). Each query: WARM untimed runs, then RUNS timed; prints the p50 wall
 * time, the process CPU time over wall time during the timed runs (about 1 = one core), and the answer's checksum
 * so SQL and Cypher can be compared.
 *
 *   java [-Dset=distinct] AggParallel <dbDir> <n> <buckets>   (-Dset=distinct: SQL DISTINCT against GROUP BY over the same column; -Dset=topk: ORDER BY ... LIMIT with no index)
 */
public class AggParallel {
  static final int WARM = Integer.getInteger("warm", 5), RUNS = Integer.getInteger("runs", 9);

  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), buckets = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", cpus " + Runtime.getRuntime().availableProcessors() + ", n=" + n + ", buckets " + buckets);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS " + buckets);
    db.command("sql", "CREATE PROPERTY V.grp INTEGER");
    db.command("sql", "CREATE PROPERTY V.x DOUBLE");
    final Random rnd = new Random(11);
    db.begin();
    for (int i = 0; i < n; i++) {
      db.newVertex("V").set("grp", rnd.nextInt(100), "x", rnd.nextDouble()).save();
      if ((i + 1) % 50_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final String[][] qs = {
        { "count(*) all", "sql", "SELECT count(*) AS c FROM V", "MATCH (n:V) RETURN count(*) AS c" },
        { "count(*) WHERE x > 0.5", "sql", "SELECT count(*) AS c FROM V WHERE x > 0.5", "MATCH (n:V) WHERE n.x > 0.5 RETURN count(*) AS c" },
        { "sum(x)", "sql", "SELECT sum(x) AS c FROM V", "MATCH (n:V) RETURN sum(n.x) AS c" },
        { "GROUP BY grp: count, sum", "sql", "SELECT grp, count(*) AS c, sum(x) AS s FROM V GROUP BY grp", "MATCH (n:V) RETURN n.grp AS grp, count(*) AS c, sum(n.x) AS s" },
        { "GROUP BY grp WHERE x > 0.5", "sql", "SELECT grp, count(*) AS c FROM V WHERE x > 0.5 GROUP BY grp", "MATCH (n:V) WHERE n.x > 0.5 RETURN n.grp AS grp, count(*) AS c" },
        { "max(x)", "sql", "SELECT max(x) AS c FROM V", "MATCH (n:V) RETURN max(n.x) AS c" },
        { "distinct grp, counted", "sql", "SELECT count(*) AS c FROM (SELECT DISTINCT grp FROM V)", "MATCH (n:V) RETURN count(DISTINCT n.grp) AS c" } };
    final String[][] distinct = {
        { "DISTINCT grp", "sql", "SELECT DISTINCT grp FROM V", "MATCH (n:V) RETURN DISTINCT n.grp AS grp" },
        { "GROUP BY grp (same set)", "sql", "SELECT grp FROM V GROUP BY grp", "MATCH (n:V) RETURN n.grp AS grp, count(*) AS c" },
        { "DISTINCT grp WHERE x > 0.5", "sql", "SELECT DISTINCT grp FROM V WHERE x > 0.5", "MATCH (n:V) WHERE n.x > 0.5 RETURN DISTINCT n.grp AS grp" },
        { "GROUP BY grp WHERE x > 0.5", "sql", "SELECT grp FROM V WHERE x > 0.5 GROUP BY grp", "MATCH (n:V) WHERE n.x > 0.5 RETURN n.grp AS grp, count(*) AS c" },
        { "count of DISTINCT, subquery", "sql", "SELECT count(*) AS c FROM (SELECT DISTINCT grp FROM V)", "MATCH (n:V) RETURN count(DISTINCT n.grp) AS c" } };
    final String[][] topk = {
        { "top 10 by x", "sql", "SELECT x FROM V ORDER BY x DESC LIMIT 10", "MATCH (n:V) RETURN n.x AS x ORDER BY x DESC LIMIT 10" },
        { "top 10 by x WHERE grp < 50", "sql", "SELECT x FROM V WHERE grp < 50 ORDER BY x DESC LIMIT 10",
          "MATCH (n:V) WHERE n.grp < 50 RETURN n.x AS x ORDER BY x DESC LIMIT 10" },
        { "rows 1000-1009 by x", "sql", "SELECT x FROM V ORDER BY x DESC SKIP 1000 LIMIT 10", "MATCH (n:V) RETURN n.x AS x ORDER BY x DESC SKIP 1000 LIMIT 10" },
        { "top 10 groups by sum", "sql", "SELECT grp, sum(x) AS s FROM V GROUP BY grp ORDER BY s DESC LIMIT 10",
          "MATCH (n:V) RETURN n.grp AS grp, sum(n.x) AS s ORDER BY s DESC LIMIT 10" } };
    final String set = System.getProperty("set", "");
    for (String[] q : set.equals("distinct") ? distinct : set.equals("topk") ? topk : qs) {
      final String s = run(db, "sql", q[2]), c = run(db, "opencypher", q[3]);
      System.out.printf("%nRESULT %-28s SQL %s | Cypher %s%n", q[0], s, c);
    }
    db.close();
  }

  static String run(Database db, String lang, String q) {
    final var mx = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
    double sum = 0;
    for (int i = 0; i < WARM; i++)
      sum = exec(db, lang, q);
    final double[] ms = new double[RUNS];
    final long cpu0 = mx.getProcessCpuTime(), w0 = System.nanoTime();
    for (int i = 0; i < RUNS; i++) {
      final long t0 = System.nanoTime();
      sum = exec(db, lang, q);
      ms[i] = (System.nanoTime() - t0) / 1e6;
    }
    final double cores = (mx.getProcessCpuTime() - cpu0) / (double) (System.nanoTime() - w0);
    Arrays.sort(ms);
    return String.format("%8.1f ms %4.1f cores sum %.9f", ms[RUNS / 2], cores, sum);
  }

  /** A checksum of the answer: every numeric value of every row, summed. */
  static double exec(Database db, String lang, String q) {
    double s = 0;
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (String p : r.getPropertyNames())
          if (r.getProperty(p) instanceof Number num)
            s += num.doubleValue();
      }
    }
    return s;
  }
}
