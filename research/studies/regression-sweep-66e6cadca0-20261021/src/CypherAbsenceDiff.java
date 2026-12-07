// Targeted check for upstream #9598 / #9599 / #9600 / #9608 (Cypher planner: absence-tested OPTIONAL MATCH as anti-join, MATCH as pattern graph, edge counts from totals,
// property predicates on the count push-downs), commits c29c4713c0 .. 2b0a7a636f, between 6d7e4400a3 and 66e6cadca0.
// REMOVE WHEN: the 2026-10-11 regression sweep (66e6cadca0 against 6d7e4400a3) is handed back.
//
// java CypherAbsenceDiff <empty directory> [seeds] [queries per situation]
// Per seed: a random graph (vertex types Base, A extends Base, B extends Base, C extends A; edge types R, R2 extends R, S; self loops, parallel edges, null
// properties), then a battery of random Cypher queries (counts over 1 to 3 hop patterns with label alternatives, type alternatives, all three directions and
// property filters, count(DISTINCT), variable-length trails, absence tests through OPTIONAL MATCH + WITH ... WHERE x IS NULL in five spellings, stacked absence tests,
// WHERE NOT (pattern), OPTIONAL MATCH counts, edge totals) asked in six situations: plain, with a full view, with a partially covering view, inside an open
// transaction that deleted and inserted vertices and edges (rolled back afterwards), the same with the full view, and after close and reopen. The oracle is a plain
// Java pattern matcher over the model (Cypher relationship uniqueness inside one MATCH, an undirected self loop matched once). The graph is also built with an index
// on p in the second pass of each seed.
// Output: one line per query "ok|MISMATCH|ERR", so the output of two builds can be diffed; a SUMMARY at the end.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableEdge;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

public class CypherAbsenceDiff {
  // ---- model
  static final class V { int id; String type; Integer p; boolean dead; RID rid; V copy() { V c = new V(); c.id = id; c.type = type; c.p = p; c.dead = dead; c.rid = rid; return c; } }
  static final class E { int u, v; String type; Integer w; boolean dead; RID rid; E copy() { E c = new E(); c.u = u; c.v = v; c.type = type; c.w = w; c.dead = dead; c.rid = rid; return c; } }
  static final class Model {
    List<V> vs = new ArrayList<>(); List<E> es = new ArrayList<>(); List<List<Integer>> adj;
    Model copy() { Model m = new Model(); for (V v : vs) m.vs.add(v.copy()); for (E e : es) m.es.add(e.copy()); return m; }
    void prepare() { adj = new ArrayList<>(); for (int i = 0; i < vs.size(); i++) adj.add(new ArrayList<>());
      for (int i = 0; i < es.size(); i++) { E e = es.get(i); if (e.dead) continue; adj.get(e.u).add(i); if (e.v != e.u) adj.get(e.v).add(i); } }
  }
  static String parentOf(String t) { switch (t) { case "A": case "B": return "Base"; case "C": return "A"; default: return null; } }
  static boolean isa(String t, String label) { for (String x = t; x != null; x = parentOf(x)) if (x.equals(label)) return true; return false; }
  static boolean eisa(String t, String s) { return t.equals(s) || (t.equals("R2") && s.equals("R")); }
  static boolean labelOk(V v, String lab) { if (lab == null) return true; for (String s : lab.split("\\|")) if (isa(v.type, s)) return true; return false; }
  static boolean pfOk(V v, Integer pf) { return pf == null || (v.p != null && v.p.intValue() == pf); }
  static boolean typeOk(E e, String[] ts) { if (ts == null) return true; for (String t : ts) if (eisa(e.type, t)) return true; return false; }

  static final class Hop { char dir; String[] types; }
  static final class Pat { String[] labels; Hop[] hops; Integer[] pf; }

  static void walk(Model m, Pat p, int h, int x, int[] path, Set<Integer> used, List<int[]> out) {
    if (h == p.hops.length) { out.add(path.clone()); return; }
    Hop hop = p.hops[h];
    for (int ei : m.adj.get(x)) {
      E e = m.es.get(ei);
      if (used.contains(ei) || !typeOk(e, hop.types)) continue;
      int y;
      if (hop.dir == 'o') { if (e.u != x) continue; y = e.v; }
      else if (hop.dir == 'i') { if (e.v != x) continue; y = e.u; }
      else y = e.u == x ? e.v : e.u;
      V vy = m.vs.get(y);
      if (vy.dead || !labelOk(vy, p.labels[h + 1]) || !pfOk(vy, p.pf[h + 1])) continue;
      used.add(ei); path[h + 1] = y;
      walk(m, p, h + 1, y, path, used, out);
      used.remove(ei);
    }
  }
  static List<int[]> bindings(Model m, Pat p, int start) {
    List<int[]> out = new ArrayList<>();
    for (int s = 0; s < m.vs.size(); s++) {
      if (start >= 0 && s != start) continue;
      V v = m.vs.get(s);
      if (v.dead || !labelOk(v, p.labels[0]) || !pfOk(v, p.pf[0])) continue;
      int[] path = new int[p.hops.length + 1]; path[0] = s;
      walk(m, p, 0, s, path, new HashSet<>(), out);
    }
    return out;
  }

  // ---- query text
  static String lab(String l) { return l == null ? "" : ":" + l; }
  static String node(int i, String l) { return "(n" + i + lab(l) + ")"; }
  static String hopText(int i, Hop h, boolean named) {
    String inner = (named ? "r" + i : "") + (h.types == null ? "" : ":" + String.join("|", h.types));
    String b = "[" + inner + "]";
    return h.dir == 'o' ? "-" + b + "->" : h.dir == 'i' ? "<-" + b + "-" : "-" + b + "-";
  }
  static String chain(Pat p) { StringBuilder s = new StringBuilder(node(0, p.labels[0])); for (int i = 0; i < p.hops.length; i++) s.append(hopText(i, p.hops[i], true)).append(node(i + 1, p.labels[i + 1])); return s.toString(); }
  static String where(Pat p) { List<String> w = new ArrayList<>(); for (int i = 0; i < p.pf.length; i++) if (p.pf[i] != null) w.add("n" + i + ".p = " + p.pf[i]); return w.isEmpty() ? "" : " WHERE " + String.join(" AND ", w); }

  interface Oracle { long[] eval(Model m); }
  static final class Q { String kind, text; Oracle o; Q(String k, String t, Oracle o) { kind = k; text = t; this.o = o; } }

  // ---- generator
  static final String[] LABELS = { null, null, "Base", "A", "B", "C", "A|B", "B|C" };
  static final String[][] TYPES = { null, null, { "R" }, { "R2" }, { "S" }, { "R", "S" }, { "R2", "S" }, { "R", "R2" } };
  static Pat randPat(Random r, int hops, boolean allowDirs) {
    Pat p = new Pat(); p.labels = new String[hops + 1]; p.pf = new Integer[hops + 1]; p.hops = new Hop[hops];
    for (int i = 0; i <= hops; i++) { p.labels[i] = LABELS[r.nextInt(LABELS.length)]; if (r.nextInt(4) == 0) p.pf[i] = r.nextInt(5); }
    for (int i = 0; i < hops; i++) { Hop h = new Hop(); int d = r.nextInt(10); h.dir = d < 5 ? 'o' : d < 8 ? 'i' : 'u'; h.types = TYPES[r.nextInt(TYPES.length)]; p.hops[i] = h; }
    return p;
  }
  static Pat one(Pat p, int i) { Pat q = new Pat(); q.labels = new String[] { p.labels[i], p.labels[i + 1] }; q.pf = new Integer[] { null, p.pf[i + 1] }; q.hops = new Hop[] { p.hops[i] }; return q; }

  static List<Q> gen(Random r, int count) {
    List<Q> qs = new ArrayList<>();
    for (int k = 0; k < count; k++) {
      final int kind = r.nextInt(100);
      final int hops = r.nextInt(10) < 4 ? 1 : r.nextInt(10) < 7 ? 2 : 3;
      final Pat p = randPat(r, hops, true);
      if (kind < 12) {
        qs.add(new Q("count", "MATCH " + chain(p) + where(p) + " RETURN count(*) AS n", m -> new long[] { bindings(m, p, -1).size() }));
      } else if (kind < 18) {
        qs.add(new Q("count-r0", "MATCH " + chain(p) + where(p) + " RETURN count(r0) AS n", m -> new long[] { bindings(m, p, -1).size() }));
      } else if (kind < 24) {
        final String last = "n" + hops;
        qs.add(new Q("count-last", "MATCH " + chain(p) + where(p) + " RETURN count(" + last + ") AS n", m -> new long[] { bindings(m, p, -1).size() }));
      } else if (kind < 31) {
        final String last = "n" + hops;
        qs.add(new Q("count-distinct-last", "MATCH " + chain(p) + where(p) + " RETURN count(DISTINCT " + last + ") AS n", m -> {
          Set<Integer> s = new HashSet<>(); for (int[] b : bindings(m, p, -1)) s.add(b[hops]); return new long[] { s.size() }; }));
      } else if (kind < 36) {
        final Hop h = p.hops[0]; final String t = h.types == null ? null : h.types[0];
        final Pat q = new Pat(); q.labels = new String[] { null, null }; q.pf = new Integer[2]; q.hops = new Hop[] { new Hop() };
        q.hops[0].dir = r.nextBoolean() ? 'o' : 'u'; q.hops[0].types = t == null ? null : new String[] { t };
        final String body = q.hops[0].dir == 'o' ? "()-[r" + (t == null ? "" : ":" + t) + "]->()" : "(a)-[r" + (t == null ? "" : ":" + t) + "]-(b)";
        qs.add(new Q("totals", "MATCH " + body + " RETURN count(*) AS n", m -> new long[] { bindings(m, q, -1).size() }));
      } else if (kind < 42) {
        // variable length trails of one type
        final String t = new String[] { "R", "R2", "S" }[r.nextInt(3)]; final char d = "oiu".charAt(r.nextInt(3)); final int lo = 1 + r.nextInt(2), hi = lo + r.nextInt(2);
        final String l0 = LABELS[r.nextInt(LABELS.length)], l1 = LABELS[r.nextInt(LABELS.length)];
        final String rel = d == 'o' ? "-[:" + t + "*" + lo + ".." + hi + "]->" : d == 'i' ? "<-[:" + t + "*" + lo + ".." + hi + "]-" : "-[:" + t + "*" + lo + ".." + hi + "]-";
        qs.add(new Q("varlen", "MATCH " + node(0, l0) + rel + node(1, l1) + " RETURN count(*) AS n", m -> {
          long tot = 0;
          for (int k2 = lo; k2 <= hi; k2++) { Pat v = new Pat(); v.labels = new String[k2 + 1]; v.pf = new Integer[k2 + 1]; v.hops = new Hop[k2];
            v.labels[0] = l0; v.labels[k2] = l1; for (int i = 0; i < k2; i++) { Hop h = new Hop(); h.dir = d; h.types = new String[] { t }; v.hops[i] = h; }
            tot += bindings(m, v, -1).size(); }
          return new long[] { tot }; }));
      } else {
        // absence family on a one-hop pattern from node 0
        final Pat q = one(p, 0);
        q.labels[0] = LABELS[r.nextInt(LABELS.length)];
        final String l0 = q.labels[0], l1 = q.labels[1]; final Hop h = q.hops[0];
        final Integer bf = q.pf[1];
        final String opt = "OPTIONAL MATCH (n0)" + hopText(0, h, true) + node(1, l1) + (bf == null ? "" : " WHERE n1.p = " + bf);
        final String start = "MATCH " + node(0, l0);
        final int form = r.nextInt(10);
        if (form == 0) {
          qs.add(new Q("anti-with", start + " " + opt + " WITH n0, n1 WHERE n1 IS NULL RETURN count(n0) AS n", m -> new long[] { anti(m, q, null) }));
        } else if (form == 1) {
          qs.add(new Q("anti-rename", start + " " + opt + " WITH n0 AS x, n1 AS y WHERE y IS NULL RETURN count(x) AS n", m -> new long[] { anti(m, q, null) }));
        } else if (form == 2) {
          qs.add(new Q("anti-sum", start + " " + opt + " WITH n0, n1 WHERE n1 IS NULL RETURN coalesce(sum(n0.id), 0) AS n", m -> new long[] { antiSum(m, q) }));
        } else if (form == 3) {
          if (bf != null) { q.pf[1] = null; }
          final Pat qq = q;
          final String notp = "(n0)" + hopText(0, h, false) + "(" + lab(l1) + ")";
          qs.add(new Q("anti-not-pattern", start + " WHERE NOT " + notp + " RETURN count(n0) AS n", m -> new long[] { anti(m, qq, null) }));
        } else if (form == 4) {
          final Integer ap = r.nextInt(5);
          qs.add(new Q("anti-and-pred", start + " " + opt + " WITH n0, n1 WHERE n1 IS NULL AND n0.p > " + ap + " RETURN count(n0) AS n", m -> new long[] { anti(m, q, ap) }));
        } else if (form == 5) {
          final Pat q2 = one(randPat(r, 1, true), 0); q2.labels[0] = l0; q2.pf[1] = null;
          final String opt2 = "OPTIONAL MATCH (n0)" + hopText(1, q2.hops[0], true) + node(2, q2.labels[1]);
          qs.add(new Q("anti-stacked", start + " " + opt + " " + opt2 + " WITH n0, n1, n2 WHERE n1 IS NULL AND n2 IS NULL RETURN count(n0) AS n",
              m -> { Pat a = q; Pat b = q2; long c = 0; for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, l0)) continue;
                if (bindings(m, a, s).isEmpty() && bindings(m, b, s).isEmpty()) c++; } return new long[] { c }; }));
        } else if (form == 6) {
          qs.add(new Q("opt-count", start + " " + opt + " RETURN count(*) AS n, count(n1) AS m", m -> {
            long rows = 0, hit = 0; for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, l0)) continue;
              int c = bindings(m, q, s).size(); hit += c; rows += Math.max(1, c); } return new long[] { rows, hit }; }));
        } else if (form == 7) {
          qs.add(new Q("opt-count-b", start + " " + opt + " RETURN count(n1) AS n", m -> {
            long hit = 0; for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, l0)) continue; hit += bindings(m, q, s).size(); } return new long[] { hit }; }));
        } else if (form == 8) {
          qs.add(new Q("anti-null-prop", start + " " + opt + " WITH n0, n1 WHERE n1.p IS NULL RETURN count(n0) AS n", m -> {
            // rows whose optional match failed (n1 null) or matched a vertex with a null p
            long c = 0; for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, l0)) continue;
              List<int[]> bs = bindings(m, q, s); if (bs.isEmpty()) c++; else for (int[] b : bs) if (m.vs.get(b[1]).p == null) c++; } return new long[] { c }; }));
        } else {
          qs.add(new Q("anti-edge-w", start + " OPTIONAL MATCH (n0)" + hopText(0, h, true) + node(1, l1) + " WHERE r0.w > 5 WITH n0, r0 WHERE r0 IS NULL RETURN count(n0) AS n", m -> {
            long c = 0; for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, l0)) continue;
              if (!hasHeavy(m, q, s)) c++; } return new long[] { c }; }));
        }
      }
    }
    return qs;
  }
  // edge-weight variant: does start vertex s have a one-hop match along an edge with w > 5 (the vertex filter pf[1] is ignored: the query has none for this form)
  static boolean hasHeavy(Model m, Pat q, int x) {
    Hop hop = q.hops[0];
    for (int ei : m.adj.get(x)) {
      E e = m.es.get(ei); if (!typeOk(e, hop.types) || e.w == null || e.w <= 5) continue;
      int y;
      if (hop.dir == 'o') { if (e.u != x) continue; y = e.v; } else if (hop.dir == 'i') { if (e.v != x) continue; y = e.u; } else y = e.u == x ? e.v : e.u;
      V vy = m.vs.get(y); if (vy.dead || !labelOk(vy, q.labels[1])) continue;
      return true;
    }
    return false;
  }
  static long anti(Model m, Pat q, Integer andP) {
    long c = 0;
    for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, q.labels[0])) continue;
      if (andP != null && !(v.p != null && v.p > andP)) continue;
      if (bindings(m, q, s).isEmpty()) c++; }
    return c;
  }
  static long antiSum(Model m, Pat q) {
    long c = 0;
    for (int s = 0; s < m.vs.size(); s++) { V v = m.vs.get(s); if (v.dead || !labelOk(v, q.labels[0])) continue; if (bindings(m, q, s).isEmpty()) c += v.id; }
    return c;
  }

  // ---- database
  static void createView(Database db, String body) throws Exception {
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav " + body);
    for (int i = 0; i < 6000; i++) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gav")) {
        if (rs.hasNext() && "READY".equals(rs.next().getProperty("status"))) return;
      }
      Thread.sleep(20);
    }
    throw new IllegalStateException("view not ready");
  }
  static void dropView(Database db) { try { db.command("sql", "DROP GRAPH ANALYTICAL VIEW gav"); } catch (Exception e) { System.out.println("note drop view: " + e.getMessage()); } }

  static Model build(Random r, Database db, boolean indexed) {
    db.command("sql", "CREATE VERTEX TYPE Base");
    db.command("sql", "CREATE VERTEX TYPE A EXTENDS Base");
    db.command("sql", "CREATE VERTEX TYPE B EXTENDS Base");
    db.command("sql", "CREATE VERTEX TYPE C EXTENDS A");
    db.command("sql", "CREATE PROPERTY Base.id INTEGER");
    db.command("sql", "CREATE PROPERTY Base.p INTEGER");
    if (indexed) db.command("sql", "CREATE INDEX ON Base (p) NOTUNIQUE");
    db.command("sql", "CREATE EDGE TYPE R");
    db.command("sql", "CREATE EDGE TYPE R2 EXTENDS R");
    db.command("sql", "CREATE EDGE TYPE S");
    db.command("sql", "CREATE PROPERTY R.w INTEGER");
    db.command("sql", "CREATE PROPERTY S.w INTEGER");
    final Model m = new Model();
    final int nv = 120, ne = 400;
    db.transaction(() -> {
      for (int i = 0; i < nv; i++) {
        V v = new V(); v.id = i; v.type = new String[] { "Base", "A", "B", "C", "A", "B" }[r.nextInt(6)]; v.p = r.nextInt(7) == 0 ? null : r.nextInt(5);
        MutableVertex mv = db.newVertex(v.type).set("id", v.id); if (v.p != null) mv.set("p", v.p); mv.save(); v.rid = mv.getIdentity(); m.vs.add(v);
      }
      for (int i = 0; i < ne; i++) {
        E e = new E(); int roll = r.nextInt(100);
        if (roll < 4) { e.u = r.nextInt(nv); e.v = e.u; }
        else if (roll < 14 && !m.es.isEmpty()) { E o = m.es.get(r.nextInt(m.es.size())); e.u = o.u; e.v = o.v; }
        else { e.u = r.nextInt(nv); e.v = r.nextInt(nv); }
        e.type = new String[] { "R", "R2", "S" }[r.nextInt(3)]; e.w = r.nextInt(5) == 0 ? null : r.nextInt(10);
        MutableEdge me = ((MutableVertex) db.lookupByRID(m.vs.get(e.u).rid, true).asVertex().modify()).newEdge(e.type, m.vs.get(e.v).rid);
        if (e.w != null) me.set("w", e.w); me.save(); e.rid = me.getIdentity(); m.es.add(e);
      }
    });
    return m;
  }
  /** deletes and inserts inside the open transaction; returns the mutated copy of the model */
  static Model mutate(Random r, Database db, Model base) {
    Model m = base.copy();
    for (int i = 0; i < m.es.size(); i++) if (!m.es.get(i).dead && r.nextInt(100) < 8) { db.lookupByRID(m.es.get(i).rid, true).asEdge().delete(); m.es.get(i).dead = true; }
    for (int i = 0; i < m.vs.size(); i++) if (!m.vs.get(i).dead && r.nextInt(100) < 4) {
      db.lookupByRID(m.vs.get(i).rid, true).asVertex().delete(); m.vs.get(i).dead = true;
      for (E e : m.es) if (e.u == i || e.v == i) e.dead = true;
    }
    for (int i = 0; i < 6; i++) {
      V v = new V(); v.id = 1000 + i; v.type = new String[] { "Base", "A", "B", "C" }[r.nextInt(4)]; v.p = r.nextInt(5);
      MutableVertex mv = db.newVertex(v.type).set("id", v.id).set("p", v.p); mv.save(); v.rid = mv.getIdentity(); m.vs.add(v);
    }
    for (int i = 0; i < 40; i++) {
      E e = new E(); do { e.u = r.nextInt(m.vs.size()); } while (m.vs.get(e.u).dead); do { e.v = r.nextInt(m.vs.size()); } while (m.vs.get(e.v).dead);
      e.type = new String[] { "R", "R2", "S" }[r.nextInt(3)]; e.w = r.nextInt(10);
      MutableEdge me = ((MutableVertex) db.lookupByRID(m.vs.get(e.u).rid, true).asVertex().modify()).newEdge(e.type, m.vs.get(e.v).rid);
      me.set("w", e.w); me.save(); e.rid = me.getIdentity(); m.es.add(e);
    }
    return m;
  }

  static int checks = 0, bad = 0, errs = 0, nonzero = 0;
  static final boolean VERBOSE = Boolean.getBoolean("verbose");
  static final TreeMap<String, int[]> BY_KIND = new TreeMap<>();
  static void run(Database db, Model m, List<Q> qs, String sit) {
    m.prepare();
    int sb = bad, se = errs, sc = checks;
    for (int i = 0; i < qs.size(); i++) {
      Q q = qs.get(i); long[] exp = q.o.eval(m); long[] got;
      int[] bk = BY_KIND.computeIfAbsent(q.kind, k -> new int[3]); bk[0]++;
      try (ResultSet rs = db.query("opencypher", q.text)) {
        got = new long[exp.length];
        com.arcadedb.query.sql.executor.Result row = rs.next();
        got[0] = ((Number) row.getProperty("n")).longValue(); if (exp.length > 1) got[1] = ((Number) row.getProperty("m")).longValue();
      } catch (Exception e) {
        errs++; bk[2]++; checks++;
        System.out.println("ERR " + sit + " q" + i + " " + q.kind + " | " + q.text + " | " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
        continue;
      }
      checks++;
      if (exp[0] != 0) nonzero++;
      if (VERBOSE && i < 40) System.out.println("  " + sit + " q" + i + " " + q.kind + " | " + q.text + " | " + Arrays.toString(exp));
      if (!Arrays.equals(exp, got)) { bad++; bk[1]++; System.out.println("MISMATCH " + sit + " q" + i + " " + q.kind + " | " + q.text + " | engine " + Arrays.toString(got) + " oracle " + Arrays.toString(exp)); }
    }
    System.out.println("situation " + sit + ": " + (checks - sc) + " checks, " + (bad - sb) + " mismatches, " + (errs - se) + " errors");
  }

  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final int seeds = a.length > 1 ? Integer.parseInt(a[1]) : 4, nq = a.length > 2 ? Integer.parseInt(a[2]) : 120;
    for (int seed = 1; seed <= seeds; seed++) for (int ix = 0; ix < 2; ix++) {
      Random r = new Random(seed * 7919L + ix);
      DatabaseFactory f = new DatabaseFactory(a[0] + "/s" + seed + "-" + ix);
      if (f.exists()) f.open().drop();
      Database db = f.create();
      Model m = build(r, db, ix == 1);
      List<Q> qs = gen(new Random(seed * 31L), nq);
      String tag = "s" + seed + (ix == 1 ? "/indexed" : "/plain");
      System.out.println("== " + tag + " vertices " + m.vs.size() + " edges " + m.es.size());
      run(db, m, qs, tag + " plain");
      createView(db, "VERTEX TYPES (Base, A, B, C) EDGE TYPES (R, R2, S) PROPERTIES (id, p) EDGE PROPERTIES (w) UPDATE MODE OFF");
      run(db, m, qs, tag + " full-view");
      Model mv;
      db.begin();   // mutations inside an open transaction (the view is still the committed one)
      mv = mutate(new Random(seed * 17L), db, m);
      run(db, mv, qs, tag + " tx-mutated-full-view");
      db.rollback();
      dropView(db);
      createView(db, "VERTEX TYPES (A, B) EDGE TYPES (R) PROPERTIES (id, p) UPDATE MODE OFF");
      run(db, m, qs, tag + " partial-view");
      dropView(db);
      db.begin();
      mv = mutate(new Random(seed * 17L), db, m);
      run(db, mv, qs, tag + " tx-mutated");
      db.rollback();
      run(db, m, qs, tag + " after-rollback");
      db.close();
      db = f.open();
      run(db, m, qs, tag + " reopen");
      db.close();
      db = f.open(); db.drop();
    }
    System.out.println("---- BY KIND (queries, mismatches, errors)");
    for (Map.Entry<String, int[]> e : BY_KIND.entrySet()) System.out.println(e.getKey() + " " + e.getValue()[0] + " " + e.getValue()[1] + " " + e.getValue()[2]);
    System.out.println("SUMMARY checks " + checks + " mismatches " + bad + " errors " + errs + " nonzero-answers " + nonzero);
  }
}
