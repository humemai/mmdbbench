// REMOVE WHEN: the lightweight / unidirectional / twin edge candidates of this fuzz (2026-10-20) are filed and verified, or it ran clean
// on the 26.11.1 candidate.
// GavFuzz (repros/gav-fuzz-20261019) extended with the shapes the 2026-10-20 outside sweep found next to our fixes (#10369, #10376):
//   lightweight edges go to a third type W declared LIGHTWEIGHT (in the view too); Vertex.newLightEdge() on a plain type, which GavFuzz
//   used, is deprecated and documented as not honoured by SQL or Cypher (lightweight-edges.adoc, "Migrating from the per-call API")
//   -Dunidir=letters  those of K, L, W are UNIDIRECTIONAL (the incoming side is answered by a scan plus the transaction's overlay)
//   -Dtwins=p       a new edge copies type, endpoints and lightweight-ness of a live edge (parallel twins)
//   -Dselfloops=p   a new edge points back at its source
//   -Dwshare=p      a new edge is a W (lightweight) edge with probability p (default: half of the L edges, about 15%)
//   -Dintx=1        inside every transaction, after every op, on both databases: the OUT and IN counts of K, L, W must equal a model
//                   replayed from the ops (vertices and edges alive), the oracle that does not depend on the engine
// plus queries on the incoming side of L and W and on the multiset of their pairs. The rest is GavFuzz: two identical databases, one with a Graph
// Analytical View, the same random transactions on both, the battery compared after every commit and after a reopen, divergences minimized.
// java GavLightFuzz.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <seedFrom> <seedTo> <txsPerSeed> <allowRemove 0|1>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavLightFuzz {
  static class Op { String k, t, p; int a = -1, b = -1, id = -1; int sqlId() { return id; } Object v; String sql;
    public String toString() { return k + (sql != null ? " " + sql : " " + t + " a=" + a + " b=" + b + " p=" + p + " v=" + (v == null ? "null" : v instanceof Object[] ar ? Arrays.toString(ar) : v.getClass().getSimpleName() + ":" + v)); } }
  static class Tx { boolean base; List<Op> ops = new ArrayList<>(); Tx(boolean b) { base = b; } }
  static class Div { String phase, query, with, without; int txIndex; }

  static String mode; static long timeouts = 0, commits = 0, buildNotReady = 0; static boolean waitBuild = true;

  static final String[][] QUERIES = {
    {"cntP", "MATCH (n:P) RETURN count(n) AS c"}, {"cntQ", "MATCH (n:Q) RETURN count(n) AS c"}, {"cntAny", "MATCH (n) RETURN count(n) AS c"},
    {"cntK", "MATCH ()-[r:K]->() RETURN count(r) AS c"}, {"cntL", "MATCH ()-[r:L]->() RETURN count(r) AS c"}, {"cntM", "MATCH ()-[r:M]->() RETURN count(r) AS c"},
    {"cntKL", "MATCH ()-[r:K|L]->() RETURN count(r) AS c"},
    {"h1id", "MATCH (x:P)-[:K]->(y:P) WHERE x.id < y.id RETURN count(*) AS c"},
    {"h1w", "MATCH (x:P)-[:K]->(y:P) WHERE y.w > 0.5 RETURN count(*) AS c"},
    {"h1s", "MATCH (x:P)-[:K]->(y:P) WHERE y.s STARTS WITH 'a' RETURN count(*) AS c"},
    {"h1L", "MATCH (x:P)-[:L]->(y:P) WHERE x.id < y.id RETURN count(*) AS c"},
    {"h1PQ", "MATCH (x:P)-[:K]->(y:Q) WHERE x.w > 0.3 RETURN count(*) AS c"},
    {"h1QP", "MATCH (x:Q)-[:L]->(y:P) WHERE y.id >= 0 RETURN count(*) AS c"},
    {"h1in", "MATCH (x:P)<-[:K]-(y:P) WHERE x.id <> y.id RETURN count(*) AS c"},
    {"h1both", "MATCH (x:P)-[:K]-(y:P) WHERE x.w < y.w RETURN count(*) AS c"},
    {"h2", "MATCH (x:P)-[:K]->(y:P)-[:K]->(z:P) RETURN count(*) AS c"},
    {"h2id", "MATCH (x:P)-[:K]->(y:P)-[:K]->(z:P) WHERE x.id < y.id AND y.id < z.id RETURN count(*) AS c"},
    {"h2mix", "MATCH (x:P)-[:K]->(y:P)-[:L]->(z:P) WHERE z.w > 0.5 RETURN count(*) AS c"},
    {"proj1", "MATCH (x:P)-[:K]->(y:P) RETURN id(x) AS xr, id(y) AS yr, x.id AS xi, y.id AS yi, x.w AS xw, y.w AS yw, x.s AS xs, y.s AS ys"},
    {"proj2", "MATCH (x:P)-[:L]->(y:P) RETURN id(x) AS xr, id(y) AS yr, x.id AS xi, y.w AS yw, y.s AS ys"},
    {"projQ", "MATCH (x:P)-[:K]->(y:Q) RETURN id(x) AS xr, id(y) AS yr, x.id AS xi, y.id AS yi, y.w AS yw"},
    {"projEp", "MATCH (x:P)-[e:K]->(y:P) RETURN id(x) AS xr, id(y) AS yr, e.ep AS ep"},
    {"epFilter", "MATCH (x:P)-[e:K]->(y:P) WHERE e.ep > 3 RETURN count(*) AS c, sum(e.ep) AS s"},
    {"dist", "MATCH (x:P)-[:K]->(y:P) RETURN count(DISTINCT y) AS cy, count(DISTINCT x) AS cx"},
    {"distId", "MATCH (x:P)-[:K]->(y:P) RETURN count(DISTINCT y.id) AS c, count(DISTINCT x.s) AS d"},
    {"tri", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(a) RETURN count(*) AS c"},
    {"triId", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS c"},
    {"opt", "MATCH (x:P) OPTIONAL MATCH (x)-[:K]->(y:P) RETURN count(y) AS cy, count(*) AS c"},
    {"optRows", "MATCH (x:P) OPTIONAL MATCH (x)-[:K]->(y:P) RETURN id(x) AS xr, id(y) AS yr, y.id AS yi"},
    {"degOut", "MATCH (x:P) RETURN id(x) AS xr, size([(x)-[:K]->() | 1]) AS d"},
    {"degIn", "MATCH (x:P) RETURN id(x) AS xr, size([(x)<-[:K]-() | 1]) AS d"},
    {"degL", "MATCH (x:P) RETURN id(x) AS xr, size([(x)-[:L]->() | 1]) AS d"},
    {"degAny", "MATCH (x) RETURN id(x) AS xr, size([(x)--() | 1]) AS d"},
    {"countSub", "MATCH (x:P) WHERE COUNT { (x)-[:K]->() } > 1 RETURN count(*) AS c"},
    {"props", "MATCH (x:P) RETURN id(x) AS xr, x.id AS xi, x.w AS xw, x.s AS xs"},
  };

  static final String[][] EXTRA = {
    {"cntKin", "MATCH ()<-[r:K]-() RETURN count(r) AS c"}, {"cntLin", "MATCH ()<-[r:L]-() RETURN count(r) AS c"},
    {"h1Lin", "MATCH (x:P)<-[:L]-(y:P) WHERE x.id <> y.id RETURN count(*) AS c"},
    {"h1Lboth", "MATCH (x:P)-[:L]-(y:P) WHERE x.w < y.w RETURN count(*) AS c"},
    {"degLin", "MATCH (x:P) RETURN id(x) AS xr, size([(x)<-[:L]-() | 1]) AS d"},
    {"pairsL", "MATCH (x)-[:L]->(y) RETURN id(x) AS xr, id(y) AS yr"},
    {"pairsLin", "MATCH (y)<-[:L]-(x) RETURN id(x) AS xr, id(y) AS yr"},
    {"h2Lin", "MATCH (x:P)<-[:L]-(y:P)<-[:K]-(z:P) RETURN count(*) AS c"},
    {"selfL", "MATCH (x)-[:L]->(x) RETURN id(x) AS xr"},
    {"cntW", "MATCH ()-[r:W]->() RETURN count(r) AS c"}, {"cntWin", "MATCH ()<-[r:W]-() RETURN count(r) AS c"},
    {"h1W", "MATCH (x:P)-[:W]->(y:P) WHERE x.id < y.id RETURN count(*) AS c"},
    {"h1Win", "MATCH (x:P)<-[:W]-(y:P) WHERE x.id <> y.id RETURN count(*) AS c"},
    {"h1Wboth", "MATCH (x:P)-[:W]-(y:P) WHERE x.w < y.w RETURN count(*) AS c"},
    {"degWout", "MATCH (x:P) RETURN id(x) AS xr, size([(x)-[:W]->() | 1]) AS d"},
    {"degWin", "MATCH (x:P) RETURN id(x) AS xr, size([(x)<-[:W]-() | 1]) AS d"},
    {"pairsW", "MATCH (x)-[:W]->(y) RETURN id(x) AS xr, id(y) AS yr"},
    {"pairsWin", "MATCH (y)<-[:W]-(x) RETURN id(x) AS xr, id(y) AS yr"},
    {"h2Win", "MATCH (x:P)<-[:W]-(y:P)<-[:K]-(z:P) RETURN count(*) AS c"},
    {"h2KW", "MATCH (x:P)-[:K]->(y:P)-[:W]->(z:P) RETURN count(*) AS c"},
    {"selfW", "MATCH (x)-[:W]->(x) RETURN id(x) AS xr"},
    {"countSubW", "MATCH (x:P) WHERE COUNT { (x)<-[:W]-() } > 0 RETURN count(*) AS c"},
  };
  static final String UNIDIR = System.getProperty("unidir", "");
  static final double TWINS = Double.parseDouble(System.getProperty("twins", "0")), SELF = Double.parseDouble(System.getProperty("selfloops", "0"));
  static final boolean INTX = System.getProperty("intx", "0").equals("1"), REPORT = System.getProperty("report", "0").equals("1");
  static final double WSHARE = Double.parseDouble(System.getProperty("wshare", "-1"));
  static final String[][] INTXQ = { {"K", "out", "MATCH ()-[r:K]->() RETURN count(r) AS c"}, {"K", "in", "MATCH ()<-[r:K]-() RETURN count(r) AS c"},
    {"L", "out", "MATCH ()-[r:L]->() RETURN count(r) AS c"}, {"L", "in", "MATCH ()<-[r:L]-() RETURN count(r) AS c"},
    {"W", "out", "MATCH ()-[r:W]->() RETURN count(r) AS c"}, {"W", "in", "MATCH ()<-[r:W]-() RETURN count(r) AS c"} };
  static long intxChecks = 0; static String lastOps = "";
  // the replayed model: logical vertex ids alive, logical edge id -> {type K=0/L=1/W=2, from, to}; M edges and failed ops are not modelled
  static class Model { Set<Integer> v = new HashSet<>(); Map<Integer, int[]> e = new HashMap<>();
    void apply(Op o) { switch (o.k) {
      case "CV" -> v.add(o.a);
      case "DV" -> { if (v.remove(o.a)) e.values().removeIf(x -> x[1] == o.a || x[2] == o.a); }
      case "CE" -> { int k = "KLW".indexOf(o.t); if (v.contains(o.a) && v.contains(o.b) && k >= 0) e.put(o.id, new int[]{k, o.a, o.b}); }
      case "DE" -> e.remove(o.a);
      default -> {} } }
    long count(String t) { int k = "KLW".indexOf(t); return e.values().stream().filter(x -> x[0] == k).count(); } }
  static long cnt(Database db, String s) { try (ResultSet rs = db.query("opencypher", s)) { return ((Number) rs.next().getProperty("c")).longValue(); } catch (Throwable e) { return Long.MIN_VALUE; } }

  static String q(Database db, String s) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", s)) {
      while (rs.hasNext()) { Result r = rs.next(); out.add(r.getPropertyNames().stream().sorted().map(k -> k + "=" + r.getProperty(k)).toList().toString()); }
    } catch (Throwable e) { return "EXC " + e.getClass().getSimpleName(); }
    Collections.sort(out); return String.join(" ", out);
  }

  static class Side { Database db; DatabaseFactory f; Map<Integer, RID> vs = new HashMap<>(); Map<Integer, RID> es = new HashMap<>(); Map<Integer, Object[]> light = new HashMap<>(); boolean view; }

  static void apply(Side s, Op o, StringBuilder err) {
    try {
      switch (o.k) {
        case "SQL" -> { s.db.command("sql", o.sql).close(); }
        case "CV" -> { var v = s.db.newVertex(o.t); if (o.v instanceof Object[] pr) { String[] n = {"id", "w", "s"}; for (int i = 0; i < 3; i++) if (pr[i] != null) v.set(n[i], pr[i]); } v.save(); s.vs.put(o.a, v.getIdentity()); }
        case "DV" -> { RID r = s.vs.remove(o.a); if (r != null) r.asVertex().delete(); }
        case "CE" -> { RID f = s.vs.get(o.a), t = s.vs.get(o.b); if (f == null || t == null) return;
          if (o.t.equals("W")) { f.asVertex().newEdge(o.t, t); s.light.put(o.sqlId(), new Object[]{f, t, o.t}); } // W is declared LIGHTWEIGHT
          else { var e = f.asVertex().newEdge(o.t, t); if (o.v != null) e.set("ep", o.v); e.save(); s.es.put(o.sqlId(), e.getIdentity()); } }
        case "DE" -> { RID r = s.es.remove(o.a); if (r != null) { r.asEdge().delete(); }
          else { Object[] l = s.light.remove(o.a); if (l != null) { for (Edge e : ((RID) l[0]).asVertex().getEdges(Vertex.DIRECTION.OUT, (String) l[2])) if (e.getIn().equals(l[1])) { e.delete(); break; } } } }
        case "SP" -> { RID r = s.vs.get(o.a); if (r == null) return; var m = r.asVertex().modify();
          if (o.v == null) m.set(o.p, (Object) null); else m.set(o.p, o.v); m.save(); }
        case "RM" -> { RID r = s.vs.get(o.a); if (r == null) return; var m = r.asVertex().modify(); m.remove(o.p); m.save(); }
        case "SE" -> { RID r = s.es.get(o.a); if (r == null) return; var m = r.asEdge().modify(); if (o.v == null) m.set("ep", (Object) null); else m.set("ep", o.v); m.save(); }
      }
    } catch (Throwable e) { err.append(o.k).append(':').append(e.getClass().getSimpleName()).append(' '); }
  }

  static Side open(String dir, boolean view) {
    Side s = new Side(); s.f = new DatabaseFactory(dir); if (s.f.exists()) s.f.open().drop(); s.db = s.f.create(); s.view = view;
    s.db.command("sql", "CREATE VERTEX TYPE P"); s.db.command("sql", "CREATE VERTEX TYPE Q");
    for (String t : new String[]{"K", "L", "W"}) s.db.command("sql", "CREATE EDGE TYPE " + t + (UNIDIR.contains(t) ? " UNIDIRECTIONAL" : "") + (t.equals("W") ? " LIGHTWEIGHT" : ""));
    return s;
  }
  static void makeView(Side s) {
    s.db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L, W) PROPERTIES (id, w, s) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close();
    { GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(s.db, "gav"); if (v != null && v.getStatus() != GraphAnalyticalView.Status.READY) { buildNotReady++; if (!waitBuild) { /* keep racing: this is what a user does */ } else v.awaitReady(60, TimeUnit.SECONDS); } }
    waitView(s);
  }
  static void waitView(Side s) {
    if (!s.view || mode.equals("SYNCHRONOUS")) return;
    long end = System.currentTimeMillis() + 150;
    while (System.currentTimeMillis() < end) {
      GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(s.db, "gav");
      if (v != null && v.getStatus() == GraphAnalyticalView.Status.READY && !v.hasPendingChanges()) return;
      try { Thread.sleep(5); } catch (Exception e) {}
    }
    timeouts++; if (timeouts < 4) { GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(s.db, "gav"); System.out.println("RESULT note waitView timeout: view=" + (v == null ? "null" : v.getStatus() + " pending=" + v.hasPendingChanges())); }
  }

  // Runs the case; returns the first divergence or null.
  static Div run(String dir, List<Tx> txs, boolean reopen) {
    Side a = open(dir + "/v", true), b = open(dir + "/n", false);
    StringBuilder ea = new StringBuilder(), eb = new StringBuilder();
    try {
      int i = 0; boolean viewMade = false; Div d = null; Model model = new Model(); boolean modelOk = true; // a failed op or commit leaves the model behind: no more model checks in this case
      for (Tx tx : txs) {
        if (!tx.base && !viewMade) { makeView(a); viewMade = true; }
        Model before = new Model(); before.v.addAll(model.v); model.e.forEach((k, v) -> before.e.put(k, v));
        for (Side s : new Side[]{a, b}) {
          StringBuilder err = s == a ? ea : eb;
          boolean sql = tx.ops.size() == 1 && tx.ops.get(0).k.equals("SQL");
          if (!sql) s.db.begin();
          Model m = new Model(); m.v.addAll(before.v); before.e.forEach((k, v) -> m.e.put(k, v)); int errAt = err.length(), j = 0;
          for (Op o : tx.ops) { apply(s, o, err); m.apply(o);
            if (INTX && modelOk && !sql && err.length() == errAt) for (String[] iq : INTXQ) { long got = cnt(s.db, iq[2]), exp = m.count(iq[0]); intxChecks++;
              if (got != exp) { try { s.db.rollback(); } catch (Throwable x) {} d = new Div(); d.phase = "intx tx " + i + " op " + j + " expected " + exp; d.query = "intx-" + iq[0] + "-" + iq[1];
                d.with = (s == a ? "view db: " : "no-view db: ") + got + " after [" + o + "]"; d.without = "model: " + exp; d.txIndex = i; return d; } }
            j++; }
          if (s == b) model = m;
          if (!sql) { try { s.db.commit(); } catch (Throwable e) { err.append("COMMIT:" + e.getClass().getSimpleName() + " "); try { s.db.rollback(); } catch (Throwable x) {} } }
          if (err.length() > errAt) modelOk = false;
        }
        commits++;
        if (!ea.toString().equals(eb.toString())) { d = new Div(); d.phase = "op-exception"; d.query = "ops"; d.with = ea.toString(); d.without = eb.toString(); d.txIndex = i; return d; }
        lastOps = tx.ops.toString();
        if (viewMade) { waitView(a); d = compare(a, b, "after tx " + i); if (d != null) { d.txIndex = i; return d; } }
        i++;
      }
      if (!viewMade) { makeView(a); viewMade = true; d = compare(a, b, "after build"); if (d != null) return d; }
      if (reopen) {
        a.db.close(); b.db.close(); a.db = a.f.open(); b.db = b.f.open();
        // view is restored on open; wait for it
        long end = System.currentTimeMillis() + 20000;
        while (System.currentTimeMillis() < end) { GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(a.db, "gav"); if (v != null && v.getStatus() == GraphAnalyticalView.Status.READY && !v.hasPendingChanges()) break; try { Thread.sleep(20); } catch (Exception e) {} }
        d = compare(a, b, "after reopen"); if (d != null) d.txIndex = -1; return d;
      }
      return null;
    } finally { try { a.db.drop(); } catch (Throwable e) {} try { b.db.drop(); } catch (Throwable e) {} }
  }

  static Div compare(Side a, Side b, String phase) {
    for (String[] qq : (String[][]) java.util.stream.Stream.concat(Arrays.stream(QUERIES), Arrays.stream(EXTRA)).toArray(String[][]::new)) {
      String x = q(a.db, qq[1]), y = q(b.db, qq[1]);
      if (!x.equals(y)) {
        // -Dreport=1 (2026-10-20, the intermittent SYNCHRONOUS divergence): print it as found, with the view's state, then re-check after 1.5 s
        if (REPORT) { GraphAnalyticalView gv = GraphAnalyticalViewRegistry.get(a.db, "gav");
          String vs = gv == null ? "null" : gv.getStatus() + " pending=" + gv.hasPendingChanges();
          System.out.println("RESULT FOUND " + phase + " " + qq[0] + " view=" + vs + "\nRESULT   last tx: " + lastOps + "\nRESULT   with   : " + (x.length() > 400 ? x.substring(0, 400) : x) + "\nRESULT   without: " + (y.length() > 400 ? y.substring(0, 400) : y));
          try { Thread.sleep(1500); } catch (Exception e) {}
          String x2 = q(a.db, qq[1]); System.out.println("RESULT   after 1.5 s: " + (x2.equals(y) ? "equal (transient)" : x2.equals(x) ? "same wrong answer (persistent)" : "another answer: " + (x2.length() > 300 ? x2.substring(0, 300) : x2))); }
        Div d = new Div(); d.phase = phase; d.query = qq[0]; d.with = x; d.without = y; return d; }
    }
    return null;
  }

  // ---- generation (model-based, so that ops reference live logical ids)
  static Random R; static int nv, ne; static List<Integer> liveV, liveE; static Map<Integer, int[]> ends; static Map<Integer, String> vtype; static Map<Integer, Op> made;
  static Object randVal(String p, boolean other) {
    int c = R.nextInt(other ? 3 : 1);
    if (!other || c == 0) { return switch (p) { case "id" -> (long) R.nextInt(8); case "w" -> R.nextInt(11) / 10.0; default -> "" + (char) ('a' + R.nextInt(3)) + R.nextInt(3); }; }
    return switch (c) { case 1 -> p.equals("s") ? (Object) (long) R.nextInt(5) : (Object) ("a" + R.nextInt(3)); default -> p.equals("id") ? (Object) (R.nextInt(8) + 0.5) : (Object) (long) R.nextInt(2); };
  }
  static Op genOp(boolean allowRemove) {
    Op o = new Op(); int c = R.nextInt(100); String[] props = {"id", "w", "s"};
    if (c < 15 || liveV.size() < 3) { o.k = "CV"; o.t = R.nextInt(4) == 0 ? "Q" : "P"; o.a = nv++; Object[] pr = new Object[3]; for (int i = 0; i < 3; i++) if (R.nextInt(6) != 0) pr[i] = randVal(props[i], R.nextInt(15) == 0); o.v = pr; liveV.add(o.a); vtype.put(o.a, o.t); }
    else if (c < 22) { o.k = "DV"; o.a = liveV.remove(R.nextInt(liveV.size())); liveE.removeIf(e -> ends.get(e)[0] == o.a || ends.get(e)[1] == o.a); }
    else if (c < 45) { o.k = "CE"; o.a = liveV.get(R.nextInt(liveV.size())); o.b = liveV.get(R.nextInt(liveV.size())); int t = R.nextInt(10); o.t = t < 6 ? "K" : t < 9 ? "L" : "M";
      if (WSHARE < 0 ? o.t.equals("L") && R.nextBoolean() : R.nextDouble() < WSHARE) o.t = "W"; if (o.t.equals("K")) o.v = R.nextInt(8) == 0 ? null : (Object) (long) R.nextInt(8);
      if (SELF > 0 && R.nextDouble() < SELF) o.b = o.a;
      if (TWINS > 0 && !liveE.isEmpty() && R.nextDouble() < TWINS) { Op tw = made.get(liveE.get(R.nextInt(liveE.size()))); if (tw != null) { o.a = tw.a; o.b = tw.b; o.t = tw.t; o.p = tw.p; } }
      o.id = ne++; liveE.add(o.id); ends.put(o.id, new int[]{o.a, o.b}); made.put(o.id, o); }
    else if (c < 55 && !liveE.isEmpty()) { o.k = "DE"; o.a = liveE.remove(R.nextInt(liveE.size())); }
    else if (c < 62 && !liveE.isEmpty()) { o.k = "SE"; o.a = liveE.get(R.nextInt(liveE.size())); o.v = R.nextInt(6) == 0 ? null : R.nextInt(8) == 0 ? (Object) "x" : (Object) (long) R.nextInt(8); }
    else if (c < 90) { o.k = "SP"; o.a = liveV.get(R.nextInt(liveV.size())); o.p = props[R.nextInt(3)]; int t = R.nextInt(10); o.v = t == 0 ? null : randVal(o.p, t < 3); }
    else if (c < 93 && allowRemove) { o.k = "RM"; o.a = liveV.get(R.nextInt(liveV.size())); o.p = props[R.nextInt(3)]; }
    else if (c < 97) { // delete + recreate in the same tx, reusing the slot
      o.k = "DV"; o.a = liveV.remove(R.nextInt(liveV.size())); liveE.removeIf(e -> ends.get(e)[0] == o.a || ends.get(e)[1] == o.a); }
    else { o.k = "SQL"; String[] s = {"CREATE PROPERTY P.w IF NOT EXISTS DOUBLE", "DROP PROPERTY P.w IF EXISTS", "CREATE PROPERTY P.z IF NOT EXISTS STRING", "DROP PROPERTY P.z IF EXISTS", "CREATE EDGE TYPE M IF NOT EXISTS", "CREATE PROPERTY P.id IF NOT EXISTS LONG", "CREATE PROPERTY Q.s IF NOT EXISTS STRING"}; o.sql = s[R.nextInt(s.length)]; }
    return o;
  }
  static List<Tx> gen(long seed, int n, boolean allowRemove) {
    R = new Random(seed); nv = 0; ne = 0; liveV = new ArrayList<>(); liveE = new ArrayList<>(); ends = new HashMap<>(); vtype = new HashMap<>(); made = new HashMap<>();
    List<Tx> txs = new ArrayList<>();
    int baseN = seed % 3 == 0 ? 0 : 10 + R.nextInt(15);
    for (int i = 0; i < baseN; i++) { Tx t = new Tx(true); Op o; do { o = genOp(false); } while (o.k.equals("SQL") || o.k.equals("DV")); t.ops.add(o); txs.add(t); }
    for (int i = 0; i < n; i++) {
      Tx t = new Tx(false); int k = 1 + R.nextInt(5);
      for (int j = 0; j < k; j++) { Op o = genOp(allowRemove); if (o.k.equals("SQL")) { if (j == 0) { t.ops.add(o); break; } else continue; } t.ops.add(o);
        if (o.k.equals("DV") && R.nextBoolean()) { Op c = new Op(); c.k = "CV"; c.t = "P"; c.a = nv++; c.v = new Object[]{(long) R.nextInt(8), R.nextInt(11) / 10.0, "a" + R.nextInt(3)}; liveV.add(c.a); vtype.put(c.a, "P"); t.ops.add(c); } }
      txs.add(t);
    }
    return txs;
  }

  static List<Tx> copy(List<Tx> l) { List<Tx> o = new ArrayList<>(); for (Tx t : l) { Tx n = new Tx(t.base); n.ops.addAll(t.ops); o.add(n); } return o; }
  static boolean same(Div d, Div e) { return d != null && e != null && d.query.equals(e.query) && d.phase.startsWith("op") == e.phase.startsWith("op"); }
  static List<Tx> minimize(String dir, List<Tx> txs, Div d, boolean reopen) {
    boolean ch = true; int tries = 0;
    while (ch && tries < 400) { ch = false;
      for (int i = txs.size() - 1; i >= 0; i--) { List<Tx> c = copy(txs); c.remove(i); tries++; if (same(d, run(dir, c, reopen))) { txs = c; ch = true; } }
      for (int i = txs.size() - 1; i >= 0; i--) for (int j = txs.get(i).ops.size() - 1; j >= 0 && txs.get(i).ops.size() > 1; j--) { List<Tx> c = copy(txs); c.get(i).ops.remove(j); tries++; if (same(d, run(dir, c, reopen))) { txs = c; ch = true; } }
    }
    return txs;
  }
  static String show(List<Tx> txs) { StringBuilder sb = new StringBuilder(); int i = 0; for (Tx t : txs) { sb.append("RESULT   ").append(t.base ? "base" : "tx").append(i++).append(":\n"); for (Op o : t.ops) sb.append("RESULT      ").append(o).append('\n'); } return sb.toString(); }

  public static void main(String[] a) throws Exception {
    String dir = a[0]; mode = a[1]; long s0 = Long.parseLong(a[2]), s1 = Long.parseLong(a[3]); int n = Integer.parseInt(a[4]); boolean rm = a[5].equals("1"); waitBuild = !(a.length > 6 && a[6].equals("race"));
    System.out.println("RESULT java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " mode=" + mode + " seeds=" + s0 + ".." + s1 + " txs=" + n + " allowRemove=" + rm
      + " unidir=" + UNIDIR + " wshare=" + WSHARE + " twins=" + TWINS + " selfloops=" + SELF + " intx=" + INTX);
    int bad = 0;
    for (long seed = s0; seed <= s1; seed++) {
      List<Tx> txs = gen(seed, n, rm);
      Div d = run(dir, txs, true);
      if (d == null) continue;
      bad++;
      System.out.println("RESULT SEED " + seed + " DIVERGES " + d.phase + " query=" + d.query + " (tx " + d.txIndex + " of " + txs.size() + ")");
      if (System.getProperty("nomin", "0").equals("1")) continue;   // -Dnomin=1: a race does not minimize; report it and go on
      List<Tx> m = minimize(dir, txs, d, true);
      Div md = run(dir, m, true);
      System.out.println("RESULT MINIMAL seed=" + seed + " query=" + (md == null ? "?" : md.query) + " phase=" + (md == null ? "?" : md.phase));
      System.out.print(show(m));
      if (md != null) { System.out.println("RESULT   with view   : " + md.with); System.out.println("RESULT   without view: " + md.without); }
    }
    System.out.println("RESULT SUMMARY seeds=" + (s1 - s0 + 1) + " diverging=" + bad + " commits=" + commits + " asyncTimeouts=" + timeouts + " viewNotReadyAfterCreate=" + buildNotReady + " waitBuild=" + waitBuild + " intxChecks=" + intxChecks);
    System.out.println("RESULT DONE");
  }
}
