// REMOVE WHEN: the Graph Analytical View algo.* differential fuzz candidates (2026-10-19) are filed and verified on their fixes.
// Differential fuzz: two identical databases, one with a Graph Analytical View, the other without; the same random committed
// transactions on both; a battery of openCypher queries compared after every commit and after a reopen. Failing cases are minimized.
// java GavAlgoFuzz.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <seedFrom> <seedTo> <txsPerSeed> <allowRemove 0|1>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavTrans {
  static class Op { String k, t, p; int a = -1, b = -1, id = -1; int sqlId() { return id; } Object v; String sql;
    public String toString() { return k + (sql != null ? " " + sql : " " + t + " a=" + a + " b=" + b + " p=" + p + " v=" + (v == null ? "null" : v instanceof Object[] ar ? Arrays.toString(ar) : v.getClass().getSimpleName() + ":" + v)); } }
  static class Tx { boolean base; List<Op> ops = new ArrayList<>(); Tx(boolean b) { base = b; } }
  static class Div { String phase, query, with, without; int txIndex; }

  static String mode; static long timeouts = 0, commits = 0, buildNotReady = 0; static boolean waitBuild = true;

  // {name, cypher, columns (comma), flags}; flag "part" = column 2 is an arbitrary component label, compare as a partition
  static String C(String call, String y, String ret) { return "CALL " + call + " YIELD " + y + " RETURN " + ret; }
  static final String ST = "MATCH (s:P) WITH s ORDER BY id(s) LIMIT 1 ";
  static final String NC = "id(node) AS n, componentId AS c", DG = "id(node) AS n, inDegree AS i, outDegree AS o, degree AS d", TY = "id(node) AS n, triangles AS t, clusteringCoefficient AS cc";
  static final String NCY = "node, componentId", DGY = "node, inDegree, outDegree, degree", TYY = "node, triangles, clusteringCoefficient";
  static final String[][] QUERIES = {
    {"cntAny", "MATCH (n) RETURN count(n) AS c", "c", ""},
    {"wcc", C("algo.wcc()", NCY, NC), "n,c", "part"},
    {"wccK", C("algo.wcc(['K'])", NCY, NC), "n,c", "part"},
    {"wccKL", C("algo.wcc(['K','L'])", NCY, NC), "n,c", "part"},
    {"scc", C("algo.scc()", NCY, NC), "n,c", "part"},
    {"sccKL", C("algo.scc(['K','L'])", NCY, NC), "n,c", "part"},
    {"deg", C("algo.degree()", DGY, DG), "n,i,o,d", ""},
    {"degK", C("algo.degree(['K'])", DGY, DG), "n,i,o,d", ""},
    {"degKL", C("algo.degree(['K','L'], 'OUT')", DGY, DG), "n,i,o,d", ""},
    {"degL", C("algo.degree(['L'], 'IN')", DGY, DG), "n,i,o,d", ""},
    {"tri", C("algo.triangleCount()", TYY, TY), "n,t,cc", ""},
    {"triK", C("algo.triangleCount(['K'])", TYY, TY), "n,t,cc", ""},
    {"triKL", C("algo.triangleCount(['K','L'])", TYY, TY), "n,t,cc", ""},
    {"lcc", C("algo.localClusteringCoefficient()", "node, localClusteringCoefficient", "id(node) AS n, localClusteringCoefficient AS c"), "n,c", ""},
    {"lccKL", C("algo.localClusteringCoefficient(['K','L'])", "node, localClusteringCoefficient", "id(node) AS n, localClusteringCoefficient AS c"), "n,c", ""},
    {"kcore", C("algo.kcore()", "node, coreNumber", "id(node) AS n, coreNumber AS c"), "n,c", ""},
    {"kcoreKL", C("algo.kcore(['K','L'])", "node, coreNumber", "id(node) AS n, coreNumber AS c"), "n,c", ""},
    {"bfs", ST + C("algo.bfs(s)", "node, depth", "id(node) AS n, depth AS d"), "n,d", ""},
    {"bfsOut", ST + C("algo.bfs(s, ['K','L'], 'OUT')", "node, depth", "id(node) AS n, depth AS d"), "n,d", ""},
    {"bfsIn2", ST + C("algo.bfs(s, ['K'], 'IN', 2)", "node, depth", "id(node) AS n, depth AS d"), "n,d", ""},
    {"pr", C("algo.pagerank({maxIterations: 20, tolerance: 0.0})", "node, score", "id(node) AS n, score AS s"), "n,s", ""},
    {"prIn", C("algo.pagerank({maxIterations: 15, tolerance: 0.0, direction: 'IN'})", "node, score", "id(node) AS n, score AS s"), "n,s", ""},
    {"prW", C("algo.pagerank({maxIterations: 15, tolerance: 0.0, weightProperty: 'ep'})", "node, score", "id(node) AS n, score AS s"), "n,s", ""},
    {"ar", C("algo.articlerank({maxIterations: 20, tolerance: 0.0})", "node, score", "id(node) AS n, score AS s"), "n,s", ""},
    {"ppr", ST + C("algo.personalizedPageRank(s, ['K','L'], 0.85, 20, 0.0)", "nodeId, score", "id(nodeId) AS n, score AS s"), "n,s", ""},
    {"dij", ST + C("algo.dijkstra.singleSource(s, ['K'], 'ep')", "node, cost", "id(node) AS n, cost AS c"), "n,c", ""},
    {"dijBoth", ST + C("algo.dijkstra.singleSource(s, ['K'], 'ep', 'BOTH')", "node, cost", "id(node) AS n, cost AS c"), "n,c", ""},
    {"bridges", C("algo.bridges()", "source, target", "id(source) AS a, id(target) AS b"), "a,b", ""},
    {"artpts", C("algo.articulationPoints()", "node", "id(node) AS n"), "n", ""},
    {"bip", C("algo.bipartite()", "node, isBipartite", "id(node) AS n, isBipartite AS b"), "n,b", ""},
  };
  static Map<String, int[]> cover = new TreeMap<>(); // name -> {ok, exc}
  static boolean transAsDiv = false; static long curSeed; static List<Tx> curTxs; static int curIdx; static long calls = 0, transient_ = 0; static String lastTx = ""; static boolean excl = false; // excl: no lightweight edges (#10339), no algo.degree* (candidate A, already reported)

  static String cellStr(Object o) { return o == null ? "null" : o instanceof Number ? (o instanceof Double || o instanceof Float ? "D" + o : "N" + o) : "S" + o; }
  static List<List<Object>> qa(Database db, String s, String[] cols, boolean part) {
    List<List<Object>> out = new ArrayList<>(); calls++;
    try (ResultSet rs = db.query("opencypher", s)) {
      while (rs.hasNext()) { Result r = rs.next(); List<Object> row = new ArrayList<>(); for (String c : cols) row.add(r.getProperty(c)); out.add(row); }
    } catch (Throwable e) { String m = e.getMessage() == null ? "" : e.getMessage().replaceAll("[0-9#:]+", "#"); return new ArrayList<>(List.of(new ArrayList<>(List.of("EXC " + e.getClass().getSimpleName() + " " + (m.length() > 80 ? m.substring(0, 80) : m))))); }
    if (part) { Map<Object, String> mn = new HashMap<>(); for (List<Object> r : out) { String k = String.valueOf(r.get(0)); mn.merge(r.get(1), k, (x, y) -> x.compareTo(y) <= 0 ? x : y); } for (List<Object> r : out) r.set(1, "P" + mn.get(r.get(1))); }
    out.sort(Comparator.comparing(r -> r.stream().map(GavTrans::cellStr).toList().toString()));
    return out;
  }
  static boolean eq(Object x, Object y) {
    if (x instanceof Double || y instanceof Double || x instanceof Float || y instanceof Float) { if (!(x instanceof Number) || !(y instanceof Number)) return false; double a = ((Number) x).doubleValue(), b = ((Number) y).doubleValue();
      if (Double.isNaN(a) || Double.isNaN(b)) return Double.isNaN(a) && Double.isNaN(b); if (Double.isInfinite(a) || Double.isInfinite(b)) return a == b; return Math.abs(a - b) <= 1e-6 * Math.max(1.0, Math.max(Math.abs(a), Math.abs(b))); }
    return Objects.equals(x, y) || (x instanceof Number && y instanceof Number && ((Number) x).longValue() == ((Number) y).longValue());
  }
  static boolean eqRows(List<List<Object>> x, List<List<Object>> y) {
    if (x.size() != y.size()) return false;
    for (int i = 0; i < x.size(); i++) { if (x.get(i).size() != y.get(i).size()) return false; for (int j = 0; j < x.get(i).size(); j++) if (!eq(x.get(i).get(j), y.get(i).get(j))) return false; }
    return true;
  }
  static String showRows(List<List<Object>> r) { String s = r.size() + " rows " + r.stream().map(List::toString).collect(java.util.stream.Collectors.joining(";")); return s.length() > 900 ? s.substring(0, 900) + "..." : s; }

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
    int pad = Integer.getInteger("pad", 0); if (pad > 0) for (Side sd : new Side[]{a, b}) { sd.db.begin(); for (int i = 0; i < pad; i++) sd.db.newVertex("Q").set("id", (long) i).save(); sd.db.commit(); }
    try {
      int i = 0; boolean viewMade = false; Div d = null; curTxs = txs;
      for (Tx tx : txs) { curIdx = i;
        if (!tx.base && !viewMade) { makeView(a); viewMade = true; }
        for (Side s : new Side[]{a, b}) {
          StringBuilder err = s == a ? ea : eb;
          lastTx = tx.ops.toString();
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

  static Div compare(Side a, Side b, String phase) {
    for (String[] qq : QUERIES) {
      if (excl && qq[0].startsWith("deg")) continue;
      String[] cols = qq[2].split(","); boolean part = qq[3].equals("part");
      List<List<Object>> x = qa(a.db, qq[1], cols, part), y = qa(b.db, qq[1], cols, part);
      boolean exc = x.size() == 1 && x.get(0).get(0) instanceof String m && m.startsWith("EXC");
      cover.computeIfAbsent(qq[0], k -> new int[3])[exc ? 1 : 0]++; if (!exc && !x.isEmpty()) cover.get(qq[0])[2]++;
      if (!eqRows(x, y)) {
        GraphAnalyticalView gv = GraphAnalyticalViewRegistry.get(a.db, "gav");
        String first = "view=" + (gv == null ? "null" : gv.getStatus() + " pending=" + gv.hasPendingChanges()) + " lastTx=[" + lastTx + "] with=" + showRows(x) + " | without=" + showRows(y);
        if (transAsDiv) { Div d = new Div(); d.phase = phase; d.query = qq[0]; d.with = showRows(x); d.without = showRows(y); return d; }
        try { Thread.sleep(1500); } catch (Exception e) {}
        x = qa(a.db, qq[1], cols, part); y = qa(b.db, qq[1], cols, part);
        if (eqRows(x, y)) { transient_++; System.out.println("RESULT TRANSIENT seed=" + curSeed + " idx=" + curIdx + " " + phase + " " + qq[0] + " (equal again after 1.5 s) first: " + first); System.out.print(show(curTxs.subList(0, curIdx + 1))); continue; }
        System.out.println("RESULT PERSISTENT " + phase + " " + qq[0] + " first: " + first);
        Div d = new Div(); d.phase = phase; d.query = qq[0]; d.with = showRows(x); d.without = showRows(y); return d; }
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
      if (o.t.equals("L") && R.nextBoolean() && !excl) o.p = "light"; if (o.t.equals("K")) o.v = R.nextInt(8) == 0 ? null : (Object) (long) R.nextInt(8); o.id = ne++; liveE.add(o.id); ends.put(o.id, new int[]{o.a, o.b}); }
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

  static Div runN(String dir, List<Tx> c, boolean reopen, Div d) { for (int k = 0; k < 4; k++) { Div e = run(dir, c, reopen); if (same(d, e)) return e; } return null; }
  static List<Tx> copy(List<Tx> l) { List<Tx> o = new ArrayList<>(); for (Tx t : l) { Tx n = new Tx(t.base); n.ops.addAll(t.ops); o.add(n); } return o; }
  static boolean same(Div d, Div e) { return d != null && e != null && (transAsDiv ? e.with.contains("null") : d.query.equals(e.query)) && d.phase.startsWith("op") == e.phase.startsWith("op"); }
  static List<Tx> minimize(String dir, List<Tx> txs, Div d, boolean reopen) {
    boolean ch = true; int tries = 0;
    while (ch && tries < 400) { ch = false;
      for (int i = txs.size() - 1; i >= 0; i--) { List<Tx> c = copy(txs); c.remove(i); tries++; if (same(d, runN(dir, c, reopen, d))) { txs = c; ch = true; } }
      for (int i = txs.size() - 1; i >= 0; i--) for (int j = txs.get(i).ops.size() - 1; j >= 0 && txs.get(i).ops.size() > 1; j--) { List<Tx> c = copy(txs); c.get(i).ops.remove(j); tries++; if (same(d, runN(dir, c, reopen, d))) { txs = c; ch = true; } }
    }
    return txs;
  }
  static String show(List<Tx> txs) { StringBuilder sb = new StringBuilder(); int i = 0; for (Tx t : txs) { sb.append("RESULT   ").append(t.base ? "base" : "tx").append(i++).append(":\n"); for (Op o : t.ops) sb.append("RESULT      ").append(o).append('\n'); } return sb.toString(); }

  public static void main(String[] a) throws Exception {
    String dir = a[0]; mode = a[1]; long s0 = Long.parseLong(a[2]), s1 = Long.parseLong(a[3]); int n = Integer.parseInt(a[4]); boolean rm = a[5].equals("1"); waitBuild = !(a.length > 6 && a[6].equals("race")); excl = a.length > 7 && a[7].startsWith("excl"); transAsDiv = a.length > 7 && a[7].equals("exclmin");
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " seeds=" + s0 + ".." + s1 + " txs=" + n + " allowRemove=" + rm);
    int bad = 0;
    int burn = Integer.getInteger("burn", 0); for (int i = 0; i < burn; i++) { Thread t = new Thread(() -> { long z = 0; while (true) z += System.nanoTime() & 1; }); t.setDaemon(true); t.start(); }
    int rep = a.length > 8 ? Integer.parseInt(a[8]) : 1;
    for (long seed = s0; seed <= s1; seed++) for (int rr = 0; rr < rep; rr++) {
      curSeed = seed; List<Tx> txs = gen(seed, n, rm);
      if (transAsDiv) { Div d0 = null; for (int k = 0; k < 4 && (d0 == null || !d0.with.contains("null")); k++) d0 = run(dir, txs, false); if (d0 == null || !d0.with.contains("null")) continue; }
      Div d = run(dir, txs, !transAsDiv);
      if (d == null || (transAsDiv && !d.with.contains("null"))) continue;
      bad++;
      System.out.println("RESULT SEED " + seed + " DIVERGES " + d.phase + " query=" + d.query + " (tx " + d.txIndex + " of " + txs.size() + ")");
      List<Tx> m = minimize(dir, txs, d, !transAsDiv);
      Div md = runN(dir, m, !transAsDiv, d);
      System.out.println("RESULT MINIMAL seed=" + seed + " query=" + (md == null ? "?" : md.query) + " phase=" + (md == null ? "?" : md.phase));
      System.out.print(show(m));
      if (md != null) { System.out.println("RESULT   with view   : " + md.with); System.out.println("RESULT   without view: " + md.without); }
    }
    System.out.println("RESULT SUMMARY seeds=" + (s1 - s0 + 1) + " diverging=" + bad + " commits=" + commits + " asyncTimeouts=" + timeouts + " viewNotReadyAfterCreate=" + buildNotReady + " waitBuild=" + waitBuild + " algoCalls=" + calls + " transient=" + transient_);
    cover.forEach((k, v) -> System.out.println("RESULT COVER " + k + " ok=" + v[0] + " exc=" + v[1] + " nonEmpty=" + v[2]));
    System.out.println("RESULT DONE");
  }
}
