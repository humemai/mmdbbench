import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * Native TIMESERIES answers against a Java ground truth. CREATE TIMESERIES TYPE R TIMESTAMP ts TAGS (host STRING) FIELDS
 * (v DOUBLE, n LONG) SHARDS 4; N samples over H hosts written with SQL INSERT in commits of COMMIT, timestamps OUT OF
 * ORDER (each commit covers a random window of the 48 hours, and 2% of samples repeat an earlier (host, ts)). n is a
 * unique integer, so sums and the newest/oldest point are checkable exactly. Each query is checked before and after
 * COMPACT TIMESERIES TYPE R.
 *
 *   java TsDiff <dbDir> <n> <hosts> <commit>
 */
public class TsDiff {
  record S(String host, long ts, double v, long n) {}

  public static void main(String[] a) {
    final int n = Integer.parseInt(a[1]), hosts = Integer.parseInt(a[2]), commit = Integer.parseInt(a[3]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", n=" + n + ", hosts " + hosts + ", commit every " + commit);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE R TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE, n LONG) SHARDS 4");
    final long T0 = 1_700_000_000_000L, SPAN = 48L * 3600_000;
    final Random rnd = new Random(41);
    final List<S> all = new ArrayList<>(n);
    db.begin();
    long windowStart = 0;
    for (int i = 0; i < n; i++) {
      if (i % commit == 0)
        windowStart = (long) (rnd.nextDouble() * (SPAN - 3600_000));
      final String host = "h" + rnd.nextInt(hosts);
      long ts;
      if (!all.isEmpty() && rnd.nextInt(50) == 0) {
        final S prev = all.get(rnd.nextInt(all.size()));
        ts = prev.ts; // a repeated timestamp, possibly on another host
      } else
        ts = T0 + windowStart + (long) (rnd.nextDouble() * 3600_000);
      final S s = new S(host, ts, Math.round(rnd.nextDouble() * 1e6) / 1e3, i);
      all.add(s);
      db.command("sql", "INSERT INTO R SET ts = ?, host = ?, v = ?, n = ?", new java.util.Date(s.ts), s.host, s.v, s.n);
      if ((i + 1) % commit == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    check(db, all, hosts, T0, "before compaction");
    try (ResultSet rs = db.command("sql", "COMPACT TIMESERIES TYPE R")) {
      System.out.println("\nRESULT compaction: " + rs.next().toJSON());
    } catch (com.arcadedb.exception.CommandSQLParsingException e) {
      // builds before 26.10.1 have no COMPACT statement: the engine call it wraps
      try {
        ((com.arcadedb.schema.LocalTimeSeriesType) db.getSchema().getType("R")).getEngine().compactAll();
      } catch (Exception ex) {
        throw new RuntimeException(ex);
      }
      System.out.println("\nRESULT compaction: engine compactAll() (no COMPACT statement in this build)");
    }
    check(db, all, hosts, T0, "after compaction");
    db.close();
  }

  static void check(Database db, List<S> all, int hosts, long T0, String when) {
    int bad = 0, total = 0;
    final List<String> lines = new ArrayList<>();
    // 1. total count and sum(n)
    long sumN = 0;
    for (S s : all)
      sumN += s.n;
    bad += cmp(lines, "count(*) and sum(n)", one(db, "SELECT count(*) AS c, sum(n) AS s FROM R"), all.size() + "/" + sumN);
    total++;
    // 2. per host count, sum(n), max(v)
    final Map<String, long[]> per = new TreeMap<>();
    final Map<String, Double> maxV = new TreeMap<>();
    final Map<String, S> newest = new TreeMap<>(), oldest = new TreeMap<>();
    for (S s : all) {
      per.computeIfAbsent(s.host, k -> new long[2]);
      per.get(s.host)[0]++;
      per.get(s.host)[1] += s.n;
      maxV.merge(s.host, s.v, Math::max);
      newest.merge(s.host, s, (x, y) -> y.ts > x.ts || (y.ts == x.ts && y.n > x.n) ? y : x);
      oldest.merge(s.host, s, (x, y) -> y.ts < x.ts || (y.ts == x.ts && y.n < x.n) ? y : x);
    }
    final StringBuilder want = new StringBuilder();
    per.forEach((h, c) -> want.append(h).append(':').append(c[0]).append('/').append(c[1]).append('/').append(maxV.get(h)).append(' '));
    final StringBuilder got = new StringBuilder();
    try (ResultSet rs = db.query("sql", "SELECT host, count(*) AS c, sum(n) AS s, max(v) AS mv FROM R GROUP BY host ORDER BY host")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        got.append(r.<String>getProperty("host")).append(':').append(r.<Number>getProperty("c").longValue()).append('/')
            .append(r.<Number>getProperty("s").longValue()).append('/').append(r.<Number>getProperty("mv").doubleValue()).append(' ');
      }
    }
    bad += cmp(lines, "per host count/sum(n)/max(v)", got.toString(), want.toString());
    total++;
    // 3. hourly buckets
    final Map<Long, long[]> hourly = new TreeMap<>();
    for (S s : all) {
      final long hb = s.ts - Math.floorMod(s.ts, 3600_000L);
      hourly.computeIfAbsent(hb, k -> new long[2]);
      hourly.get(hb)[0]++;
      hourly.get(hb)[1] += s.n;
    }
    final StringBuilder wantH = new StringBuilder(), gotH = new StringBuilder();
    hourly.forEach((h, c) -> wantH.append(h).append(':').append(c[0]).append('/').append(c[1]).append(' '));
    try (ResultSet rs = db.query("sql", "SELECT ts.timeBucket('1h', ts) AS h, count(*) AS c, sum(n) AS s FROM R GROUP BY h ORDER BY h")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Object h = r.getProperty("h");
        final long hm = h instanceof java.util.Date d ? d.getTime() : h instanceof java.time.temporal.TemporalAccessor t ? toMillis(t) : ((Number) h).longValue();
        gotH.append(hm).append(':').append(r.<Number>getProperty("c").longValue()).append('/').append(r.<Number>getProperty("s").longValue()).append(' ');
      }
    }
    bad += cmp(lines, "hourly buckets count/sum(n)", gotH.toString(), wantH.toString());
    total++;
    // 4. ranges, all hosts and one host
    final Random r = new Random(5);
    for (int k = 0; k < 6; k++) {
      final long lo = T0 + (long) (r.nextDouble() * 40 * 3600_000), hi = lo + (long) (r.nextDouble() * 6 * 3600_000);
      final String host = "h" + r.nextInt(hosts);
      long c1 = 0, c2 = 0, s2 = 0;
      for (S s : all)
        if (s.ts >= lo && s.ts < hi) {
          c1++;
          if (s.host.equals(host)) {
            c2++;
            s2 += s.n;
          }
        }
      bad += cmp(lines, "range count [" + k + "]", one(db, "SELECT count(*) AS c FROM R WHERE ts >= ? AND ts < ?", new java.util.Date(lo), new java.util.Date(hi)),
          String.valueOf(c1));
      bad += cmp(lines, "range+host count/sum [" + k + "]",
          one(db, "SELECT count(*) AS c, sum(n) AS s FROM R WHERE host = ? AND ts >= ? AND ts < ?", host, new java.util.Date(lo), new java.util.Date(hi)),
          c2 + "/" + (c2 == 0 ? "null" : String.valueOf(s2)));
      total += 2;
    }
    // 5. newest and oldest point per host (ts, and n among equal ts is not defined, so compare ts only)
    for (String host : new String[] { "h0", "h" + (hosts / 2), "h" + (hosts - 1) }) {
      bad += cmp(lines, "newest ts " + host, tsOf(db, "SELECT ts FROM R WHERE host = ? ORDER BY ts DESC LIMIT 1", host), String.valueOf(newest.get(host).ts));
      bad += cmp(lines, "oldest ts " + host, tsOf(db, "SELECT ts FROM R WHERE host = ? ORDER BY ts ASC LIMIT 1", host), String.valueOf(oldest.get(host).ts));
      bad += cmp(lines, "max(ts) " + host, tsOf(db, "SELECT max(ts) AS ts FROM R WHERE host = ?", host), String.valueOf(newest.get(host).ts));
      total += 3;
    }
    // 6. the oldest point, other spellings: min(ts) per host, the first five per host, and the global oldest
    S globalOldest = null;
    for (S s : all)
      if (globalOldest == null || s.ts < globalOldest.ts)
        globalOldest = s;
    bad += cmp(lines, "global oldest ts (ORDER BY ts ASC LIMIT 1)", tsOf(db, "SELECT ts FROM R ORDER BY ts ASC LIMIT 1"), String.valueOf(globalOldest.ts));
    total++;
    for (String host : new String[] { "h0", "h" + (hosts / 2), "h" + (hosts - 1) }) {
      bad += cmp(lines, "min(ts) " + host, tsOf(db, "SELECT min(ts) AS ts FROM R WHERE host = ?", host), String.valueOf(oldest.get(host).ts));
      final List<Long> w = new ArrayList<>();
      for (S s : all)
        if (s.host.equals(host))
          w.add(s.ts);
      Collections.sort(w);
      final List<Long> g = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT ts FROM R WHERE host = ? ORDER BY ts ASC LIMIT 5", host)) {
        while (rs.hasNext()) {
          final Object o = rs.next().getProperty("ts");
          g.add(o instanceof java.util.Date d ? d.getTime() : toMillis((java.time.temporal.TemporalAccessor) o));
        }
      }
      bad += cmp(lines, "first five ts " + host, g.toString(), w.subList(0, 5).toString());
      final List<Long> g2 = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT ts FROM R WHERE host = ? ORDER BY ts ASC", host)) {
        while (rs.hasNext() && g2.size() < 5) {
          final Object o = rs.next().getProperty("ts");
          g2.add(o instanceof java.util.Date d ? d.getTime() : toMillis((java.time.temporal.TemporalAccessor) o));
        }
      }
      bad += cmp(lines, "first five ts, no LIMIT " + host, g2.toString(), w.subList(0, 5).toString());
      total += 3;
    }
    // 7. which caps go wrong, and does a residual filter (no cap pushed into the fetch) give the right row
    if (Boolean.getBoolean("caps")) {
      final List<Long> w0 = new ArrayList<>();
      for (S s : all)
        if (s.host.equals("h0"))
          w0.add(s.ts);
      Collections.sort(w0);
      final StringBuilder sb = new StringBuilder();
      for (int lim : new int[] { 1, 2, 3, 5, 10, 50 }) {
        final List<Long> g = new ArrayList<>();
        try (ResultSet rs = db.query("sql", "SELECT ts FROM R WHERE host = 'h0' ORDER BY ts ASC LIMIT " + lim)) {
          while (rs.hasNext()) {
            final Object o = rs.next().getProperty("ts");
            g.add(o instanceof java.util.Date d ? d.getTime() : toMillis((java.time.temporal.TemporalAccessor) o));
          }
        }
        sb.append("LIMIT ").append(lim).append(g.equals(w0.subList(0, lim)) ? " ok, " : " WRONG (first " + g.get(0) + "), ");
      }
      sb.append("residual filter LIMIT 1: ").append(tsOf(db, "SELECT ts FROM R WHERE host = 'h0' AND v >= 0 ORDER BY ts ASC LIMIT 1"));
      sb.append(", bare LIMIT 1 (no ORDER BY): ").append(tsOf(db, "SELECT ts FROM R WHERE host = 'h0' LIMIT 1"));
      sb.append("; want ").append(w0.get(0));
      lines.add("caps h0: " + sb);
    }
    System.out.printf("%nRESULT %s: %d of %d checks wrong%n", when, bad, total);
    for (String l : lines)
      System.out.println("\nRESULT   " + l);
  }

  static long toMillis(java.time.temporal.TemporalAccessor t) {
    if (t instanceof java.time.Instant i)
      return i.toEpochMilli();
    if (t instanceof java.time.LocalDateTime l)
      return l.toInstant(java.time.ZoneOffset.UTC).toEpochMilli();
    if (t instanceof java.time.ZonedDateTime z)
      return z.toInstant().toEpochMilli();
    return java.time.Instant.from(t).toEpochMilli();
  }

  static String tsOf(Database db, String q, Object... p) {
    try (ResultSet rs = db.query("sql", q, p)) {
      if (!rs.hasNext())
        return "none";
      final Object o = rs.next().getProperty("ts");
      return String.valueOf(o instanceof java.util.Date d ? d.getTime() : o instanceof java.time.temporal.TemporalAccessor t ? toMillis(t) : o);
    }
  }

  static String one(Database db, String q, Object... p) {
    try (ResultSet rs = db.query("sql", q, p)) {
      final Result r = rs.next();
      final Object c = r.getProperty("c");
      final String cs = String.valueOf(c == null ? null : ((Number) c).longValue());
      if (!r.hasProperty("s"))
        return cs;
      final Object s = r.getProperty("s");
      return cs + "/" + (s == null ? "null" : String.valueOf(((Number) s).longValue()));
    }
  }

  static int cmp(List<String> lines, String label, String got, String want) {
    if (got.equals(want))
      return 0;
    lines.add("WRONG " + label + ": got " + (got.length() > 160 ? got.substring(0, 160) + "..." : got) + " want "
        + (want.length() > 160 ? want.substring(0, 160) + "..." : want));
    return 1;
  }
}
