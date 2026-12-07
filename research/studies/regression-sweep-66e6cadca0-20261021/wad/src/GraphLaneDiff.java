// REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-graph-20261008 or validity-docs-ts-20261008)
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

/**
 * GraphLaneDiff: the lane's own graph statements (graph_common.OLTP_READS, OLTP_WRITE, OLTP_UPDATE, OLTP_DELETE, EDGE_SCAN, person_scan, OLAP_QUERIES), bound with $id and $new_id exactly as the lane binds them, on
 * small random social graphs that the published data never contains: reciprocal pairs, parallel edges, self loops, a hub, missing (null) age, city, name and since, and sparse ids. Every answer is checked against a Java
 * oracle that walks the edge list with Cypher's relationship isomorphism (a self loop counts once in an undirected match, a parallel edge is a different relationship). Situations, in this order:
 * no view; the lane's view (Person and KNOWS, UPDATE MODE OFF) from 1 thread and from 4 threads; the CRUD writes with the persons and edges read back; the same reads after the writes (the view is stale), after REBUILD,
 * and after close and reopen without waiting for the restore.
 *
 *   java GraphLaneDiff <empty directory> <seeds> <threads>
 *
 * Output: MISMATCH lines (situation, query, start id, engine answer, oracle answer), SUMMARY lines (checked and mismatched per situation and query), DIST lines (distinct answers per query on seed 1).
 */
public class GraphLaneDiff {
  static final String POINT = "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age";
  static final String HOP1 = "MATCH (p:Person)-[:KNOWS]-(f:Person) WHERE p.id = $id RETURN count(f) AS n, avg(f.age) AS a";
  static final String HOP2 = "MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(fof:Person) WHERE p.id = $id RETURN count(DISTINCT fof) AS n";
  static final String HOP3F = "MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(x:Person) WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n";
  static final String HOP3V = "MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(x:Person) WHERE p.id = $id RETURN count(DISTINCT x) AS n";
  static final String WRITE = "MATCH (p:Person) WHERE p.id = $id CREATE (q:Person {id: $new_id, name: $name, age: 33, city: 'city_0'}) CREATE (p)-[:KNOWS {since: 2026}]->(q)";
  static final String DELETE = "MATCH (q:Person) WHERE q.id = $new_id DETACH DELETE q";
  static final String UPDATE = "MATCH (q:Person) WHERE q.id = $new_id SET q.age = 44";
  static final String PERSON_SCAN = "MATCH (q:Person) WHERE q.id >= $f RETURN q.id AS id, q.name AS name, q.age AS age, q.city AS city";
  static final String EDGE_SCAN = "MATCH (a:Person)-[:KNOWS]->(q:Person) WHERE q.id >= $f RETURN a.id AS src, q.id AS dst";
  static final String TOP_DEGREE = "MATCH (p:Person)-[:KNOWS]-(:Person) RETURN p.id AS id, count(*) AS d ORDER BY d DESC, id ASC LIMIT 10";
  static final String SAME_CITY = "MATCH (a:Person)-[:KNOWS]-(b:Person) WHERE a.city = b.city AND a.id < b.id RETURN a.city AS c, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10";
  static final String FRIEND_AGE = "MATCH (p:Person)-[:KNOWS]-(f:Person) RETURN p.city AS c, avg(f.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10";
  static final String FRIEND_AGE_ALL = "MATCH (p:Person)-[:KNOWS]-(f:Person) RETURN p.city AS c, avg(f.age) AS a, count(*) AS n";
  static final String DEGREE_DIST = "MATCH (p:Person)-[:KNOWS]-(f:Person) WITH p, count(f) AS d RETURN d AS deg, count(*) AS n ORDER BY deg";
  static final String TRIANGLES = "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n";

  static final class P {
    long id;
    String name, city;
    Integer age;
  }

  static final class E {
    long u, v;
    Integer since;
  }

  static final class Model {
    final Map<Long, P> persons = new TreeMap<>();
    final List<E> edges = new ArrayList<>();

    /** incident entries of a person: {edge index, other end} (a self loop once) */
    List<long[]> incident(final long pid) {
      final List<long[]> out = new ArrayList<>();
      for (int i = 0; i < edges.size(); i++) {
        final E e = edges.get(i);
        if (e.u == e.v) {
          if (e.u == pid)
            out.add(new long[] { i, pid });
        } else if (e.u == pid)
          out.add(new long[] { i, e.v });
        else if (e.v == pid)
          out.add(new long[] { i, e.u });
      }
      return out;
    }

    Set<Long> walk(final long start, final int k) {
      final Set<Long> ends = new HashSet<>();
      walkRec(start, k, new ArrayList<>(), ends);
      return ends;
    }

    void walkRec(final long at, final int left, final List<Integer> used, final Set<Long> ends) {
      if (left == 0) {
        ends.add(at);
        return;
      }
      for (final long[] en : incident(at)) {
        if (used.contains((int) en[0]))
          continue;
        used.add((int) en[0]);
        walkRec(en[1], left - 1, used, ends);
        used.remove(used.size() - 1);
      }
    }
  }

  static String norm(final Object o) {
    if (o == null)
      return "null";
    if (o instanceof Number n)
      return String.format(Locale.ROOT, "%.6g", n.doubleValue());
    return String.valueOf(o);
  }

  static String row(final Object... vs) {
    final StringBuilder sb = new StringBuilder();
    for (final Object v : vs)
      sb.append(norm(v)).append('|');
    return sb.toString();
  }

  static String avgOf(final List<Integer> ages) {
    if (ages.isEmpty())
      return "null";
    double s = 0;
    for (final int a : ages)
      s += a;
    return norm(s / ages.size());
  }

  // ---- the oracle per query (strings: rows joined with ';')
  static String oraclePoint(final Model m, final long id) {
    final P p = m.persons.get(id);
    return p == null ? "" : row(p.name, p.age);
  }

  static String oracleHop1(final Model m, final long id) {
    if (!m.persons.containsKey(id))
      return "";
    final List<long[]> inc = m.incident(id);
    if (inc.isEmpty())
      return "";    // MATCH finds nothing, so the aggregation over no rows still returns one row: count 0, avg null
    final List<Integer> ages = new ArrayList<>();
    for (final long[] e : inc)
      if (m.persons.get(e[1]).age != null)
        ages.add(m.persons.get(e[1]).age);
    return row(inc.size(), null).replace("null|", "") + avgOf(ages) + "|";
  }

  static String oracleHop1Row(final Model m, final long id) {
    // a start that exists or not: the aggregation always returns exactly one row (count(f) = 0, avg = null)
    final List<long[]> inc = m.persons.containsKey(id) ? m.incident(id) : new ArrayList<>();
    final List<Integer> ages = new ArrayList<>();
    for (final long[] e : inc)
      if (m.persons.get(e[1]).age != null)
        ages.add(m.persons.get(e[1]).age);
    return norm(inc.size()) + "|" + avgOf(ages) + "|";
  }

  static String oracleDistinct(final Model m, final long id, final int k, final boolean ageFilter) {
    long n = 0;
    if (m.persons.containsKey(id))
      for (final long x : m.walk(id, k))
        if (!ageFilter || (m.persons.get(x).age != null && m.persons.get(x).age > 41))
          n++;
    return norm(n) + "|";
  }

  static List<String> oracleTop(final Model m) {
    final Map<Long, Long> d = new TreeMap<>();
    for (final P p : m.persons.values()) {
      final int c = m.incident(p.id).size();
      if (c > 0)
        d.put(p.id, (long) c);
    }
    final List<Map.Entry<Long, Long>> es = new ArrayList<>(d.entrySet());
    es.sort((x, y) -> y.getValue() != x.getValue().longValue() ? Long.compare(y.getValue(), x.getValue()) : Long.compare(x.getKey(), y.getKey()));
    final List<String> out = new ArrayList<>();
    for (int i = 0; i < Math.min(10, es.size()); i++)
      out.add(row(es.get(i).getKey(), es.get(i).getValue()));
    return out;
  }

  /** the undirected matches as (p, f) pairs: both ends of a normal edge, one of a self loop */
  static List<long[]> matches(final Model m) {
    final List<long[]> out = new ArrayList<>();
    for (final E e : m.edges) {
      out.add(new long[] { e.u, e.v });
      if (e.u != e.v)
        out.add(new long[] { e.v, e.u });
    }
    return out;
  }

  static List<String> oracleSameCity(final Model m) {
    final Map<String, Long> g = new TreeMap<>();
    for (final long[] pf : matches(m)) {
      final P a = m.persons.get(pf[0]), b = m.persons.get(pf[1]);
      if (a.city != null && a.city.equals(b.city) && a.id < b.id)
        g.merge(a.city, 1L, Long::sum);
    }
    final List<Map.Entry<String, Long>> es = new ArrayList<>(g.entrySet());
    es.sort((x, y) -> !y.getValue().equals(x.getValue()) ? Long.compare(y.getValue(), x.getValue()) : x.getKey().compareTo(y.getKey()));
    final List<String> out = new ArrayList<>();
    for (int i = 0; i < Math.min(10, es.size()); i++)
      out.add(row(es.get(i).getKey(), es.get(i).getValue()));
    return out;
  }

  /** group rows (city -> n, ages) of friend_age_by_city, unsorted */
  static Map<String, String> oracleFriendAge(final Model m) {
    final Map<String, long[]> g = new HashMap<>();
    final Map<String, List<Integer>> ages = new HashMap<>();
    for (final long[] pf : matches(m)) {
      final P p = m.persons.get(pf[0]), f = m.persons.get(pf[1]);
      final String c = p.city == null ? "<null>" : p.city;
      g.computeIfAbsent(c, k -> new long[1])[0]++;
      ages.computeIfAbsent(c, k -> new ArrayList<>());
      if (f.age != null)
        ages.get(c).add(f.age);
    }
    final Map<String, String> out = new TreeMap<>();
    for (final Map.Entry<String, long[]> e : g.entrySet())
      out.put(e.getKey(), avgOf(ages.get(e.getKey())) + "|" + norm(e.getValue()[0]) + "|");
    return out;
  }

  static List<String> oracleDegreeDist(final Model m) {
    final Map<Long, Long> deg = new HashMap<>();
    for (final long[] pf : matches(m))
      deg.merge(pf[0], 1L, Long::sum);
    final Map<Long, Long> hist = new TreeMap<>();
    for (final long d : deg.values())
      hist.merge(d, 1L, Long::sum);
    final List<String> out = new ArrayList<>();
    for (final Map.Entry<Long, Long> e : hist.entrySet())
      out.add(row(e.getKey(), e.getValue()));
    return out;
  }

  static long oracleTriangles(final Model m) {
    final Map<String, Long> mult = new HashMap<>();
    final Set<Long> ids = new java.util.TreeSet<>(m.persons.keySet());
    for (final E e : m.edges)
      mult.merge(Math.min(e.u, e.v) + ":" + Math.max(e.u, e.v), 1L, Long::sum);
    final List<Long> l = new ArrayList<>(ids);
    long total = 0;
    for (int i = 0; i < l.size(); i++)
      for (int j = i + 1; j < l.size(); j++) {
        final Long ab = mult.get(l.get(i) + ":" + l.get(j));
        if (ab == null)
          continue;
        for (int k = j + 1; k < l.size(); k++) {
          final Long bc = mult.get(l.get(j) + ":" + l.get(k)), ca = mult.get(l.get(i) + ":" + l.get(k));
          if (bc != null && ca != null)
            total += ab * bc * ca;
        }
      }
    return total;
  }

  // ---- the engine
  static List<String> rows(final Database db, final String text, final Map<String, Object> params, final String... cols) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = params == null ? db.query("opencypher", text) : db.query("opencypher", text, params)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final Object[] vs = new Object[cols.length];
        for (int i = 0; i < cols.length; i++)
          vs[i] = r.getProperty(cols[i]);
        out.add(row(vs));
      }
    } catch (final Exception e) {
      out.add("EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' '));
    }
    return out;
  }

  static final TreeMap<String, int[]> SUMMARY = new TreeMap<>();
  static int printed = 0;

  static void check(final String sit, final String q, final Object key, final Object got, final Object want) {
    synchronized (SUMMARY) {
      final int[] s = SUMMARY.computeIfAbsent(sit + " | " + q, k -> new int[2]);
      s[0]++;
      if (!String.valueOf(got).equals(String.valueOf(want))) {
        s[1]++;
        if (printed++ < 400)
          System.out.println("MISMATCH " + sit + " | " + q + " | " + key + " | engine " + got + " | oracle " + want);
      }
    }
  }

  static void readsOne(final Database db, final Model m, final String sit, final long id) {
    final Map<String, Object> prm = new HashMap<>();
    prm.put("id", id);
    check(sit, "point", id, String.join(";", rows(db, POINT, prm, "name", "age")), oraclePoint(m, id));
    check(sit, "hop1", id, String.join(";", rows(db, HOP1, prm, "n", "a")), oracleHop1Row(m, id));
    check(sit, "hop2", id, String.join(";", rows(db, HOP2, prm, "n")), oracleDistinct(m, id, 2, false));
    check(sit, "hop3f", id, String.join(";", rows(db, HOP3F, prm, "n")), oracleDistinct(m, id, 3, true));
    check(sit, "hop3visited", id, String.join(";", rows(db, HOP3V, prm, "n")), oracleDistinct(m, id, 3, false));
  }

  static void reads(final Database db, final Model m, final String sit, final int threads) throws Exception {
    final List<Long> ids = new ArrayList<>(m.persons.keySet());
    ids.add(-1L);      // absent
    ids.add(999999L);
    if (threads <= 1) {
      for (final long id : ids)
        readsOne(db, m, sit, id);
      return;
    }
    final ExecutorService pool = Executors.newFixedThreadPool(threads);
    final List<Future<?>> fs = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final int tt = t;
      fs.add(pool.submit(() -> {
        final List<Long> mine = new ArrayList<>(ids);
        Collections.shuffle(mine, new Random(tt));
        for (final long id : mine)
          readsOne(db, m, sit, id);
      }));
    }
    for (final Future<?> f : fs)
      f.get();
    pool.shutdown();
    pool.awaitTermination(1, TimeUnit.MINUTES);
  }

  static void olap(final Database db, final Model m, final String sit) {
    check(sit, "top_degree", "", String.join(";", rows(db, TOP_DEGREE, null, "id", "d")), String.join(";", oracleTop(m)));
    check(sit, "same_city_edges", "", String.join(";", rows(db, SAME_CITY, null, "c", "n")), String.join(";", oracleSameCity(m)));
    // friend_age_by_city: the full group set (sorted by city), then the lane's ordered LIMIT 10 against the oracle's order (n desc, city asc, a null city last)
    final Map<String, String> fa = oracleFriendAge(m);
    final Map<String, String> got = new TreeMap<>();
    for (final String r : rows(db, FRIEND_AGE_ALL, null, "c", "a", "n")) {
      final int i = r.indexOf('|');
      got.put(r.substring(0, i).equals("null") ? "<null>" : r.substring(0, i), r.substring(i + 1));
    }
    check(sit, "friend_age_by_city (all groups)", "", got, fa);
    final List<Map.Entry<String, String>> ordered = new ArrayList<>(fa.entrySet());
    ordered.sort((x, y) -> {
      final long nx = Long.parseLong(x.getValue().split("\\|")[1].replaceAll("\\..*", "")), ny = Long.parseLong(y.getValue().split("\\|")[1].replaceAll("\\..*", ""));
      if (nx != ny)
        return Long.compare(ny, nx);
      if (x.getKey().equals("<null>"))
        return 1;
      if (y.getKey().equals("<null>"))
        return -1;
      return x.getKey().compareTo(y.getKey());
    });
    final List<String> want = new ArrayList<>();
    for (int i = 0; i < Math.min(10, ordered.size()); i++)
      want.add((ordered.get(i).getKey().equals("<null>") ? "null" : ordered.get(i).getKey()) + "|" + ordered.get(i).getValue());
    check(sit, "friend_age_by_city (limit 10, ordered)", "", String.join(";", rows(db, FRIEND_AGE, null, "c", "a", "n")), String.join(";", want));
    check(sit, "degree_dist", "", String.join(";", rows(db, DEGREE_DIST, null, "deg", "n")), String.join(";", oracleDegreeDist(m)));
    check(sit, "triangles", "", String.join(";", rows(db, TRIANGLES, null, "n")), norm(oracleTriangles(m)) + "|");
  }

  static void stateChecks(final Database db, final Model m, final String sit, final long from) {
    final Map<String, Object> prm = new HashMap<>();
    prm.put("f", from);
    final List<String> want = new ArrayList<>();
    for (final P p : m.persons.values())
      if (p.id >= from)
        want.add(row(p.id, p.name, p.age, p.city));
    final List<String> got = rows(db, PERSON_SCAN, prm, "id", "name", "age", "city");
    Collections.sort(got);
    Collections.sort(want);
    check(sit, "person_scan", from, String.join(";", got), String.join(";", want));
    final List<String> wantE = new ArrayList<>();
    for (final E e : m.edges)
      if (e.v >= from)
        wantE.add(row(e.u, e.v));
    final List<String> gotE = rows(db, EDGE_SCAN, prm, "src", "dst");
    Collections.sort(gotE);
    Collections.sort(wantE);
    check(sit, "edge_scan", from, String.join(";", gotE), String.join(";", wantE));
  }

  static void write(final Database db, final String text, final Map<String, Object> prm) {
    db.begin();
    db.command("opencypher", text, prm).close();
    db.commit();
  }

  static void createView(final Database db, final String body) throws Exception {
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav " + body);
    for (int i = 0; i < 6000; i++) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gav")) {
        if (rs.hasNext() && "READY".equals(rs.next().getProperty("status")))
          return;
      }
      Thread.sleep(20);
    }
    throw new IllegalStateException("view not ready");
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final int seeds = Integer.parseInt(args[1]), threads = Integer.parseInt(args[2]);
    final String mode = System.getProperty("mode", "all");   // simple | recip | multi | loops | all
    final String viewBody = System.getProperty("view", "VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id, name, age, city) EDGE PROPERTIES (since) UPDATE MODE OFF");
    System.out.println("seeds " + seeds + " threads " + threads + " mode " + mode + " view " + viewBody);
    final Map<String, java.util.Set<String>> dist = new TreeMap<>();
    for (int seed = 1 + Integer.getInteger("seed0", 0); seed <= seeds + Integer.getInteger("seed0", 0); seed++) {
      final Random r = new Random(seed * 7919L);
      final String sm = mode.equals("all") ? new String[] { "simple", "recip", "multi", "loops" }[seed % 4] : mode;
      final Model m = new Model();
      final int n = 24 + r.nextInt(30);
      final List<Long> ids = new ArrayList<>();
      while (ids.size() < n) {
        final long id = r.nextInt(3000);
        if (!ids.contains(id))
          ids.add(id);
      }
      for (final long id : ids) {
        final P p = new P();
        p.id = id;
        p.name = r.nextInt(20) == 0 ? null : "person_" + id;
        p.age = r.nextInt(7) == 0 ? null : 18 + r.nextInt(73);
        p.city = r.nextInt(10) == 0 ? null : "city_" + r.nextInt(6);
        m.persons.put(id, p);
      }
      final Set<String> seen = new HashSet<>();
      final long hub = ids.get(0);
      final int target = 3 * n;
      while (m.edges.size() < target) {
        final long a = r.nextInt(5) == 0 ? hub : ids.get(r.nextInt(n)), b = ids.get(r.nextInt(n));
        if (a == b)
          continue;
        final boolean recipSeen = seen.contains(b + ">" + a);
        if (seen.contains(a + ">" + b) || (!sm.equals("simple") ? false : recipSeen))
          continue;
        seen.add(a + ">" + b);
        final E e = new E();
        e.u = a;
        e.v = b;
        e.since = r.nextInt(8) == 0 ? null : 1990 + r.nextInt(37);
        m.edges.add(e);
      }
      if (sm.equals("multi") || sm.equals("loops") || sm.equals("all"))
        for (int k = 0; k < 6; k++) {      // parallel edges: a copy of an existing edge, in both directions
          final E o = m.edges.get(r.nextInt(m.edges.size()));
          final E e = new E();
          e.u = r.nextBoolean() ? o.u : o.v;
          e.v = e.u == o.u ? o.v : o.u;
          e.since = 2000 + k;
          m.edges.add(e);
        }
      if (sm.equals("loops"))
        for (int k = 0; k < 3; k++) {
          final E e = new E();
          e.u = e.v = ids.get(r.nextInt(n));
          e.since = 2010 + k;
          m.edges.add(e);
        }

      final DatabaseFactory f = new DatabaseFactory(args[0] + "/s" + seed);
      if (f.exists())
        f.open().drop();
      Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE Person");
      db.command("sql", "CREATE PROPERTY Person.id LONG");
      db.command("sql", "CREATE PROPERTY Person.name STRING");
      db.command("sql", "CREATE PROPERTY Person.age INTEGER");
      db.command("sql", "CREATE PROPERTY Person.city STRING");
      db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE KNOWS");
      db.command("sql", "CREATE PROPERTY KNOWS.since INTEGER");
      final Map<Long, com.arcadedb.database.RID> rid = new HashMap<>();
      final Database dbb = db;
      dbb.transaction(() -> {
        for (final P p : m.persons.values()) {
          final MutableVertex v = dbb.newVertex("Person").set("id", p.id);
          if (p.name != null)
            v.set("name", p.name);
          if (p.age != null)
            v.set("age", p.age);
          if (p.city != null)
            v.set("city", p.city);
          v.save();
          rid.put(p.id, v.getIdentity());
        }
        for (final E e : m.edges) {
          final com.arcadedb.graph.MutableEdge ed = rid.get(e.u).asVertex().newEdge("KNOWS", rid.get(e.v));
          if (e.since != null)
            ed.set("since", e.since);
          ed.save();
        }
      });
      final String tag = "s" + seed + "/" + sm;
      reads(db, m, tag + " no-view", 1);
      olap(db, m, tag + " no-view");
      if (seed == 1)
        for (final long id : ids.subList(0, 8)) {
          final Map<String, Object> prm = new HashMap<>();
          prm.put("id", id);
          dist.computeIfAbsent("hop1", k -> new java.util.TreeSet<>()).add(String.join(";", rows(db, HOP1, prm, "n", "a")));
          dist.computeIfAbsent("hop2", k -> new java.util.TreeSet<>()).add(String.join(";", rows(db, HOP2, prm, "n")));
          dist.computeIfAbsent("hop3f", k -> new java.util.TreeSet<>()).add(String.join(";", rows(db, HOP3F, prm, "n")));
        }
      createView(db, viewBody);
      reads(db, m, tag + " view", 1);
      reads(db, m, tag + " view-" + threads + "-threads", threads);
      olap(db, m, tag + " view");
      // the writes of the lane: create a person linked to an existing one, update, delete; state read back after each
      final long base = 1_000_000;
      final List<Long> writeIds = new ArrayList<>();
      for (int k = 0; k < 6; k++) {
        final long pid = ids.get(r.nextInt(n)), nid = base + k;
        final Map<String, Object> prm = new HashMap<>();
        prm.put("id", pid);
        prm.put("new_id", nid);
        prm.put("name", "w" + nid);
        write(db, WRITE, prm);
        final P q = new P();
        q.id = nid;
        q.name = "w" + nid;
        q.age = 33;
        q.city = "city_0";
        m.persons.put(nid, q);
        final E e = new E();
        e.u = pid;
        e.v = nid;
        e.since = 2026;
        m.edges.add(e);
        writeIds.add(nid);
      }
      // a write whose anchor is absent is a no-op
      {
        final Map<String, Object> prm = new HashMap<>();
        prm.put("id", -5L);
        prm.put("new_id", base + 100);
        prm.put("name", "wx");
        write(db, WRITE, prm);
      }
      stateChecks(db, m, tag + " after-insert", base);
      reads(db, m, tag + " after-insert (stale view)", 1);
      olap(db, m, tag + " after-insert (stale view)");
      for (final long nid : writeIds.subList(0, 3)) {
        final Map<String, Object> prm = new HashMap<>();
        prm.put("new_id", nid);
        write(db, UPDATE, prm);
        m.persons.get(nid).age = 44;
      }
      stateChecks(db, m, tag + " after-update", base);
      for (final long nid : writeIds.subList(2, 5)) {
        final Map<String, Object> prm = new HashMap<>();
        prm.put("new_id", nid);
        write(db, DELETE, prm);
        m.persons.remove(nid);
        m.edges.removeIf(e -> e.u == nid || e.v == nid);
      }
      stateChecks(db, m, tag + " after-delete", base);
      reads(db, m, tag + " after-delete (stale view)", 1);
      db.command("sql", "REBUILD GRAPH ANALYTICAL VIEW gav");
      for (int i = 0; i < 6000; i++) {
        try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gav")) {
          if (rs.hasNext() && "READY".equals(rs.next().getProperty("status")))
            break;
        }
        Thread.sleep(20);
      }
      reads(db, m, tag + " after-rebuild", 1);
      olap(db, m, tag + " after-rebuild");
      db.close();
      db = f.open();
      reads(db, m, tag + " reopen-no-wait", 1);
      olap(db, m, tag + " reopen-no-wait");
      db.close();
    }
    System.out.println("---- SUMMARY (checked, mismatched) per situation class and query");
    final TreeMap<String, int[]> agg = new TreeMap<>();
    for (final Map.Entry<String, int[]> e : SUMMARY.entrySet()) {
      final String sit = e.getKey().replaceFirst("^s[0-9]+/[a-z]+ ", "");
      final int[] a = agg.computeIfAbsent(sit, k -> new int[2]);
      a[0] += e.getValue()[0];
      a[1] += e.getValue()[1];
    }
    for (final Map.Entry<String, int[]> e : agg.entrySet())
      System.out.println("SUMMARY " + e.getKey() + " | checked " + e.getValue()[0] + " | mismatched " + e.getValue()[1]);
    for (final Map.Entry<String, java.util.Set<String>> e : dist.entrySet())
      System.out.println("DIST " + e.getKey() + " | distinct answers over 8 starts of seed 1: " + e.getValue().size() + " " + e.getValue());
    System.out.println("DONE");
    System.exit(0);
  }
}
