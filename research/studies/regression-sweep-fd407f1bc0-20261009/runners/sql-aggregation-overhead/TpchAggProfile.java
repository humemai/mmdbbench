import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.Record;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Where does a TPC-H-style aggregation spend its time in the SQL executor, once the scan itself is fast?
 *
 * A lineitem-shaped type (the nine columns our benchmark's five analytics queries read, no index), then each query
 * timed as SQL and, beside it, the same answer computed by a plain Java loop over db.iterateType() reading the same
 * properties: the loop is a floor for scan + property reads + aggregation with no executor, so the ratio is what the
 * executor adds. Answers are compared. With -Dprofile=<query> the named query also loops under JFR for 20 s.
 *
 *   java -cp 'lib/*:cls' TpchAggProfile <dbPath> <rows> <reps>
 */
public class TpchAggProfile {
  static final String Q1 = "SELECT l_returnflag, l_linestatus, sum(l_quantity) AS sum_qty, sum(l_extendedprice) AS sum_base, "
      + "sum(l_extendedprice * (1 - l_discount)) AS sum_disc, avg(l_quantity) AS avg_qty, count(*) AS n FROM LineItem "
      + "WHERE l_shipdate <= '1998-09-02' GROUP BY l_returnflag, l_linestatus ORDER BY l_returnflag, l_linestatus";
  static final String Q6 = "SELECT sum(l_extendedprice * l_discount) AS revenue, count(*) AS n FROM LineItem "
      + "WHERE l_shipdate >= '1994-01-01' AND l_shipdate < '1995-01-01' AND l_discount BETWEEN 0.05 AND 0.07 AND l_quantity < 24";
  static final String TOP = "SELECT l_partkey, sum(l_extendedprice * (1 - l_discount)) AS rev FROM LineItem "
      + "GROUP BY l_partkey ORDER BY rev DESC, l_partkey ASC LIMIT 10";
  static final String SHIP = "SELECT l_shipmode, count(*) AS n FROM LineItem GROUP BY l_shipmode ORDER BY l_shipmode";
  static final String MONTH = "SELECT l_shipdate.substring(0, 7) AS m, sum(l_extendedprice * (1 - l_discount)) AS rev, "
      + "count(*) AS n FROM LineItem GROUP BY m ORDER BY m";
  static final String[] MODES = { "AIR", "FOB", "MAIL", "RAIL", "REG AIR", "SHIP", "TRUCK" };

  public static void main(final String[] a) throws Exception {
    final int rows = Integer.parseInt(a[1]), reps = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        load(db, rows);
        final Map<String, String> sql = new LinkedHashMap<>();
        sql.put("q1", Q1);
        sql.put("q6", Q6);
        sql.put("top_parts", TOP);
        sql.put("ship_mode", SHIP);
        sql.put("by_month", MONTH);
        for (final Map.Entry<String, String> q : sql.entrySet()) {
          final String name = q.getKey();
          final double tSql = time(() -> answerSql(db, q.getValue()), reps);
          final double tLoop = time(() -> answerLoop(db, name), reps);
          final String s = answerSql(db, q.getValue()), l = answerLoop(db, name);
          System.out.printf("RESULT %-10s SQL %8.1f ms   Java loop %7.1f ms   SQL/loop %5.1fx   answers identical %s%n",
              name, tSql, tLoop, tSql / tLoop, same(s, l));
          if (!same(s, l))
            System.out.println("  SQL : " + s + "\n  loop: " + l);
          System.out.println(profile(db, q.getValue()));
          if (Arrays.asList(System.getProperty("profile", "").split(",")).contains(name))
            jfr(db, q.getValue(), name);
        }
      }
      f.open().drop();
    }
  }

  static void load(final Database db, final int rows) {
    if (!db.getSchema().existsType("LineItem"))   // TpchAggParallel creates it first, with its bucket count
      db.command("sql", "CREATE DOCUMENT TYPE LineItem");
    for (final String p : new String[] { "l_orderkey LONG", "l_partkey LONG", "l_quantity DOUBLE", "l_extendedprice DOUBLE",
        "l_discount DOUBLE", "l_returnflag STRING", "l_linestatus STRING", "l_shipdate STRING", "l_shipmode STRING" })
      db.command("sql", "CREATE PROPERTY LineItem." + p);
    final Random rnd = new Random(1);
    final long t0 = System.nanoTime();
    for (int b = 0; b < rows; b += 50_000) {
      final int from = b, to = Math.min(rows, b + 50_000);
      db.transaction(() -> {
        for (int i = from; i < to; i++) {
          final MutableDocument d = db.newDocument("LineItem");
          d.set("l_orderkey", (long) (i / 4), "l_partkey", (long) (1 + rnd.nextInt(Math.max(1, rows / 30))),
              "l_quantity", (double) (1 + rnd.nextInt(50)), "l_extendedprice", rnd.nextInt(10_000_000) / 100.0,
              "l_discount", rnd.nextInt(11) / 100.0, "l_returnflag", String.valueOf("ARN".charAt(rnd.nextInt(3))),
              "l_linestatus", String.valueOf("FO".charAt(rnd.nextInt(2))),
              "l_shipdate", String.format("199%d-%02d-%02d", 2 + rnd.nextInt(7), 1 + rnd.nextInt(12), 1 + rnd.nextInt(28)),
              "l_shipmode", MODES[rnd.nextInt(MODES.length)]);
          d.save();
        }
      });
    }
    System.out.printf("%s, %,d rows loaded in %.1f s%n", db.query("sql", "SELECT version() AS v").next().getProperty("v"),
        rows, (System.nanoTime() - t0) / 1e9);
  }

  interface Q { String run(); }

  static double time(final Q q, final int reps) {
    q.run();                                           // warm-up, not timed
    final double[] t = new double[reps];
    for (int r = 0; r < reps; r++) {
      final long s = System.nanoTime();
      q.run();
      t[r] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(t);
    return t[reps / 2];
  }

  static String answerSql(final Database db, final String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final StringBuilder sb = new StringBuilder();
        for (final String p : r.getPropertyNames())
          sb.append(fmt(r.getProperty(p))).append(',');
        out.add(sb.toString());
      }
    }
    return String.join("|", out);
  }

  /** The same five answers from a plain loop over the records, reading the same properties. */
  static String answerLoop(final Database db, final String name) {
    final Iterator<Record> it = db.iterateType("LineItem", false);
    switch (name) {
    case "q1" -> {
      final TreeMap<String, double[]> g = new TreeMap<>();   // sum_qty, sum_base, sum_disc, n
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        if (d.getString("l_shipdate").compareTo("1998-09-02") > 0)
          continue;
        final double[] acc = g.computeIfAbsent(d.getString("l_returnflag") + "," + d.getString("l_linestatus"), k -> new double[4]);
        final double qty = d.getDouble("l_quantity"), price = d.getDouble("l_extendedprice"), disc = d.getDouble("l_discount");
        acc[0] += qty;
        acc[1] += price;
        acc[2] += price * (1 - disc);
        acc[3]++;
      }
      final List<String> out = new ArrayList<>();
      g.forEach((k, v) -> out.add(k + "," + fmt(v[0]) + "," + fmt(v[1]) + "," + fmt(v[2]) + "," + fmt(v[0] / v[3]) + "," + (long) v[3] + ","));
      return String.join("|", out);
    }
    case "q6" -> {
      double rev = 0;
      long n = 0;
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        final String sd = d.getString("l_shipdate");
        final double disc = d.getDouble("l_discount");
        if (sd.compareTo("1994-01-01") >= 0 && sd.compareTo("1995-01-01") < 0 && disc >= 0.05 && disc <= 0.07
            && d.getDouble("l_quantity") < 24) {
          rev += d.getDouble("l_extendedprice") * disc;
          n++;
        }
      }
      return fmt(rev) + "," + n + ",";
    }
    case "top_parts" -> {
      final HashMap<Long, double[]> g = new HashMap<>();
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        g.computeIfAbsent(d.getLong("l_partkey"), k -> new double[1])[0] += d.getDouble("l_extendedprice") * (1 - d.getDouble("l_discount"));
      }
      final List<Map.Entry<Long, double[]>> e = new ArrayList<>(g.entrySet());
      e.sort((x, y) -> x.getValue()[0] != y.getValue()[0] ? Double.compare(y.getValue()[0], x.getValue()[0]) : Long.compare(x.getKey(), y.getKey()));
      final List<String> out = new ArrayList<>();
      for (final Map.Entry<Long, double[]> x : e.subList(0, Math.min(10, e.size())))
        out.add(x.getKey() + "," + fmt(x.getValue()[0]) + ",");
      return String.join("|", out);
    }
    case "ship_mode" -> {
      final TreeMap<String, long[]> g = new TreeMap<>();
      while (it.hasNext())
        g.computeIfAbsent(it.next().asDocument().getString("l_shipmode"), k -> new long[1])[0]++;
      final List<String> out = new ArrayList<>();
      g.forEach((k, v) -> out.add(k + "," + v[0] + ","));
      return String.join("|", out);
    }
    case "by_month" -> {
      final TreeMap<String, double[]> g = new TreeMap<>();
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        final double[] acc = g.computeIfAbsent(d.getString("l_shipdate").substring(0, 7), k -> new double[2]);
        acc[0] += d.getDouble("l_extendedprice") * (1 - d.getDouble("l_discount"));
        acc[1]++;
      }
      final List<String> out = new ArrayList<>();
      g.forEach((k, v) -> out.add(k + "," + fmt(v[0]) + "," + (long) v[1] + ","));
      return String.join("|", out);
    }
    default -> throw new IllegalArgumentException(name);
    }
  }

  static String fmt(final Object v) {
    if (v instanceof Double || v instanceof Float)
      return String.format("%.4f", ((Number) v).doubleValue());
    if (v instanceof Number n)
      return String.valueOf(n.longValue());
    return String.valueOf(v);
  }

  /** Floating-point sums may differ in the last places between the two summation orders; counts must be exact. */
  static boolean same(final String a, final String b) {
    if (a.equals(b))
      return true;
    final String[] x = a.split("[|,]"), y = b.split("[|,]");
    if (x.length != y.length)
      return false;
    for (int i = 0; i < x.length; i++) {
      if (x[i].equals(y[i]))
        continue;
      try {
        final double u = Double.parseDouble(x[i]), v = Double.parseDouble(y[i]);
        if (Math.abs(u - v) > 1e-6 * Math.max(1.0, Math.abs(u)))
          return false;
      } catch (final NumberFormatException e) {
        return false;
      }
    }
    return true;
  }

  static String profile(final Database db, final String q) {
    try (ResultSet rs = db.query("sql", "PROFILE " + q)) {
      final Object p = rs.next().getProperty("executionPlanAsString");
      final StringBuilder sb = new StringBuilder();
      for (final String line : String.valueOf(p).split("\n"))
        if (line.contains("+ ") || line.contains("μs"))
          sb.append("    ").append(line.trim()).append('\n');
      return sb.toString();
    }
  }

  static void jfr(final Database db, final String q, final String name) throws Exception {
    final jdk.jfr.Recording r = new jdk.jfr.Recording(jdk.jfr.Configuration.getConfiguration("profile"));
    r.start();
    final long t0 = System.nanoTime();
    int n = 0;
    while (System.nanoTime() - t0 < 20_000_000_000L) {
      answerSql(db, q);
      n++;
    }
    r.stop();
    r.dump(java.nio.file.Path.of("/w/" + name + ".jfr"));
    r.close();
    System.out.println("JFR " + name + ": " + n + " runs in 20 s -> /w/" + name + ".jfr");
  }
}
