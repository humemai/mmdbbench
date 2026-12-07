import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * TPC-H Q1 and a substring GROUP BY over synthetic line items, to size the per-row cost of evaluating an expression on a scanned record.
 *   java PerRowStringWork <dbDir> <rows> <warm> <runs>        (add -Darcadedb.queryLiteralParameterization=false for the control)
 * Prints the median of <runs> for each query after <warm> untimed runs, and a checksum of the answer.
 */
public class PerRowStringWork {
  static final String Q1 = "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_base, "
      + "sum(l_extendedprice * (1 - l_discount)) AS sum_disc, sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS sum_charge, "
      + "avg(l_quantity) AS avg_qty, avg(l_extendedprice) AS avg_price, avg(l_discount) AS avg_disc, count(*) AS n "
      + "FROM LineItem WHERE l_shipdate <= '1998-09-02' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus";
  static final String BY_MONTH = "SELECT l_shipdate.substring(0, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, count(*) AS n "
      + "FROM LineItem GROUP BY m ORDER BY m";

  public static void main(String[] a) throws Exception {
    final int rows = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), runs = Integer.parseInt(a[3]);
    System.out.println("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors() + " literalParameterization="
        + com.arcadedb.GlobalConfiguration.QUERY_LITERAL_PARAMETERIZATION.getValueAsBoolean());
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      final int writers = Math.max(2, db.async().getParallelLevel());
      db.command("sql", "CREATE DOCUMENT TYPE LineItem BUCKETS " + writers);
      for (String[] c : new String[][] { { "l_orderkey", "LONG" }, { "l_partkey", "LONG" }, { "l_quantity", "DOUBLE" }, { "l_extendedprice", "DOUBLE" },
          { "l_discount", "DOUBLE" }, { "l_returnflag", "STRING" }, { "l_linestatus", "STRING" }, { "l_shipdate", "STRING" }, { "l_shipmode", "STRING" },
          { "l_tax", "DOUBLE" } })
        db.command("sql", "CREATE PROPERTY LineItem." + c[0] + " " + c[1]);
      final String[] flags = { "A", "N", "R" }, status = { "O", "F" }, modes = { "AIR", "MAIL", "RAIL", "SHIP", "TRUCK", "REG AIR", "FOB" };
      final SplittableRandom rnd = new SplittableRandom(42);
      db.async().setParallelLevel(writers);
      for (int i = 0; i < rows; i++) {
        final MutableDocument d = db.newDocument("LineItem");
        d.set("l_orderkey", (long) (i / 4 + 1)).set("l_partkey", (long) rnd.nextInt(200_000)).set("l_quantity", (double) (1 + rnd.nextInt(50)))
            .set("l_extendedprice", 900.0 + rnd.nextInt(100_000) / 100.0).set("l_discount", rnd.nextInt(11) / 100.0)
            .set("l_returnflag", flags[rnd.nextInt(3)]).set("l_linestatus", status[rnd.nextInt(2)])
            .set("l_shipdate", "199" + (2 + rnd.nextInt(7)) + "-0" + (1 + rnd.nextInt(9)) + "-1" + rnd.nextInt(9))
            .set("l_shipmode", modes[rnd.nextInt(7)]).set("l_tax", rnd.nextInt(9) / 100.0);
        db.async().createRecord(d, null);
      }
      db.async().waitCompletion();
      System.out.println("RESULT rows " + db.countType("LineItem", false) + " buckets " + writers);
      for (String[] q : new String[][] { { "q1", Q1 }, { "by_month", BY_MONTH }, { "count_where", "SELECT count(*) AS n FROM LineItem WHERE l_quantity > 0" }, { "count_all", "SELECT count(*) AS n FROM LineItem" } }) {
        double sum = 0;
        for (int i = 0; i < warm; i++)
          sum = run(db, q[1]);
        final double[] ms = new double[runs];
        for (int i = 0; i < runs; i++) {
          final long t = System.nanoTime();
          sum = run(db, q[1]);
          ms[i] = (System.nanoTime() - t) / 1e6;
        }
        Arrays.sort(ms);
        System.out.printf("RESULT %s median_ms %.1f ns_per_row %.1f checksum %.6e%n", q[0], ms[runs / 2], ms[runs / 2] * 1e6 / rows, sum);
      }
    }
  }

  static double run(Database db, String q) {
    double s = 0;
    try (ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (String p : r.getPropertyNames())
          if (r.getProperty(p) instanceof Number n)
            s += n.doubleValue();
      }
    }
    return s;
  }
}
