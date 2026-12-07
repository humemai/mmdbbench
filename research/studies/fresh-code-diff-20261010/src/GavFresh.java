// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.database.RID;
import com.arcadedb.graph.Edge;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.GraphEngine;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.atomic.*;

/**
 * GavFresh DIR [N] [only]: Graph Analytical Views fed by light edges and GraphBatch bulk loads (upstream #9572, main 9478dfefdd).
 * For flavor in {regular K, K LIGHTWEIGHT} x update mode in {OFF, SYNCHRONOUS, ASYNCHRONOUS}: build a view over vertex type P and edge type K, then load through
 * newLightEdge, GraphBatch (regular, light, new vertices), a batch on the uncovered edge type L, duplicates, edge deletions, vertex deletions, reopen, a failing
 * listener, a concurrent reader, a shutdown right after a load. After every step the answers of 1-hop, 2-hop and 3-hop counts and the out/in degree aggregations
 * (Cypher, which the view serves when READY) are compared with (a) a Java model of what the program wrote and (b) a Java traversal of the stored edge lists.
 * Each answer is checked right after the step (before waiting for the view) and again once the view is READY.
 */
public class GavFresh {
  static final String Q1 = "MATCH (a:P)-[:K]->(b:P) RETURN count(*) AS n";
  static final String Q2 = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final String Q3 = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(d:P) RETURN count(*) AS n";
  static final String QDO = "MATCH (a:P)-[:K]->(b:P) RETURN a.pid AS p, count(*) AS d";
  static final String QDI = "MATCH (a:P)-[:K]->(b:P) RETURN b.pid AS p, count(*) AS d";
  static final String QL = "MATCH (a:P)-[:L]->(b:P) RETURN count(*) AS n";
  static final long QBASE = 1_000_000L;

  static int N = 3000;
  static boolean bad = false;
  static int badCount = 0, checks = 0;
  static String tag = "";

  // model
  static final Random R = new Random(11);
  static final Map<Long, RID> rid = new HashMap<>();
  static final Set<Long> alive = new HashSet<>();
  static final List<long[]> edges = new ArrayList<>(); // {type 0=K 1=L, s, d}
  static long nextP, nextQ;

  public static void main(final String[] a) throws Exception {
    if (a.length > 1) N = Integer.parseInt(a[1]);
    final String only = a.length > 2 ? a[2] : "";
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", N " + N);
    for (final boolean light : new boolean[] { false, true })
      for (final String mode : new String[] { "OFF", "SYNCHRONOUS", "ASYNCHRONOUS" })
        for (final String sc : new String[] { "main", "listener", "concurrent", "shutdown", "dropafter" }) {
          if (!only.isEmpty() && !only.equals(sc))
            continue;
          tag = (light ? "lightweight" : "regular") + "/" + mode + "/" + sc;
          try {
            final String path = a[0] + "/" + tag.replace('/', '_');
            switch (sc) {
            case "main" -> scMain(path, light, mode);
            case "listener" -> scListener(path, light, mode);
            case "concurrent" -> scConcurrent(path, light, mode);
            case "shutdown" -> scShutdown(path, light, mode);
            case "dropafter" -> scDropAfter(path, light, mode);
            }
          } catch (final Throwable t) {
            bad = true; badCount++;
            System.out.println("BAD " + tag + " EXCEPTION " + t);
            t.printStackTrace(System.out);
          }
        }
    System.out.println(bad ? "SUMMARY BAD " + badCount + " of " + checks + " checks" : "SUMMARY all " + checks + " checks ok");
    System.exit(0);
  }

  // ---------------------------------------------------------------- setup
  static Database fresh(final String path, final boolean light) {
    lightFlavor = light;
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("P");
    db.getSchema().createVertexType("Q");
    db.command("sql", "CREATE EDGE TYPE K" + (light ? " LIGHTWEIGHT" : ""));
    db.command("sql", "CREATE EDGE TYPE L LIGHTWEIGHT");
    rid.clear(); alive.clear(); edges.clear(); nextP = 0; nextQ = QBASE;
    final Database d = db;
    db.begin();
    for (int i = 0; i < N; i++) addP(d);
    for (int i = 0; i < N / 10; i++) addQ(d);
    for (int i = 0; i < N; i++)
      for (int k = 0; k < 3; k++)
        api(d, i, (i + 1 + R.nextInt(N - 1)) % N);
    for (int i = 0; i < N / 5; i++) { api(d, R.nextInt(N), QBASE + R.nextInt(N / 10)); api(d, QBASE + R.nextInt(N / 10), R.nextInt(N)); }
    db.commit();
    return db;
  }

  static void addP(final Database db) { final MutableVertex v = db.newVertex("P").set("pid", nextP).save(); rid.put(nextP, v.getIdentity()); alive.add(nextP++); }
  static void addQ(final Database db) { final MutableVertex v = db.newVertex("Q").set("pid", nextQ).save(); rid.put(nextQ, v.getIdentity()); alive.add(nextQ++); }

  static void api(final Database db, final long s, final long d) {
    db.lookupByRID(rid.get(s), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get(d), true).asVertex());
    edges.add(new long[] { 0, s, d });
  }

  static void lightApi(final Database db, final long s, final long d) {
    db.lookupByRID(rid.get(s), true).asVertex().modify().newLightEdge("K", db.lookupByRID(rid.get(d), true).asVertex());
    edges.add(new long[] { 0, s, d });
  }

  static long rp() { long v; do { v = R.nextInt((int) nextP); } while (!alive.contains(v)); return v; }

  static void createView(final Database db, final String mode) {
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + mode);
  }

  // ---------------------------------------------------------------- steps
  static void lightEdges(final Database db, final int newV, final int n) {
    db.begin();
    for (int i = 0; i < newV; i++) addP(db);
    for (int i = 0; i < n; i++) {
      final long s = rp(), d = i % 17 == 0 ? s : i % 11 == 0 ? QBASE + R.nextInt(N / 10) : rp();
      lightApi(db, s, d);
    }
    db.commit();
  }

  static boolean lightFlavor;
  static void batchEdges(final Database db, final boolean lightBatch, final String type, final int n, final int newV) {
    if (lightBatch && type.equals("K") && !lightFlavor) {
      try (GraphBatch b = db.batch().withLightEdges(true).build()) { b.newEdge(rid.get(0L), "K", rid.get(1L)); line("light batch on non-LIGHTWEIGHT K", "NOT refused (edge written, not modelled)", false); }
      catch (final IllegalArgumentException e) { line("light batch on non-LIGHTWEIGHT K", "refused as designed", true); }
      return;
    }
    final int t = type.equals("K") ? 0 : 1;
    try (GraphBatch b = (lightBatch ? db.batch().withLightEdges(true) : db.batch()).withBatchSize(5000).build()) {
      final List<Long> fresh = new ArrayList<>();
      if (newV > 0) {
        final Object[][] props = new Object[newV][];
        for (int i = 0; i < newV; i++) props[i] = new Object[] { "pid", nextP + i };
        final RID[] rs = b.createVertices("P", props);
        for (int i = 0; i < newV; i++) { rid.put(nextP, rs[i]); alive.add(nextP); fresh.add(nextP++); }
      }
      for (int i = 0; i < n; i++) {
        long s = rp(), d = i % 19 == 0 ? s : i % 7 == 0 ? rp() : rp();
        if (!fresh.isEmpty() && i % 3 == 0) { s = fresh.get(R.nextInt(fresh.size())); }
        if (!fresh.isEmpty() && i % 5 == 0) { d = fresh.get(R.nextInt(fresh.size())); }
        if (i % 23 == 0) d = QBASE + R.nextInt(N / 10);
        b.newEdge(rid.get(s), type, rid.get(d));
        edges.add(new long[] { t, s, d });
      }
    }
  }

  static void dups(final Database db) {
    // 100 pairs, each 3 extra copies via api, newLightEdge and a batch
    final long[][] pairs = new long[100][];
    for (int i = 0; i < pairs.length; i++) pairs[i] = new long[] { rp(), rp() };
    db.begin();
    for (final long[] p : pairs) { api(db, p[0], p[1]); lightApi(db, p[0], p[1]); }
    db.commit();
    if (lightFlavor)
      try (GraphBatch b = db.batch().withLightEdges(true).withBatchSize(5000).build()) {
        for (final long[] p : pairs) { b.newEdge(rid.get(p[0]), "K", rid.get(p[1])); edges.add(new long[] { 0, p[0], p[1] }); }
      }
    try (GraphBatch b = db.batch().withBatchSize(5000).build()) {
      for (final long[] p : pairs) { b.newEdge(rid.get(p[0]), "K", rid.get(p[1])); edges.add(new long[] { 0, p[0], p[1] }); }
    }
  }

  static void deleteEdges(final Database db, final int n) {
    for (int i = 0; i < n; i++) {
      final long[] e = edges.get(R.nextInt(edges.size()));
      final boolean[] done = { false };
      db.transaction(() -> {
        final Vertex v = db.lookupByRID(rid.get(e[1]), true).asVertex();
        for (final Edge ed : v.getEdges(Vertex.DIRECTION.OUT, e[0] == 0 ? "K" : "L"))
          if (ed.getIn().equals(rid.get(e[2]))) { ed.delete(); done[0] = true; break; }
      });
      if (!done[0]) throw new IllegalStateException("edge to delete not found " + Arrays.toString(e));
      for (int j = 0; j < edges.size(); j++) { final long[] x = edges.get(j); if (x[0] == e[0] && x[1] == e[1] && x[2] == e[2]) { edges.remove(j); break; } }
    }
  }

  static void deleteVertices(final Database db, final int n) {
    for (int i = 0; i < n; i++) {
      final long p = nextP - 1 - R.nextInt(Math.max(1, Math.min(200, (int) nextP)));
      if (!alive.contains(p)) continue;
      db.transaction(() -> db.lookupByRID(rid.get(p), true).asVertex().delete());
      alive.remove(p);
      edges.removeIf(x -> x[1] == p || x[2] == p);
    }
  }

  // ---------------------------------------------------------------- scenarios
  static void scMain(final String path, final boolean light, final String mode) throws Exception {
    final int bad0 = badCount;
    Database db = fresh(path, light);
    createView(db, mode);
    check(db, mode, "built");
    lightEdges(db, 50, 500);                       check(db, mode, "newLightEdge tx");
    batchEdges(db, false, "K", 2000, 0);           check(db, mode, "batch regular K existing vertices");
    batchEdges(db, false, "K", 1500, 100);         check(db, mode, "batch regular K + 100 new vertices");
    batchEdges(db, true, "K", 2000, 0);            check(db, mode, "batch light K");
    batchEdges(db, true, "K", 1500, 80);           check(db, mode, "batch light K + 80 new vertices");
    Thread.sleep(2500);
    final long ts0 = buildTs(db), n0 = 0;
    final String st0 = status(db);
    batchEdges(db, false, "L", 1000, 0);
    Thread.sleep(2500);
    final long ts1 = buildTs(db);
    check(db, mode, "batch uncovered L");
    line("uncovered-batch-rebuild", ts0 == ts1 ? "no rebuild (as designed)" : "REBUILT buildTs " + ts0 + " -> " + ts1 + " status before " + st0, ts0 == ts1 || mode.equals("OFF"));
    batchEdges(db, true, "L", 500, 0);             check(db, mode, "batch light on uncovered L");
    dups(db);                                      check(db, mode, "duplicates api+light+batch");
    deleteEdges(db, 300);                          check(db, mode, "delete 300 edges after load");
    deleteVertices(db, 30);                        check(db, mode, "delete 30 vertices");
    db.close();
    db = new DatabaseFactory(path).open();
    check(db, mode, "reopened");
    lightEdges(db, 20, 300);                       check(db, mode, "newLightEdge after reopen");
    batchEdges(db, false, "K", 1000, 40);          check(db, mode, "batch after reopen");
    deleteEdges(db, 100);                          check(db, mode, "delete after reopen");
    db.close();
    db = new DatabaseFactory(path).open();
    check(db, mode, "reopened again");
    if (mode.equals("OFF")) {
      db.command("sql", "REBUILD GRAPH ANALYTICAL VIEW g");
      check(db, mode, "OFF after REBUILD");
      final String s = status(db);
      line("final-status", s, s.equals("READY"));
    } else {
      final String s = status(db);
      line("final-status", s, s.equals("READY"));
    }
    diag(db, bad0);
    db.close();
  }

  /** When a scenario saw a wrong answer, drop the view and compare again: tells a view fault from a store or query fault. */
  static void diag(final Database db, final int bad0) throws Exception {
    if (badCount == bad0) return;
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    final int b = badCount;
    check(db, "NOVIEW", "DIAG after DROP VIEW");
    System.out.println("DIAG " + tag + ": after DROP VIEW the answers are " + (badCount == b ? "RIGHT (the wrong answers came from the view or its persisted state)" : "STILL WRONG (store or query path)"));
  }

  static void scListener(final String path, final boolean light, final String mode) throws Exception {
    final Database db = fresh(path, light);
    final GraphEngine ge = ((DatabaseInternal) db).getGraphEngine();
    final AtomicInteger told = new AtomicInteger();
    final GraphEngine.EdgeWriteListener failing = new GraphEngine.EdgeWriteListener() {
      @Override public void onLightEdgeCreated(final Edge edge) { }
      @Override public void onEdgesWrittenInBulk(final Set<String> t) { told.incrementAndGet(); throw new IllegalStateException("listener failure the batch must survive"); }
    };
    ge.registerEdgeWriteListener(failing);
    try {
      createView(db, mode);
      check(db, mode, "built with a failing listener registered");
      batchEdges(db, false, "K", 1500, 50);        check(db, mode, "batch regular K");
      batchEdges(db, true, "K", 1500, 50);         check(db, mode, "batch light K");
      lightEdges(db, 10, 300);                     check(db, mode, "newLightEdge tx");
      batchEdges(db, false, "L", 500, 0);          check(db, mode, "batch uncovered L");
      line("failing-listener-told", "told " + told.get() + " times", told.get() >= (light ? 4 : 3));
    } finally {
      ge.unregisterEdgeWriteListener(failing);
    }
    batchEdges(db, false, "K", 800, 0);            check(db, mode, "batch after listener removed");
    db.close();
  }

  static void scConcurrent(final String path, final boolean light, final String mode) throws Exception {
    final Database db = fresh(path, light);
    createView(db, mode);
    check(db, mode, "built");
    final long lo = oracle().q1;
    final AtomicBoolean stop = new AtomicBoolean();
    final List<Long> seen = Collections.synchronizedList(new ArrayList<>());
    final AtomicInteger exc = new AtomicInteger();
    final AtomicReference<String> firstExc = new AtomicReference<>();
    final Thread reader = new Thread(() -> {
      while (!stop.get()) {
        try { seen.add(count(db, Q1)); } catch (final Throwable t) { exc.incrementAndGet(); firstExc.compareAndSet(null, t.toString()); }
      }
    });
    reader.start();
    batchEdges(db, false, "K", 6000, 100);
    batchEdges(db, true, "K", 6000, 100);
    for (int i = 0; i < 30; i++) lightEdges(db, 0, 100);
    stop.set(true);
    reader.join();
    final long hi = oracle().q1;
    long prev = -1; int dec = 0, out = 0;
    for (final long s : seen) { if (s < prev) dec++; prev = Math.max(prev, s); if (s < lo || s > hi) out++; }
    line("concurrent-reader", seen.size() + " answers, " + exc.get() + " exceptions " + firstExc.get() + ", " + dec + " decreasing, " + out + " outside [" + lo + "," + hi + "]", exc.get() == 0 && dec == 0 && out == 0);
    check(db, mode, "after concurrent load");
    db.close();
  }

  static void scShutdown(final String path, final boolean light, final String mode) throws Exception {
    final int bad0 = badCount;
    Database db = fresh(path, light);
    createView(db, mode);
    check(db, mode, "built");
    for (int round = 0; round < 3; round++) {
      batchEdges(db, round % 2 == 0, "K", 3000, 20); // SYNCHRONOUS/ASYNCHRONOUS start a rebuild when this closes
      db.close();                                    // shut the view down while the rebuild may still run
      final Set<String> before = viewThreads();
      Thread.sleep(2000);
      final Set<String> after = viewThreads();
      line("threads-after-close round " + round, "before " + before.size() + " after 2 s " + after.size() + " " + after, after.isEmpty() || after.size() <= before.size());
      db = new DatabaseFactory(path).open();
      check(db, mode, "reopened right after a load, round " + round);
    }
    diag(db, bad0);
    db.close();
  }

  static void scDropAfter(final String path, final boolean light, final String mode) throws Exception {
    final Database db = fresh(path, light);
    createView(db, mode);
    check(db, mode, "built");
    batchEdges(db, false, "K", 3000, 20);
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    final long t0 = System.nanoTime();
    Thread.sleep(3000);
    final String s = status(db);
    line("view-after-drop", "status row '" + s + "', threads " + viewThreads(), s.equals("none") && viewThreads().isEmpty());
    check(db, "NOVIEW", "view dropped right after a load");
    // a second view on the same data, the load then drop with an uncovered type
    createView(db, mode);
    check(db, mode, "view re-created");
    batchEdges(db, true, "K", 2000, 0);
    check(db, mode, "batch after re-create");
    db.close();
  }

  static Set<String> viewThreads() {
    final Set<String> s = new TreeSet<>();
    for (final Thread t : Thread.getAllStackTraces().keySet()) {
      final String n = t.getName().toLowerCase();
      if (t.isAlive() && (n.contains("gav") || n.contains("olap") || n.contains("analytical") || n.contains("view-build") || n.contains("csr"))) s.add(t.getName());
    }
    return s;
  }

  // ---------------------------------------------------------------- oracle + checks

  /** Cypher edge uniqueness: the edges of one MATCH pattern are pairwise distinct. pp = the edges between P vertices (src, dst), parallel edges listed separately. Returns {q2, q3}. */
  static long[] paths(final List<long[]> pp) {
    final Map<Long, Long> out = new HashMap<>(), in = new HashMap<>();
    final Map<Long, Long> pair = new HashMap<>();
    long loops = 0;
    for (final long[] e : pp) { out.merge(e[0], 1L, Long::sum); in.merge(e[1], 1L, Long::sum); pair.merge(e[0] * 4_000_003L + e[1], 1L, Long::sum); if (e[0] == e[1]) loops++; }
    long q2 = 0, q3 = 0, a12 = 0, a23 = 0, a13 = 0;
    for (final long[] e : pp) {
      q2 += out.getOrDefault(e[1], 0L) - (e[0] == e[1] ? 1 : 0);                       // e1 = (u,v), e2 any out edge of v, not e1 itself
      q3 += in.getOrDefault(e[0], 0L) * out.getOrDefault(e[1], 0L);                     // e2 = e: e1 into e.src, e3 out of e.dst
      if (e[0] == e[1]) { a12 += out.getOrDefault(e[0], 0L); a23 += in.getOrDefault(e[0], 0L); }
      a13 += pair.getOrDefault(e[1] * 4_000_003L + e[0], 0L);                          // e1 = e3 = an edge dst -> src
    }
    return new long[] { q2, q3 - (a12 + a23 + a13) + 2 * loops };
  }
  record Ans(long q1, long q2, long q3, long q4l, Map<Long, Long> dout, Map<Long, Long> din) { }

  /** From the Java model of the writes. */
  static Ans oracle() {
    final Map<Long, Long> outPP = new HashMap<>(), dout = new HashMap<>(), din = new HashMap<>();
    final List<long[]> pp = new ArrayList<>();
    long ql = 0;
    for (final long[] e : edges) {
      if (e[0] == 1) { if (e[1] < QBASE && e[2] < QBASE) ql++; continue; }
      if (e[1] >= QBASE || e[2] >= QBASE) continue;
      pp.add(e);
      outPP.merge(e[1], 1L, Long::sum);
      dout.merge(e[1], 1L, Long::sum);
      din.merge(e[2], 1L, Long::sum);
    }
    final List<long[]> sd = new ArrayList<>(); for (final long[] e : pp) sd.add(new long[] { e[1], e[2] });
    final long[] pq = paths(sd);
    final long q2 = pq[0], q3 = pq[1];
    return new Ans(pp.size(), q2, q3, ql, dout, din);
  }

  /** From a traversal of the stored out edge lists (no Cypher, no view). */
  static Ans traversal(final Database db) {
    final Map<Long, Long> outPP = new HashMap<>(), dout = new HashMap<>(), din = new HashMap<>();
    final List<long[]> pp = new ArrayList<>();
    long ql = 0;
    final Map<RID, Long> idOf = new HashMap<>();
    for (final Map.Entry<Long, RID> e : rid.entrySet()) if (alive.contains(e.getKey())) idOf.put(e.getValue(), e.getKey());
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) {
      while (rs.hasNext()) {
        final Vertex v = rs.next().getVertex().get();
        final long p = ((Number) v.get("pid")).longValue();
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "K")) {
          final Long d = idOf.get(e.getIn());
          if (d == null) throw new IllegalStateException("edge to unknown vertex " + e.getIn());
          if (d >= QBASE) continue;
          pp.add(new long[] { p, d });
          outPP.merge(p, 1L, Long::sum); dout.merge(p, 1L, Long::sum); din.merge(d, 1L, Long::sum);
        }
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "L")) { final Long d = idOf.get(e.getIn()); if (d != null && d < QBASE) ql++; }
      }
    }
    final long[] pq = paths(pp);
    final long q2 = pq[0], q3 = pq[1];
    return new Ans(pp.size(), q2, q3, ql, dout, din);
  }

  static long count(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("n")).longValue(); }
  }

  static Map<Long, Long> degs(final Database db, final String q) {
    final Map<Long, Long> m = new HashMap<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      while (rs.hasNext()) { final Result r = rs.next(); m.put(((Number) r.getProperty("p")).longValue(), ((Number) r.getProperty("d")).longValue()); }
    }
    return m;
  }

  static String status(final Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
      return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none";
    }
  }

  static long buildTs(final Database db) {
    try {
      final com.arcadedb.graph.olap.GraphAnalyticalView v = com.arcadedb.graph.olap.GraphAnalyticalViewRegistry.get(db, "g");
      return v == null ? -1 : v.getBuildTimestamp();
    } catch (final Throwable t) { return -2; }
  }

  static String cmp(final String what, final Ans got, final Ans exp) {
    final StringBuilder sb = new StringBuilder();
    if (got.q1 != exp.q1) sb.append(" q1 ").append(got.q1).append("!=").append(exp.q1);
    if (got.q2 != exp.q2) sb.append(" q2 ").append(got.q2).append("!=").append(exp.q2);
    if (got.q3 != exp.q3) sb.append(" q3 ").append(got.q3).append("!=").append(exp.q3);
    if (got.q4l != exp.q4l) sb.append(" L ").append(got.q4l).append("!=").append(exp.q4l);
    if (!got.dout.equals(exp.dout)) sb.append(" dout differs at ").append(diff(got.dout, exp.dout));
    if (!got.din.equals(exp.din)) sb.append(" din differs at ").append(diff(got.din, exp.din));
    return sb.length() == 0 ? "" : what + ":" + sb;
  }

  static String diff(final Map<Long, Long> a, final Map<Long, Long> b) {
    int n = 0; final StringBuilder sb = new StringBuilder();
    final Set<Long> ks = new TreeSet<>(a.keySet()); ks.addAll(b.keySet());
    for (final long k : ks) if (!Objects.equals(a.get(k), b.get(k))) { if (n++ < 3) sb.append(k).append('=').append(a.get(k)).append('/').append(b.get(k)).append(' '); }
    return n + " keys (" + sb.toString().trim() + ")";
  }

  static Ans engine(final Database db) {
    return new Ans(count(db, Q1), count(db, Q2), count(db, Q3), count(db, QL), degs(db, QDO), degs(db, QDI));
  }

  static void check(final Database db, final String mode, final String step) throws Exception {
    checks++;
    final String s0 = status(db);
    final Ans exp = oracle();
    String err = "";
    final Ans tr = traversal(db);
    err += cmp("STORE-vs-MODEL", tr, exp);
    final long t0 = System.nanoTime();
    final Ans now = engine(db);
    final double ms = (System.nanoTime() - t0) / 1e6;
    final String immediate = cmp("immediate", now, exp);
    String s = s0;
    final long w0 = System.nanoTime();
    if (!mode.equals("OFF") && !mode.equals("NOVIEW"))
      while (!s.equals("READY") && System.nanoTime() - w0 < 90_000_000_000L) { Thread.sleep(25); s = status(db); }
    else s = status(db);
    final double waitMs = (System.nanoTime() - w0) / 1e6;
    final Ans later = engine(db);
    final String settled = cmp("settled", later, exp);
    final Ans later2 = engine(db);
    final String settled2 = cmp("settled-2nd", later2, exp);
    final boolean statusOk = mode.equals("OFF") || mode.equals("NOVIEW") || s.equals("READY");
    final boolean ok = err.isEmpty() && immediate.isEmpty() && settled.isEmpty() && settled2.isEmpty() && statusOk;
    if (!ok) { bad = true; badCount++; }
    System.out.printf("%s %-34s %-28s status %-9s->%-9s wait %7.0f ms q %5.0f ms | q1 %d q2 %d q3 %d%s%s%s%s%s%n", ok ? "ok " : "BAD", tag, step, s0, s, waitMs, ms, exp.q1, exp.q2, exp.q3,
        err.isEmpty() ? "" : " | " + err, immediate.isEmpty() ? "" : " | " + immediate, settled.isEmpty() ? "" : " | " + settled, settled2.isEmpty() ? "" : " | " + settled2, statusOk ? "" : " | STATUS NOT READY");
  }

  static void line(final String what, final String info, final boolean ok) {
    checks++;
    if (!ok) { bad = true; badCount++; }
    System.out.printf("%s %-34s %-28s %s%n", ok ? "ok " : "BAD", tag, what, info);
  }
}
