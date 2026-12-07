// REMOVE WHEN: the 10258 triangle push-down review is answered (candidates filed or dropped).
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** usage: java TriFuzz.java dbdir seedStart seedEnd [view=0|1|2(both)]   prints  seed|mode|view|query|engine|brute  and MISMATCH lines */
public class TriFuzz {
  static final String[] MODES = {"uniq","dupnull","longstr","longdbl","bool","floatint","unicode","longbig"};
  static Random r; static boolean LARGE = false;
  static Database db;
  record E(int s, int d, String t) {}
  static int n; static String[] vt; static Object[] id; static Object[] w; static List<E> edges;
  static final Map<String,String> PARENT = Map.of("L3","L1");

  static boolean isa(String t, String l) { return t.equals(l) || (PARENT.containsKey(t) && PARENT.get(t).equals(l)); }

  static Object genId(int mode, int i) {
    switch (MODES[mode]) {
      case "uniq": return (long) i;
      case "dupnull": { int x = r.nextInt(10); if (x == 0) return null; return (long) r.nextInt(n / 3 + 1); }
      case "longstr": { int x = r.nextInt(10); if (x < 2) return "s" + r.nextInt(30); if (x == 2) return null; return (long) r.nextInt(n); }
      case "longdbl": { int x = r.nextInt(12);
        if (x == 0) return Double.NaN; if (x == 1) return -0.0; if (x == 2) return 0.0; if (x == 3) return r.nextInt(n) + 0.5;
        if (x == 4) return (double) r.nextInt(n); if (x==5) return null; return (long) r.nextInt(n); }
      case "bool": { int x = r.nextInt(6); if (x == 0) return null; if (x==1) return (long) r.nextInt(3); return r.nextBoolean(); }
      case "floatint": { int x = r.nextInt(4); if (x == 0) return (float) r.nextInt(n); if (x == 1) return r.nextInt(n); if (x==2) return (short) r.nextInt(n); return (long) r.nextInt(n); }
      case "unicode": { String[] pool = {"a","b","\uFF5E","\uD83D\uDE00","\uE000","z","\uFFFF","\uD800\uDC00","ab",""}; int x = r.nextInt(12); if (x==0) return null; return x==1? (Object)(long) r.nextInt(5) : pool[r.nextInt(pool.length)]; }
      case "longbig": { int x = r.nextInt(8); long base = 1L << 53; if (x==0) return base + r.nextInt(4); if (x==1) return (double) (base + r.nextInt(4)); if (x==2) return base - r.nextInt(3); if (x==3) return Long.MAX_VALUE - r.nextInt(3); if (x==4) return Long.MIN_VALUE + r.nextInt(2); return (long) r.nextInt(n); }
    }
    return null;
  }

  static boolean num(Object o) { return o instanceof Number; }
  /** Cypher comparison: returns Boolean or null */
  static Boolean cmp(String op, Object x, Object y) {
    if (x == null || y == null) return null;
    int c;
    if (num(x) && num(y)) {
      double dx = ((Number) x).doubleValue(), dy = ((Number) y).doubleValue();
      boolean ix = !(x instanceof Double || x instanceof Float), iy = !(y instanceof Double || y instanceof Float);
      if (Double.isNaN(dx) || Double.isNaN(dy)) return op.equals("<>");
      if (ix && iy) c = Long.compare(((Number) x).longValue(), ((Number) y).longValue());
      else if (ix) c = new java.math.BigDecimal(((Number) x).longValue()).compareTo(new java.math.BigDecimal(dy));
      else if (iy) c = new java.math.BigDecimal(dx).compareTo(new java.math.BigDecimal(((Number) y).longValue()));
      else c = Double.compare(dx + 0.0, dy + 0.0);
    } else if (x instanceof String sx && y instanceof String sy) {
      c = Arrays.compare(sx.codePoints().toArray(), sy.codePoints().toArray());
    } else if (x instanceof Boolean bx && y instanceof Boolean by) c = Boolean.compare(bx, by);
    else return null;
    return switch (op) { case "<" -> c < 0; case ">" -> c > 0; case "<=" -> c <= 0; case ">=" -> c >= 0; case "=" -> c == 0; default -> c != 0; };
  }

  record Q(String[] dir, String[] typ, String[] lab, String[][] where, String ret, boolean anon) {
    String cy() {
      String a = "a", b = anon ? "" : "b", c = anon ? "" : "c";
      String[] nm = {a, b, c, a};
      StringBuilder sb = new StringBuilder("MATCH ");
      for (int i = 0; i < 4; i++) {
        sb.append('(').append(nm[i]).append(lab[i] == null ? "" : ":" + lab[i]).append(')');
        if (i < 3) {
          String t = typ[i] == null ? "" : ":" + typ[i];
          String rel = "[" + t + "]";
          sb.append(switch (dir[i]) { case "B" -> "-" + rel + "-"; case "O" -> "-" + rel + "->"; default -> "<-" + rel + "-"; });
        }
      }
      if (where.length > 0) {
        sb.append(" WHERE ");
        for (int i = 0; i < where.length; i++) { if (i > 0) sb.append(" AND "); sb.append(where[i][0]).append('.').append(where[i][1]).append(' ').append(where[i][2]).append(' ').append(where[i][3]).append('.').append(where[i][1]); }
      }
      return sb + " RETURN " + ret + " AS n";
    }
  }

  static boolean isBBB(Q q){ return q.dir[0].equals("B")&&q.dir[1].equals("B")&&q.dir[2].equals("B"); }
  static long brute(Q q) { return LARGE ? brute2(q) : brute1(q); }
  static long brute2(Q q) {
    // adjacency per hop: from vertex -> list of {to, edgeIdx}
    List<List<int[]>[]> adj = new ArrayList<>();
    for (int h = 0; h < 3; h++) { @SuppressWarnings("unchecked") List<int[]>[] m = new List[n];
      for (int i = 0; i < edges.size(); i++) { E e = edges.get(i); if (q.typ[h] != null && !q.typ[h].equals(e.t)) continue;
        // hop h goes from node h to node h+1 (node 3 is node 0)
        if (q.dir[h].equals("B") || q.dir[h].equals("O")) { if (m[e.s] == null) m[e.s] = new ArrayList<>(); m[e.s].add(new int[]{e.d, i}); }
        if (q.dir[h].equals("B") || q.dir[h].equals("I")) { if (!(q.dir[h].equals("B") && e.s == e.d)) { if (m[e.d] == null) m[e.d] = new ArrayList<>(); m[e.d].add(new int[]{e.s, i}); } }
      } adj.add(m); }
    long cnt = 0; Set<Integer> distinctA = new HashSet<>();
    for (int a = 0; a < n; a++) { if (q.lab[0] != null && !isa(vt[a], q.lab[0])) continue; if (q.lab[3] != null && !isa(vt[a], q.lab[3])) continue; if (adj.get(0)[a] == null) continue;
      for (int[] h0 : adj.get(0)[a]) { int b = h0[0]; if (q.lab[1] != null && !isa(vt[b], q.lab[1])) continue; if (adj.get(1)[b] == null) continue;
        for (int[] h1 : adj.get(1)[b]) { int c = h1[0]; if (q.lab[2] != null && !isa(vt[c], q.lab[2])) continue; if (adj.get(2)[c] == null || h1[1] == h0[1]) continue;
          int[] vv = {a, b, c}; boolean ok = true;
          for (String[] wc : q.where) { Object x = prop(wc[1], vv["abc".indexOf(wc[0])]), y = prop(wc[1], vv["abc".indexOf(wc[3])]); if (!Boolean.TRUE.equals(cmp(wc[2], x, y))) { ok = false; break; } }
          if (!ok) continue;
          for (int[] h2 : adj.get(2)[c]) if (h2[0] == a && h2[1] != h0[1] && h2[1] != h1[1]) { cnt++; distinctA.add(a); }
        }}}
    return q.ret.startsWith("count(DISTINCT") ? distinctA.size() : cnt;
  }
  static long brute1(Q q) {
    // edge incidence per ordered pair
    int[] va = new int[3];
    long cnt = 0; Set<Integer> distinctA = new HashSet<>();
    List<List<List<Integer>>> hopEdges;
    // edgesBetween[x][y] by hop spec computed lazily
    for (int a = 0; a < n; a++) { if (q.lab[0] != null && !isa(vt[a], q.lab[0])) continue; if (q.lab[3] != null && !isa(vt[a], q.lab[3])) continue;
      for (int b = 0; b < n; b++) { if (q.lab[1] != null && !isa(vt[b], q.lab[1])) continue;
        List<Integer> e0 = hop(q, 0, a, b); if (e0.isEmpty()) continue;
        for (int c = 0; c < n; c++) { if (q.lab[2] != null && !isa(vt[c], q.lab[2])) continue;
          List<Integer> e1 = hop(q, 1, b, c); if (e1.isEmpty()) continue;
          List<Integer> e2 = hop(q, 2, c, a); if (e2.isEmpty()) continue;
          int[] vv = {a, b, c}; boolean ok = true;
          for (String[] wc : q.where) {
            Object x = prop(wc[1], vv["abc".indexOf(wc[0])]), y = prop(wc[1], vv["abc".indexOf(wc[3])]);
            if (!Boolean.TRUE.equals(cmp(wc[2], x, y))) { ok = false; break; }
          }
          if (!ok) continue;
          long m = 0;
          for (int x : e0) for (int y : e1) { if (x == y) continue; for (int z : e2) if (z != x && z != y) m++; }
          cnt += m; if (m > 0) distinctA.add(a);
        }}}
    return q.ret.startsWith("count(DISTINCT") ? distinctA.size() : cnt;
  }
  static Object prop(String p, int v) { return p.equals("id") ? id[v] : w[v]; }
  static List<Integer> hop(Q q, int h, int x, int y) {
    List<Integer> res = new ArrayList<>();
    for (int i = 0; i < edges.size(); i++) { E e = edges.get(i);
      if (q.typ[h] != null && !q.typ[h].equals(e.t)) continue;
      boolean m = switch (q.dir[h]) { case "B" -> (e.s == x && e.d == y) || (e.s == y && e.d == x); case "O" -> e.s == x && e.d == y; default -> e.s == y && e.d == x; };
      if (m) res.add(i); }
    return res;
  }

  static long run(String cy) {
    try (ResultSet rs = db.query("opencypher", cy)) { return ((Number) rs.next().getProperty("n")).longValue(); }
    catch (Throwable t) { return Long.MIN_VALUE; }
  }

  public static void main(String[] args) throws Exception {
    String path = args[0]; int s0 = Integer.parseInt(args[1]), s1 = Integer.parseInt(args[2]); int viewMode = args.length > 3 ? Integer.parseInt(args[3]) : 2; boolean large = args.length > 4 && args[4].equals("1"); LARGE = large;
    long total = 0, mism = 0;
    System.out.println("java=" + System.getProperty("java.version"));
    for (int seed = s0; seed < s1; seed++) {
      r = new Random(seed * 7919L + 1);
      int mode = seed % MODES.length;
      n = large ? 1100 + r.nextInt(1200) : 30 + r.nextInt(40);
      DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop();
      db = f.create();
      db.command("sql", "CREATE VERTEX TYPE L1"); db.command("sql", "CREATE VERTEX TYPE L2"); db.command("sql", "CREATE VERTEX TYPE L3 EXTENDS L1");
      db.command("sql", "CREATE EDGE TYPE T"); db.command("sql", "CREATE EDGE TYPE U");
      vt = new String[n]; id = new Object[n]; w = new Object[n]; edges = new ArrayList<>();
      RID[] rid = new RID[n];
      db.begin();
      for (int i = 0; i < n; i++) {
        int x = r.nextInt(10); vt[i] = x < 4 ? "L1" : x < 7 ? "L2" : "L3";
        MutableVertex v = db.newVertex(vt[i]); Object o = genId(mode, i); if (o != null) v.set("id", o);
        if (r.nextInt(8) != 0) v.set("w", (long) r.nextInt(4)); v.save(); rid[i] = v.getIdentity();
      }
      int m = large ? n * 3 : n * (3 + r.nextInt(4));
      for (int k = 0; k < m; k++) {
        int x = r.nextInt(n), y = r.nextInt(8) == 0 ? x : r.nextInt(n); String t = r.nextInt(10) < 7 ? "T" : "U";
        int reps = r.nextInt(8) == 0 ? 2 : 1;
        for (int j = 0; j < reps; j++) { rid[x].asVertex().newEdge(t, rid[y]).save(); edges.add(new E(x, y, t)); }
        if (r.nextInt(6) == 0) { rid[y].asVertex().newEdge(t, rid[x]).save(); edges.add(new E(y, x, t)); }
      }
      db.commit();
      // re-read stored values
      Map<RID,Integer> idx = new HashMap<>(); for (int i = 0; i < n; i++) idx.put(rid[i], i);
      for (int i = 0; i < n; i++) { Vertex v = rid[i].asVertex(); id[i] = v.has("id") ? v.get("id") : null; w[i] = v.has("w") ? v.get("w") : null; }
      for (int view = 0; view < 2; view++) {
        if (viewMode != 2 && view != viewMode) continue;
        if (view == 1) {
          db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (L1, L2, L3) EDGE TYPES (T, U) PROPERTIES (id, w) UPDATE MODE OFF");
          for (int i = 0; i < 240; i++) {
            try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'gav'")) {
              if (rs.hasNext() && "READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; }
            Thread.sleep(250);
          }
        }
        List<Q> qs = queries();
        for (Q q : qs) {
          String cy = q.cy(); long eng = run(cy); long br = brute(q); total++;
          boolean bad = eng != br; if (bad) mism++;
          System.out.println((bad ? "MISMATCH " : "ok ") + "seed=" + seed + " mode=" + MODES[mode] + " view=" + view + " n=" + n + " e=" + edges.size() + " | " + cy + " | engine=" + (eng == Long.MIN_VALUE ? "ERR" : eng) + " brute=" + br);
        }
      }
      db.drop();
    }
    System.out.println("TOTAL queries=" + total + " mismatches=" + mism);
  }

  static List<Q> queries() {
    List<Q> l = new ArrayList<>();
    String[][] dirs = {{"B","B","B"},{"O","O","O"},{"I","I","I"},{"O","O","I"},{"B","B","O"},{"O","B","B"},{"I","O","O"},{"O","I","O"}};
    String[][] typs = {{"T","T","T"},{"U","U","U"},{"T","T","U"},{null,null,null},{"T",null,"T"}};
    String[][] labs = {{null,null,null,null},{"L1","L1","L1","L1"},{"L2","L2","L2","L2"},{"L3","L3","L3","L3"},{"L1","L1","L1",null},{null,"L1","L1","L1"},{"L1","L2","L1","L1"},{"L1",null,"L1","L1"},{"L1","L1","L1","L2"},{null,null,null,"L1"},{"L1","L1","L1","L3"}};
    String[][][] wheres = {
      {},
      {{"a","id","<","b"},{"b","id","<","c"}},
      {{"a","id",">","b"},{"b","id",">","c"}},
      {{"c","id","<","b"},{"b","id","<","a"}},
      {{"a","id","<","b"},{"b","id","<","c"},{"a","id","<","c"}},
      {{"a","id","<","b"},{"c","id",">","b"}},
      {{"a","id","<","c"},{"c","id","<","b"}},
      {{"b","id","<","a"},{"a","id","<","c"}},
      {{"a","id","<=","b"},{"b","id","<=","c"}},
      {{"a","id","<","b"},{"b","id","<=","c"}},
      {{"a","id","<","b"},{"b","id","<","c"},{"a","w","<>","c"}},
      {{"a","w","<","b"},{"b","w","<","c"}},
      {{"a","id","<","b"}},
      {{"b","id","<","a"},{"b","id","<","c"}},
      {{"a","id","<","b"},{"b","id","<","c"},{"c","id","<","a"}},
      {{"a","id","<","b"},{"b","id","<","c"},{"a","id",">","c"}},
      {{"a","id","<","b"},{"b","id","<","c"},{"a","id","<","b"}},
      {{"a","id","<","b"},{"b","id","<","a"},{"b","id","<","c"}},
    };
    String[] rets = {"count(*)", "count(*)", "count(*)", "count(a)", "count(DISTINCT a)"};
    Random q = new Random(99);
    for (String[] d : dirs) for (String[] t : typs) {
      // push-down shapes get more coverage: BBB first
      boolean bbb = d[0].equals("B") && d[1].equals("B") && d[2].equals("B");
      int samples = bbb ? (LARGE ? 60 : 40) : 4;
      for (int s = 0; s < samples; s++) {
        String[][] wh = wheres[q.nextInt(wheres.length)]; String[] lb = labs[q.nextInt(labs.length)];
        String ret = rets[q.nextInt(rets.length)];
        boolean anon = wh.length == 0 && q.nextBoolean();
        l.add(new Q(d, t, lb, wh, ret, anon));
      }
    }
    return l;
  }
}
