// REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.graph.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.*;

/**
 * Crash WRITE|VERIFY WL(doc|graph|vec|ts) THREADS DIR       env GAV=ASYNCHRONOUS|SYNCHRONOUS (graph only)
 * write: creates DIR/db, starts THREADS writers (+ a compactor for ts); every transaction is logged to DIR/log/WL-t<i>.log: "P id ops" before the commit (write(2), survives kill -9),
 *   "C id" after commit() returned (fsynced), "A id reason" if the transaction failed. Touches DIR/READY once the writers run. The harness kills the container with SIGKILL.
 * verify: reopens DIR/db, replays the logs (threads own disjoint keys), compares the stored state per thread with the model: CLEAN, LOSS (the last whole committed transactions missing), CAND (anything else),
 *   then checks indexes / edge lists / views against the records, then clean close + reopen and the same again.
 */
public class Crash {
  static String WL, DIR; static int NT; static final long M = 1_000_000L; static final long T0 = 1_767_225_600_000L;
  static final int MULT = Integer.parseInt(System.getenv("BIG") == null ? "1" : System.getenv("BIG")); static final double VINS = Double.parseDouble(System.getenv("VINS") == null ? "0.6" : System.getenv("VINS"));
  static final int DIM = 16; static final int NK = 50;
  static final AtomicBoolean stop = new AtomicBoolean();

  // ---------------- logging
  static class Log {
    final FileOutputStream fo; Log(final String f) throws IOException { fo = new FileOutputStream(f, true); }
    void w(final String s) throws IOException { fo.write(s.getBytes(StandardCharsets.UTF_8)); }
    void p(final long id, final String ops) throws IOException { w("P " + id + " " + ops + "\n"); }
    void c(final long id) throws IOException { w("C " + id + "\n"); if (!"0".equals(System.getenv("LOGSYNC"))) fo.getFD().sync(); }
    void a(final long id, final String why) throws IOException { w("A " + id + " " + why.replace('\n', ' ') + "\n"); }
  }
  static class Tx { long id; String ops; char st = ' '; String why = ""; }

  static List<Tx> readLog(final Path f) throws IOException {
    final List<Tx> l = new ArrayList<>(); final Map<Long, Tx> by = new HashMap<>();
    if (!Files.exists(f)) return l;
    for (final String ln : Files.readAllLines(f, StandardCharsets.UTF_8)) {
      if (ln.length() < 3) continue;
      final String[] x = ln.split(" ", 3);
      if (x.length < 2) continue;
      long id; try { id = Long.parseLong(x[1]); } catch (final NumberFormatException e) { continue; }
      if (x[0].equals("P")) { if (x.length < 3 || !ln.endsWith("")) continue; final Tx t = new Tx(); t.id = id; t.ops = x[2]; l.add(t); by.put(id, t); }
      else if (x[0].equals("C")) { final Tx t = by.get(id); if (t != null) t.st = 'C'; }
      else if (x[0].equals("A")) { final Tx t = by.get(id); if (t != null) { t.st = 'A'; t.why = x.length > 2 ? x[2] : ""; } }
    }
    return l;
  }

  // ---------------- model: apply an op to a state map (key -> value)
  static String hostOf(final long n) { return "h" + ((n % M) % 4); }
  static String valOf(final long n) { return String.valueOf(((n % M) % 97) * 0.5); }
  static long tsOf(final long n) { return T0 + ((n % M) * 4 + n / M) * 1000L; }
  static long nOf(final long ts) { final long idx = (ts - T0) / 1000L; return (idx % 4) * M + idx / 4; }

  static void apply(final Map<String, String> m, final String op, final Map<String, String> undo) {
    final String[] f = op.split(",");
    switch (f[0]) {
    case "I", "U" -> put(m, undo, WL.equals("doc") ? f[1] : "p" + f[1], WL.equals("doc") ? f[2] + "|" + f[3] : "");
    case "D" -> del(m, undo, WL.equals("doc") ? f[1] : "p" + f[1]);
    case "NV" -> put(m, undo, "v" + f[1], "");
    case "AE" -> put(m, undo, "e" + f[1], f[2] + ">" + f[3]);
    case "DE" -> del(m, undo, "e" + f[1]);
    case "DV" -> { del(m, undo, "v" + f[1]); for (int i = 3; i < f.length; i++) del(m, undo, "e" + f[i]); }
    case "S" -> { final long n0 = Long.parseLong(f[1]); final int c = Integer.parseInt(f[2]); for (int i = 0; i < c; i++) put(m, undo, "s" + (n0 + i), hostOf(n0 + i) + "|" + valOf(n0 + i)); }
    default -> throw new IllegalStateException(op);
    }
  }
  static void put(final Map<String, String> m, final Map<String, String> undo, final String k, final String v) { if (undo != null && !undo.containsKey(k)) undo.put(k, m.get(k)); m.put(k, v); }
  static void del(final Map<String, String> m, final Map<String, String> undo, final String k) { if (undo != null && !undo.containsKey(k)) undo.put(k, m.get(k)); m.remove(k); }
  static long owner(final String key) { final long id = Long.parseLong(key.replaceAll("^[a-z]+", "").replaceAll("[|].*", "")); return id / M; }

  // ---------------- generators (one per writer thread, model kept in step with COMMITTED transactions only)
  static class Gen {
    final int t; final Random r; final Map<String, String> st = new HashMap<>();
    long cnt = 0, uc = 0; final ArrayList<String> ids = new ArrayList<>();   // doc ids / pids / vids
    final ArrayList<Long> es = new ArrayList<>(); final Map<Long, Set<Long>> inc = new HashMap<>(); final Map<Long, long[]> ends = new HashMap<>();
    Gen(final int t) { this.t = t; this.r = new Random(System.nanoTime() ^ (t * 7919L)); }
    long nid() { return t * M + (cnt++); }
    String u() { return "u" + t + "." + (uc++); }
    String gen() {
      final List<String> ops = new ArrayList<>(); final Set<String> touched = new HashSet<>();
      switch (WL) {
      case "doc" -> {
        final int n = (2 + r.nextInt(7)) * MULT;
        for (int i = 0; i < n; i++) {
          final double x = r.nextDouble();
          if (x < 0.35 || ids.size() < 5) { final long id = nid(); ops.add("I," + id + "," + r.nextInt(NK) + "," + u()); }
          else if (x < 0.75) { final String id = pick(touched); if (id != null) ops.add("U," + id + "," + r.nextInt(NK) + "," + (r.nextInt(10) < 3 ? st.get(id).split("[|]")[1] : u())); }
          else if (x < 0.90) { final String id = pick(touched); if (id != null) ops.add("D," + id); }
          else { final String a = pick(touched), b = pick(touched); if (a != null && b != null) { ops.add("D," + a); ops.add("U," + b + "," + r.nextInt(NK) + "," + st.get(a).split("[|]")[1]); } }
        }
      }
      case "vec" -> {
        final int n = (1 + r.nextInt(4)) * MULT;
        for (int i = 0; i < n; i++) {
          if (r.nextDouble() < VINS || ids.size() < 20) ops.add("I," + nid()); else { final String id = pick(touched); if (id != null) ops.add("D," + id); }
        }
      }
      case "ts" -> { final int c = 20 + r.nextInt(80); ops.add("S," + (t * M + cnt) + "," + c); cnt += c; }
      case "graph" -> {
        final double x = r.nextDouble();
        if (x < 0.3 || ids.size() < 10) {
          final long vid = nid(); ops.add("NV," + vid);
          final int ne = (1 + r.nextInt(3)) * MULT; for (int i = 0; i < ne; i++) ops.add("AE," + nid() + "," + vid + "," + (-1 - r.nextInt(3)));
        } else if (x < 0.62) {
          final int ne = (1 + r.nextInt(3)) * MULT;
          for (int i = 0; i < ne; i++) { final String a = ids.get(r.nextInt(ids.size())); final long to = r.nextBoolean() ? -1 - r.nextInt(3) : Long.parseLong(ids.get(r.nextInt(ids.size()))); ops.add("AE," + nid() + "," + a + "," + to); }
        } else if (x < 0.78) {
          final int ne = (1 + r.nextInt(3)) * MULT; final Set<Long> d = new HashSet<>();
          for (int i = 0; i < ne && !es.isEmpty(); i++) { final long e = es.get(r.nextInt(es.size())); if (d.add(e)) ops.add("DE," + e); }
        } else {
          final String v = ids.get(r.nextInt(ids.size())); final StringBuilder sb = new StringBuilder("DV," + v + "," + (r.nextBoolean() ? "c" : "s"));
          for (final long e : inc.getOrDefault(Long.parseLong(v), Set.of())) sb.append(',').append(e);
          ops.add(sb.toString());
        }
      }
      }
      if (ops.isEmpty()) return gen();
      return String.join(";", ops);
    }
    String pick(final Set<String> touched) {
      if (WL.equals("doc")) { for (int tries = 0; tries < 10 && !ids.isEmpty(); tries++) { final String id = ids.get(r.nextInt(ids.size())); if (touched.add(id)) return id; } return null; }
      for (int tries = 0; tries < 10 && !ids.isEmpty(); tries++) { final String id = ids.get(r.nextInt(ids.size())); if (touched.add(id)) return id; } return null;
    }
    /** called after a committed transaction */
    void committed(final String opsLine) {
      for (final String op : opsLine.split(";")) {
        final String[] f = op.split(",");
        apply(st, op, null);
        switch (f[0]) {
        case "I" -> ids.add(f[1]);
        case "D" -> ids.remove(f[1]);
        case "NV" -> ids.add(f[1]);
        case "AE" -> { final long e = Long.parseLong(f[1]), a = Long.parseLong(f[2]), b = Long.parseLong(f[3]); es.add(e); ends.put(e, new long[] { a, b });
          inc.computeIfAbsent(a, k -> new HashSet<>()).add(e); if (b >= 0) inc.computeIfAbsent(b, k -> new HashSet<>()).add(e); }
        case "DE" -> removeEdge(Long.parseLong(f[1]));
        case "DV" -> { ids.remove(f[1]); for (int i = 3; i < f.length; i++) removeEdge(Long.parseLong(f[i])); inc.remove(Long.parseLong(f[1])); }
        default -> { }
        }
      }
    }
    void removeEdge(final long e) { final long[] ab = ends.remove(e); es.remove(Long.valueOf(e)); if (ab != null) { final Set<Long> s = inc.get(ab[0]); if (s != null) s.remove(e); if (ab[1] >= 0) { final Set<Long> s2 = inc.get(ab[1]); if (s2 != null) s2.remove(e); } } }
  }

  static float[] vec(final long pid) { final Random r = new Random(pid * 7919 + 13); final float[] v = new float[DIM]; for (int i = 0; i < DIM; i++) v[i] = r.nextFloat(); return v; }

  // ---------------- executing ops
  static void exec(final Database db, final String line, final Map<Long, MutableVertex> local) {
    for (final String op : line.split(";")) {
      final String[] f = op.split(",");
      switch (f[0]) {
      case "I" -> { if (WL.equals("doc")) db.command("sql", "INSERT INTO T SET id = ?, k = ?, u = ?", Long.parseLong(f[1]), Integer.parseInt(f[2]), f[3]);
                    else db.newVertex("P").set("pid", Long.parseLong(f[1])).set("embedding", vec(Long.parseLong(f[1]))).save(); }
      case "U" -> db.command("sql", "UPDATE T SET k = ?, u = ? WHERE id = ?", Integer.parseInt(f[2]), f[3], Long.parseLong(f[1]));
      case "D" -> { if (WL.equals("doc")) db.command("sql", "DELETE FROM T WHERE id = ?", Long.parseLong(f[1]));
                    else db.command("sql", "DELETE FROM P WHERE pid = ?", Long.parseLong(f[1])); }
      case "NV" -> local.put(Long.parseLong(f[1]), db.newVertex("V").set("vid", Long.parseLong(f[1])).save());
      case "AE" -> { final Vertex a = vtx(db, Long.parseLong(f[2]), local), b = vtx(db, Long.parseLong(f[3]), local);
                     a.modify().newEdge("E", b, "eid", Long.parseLong(f[1])); }
      case "DE" -> { final IndexCursor c = db.lookupByKey("E", "eid", Long.parseLong(f[1])); if (!c.hasNext()) throw new IllegalStateException("edge " + f[1] + " not found"); c.next().asEdge().delete(); }
      case "DV" -> { if (f[2].equals("c")) db.command("opencypher", "MATCH (v:V {vid: " + f[1] + "}) DETACH DELETE v"); else vtx(db, Long.parseLong(f[1]), local).delete(); }
      case "S" -> { final long n0 = Long.parseLong(f[1]); final int c = Integer.parseInt(f[2]); for (int i = 0; i < c; i++) db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = ?", tsOf(n0 + i), hostOf(n0 + i), Double.parseDouble(valOf(n0 + i))); }
      default -> throw new IllegalStateException(op);
      }
    }
  }
  static Vertex vtx(final Database db, final long vid, final Map<Long, MutableVertex> local) {
    final MutableVertex l = local.get(vid); if (l != null) return l;
    final IndexCursor c = db.lookupByKey("V", "vid", vid); if (!c.hasNext()) throw new IllegalStateException("vertex " + vid + " not found"); return c.next().asVertex();
  }
  static void runTx(final Database db, final String ops) {
    for (int att = 0; ; att++) {
      try { db.begin(); exec(db, ops, new HashMap<>()); db.commit(); return; }
      catch (final NeedRetryException e) { try { if (db.isTransactionActive()) db.rollback(); } catch (final Throwable ignore) { } if (att >= 60) throw e; }
      catch (final Throwable e) { try { if (db.isTransactionActive()) db.rollback(); } catch (final Throwable ignore) { } throw e; }
    }
  }

  // ---------------- write
  static void setup(final Database db) {
    switch (WL) {
    case "doc" -> { final var t = db.getSchema().createDocumentType("T"); t.createProperty("id", com.arcadedb.schema.Type.LONG); t.createProperty("k", com.arcadedb.schema.Type.INTEGER); t.createProperty("u", com.arcadedb.schema.Type.STRING);
      db.command("sql", "CREATE INDEX ON T (id) UNIQUE"); db.command("sql", "CREATE INDEX ON T (u) UNIQUE"); db.command("sql", "CREATE INDEX ON T (k) NOTUNIQUE"); }
    case "graph" -> { db.getSchema().createVertexType("V").createProperty("vid", com.arcadedb.schema.Type.LONG); db.getSchema().createEdgeType("E").createProperty("eid", com.arcadedb.schema.Type.LONG);
      db.command("sql", "CREATE INDEX ON V (vid) UNIQUE"); db.command("sql", "CREATE INDEX ON E (eid) UNIQUE");
      db.transaction(() -> { for (int i = 1; i <= 3; i++) db.newVertex("V").set("vid", (long) -i).save(); });
      final String gav = System.getenv("GAV");
      if (gav != null && !gav.isEmpty() && !gav.equals("none")) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (E) UPDATE MODE " + gav);
        for (int i = 0; i < 600 && !gavStatus(db).equals("READY"); i++) sleep(100); } }
    case "vec" -> { final var t = db.getSchema().createVertexType("P"); t.createProperty("pid", com.arcadedb.schema.Type.LONG); t.createProperty("embedding", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      db.command("sql", "CREATE INDEX ON P (pid) UNIQUE");
      db.command("sql", "CREATE INDEX ON P (embedding) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64 }"); }
    case "ts" -> db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE) SHARDS " + System.getProperty("shards", "2"));
    }
  }
  static void sleep(final long ms) { try { Thread.sleep(ms); } catch (final InterruptedException e) { throw new RuntimeException(e); } }
  static String gavStatus(final Database db) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; } }

  static void write() throws Exception {
    Files.createDirectories(Path.of(DIR, "log"));
    final Database db = new DatabaseFactory(DIR + "/db").create();
    setup(db);
    for (int t = 0; t < NT; t++) {
      final int tt = t;
      final Thread th = new Thread(() -> {
        try {
          final Log lg = new Log(DIR + "/log/" + WL + "-t" + tt + ".log"); final Gen g = new Gen(tt);
          for (long id = 0; !stop.get(); id++) {
            final String ops = g.gen(); lg.p(id, ops);
            try { runTx(db, ops); lg.c(id); g.committed(ops); }
            catch (final Throwable e) { lg.a(id, e.getClass().getSimpleName() + ": " + e.getMessage()); }
          }
        } catch (final Throwable e) { e.printStackTrace(); }
      }, "w" + t);
      th.start();
    }
    // 2026-10-20: VCOMPACT=1 compacts the vector index from its own thread while the writers run (the crash gap left on 2026-10-17)
    if (WL.equals("vec") && "1".equals(System.getenv("VCOMPACT"))) new Thread(() -> { final Random r = new Random(); long n = 0; while (!stop.get()) { sleep(300 + r.nextInt(1200)); try { ((com.arcadedb.index.IndexInternal) db.getSchema().getIndexByName("P[embedding]")).compact(); n++; Files.writeString(Path.of(DIR, "compactions"), n + "\n"); } catch (final Throwable e) { System.out.println("vector compact threw " + e); } } }, "vcompactor").start();
    if (WL.equals("ts")) new Thread(() -> { final Random r = new Random(); long n = 0; while (!stop.get()) { sleep(300 + r.nextInt(1200)); try { db.command("sql", "COMPACT TIMESERIES TYPE T"); n++; Files.writeString(Path.of(DIR, "compactions"), n + "\n"); } catch (final Throwable e) { try { Files.writeString(Path.of(DIR, "compact-errors"), e + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND); } catch (final IOException ignore) { } } } }, "compactor").start();
    Files.writeString(Path.of(DIR, "READY"), "1");
    System.out.println("READY"); System.out.flush();
    while (!Files.exists(Path.of(DIR, "STOP"))) Thread.sleep(100);
    stop.set(true); Thread.sleep(1500); db.close(); System.out.println("CLEAN-STOP"); System.exit(0);
  }

  // ---------------- verify
  static final List<String> known = new ArrayList<>(); static final List<String> cands = new ArrayList<>(); static final List<String> losses = new ArrayList<>();
  static void cand(final String s) { cands.add(s); System.out.println("  CAND " + s); }

  static Map<String, String> scan(final Database db) {
    final Map<String, String> m = new HashMap<>();
    switch (WL) {
    case "doc" -> { final Iterator<Record> it = db.iterateType("T", true); while (it.hasNext()) { final Document d = it.next().asDocument(); m.put(String.valueOf(((Number) d.get("id")).longValue()), ((Number) d.get("k")).intValue() + "|" + d.get("u")); } }
    case "vec" -> { final Iterator<Record> it = db.iterateType("P", true); while (it.hasNext()) m.put("p" + ((Number) it.next().asVertex().get("pid")).longValue(), ""); }
    case "graph" -> { final Map<RID, Long> vid = new HashMap<>(); final Iterator<Record> it = db.iterateType("V", true);
      while (it.hasNext()) { final Vertex v = it.next().asVertex(); final long id = ((Number) v.get("vid")).longValue(); vid.put(v.getIdentity(), id); if (id >= 0) m.put("v" + id, ""); }
      final Iterator<Record> ie = db.iterateType("E", true);
      while (ie.hasNext()) { final Edge e = ie.next().asEdge(); final Long a = vid.get(e.getOut()), b = vid.get(e.getIn()); m.put("e" + ((Number) e.get("eid")).longValue(), (a == null ? "DANGLING" + e.getOut() : a) + ">" + (b == null ? "DANGLING" + e.getIn() : b)); } }
    case "ts" -> { try (ResultSet rs = db.query("sql", "SELECT ts, host, v FROM T")) { while (rs.hasNext()) { final Result r = rs.next(); final long ms = millis(r.getProperty("ts")); final long n = nOf(ms);
        final String key = "s" + n; final String val = r.getProperty("host") + "|" + r.<Object>getProperty("v"); if (m.put(key, val) != null) m.put(key, "DUPLICATE|" + val); } } }
    }
    return m;
  }
  static long millis(final Object o) {
    if (o instanceof Number n) return n.longValue(); if (o instanceof Date d) return d.getTime(); if (o instanceof java.time.Instant i) return i.toEpochMilli();
    if (o instanceof java.time.LocalDateTime l) return l.toInstant(java.time.ZoneOffset.UTC).toEpochMilli(); throw new IllegalStateException("ts type " + o.getClass());
  }

  /** compare the stored state with the log, per thread. Returns the log-derived expected state (all committed + applied in-doubt) for later checks. */
  static Map<String, String> compare(final Map<String, String> actual, final String phase) throws IOException {
    final Map<String, String> expected = new HashMap<>(); int inDoubt = 0, inDoubtApplied = 0, aborted = 0, committed = 0, lostTotal = 0;
    final Map<String, String> actualOf = new HashMap<>(actual);
    for (int t = 0; t < NT; t++) {
      final List<Tx> txs = readLog(Path.of(DIR, "log", WL + "-t" + t + ".log"));
      final Map<String, String> F = new HashMap<>(); final List<Map<String, String>> undos = new ArrayList<>(); Tx doubt = null; int nC = 0;
      for (final Tx x : txs) { if (x.st == 'C') { final Map<String, String> u = new HashMap<>(); for (final String op : x.ops.split(";")) apply(F, op, u); undos.add(u); nC++; } else if (x.st == 'A') aborted++; else doubt = x; }
      committed += nC;
      final Map<String, String> A = new HashMap<>(); final long ft = t;
      for (final var e : actual.entrySet()) if (owner(e.getKey()) == ft) A.put(e.getKey(), e.getValue());
      Map<String, String> exp = F; String cls = "CLEAN";
      if (!A.equals(F)) {
        boolean ok = false;
        if (doubt != null) { final Map<String, String> F2 = new HashMap<>(F); for (final String op : doubt.ops.split(";")) apply(F2, op, null); if (A.equals(F2)) { ok = true; exp = F2; inDoubtApplied++; } }
        if (doubt != null) inDoubt++;
        if (!ok && WL.equals("ts") && doubt != null) {   // time series rows are not transactional (known, TsPartialTx 2026-10-11): rows of the in-flight transaction may be stored
          final Set<String> dk = new HashSet<>(); final Map<String, String> tmp = new HashMap<>(); for (final String op : doubt.ops.split(";")) apply(tmp, op, null); dk.addAll(tmp.keySet());
          boolean sub = A.size() >= F.size(); for (final var e : F.entrySet()) if (!e.getValue().equals(A.get(e.getKey()))) sub = false;
          if (sub) for (final String k : A.keySet()) if (!F.containsKey(k) && !(dk.contains(k) && tmp.get(k).equals(A.get(k)))) sub = false;
          if (sub) { ok = true; exp = new HashMap<>(A); cls = "KNOWN"; known.add(phase + " thread " + t + ": " + (A.size() - F.size()) + " of " + dk.size() + " rows of the in-flight (uncommitted) transaction are stored"); }
        }
        if (!ok) {
          final Map<String, String> cur = new HashMap<>(F); int mis = 0; final Set<String> keys = new HashSet<>(F.keySet()); keys.addAll(A.keySet());
          for (final String k : keys) if (!Objects.equals(cur.get(k), A.get(k))) mis++;
          int back = 0;
          for (int i = undos.size() - 1; i >= 0 && i >= undos.size() - 400 && !ok; i--) {
            for (final var e : undos.get(i).entrySet()) { final String k = e.getKey(); final boolean before = !Objects.equals(cur.get(k), A.get(k)); if (e.getValue() == null) cur.remove(k); else cur.put(k, e.getValue()); final boolean after = !Objects.equals(cur.get(k), A.get(k)); mis += (after ? 1 : 0) - (before ? 1 : 0); }
            back++; if (mis == 0) { ok = true; exp = cur; }
          }
          if (ok) { cls = "LOSS"; lostTotal += back; losses.add("thread " + t + " " + phase + ": last " + back + " committed transaction(s) missing as a whole (of " + nC + ")"); }
          else {
            cls = "CAND"; final List<String> miss = new ArrayList<>(), extra = new ArrayList<>(), wrong = new ArrayList<>();
            for (final var e : F.entrySet()) { final String a = A.get(e.getKey()); if (a == null) miss.add(e.getKey()); else if (!a.equals(e.getValue())) wrong.add(e.getKey() + " stored=" + a + " expected=" + e.getValue()); }
            for (final String k : A.keySet()) if (!F.containsKey(k)) extra.add(k);
            final String first = !miss.isEmpty() ? miss.get(0) : !extra.isEmpty() ? extra.get(0) : wrong.isEmpty() ? "?" : wrong.get(0).split(" ")[0];
            String inTx = "none"; for (final Tx x : txs) for (final String op : x.ops.split(";")) { final String[] f = op.split(","); if (op.contains("," + first.replaceAll("^[a-z]+", "") + ",") || op.endsWith("," + first.replaceAll("^[a-z]+", "")) ) inTx = "tx " + x.id + " status '" + x.st + "' " + (x.why.isEmpty() ? "" : x.why) + " ops " + (x.ops.length() > 200 ? x.ops.substring(0, 200) : x.ops); }
            cand(phase + " thread " + t + ": stored state matches no whole-transaction prefix: expected " + F.size() + " keys, stored " + A.size() + ", missing " + miss.size() + " " + head(miss) + ", extra " + extra.size() + " " + head(extra) + ", wrong value " + wrong.size() + " " + head(wrong) + "; first diff key in " + inTx + "; committed txs " + nC + ", aborted so far " + aborted + ", in doubt " + (doubt == null ? "none" : doubt.id));
          }
        }
      } else if (doubt != null) inDoubt++;
      expected.putAll(exp);
    }
    System.out.println("  " + phase + ": committed txs in logs " + committed + ", aborted " + aborted + ", in doubt " + inDoubt + " (applied " + inDoubtApplied + "), stored keys " + actual.size() + ", expected " + expected.size() + (lostTotal > 0 ? ", LOST whole txs " + lostTotal : ""));
    return expected;
  }
  static String head(final List<String> l) { return l.size() > 3 ? l.subList(0, 3).toString() : l.toString(); }

  static void checkDatabase(final Database db, final String phase) {
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) {
      while (rs.hasNext()) {
        final Result r = rs.next(); final String js = r.toJSON().toString(); long bad = 0;
        for (final String p : r.getPropertyNames()) if (p.toLowerCase().contains("error") || p.toLowerCase().contains("corrupt") || p.toLowerCase().contains("invalid") || p.toLowerCase().contains("missing") || p.toLowerCase().contains("dangling")) { final Object o = r.getProperty(p); if (o instanceof Number n) bad += n.longValue(); else if (o instanceof Collection<?> c) bad += c.size(); }
        System.out.println("  CHECK DATABASE " + phase + ": " + (js.length() > 600 ? js.substring(0, 600) : js));
        if (bad > 0) cand(phase + " CHECK DATABASE reports " + bad + " problems: " + (js.length() > 400 ? js.substring(0, 400) : js));
      }
    } catch (final Throwable e) { cand(phase + " CHECK DATABASE threw " + e); }
  }

  static void verifyDoc(final Database db, final Map<String, String> actual, final String phase) {
    long cnt; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { cnt = ((Number) rs.next().getProperty("c")).longValue(); }
    if (cnt != actual.size()) cand(phase + " count(*) " + cnt + " != scanned records " + actual.size());
    final int[] byK = new int[NK]; for (final String v : actual.values()) byK[Integer.parseInt(v.split("[|]")[0])]++;
    for (int k = 0; k < NK; k++) {
      long c; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE k = ?", k)) { c = ((Number) rs.next().getProperty("c")).longValue(); }
      long c2; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE k + 0 = ?", k)) { c2 = ((Number) rs.next().getProperty("c")).longValue(); }
      if (c != byK[k] || c2 != byK[k]) cand(phase + " k=" + k + ": index count " + c + ", expression(scan) count " + c2 + ", records " + byK[k]);
    }
    for (final String nm : new String[] { "T[id]", "T[u]", "T[k]" }) { final long e = db.getSchema().getIndexByName(nm).countEntries(); if (e != actual.size()) cand(phase + " index " + nm + " has " + e + " entries but " + actual.size() + " records; " + dumpIndex(db, nm)); }
    final Index iu = db.getSchema().getIndexByName("T[u]"), ii = db.getSchema().getIndexByName("T[id]"); int bad = 0;
    for (final var e : actual.entrySet()) {
      final String u = e.getValue().split("[|]")[1]; final IndexCursor c = iu.get(new Object[] { u });
      if (!c.hasNext()) { if (bad++ < 3) cand(phase + " unique index u has no entry for stored doc id " + e.getKey() + " u=" + u); continue; }
      final Document d = c.next().asDocument(); if (((Number) d.get("id")).longValue() != Long.parseLong(e.getKey()) || c.hasNext()) { if (bad++ < 3) cand(phase + " unique index u=" + u + " points to doc id " + d.get("id") + ", record is id " + e.getKey()); }
      final IndexCursor c2 = ii.get(new Object[] { Long.parseLong(e.getKey()) });
      if (!c2.hasNext() || !Objects.equals(((Number) c2.next().asDocument().get("id")).longValue(), Long.parseLong(e.getKey()))) { if (bad++ < 3) cand(phase + " unique index id has no/wrong entry for id " + e.getKey()); }
    }
    // removed keys must be gone from the unique indexes
    final Set<String> liveU = new HashSet<>(); for (final String v : actual.values()) liveU.add(v.split("[|]")[1]);
    int stale = 0;
    try { for (int t = 0; t < NT; t++) for (final Tx x : readLog(Path.of(DIR, "log", WL + "-t" + t + ".log"))) if (x.st == 'C') for (final String op : x.ops.split(";")) { final String[] f = op.split(",");
      if ((f[0].equals("I") || f[0].equals("U")) && !liveU.contains(f[3]) && iu.get(new Object[] { f[3] }).hasNext()) { if (stale++ < 3) cand(phase + " unique index u still has an entry for removed value " + f[3]); }
      if (f[0].equals("D") && !actual.containsKey(f[1]) && ii.get(new Object[] { Long.parseLong(f[1]) }).hasNext()) { if (stale++ < 3) cand(phase + " unique index id still has an entry for deleted id " + f[1]); } } } catch (final IOException e) { throw new RuntimeException(e); }
    System.out.println("  " + phase + " doc index checks done (stale/missing found: " + (bad + stale) + ")");
  }

  static String dumpIndex(final Database db, final String nm) {
    try {
      final var idx = (com.arcadedb.index.TypeIndex) db.getSchema().getIndexByName(nm); final IndexCursor c = idx.iterator(true);
      long total = 0, dup = 0, dangling = 0, wrong = 0; final Set<String> seen = new HashSet<>(); final List<String> ex = new ArrayList<>();
      while (c.hasNext()) { final Identifiable id = c.next(); final Object[] ks = c.getKeys(); total++;
        final String pair = Arrays.toString(ks) + id.getIdentity(); if (!seen.add(pair)) { dup++; if (ex.size() < 4) ex.add("dup " + pair); continue; }
        try { final Document d = id.getRecord().asDocument(); if (!String.valueOf(d.get("k")).equals(String.valueOf(ks[0]))) { wrong++; if (ex.size() < 4) ex.add("entry k=" + ks[0] + " rid " + id.getIdentity() + " record k=" + d.get("k")); } }
        catch (final Throwable t) { dangling++; if (ex.size() < 4) ex.add("entry k=" + ks[0] + " rid " + id.getIdentity() + " record missing"); } }
      return "iterated " + total + " entries, duplicate (key,rid) " + dup + ", pointing at a missing record " + dangling + ", key differs from record " + wrong + " " + ex;
    } catch (final Throwable t) { return "dump threw " + t; }
  }
  static void verifyVec(final Database db, final Map<String, String> actual, final String phase) {
    long cnt; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM P")) { cnt = ((Number) rs.next().getProperty("c")).longValue(); }
    if (cnt != actual.size()) cand(phase + " count(*) " + cnt + " != scanned " + actual.size());
    for (final String nm : new String[] { "P[pid]" }) { final long e = db.getSchema().getIndexByName(nm).countEntries(); if (e != actual.size()) cand(phase + " index " + nm + " entries " + e + " != records " + actual.size()); }
    final List<Long> live = new ArrayList<>(); for (final String k : actual.keySet()) live.add(Long.parseLong(k.substring(1))); Collections.sort(live);
    final Random r = new Random(1); final List<Long> probe = new ArrayList<>(live.size() <= 3000 ? live : live.subList(0, 0));
    if (live.size() > 3000) { for (int i = 0; i < 2000; i++) probe.add(live.get(r.nextInt(live.size()))); probe.addAll(live.subList(live.size() - 500, live.size())); }
    int selfMiss = 0, errs = 0, staleHit = 0;
    for (final long p : probe) {
      try (ResultSet rs = db.query("sql", "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('P[embedding]', ?, 3, 64))) ORDER BY distance", (Object) vec(p))) {
        if (!rs.hasNext()) { selfMiss++; continue; } if (((Number) rs.next().getProperty("pid")).longValue() != p) selfMiss++;
      } catch (final Throwable e) { if (errs++ < 3) cand(phase + " vector query for live pid " + p + " threw " + e); }
    }
    // deleted pids: removed in the logs and not live
    final List<Long> dead = new ArrayList<>(); try { for (int t = 0; t < NT; t++) for (final Tx x : readLog(Path.of(DIR, "log", WL + "-t" + t + ".log"))) if (x.st == 'C') for (final String op : x.ops.split(";")) { final String[] f = op.split(","); if (f[0].equals("D") && !actual.containsKey("p" + f[1])) dead.add(Long.parseLong(f[1])); } } catch (final IOException e) { throw new RuntimeException(e); }
    Collections.shuffle(dead, r); final Set<Long> liveSet = new HashSet<>(live); final List<Long> allResultsDead = new ArrayList<>();
    for (final long p : dead.subList(0, Math.min(dead.size(), 1500))) {
      try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('P[embedding]', ?, 10, 64)))", (Object) vec(p))) {
        while (rs.hasNext()) { final long q = ((Number) rs.next().getProperty("pid")).longValue(); if (!liveSet.contains(q)) { staleHit++; allResultsDead.add(q); } }
      } catch (final Throwable e) { if (errs++ < 3) cand(phase + " vector query for deleted pid " + p + " threw " + e); }
    }
    if (selfMiss > 0) cand(phase + " vector search: " + selfMiss + " of " + probe.size() + " live pids not returned first by their own exact vector (k=3)");
    if (staleHit > 0) cand(phase + " vector search returned " + staleHit + " results for pids that are not stored (deleted), e.g. " + allResultsDead.subList(0, Math.min(3, allResultsDead.size())));
    System.out.println("  " + phase + " vector checks: probed " + probe.size() + " live, " + Math.min(dead.size(), 1500) + " deleted (of " + dead.size() + ")");
  }

  static void verifyGraph(final Database db, final Map<String, String> actual, final String phase) {
    final Map<RID, Long> vid = new HashMap<>(); final Map<RID, Vertex> vs = new HashMap<>(); { final Iterator<Record> it = db.iterateType("V", true); while (it.hasNext()) { final Vertex v = it.next().asVertex(); vid.put(v.getIdentity(), ((Number) v.get("vid")).longValue()); vs.put(v.getIdentity(), v); } }
    int hubs = 0; for (final long id : vid.values()) if (id < 0) hubs++; if (hubs != 3) cand(phase + " hubs present " + hubs + " of 3");
    final Map<RID, RID[]> edges = new HashMap<>(); { final Iterator<Record> ie = db.iterateType("E", true); while (ie.hasNext()) { final Edge e = ie.next().asEdge(); edges.put(e.getIdentity(), new RID[] { e.getOut(), e.getIn() }); } }
    final Map<RID, Set<RID>> outOf = new HashMap<>(), inOf = new HashMap<>(); int dangling = 0;
    for (final var e : edges.entrySet()) { if (!vid.containsKey(e.getValue()[0]) || !vid.containsKey(e.getValue()[1])) dangling++; outOf.computeIfAbsent(e.getValue()[0], k -> new HashSet<>()).add(e.getKey()); inOf.computeIfAbsent(e.getValue()[1], k -> new HashSet<>()).add(e.getKey()); }
    if (dangling > 0) cand(phase + " " + dangling + " edge records point to a vertex that does not exist");
    int asym = 0, listErr = 0, headDiff = 0; long outTotal = 0, inTotal = 0; final DatabaseInternal di = (DatabaseInternal) db;
    for (final var e : vs.entrySet()) {
      final Vertex v = e.getValue();
      for (final Vertex.DIRECTION dir : new Vertex.DIRECTION[] { Vertex.DIRECTION.OUT, Vertex.DIRECTION.IN }) {
        final Set<RID> got = new HashSet<>(); int n = 0;
        try { for (final Edge x : v.getEdges(dir, "E")) { got.add(x.getIdentity()); n++; } } catch (final Throwable t) { if (listErr++ < 3) cand(phase + " vid " + vid.get(e.getKey()) + " " + dir + " edge list threw " + t); continue; }
        final Set<RID> want = (dir == Vertex.DIRECTION.OUT ? outOf : inOf).getOrDefault(e.getKey(), Set.of());
        if (dir == Vertex.DIRECTION.OUT) outTotal += n; else inTotal += n;
        if (!got.equals(want) || n != got.size()) { if (asym++ < 5) { final Set<RID> a = new HashSet<>(got); a.removeAll(want); final Set<RID> b = new HashSet<>(want); b.removeAll(got); cand(phase + " vid " + vid.get(e.getKey()) + " " + dir + " list vs edge records: in list only " + a.size() + " " + head(a.stream().map(Object::toString).toList()) + ", in records only " + b.size() + " " + head(b.stream().map(Object::toString).toList()) + ", list length " + n + " distinct " + got.size()); } }
        try { final EdgeLinkedList l = di.getGraphEngine().getEdgeHeadChunk((VertexInternal) v, dir); long c2 = 0; if (l != null) for (final Iterator<Pair<RID, RID>> it = l.entryIterator(); it.hasNext(); it.next()) c2++; if (c2 != n) { if (headDiff++ < 3) cand(phase + " vid " + vid.get(e.getKey()) + " " + dir + ": entryIterator " + c2 + " != getEdges " + n); } } catch (final Throwable t) { if (listErr++ < 3) cand(phase + " entryIterator threw " + t); }
      }
    }
    if (outTotal != edges.size() || inTotal != edges.size()) cand(phase + " edge totals: records " + edges.size() + ", sum of out lists " + outTotal + ", sum of in lists " + inTotal);
    System.out.println("  " + phase + " graph checks: vertices " + vid.size() + " edges " + edges.size() + " asym " + asym + " listErr " + listErr + " headDiff " + headDiff + " dangling " + dangling);
    final String st0 = gavStatus(db);
    if (!st0.equals("none")) {
      String st = st0; for (int i = 0; i < 2400 && !st.equals("READY"); i++) { sleep(50); st = gavStatus(db); }
      final Map<Long, Long> dout = new HashMap<>(), din = new HashMap<>(); long pp = 0; for (final var e : edges.values()) { final long a = vid.get(e[0]), b = vid.get(e[1]); dout.merge(a, 1L, Long::sum); din.merge(b, 1L, Long::sum); pp++; }
      final boolean ok = gavOk(db, pp, dout, din);
      System.out.println("  " + phase + " view status " + st0 + " -> " + st + ", answers " + (ok ? "ok" : "WRONG"));
      if (!ok || !st.equals("READY")) { final boolean ok2; db.command("sql", "DROP GRAPH ANALYTICAL VIEW g"); ok2 = gavOk(db, pp, dout, din); cand(phase + " graph analytical view (status " + st0 + " -> " + st + ") answers differ from the record graph; without the view the same queries are " + (ok2 ? "correct (VIEW-ONLY)" : "also wrong (oracle/record issue)")); }
    }
  }
  static boolean gavOk(final Database db, final long pp, final Map<Long, Long> dout, final Map<Long, Long> din) {
    try {
      long n; try (ResultSet rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS n")) { n = ((Number) rs.next().getProperty("n")).longValue(); }
      final Map<Long, Long> o = new HashMap<>(), i = new HashMap<>();
      try (ResultSet rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN a.vid AS p, count(*) AS d")) { while (rs.hasNext()) { final Result r = rs.next(); o.put(((Number) r.getProperty("p")).longValue(), ((Number) r.getProperty("d")).longValue()); } }
      try (ResultSet rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN b.vid AS p, count(*) AS d")) { while (rs.hasNext()) { final Result r = rs.next(); i.put(((Number) r.getProperty("p")).longValue(), ((Number) r.getProperty("d")).longValue()); } }
      System.out.println("    cypher 1-hop " + n + " (records " + pp + "), out-degree groups " + o.size() + "/" + dout.size() + ", in-degree groups " + i.size() + "/" + din.size());
      return n == pp && o.equals(dout) && i.equals(din);
    } catch (final Throwable t) { System.out.println("    cypher threw " + t); return false; }
  }

  static void verifyTs(final Database db, final Map<String, String> actual, final Map<String, String> expected, final String phase) {
    long cnt; try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { cnt = ((Number) rs.next().getProperty("c")).longValue(); }
    if (cnt != actual.size()) cand(phase + " count(*) " + cnt + " != rows returned by SELECT ts, host, v: " + actual.size());
    final Map<String, long[]> exp = new TreeMap<>();   // host -> count, min, max (from the stored rows, which equal the log-derived state when no CAND)
    for (final String k : actual.keySet()) { final long n = Long.parseLong(k.substring(1)); final long ts = tsOf(n); final long[] a = exp.computeIfAbsent(hostOf(n), h -> new long[] { 0, Long.MAX_VALUE, Long.MIN_VALUE }); a[0]++; a[1] = Math.min(a[1], ts); a[2] = Math.max(a[2], ts); }
    final Map<String, long[]> exp2 = new TreeMap<>();
    for (final String k : expected.keySet()) { final long n = Long.parseLong(k.substring(1)); final long ts = tsOf(n); final long[] a = exp2.computeIfAbsent(hostOf(n), h -> new long[] { 0, Long.MAX_VALUE, Long.MIN_VALUE }); a[0]++; a[1] = Math.min(a[1], ts); a[2] = Math.max(a[2], ts); }
    try (ResultSet rs = db.query("sql", "SELECT host, count(*) AS c, min(ts) AS mn, max(ts) AS mx FROM T GROUP BY host")) {
      int groups = 0;
      while (rs.hasNext()) { final Result r = rs.next(); groups++; final String h = r.getProperty("host"); final long[] e = exp.get(h); final long c = ((Number) r.getProperty("c")).longValue(), mn = millis(r.getProperty("mn")), mx = millis(r.getProperty("mx"));
        if (e == null || e[0] != c || e[1] != mn || e[2] != mx) cand(phase + " tag " + h + ": group-by count/min/max " + c + "/" + mn + "/" + mx + " vs stored rows " + (e == null ? "none" : e[0] + "/" + e[1] + "/" + e[2])); }
      if (groups != exp.size()) cand(phase + " group-by returned " + groups + " tags, stored rows have " + exp.size());
    }
    final Random r = new Random(7); final long lo = exp2.values().stream().mapToLong(a -> a[1]).min().orElse(T0), hi = exp2.values().stream().mapToLong(a -> a[2]).max().orElse(T0);
    for (int i = 0; i < 20 && hi > lo; i++) {
      final long a = lo + (long) (r.nextDouble() * (hi - lo)), b = a + (long) (r.nextDouble() * (hi - a)); long want = 0; for (final String k : actual.keySet()) { final long ts = tsOf(Long.parseLong(k.substring(1))); if (ts >= a && ts < b) want++; }
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE ts >= ? AND ts < ?", a, b)) { final long c = ((Number) rs.next().getProperty("c")).longValue(); if (c != want) cand(phase + " window [" + a + "," + b + ") count " + c + " != stored rows in window " + want); }
    }
    System.out.println("  " + phase + " ts checks done: tags " + exp.size());
  }

  static void checks(final Database db, final String phase) throws Exception {
    final long t0 = System.nanoTime();
    final Map<String, String> actual;
    try { actual = scan(db); } catch (final Throwable t) { cand(phase + " scan threw " + t); t.printStackTrace(System.out); return; }
    final Map<String, String> expected = compare(actual, phase);
    try { switch (WL) { case "doc" -> verifyDoc(db, actual, phase); case "vec" -> verifyVec(db, actual, phase); case "graph" -> verifyGraph(db, actual, phase); case "ts" -> verifyTs(db, actual, expected, phase); } } catch (final Throwable t) { cand(phase + " verifier threw " + t); t.printStackTrace(System.out); }
    checkDatabase(db, phase);
    System.out.printf("  %s done in %.1f s%n", phase, (System.nanoTime() - t0) / 1e9);
  }

  static void verify() throws Exception {
    final long t0 = System.nanoTime(); Database db;
    try { db = new DatabaseFactory(DIR + "/db").open(); } catch (final Throwable t) { cand("reopen after kill -9 FAILED: " + t); t.printStackTrace(System.out); finish(); return; }
    System.out.printf("  reopen after kill -9: %.0f ms%n", (System.nanoTime() - t0) / 1e6);
    checks(db, "recovery");
    if (WL.equals("ts")) { try { db.command("sql", "COMPACT TIMESERIES TYPE T"); } catch (final Throwable t) { cand("COMPACT after recovery threw " + t); } checks(db, "after-compact"); }
    if (WL.equals("vec") && "1".equals(System.getenv("VCOMPACT"))) { try { ((com.arcadedb.index.IndexInternal) db.getSchema().getIndexByName("P[embedding]")).compact(); } catch (final Throwable t) { cand("vector compact after recovery threw " + t); } checks(db, "after-compact"); }
    db.close();
    try { db = new DatabaseFactory(DIR + "/db").open(); checks(db, "after-clean-reopen"); db.close(); } catch (final Throwable t) { cand("second reopen FAILED: " + t); }
    finish();
  }
  static void finish() {
    System.out.println("RESULT wl=" + WL + " threads=" + NT + " class=" + (!cands.isEmpty() ? "CAND" : !known.isEmpty() ? "KNOWN-TS-NONATOMIC" : !losses.isEmpty() ? "LOSS" : "CLEAN") + " cands=" + cands.size() + " losses=" + losses.size() + " " + (cands.isEmpty() ? String.join(" | ", losses) + (known.isEmpty() ? "" : known.get(0)) : cands.get(0)));
  }

  public static void main(final String[] a) throws Exception {
    WL = a[1]; NT = Integer.parseInt(a[2]); DIR = a[3];
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", txWalFlush " + com.arcadedb.GlobalConfiguration.TX_WAL_FLUSH.getValueAsInteger() + ", wl " + WL + ", threads " + NT + ", edgeAppendMerge " + com.arcadedb.GlobalConfiguration.GRAPH_EDGE_APPEND_MERGE.getValueAsBoolean() + ", txPageSlotMerge " + com.arcadedb.GlobalConfiguration.TX_PAGE_SLOT_MERGE.getValueAsBoolean() + ", supernodeThreshold " + com.arcadedb.GlobalConfiguration.GRAPH_SUPERNODE_THRESHOLD.getValueAsInteger() + ", stripes " + com.arcadedb.GlobalConfiguration.GRAPH_SUPERNODE_STRIPES.getValueAsInteger() + ", indexCompactionMinPagesSchedule " + com.arcadedb.GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.getValueAsInteger());
    if (a[0].equals("write")) write(); else { verify(); System.exit(0); }
  }
}
