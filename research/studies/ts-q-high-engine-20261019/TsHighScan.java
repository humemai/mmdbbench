// REMOVE WHEN: the q_high native-TIMESERIES scan cost is fixed upstream or filed and its issue closed (laptop probe 2026-10-19, report only).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

/** java TsHighScan <dir> <hosts> <pointsPerHost> <rounds> [jfrSeconds] */
public class TsHighScan {
  static final long T0 = 1_767_225_600_000L;

  public static void main(String[] a) throws Exception {
    final int hosts = Integer.parseInt(a[1]), per = Integer.parseInt(a[2]), rounds = Integer.parseInt(a[3]);
    final int jfrS = a.length > 4 ? Integer.parseInt(a[4]) : 10;
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", hosts=" + hosts + ", per=" + per);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS");
    final var eng = ((com.arcadedb.schema.LocalTimeSeriesType) db.getSchema().getType("Point")).getEngine();
    final Random rnd = new Random(1);
    final int chunk = 100_000;
    long[] ts = new long[chunk]; String[] h = new String[chunk]; Double[] u = new Double[chunk], s = new Double[chunk], i2 = new Double[chunk];
    int k = 0; long t = System.nanoTime();
    for (int p = 0; p < per; p++)
      for (int x = 0; x < hosts; x++) {
        ts[k] = T0 + p * 10_000L; h[k] = "host_" + x; u[k] = (double) rnd.nextInt(101); s[k] = (double) rnd.nextInt(101); i2[k] = (double) rnd.nextInt(101);
        if (++k == chunk) { eng.appendSamples(ts, h, u, s, i2); k = 0; }
      }
    if (k > 0) eng.appendSamples(Arrays.copyOf(ts, k), Arrays.copyOf(h, k), Arrays.copyOf(u, k), Arrays.copyOf(s, k), Arrays.copyOf(i2, k));
    System.out.printf("RESULT ingest %.1f s%n", (System.nanoTime() - t) / 1e9);
    eng.compactAll();
    for (int w = 0; w < 120; w++) {
      long mut = mutable(db);
      if (mut == 0) { System.out.println("RESULT settled, mutable=0 after " + w + " s"); break; }
      if (w == 119) System.out.println("RESULT NOT SETTLED mutable=" + mut);
      Thread.sleep(1000);
    }
    final long hi = T0 + 43_200_000L;
    final String R = "ts >= " + T0 + " AND ts < " + hi;
    final String[][] qs = {
      {"a q_high", "SELECT host, ts, uu FROM Point WHERE " + R + " AND uu > 90.0"},
      {"b count(*) both", "SELECT count(*) AS c FROM Point WHERE " + R + " AND uu > 90.0"},
      {"c ts range only", "SELECT host, ts, uu FROM Point WHERE " + R},
      {"d uu>90 only", "SELECT host, ts, uu FROM Point WHERE uu > 90.0"},
      {"e SELECT uu ts range", "SELECT uu FROM Point WHERE " + R},
    };
    double[][] ms = new double[qs.length][rounds]; long[] rows = new long[qs.length];
    for (int r = -1; r < rounds; r++)
      for (int q = 0; q < qs.length; q++) {
        long t0 = System.nanoTime(); long n = 0;
        final boolean cnt = qs[q][0].startsWith("b");
        try (ResultSet rs = db.query("sql", qs[q][1])) {
          while (rs.hasNext()) { Result x = rs.next(); n += cnt ? ((Number) x.getProperty("c")).longValue() : 1; }
        }
        if (r >= 0) ms[q][r] = (System.nanoTime() - t0) / 1e6;
        rows[q] = n;
      }
    for (int q = 0; q < qs.length; q++) {
      Arrays.sort(ms[q]);
      System.out.printf("RESULT TIMING %-22s rows=%d median=%.1f ms min=%.1f max=%.1f%n", qs[q][0], rows[q], ms[q][rounds / 2], ms[q][0], ms[q][rounds - 1]);
    }
    for (String pre : new String[] {"EXPLAIN ", "PROFILE "}) {
      try (ResultSet rs = db.query("sql", pre + qs[0][1])) {
        while (rs.hasNext()) { Result x = rs.next(); Object plan = x.getProperty("executionPlanAsString"); System.out.println("\nRESULT " + pre + "\n" + plan); }
      }
    }
    if (jfrS > 0) {
      try (Recording rec = new Recording(Configuration.getConfiguration("profile"))) {
        rec.enable("jdk.ExecutionSample").withPeriod(java.time.Duration.ofMillis(5));
        rec.start();
        long end = System.nanoTime() + jfrS * 1_000_000_000L; int it = 0;
        while (System.nanoTime() < end) {
          try (ResultSet rs = db.query("sql", qs[0][1])) { while (rs.hasNext()) rs.next(); }
          it++;
        }
        rec.stop();
        rec.dump(java.nio.file.Path.of(a[0] + "-tsq.jfr"));
        System.out.println("RESULT jfr iterations " + it);
      }
    }
    db.close();
  }

  static long mutable(Database db) {
    long tot = 0;
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:types WHERE name = 'Point'")) {
      while (rs.hasNext()) {
        Object sh = rs.next().getProperty("shards");
        if (sh instanceof Collection<?> c) for (Object o : c) {
          Object m = o instanceof Map<?, ?> mm ? mm.get("mutableSamples") : o instanceof Result rr ? rr.getProperty("mutableSamples") : null;
          if (m instanceof Number n) tot += n.longValue();
        }
      }
    }
    return tot;
  }
}
