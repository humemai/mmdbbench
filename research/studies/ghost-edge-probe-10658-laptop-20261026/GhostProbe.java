import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * REMOVE WHEN: the ghost-edge-probe-10658-laptop study (README in this folder) is finished.
 * What does #10458's ghost-edge probe cost the graph queries an agent-memory application runs? One graph shape per JVM (fresh JVM, fresh database from a fixed seed, closed and reopened), then every query shape in a fixed order:
 * WARM-UP (at least one pass of the 100 start vertices and at least warm_s seconds, discarded), then the TIMED phase: whole passes over the 100 starts until at least 200 queries and at least time_s seconds of query time;
 * RESULT = mean ms per query over the timed phase. ANSWER = the sum of the per-query digests of the first timed pass (rows * 1000003 + sum of the column x), identical in every run of a graph if the engine answers the same.
 *   am  agent-memory-like: n vertices, power-law out-degree (Pareto, alpha 1.5, scaled by bisection to the mean degree, capped at 3000), preferential targets (index = n * u^2), 60% edge type E / 40% type R, V.kind = k0..k4
 *   dn  dense: n vertices, exactly d random outgoing edges each (uniform targets)
 * CHECK ok <graph> is printed only if every shape ran without an exception and returned rows. REF lines compare Cypher count(DISTINCT b) with the vertex API's BFS (a finding if they differ, never hidden).
 *
 *   java GhostProbe <dbDir> <am|dn> <n> <d> <warm_s> <time_s>
 */
public class GhostProbe {
  static final int S = 100, MINQ = 200, CAP = 3000;
  static Database db;
  static int[] st = new int[S], tg = new int[S];
  static RID[] rids;
  static long rowsAcc;

  interface Q { long run(int i); }

  record Shape(String name, Q q) {}

  public static void main(String[] a) throws Exception {
    final String dir = a[0], graph = a[1];
    final int n = Integer.parseInt(a[2]), d = Integer.parseInt(a[3]);
    final double warmS = Double.parseDouble(a[4]), timeS = Double.parseDouble(a[5]);
    final long tRun = System.nanoTime();
    System.out.println("INFO engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", graph " + graph + " n=" + n + " d=" + d
        + " warm_s=" + warmS + " time_s=" + timeS);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    final Database w = f.create();
    w.command("sql", "CREATE VERTEX TYPE V");
    w.command("sql", "CREATE PROPERTY V.id LONG");
    w.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    w.command("sql", "CREATE EDGE TYPE E");
    w.command("sql", "CREATE EDGE TYPE R");
    rids = new RID[n];
    w.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = w.newVertex("V").set("id", (long) i).set("kind", "k" + (i % 5));
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) {
        w.commit();
        w.begin();
      }
    }
    w.commit();
    final int[] deg = degrees(n, d, graph);
    final Random rnd = new Random(3);
    long edges = 0, maxDeg = 0;
    w.begin();
    for (int i = 0; i < n; i++) {
      maxDeg = Math.max(maxDeg, deg[i]);
      for (int k = 0; k < deg[i]; k++) {
        int t = graph.equals("am") ? (int) (n * Math.pow(rnd.nextDouble(), 2.0)) : rnd.nextInt(n);
        if (t >= n)
          t = n - 1;
        rids[i].asVertex().newEdge(rnd.nextInt(10) < 6 ? "E" : "R", rids[t]);
        if (++edges % 5_000 == 0) {
          w.commit();
          w.begin();
        }
      }
    }
    w.commit();
    w.close();
    db = f.open();
    // the RIDs of the writer handle are bound to the closed database: take them again from the reopened one (by id)
    final RID[] again = new RID[n];
    for (final Iterator<com.arcadedb.database.Record> it = db.iterateType("V", false); it.hasNext(); ) {
      final Vertex v = it.next().asVertex();
      again[((Number) v.get("id")).intValue()] = v.getIdentity();
    }
    rids = again;
    System.out.printf(Locale.ROOT, "INFO graph %s: %d vertices, %d edges, mean out-degree %.3f, max out-degree %d, built and reopened in %.1f s%n", graph, n, edges, (double) edges / n, maxDeg, (System.nanoTime() - tRun) / 1e9);
    final Random sr = new Random(7);
    for (int i = 0; i < S; i++) {
      st[i] = sr.nextInt(n);
      tg[i] = sr.nextInt(n);
    }
    final int sd = graph.equals("am") ? 4 : 2;
    final String tq = "SELECT count(*) AS x FROM (TRAVERSE out() FROM ? MAXDEPTH " + sd + ") WHERE $depth >= 1";
    final String mq = "SELECT count(*) AS x FROM (MATCH {type: V, where: (id = :id)}.out(){while: ($depth < " + sd + "), where: ($depth > 0), as: b} RETURN DISTINCT b)";
    final List<Shape> shapes = new ArrayList<>();
    shapes.add(new Shape("hop1", i -> cy("MATCH (a:V {id: $id})-[:E]->(b:V) RETURN b.id AS x", i)));
    shapes.add(new Shape("hop2", i -> cy("MATCH (a:V {id: $id})-[:E]->(m:V)-[:E]->(b:V) RETURN count(DISTINCT b) AS x", i)));
    shapes.add(new Shape("vl2", i -> cy(VL2, i)));
    shapes.add(new Shape("vl4", i -> cy(VL4, i)));
    shapes.add(new Shape("vl6", i -> cy("MATCH (a:V {id: $id})-[*1..6]->(b:V) RETURN count(DISTINCT b) AS x", i)));
    shapes.add(new Shape("vl4typed", i -> cy(VL4T, i)));
    shapes.add(new Shape("vl4where", i -> cy("MATCH (a:V {id: $id})-[*1..4]->(b:V) WHERE b.kind = 'k1' RETURN count(DISTINCT b) AS x", i)));
    shapes.add(new Shape("vl3rows", i -> cy("MATCH (a:V {id: $id})-[*1..3]->(b:V) RETURN DISTINCT b.id AS x", i)));
    shapes.add(new Shape("vl3limit", i -> cy("MATCH (a:V {id: $id})-[*1..3]->(b:V) RETURN DISTINCT b.id AS x LIMIT 10", i)));
    shapes.add(new Shape("vl2both", i -> cy("MATCH (a:V {id: $id})-[*1..2]-(b:V) RETURN count(DISTINCT b) AS x", i)));
    shapes.add(new Shape("pathcount3", i -> cy("MATCH (a:V {id: $id})-[*1..3]->(b:V) RETURN count(b) AS x", i)));
    shapes.add(new Shape("shortest", i -> {
      try (ResultSet rs = db.query("opencypher", "MATCH p = shortestPath((a:V {id: $s})-[*..6]->(b:V {id: $t})) RETURN length(p) AS x", Map.of("s", (long) st[i], "t", (long) tg[i]))) {
        return drain(rs);
      }
    }));
    shapes.add(new Shape("sqltraverse", i -> {
      try (ResultSet rs = db.query("sql", tq, rids[st[i]])) {
        return drain(rs);
      }
    }));
    shapes.add(new Shape("sqlmatch", i -> {
      try (ResultSet rs = db.query("sql", mq, Map.of("id", (long) st[i]))) {
        return drain(rs);
      }
    }));
    shapes.add(new Shape("sqlshort", i -> {
      try (ResultSet rs = db.query("sql", "SELECT shortestPath(?, ?, 'OUT') AS x", rids[st[i]], rids[tg[i]])) {
        return drain(rs);
      }
    }));
    int fails = 0;
    for (final Shape s : shapes) {
      try {
        measure(graph, s, warmS, timeS);
      } catch (final Throwable t) {
        fails++;
        System.out.println("FAIL " + graph + "." + s.name() + " " + t);
      }
    }
    // the answers against the vertex API (a finding if they differ): count(DISTINCT b) of vl2, vl4 and the typed vl4 on the first 30 starts
    for (final Object[] r : new Object[][] { { "vl2", VL2, 2, null }, { "vl4", VL4, 4, null }, { "vl4typed", VL4T, 4, "R" } }) {
      try {
        int exact = 0, noStart = 0, other = 0;
        for (int i = 0; i < 30; i++) {
          final long got = cyCount((String) r[1], i);
          final Set<RID> seen = bfs(rids[st[i]], (Integer) r[2], (String) r[3]);
          final long with = seen.size(), without = with - (seen.contains(rids[st[i]]) ? 1 : 0);
          if (got == with)
            exact++;
          else if (got == without)
            noStart++;
          else
            other++;
        }
        System.out.println("REF " + graph + "." + r[0] + " mismatches " + other + " of 30 (exact " + exact + ", start excluded " + noStart + ")");
      } catch (final Throwable t) {
        fails++;
        System.out.println("FAIL " + graph + ".ref-" + r[0] + " " + t);
      }
    }
    System.out.printf(Locale.ROOT, "INFO run %.1f s%n", (System.nanoTime() - tRun) / 1e9);
    if (fails == 0)
      System.out.println("CHECK ok " + graph);
    db.close();
  }

  static final String VL2 = "MATCH (a:V {id: $id})-[*1..2]->(b:V) RETURN count(DISTINCT b) AS x";
  static final String VL4 = "MATCH (a:V {id: $id})-[*1..4]->(b:V) RETURN count(DISTINCT b) AS x";
  static final String VL4T = "MATCH (a:V {id: $id})-[:R*1..4]->(b:V) RETURN count(DISTINCT b) AS x";

  static long cy(final String q, final int i) {
    try (ResultSet rs = db.query("opencypher", q, Map.of("id", (long) st[i]))) {
      return drain(rs);
    }
  }

  static long cyCount(final String q, final int i) {
    try (ResultSet rs = db.query("opencypher", q, Map.of("id", (long) st[i]))) {
      return ((Number) rs.next().getProperty("x")).longValue();
    }
  }

  static long drain(final ResultSet rs) {
    long n = 0, sum = 0;
    while (rs.hasNext()) {
      final Result r = rs.next();
      n++;
      final Object x = r.getProperty("x");
      if (x instanceof Number nu)
        sum += nu.longValue();
      else if (x instanceof Collection<?> c)
        sum += c.size();
    }
    rowsAcc += n;
    return n * 1_000_003L + sum;
  }

  /** WARM-UP discarded, then whole passes until >= MINQ queries and >= timeS seconds of query time; mean ms per query. */
  static void measure(final String g, final Shape s, final double warmS, final double timeS) {
    final long t0 = System.nanoTime();
    int q = 0;
    while (q < S || System.nanoTime() - t0 < warmS * 1e9) {
      s.q().run(q % S);
      q++;
    }
    long total = 0, digest = 0, rowsFirst = 0;
    int cnt = 0;
    rowsAcc = 0;
    while (true) {
      final long t1 = System.nanoTime();
      final long dg = s.q().run(cnt % S);
      total += System.nanoTime() - t1;
      if (cnt < S)
        digest += dg;
      if (cnt == S - 1)
        rowsFirst = rowsAcc;
      cnt++;
      if (cnt >= MINQ && cnt % S == 0 && total >= timeS * 1e9)
        break;
    }
    if (rowsFirst == 0)
      throw new IllegalStateException("no row returned by any of the " + S + " queries");
    System.out.printf(Locale.ROOT, "RESULT %s.%s %.4f ms n=%d warm=%d%n", g, s.name(), total / 1e6 / cnt, cnt, q);
    System.out.printf(Locale.ROOT, "ANSWER %s.%s %d rows_per_query %.2f%n", g, s.name(), digest, (double) rowsFirst / S);
  }

  /** Out-degree per vertex: dn = d for all; am = Pareto(alpha 1.5) with the scale found by bisection so that the mean (after the cap) is d. */
  static int[] degrees(final int n, final int mean, final String graph) {
    final int[] deg = new int[n];
    if (!graph.equals("am")) {
      Arrays.fill(deg, mean);
      return deg;
    }
    final Random r = new Random(11);
    final double[] u = new double[n];
    for (int i = 0; i < n; i++)
      u[i] = 1.0 - r.nextDouble();
    double lo = 0.05, hi = 20;
    for (int it = 0; it < 40; it++) {
      final double s = (lo + hi) / 2;
      double sum = 0;
      for (final double x : u)
        sum += Math.min(CAP, Math.floor(s * Math.pow(x, -1.0 / 1.5)));
      if (sum / n < mean)
        lo = s;
      else
        hi = s;
    }
    final double s = (lo + hi) / 2;
    for (int i = 0; i < n; i++)
      deg[i] = (int) Math.min(CAP, Math.floor(s * Math.pow(u[i], -1.0 / 1.5)));
    return deg;
  }

  /** The distinct vertices reached by walks of 1..depth outgoing hops (the start is in the set if a closed walk of that length exists). */
  static Set<RID> bfs(final RID from, final int depth, final String type) {
    final Set<RID> seen = new HashSet<>();
    List<RID> frontier = List.of(from);
    final String[] types = type == null ? new String[0] : new String[] { type };
    for (int h = 1; h <= depth; h++) {
      final List<RID> next = new ArrayList<>();
      for (final RID r : frontier)
        for (final Vertex w : r.asVertex().getVertices(Vertex.DIRECTION.OUT, types))
          if (seen.add(w.getIdentity()))
            next.add(w.getIdentity());
      frontier = next;
    }
    return seen;
  }
}
