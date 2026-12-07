import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;

/**
 * The documents lane's tpch1 analytics (l1_tpc.py ARCADE_OLAP, verbatim) on the real TPC-H SF1 line items, with the
 * lane's schema: LineItem with BUCKETS = the async executor's parallel level, loaded through async().createRecord, then
 * the lane's NOTUNIQUE index on l_shipdate. Plus decomposition variants of Q1 and top parts.
 *
 *   java OlapQ1 load <dbDir> <lineitem.csv>
 *   java OlapQ1 run  <dbDir> <warm> <runs> <q> [q...]      one RESULT line per query (median ms, cores, checksum)
 *   java OlapQ1 plan <dbDir> <q> [q...]                     EXPLAIN and PROFILE
 *   java OlapQ1 loop <dbDir> <q> <seconds>                  one query in a loop, for JFR
 */
public class OlapQ1 {
  static final String Q1W = " FROM LineItem WHERE l_shipdate <= '1998-09-02' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus";
  static final String Q1N = " FROM LineItem GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus";
  static final String Q1AGG = "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_base, "
      + "sum(l_extendedprice * (1 - l_discount)) AS sum_disc, sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS sum_charge, "
      + "avg(l_quantity) AS avg_qty, avg(l_extendedprice) AS avg_price, avg(l_discount) AS avg_disc, count(*) AS n";
  static final Map<String, String> Q = new LinkedHashMap<>();
  static {
    Q.put("q1", Q1AGG + Q1W);                                   // the lane's text
    Q.put("q1_nofilter", Q1AGG + Q1N);                          // same aggregates, no WHERE (101.5% of q1's rows)
    Q.put("q1_cnt", "SELECT l_returnflag, l_linestatus, count(*) AS n" + Q1W);
    Q.put("q1_cnt_nofilter", "SELECT l_returnflag, l_linestatus, count(*) AS n" + Q1N);
    Q.put("q1_sums_plain", "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS a, sum(l_extendedprice) AS b, sum(l_discount) AS c, sum(l_tax) AS d, count(*) AS n" + Q1N);
    Q.put("q1_one_expr", "SELECT l_returnflag, l_linestatus, sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS e, count(*) AS n" + Q1N);
    Q.put("filter_cnt", "SELECT count(*) AS n FROM LineItem WHERE l_shipdate <= '1998-09-02'");
    Q.put("q6", "SELECT sum(l_extendedprice * l_discount) AS revenue, count(*) AS n FROM LineItem "
        + "WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01' AND l_discount BETWEEN 0.05 AND 0.07 AND l_quantity < 24");
    Q.put("top_parts", "SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev FROM LineItem "
        + "GROUP BY l_partkey ORDER BY rev DESC, l_partkey ASC LIMIT 10");
    Q.put("tp_cnt", "SELECT l_partkey, count(*) AS n FROM LineItem GROUP BY l_partkey ORDER BY n DESC, l_partkey ASC LIMIT 10");
    // SEQUENTIAL AGGREGATION (A SUBQUERY IS NOT A PARALLEL SOURCE): DETERMINISTIC SUMMATION ORDER, FOR BIT-EXACT CHECKS
    Q.put("q1_seq", Q1AGG + " FROM (SELECT FROM LineItem) WHERE l_shipdate <= '1998-09-02' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus");
    Q.put("tp_seq", "SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev, avg(l_quantity) AS aq, count(*) AS n FROM (SELECT FROM LineItem) "
        + "GROUP BY l_partkey ORDER BY rev DESC, l_partkey ASC LIMIT 10");
    // EVERY GROUP, IN THE ORDER THE AGGREGATION LISTS THEM (FIRST SEEN IN SCAN ORDER), WITH A NON-KEY FIRST-ROW VALUE
    Q.put("tp_all", "SELECT l_partkey, l_orderkey, sum(l_extendedprice * (1 - l_discount)) AS rev, min(l_shipdate) AS d, max(l_quantity) AS q, count(*) AS n FROM LineItem GROUP BY l_partkey");
    Q.put("tp_all_lim", "SELECT l_partkey, l_orderkey, count(*) AS n FROM LineItem GROUP BY l_partkey LIMIT 1000");
    Q.put("ship_mode", "SELECT l_shipmode, count(*) AS n FROM LineItem GROUP BY l_shipmode ORDER BY l_shipmode");
  }

  public static void main(String[] a) throws Exception {
    System.out.println("ENGINE " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " cpus " + Runtime.getRuntime().availableProcessors());
    final DatabaseFactory f = new DatabaseFactory(a[1]);
    switch (a[0]) {
    case "load" -> load(f, a[2]);
    case "run" -> {
      try (Database db = f.open()) {
        final int warm = Integer.parseInt(a[2]), runs = Integer.parseInt(a[3]);
        final var mx = (com.sun.management.OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
        for (int k = 4; k < a.length; k++) {
          final String q = Q.getOrDefault(a[k], a[k]);
          double sum = 0;
          for (int i = 0; i < warm; i++)
            sum = run(db, q);
          final double[] ms = new double[runs];
          final long c0 = mx.getProcessCpuTime(), w0 = System.nanoTime();
          for (int i = 0; i < runs; i++) {
            final long s = System.nanoTime();
            sum = run(db, q);
            ms[i] = (System.nanoTime() - s) / 1e6;
          }
          final double cores = (mx.getProcessCpuTime() - c0) / (double) (System.nanoTime() - w0);
          final double[] sorted = ms.clone();
          Arrays.sort(sorted);
          System.out.printf("RESULT %s median_ms %.1f cores %.2f checksum %.6e runs %s%n", a[k], sorted[runs / 2], cores, sum,
              Arrays.toString(Arrays.stream(ms).map(x -> Math.round(x * 10) / 10.0).toArray()));
        }
      }
    }
    case "plan" -> {
      try (Database db = f.open()) {
        for (int k = 2; k < a.length; k++) {
          final String q = Q.getOrDefault(a[k], a[k]);
          for (String mode : new String[] { "EXPLAIN", "PROFILE" })
            try (ResultSet rs = db.query("sql", mode + " " + q)) {
              System.out.println("==== " + mode + " " + a[k] + "\n" + rs.next().getProperty("executionPlanAsString"));
            }
        }
      }
    }
    case "loop" -> {
      try (Database db = f.open()) {
        final String q = Q.getOrDefault(a[2], a[2]);
        for (int i = 0; i < 3; i++)
          run(db, q);
        final long end = System.nanoTime() + Long.parseLong(a[3]) * 1_000_000_000L;
        int n = 0;
        final long t0 = System.nanoTime();
        System.out.println("LOOP_START");
        while (System.nanoTime() < end) {
          run(db, q);
          n++;
        }
        System.out.printf("RESULT loop %s %d runs %.1f ms/run%n", a[2], n, (System.nanoTime() - t0) / 1e6 / n);
      }
    }
    case "dump" -> {
      try (Database db = f.open()) {
        for (int k = 2; k < a.length; k++)
          try (ResultSet rs = db.query("sql", Q.getOrDefault(a[k], a[k]))) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              final StringBuilder sb = new StringBuilder("RESULT " + a[k]);
              for (String p : r.getPropertyNames()) {
                final Object v = r.getProperty(p);
                sb.append('\t').append(p).append('=').append(v).append(':').append(v == null ? "null" : v.getClass().getSimpleName());
              }
              System.out.println(sb);
            }
          }
      }
    }
    case "mem" -> {
      // mem <db> <q> <runs>: the query RUNS times, then the engine's query heap budget accounting and the plan of the last run
      try (Database db = f.open()) {
        final String q = Q.getOrDefault(a[2], a[2]);
        final int runs = Integer.parseInt(a[3]);
        String outcome = "ok";
        double sum = 0;
        for (int i = 0; i < runs; i++)
          try {
            sum = run(db, q);
          } catch (RuntimeException e) {
            outcome = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
            break;
          }
        System.out.printf("RESULT mem %s outcome %s checksum %.6e budget_limit_mb %d budget_peak_reserved_mb %.1f refusals %d scan_batches_shrunk %d%n", a[2],
            outcome, sum, QueryHeapBudget.getLimitBytes() >> 20, QueryHeapBudget.getPeakReservedBytes() / 1048576.0, QueryHeapBudget.getRefusals(),
            QueryHeapBudget.getScanBatchesShrunk());
        if (outcome.equals("ok"))
          try (ResultSet rs = db.query("sql", "PROFILE " + q)) {
            for (String line : rs.next().<String>getProperty("executionPlanAsString").split("\n"))
              if (line.contains("AGGREGATE"))
                System.out.println("RESULT plan " + line.trim());
          }
      }
    }
    case "cmd" -> {
      try (Database db = f.open()) {
        for (int k = 2; k < a.length; k++)
          try (ResultSet rs = db.command("sql", a[k])) {
            while (rs.hasNext())
              System.out.println("RESULT " + rs.next().toJSON());
          }
      }
    }
    default -> throw new IllegalArgumentException(a[0]);
    }
  }

  static void load(DatabaseFactory f, String csv) throws IOException {
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      final int writers = db.async().getParallelLevel();
      db.command("sql", "CREATE DOCUMENT TYPE LineItem BUCKETS " + writers);
      final String[] cols = { "l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_returnflag", "l_linestatus",
          "l_shipdate", "l_shipmode", "l_tax" };
      for (String c : cols) {
        final String t = Set.of("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode").contains(c) ? "STRING"
            : c.endsWith("key") ? "LONG" : "DOUBLE";
        db.command("sql", "CREATE PROPERTY LineItem." + c + " " + t);
      }
      final long t0 = System.nanoTime();
      long n = 0;
      try (BufferedReader r = Files.newBufferedReader(Path.of(csv))) {
        String line;
        while ((line = r.readLine()) != null) {
          final String[] v = line.split("\\|", -1);
          final MutableDocument d = db.newDocument("LineItem");
          d.set("l_orderkey", Long.parseLong(v[0]), "l_partkey", Long.parseLong(v[1]), "l_quantity", Double.parseDouble(v[2]),
              "l_extendedprice", Double.parseDouble(v[3]), "l_discount", Double.parseDouble(v[4]), "l_returnflag", v[5],
              "l_linestatus", v[6], "l_shipdate", v[7], "l_shipmode", v[8], "l_tax", Double.parseDouble(v[9]));
          db.async().createRecord(d, null);
          n++;
        }
      }
      db.async().waitCompletion();
      final long t1 = System.nanoTime();
      db.command("sql", "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE");
      System.out.printf("RESULT loaded %d rows (count %d) into %d buckets in %.1f s, index %.1f s%n", n, db.countType("LineItem", false), writers,
          (t1 - t0) / 1e9, (System.nanoTime() - t1) / 1e9);
    }
  }

  static double run(Database db, String q) {
    double s = 0;
    try (ResultSet rs = db.query("sql", q)) {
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
