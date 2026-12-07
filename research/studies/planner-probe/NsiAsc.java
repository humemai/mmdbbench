import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * SQL ORDER BY x LIMIT 10 on an index created with NULL_STRATEGY INDEX over a property 1% of whose vertices lack it:
 * ascending returns 10 null-keyed rows (SQL sorts nulls first), descending the 10 largest. CypherOrDesc's type I alone,
 * to place a change between builds. 2 warm-ups + 15 timed runs, p50; answers checked.
 *
 *   java NsiAsc <dbDir> <n>
 */
public class NsiAsc {
  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE I");
    db.command("sql", "CREATE PROPERTY I.x INTEGER");
    final Random rnd = new Random(7);
    final List<Integer> xs = new ArrayList<>();
    db.begin();
    for (int i = 0; i < n; i++) {
      final Integer x = rnd.nextInt(100) == 0 ? null : rnd.nextInt(10_000_000);
      final MutableVertex v = db.newVertex("I");
      if (x != null) {
        v.set("x", x);
        xs.add(x);
      }
      v.save();
      if ((i + 1) % 20_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");
    Collections.sort(xs);
    final List<Integer> top = new ArrayList<>();
    for (int k = 0; k < 10; k++)
      top.add(xs.get(xs.size() - 1 - k));
    final String nulls = "[null, null, null, null, null, null, null, null, null, null]";
    final String[][] qs = { { "SELECT x FROM I ORDER BY x LIMIT 10", nulls }, { "SELECT x FROM I ORDER BY x DESC LIMIT 10", top.toString() } };
    for (String[] q : qs) {
      final double[] ms = new double[15];
      String got = "";
      for (int it = -2; it < 15; it++) {
        final long t0 = System.nanoTime();
        final List<Object> rows = new ArrayList<>();
        try (ResultSet rs = db.query("sql", q[0])) {
          while (rs.hasNext())
            rows.add(rs.next().getProperty("x"));
        }
        if (it >= 0)
          ms[it] = (System.nanoTime() - t0) / 1e6;
        got = rows.toString();
      }
      Arrays.sort(ms);
      System.out.printf("%nRESULT %-44s p50 %7.2f ms (min %.2f, max %.2f)  %s%n", q[0], ms[7], ms[0], ms[14],
          got.equals(q[1]) ? "answer ok" : "WRONG " + got);
    }
    db.close();
  }
}
