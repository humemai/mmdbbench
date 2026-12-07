// REMOVE WHEN: see run.sh. TsFuzz: PR #10429 (TIMESERIES DELETE/TRUNCATE). Random sequences of appends, compactions, deletes (time ranges, tags, OR, IN, field predicates), truncates and reopens
// against a model kept in Java; after every step the rows and the aggregates must equal the model's. args: dbdir seedFrom seedTo steps
import com.arcadedb.database.*;
import com.arcadedb.engine.timeseries.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import java.time.*;
import java.util.*;
import java.util.function.Predicate;

public class TsFuzz {
  record Row(long ts, String host, String region, Double v, Integer n, String s, boolean b) {
    String key() { return ts + "|" + host + "|" + region + "|" + (v == null ? "null" : String.format("%.6f", v)) + "|" + n + "|" + s + "|" + b; }
  }
  static Database db; static DatabaseFactory F; static String path;
  static final long BASE = 1_700_000_000_000L;
  static final String[] HOSTS = {"h0", "h1", "h2", "h3", "h4"}, REG = {"eu", "us", "ap"}, SS = {"x", "y", "zz"};

  static long ms(Object o) {
    if (o instanceof Number n) return n.longValue();
    if (o instanceof Date d) return d.getTime();
    if (o instanceof Instant i) return i.toEpochMilli();
    if (o instanceof LocalDateTime l) return l.toInstant(ZoneOffset.UTC).toEpochMilli();
    if (o instanceof ZonedDateTime z) return z.toInstant().toEpochMilli();
    throw new IllegalStateException("ts type " + o.getClass());
  }
  static TimeSeriesEngine eng() { return ((LocalTimeSeriesType) db.getSchema().getType("M")).getEngine(); }

  static List<String> readAll() {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT ts, host, region, v, n, s, b FROM M")) {
      while (rs.hasNext()) { Result r = rs.next(); Number v = r.getProperty("v"), n = r.getProperty("n"); Object s = r.getProperty("s");
        out.add(new Row(ms(r.getProperty("ts")), r.getProperty("host"), r.getProperty("region"), v == null ? null : v.doubleValue(), n == null ? null : n.intValue(), s == null ? "" : s.toString(), Boolean.TRUE.equals(r.getProperty("b"))).key()); }
    }
    Collections.sort(out); return out;
  }

  public static void main(String[] a) throws Exception {
    path = a[0]; int s0 = Integer.parseInt(a[1]), s1 = Integer.parseInt(a[2]), steps = Integer.parseInt(a[3]);
    int fails = 0, refused = 0;
    for (int seed = s0; seed <= s1; seed++) {
      String p = path + "-" + seed; F = new DatabaseFactory(p); db = F.create();
      Random rnd = new Random(seed); int shards = new int[]{1, 3, 2}[seed % 3];
      db.command("sql", "CREATE TIMESERIES TYPE M TIMESTAMP ts TAGS (host STRING, region STRING) FIELDS (v DOUBLE, n INTEGER, s STRING, b BOOLEAN) SHARDS " + shards).close();
      List<Row> model = new ArrayList<>(); List<String> log = new ArrayList<>(); String bad = null;
      for (int step = 0; step < steps && bad == null; step++) {
        int op = rnd.nextInt(100); String desc;
        try {
          if (op < 35) { // append batch
            int rows = 1 + rnd.nextInt(rnd.nextBoolean() ? 20 : 300); long[] ts = new long[rows]; Object[][] c = new Object[6][rows]; long start = BASE + rnd.nextInt(400) * 1000L;
            for (int r = 0; r < rows; r++) {
              long t = start + (rnd.nextInt(10) < 8 ? r * 1000L : rnd.nextInt(600_000)); Row row = new Row(t, HOSTS[rnd.nextInt(5)], REG[rnd.nextInt(3)], rnd.nextInt(6) == 0 ? null : Math.round(rnd.nextDouble() * 1000) / 4.0, rnd.nextInt(6) == 0 ? null : rnd.nextInt(100), SS[rnd.nextInt(3)], rnd.nextBoolean());
              model.add(row); ts[r] = t; c[0][r] = row.host; c[1][r] = row.region; c[2][r] = row.v; c[3][r] = row.n; c[4][r] = row.s; c[5][r] = row.b;
            }
            eng().appendBatch(ts, c); desc = "append " + rows;
          } else if (op < 45) { eng().compactAll(); desc = "compact"; }
          else if (op < 50) { // single row sql insert
            Row row = new Row(BASE + rnd.nextInt(600) * 1000L, HOSTS[rnd.nextInt(5)], REG[rnd.nextInt(3)], rnd.nextInt(6) == 0 ? null : Math.round(rnd.nextDouble() * 1000) / 4.0, rnd.nextInt(6) == 0 ? null : rnd.nextInt(100), SS[rnd.nextInt(3)], rnd.nextBoolean());
            db.begin(); db.command("sql", "INSERT INTO M SET ts = " + row.ts + ", host = '" + row.host + "', region = '" + row.region + "', v = " + (row.v == null ? "null" : row.v) + ", n = " + (row.n == null ? "null" : row.n) + ", s = '" + row.s + "', b = " + row.b).close(); db.commit();
            model.add(row); desc = "insert " + row.key();
          } else if (op < 85) { // delete
            StringBuilder w = new StringBuilder(); List<Predicate<Row>> ps = new ArrayList<>(); String conj = rnd.nextInt(12) == 0 ? " OR " : " AND "; boolean or = conj.equals(" OR ");
            int k = 1 + rnd.nextInt(3);
            for (int i = 0; i < k; i++) {
              int kind = rnd.nextInt(10) < 8 ? new int[]{0,1,2,3,4,7}[rnd.nextInt(6)] : rnd.nextInt(12); String sq; Predicate<Row> pr; long t1 = BASE + rnd.nextInt(700) * 1000L, t2 = t1 + rnd.nextInt(300) * 1000L; String h = HOSTS[rnd.nextInt(5)], r2 = REG[rnd.nextInt(3)]; double x = rnd.nextInt(250); int nn = rnd.nextInt(100);
              switch (kind) {
                case 0 -> { sq = "ts >= " + t1 + " AND ts <= " + t2; pr = z -> z.ts >= t1 && z.ts <= t2; if (or) { sq = "(" + sq + ")"; } }
                case 1 -> { sq = "ts < " + t1; pr = z -> z.ts < t1; }
                case 2 -> { sq = "ts > " + t2; pr = z -> z.ts > t2; }
                case 3 -> { sq = "ts BETWEEN " + t1 + " AND " + t2; pr = z -> z.ts >= t1 && z.ts <= t2; }
                case 4 -> { sq = "host = '" + h + "'"; pr = z -> z.host.equals(h); }
                case 5 -> { sq = "host <> '" + h + "'"; pr = z -> !z.host.equals(h); }
                case 6 -> { sq = "host IN ['" + h + "', '" + HOSTS[rnd.nextInt(5)] + "']"; String sqF = sq; Set<String> set = new HashSet<>(); set.add(h); String h2 = sq.split("'")[3]; set.add(h2); pr = z -> set.contains(z.host); }
                case 7 -> { sq = "region = '" + r2 + "'"; pr = z -> z.region.equals(r2); }
                case 8 -> { sq = "v > " + x; pr = z -> z.v != null && z.v > x; }
                case 9 -> { sq = "n <= " + nn; pr = z -> z.n != null && z.n <= nn; }
                case 10 -> { String sv = SS[rnd.nextInt(3)]; sq = "s = '" + sv + "'"; pr = z -> z.s.equals(sv); }
                default -> { sq = "b = true"; pr = z -> z.b; }
              }
              if (i > 0) w.append(conj); w.append(sq); ps.add(pr);
            }
            Predicate<Row> all = z -> { boolean r = !or; for (Predicate<Row> q : ps) { boolean t = q.test(z); r = or ? (r || t) : (r && t); } return r; };
            long expected = model.stream().filter(all).count();
            long got;
            db.begin(); try (ResultSet rs = db.command("sql", "DELETE FROM M WHERE " + w)) { got = ((Number) rs.next().getProperty("count")).longValue(); } db.commit();
            model.removeIf(all); desc = "delete where " + w + " -> " + got + " (model " + expected + ")"; if (got != expected) bad = "delete count " + got + " != model " + expected;
          } else if (op < 88) { model.clear(); try (ResultSet rs = db.command("sql", "TRUNCATE TYPE M")) { while (rs.hasNext()) rs.next(); } desc = "truncate"; }
          else if (op < 94) { db.close(); db = F.open(); desc = "reopen"; }
          else { desc = "check"; }
          log.add(desc);
          // check rows
          List<String> want = new ArrayList<>(); for (Row r : model) want.add(r.key()); Collections.sort(want);
          List<String> got = readAll();
          if (bad == null && !want.equals(got)) {
            List<String> missing = new ArrayList<>(want), extra = new ArrayList<>(got); for (String g : got) missing.remove(g); for (String w2 : want) extra.remove(w2);
            bad = "rows differ: model=" + want.size() + " engine=" + got.size() + " missing(first 3)=" + missing.subList(0, Math.min(3, missing.size())) + " extra(first 3)=" + extra.subList(0, Math.min(3, extra.size()));
          }
          // aggregates over a random window
          long lo = BASE + rnd.nextInt(700) * 1000L, hi = lo + rnd.nextInt(500) * 1000L;
          if (bad == null) {
            List<Row> win = model.stream().filter(z -> z.ts >= lo && z.ts <= hi).toList();
            try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(v) AS sv, min(ts) AS mn, max(ts) AS mx, avg(n) AS an, min(v) AS minv, max(n) AS maxn, count(v) AS cv FROM M WHERE ts >= " + lo + " AND ts <= " + hi)) {
              Result r = rs.next(); long c = ((Number) r.getProperty("c")).longValue();
              double sv = win.stream().filter(z -> z.v != null).mapToDouble(z -> z.v).sum(); long cv = win.stream().filter(z -> z.v != null).count();
              String e = null;
              if (c != win.size()) e = "count " + c + " vs " + win.size();
              else if (cv != ((Number) r.getProperty("cv")).longValue()) e = "count(v) " + r.getProperty("cv") + " vs " + cv;
              else if (cv > 0 && Math.abs(((Number) r.getProperty("sv")).doubleValue() - sv) > 1e-6 * Math.max(1, Math.abs(sv))) e = "sum(v) " + r.getProperty("sv") + " vs " + sv;
              else if (!win.isEmpty() && r.getProperty("mn") != null && ms(r.getProperty("mn")) != win.stream().mapToLong(z -> z.ts).min().getAsLong()) e = "min(ts) " + r.getProperty("mn");
              else if (!win.isEmpty() && r.getProperty("mx") != null && ms(r.getProperty("mx")) != win.stream().mapToLong(z -> z.ts).max().getAsLong()) e = "max(ts) " + r.getProperty("mx");
              else if (win.stream().anyMatch(z -> z.n != null) && Math.abs(((Number) r.getProperty("an")).doubleValue() - win.stream().filter(z -> z.n != null).mapToInt(z -> z.n).average().getAsDouble()) > 1e-9) e = "avg(n) " + r.getProperty("an");
              else if (win.stream().anyMatch(z -> z.v != null) && ((Number) r.getProperty("minv")).doubleValue() != win.stream().filter(z -> z.v != null).mapToDouble(z -> z.v).min().getAsDouble()) e = "min(v) " + r.getProperty("minv");
              else if (win.stream().anyMatch(z -> z.n != null) && ((Number) r.getProperty("maxn")).intValue() != win.stream().filter(z -> z.n != null).mapToInt(z -> z.n).max().getAsInt()) e = "max(n) " + r.getProperty("maxn");
              if (e != null) bad = "aggregate window [" + lo + "," + hi + "]: " + e;
            }
            if (bad == null) { // group by host, whole range
              Map<String, Long> want2 = new TreeMap<>(); for (Row z : model) want2.merge(z.host, 1L, Long::sum); Map<String, Long> got2 = new TreeMap<>();
              try (ResultSet rs = db.query("sql", "SELECT host, count(*) AS c FROM M GROUP BY host")) { while (rs.hasNext()) { Result r = rs.next(); got2.put(r.getProperty("host"), ((Number) r.getProperty("c")).longValue()); } }
              if (!want2.equals(got2)) bad = "group by host " + got2 + " vs model " + want2;
            }
          }
        } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); if (String.valueOf(e.getMessage()).startsWith("Cannot DELETE from the TIMESERIES")) { log.add("refused delete"); refused++; continue; } bad = "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; log.add("exception at step"); }
        if (bad != null) { fails++; System.out.println("SEED " + seed + " shards=" + shards + " step " + step + " FAIL " + bad); int from = Math.max(0, log.size() - 6); for (String l : log.subList(from, log.size())) System.out.println("     " + l); }
      }
      if (bad == null) System.out.println("SEED " + seed + " shards=" + shards + " OK steps=" + steps + " rows=" + model.size());
      db.close(); F.close();
    }
    System.out.println("TOTAL fails=" + fails + " refused-deletes=" + refused);
  }
}
