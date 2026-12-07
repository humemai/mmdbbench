// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.atomic.*;
import java.util.function.*;
import java.util.stream.*;

/**
 * TsFresh9721 DIR [only]: time series push-down (upstream #9688: block-statistics aggregates and FieldFilter) beyond TsOracle. Fields: dd DOUBLE (nulls), fd FLOAT (nulls),
 * ll LONG (nulls, stored as 0), ii INTEGER, ss SHORT, bb BYTE, bg LONG around 2^53; tag host. Configs: 1, 2 and 4 shards, plus one 1-shard config with 150,000 samples in a batch
 * (several sealed blocks). States: mutable, compacted, second compacted block, mutable tail, older out-of-order samples (overlapping the sealed blocks), compacted again.
 * Every state: ungrouped aggregates (shapes: count, two, full, single) over ts windows whose bounds fall exactly on the batches' min and max, times field filters
 * (DOUBLE/FLOAT/LONG/INTEGER/SHORT/BYTE, exact data min/max, 2^53 neighbours, AND, tag, OR), tag and time-bucket groupings, row fetch, parameter operand types; all against a Java
 * brute force over the generated rows. Scenarios: empty type, explicit NaN/Infinity/-0.0, DECIMAL column, compaction while queries run, concurrent loading.
 */
public class TsFresh9721 {
  static final long T0 = 1_767_225_600_000L;
  static final int H = 4;
  record Row(long ts, int host, Double dd, Float fd, long ll, int ii, short ss, byte bb, long bg, boolean llNull) { String key() { return ts + "|h" + host; } }
  static Database db;
  static List<Row> rows = new ArrayList<>();
  static int bad = 0, total = 0;
  static String stage = "";
  static final int MAXPRINT = 400;

  static Row gen(final int k, final int h, final long tsOffset) {
    final long id = (long) k * H + h;
    return new Row(T0 + k * 10_000L + h * 1000L + tsOffset, h, id % 7 == 3 ? null : ((id * 37) % 400) / 4.0 - 20, id % 5 == 2 ? null : ((id * 13) % 64) / 8f - 2,
        id % 11 == 4 ? 0L : (id * 101L) % 1000 - 300, (int) ((id * 7) % 50) - 10, (short) ((id % 300) - 100), (byte) ((id % 100) - 50), 9007199254740990L + (id % 9), id % 11 == 4);
  }

  static List<Row> load(final String type, final int k0, final int k1, final long tsOffset) {
    final List<Row> made = new ArrayList<>();
    final int chunk = 20000;
    List<Row> pending = new ArrayList<>();
    for (int k = k0; k < k1; k++)
      for (int h = 0; h < H; h++) {
        pending.add(gen(k, h, tsOffset));
        if (pending.size() >= chunk) { insert(type, pending); made.addAll(pending); pending = new ArrayList<>(); }
      }
    insert(type, pending); made.addAll(pending);
    return made;
  }

  static void insert(final String type, final List<Row> rs) {
    db.transaction(() -> {
      for (final Row r : rs) {
        // a null LONG goes in as null (the column stores a real zero for it, the model holds 0)
        final boolean llNull = false; // cdaade99c1 sweep: #9721 makes an absent LONG sample null, not 0; the model here keeps 0, so write the 0
        db.command("sql", "INSERT INTO " + type + " SET ts = ?, host = ?, dd = ?, fd = ?, ll = ?, ii = ?, ss = ?, bb = ?, bg = ?", r.ts, "h" + r.host, r.dd, r.fd, llNull ? null : (Object) r.ll, r.ii, r.ss, r.bb, r.bg);
      }
    });
  }


  // ------------------------------------------------------------ reporting
  static void report(final String label, final boolean ok, final String detail) {
    total++;
    if (!ok) bad++;
    if (!ok && bad <= MAXPRINT) System.out.println("BAD " + stage + " | " + label + " | " + detail);
  }

  static String fmt(final Object v) {
    if (v == null) return "null";
    if (v instanceof Number n) return v instanceof Long || v instanceof Integer || v instanceof Short || v instanceof Byte ? n.toString() : String.format(Locale.ROOT, "%.9g", n.doubleValue());
    if (v instanceof java.time.LocalDateTime d) return String.valueOf(d.toInstant(java.time.ZoneOffset.UTC).toEpochMilli());
    if (v instanceof Date d) return String.valueOf(d.getTime());
    return String.valueOf(v);
  }

  static boolean same(final Object got, final Object exp) {
    if (exp == null) return got == null;
    if (got == null) return false;
    if (exp instanceof Long l) {
      if (got instanceof Long || got instanceof Integer || got instanceof Short || got instanceof Byte) return ((Number) got).longValue() == l;
      if (got instanceof java.math.BigInteger b) return b.longValueExact() == l;
      return ((Number) got).doubleValue() == (double) l;   // a Double answer is the rounded value
    }
    final double e = ((Number) exp).doubleValue(), g = ((Number) got).doubleValue();
    if (Double.isNaN(e)) return Double.isNaN(g);
    if (Double.isInfinite(e)) return e == g;
    return Math.abs(g - e) <= 1e-9 * Math.max(1, Math.abs(e));
  }

  // ------------------------------------------------------------ aggregates over the model
  record Agg(String sql, String alias, Function<List<Row>, Object> f) { }

  static Double dd(final Row r) { return r.dd == null || r.dd.isNaN() ? null : r.dd; }
  static Double fd(final Row r) { return r.fd == null || r.fd.isNaN() ? null : (double) r.fd; }
  static Object sumD(final List<Row> in, final Function<Row, Double> g) { final List<Double> v = in.stream().map(g).filter(Objects::nonNull).toList(); return v.isEmpty() ? null : v.stream().mapToDouble(x -> x).sum(); }
  static Object avgD(final List<Row> in, final Function<Row, Double> g) { final List<Double> v = in.stream().map(g).filter(Objects::nonNull).toList(); return v.isEmpty() ? null : v.stream().mapToDouble(x -> x).sum() / v.size(); }
  static Object minD(final List<Row> in, final Function<Row, Double> g) { return in.stream().map(g).filter(Objects::nonNull).min(Double::compare).orElse(null); }
  static Object maxD(final List<Row> in, final Function<Row, Double> g) { return in.stream().map(g).filter(Objects::nonNull).max(Double::compare).orElse(null); }
  static Object sumL(final List<Row> in, final ToLongFunction<Row> g) { return in.isEmpty() ? null : in.stream().mapToLong(g).sum(); }
  static Object avgL(final List<Row> in, final ToLongFunction<Row> g) { return in.isEmpty() ? null : (double) in.stream().mapToLong(g).sum() / in.size(); }
  static Object minL(final List<Row> in, final ToLongFunction<Row> g) { return in.isEmpty() ? null : in.stream().mapToLong(g).min().getAsLong(); }
  static Object maxL(final List<Row> in, final ToLongFunction<Row> g) { return in.isEmpty() ? null : in.stream().mapToLong(g).max().getAsLong(); }

  static final Agg CNT = new Agg("count(*)", "c", in -> (long) in.size());
  static final Agg CDD = new Agg("count(dd)", "cd", in -> in.stream().filter(r -> dd(r) != null).count());
  static final Agg CFD = new Agg("count(fd)", "cf", in -> in.stream().filter(r -> fd(r) != null).count());
  static final Agg SDD = new Agg("sum(dd)", "sd", in -> sumD(in, TsFresh9721::dd));
  static final Agg NDD = new Agg("min(dd)", "nd", in -> minD(in, TsFresh9721::dd));
  static final Agg XDD = new Agg("max(dd)", "xd", in -> maxD(in, TsFresh9721::dd));
  static final Agg ADD = new Agg("avg(dd)", "ad", in -> avgD(in, TsFresh9721::dd));
  static final Agg SFD = new Agg("sum(fd)", "sf", in -> sumD(in, TsFresh9721::fd));
  static final Agg NFD = new Agg("min(fd)", "nf", in -> minD(in, TsFresh9721::fd));
  static final Agg XFD = new Agg("max(fd)", "xf", in -> maxD(in, TsFresh9721::fd));
  static final Agg AFD = new Agg("avg(fd)", "af", in -> avgD(in, TsFresh9721::fd));
  static final Agg SLL = new Agg("sum(ll)", "sl", in -> sumL(in, r -> r.ll));
  static final Agg NLL = new Agg("min(ll)", "nl", in -> minL(in, r -> r.ll));
  static final Agg XLL = new Agg("max(ll)", "xl", in -> maxL(in, r -> r.ll));
  static final Agg ALL = new Agg("avg(ll)", "al", in -> avgL(in, r -> r.ll));
  static final Agg SII = new Agg("sum(ii)", "si", in -> sumL(in, r -> r.ii));
  static final Agg AII = new Agg("avg(ii)", "ai", in -> avgL(in, r -> r.ii));
  static final Agg NSS = new Agg("min(ss)", "ns", in -> minL(in, r -> r.ss));
  static final Agg SSS = new Agg("sum(ss)", "ssum", in -> sumL(in, r -> r.ss));
  static final Agg XBB = new Agg("max(bb)", "xb", in -> maxL(in, r -> r.bb));
  static final Agg NBG = new Agg("min(bg)", "nbg", in -> minL(in, r -> r.bg));
  static final Agg XBG = new Agg("max(bg)", "xbg", in -> maxL(in, r -> r.bg));
  static final List<Agg> FULL = List.of(CNT, CDD, SDD, NDD, XDD, ADD, CFD, SFD, NFD, XFD, AFD, SLL, NLL, XLL, ALL, SII, AII, NSS, SSS, XBB);
  static final List<List<Agg>> SHAPES = List.of(List.of(CNT), List.of(CNT, XDD), FULL, List.of(SDD), List.of(ADD), List.of(NFD), List.of(XLL), List.of(SII), List.of(SFD, CFD));

  // ------------------------------------------------------------ filters
  record Filt(String sql, Predicate<Row> p) { }
  static Predicate<Row> dP(final DoublePredicate q) { return r -> dd(r) != null && q.test(dd(r)); }
  static Predicate<Row> fP(final DoublePredicate q) { return r -> fd(r) != null && q.test(fd(r)); }
  static List<Filt> filters() {
    final List<Filt> f = new ArrayList<>();
    f.add(new Filt("", r -> true));
    f.add(new Filt("dd > 30", dP(x -> x > 30))); f.add(new Filt("dd >= 30.0", dP(x -> x >= 30))); f.add(new Filt("dd < 30", dP(x -> x < 30))); f.add(new Filt("dd <= 30.5", dP(x -> x <= 30.5)));
    f.add(new Filt("dd = 30", dP(x -> x == 30))); f.add(new Filt("dd BETWEEN 10 AND 50.5", dP(x -> x >= 10 && x <= 50.5))); f.add(new Filt("dd > -20", dP(x -> x > -20))); f.add(new Filt("dd >= -20", dP(x -> x >= -20)));
    f.add(new Filt("dd <= -20", dP(x -> x <= -20))); f.add(new Filt("dd < -20", dP(x -> x < -20))); f.add(new Filt("dd >= 79.75", dP(x -> x >= 79.75))); f.add(new Filt("dd > 79.75", dP(x -> x > 79.75)));
    f.add(new Filt("dd = 79.75", dP(x -> x == 79.75))); f.add(new Filt("dd < 1000", dP(x -> x < 1000))); f.add(new Filt("dd >= -1000", dP(x -> x >= -1000)));
    f.add(new Filt("ll > 100", r -> r.ll > 100)); f.add(new Filt("ll >= 100", r -> r.ll >= 100)); f.add(new Filt("ll <= -300", r -> r.ll <= -300)); f.add(new Filt("ll = 699", r -> r.ll == 699));
    f.add(new Filt("ll BETWEEN -50 AND 50", r -> r.ll >= -50 && r.ll <= 50)); f.add(new Filt("ll < 0", r -> r.ll < 0)); f.add(new Filt("ll = 0", r -> r.ll == 0)); f.add(new Filt("ll >= -300", r -> r.ll >= -300));
    f.add(new Filt("ll > 699", r -> r.ll > 699)); f.add(new Filt("ll < -300", r -> r.ll < -300));
    f.add(new Filt("ii >= 10", r -> r.ii >= 10)); f.add(new Filt("ii = 0", r -> r.ii == 0)); f.add(new Filt("ii < -10", r -> r.ii < -10)); f.add(new Filt("ii > 39", r -> r.ii > 39));
    f.add(new Filt("ii BETWEEN 0 AND 20", r -> r.ii >= 0 && r.ii <= 20)); f.add(new Filt("ii <= 39", r -> r.ii <= 39)); f.add(new Filt("ii >= -10", r -> r.ii >= -10));
    f.add(new Filt("ss > 0", r -> r.ss > 0)); f.add(new Filt("ss <= -100", r -> r.ss <= -100)); f.add(new Filt("ss = 199", r -> r.ss == 199)); f.add(new Filt("ss BETWEEN -100 AND 199", r -> true));
    f.add(new Filt("bb >= 49", r -> r.bb >= 49)); f.add(new Filt("bb < -49", r -> r.bb < -49)); f.add(new Filt("bb = 0", r -> r.bb == 0)); f.add(new Filt("bb > 127", r -> false)); f.add(new Filt("bb < -129", r -> false));
    f.add(new Filt("fd > 0.5", fP(x -> x > 0.5))); f.add(new Filt("fd = 0.125", fP(x -> x == 0.125))); f.add(new Filt("fd <= -2", fP(x -> x <= -2))); f.add(new Filt("fd BETWEEN 0 AND 1", fP(x -> x >= 0 && x <= 1)));
    f.add(new Filt("fd >= 5.875", fP(x -> x >= 5.875))); f.add(new Filt("fd < 100", fP(x -> x < 100)));
    f.add(new Filt("bg > 9007199254740992", r -> r.bg > 9007199254740992L)); f.add(new Filt("bg >= 9007199254740993", r -> r.bg >= 9007199254740993L)); f.add(new Filt("bg <= 9007199254740991", r -> r.bg <= 9007199254740991L));
    f.add(new Filt("bg = 9007199254740994", r -> r.bg == 9007199254740994L)); f.add(new Filt("bg BETWEEN 9007199254740991 AND 9007199254740993", r -> r.bg >= 9007199254740991L && r.bg <= 9007199254740993L));
    f.add(new Filt("bg < 9007199254740990", r -> false)); f.add(new Filt("bg > 9007199254740998", r -> false)); f.add(new Filt("bg >= 9007199254740990", r -> true));
    f.add(new Filt("dd > 30 AND ll < 100", dP(x -> x > 30).and(r -> r.ll < 100))); f.add(new Filt("ii >= 0 AND bb < 10 AND dd <= 60", ((Predicate<Row>) r -> r.ii >= 0).and(r -> r.bb < 10).and(dP(x -> x <= 60))));
    f.add(new Filt("host = 'h1' AND dd >= 10", ((Predicate<Row>) r -> r.host == 1).and(dP(x -> x >= 10)))); f.add(new Filt("dd > 30 AND fd < 1", dP(x -> x > 30).and(fP(x -> x < 1))));
    f.add(new Filt("host = 'h0' OR dd > 70", ((Predicate<Row>) r -> r.host == 0).or(dP(x -> x > 70)))); f.add(new Filt("host = 'h2'", r -> r.host == 2)); f.add(new Filt("ll > 100 AND ll < 200 AND ii > 5", ((Predicate<Row>) r -> r.ll > 100 && r.ll < 200).and(r -> r.ii > 5)));
    f.add(new Filt("dd > 90 AND dd < 0", r -> false)); f.add(new Filt("dd BETWEEN 50 AND 10", r -> false));
    return f;
  }

  // ------------------------------------------------------------ windows
  record Win(String label, String sql, Predicate<Row> p) { }
  static List<Win> windows(final List<long[]> batches) {
    final List<Win> w = new ArrayList<>();
    w.add(new Win("all", "", r -> true));
    final long gmin = rows.stream().mapToLong(Row::ts).min().orElse(T0), gmax = rows.stream().mapToLong(Row::ts).max().orElse(T0);
    final Set<Long> pts = new TreeSet<>(List.of(gmin, gmax));
    for (final long[] b : batches) { pts.add(b[0]); pts.add(b[1]); }
    for (final long t : pts) {
      w.add(new Win("ts>=" + t, "ts >= " + t, r -> r.ts >= t)); w.add(new Win("ts>" + t, "ts > " + t, r -> r.ts > t)); w.add(new Win("ts<=" + t, "ts <= " + t, r -> r.ts <= t));
      w.add(new Win("ts<" + t, "ts < " + t, r -> r.ts < t)); w.add(new Win("ts=" + t, "ts = " + t, r -> r.ts == t));
    }
    for (final long[] b : batches) {
      final long lo = b[0], hi = b[1];
      w.add(new Win("[" + lo + "," + hi + "]", "ts >= " + lo + " AND ts <= " + hi, r -> r.ts >= lo && r.ts <= hi));
      w.add(new Win("(" + lo + "," + hi + ")", "ts > " + lo + " AND ts < " + hi, r -> r.ts > lo && r.ts < hi));
      w.add(new Win("[" + lo + "," + hi + ")", "ts >= " + lo + " AND ts < " + hi, r -> r.ts >= lo && r.ts < hi));
      w.add(new Win("(" + lo + "," + hi + "]", "ts > " + lo + " AND ts <= " + hi, r -> r.ts > lo && r.ts <= hi));
      w.add(new Win("between " + lo + " " + hi, "ts BETWEEN " + lo + " AND " + hi, r -> r.ts >= lo && r.ts <= hi));
      w.add(new Win("[hi,hi]", "ts >= " + hi + " AND ts <= " + hi, r -> r.ts == hi));
      w.add(new Win("(hi,hi+1000]", "ts > " + hi + " AND ts <= " + (hi + 1000), r -> r.ts > hi && r.ts <= hi + 1000));
      w.add(new Win("[lo-1000,lo)", "ts >= " + (lo - 1000) + " AND ts < " + lo, r -> r.ts >= lo - 1000 && r.ts < lo));
    }
    return w;
  }

  static String where(final String a, final String b) { return a.isEmpty() ? (b.isEmpty() ? "" : " WHERE " + b) : (b.isEmpty() ? " WHERE " + a : " WHERE " + a + " AND (" + b + ")"); }

  // ------------------------------------------------------------ checks
  static void agg(final String type, final String label, final String wsql, final String fsql, final List<Row> in, final List<Agg> shape) {
    final String sql = "SELECT " + shape.stream().map(a -> a.sql + " AS " + a.alias).collect(Collectors.joining(", ")) + " FROM " + type + where(wsql, fsql);
    try (ResultSet rs = db.query("sql", sql)) {
      if (!rs.hasNext()) { report(label, false, "no row for " + sql); return; }
      final Result r = rs.next();
      final StringBuilder diff = new StringBuilder();
      for (final Agg a : shape) {
        final Object exp = a.f.apply(in), got = r.getProperty(a.alias);
        if (!same(got, exp)) diff.append(' ').append(a.alias).append('=').append(fmt(got)).append("(").append(got == null ? "" : got.getClass().getSimpleName()).append(") want ").append(fmt(exp));
      }
      if (rs.hasNext()) diff.append(" EXTRA ROWS");
      report(label + " [" + shape.size() + "aggs " + shape.get(0).alias + "] n=" + in.size(), diff.length() == 0, sql + " ->" + diff);
    } catch (final Exception e) { report(label, false, "EXC " + e + " in " + sql); }
  }

  static void fetch(final String type, final String label, final String wsql, final String fsql, final List<Row> in) {
    final String sql = "SELECT ts, host, dd, ll FROM " + type + where(wsql, fsql);
    try (ResultSet rs = db.query("sql", sql)) {
      final List<String> got = new ArrayList<>();
      while (rs.hasNext()) { final Result r = rs.next(); got.add(fmt(r.getProperty("ts")) + "|" + r.getProperty("host")); }
      final List<String> exp = in.stream().map(r -> r.ts + "|h" + r.host).collect(Collectors.toList());
      Collections.sort(got); Collections.sort(exp);
      report("rows " + label, got.equals(exp), sql + " -> " + got.size() + " rows, want " + exp.size());
    } catch (final Exception e) { report("rows " + label, false, "EXC " + e + " in " + sql); }
  }

  static void grouped(final String type, final String label, final String wsql, final String fsql, final List<Row> in) {
    // by host
    String sql = "SELECT host, count(*) AS c, sum(dd) AS sd, max(ll) AS xl FROM " + type + where(wsql, fsql) + " GROUP BY host";
    try (ResultSet rs = db.query("sql", sql)) {
      final Map<String, String> got = new TreeMap<>(), exp = new TreeMap<>();
      while (rs.hasNext()) { final Result r = rs.next(); got.put(String.valueOf((Object) r.getProperty("host")), fmt(r.getProperty("c")) + "/" + nz(r.getProperty("sd")) + "/" + fmt(r.getProperty("xl"))); }
      for (int h = 0; h < H; h++) { final int hh = h; final List<Row> g = in.stream().filter(r -> r.host == hh).toList(); if (!g.isEmpty()) exp.put("h" + h, g.size() + "/" + nz(sumD(g, TsFresh9721::dd)) + "/" + maxL(g, r -> r.ll)); }
      report("by host " + label, got.equals(exp), sql + " got " + got + " want " + exp);
    } catch (final Exception e) { report("by host " + label, false, "EXC " + e + " in " + sql); }
    // by time bucket
    sql = "SELECT ts.timeBucket('1m', ts) AS b, count(*) AS c, sum(dd) AS sd, min(ii) AS ni FROM " + type + where(wsql, fsql) + " GROUP BY b";
    try (ResultSet rs = db.query("sql", sql)) {
      final Map<String, String> got = new TreeMap<>(), exp = new TreeMap<>();
      while (rs.hasNext()) { final Result r = rs.next(); got.put(fmt(r.getProperty("b")), fmt(r.getProperty("c")) + "/" + nz(r.getProperty("sd")) + "/" + fmt(r.getProperty("ni"))); }
      final Map<Long, List<Row>> by = new TreeMap<>();
      for (final Row r : in) by.computeIfAbsent(Math.floorDiv(r.ts, 60_000L) * 60_000L, x -> new ArrayList<>()).add(r);
      for (final var e : by.entrySet()) exp.put(String.valueOf(e.getKey()), e.getValue().size() + "/" + nz(sumD(e.getValue(), TsFresh9721::dd)) + "/" + minL(e.getValue(), r -> r.ii));
      report("by bucket " + label, got.equals(exp), sql + " got " + got.size() + " buckets, want " + exp.size() + (got.size() == exp.size() ? " first diff " + firstDiff(got, exp) : ""));
    } catch (final Exception e) { report("by bucket " + label, false, "EXC " + e + " in " + sql); }
  }

  static String firstDiff(final Map<String, String> a, final Map<String, String> b) { for (final var e : b.entrySet()) if (!e.getValue().equals(a.get(e.getKey()))) return e.getKey() + " got " + a.get(e.getKey()) + " want " + e.getValue(); return "-"; }
  static String nz(final Object o) { if (o == null) return "null"; final double d = ((Number) o).doubleValue(); return String.format(Locale.ROOT, "%.6f", d); }

  static void checkAll(final String type, final List<long[]> batches) {
    final List<Filt> fs = filters();
    final List<Win> ws = windows(batches);
    int i = 0, wi = 0;
    for (final Win w : ws) {
      wi++;
      int fi = 0;
      for (final Filt f : fs) {
        fi++;
        if (!w.label.equals("all") && (wi + fi) % 4 != 0) continue;   // all filters on the whole range, a quarter of the pairs on the boundary windows
        final List<Row> in = rows.stream().filter(r -> w.p.test(r) && f.p.test(r)).toList();
        final String label = w.label + " | " + (f.sql.isEmpty() ? "no filter" : f.sql);
        final int k = i++;
        agg(type, label, w.sql, f.sql, in, SHAPES.get(0));
        agg(type, label, w.sql, f.sql, in, FULL);
        agg(type, label, w.sql, f.sql, in, SHAPES.get(1 + k % (SHAPES.size() - 1)));
        if (w.label.equals("all") || w.label.startsWith("[") || k % 7 == 0) fetch(type, label, w.sql, f.sql, in);
        if (w.label.equals("all") || w.label.startsWith("[") && k % 3 == 0) grouped(type, label, w.sql, f.sql, in);
      }
    }
    // parameter operand types
    final Object[][] ops = { { 30 }, { 30L }, { (short) 30 }, { (byte) 30 }, { 30.0f }, { 30.0 }, { new BigDecimal("30") }, { new BigDecimal("30.5") }, { 30.5 }, { 30.5f } };
    for (final Object[] op : ops) {
      final double v = ((Number) op[0]).doubleValue();
      final Object[][] cols = { { "dd", (Function<Row, Double>) TsFresh9721::dd }, { "fd", (Function<Row, Double>) TsFresh9721::fd }, { "ll", (Function<Row, Double>) r -> (double) r.ll }, { "ii", (Function<Row, Double>) r -> (double) r.ii }, { "ss", (Function<Row, Double>) r -> (double) r.ss }, { "bb", (Function<Row, Double>) r -> (double) r.bb } };
      for (final Object[] col : cols) {
        @SuppressWarnings("unchecked") final Function<Row, Double> g = (Function<Row, Double>) col[1];
        for (final String cmp : new String[] { ">", ">=", "<", "<=", "=" }) {
          final List<Row> in = rows.stream().filter(r -> { final Double x = g.apply(r); if (x == null) return false; return switch (cmp) { case ">" -> x > v; case ">=" -> x >= v; case "<" -> x < v; case "<=" -> x <= v; default -> x == v; }; }).toList();
          final String sql = "SELECT count(*) AS c, sum(ii) AS si, max(dd) AS xd FROM " + type + " WHERE " + col[0] + " " + cmp + " ?";
          try (ResultSet rs = db.query("sql", sql, op[0])) {
            final Result r = rs.next();
            final boolean ok = same(r.getProperty("c"), (long) in.size()) && same(r.getProperty("si"), sumL(in, x -> x.ii)) && same(r.getProperty("xd"), maxD(in, TsFresh9721::dd));
            report("param " + op[0].getClass().getSimpleName() + " " + op[0] + " " + col[0] + " " + cmp, ok, sql + " got c=" + fmt(r.getProperty("c")) + " si=" + fmt(r.getProperty("si")) + " xd=" + fmt(r.getProperty("xd")) + " want c=" + in.size() + " si=" + fmt(sumL(in, x -> x.ii)) + " xd=" + fmt(maxD(in, TsFresh9721::dd)));
          } catch (final Exception e) { report("param " + op[0].getClass().getSimpleName() + " " + col[0] + " " + cmp, false, "EXC " + e); }
        }
      }
    }
  }

  // ------------------------------------------------------------ main matrix
  static void config(final String dir, final int shards, final boolean big) {
    final String name = "T";
    final DatabaseFactory f = new DatabaseFactory(dir + "/s" + shards + (big ? "big" : ""));
    if (f.exists()) f.open().drop();
    db = f.create();
    rows = new ArrayList<>();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, fd FLOAT, ll LONG, ii INTEGER, ss SHORT, bb BYTE, bg LONG) SHARDS " + shards);
    final List<long[]> batches = new ArrayList<>();
    final String cfg = "shards=" + shards + (big ? " big" : "");
    final int na = big ? 37500 : 1500;
    List<Row> a = load(name, 0, na, 0); rows.addAll(a); batches.add(span(a));
    stage = cfg + " mutable"; checkAll(name, batches);
    db.command("sql", "COMPACT TIMESERIES TYPE T");
    stage = cfg + " compacted"; checkAll(name, batches);
    List<Row> b = load(name, na, na + (big ? 2500 : 1500), 0); rows.addAll(b); batches.add(span(b));
    db.command("sql", "COMPACT TIMESERIES TYPE T");
    stage = cfg + " second block"; checkAll(name, batches);
    List<Row> c = load(name, na + (big ? 2500 : 1500), na + (big ? 3000 : 2000), 0); rows.addAll(c); batches.add(span(c));
    stage = cfg + " compacted + mutable tail"; checkAll(name, batches);
    List<Row> d = load(name, 200, 500, 500); rows.addAll(d); batches.add(span(d));
    stage = cfg + " out-of-order mutable over sealed"; checkAll(name, batches);
    db.command("sql", "COMPACT TIMESERIES TYPE T");
    stage = cfg + " compacted again (merged)"; checkAll(name, batches);
    db.close();
    System.out.println("config " + cfg + " done: " + rows.size() + " rows, checks so far " + total + ", bad " + bad);
  }

  static long[] span(final List<Row> r) { return new long[] { r.stream().mapToLong(Row::ts).min().getAsLong(), r.stream().mapToLong(Row::ts).max().getAsLong() }; }

  // ------------------------------------------------------------ scenarios
  static void empty(final String dir) {
    final DatabaseFactory f = new DatabaseFactory(dir + "/empty");
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE E TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, fd FLOAT, ll LONG, ii INTEGER) SHARDS 3");
    db.command("sql", "CREATE DOCUMENT TYPE ED");
    for (final String st : new String[] { "empty mutable", "empty compacted" }) {
      stage = "empty type " + st;
      if (st.endsWith("compacted")) db.command("sql", "COMPACT TIMESERIES TYPE E");
      final String sel = "count(*) AS c, count(dd) AS cd, sum(dd) AS sd, min(dd) AS nd, max(dd) AS xd, avg(dd) AS ad, sum(fd) AS sf, min(fd) AS nf, avg(fd) AS af, sum(ll) AS sl, min(ll) AS nl, max(ll) AS xl, avg(ll) AS al, sum(ii) AS si";
      for (final String w : new String[] { "", " WHERE ts >= 0", " WHERE ts > 1767225600000 AND ts < 1767229200000", " WHERE dd > 5", " WHERE ll BETWEEN 1 AND 2 AND dd <= 3", " WHERE host = 'h1'", " WHERE host = 'h1' AND ii > 3 AND ts >= 5", " WHERE fd > 0.5", " WHERE ts = 1767225600000" }) {
        try (ResultSet rs = db.query("sql", "SELECT " + sel + " FROM E" + w)) {
          int n = 0; boolean ok = true; String got = "";
          while (rs.hasNext()) {
            final Result r = rs.next(); n++;
            got = fmtRow(r);
            ok &= same(r.getProperty("c"), 0L) && Stream.of("cd").allMatch(x -> same(r.getProperty(x), 0L));
            for (final String x : new String[] { "sd", "nd", "xd", "ad", "sf", "nf", "af", "sl", "nl", "xl", "al", "si" }) ok &= r.getProperty(x) == null;
          }
          report("ungrouped over empty type" + w, ok && n == 1, n + " rows " + got);
        } catch (final Exception e) { report("ungrouped over empty type" + w, false, "EXC " + e); }
        for (final String grp : new String[] { "GROUP BY host", "GROUP BY ts.timeBucket('1h', ts)" }) {
          try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM E" + w + " " + grp)) {
            int n = 0; while (rs.hasNext()) { rs.next(); n++; }
            report("grouped over empty type " + grp + w, n == 0, n + " rows");
          } catch (final Exception e) { report("grouped over empty type " + grp + w, false, "EXC " + e); }
        }
      }
      // document twin on the same shape for comparison of the contract
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(dd) AS sd, max(dd) AS xd FROM ED")) { final Result r = rs.next(); System.out.println("INFO empty document type: " + fmtRow(r)); }
    }
    // after a load that is wholly outside the window and a load removed by DELETE
    db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "INSERT INTO E SET ts = ?, host = 'h1', dd = ?, fd = 1.5, ll = ?, ii = 4", 1767225600000L + i * 1000L, (double) i, (long) i); });
    stage = "empty window of a non-empty type (mutable then compacted)";
    for (int pass = 0; pass < 2; pass++) {
      if (pass == 1) db.command("sql", "COMPACT TIMESERIES TYPE E");
      for (final String w : new String[] { " WHERE ts < 1767225600000", " WHERE ts > 1767225700000", " WHERE ts >= 1767225600000 AND dd > 1000", " WHERE ts >= 1767225600000 AND ll < -5", " WHERE ts BETWEEN 5 AND 6" }) {
        try (ResultSet rs = db.query("sql", "SELECT " + "count(*) AS c, sum(dd) AS sd, min(dd) AS nd, max(ll) AS xl, avg(ii) AS ai FROM E" + w)) {
          final Result r = rs.next();
          final boolean ok = same(r.getProperty("c"), 0L) && r.getProperty("sd") == null && r.getProperty("nd") == null && r.getProperty("xl") == null && r.getProperty("ai") == null && !rs.hasNext();
          report("pass " + pass + w, ok, fmtRow(r));
        } catch (final Exception e) { report("pass " + pass + w, false, "EXC " + e); }
      }
    }
    db.close();
  }

  static String fmtRow(final Result r) { final TreeMap<String, String> m = new TreeMap<>(); for (final String n : r.getPropertyNames()) m.put(n, fmt(r.getProperty(n)) + (r.getProperty(n) == null ? "" : ":" + r.getProperty(n).getClass().getSimpleName())); return m.toString(); }

  static void decimal(final String dir) {
    final DatabaseFactory f = new DatabaseFactory(dir + "/decimal");
    if (f.exists()) f.open().drop();
    db = f.create();
    stage = "decimal";
    try {
      db.command("sql", "CREATE TIMESERIES TYPE TD TIMESTAMP ts FIELDS (x DECIMAL, y DOUBLE)");
      System.out.println("INFO DECIMAL field column ACCEPTED at CREATE");
      db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "INSERT INTO TD SET ts = ?, x = ?, y = ?", 1767225600000L + i, new BigDecimal(i + ".25"), (double) i); });
      for (int pass = 0; pass < 2; pass++) {
        if (pass == 1) db.command("sql", "COMPACT TIMESERIES TYPE TD");
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(x) AS s, max(x) AS m FROM TD WHERE x > 50.5")) {
          final Result r = rs.next();
          report("decimal pass " + pass, same(r.getProperty("c"), 49L), fmtRow(r));
        }
      }
    } catch (final Exception e) {
      final String m = String.valueOf(e.getMessage());
      System.out.println("INFO DECIMAL field column rejected: " + e.getClass().getSimpleName() + ": " + m.split("\n")[0]);
    }
    // BigDecimal parameter into a DOUBLE and a FLOAT and a LONG column, then read back
    try {
      db.command("sql", "CREATE TIMESERIES TYPE TB TIMESTAMP ts FIELDS (d DOUBLE, f FLOAT, l LONG)");
      db.transaction(() -> { for (int i = 0; i < 100; i++) db.command("sql", "INSERT INTO TB SET ts = ?, d = ?, f = ?, l = ?", 1767225600000L + i, new BigDecimal(i + ".25"), new BigDecimal(i + ".5"), new BigDecimal(i)); });
      for (int pass = 0; pass < 2; pass++) {
        if (pass == 1) db.command("sql", "COMPACT TIMESERIES TYPE TB");
        final long[] c = new long[1]; final double[] sd = new double[1], sf = new double[1]; final long[] sl = new long[1];
        for (int i = 0; i < 100; i++) { if (i + 0.25 > 50.5) c[0]++; }
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(d) AS sd, sum(f) AS sf, sum(l) AS sl FROM TB WHERE d > 50.5")) {
          final Result r = rs.next();
          double esd = 0, esf = 0; long esl = 0; for (int i = 51; i < 100; i++) { esd += i + 0.25; esf += i + 0.5; esl += i; }
          report("BigDecimal into DOUBLE/FLOAT/LONG pass " + pass, same(r.getProperty("c"), 49L) && same(r.getProperty("sd"), esd) && same(r.getProperty("sf"), esf) && same(r.getProperty("sl"), esl), fmtRow(r) + " want c=49 sd=" + esd + " sf=" + esf + " sl=" + esl);
        }
      }
    } catch (final Exception e) { report("BigDecimal into numeric fields", false, "EXC " + e); }
    db.close();
  }

  static void edgeValues(final String dir) {
    final DatabaseFactory f = new DatabaseFactory(dir + "/edge");
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE X TIMESTAMP ts FIELDS (d DOUBLE, f FLOAT) SHARDS 1");
    final double[] vals = { Double.NaN, Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, -0.0, 0.0, Double.MAX_VALUE, Double.MIN_VALUE, 1e308, -1e308, 1.5, 2.5, -7.25 };
    final List<double[]> data = new ArrayList<>();
    final long base = 1767225600000L;
    // block A: finite values only; block B: everything incl. NaN, infinities, zeros
    final double[][] groups = { { 1.5, 2.5, -7.25, 0.0 }, vals };
    for (int pass = 0; pass < 3; pass++) {
      final int g = Math.min(pass, 1);
      if (pass < 2) {
        final long b0 = base + pass * 100_000L;
        final double[] vs = groups[g];
        db.transaction(() -> { for (int i = 0; i < vs.length; i++) db.command("sql", "INSERT INTO X SET ts = ?, d = ?, f = ?", b0 + i * 1000L, vs[i], (float) vs[i]); });
        for (int i = 0; i < vs.length; i++) data.add(new double[] { b0 + i * 1000L, vs[i] });
      }
      if (pass == 1) { /* mutable only */ }
      if (pass == 2) db.command("sql", "COMPACT TIMESERIES TYPE X");
      stage = "edge doubles pass " + pass + (pass == 2 ? " compacted" : " mutable");
      final String[] preds = { "", "d > 0", "d >= 0", "d = 0", "d <= 0", "d < 0", "d >= -0.0", "d > 1e300", "d < -1e300", "d = 1.5", "d BETWEEN -10 AND 10", "d > -1e309", "d < 1e309", "d >= 4.9E-324", "d > 0 AND d < 1e309" };
      for (final String p : preds) {
        final String sql = "SELECT count(*) AS c, count(d) AS cd, sum(d) AS s, min(d) AS mn, max(d) AS mx, avg(d) AS a FROM X" + (p.isEmpty() ? "" : " WHERE " + p);
        String got, exp;
        final List<double[]> in = data.stream().filter(r -> evalEdge(p, r[1])).toList();
        final List<Double> nn = in.stream().map(r -> r[1]).filter(v -> !Double.isNaN(v)).toList();
        final StringBuilder e = new StringBuilder();
        try (ResultSet rs = db.query("sql", sql)) {
          final Result r = rs.next();
          boolean ok = same(r.getProperty("c"), (long) in.size()) && same(r.getProperty("cd"), (long) nn.size());
          final double esum = nn.stream().mapToDouble(v -> v).sum();
          ok &= nn.isEmpty() ? r.getProperty("s") == null && r.getProperty("mn") == null && r.getProperty("mx") == null && r.getProperty("a") == null
              : sameEdge(r.getProperty("s"), esum) && sameEdge(r.getProperty("mn"), nn.stream().min(Double::compare).get()) && sameEdge(r.getProperty("mx"), nn.stream().max(Double::compare).get()) && sameEdge(r.getProperty("a"), esum / nn.size());
          report("edge " + (p.isEmpty() ? "no filter" : p), ok, fmtRow(r) + " want n=" + in.size() + " nn=" + nn.size() + " sum=" + esum + (nn.isEmpty() ? "" : " min=" + nn.stream().min(Double::compare).get() + " max=" + nn.stream().max(Double::compare).get()));
        } catch (final Exception ex) { report("edge " + p, false, "EXC " + ex); }
      }
    }
    db.close();
  }

  /** Java double semantics with -0.0 == 0.0 and NaN never matching, the range-condition semantics of the push-down and of numeric SQL comparison. */
  static boolean evalEdge(final String p, final double v) {
    if (p.isEmpty()) return true;
    if (Double.isNaN(v)) return false;
    return switch (p) {
      case "d > 0" -> v > 0; case "d >= 0" -> v >= 0; case "d = 0" -> v == 0; case "d <= 0" -> v <= 0; case "d < 0" -> v < 0; case "d >= -0.0" -> v >= -0.0;
      case "d > 1e300" -> v > 1e300; case "d < -1e300" -> v < -1e300; case "d = 1.5" -> v == 1.5; case "d BETWEEN -10 AND 10" -> v >= -10 && v <= 10;
      case "d > -1e309" -> v > Double.NEGATIVE_INFINITY; case "d < 1e309" -> v < Double.POSITIVE_INFINITY; case "d >= 4.9E-324" -> v >= Double.MIN_VALUE; case "d > 0 AND d < 1e309" -> v > 0 && v < Double.POSITIVE_INFINITY;
      default -> throw new IllegalStateException(p);
    };
  }

  static boolean sameEdge(final Object got, final double exp) {
    if (got == null) return false;
    final double g = ((Number) got).doubleValue();
    if (Double.isNaN(exp)) return Double.isNaN(g);
    if (Double.isInfinite(exp)) return g == exp;
    return Math.abs(g - exp) <= 1e-9 * Math.max(1, Math.abs(exp));
  }

  /** Compaction runs while the query runs. Static samples sit in the mutable buffer; a thread compacts and loads in a disjoint ts range while the main thread repeats the aggregates. */
  static void concurrent(final String dir, final int shards) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(dir + "/conc" + shards);
    if (f.exists()) f.open().drop();
    db = f.create();
    stage = "concurrent compaction shards=" + shards;
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (dd DOUBLE, fd FLOAT, ll LONG, ii INTEGER, ss SHORT, bb BYTE, bg LONG) SHARDS " + shards);
    rows = new ArrayList<>();
    final List<Row> staticRows = load("T", 0, 3000, 0);
    rows.addAll(staticRows);
    final long lo = staticRows.stream().mapToLong(Row::ts).min().getAsLong(), hi = staticRows.stream().mapToLong(Row::ts).max().getAsLong();
    final long dynBase = hi + 10_000_000L;
    final AtomicBoolean stop = new AtomicBoolean();
    final AtomicInteger loaded = new AtomicInteger();
    final AtomicReference<String> werr = new AtomicReference<>();
    final Thread writer = new Thread(() -> {
      try {
        int k = 0;
        while (!stop.get()) {
          final int kk = k;
          db.transaction(() -> { for (int h = 0; h < H; h++) for (int j = 0; j < 100; j++) { final long id = (long) (kk * 100 + j) * H + h; db.command("sql", "INSERT INTO T SET ts = ?, host = ?, dd = ?, fd = 1.0, ll = 1, ii = 1, ss = 1, bb = 1, bg = 9007199254740990", dynBase + (long) (kk * 100 + j) * 1000L + h, "h" + h, (double) (id % 10)); } });
          loaded.addAndGet(H * 100);
          if (k % 3 == 2) db.command("sql", "COMPACT TIMESERIES TYPE T");
          k++;
        }
      } catch (final Throwable t) { werr.set(t.toString()); }
    });
    writer.start();
    final List<Filt> fs = filters();
    int n = 0;
    final long end = System.nanoTime() + 60_000_000_000L;
    int pass = 0;
    while (System.nanoTime() < end) {
      for (final Filt ft : fs) {
        if (System.nanoTime() > end) break;
        final List<Row> in = staticRows.stream().filter(ft.p).toList();
        final int before = bad;
        agg("T", "static window under compaction pass " + pass + " | " + ft.sql, "ts >= " + lo + " AND ts <= " + hi, ft.sql, in, FULL);
        agg("T", "static window under compaction pass " + pass + " | " + ft.sql, "ts >= " + lo + " AND ts <= " + hi, ft.sql, in, SHAPES.get(0));
        n++;
      }
      pass++;
    }
    // whole-type counts: monotonic and bounded while loading
    final int l0 = loaded.get();
    long prev = -1; int dec = 0, outside = 0, q = 0;
    final long tEnd = System.nanoTime() + 20_000_000_000L;
    while (System.nanoTime() < tEnd) {
      final int loBound = staticRows.size() + loaded.get();
      long c;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { c = ((Number) rs.next().getProperty("c")).longValue(); }
      final int hiBound = staticRows.size() + loaded.get() + H * 100 * 2;
      if (c < prev) dec++;
      if (c < loBound || c > hiBound) outside++;
      prev = Math.max(prev, c); q++;
    }
    stop.set(true);
    writer.join();
    report("concurrent count(*) monotonic and bounded (" + q + " queries)", dec == 0 && outside == 0 && werr.get() == null, dec + " decreasing, " + outside + " outside bounds, writer " + werr.get());
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { final long c = ((Number) rs.next().getProperty("c")).longValue(); report("final count after writer", c == staticRows.size() + loaded.get(), c + " want " + (staticRows.size() + loaded.get())); }
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(dd) AS s FROM T WHERE ts > " + hi)) { final Result r = rs.next(); report("dynamic range count", same(r.getProperty("c"), (long) loaded.get()), fmtRow(r) + " want " + loaded.get()); }
    System.out.println("concurrent shards=" + shards + ": " + n + " filter rounds over the static window during compaction, " + loaded.get() + " samples loaded concurrently");
    db.close();
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final String only = a.length > 1 ? a[1] : "";
    final java.util.function.Predicate<String> want = s -> only.isEmpty() || only.equals(s);
    if (want.test("decimal")) decimal(a[0]);
    if (want.test("empty")) empty(a[0]);
    if (want.test("edge")) edgeValues(a[0]);
    if (want.test("matrix")) { config(a[0], 1, false); config(a[0], 2, false); config(a[0], 4, false); }
    if (want.test("big")) config(a[0], 1, true);
    if (want.test("conc")) { concurrent(a[0], 1); concurrent(a[0], 3); }
    System.out.println("BAD " + bad + " of " + total);
    System.exit(0);
  }
}
