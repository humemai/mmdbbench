// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.function.*;
import java.util.stream.*;

/**
 * TsCrash DIR write [SEED] | TsCrash DIR verify LASTCOMMITTED: a TIMESERIES type with 2 shards is loaded in transactions of 500 samples (deterministic values), a compaction every
 * fifth batch and a flush of "COMMITTED k" to stdout after each commit; the harness kills the container with SIGKILL. verify reopens and checks: the count is a whole number of
 * batches, at least LASTCOMMITTED+1 of them, and the aggregates (count, sum, min, max, avg over DOUBLE with nulls, LONG, INTEGER, FLOAT) with field filters and ts windows equal a Java
 * brute force over exactly the batches present, as does the row fetch (no duplicate, no missing sample). After that it loads two more batches, compacts, and checks again.
 */
public class TsCrash {
  static final long T0 = 1_767_225_600_000L;
  static final int PER = 500;
  record Row(long ts, int host, Double dd, Float fd, long ll, int ii) { }

  static Row gen(final long id) {
    final int h = (int) (id % 4);
    return new Row(T0 + id * 1000L + h, h, id % 7 == 3 ? null : ((id * 37) % 400) / 4.0 - 20, id % 5 == 2 ? null : ((id * 13) % 64) / 8f - 2, id % 11 == 4 ? 0L : (id * 101L) % 1000 - 300, (int) ((id * 7) % 50) - 10);
  }

  static void batch(final Database db, final long k) {
    db.transaction(() -> {
      for (int j = 0; j < PER; j++) {
        final long id = k * PER + j;
        final Row r = gen(id);
        db.command("sql", "INSERT INTO T SET ts = ?, host = ?, dd = ?, fd = ?, ll = ?, ii = ?", r.ts, "h" + r.host, r.dd, r.fd, id % 11 == 4 ? null : (Object) r.ll, r.ii);
      }
    });
  }

  static long count(final Database db) { try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { return ((Number) rs.next().getProperty("c")).longValue(); } }

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[0] + "/crash");
    if (a[1].equals("write")) {
      final boolean fresh = !f.exists();
      final Database db = fresh ? f.create() : f.open();
      if (fresh) db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, fd FLOAT, ll LONG, ii INTEGER) SHARDS 2");
      final long c = count(db);
      if (c % PER != 0) { System.out.println("BAD resumed with a partial batch: " + c); System.out.flush(); System.exit(3); }
      long k = c / PER;
      System.out.println("START k=" + k); System.out.flush();
      while (true) {
        batch(db, k);
        System.out.println("COMMITTED " + k); System.out.flush();
        if (k % 5 == 4) { db.command("sql", "COMPACT TIMESERIES TYPE T"); System.out.println("COMPACTED " + k); System.out.flush(); }
        k++;
      }
    }
    final long last = Long.parseLong(a[2]);
    final Database db = f.open();
    int bad = 0;
    long c = count(db);
    final boolean whole = c % PER == 0;
    final long m = c / PER;
    if (!whole) System.out.println("INFO partial batch: " + (c - m * PER) + " samples of batch " + m + " present after the kill (that batch was never reported COMMITTED)");
    System.out.println((whole && m >= last + 1 && m <= last + 2 ? "ok  " : "BAD ") + "after kill: count " + c + " = " + m + " batches (last COMMITTED printed " + last + "), whole batches " + whole);
    if (!(whole && m >= last + 1 && m <= last + 2)) bad++;
    bad += verify(db, m, "after kill");
    for (long k = m; k < m + 2; k++) batch(db, k);
    bad += verify(db, m + 2, "after reopen + 2 batches");
    db.command("sql", "COMPACT TIMESERIES TYPE T");
    bad += verify(db, m + 2, "after reopen + 2 batches + compaction");
    db.close();
    System.out.println("BAD " + bad);
    System.exit(0);
  }

  record Filt(String sql, Predicate<Row> p) { }

  static int verify(final Database db, final long m, final String stage) {
    final List<Row> rows = new ArrayList<>();
    for (long id = 0; id < m * PER; id++) rows.add(gen(id));
    final long mid = T0 + (m * PER / 2) * 1000L, last = T0 + (m * PER - 1) * 1000L + 3;
    final List<String[]> wins = new ArrayList<>();
    wins.add(new String[] { "", "all" });
    wins.add(new String[] { "ts >= " + mid, "from mid" });
    wins.add(new String[] { "ts >= " + T0 + " AND ts <= " + (T0 + (PER - 1) * 1000L + 3), "first batch span" });
    wins.add(new String[] { "ts > " + (T0 + (m - 1) * PER * 1000L) + " AND ts <= " + last, "last batch span" });
    final List<Filt> fs = List.of(new Filt("", r -> true), new Filt("dd > 30", r -> r.dd != null && r.dd > 30), new Filt("ll BETWEEN -50 AND 50", r -> r.ll >= -50 && r.ll <= 50), new Filt("ii = 0", r -> r.ii == 0),
        new Filt("dd <= 10 AND ii >= 5", r -> r.dd != null && r.dd <= 10 && r.ii >= 5), new Filt("fd > 0.5", r -> r.fd != null && r.fd > 0.5), new Filt("host = 'h2' AND dd >= -20", r -> r.host == 2 && r.dd != null && r.dd >= -20));
    int bad = 0, n = 0;
    for (final String[] w : wins)
      for (final Filt ft : fs) {
        final long lo = w[0].isEmpty() ? Long.MIN_VALUE : 0;
        final String wh = w[0].isEmpty() ? (ft.sql.isEmpty() ? "" : " WHERE " + ft.sql) : " WHERE " + w[0] + (ft.sql.isEmpty() ? "" : " AND " + ft.sql);
        final Predicate<Row> wp = switch (w[1]) {
          case "all" -> r -> true;
          case "from mid" -> r -> r.ts >= mid;
          case "first batch span" -> r -> r.ts >= T0 && r.ts <= T0 + (PER - 1) * 1000L + 3;
          default -> r -> r.ts > T0 + (m - 1) * PER * 1000L && r.ts <= last;
        };
        final List<Row> in = rows.stream().filter(wp.and(ft.p)).toList();
        n++;
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, count(dd) AS cd, sum(dd) AS sd, min(dd) AS nd, max(dd) AS xd, avg(dd) AS ad, sum(ll) AS sl, min(ll) AS nl, max(ii) AS xi, sum(fd) AS sf, avg(fd) AS af FROM T" + wh)) {
          final Result r = rs.next();
          final List<Double> dds = in.stream().filter(x -> x.dd != null).map(x -> x.dd).toList();
          final List<Float> fds = in.stream().filter(x -> x.fd != null).map(x -> x.fd).toList();
          final boolean ok = eq(r.getProperty("c"), (long) in.size()) && eq(r.getProperty("cd"), (long) dds.size())
              && eq(r.getProperty("sd"), dds.isEmpty() ? null : dds.stream().mapToDouble(x -> x).sum()) && eq(r.getProperty("nd"), dds.stream().min(Double::compare).orElse(null))
              && eq(r.getProperty("xd"), dds.stream().max(Double::compare).orElse(null)) && eq(r.getProperty("ad"), dds.isEmpty() ? null : dds.stream().mapToDouble(x -> x).sum() / dds.size())
              && eq(r.getProperty("sl"), in.isEmpty() ? null : in.stream().mapToLong(x -> x.ll).sum()) && eq(r.getProperty("nl"), in.isEmpty() ? null : in.stream().mapToLong(x -> x.ll).min().getAsLong())
              && eq(r.getProperty("xi"), in.isEmpty() ? null : (long) in.stream().mapToInt(x -> x.ii).max().getAsInt()) && eq(r.getProperty("sf"), fds.isEmpty() ? null : fds.stream().mapToDouble(x -> x).sum())
              && eq(r.getProperty("af"), fds.isEmpty() ? null : fds.stream().mapToDouble(x -> x).sum() / fds.size());
          if (!ok) { bad++; System.out.println("BAD " + stage + " | " + w[1] + " | " + (ft.sql.isEmpty() ? "no filter" : ft.sql) + " | got " + r.toJSON() + " want n=" + in.size()); }
        } catch (final Exception e) { bad++; System.out.println("BAD " + stage + " | " + w[1] + " | " + ft.sql + " | EXC " + e); }
        if (w[1].equals("all") || w[1].equals("last batch span")) {
          try (ResultSet rs = db.query("sql", "SELECT ts, host FROM T" + wh)) {
            final List<String> got = new ArrayList<>(), exp = in.stream().map(x -> String.valueOf(x.ts)).collect(Collectors.toList());
            while (rs.hasNext()) { final Object t = rs.next().getProperty("ts"); got.add(t instanceof java.time.LocalDateTime d ? String.valueOf(d.toInstant(java.time.ZoneOffset.UTC).toEpochMilli()) : t instanceof Date d2 ? String.valueOf(d2.getTime()) : String.valueOf(((Number) t).longValue())); }
            Collections.sort(got); Collections.sort(exp);
            if (!got.equals(exp)) { bad++; System.out.println("BAD " + stage + " | rows " + w[1] + " | " + ft.sql + " | " + got.size() + " rows, want " + exp.size()); }
          } catch (final Exception e) { bad++; System.out.println("BAD " + stage + " | rows | EXC " + e); }
        }
      }
    System.out.println((bad == 0 ? "ok  " : "BAD ") + stage + ": " + n + " aggregate queries and row fetches over " + m * PER + " samples, " + bad + " differ");
    return bad;
  }

  static boolean eq(final Object got, final Object exp) {
    if (exp == null) return got == null;
    if (got == null) return false;
    if (exp instanceof Long l && (got instanceof Long || got instanceof Integer)) return ((Number) got).longValue() == l;
    final double e = ((Number) exp).doubleValue(), g = ((Number) got).doubleValue();
    return Math.abs(g - e) <= 1e-9 * Math.max(1, Math.abs(e));
  }
}
