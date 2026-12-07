import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Probe: what SQL aggregates answer over a set with no qualifying value: an empty type, a WHERE that matches nothing, a column that is NULL in every row, a time-series
 * hour whose samples are all absent (NaN), through the generic aggregate and through the time-series push-down. PostgreSQL, SQLite, DuckDB and MySQL answer NULL for SUM and
 * AVG in every one of these; COUNT(x) answers 0.
 *   java SumAbsent <empty directory>
 */
public class SumAbsent {
  static String show(final Object v) {
    return v == null ? "null" : v.getClass().getSimpleName() + ":" + v;
  }

  static void run(final Database db, final String label, final String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      final StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        final Result r = rs.next();
        sb.append(" {");
        for (final String p : r.getPropertyNames())
          sb.append(p).append("=").append(show(r.getProperty(p))).append(" ");
        sb.append("}");
      }
      System.out.println(label + ":" + (sb.length() == 0 ? " (no rows)" : sb));
    } catch (final Throwable t) {
      System.out.println(label + ": ERROR " + t);
    }
  }

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Empty");
    db.command("sql", "CREATE PROPERTY Empty.x DOUBLE");
    db.command("sql", "CREATE DOCUMENT TYPE T");
    db.command("sql", "CREATE PROPERTY T.x DOUBLE");
    db.command("sql", "CREATE PROPERTY T.k LONG");
    db.transaction(() -> {
      for (int i = 0; i < 10; i++)
        db.newDocument("T").set("k", i).save();                          // x is NULL in every row
      for (int i = 10; i < 14; i++)
        db.newDocument("T").set("k", i).set("x", (double) i).save();      // four rows with a value
    });
    final String aggs = "sum(x) AS s, avg(x) AS a, min(x) AS lo, max(x) AS hi, count(x) AS cx, count(*) AS n";
    run(db, "A. empty type                      ", "SELECT " + aggs + " FROM Empty");
    run(db, "B. WHERE matches no row            ", "SELECT " + aggs + " FROM T WHERE k > 1000");
    run(db, "C. x is NULL in every matched row  ", "SELECT " + aggs + " FROM T WHERE k < 10");
    run(db, "D. grouped, one group all NULL     ", "SELECT k, " + aggs + " FROM T WHERE k < 11 GROUP BY k ORDER BY k LIMIT 1");
    run(db, "E. a value present (control)       ", "SELECT " + aggs + " FROM T WHERE k >= 10");

    // time series: hour 0 has real samples, hour 1 only absent (NaN) samples
    db.command("sql", "CREATE TIMESERIES TYPE P TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE) SHARDS 1 COMPACTION_INTERVAL 1 HOURS");
    final long t0 = 1_767_225_600_000L;
    final int n = 20;
    final long[] ts = new long[n];
    final Object[] host = new Object[n];
    final Object[] v = new Object[n];
    for (int i = 0; i < n; i++) {
      ts[i] = t0 + (i < 10 ? i * 60_000L : 3_600_000L + (i - 10) * 60_000L);
      host[i] = "h1";
      v[i] = i < 10 ? (double) (i + 1) : Double.NaN;
    }
    db.async().appendSamples("P", ts, host, v);
    db.async().waitCompletion();
    final String w1 = "ts >= " + (t0 + 3_600_000L) + " AND ts < " + (t0 + 7_200_000L);
    run(db, "F. TS push-down, all-NaN hour, bucketed   ", "SELECT ts.timeBucket('1h', ts) AS h, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1 + " GROUP BY h ORDER BY h");
    run(db, "G. TS generic, same hour, no GROUP BY     ", "SELECT sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1);
    run(db, "H. TS generic, same hour, GROUP BY host   ", "SELECT host, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1 + " GROUP BY host");
    // the same questions after the mutable tail was sealed into blocks (the third storage path: block statistics)
    try {
      ((com.arcadedb.schema.LocalTimeSeriesType) db.getSchema().getType("P")).getEngine().compactAll();
    } catch (final Exception e) {
      System.out.println("compactAll failed: " + e);
    }
    run(db, "F2. TS push-down, all-NaN hour, SEALED    ", "SELECT ts.timeBucket('1h', ts) AS h, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1 + " GROUP BY h ORDER BY h");
    run(db, "G2. TS generic, same hour, SEALED         ", "SELECT sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1);
    run(db, "H2. TS generic GROUP BY host, SEALED      ", "SELECT host, sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE " + w1 + " GROUP BY host");
    run(db, "F3. TS push-down over both hours, SEALED  ", "SELECT ts.timeBucket('1h', ts) AS h, sum(v) AS s, avg(v) AS a, count(*) AS n FROM P WHERE ts >= " + t0 + " AND ts < " + (t0 + 7_200_000L) + " GROUP BY h ORDER BY h");
    run(db, "I. TS empty window, push-down             ", "SELECT ts.timeBucket('1h', ts) AS h, sum(v) AS s FROM P WHERE ts >= " + (t0 + 10 * 3_600_000L) + " AND ts < " + (t0 + 11 * 3_600_000L) + " GROUP BY h");
    run(db, "J. TS empty window, generic               ", "SELECT sum(v) AS s, avg(v) AS a, min(v) AS lo, max(v) AS hi, count(*) AS n FROM P WHERE ts >= " + (t0 + 10 * 3_600_000L) + " AND ts < " + (t0 + 11 * 3_600_000L));
    db.close();
  }
}
