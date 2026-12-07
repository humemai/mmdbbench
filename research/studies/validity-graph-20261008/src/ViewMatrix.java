import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;

/**
 * ViewMatrix: a Graph Analytical View over EVERY non-empty subset of the vertex types of a small multigraph (A, A2 EXTENDS A, B, C, D; edge types E, F, G; cross-type edges, parallel edges, reciprocal edges and self
 * loops), against a battery of statements asked with no view first (the baseline) and then with each view READY. Any statement whose answer differs from the baseline under a view is printed. The battery:
 * SQL out()/in()/both() typed and untyped per vertex type (count of the expansion and sum of the size), SQL MATCH chains, TRAVERSE, shortestPath over OUT and BOTH; openCypher one hop for every ordered pair of
 * labels (directed, reversed, undirected), unlabelled ends, two and three hops over label triples, variable-length paths (count and count DISTINCT), anti-join shapes, triangles, group by an endpoint, the one-hop
 * aggregation (the GAV ONE-HOP SCAN shape), OPTIONAL MATCH, and the algo procedures (degree, wcc, pagerank, triangleCount, bfs, scc). Exceptions are compared as text.
 *
 *   java ViewMatrix <empty directory> [edge-types: all|E]
 */
public class ViewMatrix {
  static final String[] VT = { "A", "A2", "B", "C", "D" };
  static final Map<String, List<Long>> ids = new HashMap<>();
  static final Map<Long, RID> rid = new HashMap<>();

  static String canon(final Object v) {
    if (v == null)
      return "null";
    if (v instanceof Number n)
      return String.format(Locale.ROOT, "%.6g", n.doubleValue());
    if (v instanceof Collection<?> c)
      return "list" + c.size();
    return String.valueOf(v);
  }

  static String run(final Database db, final String lang, final String text, final Map<String, Object> p) {
    final List<String> rows = new ArrayList<>();
    try (ResultSet rs = p == null ? db.query(lang, text) : db.query(lang, text, p)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        final List<String> names = new ArrayList<>(r.getPropertyNames());
        Collections.sort(names);
        final StringBuilder sb = new StringBuilder();
        for (final String nm : names)
          if (!nm.startsWith("@"))
            sb.append(nm).append('=').append(canon(r.getProperty(nm))).append(',');
        rows.add(sb.toString());
      }
    } catch (final Exception e) {
      return "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').substring(0, Math.min(120, String.valueOf(e.getMessage()).length()));
    }
    Collections.sort(rows);
    return String.join(";", rows);
  }

  static final class S {
    final String lang, text;
    final Map<String, Object> p;

    S(final String lang, final String text, final Map<String, Object> p) {
      this.lang = lang;
      this.text = text;
      this.p = p;
    }
  }

  static List<S> battery() {
    final List<S> b = new ArrayList<>();
    for (final String x : VT) {
      for (final String dir : new String[] { "out", "in", "both" }) {
        b.add(new S("sql", "SELECT count(*) AS n FROM (SELECT expand(" + dir + "('E')) FROM " + x + ")", null));
        b.add(new S("sql", "SELECT sum(" + dir + "('E').size()) AS n FROM " + x, null));
        b.add(new S("sql", "SELECT count(*) AS n FROM (SELECT expand(" + dir + "()) FROM " + x + ")", null));
        b.add(new S("sql", "SELECT count(*) AS n FROM (SELECT expand(" + dir + "('E', 'F')) FROM " + x + ")", null));
      }
    }
    b.add(new S("sql", "SELECT count(*) AS n FROM (SELECT expand(out('E')) FROM A WHERE id < 5)", null));
    for (final String[] t : new String[][] { { "A", "B", "C" }, { "B", "C", "D" }, { "A", "A2", "B" }, { "A", "B", "A" }, { "D", "A", "B" } }) {
      b.add(new S("sql", "MATCH {type: " + t[0] + ", as: a}.out('E'){type: " + t[1] + ", as: b}.out('E'){type: " + t[2] + ", as: c} RETURN count(*) AS n", null));
      b.add(new S("sql", "MATCH {type: " + t[0] + ", as: a}.out('E'){as: b}.out('F'){as: c} RETURN count(*) AS n", null));
      b.add(new S("sql", "MATCH {type: " + t[0] + ", as: a}.both('E'){type: " + t[1] + ", as: b} RETURN count(*) AS n", null));
      b.add(new S("sql", "MATCH {type: " + t[0] + ", as: a}.in('F'){type: " + t[1] + ", as: b} RETURN count(*) AS n", null));
    }
    for (final String x : VT) {
      b.add(new S("sql", "SELECT count(*) AS n FROM (TRAVERSE out('E') FROM (SELECT FROM " + x + " WHERE id = " + ids.get(x).get(0) + ") MAXDEPTH 3)", null));
      b.add(new S("sql", "SELECT count(*) AS n FROM (TRAVERSE both('E', 'F') FROM (SELECT FROM " + x + " WHERE id = " + ids.get(x).get(1) + ") MAXDEPTH 4)", null));
    }
    final String[] pair = { "A", "D", "B", "C", "A2", "D", "D", "A", "C", "A2" };
    for (int i = 0; i < pair.length; i += 2)
      for (int k = 0; k < 2; k++) {
        final Map<String, Object> p = new HashMap<>();
        p.put("s", rid.get(ids.get(pair[i]).get(k)));
        p.put("t", rid.get(ids.get(pair[i + 1]).get(k + 2)));
        b.add(new S("sql", "SELECT shortestPath(:s, :t, 'OUT', 'E') AS p", p));
        b.add(new S("sql", "SELECT shortestPath(:s, :t, 'BOTH', 'E') AS p", p));
        b.add(new S("sql", "SELECT shortestPath(:s, :t, 'BOTH', ['E', 'F']) AS p", p));
      }
    // openCypher: one hop for every ordered label pair
    for (final String x : VT)
      for (final String y : VT) {
        b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]->(b:" + y + ") RETURN count(*) AS n", null));
        b.add(new S("opencypher", "MATCH (a:" + x + ")<-[:E]-(b:" + y + ") RETURN count(*) AS n", null));
        b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]-(b:" + y + ") RETURN count(*) AS n", null));
        b.add(new S("opencypher", "MATCH (p:" + x + ")-[:E]->(f:" + y + ") WHERE p.city = f.city RETURN p.city AS c, avg(f.age) AS a, count(*) AS n ORDER BY c", null));
      }
    for (final String x : VT) {
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]->(b) RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]-(b) RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a)-[:E]->(b:" + x + ") RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]->(b) RETURN a.id AS id, count(*) AS d ORDER BY id", null));
      b.add(new S("opencypher", "MATCH (a)-[:E]->(b:" + x + ") RETURN b.id AS id, count(*) AS d ORDER BY id", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E*1..3]->(b) RETURN count(*) AS n, count(DISTINCT b) AS d", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E*2]-(b) RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ") OPTIONAL MATCH (a)-[:E]->(b:B) RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + x + ")-[:E]->(b)-[:F]->(c) RETURN count(*) AS n", null));
    }
    b.add(new S("opencypher", "MATCH ()-[:E]->() RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH ()-[:E]-() RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH (a)-[:E]->(b) RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH (a)-[:E]->(b)-[:E]->(c) RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH (a)-[:E]-(b)-[:E]-(c) WHERE a <> c RETURN count(*) AS n", null));
    for (final String[] t : new String[][] { { "A", "B", "C" }, { "B", "C", "D" }, { "A", "A2", "B" }, { "A", "B", "A" }, { "D", "A", "B" }, { "A", "B", "D" } }) {
      final String h = "(a:" + t[0] + ")-[:E]->(b:" + t[1] + ")-[:E]->(c:" + t[2] + ")";
      b.add(new S("opencypher", "MATCH " + h + " RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH " + h + " WHERE NOT (a)-[:F]->(c) AND a <> c RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + t[0] + ")-[:E]-(b:" + t[1] + ")-[:E]-(c:" + t[2] + ") WHERE a <> c RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + t[0] + ")-[:E]-(b:" + t[1] + ")-[:F]-(c:" + t[2] + ")-[:G]-(d) RETURN count(*) AS n", null));
      b.add(new S("opencypher", "MATCH (a:" + t[0] + ")-[:E]->(b:" + t[1] + ")-[:E]->(c:" + t[2] + ") WHERE NOT (a)-[:E]->(c) AND a <> c RETURN count(*) AS n", null));
    }
    b.add(new S("opencypher", "MATCH (a)-[:E]-(b)-[:E]-(c)-[:E]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH (a:A)-[:E]-(b:B)-[:E]-(c:C)-[:E]-(a) WHERE a.id < b.id RETURN count(*) AS n", null));
    b.add(new S("opencypher", "MATCH (a:B)-[:E]-(b:B)-[:E]-(c:B)-[:E]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n", null));
    b.add(new S("opencypher", "CALL algo.degree() YIELD node, degree RETURN node.id AS id, degree ORDER BY id", null));
    b.add(new S("opencypher", "CALL algo.wcc() YIELD node, componentId RETURN count(DISTINCT componentId) AS n", null));
    b.add(new S("opencypher", "CALL algo.scc() YIELD node, componentId RETURN count(DISTINCT componentId) AS n", null));
    b.add(new S("opencypher", "CALL algo.pagerank({maxIterations: 20}) YIELD node, score RETURN count(*) AS n, sum(score) AS s", null));
    b.add(new S("opencypher", "CALL algo.triangleCount() YIELD node, triangles RETURN sum(triangles) AS n", null));
    b.add(new S("opencypher", "CALL algo.labelpropagation({maxIterations: 10}) YIELD node, communityId RETURN count(*) AS n", null));
    final Map<String, Object> sp = new HashMap<>();
    sp.put("s", rid.get(ids.get("A").get(0)));
    b.add(new S("opencypher", "MATCH (s:A) WHERE s.id = " + ids.get("A").get(0) + " CALL algo.bfs(s, 'E', 'BOTH', 3) YIELD node, depth RETURN count(*) AS n, max(depth) AS d", null));
    b.add(new S("opencypher", "MATCH (s:A) WHERE s.id = " + ids.get("A").get(1) + " CALL algo.bfs(s, 'E', 'OUT', 4) YIELD node, depth RETURN count(*) AS n, max(depth) AS d", null));
    return b;
  }

  static boolean usesView(final Database db, final S s) {
    if (s.lang.equals("sql") && !s.text.startsWith("MATCH"))
      return false;
    try (ResultSet rs = s.p == null ? db.query(s.lang, "EXPLAIN " + s.text) : db.query(s.lang, "EXPLAIN " + s.text, s.p)) {
      final String plan = rs.getExecutionPlan().map(x -> x.prettyPrint(0, 2)).orElse("");
      return plan.contains("GAV") || plan.contains("provider=") || plan.contains("CSR");
    } catch (final Exception e) {
      return false;
    }
  }

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final String edgeSet = args.length > 1 ? args[1] : "all";
    final Random r = new Random(2026);
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE A");
    db.command("sql", "CREATE VERTEX TYPE A2 EXTENDS A");
    for (final String t : new String[] { "B", "C", "D" })
      db.command("sql", "CREATE VERTEX TYPE " + t);
    for (final String t : new String[] { "E", "F", "G" })
      db.command("sql", "CREATE EDGE TYPE " + t);
    final int[] count = { 12, 6, 12, 12, 10 };
    final String[] cities = { "x", "y", "z" };
    db.transaction(() -> {
      long id = 1;
      final List<RID> all = new ArrayList<>();
      for (int t = 0; t < VT.length; t++) {
        ids.put(VT[t], new ArrayList<>());
        for (int i = 0; i < count[t]; i++) {
          final MutableVertex v = db.newVertex(VT[t]).set("id", id).set("city", cities[r.nextInt(3)]);
          if (r.nextInt(6) != 0)
            v.set("age", 20 + r.nextInt(50));
          v.save();
          ids.get(VT[t]).add(id);
          rid.put(id, v.getIdentity());
          all.add(v.getIdentity());
          id++;
        }
      }
      final String[] et = { "E", "F", "G" };
      final int[] ec = { 160, 60, 30 };
      for (int k = 0; k < et.length; k++)
        for (int i = 0; i < ec[k]; i++) {
          final RID a = all.get(r.nextInt(all.size())), b = r.nextInt(25) == 0 ? a : all.get(r.nextInt(all.size()));
          a.asVertex().newEdge(et[k], b).save();
          if (r.nextInt(8) == 0)
            a.asVertex().newEdge(et[k], b).save();          // a parallel edge
          if (r.nextInt(8) == 0)
            b.asVertex().newEdge(et[k], a).save();          // and a reciprocal one
        }
    });
    final List<S> bat = battery();
    System.out.println("statements " + bat.size());
    final List<String> base = new ArrayList<>();
    for (final S s : bat)
      base.add(run(db, s.lang, s.text, s.p));
    int exc = 0, empty = 0;
    final Map<String, Integer> distinct = new HashMap<>();
    for (final String b : base) {
      if (b.startsWith("EXC"))
        exc++;
      if (b.isEmpty() || b.contains("n=0.00000,") && !b.contains(";"))
        empty++;
    }
    System.out.println("baseline (no view): " + exc + " statements raise an exception, " + empty + " answer empty or zero");
    for (int i = 0; i < bat.size(); i++)
      if (base.get(i).startsWith("EXC") && i < 400)
        System.out.println("BASELINE-EXC " + bat.get(i).text + " -> " + base.get(i));
    final String edges = edgeSet.equals("E") ? "EDGE TYPES (E)" : "EDGE TYPES (E, F, G)";
    int totalDiff = 0, fullViewPlans = 0, fullViewStatements = 0;
    final Map<String, Integer> byStatement = new TreeMap<>();
    // every non-empty subset of the five vertex types, smallest first, then the full set
    final List<List<String>> subsets = new ArrayList<>();
    for (int mask = 1; mask < (1 << VT.length); mask++) {
      final List<String> s = new ArrayList<>();
      for (int i = 0; i < VT.length; i++)
        if ((mask & (1 << i)) != 0)
          s.add(VT[i]);
      subsets.add(s);
    }
    subsets.sort((x, y) -> x.size() != y.size() ? Integer.compare(x.size(), y.size()) : x.toString().compareTo(y.toString()));
    String prev = null;
    for (final List<String> sub : subsets) {
      if (prev != null)
        db.command("sql", "DROP GRAPH ANALYTICAL VIEW " + prev);
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (" + String.join(", ", sub) + ") " + edges + " PROPERTIES (id, city, age) UPDATE MODE OFF");
      prev = "gav";
      boolean ready = false;
      for (int i = 0; i < 6000 && !ready; i++) {
        try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = ?", "gav")) {
          ready = rs.hasNext() && "READY".equals(rs.next().getProperty("status"));
        }
        if (!ready)
          Thread.sleep(20);
      }
      if (!ready)
        throw new IllegalStateException("view not ready for " + sub);
      int diff = 0;
      final List<String> diffs = new ArrayList<>();
      for (int i = 0; i < bat.size(); i++) {
        final String got = run(db, bat.get(i).lang, bat.get(i).text, bat.get(i).p);
        if (!got.equals(base.get(i))) {
          diff++;
          byStatement.merge(bat.get(i).text, 1, Integer::sum);
          if (diffs.size() < 4)
            diffs.add(bat.get(i).text + "  [view " + (got.length() > 60 ? got.substring(0, 60) : got) + " | base " + (base.get(i).length() > 60 ? base.get(i).substring(0, 60) : base.get(i)) + "]");
        }
      }
      totalDiff += diff;
      final boolean full = sub.size() == VT.length;
      int plans = 0;
      if (full || sub.size() == 4) {
        for (final S s : bat)
          if (usesView(db, s))
            plans++;
      }
      if (full) {
        fullViewPlans = plans;
        fullViewStatements = bat.size();
      }
      System.out.println("VIEW " + sub + ": " + diff + " of " + bat.size() + " statements differ from the no-view answer" + (full || sub.size() == 4 ? "; plans naming the view: " + plans : ""));
      for (final String d : diffs)
        System.out.println("   e.g. " + d);
    }
    System.out.println("TOTAL differing (view, statement) pairs: " + totalDiff + " over " + subsets.size() + " views");
    System.out.println("PLANS with the every-type view: " + fullViewPlans + " of " + fullViewStatements + " statements name the view");
    db.close();
    System.out.println("DONE");
    System.exit(0);
  }
}
