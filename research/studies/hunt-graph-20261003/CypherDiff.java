import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.function.Supplier;

/**
 * Graph questions asked in Cypher, SQL, and the Java API, each held against a brute-force oracle over the adjacency
 * this program built (no Graph Analytical View). Cypher's oracle follows Cypher's semantics: relationship
 * isomorphism within a pattern, NULLs skipped by aggregates, NULLs last in ascending and first in descending order.
 *
 *   java CypherDiff <dbDir> N M seed
 */
public class CypherDiff {
  record E(int s, int d, Integer w, RID rid) {}

  static Database db;
  static final Map<Integer, RID> vids = new TreeMap<>();
  static final Map<Integer, Integer> ages = new HashMap<>();
  static final List<E> k = new ArrayList<>();
  static int x0;

  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), m = Integer.parseInt(a[2]);
    final long seed = Long.parseLong(a[3]);
    final Random rnd = new Random(seed);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + " | N=" + n + " M=" + m + " seed=" + seed);
    db = new DatabaseFactory(a[0]).create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE PROPERTY P.id INTEGER");
    db.command("sql", "CREATE PROPERTY P.age INTEGER");
    db.command("sql", "CREATE INDEX ON P (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE K");
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        final MutableVertex v = db.newVertex("P").set("id", i);
        if (rnd.nextInt(5) != 0) {
          final int age = 20 + rnd.nextInt(15);   // narrow range: many ties
          v.set("age", age);
          ages.put(i, age);
        }
        v.save();
        vids.put(i, v.getIdentity());
      }
      for (int i = 0; i < m; i++) {
        final int s = rnd.nextInt(n), d = rnd.nextInt(10) == 0 ? s : rnd.nextInt(n);   // ~10% self-loops
        addEdge(s, d, rnd.nextInt(4) == 0 ? null : rnd.nextInt(5));
        if (rnd.nextInt(15) == 0)
          addEdge(s, d, null);   // parallel edge
      }
    });
    x0 = k.get(0).s();
    final LinkedHashMap<String, String[]> q = new LinkedHashMap<>();   // name -> {cypher answer, sql answer, oracle}
    final Map<String, String> oracle = oracle();
    final Map<String, Supplier<String>> cy = new LinkedHashMap<>(), sq = new LinkedHashMap<>();
    cypher(cy);
    sql(sq);
    int diffs = 0;
    final Set<String> keys = new LinkedHashSet<>(cy.keySet());
    keys.addAll(sq.keySet());
    for (String key : keys) {
      final String c = cy.containsKey(key) ? safe(cy.get(key)) : null, s = sq.containsKey(key) ? safe(sq.get(key)) : null;
      final String o = oracle.get(key);
      final String o2 = oracle.get(key + " (homomorphic)");
      final boolean bad = (o != null && c != null && !o.equals(c)) || (o != null && s != null && !o.equals(s) && !(o2 != null && o2.equals(s)))
          || (c != null && s != null && o == null && !c.equals(s));
      if (bad)
        diffs++;
      System.out.println("RESULT " + (bad ? "DIFF " : "") + key + (c != null ? " | cypher=" + sh(c) : "") + (s != null ? " | sql=" + sh(s) : "")
          + (o != null ? " | oracle=" + sh(o) : "") + (o2 != null ? " | oracle-homo=" + sh(o2) : ""));
    }
    System.out.println("RESULT " + keys.size() + " questions, " + diffs + " with a difference");
    db.close();
  }

  static void addEdge(int s, int d, Integer w) {
    final MutableVertex from = db.lookupByRID(vids.get(s), true).asVertex().modify();
    final MutableEdge e = w == null ? from.newEdge("K", vids.get(d)) : from.newEdge("K", vids.get(d), "w", w);
    k.add(new E(s, d, w, e.getIdentity()));
  }

  static void cypher(Map<String, Supplier<String>> q) {
    cy(q, "Q01 trails *0..3 from x0", "MATCH (a:P {id: " + x0 + "})-[:K*0..3]->(b:P) RETURN count(*) AS c");
    cy(q, "Q02 trails *2..2 from x0", "MATCH (a:P {id: " + x0 + "})-[:K*2..2]->(b:P) RETURN count(*) AS c");
    cy(q, "Q03 optional per vertex", "MATCH (a:P) OPTIONAL MATCH (a)-[:K]->(b:P) WHERE b.age > 27 RETURN a.id AS id, count(b) AS c ORDER BY id");
    cy(q, "Q04 aggregates over null ages",
        "MATCH (a:P)-[:K]->(b:P) RETURN count(b.age) AS n, sum(b.age) AS s, min(b.age) AS lo, max(b.age) AS hi, count(*) AS rows");
    cy(q, "Q05 distinct ages asc (nulls last)", "MATCH (a:P)-[:K]->(b:P) RETURN DISTINCT b.age AS age ORDER BY age");
    cy(q, "Q06 distinct ages desc (nulls first)", "MATCH (a:P)-[:K]->(b:P) RETURN DISTINCT b.age AS age ORDER BY age DESC");
    cy(q, "Q07 order by ties skip limit", "MATCH (a:P)-[:K]->(b:P) RETURN a.id AS x, b.id AS y ORDER BY a.age, a.id, b.id SKIP 5 LIMIT 12");
    cy(q, "Q08 2-cycles distinct rels", "MATCH (a:P)-[r1:K]->(b:P)-[r2:K]->(c:P) WHERE a = c RETURN count(*) AS c");
    cy(q, "Q09 self-loops", "MATCH (a:P)-[:K]->(a) RETURN count(*) AS c");
    cy(q, "Q10 vertices out-degree > 2", "MATCH (a:P)-[:K]->(b:P) WITH a, count(*) AS d WHERE d > 2 RETURN count(*) AS c");
    cy(q, "Q11 collect distinct from x0", "MATCH (a:P {id: " + x0 + "})-[:K]->(b:P) RETURN size(collect(DISTINCT b.id)) AS c");
    cy(q, "Q12 edge weight aggregates", "MATCH ()-[r:K]->() RETURN count(r.w) AS n, sum(r.w) AS s, count(*) AS rows");
    cy(q, "Q13 null weight edges", "MATCH ()-[r:K]->() WHERE r.w IS NULL RETURN count(*) AS c");
    cy(q, "Q14 2-hop count", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS c");
    cy(q, "Q15 2-hop distinct pairs", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(DISTINCT [a.id, c.id]) AS c");
    cy(q, "Q16 optional 2-hop per vertex", "MATCH (a:P) OPTIONAL MATCH (a)-[:K]->()-[:K]->(c:P) RETURN a.id AS id, count(DISTINCT c) AS c ORDER BY id");
    cy(q, "Q17 group by age with nulls", "MATCH (a:P)-[:K]->(b:P) RETURN a.age AS age, count(*) AS c ORDER BY age");
    cy(q, "Q18 avg age (2 decimals)", "MATCH (a:P)-[:K]->(b:P) RETURN round(avg(b.age) * 100) / 100 AS c");
    cy(q, "Q19 trails *1..3 from x0 distinct end", "MATCH (a:P {id: " + x0 + "})-[:K*1..3]->(b:P) RETURN count(DISTINCT b) AS c");
    cy(q, "Q20 skip beyond end", "MATCH (a:P)-[:K]->(b:P) RETURN a.id AS x ORDER BY x SKIP 100000 LIMIT 3");
    cy(q, "Q21 limit 0", "MATCH (a:P)-[:K]->(b:P) RETURN a.id AS x LIMIT 0");
    cy(q, "Q22 where on path rels", "MATCH (a:P)-[r1:K]->(b:P)-[r2:K]->(c:P) WHERE r1.w = r2.w RETURN count(*) AS c");
  }

  static void sql(Map<String, Supplier<String>> q) {
    sq(q, "Q04 aggregates over null ages", "SELECT count(age) AS n, sum(age) AS s, min(age) AS lo, max(age) AS hi, count(*) AS rows "
        + "FROM (SELECT expand(out('K')) FROM P)");
    sq(q, "Q09 self-loops", "SELECT count(*) AS c FROM K WHERE @out = @in");
    sq(q, "Q12 edge weight aggregates", "SELECT count(w) AS n, sum(w) AS s, count(*) AS rows FROM K");
    sq(q, "Q13 null weight edges", "SELECT count(*) AS c FROM K WHERE w IS NULL");
    sq(q, "Q14 2-hop count", "MATCH {type: P, as: a}-K->{as: b}-K->{as: c} RETURN count(*) AS c");
    sq(q, "Q23 1-hop count", "MATCH {type: P, as: a}-K->{as: b} RETURN count(*) AS c");
    sq(q, "Q24 out.out count", "SELECT count(*) AS c FROM (SELECT expand(out('K').out('K')) FROM P)");
    sq(q, "Q25 per-vertex out degree", "SELECT id, out('K').size() AS d FROM P ORDER BY id");
    sq(q, "Q26 per-vertex in degree", "SELECT id, in('K').size() AS d FROM P ORDER BY id");
    sq(q, "Q27 count null ages", "SELECT count(*) AS c FROM P WHERE age IS NULL");
    sq(q, "Q28 distinct ages", "SELECT count(*) AS c FROM (SELECT DISTINCT age FROM P)");
    sq(q, "Q29 group by age count", "SELECT age, count(*) AS c FROM P GROUP BY age ORDER BY age");
    q.put("Q30 API out-degree sum", () -> {
      long t = 0;
      for (RID r : vids.values())
        t += db.lookupByRID(r, true).asVertex().countEdges(Vertex.DIRECTION.OUT, "K");
      return "(" + t + ")";
    });
    q.put("Q31 API getVertices OUT sum", () -> {
      long t = 0;
      for (RID r : vids.values())
        for (Vertex ignored : db.lookupByRID(r, true).asVertex().getVertices(Vertex.DIRECTION.OUT, "K"))
          t++;
      return "(" + t + ")";
    });
  }

  static void cy(Map<String, Supplier<String>> q, String name, String c) {
    q.put(name, () -> rows(db.query("opencypher", c)));
  }

  static void sq(Map<String, Supplier<String>> q, String name, String s) {
    q.put(name, () -> rows(db.query("sql", s)));
  }

  // ------------------------------------------------------------------ oracle
  static Map<String, String> oracle() {
    final Map<String, String> o = new HashMap<>();
    o.put("Q01 trails *0..3 from x0", c(1 + trailsCount(x0, 1, 3, new HashSet<>())));
    o.put("Q02 trails *2..2 from x0", c(trailsExact(x0, 2, new HashSet<>())));
    final StringBuilder q3 = new StringBuilder();
    for (int id : vids.keySet()) {
      long cnt = k.stream().filter(e -> e.s() == id && ages.getOrDefault(e.d(), -1) > 27).count();
      q3.append("(").append(cnt).append(",").append(id).append(")");
    }
    o.put("Q03 optional per vertex", q3.toString());
    final List<Integer> tAges = k.stream().map(e -> ages.get(e.d())).filter(Objects::nonNull).toList();
    o.put("Q04 aggregates over null ages", "(" + (tAges.isEmpty() ? "null" : tAges.stream().mapToInt(i -> i).max().getAsInt()) + ","
        + (tAges.isEmpty() ? "null" : tAges.stream().mapToInt(i -> i).min().getAsInt()) + "," + tAges.size() + "," + k.size() + ","
        + tAges.stream().mapToLong(i -> i).sum() + ")");
    final TreeSet<Integer> distinct = new TreeSet<>(tAges);
    final boolean anyNull = k.stream().anyMatch(e -> ages.get(e.d()) == null);
    final StringBuilder asc = new StringBuilder(), desc = new StringBuilder();
    for (int v : distinct)
      asc.append("(").append(v).append(")");
    if (anyNull)
      asc.append("(null)");
    if (anyNull)
      desc.append("(null)");
    for (int v : distinct.descendingSet())
      desc.append("(").append(v).append(")");
    o.put("Q05 distinct ages asc (nulls last)", asc.toString());
    o.put("Q06 distinct ages desc (nulls first)", desc.toString());
    final List<int[]> rows = new ArrayList<>();
    for (E e : k)
      rows.add(new int[] { e.s(), e.d() });
    rows.sort(Comparator.<int[], Integer>comparing(r -> ages.get(r[0]), Comparator.nullsLast(Comparator.naturalOrder()))
        .thenComparingInt(r -> r[0]).thenComparingInt(r -> r[1]));
    final StringBuilder q7 = new StringBuilder();
    for (int i = 5; i < Math.min(rows.size(), 17); i++)
      q7.append("(").append(rows.get(i)[0]).append(",").append(rows.get(i)[1]).append(")");
    o.put("Q07 order by ties skip limit", q7.toString());
    long two = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e1 != e2 && e1.d() == e2.s() && e2.d() == e1.s())
          two++;
    o.put("Q08 2-cycles distinct rels", c(two));
    o.put("Q09 self-loops", c(k.stream().filter(e -> e.s() == e.d()).count()));
    final Map<Integer, Integer> outd = new TreeMap<>(), ind = new TreeMap<>();
    for (E e : k) {
      outd.merge(e.s(), 1, Integer::sum);
      ind.merge(e.d(), 1, Integer::sum);
    }
    o.put("Q10 vertices out-degree > 2", c(outd.values().stream().filter(d -> d > 2).count()));
    o.put("Q11 collect distinct from x0", c(k.stream().filter(e -> e.s() == x0).map(E::d).distinct().count()));
    final List<Integer> ws = k.stream().map(E::w).filter(Objects::nonNull).toList();
    o.put("Q12 edge weight aggregates", "(" + ws.size() + "," + k.size() + "," + ws.stream().mapToLong(i -> i).sum() + ")");
    o.put("Q13 null weight edges", c(k.size() - ws.size()));
    long th = 0, thHomo = 0;
    final Set<String> pairs = new HashSet<>();
    for (E e1 : k)
      for (E e2 : k)
        if (e1.d() == e2.s()) {
          thHomo++;
          if (e1 != e2) {
            th++;
            pairs.add(e1.s() + "," + e2.d());
          }
        }
    o.put("Q14 2-hop count", c(th));
    o.put("Q14 2-hop count (homomorphic)", c(thHomo));
    o.put("Q15 2-hop distinct pairs", c(pairs.size()));
    final StringBuilder q16 = new StringBuilder();
    for (int id : vids.keySet()) {
      final Set<Integer> cs = new HashSet<>();
      for (E e1 : k)
        if (e1.s() == id)
          for (E e2 : k)
            if (e2 != e1 && e2.s() == e1.d())
              cs.add(e2.d());
      q16.append("(").append(cs.size()).append(",").append(id).append(")");
    }
    o.put("Q16 optional 2-hop per vertex", q16.toString());
    final Map<Integer, Integer> byAge = new TreeMap<>(Comparator.nullsLast(Comparator.naturalOrder()));
    for (E e : k)
      byAge.merge(ages.get(e.s()), 1, Integer::sum);
    final StringBuilder q17 = new StringBuilder();
    for (var en : byAge.entrySet())
      q17.append("(").append(en.getKey()).append(",").append(en.getValue()).append(")");
    o.put("Q17 group by age with nulls", q17.toString());
    final Set<Integer> reach = new HashSet<>();
    trailsReach(x0, 1, 3, new HashSet<>(), reach);
    o.put("Q19 trails *1..3 from x0 distinct end", c(reach.size()));
    o.put("Q20 skip beyond end", "[]");
    o.put("Q21 limit 0", "[]");
    long sameW = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e1 != e2 && e1.d() == e2.s() && e1.w() != null && e1.w().equals(e2.w()))
          sameW++;
    o.put("Q22 where on path rels", c(sameW));
    o.put("Q23 1-hop count", c(k.size()));
    long oo = 0;
    for (E e1 : k)
      for (E e2 : k)
        if (e1.d() == e2.s())
          oo++;
    o.put("Q24 out.out count", c(oo));
    final StringBuilder q25 = new StringBuilder(), q26 = new StringBuilder();
    for (int id : vids.keySet()) {
      q25.append("(").append(outd.getOrDefault(id, 0)).append(",").append(id).append(")");
      q26.append("(").append(ind.getOrDefault(id, 0)).append(",").append(id).append(")");
    }
    o.put("Q25 per-vertex out degree", q25.toString());
    o.put("Q26 per-vertex in degree", q26.toString());
    o.put("Q27 count null ages", c(vids.size() - ages.size()));
    o.put("Q28 distinct ages", c(new HashSet<>(ages.values()).size() + (ages.size() < vids.size() ? 1 : 0)));
    o.put("Q30 API out-degree sum", c(k.size()));
    o.put("Q31 API getVertices OUT sum", c(k.size()));
    return o;
  }

  static long trailsCount(int at, int depth, int max, Set<E> used) {
    if (depth > max)
      return 0;
    long t = 0;
    for (E e : k)
      if (e.s() == at && !used.contains(e)) {
        used.add(e);
        t += 1 + trailsCount(e.d(), depth + 1, max, used);
        used.remove(e);
      }
    return t;
  }

  static long trailsExact(int at, int left, Set<E> used) {
    if (left == 0)
      return 1;
    long t = 0;
    for (E e : k)
      if (e.s() == at && !used.contains(e)) {
        used.add(e);
        t += trailsExact(e.d(), left - 1, used);
        used.remove(e);
      }
    return t;
  }

  static void trailsReach(int at, int depth, int max, Set<E> used, Set<Integer> reach) {
    if (depth > max)
      return;
    for (E e : k)
      if (e.s() == at && !used.contains(e)) {
        reach.add(e.d());
        used.add(e);
        trailsReach(e.d(), depth + 1, max, used, reach);
        used.remove(e);
      }
  }

  static String c(long v) {
    return "(" + v + ")";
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

  static String sh(String s) {
    return s.length() <= 100 ? s : s.substring(0, 70) + "...[" + s.length() + " chars, h=" + Integer.toHexString(s.hashCode()) + "]";
  }
}
