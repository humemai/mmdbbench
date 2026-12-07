import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * CypherOrDesc's type E again, with x declared MANDATORY as well as NOTNULL (after #8701: NOTNULL alone lets a record
 * leave the property out, and such a record is not in the index either). 1M vertices, x uniform in [0, 10,000,000),
 * NOTUNIQUE index. ORDER BY x LIMIT 10 both ways, in Cypher and SQL, answers checked.
 *
 *   java MandatoryDesc <dbDir> <n>
 */
public class MandatoryDesc {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE M");
    db.command("sql", "CREATE PROPERTY M.x INTEGER (mandatory true, notnull true)");
    final Random rnd = new Random(7);
    final int[] xs = new int[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      xs[i] = rnd.nextInt(10_000_000);
      db.newVertex("M").set("x", xs[i]).save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON M (x) NOTUNIQUE");
    Arrays.sort(xs);
    final List<Integer> asc = new ArrayList<>(), desc = new ArrayList<>();
    for (int k = 0; k < 10; k++) {
      asc.add(xs[k]);
      desc.add(xs[n - 1 - k]);
    }
    final String[][] qs = {
        { "opencypher", "MATCH (m:M) RETURN m.x AS x ORDER BY m.x LIMIT 10", asc.toString() },
        { "opencypher", "MATCH (m:M) RETURN m.x AS x ORDER BY m.x DESC LIMIT 10", desc.toString() },
        { "sql", "SELECT x FROM M ORDER BY x LIMIT 10", asc.toString() },
        { "sql", "SELECT x FROM M ORDER BY x DESC LIMIT 10", desc.toString() } };
    for (String[] q : qs) {
      final double[] ms = new double[7];
      String got = "";
      for (int it = -2; it < 7; it++) {
        final long t0 = System.nanoTime();
        final List<Object> rows = new ArrayList<>();
        try (ResultSet rs = db.query(q[0], q[1])) {
          while (rs.hasNext())
            rows.add(rs.next().getProperty("x"));
        }
        if (it >= 0)
          ms[it] = (System.nanoTime() - t0) / 1e6;
        got = rows.toString();
      }
      Arrays.sort(ms);
      String plan;
      try (ResultSet rs = db.query(q[0], "EXPLAIN " + q[1])) {
        final Result r = rs.next();
        Object p = r.getProperty("executionPlanAsString");
        plan = String.valueOf(p == null ? r.getProperty("executionPlan") : p).lines().map(String::trim).filter(l -> l.contains("Scan") || l.contains("FETCH")).findFirst().orElse("");
      }
      System.out.printf("%nRESULT %-58s p50 %8.2f ms  %s | %s%n", q[1], ms[3], got.equals(q[2]) ? "answer ok" : "WRONG " + got, plan);
    }
    db.close();
  }
}
