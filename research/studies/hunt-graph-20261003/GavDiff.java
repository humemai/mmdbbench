import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

/**
 * Graph Analytical View differential: the same graph question answered with a GAV in place, again after the view is
 * dropped, and by a brute-force oracle over the adjacency this program built. Seeded random graph over three edge types
 * (K and L two-way, U one-way), self-loops and parallel edges, optional mutations after the view is built and an
 * optional reopen.
 *
 *   java GavDiff <dbDir> N M seed mode(SYNCHRONOUS|OFF|ASYNCHRONOUS) mutate(0|1) reopen(0|1)
 */
public class GavDiff {
  record E(String t, int s, int d, RID rid) {}

  static Database db;
  static final Map<Integer, RID> vids = new TreeMap<>();
  static final Map<Integer, Integer> ages = new HashMap<>();   // id -> age (absent = null)
  static final List<E> edges = new ArrayList<>();
  static Random rnd;
  static int nextId;
  static final Set<RID> deletedVertexRids = new HashSet<>();

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]), m = Integer.parseInt(a[2]);
    final long seed = Long.parseLong(a[3]);
    final String mode = a[4];
    final boolean mutate = a[5].equals("1"), reopen = a[6].equals("1");
    rnd = new Random(seed);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + " | N=" + n + " M=" + m + " seed=" + seed + " mode=" + mode + " mutate=" + mutate + " reopen="
        + reopen);
    db = new DatabaseFactory(dir).create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE PROPERTY P.id INTEGER");
    db.command("sql", "CREATE PROPERTY P.age INTEGER");
    db.command("sql", "CREATE INDEX ON P (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE K");
    db.command("sql", "CREATE EDGE TYPE L");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    db.transaction(() -> {
      for (int i = 0; i < n; i++)
        addVertex();
    });
    db.transaction(() -> {
      for (int i = 0; i < m; i++)
        addRandomEdge(n);
      // a few explicit self-loops and parallel edges on every type
      for (String t : new String[] { "K", "L", "U" })
        for (int k = 0; k < 3; k++) {
          final int v = rnd.nextInt(n);
          addEdge(t, v, v);
          final E e = edges.get(rnd.nextInt(edges.size()));
          addEdge(e.t(), e.s(), e.d());
        }
    });
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K, L, U) PROPERTIES (id, age) UPDATE MODE " + mode);
    awaitView("built");
    if (mutate) {
      // three transactions: delete edges, delete vertices (with their edges), add vertices, edges, loops, parallels
      db.transaction(() -> {
        for (int k = 0; k < Math.max(1, edges.size() / 20); k++) {
          final E e = edges.remove(rnd.nextInt(edges.size()));
          db.lookupByRID(e.rid(), true).asEdge().delete();
        }
      });
      db.transaction(() -> {
        final List<Integer> ids = new ArrayList<>(vids.keySet());
        for (int k = 0; k < Math.max(1, ids.size() / 50); k++) {
          final int id = ids.get(rnd.nextInt(ids.size()));
          if (!vids.containsKey(id))
            continue;
          deletedVertexRids.add(vids.get(id));
          db.lookupByRID(vids.remove(id), true).asVertex().delete();
          ages.remove(id);
          edges.removeIf(e -> e.s() == id || e.d() == id);
        }
      });
      db.transaction(() -> {
        for (int k = 0; k < Math.max(1, n / 100); k++)
          addVertex();
        for (int k = 0; k < Math.max(1, m / 20); k++)
          addRandomEdge(nextId);
        for (String t : new String[] { "K", "U" }) {
          final List<Integer> live = new ArrayList<>(vids.keySet());
          final int v = live.get(rnd.nextInt(live.size()));
          addEdge(t, v, v);
          final E e = edges.get(rnd.nextInt(edges.size()));
          addEdge(e.t(), e.s(), e.d());
        }
      });
      awaitView("after mutations");
      final Set<Integer> reused = new HashSet<>();
      for (var en : vids.entrySet())
        if (deletedVertexRids.contains(en.getValue()))
          reused.add(en.getKey());
      final Map<String, Long> touch = new TreeMap<>();
      for (E e : edges)
        if (reused.contains(e.s()) || reused.contains(e.d()))
          touch.merge(e.t() + (e.s() == e.d() ? "(loop)" : ""), 1L, Long::sum);
      System.out.println("RESULT reuse: " + reused.size() + " live vertices on a deleted vertex's RID, edges touching them by type " + touch);
    }
    if (reopen) {
      db.close();
      db = new DatabaseFactory(dir).open();
      awaitView("after reopen");
    }

    final LinkedHashMap<String, Supplier<String>> qs = queries();
    final Map<String, String> withView = new LinkedHashMap<>(), used = new LinkedHashMap<>();
    for (var q : qs.entrySet()) {
      withView.put(q.getKey(), safe(q.getValue()));
      used.put(q.getKey(), planUses(q.getKey()));
    }
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    final Map<String, String> noView = new LinkedHashMap<>();
    for (var q : qs.entrySet())
      noView.put(q.getKey(), safe(q.getValue()));
    final Map<String, String> oracle = oracle();
    int diffs = 0;
    for (String k : qs.keySet()) {
      final String w = withView.get(k), nv = noView.get(k), o = oracle.get(k);
      final boolean viewDiff = !w.equals(nv);
      final boolean oracleDiff = o != null && (!o.equals(w) || !o.equals(nv));
      if (viewDiff || oracleDiff)
        diffs++;
      System.out.println("RESULT " + (viewDiff ? "DIFF-VIEW " : "") + (oracleDiff ? "DIFF-ORACLE " : "") + k + " | gav=" + used.get(k)
          + " | view=" + shorten(w) + " | noview=" + shorten(nv) + (o != null ? " | oracle=" + shorten(o) : ""));
    }
    System.out.println("RESULT " + qs.size() + " queries, " + diffs + " with a difference");
    db.close();
  }

  static void addVertex() {
    final int id = nextId++;
    final MutableVertex v = db.newVertex("P").set("id", id);
    if (rnd.nextInt(10) != 0) {
      final int age = 18 + rnd.nextInt(63);
      v.set("age", age);
      ages.put(id, age);
    }
    v.save();
    vids.put(id, v.getIdentity());
  }

  static void addRandomEdge(int bound) {
    final List<Integer> live = new ArrayList<>(vids.keySet());
    final int s = live.get(rnd.nextInt(live.size())), d = live.get(rnd.nextInt(live.size()));
    final String t = new String[] { "K", "K", "L", "U" }[rnd.nextInt(4)];
    addEdge(t, s, d);
  }

  static void addEdge(String t, int s, int d) {
    final MutableVertex from = db.lookupByRID(vids.get(s), true).asVertex().modify();
    final MutableEdge e = from.newEdge(t, vids.get(d));
    edges.add(new E(t, s, d, e.getIdentity()));
  }

  static void awaitView(String when) throws Exception {
    final GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "g");
    final boolean ok = v != null && v.awaitReady(300, TimeUnit.SECONDS);
    System.out.println("RESULT view " + when + ": " + (v == null ? "absent" : v.getStatus() + " ready=" + ok + " mode=" + v.getUpdateMode()));
  }

  // ------------------------------------------------------------------ the questions
  static LinkedHashMap<String, Supplier<String>> queries() {
    final LinkedHashMap<String, Supplier<String>> q = new LinkedHashMap<>();
    cy(q, "C01 K out count", "MATCH (a:P)-[:K]->(b:P) RETURN count(*) AS c");
    cy(q, "C02 K|L out count", "MATCH (a:P)-[:K|L]->(b:P) RETURN count(*) AS c");
    cy(q, "C03 any out count", "MATCH (a:P)-[]->(b:P) RETURN count(*) AS c");
    cy(q, "C04 K in count", "MATCH (a:P)<-[:K]-(b:P) RETURN count(*) AS c");
    cy(q, "C05 K undirected count", "MATCH (a:P)-[:K]-(b:P) RETURN count(*) AS c");
    cy(q, "C06 U out count", "MATCH (a:P)-[:U]->(b:P) RETURN count(*) AS c");
    cy(q, "C07 U in count", "MATCH (a:P)<-[:U]-(b:P) RETURN count(*) AS c");
    cy(q, "C08 K 2-hop count", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS c");
    cy(q, "C09 K 2-hop distinct end", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(DISTINCT c) AS c");
    cy(q, "C10 K out-degree list", "MATCH (a:P)-[:K]->(b:P) RETURN a.id AS id, count(*) AS d ORDER BY id");
    cy(q, "C11 K directed triangles", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(a) RETURN count(*) AS c");
    cy(q, "C12 K co-target pairs", "MATCH (a:P)-[:K]->(b:P)<-[:K]-(c:P) RETURN count(*) AS c");
    cy(q, "C13 K anti-join", "MATCH (a:P)-[:K]->(b:P) WHERE NOT (b)-[:K]->(a) RETURN count(*) AS c");
    cy(q, "C14 K*1..3 from 0 distinct", "MATCH (a:P {id: 0})-[:K*1..3]->(b:P) RETURN count(DISTINCT b) AS c");
    cy(q, "C15 K*0..2 all count", "MATCH (a:P)-[:K*0..2]->(b:P) RETURN count(*) AS c");
    cy(q, "C16 K target age>50", "MATCH (a:P)-[:K]->(b:P) WHERE b.age > 50 RETURN count(*) AS c");
    cy(q, "C17 K by target age (nulls)", "MATCH (a:P)-[:K]->(b:P) RETURN b.age AS age, count(*) AS c ORDER BY age");
    cy(q, "C18 K distinct targets", "MATCH (a:P)-[:K]->(b:P) RETURN count(DISTINCT b) AS c");
    cy(q, "C19 optional U count", "MATCH (a:P) OPTIONAL MATCH (a)-[:U]->(b:P) RETURN count(b) AS c");
    cy(q, "C20 K|L 2-hop count", "MATCH (a:P)-[:K|L]->(b:P)-[:K|L]->(c:P) RETURN count(*) AS c");
    cy(q, "C21 K out-degree top5", "MATCH (a:P)-[:K]->(b:P) RETURN a.id AS id, count(*) AS d ORDER BY d DESC, id LIMIT 5");
    cy(q, "C22 K in-degree list", "MATCH (a:P)<-[:K]-(b:P) RETURN a.id AS id, count(*) AS d ORDER BY id");
    cy(q, "C23 vertices with no K out", "MATCH (a:P) WHERE NOT (a)-[:K]->() RETURN count(*) AS c");
    cy(q, "C24 K 3-hop count", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(d:P) RETURN count(*) AS c");
    cy(q, "C25 L undirected degree list", "MATCH (a:P)-[:L]-(b:P) RETURN a.id AS id, count(*) AS d ORDER BY id");
    for (int[] p : pairs())
      cy(q, "C26 shortestPath K " + p[0] + "->" + p[1],
          "MATCH p = shortestPath((a:P {id: " + p[0] + "})-[:K*]->(b:P {id: " + p[1] + "})) RETURN length(p) AS len");
    sql(q, "S01 expand out K count", "SELECT count(*) AS c FROM (SELECT expand(out('K')) FROM P)");
    sql(q, "S02 out K degree list", "SELECT id, out('K').size() AS d FROM P ORDER BY id");
    sql(q, "S03 in K degree list", "SELECT id, in('K').size() AS d FROM P ORDER BY id");
    sql(q, "S04 both K degree list", "SELECT id, both('K').size() AS d FROM P ORDER BY id");
    sql(q, "S05 out U degree list", "SELECT id, out('U').size() AS d FROM P ORDER BY id");
    sql(q, "S06 in U degree list", "SELECT id, in('U').size() AS d FROM P ORDER BY id");
    sql(q, "S07 SQL MATCH K count", "MATCH {type: P, as: a}-K->{as: b} RETURN count(*) AS c");
    sql(q, "S08 out K out K count", "SELECT count(*) AS c FROM (SELECT expand(out('K').out('K')) FROM P)");
    for (int[] p : pairs())
      q.put("S09 shortestPath K " + p[0] + "->" + p[1], () -> {
        final RID s = vids.get(p[0]), d = vids.get(p[1]);
        if (s == null || d == null)
          return "endpoint gone";
        final List<Result> r = db.query("sql", "SELECT shortestPath(?, ?, 'OUT', 'K') AS sp", s, d).stream().toList();
        final Object sp = r.isEmpty() ? null : r.get(0).getProperty("sp");
        final int size = sp instanceof Collection<?> c ? c.size() : -1;
        return size <= 0 ? "none" : String.valueOf(size - 1);
      });
    q.put("J01 API countEdges OUT K", () -> {
      long t = 0;
      for (RID r : vids.values())
        t += db.lookupByRID(r, true).asVertex().countEdges(Vertex.DIRECTION.OUT, "K");
      return String.valueOf(t);
    });
    q.put("J02 API getVertices IN U total", () -> {
      long t = 0;
      for (RID r : vids.values())
        for (Vertex ignored : db.lookupByRID(r, true).asVertex().getVertices(Vertex.DIRECTION.IN, "U"))
          t++;
      return String.valueOf(t);
    });
    return q;
  }

  static List<int[]> pairs() {
    final List<int[]> ps = new ArrayList<>();
    final Random r = new Random(7);
    final List<Integer> ids = new ArrayList<>(vids.keySet());
    for (int i = 0; i < 4; i++) {
      final int x = ids.get(r.nextInt(ids.size()));
      int y = ids.get(r.nextInt(ids.size()));
      if (y == x)
        y = ids.get((ids.indexOf(x) + 1) % ids.size());
      ps.add(new int[] { x, y });
    }
    return ps;
  }

  static final Map<String, String> CYPHER = new HashMap<>();

  static void cy(Map<String, Supplier<String>> q, String name, String cypher) {
    CYPHER.put(name, cypher);
    q.put(name, () -> rows(db.query("opencypher", cypher)));
  }

  static void sql(Map<String, Supplier<String>> q, String name, String s) {
    q.put(name, () -> rows(db.query("sql", s)));
  }

  static String rows(ResultSet rs) {
    final StringBuilder sb = new StringBuilder();
    while (rs.hasNext()) {
      final Result r = rs.next();
      final List<String> names = new ArrayList<>(r.getPropertyNames());
      Collections.sort(names);
      final StringJoiner j = new StringJoiner(",", "(", ")");
      for (String nm : names) {
        Object v = r.getProperty(nm);
        if (v instanceof Number num && !(v instanceof Double) && !(v instanceof Float))
          v = num.longValue();
        j.add(String.valueOf(v));
      }
      sb.append(j);
    }
    rs.close();
    return sb.length() == 0 ? "[]" : sb.toString();
  }

  static String safe(Supplier<String> s) {
    try {
      return s.get();
    } catch (Throwable t) {
      return "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' ');
    }
  }

  static String planUses(String key) {
    final String cy = CYPHER.get(key);
    if (cy == null)
      return "-";
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + cy)) {
      final StringBuilder sb = new StringBuilder();
      rs.getExecutionPlan().ifPresent(p -> sb.append(p.prettyPrint(0, 2)));
      while (rs.hasNext())
        sb.append(rs.next().toJSON());
      final String plan = sb.toString();
      return plan.contains("GAV") || plan.contains("CSR") || plan.contains("Analytical") ? "y" : "n";
    } catch (Throwable t) {
      return "?";
    }
  }

  static String shorten(String s) {
    if (s.length() <= 90)
      return s;
    return s.substring(0, 60) + "...[" + s.length() + " chars, h=" + Integer.toHexString(s.hashCode()) + "]";
  }

  // ------------------------------------------------------------------ the oracle
  static Map<String, String> oracle() {
    final Map<String, String> o = new HashMap<>();
    final List<E> k = edges.stream().filter(e -> e.t().equals("K")).toList();
    final List<E> l = edges.stream().filter(e -> e.t().equals("L")).toList();
    final List<E> u = edges.stream().filter(e -> e.t().equals("U")).toList();
    final List<E> kl = edges.stream().filter(e -> !e.t().equals("U")).toList();
    o.put("C01 K out count", c(k.size()));
    o.put("C02 K|L out count", c(kl.size()));
    o.put("C03 any out count", c(edges.size()));
    o.put("C04 K in count", c(k.size()));
    o.put("C06 U out count", c(u.size()));
    o.put("C07 U in count", c(u.size()));
    o.put("C08 K 2-hop count", c(twoHop(k)));
    final Set<Integer> ends = new HashSet<>();
    for (E e1 : k)
      for (E e2 : k)
        if (e1 != e2 && e1.d() == e2.s())
          ends.add(e2.d());
    o.put("C09 K 2-hop distinct end", c(ends.size()));
    final Map<Integer, Integer> outK = new TreeMap<>(), inK = new TreeMap<>();
    for (E e : k) {
      outK.merge(e.s(), 1, Integer::sum);
      inK.merge(e.d(), 1, Integer::sum);
    }
    o.put("C10 K out-degree list", pairsStr(outK));
    long tri = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e2 != e1 && e1.d() == e2.s())
          for (E e3 : k)
            if (e3 != e1 && e3 != e2 && e2.d() == e3.s() && e3.d() == e1.s())
              tri++;
    o.put("C11 K directed triangles", c(tri));
    long co = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e1 != e2 && e1.d() == e2.d())
          co++;
    o.put("C12 K co-target pairs", c(co));
    long anti = 0;
    for (E e : k)
      if (k.stream().noneMatch(f -> f.s() == e.d() && f.d() == e.s()))
        anti++;
    o.put("C13 K anti-join", c(anti));
    if (vids.containsKey(0)) {
      final Set<Integer> reach = new HashSet<>();
      trails(k, 0, 1, 3, new HashSet<>(), reach);
      o.put("C14 K*1..3 from 0 distinct", c(reach.size()));
    } else
      o.put("C14 K*1..3 from 0 distinct", c(0));
    o.put("C15 K*0..2 all count", c(vids.size() + k.size() + twoHop(k)));
    o.put("C16 K target age>50", c(k.stream().filter(e -> ages.getOrDefault(e.d(), -1) > 50).count()));
    final Map<Integer, Integer> byAge = new TreeMap<>(Comparator.nullsFirst(Comparator.naturalOrder()));
    for (E e : k)
      byAge.merge(ages.get(e.d()), 1, Integer::sum);
    o.put("C18 K distinct targets", c(k.stream().map(E::d).distinct().count()));
    o.put("C19 optional U count", c(u.size()));
    o.put("C20 K|L 2-hop count", c(twoHop(kl)));
    o.put("C22 K in-degree list", pairsStr(inK));
    o.put("C23 vertices with no K out", c(vids.keySet().stream().filter(id -> !outK.containsKey(id)).count()));
    long three = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e2 != e1 && e1.d() == e2.s())
          for (E e3 : k)
            if (e3 != e1 && e3 != e2 && e2.d() == e3.s())
              three++;
    o.put("C24 K 3-hop count", c(three));
    for (int[] p : pairs()) {
      final int len = bfs(k, p[0], p[1]);
      o.put("C26 shortestPath K " + p[0] + "->" + p[1], len < 0 ? "[]" : "(" + len + ")");
      o.put("S09 shortestPath K " + p[0] + "->" + p[1], vids.containsKey(p[0]) && vids.containsKey(p[1]) ? (len < 0 ? "none" : String.valueOf(len)) : "endpoint gone");
    }
    o.put("S01 expand out K count", c(k.size()));
    final StringBuilder s2 = new StringBuilder(), s3 = new StringBuilder(), s4 = new StringBuilder(), s5 = new StringBuilder(),
        s6 = new StringBuilder();
    final Map<Integer, Integer> outU = new HashMap<>();
    for (E e : u)
      outU.merge(e.s(), 1, Integer::sum);
    for (int id : vids.keySet()) {
      s2.append("(").append(outK.getOrDefault(id, 0)).append(",").append(id).append(")");
      s3.append("(").append(inK.getOrDefault(id, 0)).append(",").append(id).append(")");
      s4.append("(").append(outK.getOrDefault(id, 0) + inK.getOrDefault(id, 0)).append(",").append(id).append(")");
      s5.append("(").append(outU.getOrDefault(id, 0)).append(",").append(id).append(")");
      s6.append("(0,").append(id).append(")");
    }
    o.put("S02 out K degree list", s2.toString());
    o.put("S03 in K degree list", s3.toString());
    o.put("S04 both K degree list", s4.toString());
    o.put("S05 out U degree list", s5.toString());
    o.put("S06 in U degree list", s6.toString());
    o.put("S08 out K out K count", c(k.stream().mapToLong(e1 -> k.stream().filter(e2 -> e2.s() == e1.d()).count()).sum()));
    o.put("J01 API countEdges OUT K", String.valueOf(k.size()));
    o.put("J02 API getVertices IN U total", "0");
    return o;
  }

  static long twoHop(List<E> es) {
    long t = 0;
    for (E e1 : es)
      for (E e2 : es)
        if (e1 != e2 && e1.d() == e2.s())
          t++;
    return t;
  }

  static void trails(List<E> es, int at, int depth, int max, Set<E> used, Set<Integer> reach) {
    if (depth > max)
      return;
    for (E e : es)
      if (e.s() == at && !used.contains(e)) {
        reach.add(e.d());
        used.add(e);
        trails(es, e.d(), depth + 1, max, used, reach);
        used.remove(e);
      }
  }

  static int bfs(List<E> es, int s, int d) {
    if (!vids.containsKey(s) || !vids.containsKey(d))
      return -1;
    final Map<Integer, Integer> dist = new HashMap<>();
    final ArrayDeque<Integer> qq = new ArrayDeque<>();
    dist.put(s, 0);
    qq.add(s);
    while (!qq.isEmpty()) {
      final int x = qq.poll();
      for (E e : es)
        if (e.s() == x && !dist.containsKey(e.d())) {
          dist.put(e.d(), dist.get(x) + 1);
          if (e.d() == d)
            return dist.get(e.d());
          qq.add(e.d());
        }
    }
    return -1;
  }

  static String c(long v) {
    return "(" + v + ")";
  }

  static String pairsStr(Map<Integer, Integer> m) {
    final StringBuilder sb = new StringBuilder();
    for (var e : m.entrySet())
      sb.append("(").append(e.getValue()).append(",").append(e.getKey()).append(")");
    return sb.toString();
  }
}
