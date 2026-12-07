import com.arcadedb.database.*;
import com.arcadedb.engine.Bucket;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * What would parallel aggregation buy? The lineitem-shaped type of TpchAggProfile, loaded into B buckets, then Q1, Q6
 * and top parts timed three ways: SQL; one Java loop over db.iterateType(); and one Java thread per bucket
 * (db.iterateBucket) each building a PARTIAL aggregate, merged at the end, which is what a parallel aggregation in the
 * executor would do. Answers compared across all three.
 *
 *   java -cp 'lib/*:cls' TpchAggParallel <dbPath> <rows> <buckets> <reps>
 */
public class TpchAggParallel {
  static final Map<String, String> SQL = new LinkedHashMap<>();
  static {
    SQL.put("q1", TpchAggProfile.Q1);
    SQL.put("q6", TpchAggProfile.Q6);
    SQL.put("top_parts", TpchAggProfile.TOP);
  }

  public static void main(final String[] a) throws Exception {
    final int rows = Integer.parseInt(a[1]), buckets = Integer.parseInt(a[2]), reps = Integer.parseInt(a[3]);
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.getSchema().createDocumentType("LineItem", buckets);
        TpchAggProfile.load(db, rows);   // CREATE DOCUMENT TYPE is skipped below: the type already exists
        final List<String> names = new ArrayList<>();
        for (final Bucket b : db.getSchema().getType("LineItem").getBuckets(false))
          names.add(b.getName());
        final ExecutorService pool = Executors.newFixedThreadPool(names.size());
        System.out.printf("buckets %d %s, cores %d%n", names.size(), names, Runtime.getRuntime().availableProcessors());
        for (final Map.Entry<String, String> q : SQL.entrySet()) {
          final String n = q.getKey();
          final double tSql = TpchAggProfile.time(() -> TpchAggProfile.answerSql(db, q.getValue()), reps);
          final double tLoop = TpchAggProfile.time(() -> TpchAggProfile.answerLoop(db, n), reps);
          final double tPar = TpchAggProfile.time(() -> parallel(db, n, names, pool), reps);
          final String s = TpchAggProfile.answerSql(db, q.getValue()), l = TpchAggProfile.answerLoop(db, n), p = parallel(db, n, names, pool);
          System.out.printf("RESULT %-10s buckets %d  SQL %8.1f ms  loop 1 thread %7.1f ms  loop 1 thread/bucket %7.1f ms  SQL/loop %4.1fx  SQL/parallel %4.1fx  identical %s%n",
              n, names.size(), tSql, tLoop, tPar, tSql / tLoop, tSql / tPar, TpchAggProfile.same(s, l) && TpchAggProfile.same(s, p));
          System.out.print(TpchAggProfile.profile(db, q.getValue()));
        }
        pool.shutdown();
      }
      f.open().drop();
    }
  }

  /** One partial aggregate per bucket on its own thread, merged on the caller. */
  static String parallel(final Database db, final String name, final List<String> buckets, final ExecutorService pool) {
    try {
      final List<Future<Object>> parts = new ArrayList<>();
      for (final String b : buckets)
        parts.add(pool.submit(() -> {
          DatabaseContext.INSTANCE.init((DatabaseInternal) db);
          return partial(db.iterateBucket(b), name);
        }));
      switch (name) {
      case "q1" -> {
        final TreeMap<String, double[]> g = new TreeMap<>();
        for (final Future<Object> f : parts)
          ((Map<String, double[]>) f.get()).forEach((k, v) -> {
            final double[] acc = g.computeIfAbsent(k, x -> new double[4]);
            for (int i = 0; i < 4; i++) acc[i] += v[i];
          });
        final List<String> out = new ArrayList<>();
        g.forEach((k, v) -> out.add(k + "," + TpchAggProfile.fmt(v[0]) + "," + TpchAggProfile.fmt(v[1]) + "," + TpchAggProfile.fmt(v[2]) + ","
            + TpchAggProfile.fmt(v[0] / v[3]) + "," + (long) v[3] + ","));
        return String.join("|", out);
      }
      case "q6" -> {
        double rev = 0; long n = 0;
        for (final Future<Object> f : parts) { final double[] v = (double[]) f.get(); rev += v[0]; n += (long) v[1]; }
        return TpchAggProfile.fmt(rev) + "," + n + ",";
      }
      case "top_parts" -> {
        final HashMap<Long, double[]> g = new HashMap<>();
        for (final Future<Object> f : parts)
          ((Map<Long, double[]>) f.get()).forEach((k, v) -> g.computeIfAbsent(k, x -> new double[1])[0] += v[0]);
        final List<Map.Entry<Long, double[]>> e = new ArrayList<>(g.entrySet());
        e.sort((x, y) -> x.getValue()[0] != y.getValue()[0] ? Double.compare(y.getValue()[0], x.getValue()[0]) : Long.compare(x.getKey(), y.getKey()));
        final List<String> out = new ArrayList<>();
        for (final Map.Entry<Long, double[]> x : e.subList(0, Math.min(10, e.size())))
          out.add(x.getKey() + "," + TpchAggProfile.fmt(x.getValue()[0]) + ",");
        return String.join("|", out);
      }
      default -> throw new IllegalArgumentException(name);
      }
    } catch (final Exception e) {
      throw new RuntimeException(e);
    }
  }

  static Object partial(final Iterator<com.arcadedb.database.Record> it, final String name) {
    switch (name) {
    case "q1" -> {
      final HashMap<String, double[]> g = new HashMap<>();
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        if (d.getString("l_shipdate").compareTo("1998-09-02") > 0) continue;
        final double[] acc = g.computeIfAbsent(d.getString("l_returnflag") + "," + d.getString("l_linestatus"), k -> new double[4]);
        final double qty = d.getDouble("l_quantity"), price = d.getDouble("l_extendedprice"), disc = d.getDouble("l_discount");
        acc[0] += qty; acc[1] += price; acc[2] += price * (1 - disc); acc[3]++;
      }
      return g;
    }
    case "q6" -> {
      double rev = 0; long n = 0;
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        final String sd = d.getString("l_shipdate");
        final double disc = d.getDouble("l_discount");
        if (sd.compareTo("1994-01-01") >= 0 && sd.compareTo("1995-01-01") < 0 && disc >= 0.05 && disc <= 0.07 && d.getDouble("l_quantity") < 24) {
          rev += d.getDouble("l_extendedprice") * disc; n++;
        }
      }
      return new double[] { rev, n };
    }
    case "top_parts" -> {
      final HashMap<Long, double[]> g = new HashMap<>();
      while (it.hasNext()) {
        final Document d = it.next().asDocument();
        g.computeIfAbsent(d.getLong("l_partkey"), k -> new double[1])[0] += d.getDouble("l_extendedprice") * (1 - d.getDouble("l_discount"));
      }
      return g;
    }
    default -> throw new IllegalArgumentException(name);
    }
  }
}
