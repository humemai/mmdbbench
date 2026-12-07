import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.time.LocalDate;
import java.util.Arrays;
import java.util.Random;

/**
 * Does the SQL planner weigh an index against a full scan by how many rows the range returns? TPC-H Q1 reads ~98%
 * of lineitem through `l_shipdate <= '1998-09-02'`, Q6 ~15% through a one-year range. With a NOTUNIQUE index on
 * l_shipdate both plan FETCH FROM INDEX. At a size where the table outgrows the page cache, an index-order fetch of
 * most of the table becomes one random page access per record.
 *
 * Same data, same query text, timed with the index and again after DROP INDEX, answers compared.
 *
 *   java -Darcadedb.maxPageRAM=256 -cp 'lib/*:cls' ShipdateIndexScale <dbPath> <rows> <reps>
 */
public class ShipdateIndexScale {
  static final String Q1 = "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_price, "
      + "avg(l_discount) AS avg_disc, count(*) AS n FROM LineItem WHERE l_shipdate <= '1998-09-02' "
      + "GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus";
  static final String Q6 = "SELECT sum(l_extendedprice * l_discount) AS revenue, count(*) AS n FROM LineItem "
      + "WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01' AND l_discount >= 0.05 AND l_discount <= 0.07 "
      + "AND l_quantity < 24";

  public static void main(final String[] a) {
    final String path = a[0];
    final int rows = Integer.parseInt(a[1]), reps = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE LineItem");
        for (final String p : new String[] { "l_shipdate STRING", "l_returnflag STRING", "l_linestatus STRING",
            "l_quantity DOUBLE", "l_extendedprice DOUBLE", "l_discount DOUBLE", "l_comment STRING" })
          db.command("sql", "CREATE PROPERTY LineItem." + p);
        final Random rnd = new Random(1);
        final LocalDate base = LocalDate.of(1992, 1, 1);
        final String flags = "ARN", status = "OF";
        final long t0 = System.nanoTime();
        for (int b = 0; b < rows; b += 50_000) {
          final int end = Math.min(rows, b + 50_000), count = end - b;
          db.transaction(() -> {
            for (int i = 0; i < count; i++) {
              final MutableDocument d = db.newDocument("LineItem");
              d.set("l_shipdate", base.plusDays(rnd.nextInt(2526)).toString());
              d.set("l_returnflag", String.valueOf(flags.charAt(rnd.nextInt(3))));
              d.set("l_linestatus", String.valueOf(status.charAt(rnd.nextInt(2))));
              d.set("l_quantity", (double) (1 + rnd.nextInt(50)));
              d.set("l_extendedprice", rnd.nextDouble() * 100_000);
              d.set("l_discount", rnd.nextInt(11) / 100.0);
              d.set("l_comment", "c" + Long.toHexString(rnd.nextLong()) + Long.toHexString(rnd.nextLong()));
              d.save();
            }
          });
        }
        System.out.printf("%s, %,d rows loaded in %.1f s, arcadedb.maxPageRAM=%s MB%n",
            db.query("sql", "SELECT version() AS v").next().getProperty("v"), rows, (System.nanoTime() - t0) / 1e9,
            System.getProperty("arcadedb.maxPageRAM", "default"));

        db.command("sql", "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE");
        final String[] withIdx = run(db, "with index   ", reps);
        db.command("sql", "DROP INDEX `LineItem[l_shipdate]`");
        final String[] noIdx = run(db, "without index", reps);
        System.out.println("answers identical: Q1 " + same(withIdx[0], noIdx[0]) + ", Q6 " + same(withIdx[1], noIdx[1]));
        if (!withIdx[0].equals(noIdx[0]))
          System.out.println("Q1 with index   : " + withIdx[0] + "\nQ1 without index: " + noIdx[0]);
      }
      f.open().drop();
    }
  }

  static String[] run(final Database db, final String label, final int reps) {
    final String[] answers = new String[2];
    final String[] qs = { Q1, Q6 };
    for (int k = 0; k < 2; k++) {
      final String plan = firstStep(db, qs[k]);
      answer(db, qs[k]);                                   // warm-up run, not timed
      final double[] t = new double[reps];
      for (int r = 0; r < reps; r++) {
        final long s = System.nanoTime();
        answers[k] = answer(db, qs[k]);
        t[r] = (System.nanoTime() - s) / 1e6;
      }
      Arrays.sort(t);
      System.out.printf("RESULT %s %s median %9.1f ms  [%s]  plan: %s%n", label, k == 0 ? "Q1" : "Q6", t[reps / 2],
          Arrays.stream(t).mapToObj(x -> String.format("%.0f", x)).reduce((x, y) -> x + " " + y).orElse(""), plan);
    }
    return answers;
  }

  /** Counts must match exactly; floating-point sums may differ in the last places, because the two plans visit the
   * records in a different order (index order against bucket order). */
  static boolean same(final String a, final String b) {
    final String[] x = a.split(";"), y = b.split(";");
    if (x.length != y.length)
      return false;
    for (int i = 0; i < x.length; i++) {
      if (x[i].equals(y[i]))
        continue;
      final String[] p = x[i].split("=", 2), q = y[i].split("=", 2);
      if (!p[0].equals(q[0]))
        return false;
      try {
        final double u = Double.parseDouble(p[1]), v = Double.parseDouble(q[1]);
        if (Math.abs(u - v) > 1e-9 * Math.max(1.0, Math.abs(u)))
          return false;
      } catch (final NumberFormatException e) {
        return false;
      }
    }
    return true;
  }

  static String firstStep(final Database db, final String q) {
    try (ResultSet rs = db.query("sql", "EXPLAIN " + q)) {
      final String p = rs.next().getProperty("executionPlanAsString").toString();
      return p.lines().map(String::trim).filter(l -> l.startsWith("+")).findFirst().orElse("?");
    }
  }

  static String answer(final Database db, final String q) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (final String p : r.getPropertyNames()) {
          final Object v = r.getProperty(p);
          sb.append(p).append('=').append(v instanceof Double d ? String.format("%.4f", d) : v).append(';');
        }
      }
    }
    return sb.toString();
  }
}
