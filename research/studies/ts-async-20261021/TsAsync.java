// REMOVE WHEN: the TIMESERIES async/batch write-path findings are filed or ruled out (2026-10-21).
// One constrained TIMESERIES type, the same seeded sample stream through every write path, read back with the same queries and compared
// to the synchronous path (SQL INSERT in a transaction, one row per statement) = the oracle.   java TsAsync.java <dir> [path-filter-regex]
// Phase A: every row of the invalid/special set alone through each path -> what the path refuses, stores, or loses; Phase B: the stream in bulk.
// Stages: S1 live, S2 reopen, S3 compactAll, S4 applyRetention, S5 reopen, S6 DELETE by range + tag. Aggregates marked ~ are compared with a 1e-9 relative tolerance.
import com.arcadedb.database.*;
import com.arcadedb.database.async.*;
import com.arcadedb.engine.timeseries.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.LocalTimeSeriesType;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class TsAsync {
  static final long BASE = 1_700_000_000_000L, HOUR = 3_600_000L;
  static final String[] COLS = { "host", "region", "a", "l", "d", "s", "b" };
  static final List<String> ERRS = new CopyOnWriteArrayList<>();

  static class R {
    int id; long ts; Object[] v = new Object[7]; String klass; boolean undeclared;
    R(int id, long ts, String klass, Object host, Object region, Object a, Object l, Object d, Object s, Object b) {
      this.id = id; this.ts = ts; this.klass = klass; v = new Object[] { host, region, a, l, d, s, b };
    }
    public String toString() { return klass + "#" + id; }
  }

  interface W { void write(Database db, String t, List<R> rs) throws Exception; }
  record P(String name, W w, boolean undeclared) {}

  static int nextId = 0;
  static List<R> stream(long seed) {
    Random r = new Random(seed); List<R> o = new ArrayList<>(); long ts = BASE;
    for (int i = 0; i < 1500; i++) { ts += r.nextInt(60000) + 1; o.add(gen(r, ts, "in-order")); }
    long span = ts - BASE;
    for (int i = 0; i < 1500; i++) o.add(gen(r, BASE + (long) (r.nextDouble() * span), "out-of-order"));
    List<R> pool = new ArrayList<>(o); Collections.shuffle(pool, r); // sampled without replacement: no two rows tie on (ts, host) with different values
    for (int i = 0; i < 200; i++) { R x = pool.get(i); o.add(new R(nextId++, x.ts, "dup-identical", x.v[0], x.v[1], x.v[2], x.v[3], x.v[4], x.v[5], x.v[6])); }
    for (int i = 0; i < 200; i++) { R x = pool.get(200 + i); R y = gen(r, x.ts, "dup-ts-other-host"); y.v[0] = "h" + (6 + r.nextInt(2)); o.add(y); }
    return o;
  }
  static R gen(Random r, long ts, String k) {
    return new R(nextId++, ts, k, "h" + r.nextInt(6), r.nextInt(10) == 0 ? null : "r" + r.nextInt(3), 5 + r.nextInt(46),
        r.nextInt(10) == 0 ? null : (Object) (r.nextLong() >> r.nextInt(40)), r.nextInt(10) == 0 ? null : (Object) (r.nextGaussian() * 100),
        randStr(r), r.nextInt(10) == 0 ? null : (Object) r.nextBoolean());
  }
  static String randStr(Random r) { int n = 1 + r.nextInt(8); StringBuilder b = new StringBuilder(); for (int i = 0; i < n; i++) b.append((char) ('a' + r.nextInt(26))); return b.toString(); }

  /** valid-but-special rows and extreme timestamps: stored by the oracle, probed alone and (except Long.MIN/MAX ts) in bulk */
  static List<R> specials() {
    List<R> o = new ArrayList<>(); long t = BASE + 29 * HOUR; int k = 0;
    Object[][] d = { { "d=NaN", Double.NaN }, { "d=+Inf", Double.POSITIVE_INFINITY }, { "d=-Inf", Double.NEGATIVE_INFINITY }, { "d=-0.0", -0.0 }, { "d=MIN_VALUE", Double.MIN_VALUE }, { "d=MAX_VALUE", Double.MAX_VALUE } };
    for (Object[] x : d) o.add(new R(nextId++, t + 1000L * k++, (String) x[0], "h1", "r1", 10, 1L, x[1], "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "l=MAX", "h1", "r1", 10, Long.MAX_VALUE, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "l=MIN", "h1", "r1", 10, Long.MIN_VALUE, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "a=5(min)", "h1", "r1", 5, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "a=50(max)", "h1", "r1", 50, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "s=8chars", "h1", "r1", 10, 1L, 1.0, "abcdefgh", true));
    o.add(new R(nextId++, t + 1000L * k++, "region=''", "h1", "", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "host=unicode", "h\u00e9 \u65e5\u672c,x=y z", "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, t + 1000L * k++, "host=3000chars", "h".repeat(3000), "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, 0L, "ts=0", "h1", "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, -1L, "ts=-1", "h1", "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, 4_850_000_000_000L, "ts=year2123", "h1", "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, 1_000_000_000_000_000L, "ts=1e15", "h1", "r1", 10, 1L, 1.0, "abc", true));
    return o;
  }
  static List<R> extremeTs() {
    List<R> o = new ArrayList<>();
    o.add(new R(nextId++, Long.MAX_VALUE, "ts=Long.MAX", "h1", "r1", 10, 1L, 1.0, "abc", true));
    o.add(new R(nextId++, Long.MIN_VALUE, "ts=Long.MIN", "h1", "r1", 10, 1L, 1.0, "abc", true));
    return o;
  }
  static List<R> invalid() {
    List<R> o = new ArrayList<>(); long t = BASE + 28 * HOUR; int k = 0;
    Object[][] x = { // klass, host, region, a, l, d, s, b
        { "a>max(999)", "h1", "r1", 999, 1L, 1.0, "abc", true }, { "a<min(1)", "h1", "r1", 1, 1L, 1.0, "abc", true }, { "a=neg", "h1", "r1", -5, 1L, 1.0, "abc", true },
        { "a=text", "h1", "r1", "abc", 1L, 1.0, "abc", true }, { "a=numtext('20')", "h1", "r1", "20", 1L, 1.0, "abc", true }, { "a=double(20.7)", "h1", "r1", 20.7, 1L, 1.0, "abc", true },
        { "a=2^32+20(long)", "h1", "r1", 4294967316L, 1L, 1.0, "abc", true }, { "a=Long.MAX", "h1", "r1", Long.MAX_VALUE, 1L, 1.0, "abc", true }, { "a=true", "h1", "r1", true, 1L, 1.0, "abc", true },
        { "a=NaN", "h1", "r1", Double.NaN, 1L, 1.0, "abc", true },
        { "l=text", "h1", "r1", 10, "x", 1.0, "abc", true }, { "l=numtext", "h1", "r1", 10, "123", 1.0, "abc", true }, { "l=double(1.5)", "h1", "r1", 10, 1.5, 1.0, "abc", true },
        { "d=text", "h1", "r1", 10, 1L, "x", "abc", true }, { "d=numtext('1.5')", "h1", "r1", 10, 1L, "1.5", "abc", true },
        { "host=null", null, "r1", 10, 1L, 1.0, "abc", true }, { "host=int(123)", 123, "r1", 10, 1L, 1.0, "abc", true }, { "region=int(7)", "h1", 7, 10, 1L, 1.0, "abc", true },
        { "s=regex('ABC')", "h1", "r1", 10, 1L, 1.0, "ABC", true }, { "s=toolong(12)", "h1", "r1", 10, 1L, 1.0, "abcdefghijkl", true }, { "s=int(5)", "h1", "r1", 10, 1L, 1.0, 5, true },
        { "b=text('maybe')", "h1", "r1", 10, 1L, 1.0, "abc", "maybe" }, { "b=int(1)", "h1", "r1", 10, 1L, 1.0, "abc", 1 }, { "b='true'", "h1", "r1", 10, 1L, 1.0, "abc", "true" } };
    for (Object[] y : x) o.add(new R(nextId++, t + 1000L * k++, (String) y[0], y[1], y[2], y[3], y[4], y[5], y[6], y[7]));
    o.add(new R(nextId++, t + 1000L * k++, "all-fields-null", "h1", "r1", null, null, null, null, null));
    o.add(new R(nextId++, t + 1000L * k++, "s=null", "h1", "r1", 10, 1L, 1.0, null, true));
    R u = new R(nextId++, t + 1000L * k++, "undeclared-key", "h1", "r1", 10, 1L, 1.0, "abc", true); u.undeclared = true; o.add(u);
    return o;
  }

  // ---------------- writers
  static Map<String, Object> params(R r, String sfx) {
    Map<String, Object> m = new HashMap<>(); m.put("ts" + sfx, r.ts);
    for (int c = 0; c < 7; c++) m.put(COLS[c] + sfx, r.v[c]);
    if (r.undeclared) m.put("zzz" + sfx, 1);
    return m;
  }
  static String insertSet(String t, R r) {
    return "INSERT INTO " + t + " SET ts = :ts, host = :host, region = :region, a = :a, l = :l, d = :d, s = :s, b = :b" + (r.undeclared ? ", zzz = :zzz" : "");
  }
  static void one(Database db, String t, R r) { db.command("sql", insertSet(t, r), params(r, "")).close(); }
  static <T> List<List<T>> chunks(List<T> l, int n) { List<List<T>> o = new ArrayList<>(); for (int i = 0; i < l.size(); i += n) o.add(l.subList(i, Math.min(l.size(), i + n))); return o; }
  static long[] tsOf(List<R> rs) { long[] a = new long[rs.size()]; for (int i = 0; i < a.length; i++) a[i] = rs.get(i).ts; return a; }
  static Object[][] colsOf(List<R> rs) { Object[][] c = new Object[7][rs.size()]; for (int i = 0; i < rs.size(); i++) for (int k = 0; k < 7; k++) c[k][i] = rs.get(i).v[k]; return c; }
  static TimeSeriesEngine eng(Database db, String t) { return ((LocalTimeSeriesType) db.getSchema().getType(t)).getEngine(); }

  static W sqlTx(int per) { return (db, t, rs) -> { for (List<R> c : chunks(rs, per)) { db.begin(); try { for (R r : c) one(db, t, r); db.commit(); } catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); throw e; } } }; }
  static W sqlAuto() { return (db, t, rs) -> { for (R r : rs) one(db, t, r); }; }
  static W sqlValues(int per) {
    return (db, t, rs) -> { for (List<R> c : chunks(rs, per)) {
      StringBuilder q = new StringBuilder("INSERT INTO " + t + " (ts, host, region, a, l, d, s, b) VALUES "); Map<String, Object> m = new HashMap<>();
      for (int i = 0; i < c.size(); i++) { String s = "_" + i; q.append(i > 0 ? "," : "").append("(:ts" + s + ", :host" + s + ", :region" + s + ", :a" + s + ", :l" + s + ", :d" + s + ", :s" + s + ", :b" + s + ")"); m.putAll(params(c.get(i), s)); }
      db.command("sql", q.toString(), m).close(); } };
  }
  static W sqlSelect() {
    return (db, t, rs) -> { for (List<R> c : chunks(rs, 100)) {
      db.begin(); for (R r : c) { MutableDocument d = db.newDocument("Stg"); d.set("ts", r.ts); for (int k = 0; k < 7; k++) d.set(COLS[k], r.v[k]); d.save(); } db.commit();
      try { db.begin(); db.command("sql", "INSERT INTO " + t + " FROM (SELECT ts, host, region, a, l, d, s, b FROM Stg)").close(); db.commit(); }
      finally { if (db.isTransactionActive()) db.rollback(); db.begin(); db.command("sql", "DELETE FROM Stg").close(); db.commit(); } } };
  }
  static final AsyncResultsetCallback CB = new AsyncResultsetCallback() { public void onComplete(ResultSet rs) {} public void onError(Exception e) { ERRS.add("cb:" + e); } };
  static W asyncSql(int lvl) { return (db, t, rs) -> { db.async().setParallelLevel(lvl); for (R r : rs) db.async().command("sql", insertSet(t, r), CB, params(r, "")); db.async().waitCompletion(); }; }
  static W asyncTx(int lvl, int per) {
    return (db, t, rs) -> { db.async().setParallelLevel(lvl); for (List<R> c : chunks(rs, per)) db.async().transaction(() -> { for (R r : c) one(db, t, r); }); db.async().waitCompletion(); };
  }
  static W asyncAppend(int lvl, int per, int threads) {
    return (db, t, rs) -> { db.async().setParallelLevel(lvl); List<List<R>> cs = chunks(rs, per); ExecutorService ex = Executors.newFixedThreadPool(threads); List<Future<?>> fs = new ArrayList<>();
      for (int th = 0; th < threads; th++) { final int id = th; fs.add(ex.submit(() -> { for (int i = id; i < cs.size(); i += threads) { List<R> c = cs.get(i); db.async().appendSamples(t, tsOf(c), colsOf(c)); } })); }
      try { for (Future<?> f : fs) f.get(); } catch (ExecutionException e) { throw (Exception) e.getCause(); } finally { ex.shutdown(); } db.async().waitCompletion(); };
  }
  static W asyncBatch(int lvl, int per) {
    return (db, t, rs) -> { db.async().setParallelLevel(lvl); TimeSeriesEngine e = eng(db, t);
      for (List<R> c : chunks(rs, per)) { TimeSeriesBatch b = e.newBatch(c.size()); for (R r : c) { int row = b.addRow(r.ts); for (int k = 0; k < 7; k++) b.setValue(row, k, r.v[k]); } db.async().appendSamples(t, b); }
      db.async().waitCompletion(); };
  }
  static W gateway() {
    return (db, t, rs) -> { for (List<R> c : chunks(rs, 200)) { List<LineProtocolParser.Sample> l = new ArrayList<>();
      for (R r : c) { Map<String, String> tags = new LinkedHashMap<>(); Map<String, Object> f = new LinkedHashMap<>();
        for (int k = 0; k < 2; k++) if (r.v[k] != null) tags.put(COLS[k], String.valueOf(r.v[k]));
        for (int k = 2; k < 7; k++) if (r.v[k] != null) f.put(COLS[k], r.v[k]);
        if (r.undeclared) f.put("zzz", 1); l.add(new LineProtocolParser.Sample(t, tags, f, r.ts)); }
      TimeSeriesGateway.WriteReport w = TimeSeriesGateway.write((DatabaseInternal) db, l);
      if (w.dropped() > 0) throw new RuntimeException("Dropped " + w.dropped() + " of " + c.size() + " " + w.unreadableValues() + " " + w.undeclaredKeys()); } };
  }
  static W rawEngine() { return (db, t, rs) -> { for (List<R> c : chunks(rs, 200)) eng(db, t).appendBatch(tsOf(c), colsOf(c)); }; }
  static W withCompaction(W inner) {
    return (db, t, rs) -> { AtomicBoolean stop = new AtomicBoolean(); Thread c = new Thread(() -> { while (!stop.get()) { try { eng(db, t).compactAll(); Thread.sleep(15); } catch (Throwable e) { ERRS.add("compact:" + e); } } }); c.start();
      try { inner.write(db, t, rs); } finally { stop.set(true); c.join(); } };
  }
  static W mixed(List<W> ws) { return (db, t, rs) -> { int i = 0; for (List<R> c : chunks(rs, 25)) ws.get(i++ % ws.size()).write(db, t, c); }; }

  // ---------------- reading
  static String norm(Object o) {
    if (o == null) return "null";
    if (o instanceof Date d) return "t:" + d.getTime();
    if (o instanceof java.time.Instant i) return "t:" + i.toEpochMilli();
    if (o instanceof java.time.LocalDateTime l) return "t:" + l.toInstant(java.time.ZoneOffset.UTC).toEpochMilli();
    if (o instanceof java.time.ZonedDateTime z) return "t:" + z.toInstant().toEpochMilli();
    if (o instanceof Float || o instanceof Double || o instanceof java.math.BigDecimal) return "f:" + ((Number) o).doubleValue();
    if (o instanceof Number n) return "i:" + n.longValue();
    if (o instanceof Boolean) return "b:" + o;
    return "s:" + o;
  }
  static String row(Result r) { StringBuilder b = new StringBuilder(); for (String n : new TreeSet<>(r.getPropertyNames())) if (!n.startsWith("@")) b.append(n).append('=').append(norm(r.getProperty(n))).append('|'); return b.toString(); }
  static void q(Map<String, List<String>> m, Database db, String label, String sql, boolean sort) {
    List<String> o = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) { while (rs.hasNext()) o.add(row(rs.next())); }
    catch (Throwable e) { String s = String.valueOf(e.getMessage()).replaceAll("\\s+", " "); o.add("ERR:" + e.getClass().getSimpleName() + ":" + s.substring(0, Math.min(100, s.length()))); }
    if (sort) Collections.sort(o); m.put(label, o);
  }
  static long count(Database db, String t) { try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM " + t)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
  static Map<String, List<String>> snap(Database db, String t) {
    Map<String, List<String>> m = new LinkedHashMap<>(); String W = "ts >= " + BASE + " AND ts < " + (BASE + 30 * HOUR);
    q(m, db, "all", "SELECT ts, host, region, a, l, d, s, b FROM " + t, true);
    q(m, db, "count", "SELECT count(*) AS n FROM " + t, false);
    q(m, db, "count-cols", "SELECT count(a) AS ca, count(l) AS cl, count(d) AS cd, count(s) AS cs, count(b) AS cb, count(region) AS cr FROM " + t, false);
    q(m, db, "by-host", "SELECT host, count(*) AS n FROM " + t + " GROUP BY host ORDER BY host", false);
    q(m, db, "by-region", "SELECT region, count(*) AS n FROM " + t + " GROUP BY region ORDER BY region", false);
    q(m, db, "~bucket-1h", "SELECT host, ts.timeBucket('1h', ts) AS hr, count(*) AS n, sum(l) AS sl, sum(a) AS sa, min(a) AS mina, max(a) AS maxa, avg(a) AS avga, min(d) AS mind, max(d) AS maxd, sum(d) AS sd, avg(d) AS avgd FROM " + t + " WHERE " + W + " GROUP BY host, hr ORDER BY host, hr", false);
    q(m, db, "~first-last", "SELECT host, ts.first(a, ts) AS fa, ts.last(a, ts) AS la, ts.first(d, ts) AS fd, ts.last(d, ts) AS ld FROM " + t + " WHERE " + W + " GROUP BY host ORDER BY host", false);
    q(m, db, "range-h2", "SELECT ts, host, a, l FROM " + t + " WHERE ts >= " + (BASE + 5 * HOUR) + " AND ts < " + (BASE + 6 * HOUR) + " AND host = 'h2' ORDER BY ts, a, l", false);
    q(m, db, "latest-h1", "SELECT FROM " + t + " WHERE host = 'h1' ORDER BY ts DESC LIMIT 1", false);
    q(m, db, "tail", "SELECT ts, host, a FROM " + t + " WHERE ts >= " + (BASE + 29 * HOUR) + " ORDER BY ts DESC, host, a LIMIT 20", false);
    q(m, db, "min-max-ts", "SELECT host, min(ts) AS mn, max(ts) AS mx FROM " + t + " GROUP BY host ORDER BY host", false);
    q(m, db, "extreme", "SELECT count(*) AS n, min(ts) AS mn, max(ts) AS mx FROM " + t, false);
    q(m, db, "tag-eq", "SELECT count(*) AS n FROM " + t + " WHERE host = 'h3' AND region = 'r1'", false);
    try { TimeSeriesEngine.IntegrityReport rep = eng(db, t).checkIntegrity(); m.put("integrity", List.of(String.valueOf(rep.problems()))); } catch (Throwable e) { m.put("integrity", List.of("ERR:" + e)); }
    return m;
  }
  static boolean same(String label, List<String> a, List<String> b) {
    if (a.equals(b)) return true;
    if (!label.startsWith("~") || a.size() != b.size()) return false;
    for (int i = 0; i < a.size(); i++) {
      String[] x = a.get(i).split("\\|"), y = b.get(i).split("\\|"); if (x.length != y.length) return false;
      for (int j = 0; j < x.length; j++) { if (x[j].equals(y[j])) continue;
        int p = x[j].indexOf("=f:"), q = y[j].indexOf("=f:"); if (p < 0 || q < 0 || !x[j].substring(0, p).equals(y[j].substring(0, q))) return false;
        double u = Double.parseDouble(x[j].substring(p + 3)), v = Double.parseDouble(y[j].substring(q + 3));
        if (!(Math.abs(u - v) <= 1e-9 * Math.max(1, Math.max(Math.abs(u), Math.abs(v))))) return false; }
    }
    return true;
  }
  static String delta(List<String> a, List<String> b) {
    if (a.size() > 40 || b.size() > 40) { Map<String, Integer> c = new HashMap<>(); for (String s : a) c.merge(s, 1, Integer::sum); for (String s : b) c.merge(s, -1, Integer::sum);
      List<String> miss = new ArrayList<>(), extra = new ArrayList<>(); for (var e : c.entrySet()) { if (e.getValue() > 0) miss.add(e.getValue() + "x " + e.getKey()); if (e.getValue() < 0) extra.add(-e.getValue() + "x " + e.getKey()); }
      return "rows " + a.size() + " vs " + b.size() + "; missing(" + miss.size() + ") e.g. " + miss.stream().limit(2).toList() + "; extra(" + extra.size() + ") e.g. " + extra.stream().limit(2).toList(); }
    return "oracle " + a + " vs path " + b;
  }

  // ---------------- driver
  static void createType(Database db, String t) {
    db.command("sql", "CREATE TIMESERIES TYPE " + t + " TIMESTAMP ts TAGS (host STRING, region STRING) FIELDS (a INTEGER, l LONG, d DOUBLE, s STRING, b BOOLEAN) SHARDS 4 RETENTION 3650 DAYS").close();
    for (String s : new String[] { "host MANDATORY true", "a MIN 5", "a MAX 50", "s REGEXP '[a-z]+'", "s MAX 8" }) db.command("sql", "ALTER PROPERTY " + t + "." + s).close();
  }
  static Database open(DatabaseFactory f) { Database db = f.open(); db.async().onError(e -> ERRS.add("async:" + e)); return db; }
  static String cat(String o) { return o.startsWith("REFUSED") ? "REFUSED" : o.startsWith("STORED") ? "STORED" : o.startsWith("LOST(async error") ? "REFUSED" : o.startsWith("LOST") ? "LOST" : o; }

  static Map<String, String> VALS = new HashMap<>();   // oracle read-back of each row it stored in phase A
  static Set<String> EXCL = new HashSet<>();   // rows any path handled differently from the oracle in pass 0: left out of the bulk stream in pass 1, so a bulk diff is not that row again
  static Map<String, String> OUT_A = new LinkedHashMap<>();   // oracle phase A outcomes by row
  static Map<String, Map<String, List<String>>> ORACLE = new HashMap<>();

  static void runPath(P p, String dir, List<R> A, List<R> B0, boolean oracle) throws Exception {
    DatabaseFactory f = new DatabaseFactory(dir + "/" + p.name()); if (f.exists()) f.open().drop();
    Database db = f.create(); db.async().onError(e -> ERRS.add("async:" + e)); createType(db, "TA"); createType(db, "TB"); db.getSchema().createDocumentType("Stg");
    Map<String, String> outA = new LinkedHashMap<>(); int refDiff = 0;
    for (R r : A) {
      String out; if (r.undeclared && !p.undeclared()) { outA.put(r.toString(), "N/A"); continue; }
      long before = count(db, "TA"); int e0 = ERRS.size();
      try { p.w().write(db, "TA", List.of(r)); db.async().waitCompletion(); long after = count(db, "TA");
        out = after > before ? "STORED" : ERRS.size() > e0 ? "LOST(async error " + ERRS.get(e0) .replaceAll("\\s+", " ") + ")" : "LOST(silent)"; }
      catch (Throwable e) { if (db.isTransactionActive()) db.rollback(); String m = String.valueOf(e.getMessage()).replaceAll("\\s+", " ");
        out = "REFUSED:" + e.getClass().getSimpleName() + ":" + m.substring(0, Math.min(110, m.length())); try { db.async().waitCompletion(); } catch (Throwable ig) {} if (count(db, "TA") > before) out = "REFUSED+STORED:" + out.substring(8); }
      if (out.startsWith("STORED")) { Map<String, List<String>> rb = new HashMap<>(); q(rb, db, "v", "SELECT a, l, d, s, b, host, region FROM TA WHERE ts = " + r.ts, false); String v = String.valueOf(rb.get("v"));
        if (oracle) VALS.put(r.toString(), v); else if (!v.equals(VALS.get(r.toString()))) System.out.println("RESULT VALUEDIFF " + p.name() + " | " + r + " | oracle stored " + VALS.get(r.toString()) + " | path stored " + v); }
      outA.put(r.toString(), out); if (out.startsWith("LOST") || out.startsWith("REFUSED+STORED")) System.out.println("RESULT OUTCOME " + p.name() + " | " + r + " | " + out.substring(0, Math.min(260, out.length())));
    }
    if (oracle) OUT_A.putAll(outA);
    else for (var e : outA.entrySet()) { String o = OUT_A.get(e.getKey()); if (e.getValue().equals("N/A") || o == null) continue;
      if (!cat(o).equals(cat(e.getValue()))) { refDiff++; EXCL.add(e.getKey()); System.out.println("RESULT REFUSAL " + p.name() + " | " + e.getKey() + " | oracle=" + o + " | path=" + e.getValue()); } }
    // Phase B: the oracle-accepted rows
    List<R> B = new ArrayList<>(B0); for (R r : A) if (OUT_A.get(r.toString()) != null && OUT_A.get(r.toString()).startsWith("STORED") && !r.klass.startsWith("ts=Long") && !r.undeclared && !EXCL.contains(r.toString())) B.add(r);
    String bErr = null;
    try { p.w().write(db, "TB", B); db.async().waitCompletion(); } catch (Throwable e) { bErr = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replaceAll("\\s+", " "); if (db.isTransactionActive()) db.rollback(); try { db.async().waitCompletion(); } catch (Throwable ig) {} }
    if (bErr != null) System.out.println("RESULT BULKFAIL " + p.name() + " | " + bErr.substring(0, Math.min(300, bErr.length())));
    long nAsyncErr = ERRS.stream().filter(s -> s.startsWith("async:") || s.startsWith("cb:")).count();
    String cutoffDel = "DELETE FROM %s WHERE ts >= " + (BASE + 3 * HOUR) + " AND ts < " + (BASE + 9 * HOUR) + " AND host = 'h1'";
    for (int stage = 1; stage <= 6; stage++) {
      for (String t : new String[] { "TA", "TB" }) {
        Map<String, List<String>> s;
        try {
          if (stage == 2 || stage == 5) { /* reopen handled below */ }
          if (stage == 3) eng(db, t).compactAll();
          if (stage == 4) eng(db, t).applyRetention(System.currentTimeMillis() - 3650L * 86_400_000L);
          String dres = null;
          if (stage == 6) { try (ResultSet rs = db.command("sql", String.format(cutoffDel, t))) { dres = rs.hasNext() ? norm(rs.next().getProperty("count")) : "none"; } catch (Throwable e) { dres = "REFUSED:" + e.getClass().getSimpleName() + ":" + String.valueOf(e.getMessage()).replaceAll("\\s+", " ").substring(0, Math.min(80, String.valueOf(e.getMessage()).length())); } }
          s = snap(db, t); if (dres != null) s.put("delete-result", List.of(dres));
        } catch (Throwable e) { s = new LinkedHashMap<>(); s.put("STAGEFAIL", List.of(e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replaceAll("\\s+", " "))); }
        String key = t + "/S" + stage; int same = 0, diff = 0;
        if (oracle) ORACLE.put(key, s);
        else { Map<String, List<String>> o = ORACLE.get(key);
          for (String lab : o.keySet()) { List<String> pv = s.getOrDefault(lab, List.of("MISSING")); if (same(lab, o.get(lab), pv)) same++; else { diff++; System.out.println("RESULT DIFF " + p.name() + " | " + key + " | " + lab + " | " + delta(o.get(lab), pv)); } }
          if (s.containsKey("STAGEFAIL")) System.out.println("RESULT STAGEFAIL " + p.name() + " | " + key + " | " + s.get("STAGEFAIL")); }
        if (t.equals("TB")) System.out.println("RESULT STAGE " + p.name() + " | " + key + " | rows=" + (s.containsKey("count") ? s.get("count") : "?") + (oracle ? "" : " same=" + same + " diff=" + diff));
      }
      if (stage == 1 || stage == 4) { db.async().waitCompletion(); db.close(); db = open(f); }
    }
    System.out.println("RESULT PATH " + p.name() + " | refusalDiffs=" + refDiff + " | asyncErrors=" + nAsyncErr + " | errs=" + ERRS.stream().limit(3).map(x -> x.replaceAll("\\s+", " ")).map(x -> x.substring(0, Math.min(140, x.length()))).toList());
    ERRS.clear(); db.close(); try { f.open().drop(); } catch (Throwable e) {}
  }

  /** one call carrying [valid, a row whose host is 3000 chars (the oracle refuses it), valid]: what is stored, what the caller saw */
  static void neighbors(String dir, List<P> ps) throws Exception {
    for (P p : ps) {
      DatabaseFactory f = new DatabaseFactory(dir + "/n-" + p.name()); if (f.exists()) f.open().drop();
      Database db = f.create(); db.async().onError(e -> ERRS.add("async:" + e)); createType(db, "TN"); db.getSchema().createDocumentType("Stg"); ERRS.clear();
      List<R> rs = List.of(new R(1, BASE + 1000, "ok1", "h1", "r1", 10, 1L, 1.0, "abc", true), new R(2, BASE + 2000, "host=3000chars", "h".repeat(3000), "r1", 10, 1L, 1.0, "abc", true), new R(3, BASE + 3000, "ok3", "h1", "r1", 10, 1L, 1.0, "abc", true));
      String threw = "none"; try { p.w().write(db, "TN", rs); db.async().waitCompletion(); } catch (Throwable e) { threw = e.getClass().getSimpleName(); if (db.isTransactionActive()) db.rollback(); try { db.async().waitCompletion(); } catch (Throwable ig) {} }
      System.out.println("RESULT NEIGHBORS " + p.name() + " | caller saw: " + threw + " | stored " + count(db, "TN") + " of 3 | async errors: " + ERRS.stream().map(x -> x.replaceAll("\\s+", " ")).map(x -> x.substring(0, Math.min(110, x.length()))).toList());
      db.close(); try { f.open().drop(); } catch (Throwable e) {}
    }
  }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT java=" + System.getProperty("java.version")); System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    List<R> B0 = stream(42); List<R> A = new ArrayList<>(invalid()); A.addAll(specials()); A.addAll(extremeTs());
    List<W> mix = List.of(sqlTx(25), asyncAppend(2, 25, 1), asyncBatch(2, 25), gateway(), sqlValues(25));
    List<P> ps = new ArrayList<>(List.of(new P("oracle-sql-tx", sqlTx(50), true), new P("sql-autocommit", sqlAuto(), true), new P("sql-values", sqlValues(100), false),
        new P("sql-insert-from-select", sqlSelect(), false), new P("async-sql-l1", asyncSql(1), true), new P("async-sql-l4", asyncSql(4), true), new P("async-tx-l4", asyncTx(4, 20), true),
        new P("async-append-l1-b1", asyncAppend(1, 1, 1), false), new P("async-append-l1-b500", asyncAppend(1, 500, 1), false), new P("async-append-l2-b50", asyncAppend(2, 50, 1), false),
        new P("async-append-l4-b50", asyncAppend(4, 50, 1), false), new P("async-append-l4-b7-mt4", asyncAppend(4, 7, 4), false), new P("async-batch-l1-b500", asyncBatch(1, 500), false),
        new P("async-batch-l4-b50", asyncBatch(4, 50), false), new P("gateway-write", gateway(), true), new P("raw-engine-appendBatch", rawEngine(), false), new P("mixed", mixed(mix), false), new P("async-append-l4-b50+concurrent-compactAll", withCompaction(asyncAppend(4, 50, 1)), false), new P("sql-tx+concurrent-compactAll", withCompaction(sqlTx(50)), true)));
    String filt = a.length > 1 ? a[1] : ".*";
    java.io.PrintStream real = System.out;
    for (int pass = 0; pass < 2; pass++) { ORACLE.clear(); OUT_A.clear(); VALS.clear(); if (pass == 0) System.setOut(new java.io.PrintStream(java.io.OutputStream.nullOutputStream())); else System.setOut(real);
    for (P p : ps) { if (!p.name().startsWith("oracle") && !p.name().matches(filt)) continue;
      try { runPath(p, a[0], A, B0, p.name().startsWith("oracle")); } catch (Throwable e) { System.out.println("RESULT PATHFAIL " + p.name() + " | " + e); e.printStackTrace(); } } }
    neighbors(a[0], ps.stream().filter(p -> p.name().matches("oracle.*|sql-values|async-append-l1-b500|async-batch-l1-b500|gateway-write|raw.*")).toList());
    System.out.println("RESULT done");
    System.exit(0);
  }
}
