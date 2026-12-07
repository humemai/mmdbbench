// REMOVE WHEN: the Graph Analytical View differential fuzz candidates (2026-10-19) are filed and verified on their fixes.
// Differential fuzz: two identical databases, one with a Graph Analytical View, the other without; the same random committed
// transactions on both; a battery of openCypher queries compared after every commit and after a reopen. Failing cases are minimized.
// java GavFuzz.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <seedFrom> <seedTo> <txsPerSeed> <allowRemove 0|1>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavFuzzRe {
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
          if (o.p != null && o.p.equals("light")) { f.asVertex().newLightEdge(o.t, t); s.light.put(o.sqlId(), new Object[]{f, t, o.t}); }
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
    s.db.command("sql", "CREATE EDGE TYPE K"); s.db.command("sql", "CREATE EDGE TYPE L"); return s;
  }
  static void makeView(Side s) {
    s.db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id, w, s) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close();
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
      int i = 0; boolean viewMade = false; Div d = null;
      for (Tx tx : txs) {
        if (!tx.base && !viewMade) { makeView(a); viewMade = true; }
        for (Side s : new Side[]{a, b}) {
          StringBuilder err = s == a ? ea : eb;
          boolean sql = tx.ops.size() == 1 && tx.ops.get(0).k.equals("SQL");
          if (!sql) s.db.begin();
          for (Op o : tx.ops) apply(s, o, err);
          if (!sql) { try { s.db.commit(); } catch (Throwable e) { err.append("COMMIT:" + e.getClass().getSimpleName() + " "); try { s.db.rollback(); } catch (Throwable x) {} } }
        }
        commits++;
        if (!ea.toString().equals(eb.toString())) { d = new Div(); d.phase = "op-exception"; d.query = "ops"; d.with = ea.toString(); d.without = eb.toString(); d.txIndex = i; return d; }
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

  static long cseed = -1; static Div compare(Side a, Side b, String phase) {
    for (String[] qq : QUERIES) {
      String x = q(a.db, qq[1]), y = q(b.db, qq[1]);
      if (!x.equals(y)) { try { Thread.sleep(1500); } catch (Exception e) {} String x2 = q(a.db, qq[1]), y2 = q(b.db, qq[1]);
        if (x2.equals(y2)) { System.out.println("RESULT TRANSIENT " + phase + " " + qq[0] + " (equal again after 1.5 s) seed=" + cseed); return null; }
        System.out.println("RESULT PERSISTENT " + phase + " " + qq[0] + " seed=" + cseed); x = x2; y = y2; Div d = new Div(); d.phase = phase; d.query = qq[0]; d.with = x; d.without = y; return d; }
    }
    return null;
  }

  // ---- generation (model-based, so that ops reference live logical ids)
  static Random R; static int nv, ne; static List<Integer> liveV, liveE; static Map<Integer, int[]> ends; static Map<Integer, String> vtype;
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
      if (o.t.equals("L") && R.nextBoolean()) o.p = "light"; if (o.t.equals("K")) o.v = R.nextInt(8) == 0 ? null : (Object) (long) R.nextInt(8); o.id = ne++; liveE.add(o.id); ends.put(o.id, new int[]{o.a, o.b}); }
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
    R = new Random(seed); nv = 0; ne = 0; liveV = new ArrayList<>(); liveE = new ArrayList<>(); ends = new HashMap<>(); vtype = new HashMap<>();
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
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " seeds=" + s0 + ".." + s1 + " txs=" + n + " allowRemove=" + rm);
    int bad = 0;
    for (long seed = s0; seed <= s1; seed++) {
      cseed = seed; List<Tx> txs = gen(seed, n, rm);
      Div d = run(dir, txs, true);
      if (d == null) continue;
      bad++;
      System.out.println("RESULT SEED " + seed + " DIVERGES " + d.phase + " query=" + d.query + " (tx " + d.txIndex + " of " + txs.size() + ")");
      List<Tx> m = minimize(dir, txs, d, true);
      Div md = run(dir, m, true);
      System.out.println("RESULT MINIMAL seed=" + seed + " query=" + (md == null ? "?" : md.query) + " phase=" + (md == null ? "?" : md.phase));
      System.out.print(show(m));
      if (md != null) { System.out.println("RESULT   with view   : " + md.with); System.out.println("RESULT   without view: " + md.without); }
    }
    System.out.println("RESULT SUMMARY seeds=" + (s1 - s0 + 1) + " diverging=" + bad + " commits=" + commits + " asyncTimeouts=" + timeouts + " viewNotReadyAfterCreate=" + buildNotReady + " waitBuild=" + waitBuild);
    System.out.println("RESULT DONE");
  }
}
