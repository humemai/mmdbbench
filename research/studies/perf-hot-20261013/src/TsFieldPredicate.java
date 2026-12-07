import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.schema.LocalTimeSeriesType;

import java.util.*;

/**
 * TsFieldPredicate DBDIR [HOSTS] [RUNS] (2026-10-10, candidate 1 of the gap triage): what does a field predicate over a time window cost on a
 * compacted TIMESERIES type? Loads HOSTS x 4,320 samples (one every 10 s for 12 hours, so every sample is inside the TSBS "high-cpu" window),
 * tag host, DOUBLE fields uu (uniform integers 0..100), us, ui; compacts; then times, median of RUNS after 2 warm-ups:
 *   1. count(*) with ts window AND uu > 90          (scan and filter, one row back)
 *   2. SELECT host, ts, uu ... AND uu > 90          (the TSBS q_high shape, rows consumed into a counter)
 *   3. count(*) with the ts window only             (the part the engine can answer from block metadata)
 *   4. a plain double[] loop over the same uu values (the floor for a column-at-a-time predicate)
 * Prints ns per candidate sample for each and the row counts. What would make it a finding: (1) at hundreds of ns per candidate sample against (3)
 * at a small fraction of it and (4) at a few ns.
 */
public class TsFieldPredicate {
  static final long T0 = 1767225600L;

  @SuppressWarnings("unchecked")
  static long mutable(final Database db) {
    long total = 0;
    boolean seen = false;
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = 'Point'")) {
      while (rs.hasNext()) {
        final Object shards = rs.next().getProperty("shards");
        if (shards instanceof java.util.Collection<?> c)
          for (final Object sh : c) {
            final Object m = sh instanceof java.util.Map<?, ?> mm ? mm.get("mutableSamples") : sh instanceof com.arcadedb.query.sql.executor.Result r ? r.getProperty("mutableSamples") : null;
            if (m == null)
              return -1;
            seen = true;
            total += ((Number) m).longValue();
          }
      }
    }
    return seen ? total : -1;
  }

  public static void main(final String[] a) throws Exception {
    final int hosts = a.length > 1 ? Integer.parseInt(a[1]) : 1000, runs = a.length > 2 ? Integer.parseInt(a[2]) : 7, per = 4320;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", hosts " + hosts + ", samples per host " + per);
    final DatabaseFactory f = new DatabaseFactory(a[0] + "/ts");
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS");
    final Random r = new Random(11);
    final double[] uuAll = new double[hosts * per];
    final long t0 = System.nanoTime();
    final int chunk = 100_000;
    int n = 0;
    long[] ts = new long[chunk];
    String[] host = new String[chunk];
    Double[] uu = new Double[chunk], us = new Double[chunk], ui = new Double[chunk];
    int fill = 0;
    for (int h = 0; h < hosts; h++)
      for (int i = 0; i < per; i++) {
        ts[fill] = (T0 + i * 10L) * 1000;
        host[fill] = "host_" + h;
        final double v = r.nextInt(101);
        uu[fill] = v;
        us[fill] = (double) r.nextInt(101);
        ui[fill] = (double) r.nextInt(101);
        uuAll[n++] = v;
        if (++fill == chunk) {
          db.async().appendSamples("Point", ts, host, uu, us, ui);
          ts = new long[chunk]; host = new String[chunk]; uu = new Double[chunk]; us = new Double[chunk]; ui = new Double[chunk];
          fill = 0;
        }
      }
    if (fill > 0)
      db.async().appendSamples("Point", Arrays.copyOf(ts, fill), Arrays.copyOf(host, fill), Arrays.copyOf(uu, fill), Arrays.copyOf(us, fill), Arrays.copyOf(ui, fill));
    db.async().waitCompletion();
    System.out.printf("RESULT loaded %d samples in %.1f s%n", n, (System.nanoTime() - t0) / 1e9);
    ((LocalTimeSeriesType) db.getSchema().getType("Point")).getEngine().compactAll();
    // wait until the engine itself reports no mutable (uncompacted) sample on any shard, as the benchmark's settle() does; a mutable tail is much slower to scan
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = 'Point'")) {
      if (rs.hasNext()) {
        final String js = rs.next().toJSON().toString().replaceAll("\\s+", " ");
        System.out.println("RESULT schema row: " + js.substring(0, Math.min(900, js.length())));
      }
    }
    long mut = mutable(db);
    for (int i = 0; i < 120 && mut != 0; i++) {
      Thread.sleep(1000);
      mut = mutable(db);
    }
    System.out.println("RESULT mutable samples after compaction: " + mut + (mut < 0 ? " (the engine reported no count)" : ""));
    final String win = "ts >= " + (T0 * 1000) + " AND ts < " + ((T0 + 43200) * 1000);
    final long cand = (long) n;
    long expected = 0;
    for (final double v : uuAll) if (v > 90) expected++;
    if (Boolean.getBoolean("loop")) {
      final String q = "SELECT host, ts, uu FROM Point WHERE " + win + " AND uu > 90";
      final long end = System.nanoTime() + Long.getLong("loopSeconds", 40) * 1_000_000_000L;
      long rows = 0;
      int passes = 0;
      System.out.println("LOOP_START");
      while (System.nanoTime() < end) {
        try (ResultSet rs = db.query("sql", q)) {
          while (rs.hasNext()) {
            rs.next();
            rows++;
          }
        }
        passes++;
      }
      System.out.println("RESULT loop rows-query passes " + passes + " rows " + rows);
      db.close();
      return;
    }
    final String[] names = { "count, window + uu>90", "rows (host,ts,uu), window + uu>90", "count, window only" };
    final String[] sql = { "SELECT count(*) AS n FROM Point WHERE " + win + " AND uu > 90", "SELECT host, ts, uu FROM Point WHERE " + win + " AND uu > 90",
        "SELECT count(*) AS n FROM Point WHERE " + win };
    for (int q = 0; q < 3; q++) {
      final double[] t = new double[runs];
      long rows = 0;
      for (int i = -2; i < runs; i++) {
        final long s = System.nanoTime();
        rows = 0;
        try (ResultSet rs = db.query("sql", sql[q])) {
          while (rs.hasNext()) {
            final var row = rs.next();
            rows += q == 1 ? 1 : ((Number) row.getProperty("n")).longValue();
          }
        }
        if (i >= 0) t[i] = (System.nanoTime() - s) / 1e6;
      }
      Arrays.sort(t);
      System.out.printf("RESULT %-36s median %8.1f ms | %6.1f ns per candidate sample | %d %s (expected %d)%n", names[q], t[runs / 2], t[runs / 2] * 1e6 / cand, rows,
          q == 2 ? "counted" : q == 0 ? "counted" : "rows", q == 2 ? cand : expected);
    }
    final double[] t = new double[runs];
    long cnt = 0;
    for (int i = -2; i < runs; i++) {
      final long s = System.nanoTime();
      cnt = 0;
      for (final double v : uuAll) if (v > 90) cnt++;
      if (i >= 0) t[i] = (System.nanoTime() - s) / 1e6;
    }
    Arrays.sort(t);
    System.out.printf("RESULT %-36s median %8.1f ms | %6.1f ns per candidate sample | %d counted%n", "floor: double[] loop", t[runs / 2], t[runs / 2] * 1e6 / cand, cnt);
    db.close();
    System.exit(0);
  }
}
