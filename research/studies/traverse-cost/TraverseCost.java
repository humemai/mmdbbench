import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * SQL TRAVERSE ... MAXDEPTH 4 against the same reachability computed with the vertex API. N vertices, D random outgoing
 * edges each; for P random start vertices, the distinct vertices reached in 1..4 outgoing hops:
 *   API BFS    getVertices(OUT, "E") level by level from the start (the reference answer)
 *   SQL        SELECT count(*) AS c FROM (TRAVERSE out('E') FROM ? MAXDEPTH 4) WHERE $depth >= 1, depth-first and
 *              STRATEGY BREADTH_FIRST, each answer compared with the API's
 *   Cypher     MATCH (a:V {id: $id})-[:E*1..4]->(b:V) RETURN count(DISTINCT b), for reference only
 * Each way runs -Dwarm=10 untimed passes over all starts (the JIT), then -Dpasses=5 timed ones; p50 over the timed calls.
 * `traverse <seconds> [bfs|match]` loops one query alone (for a profiler): TRAVERSE depth-first, breadth-first, or SQL MATCH maxDepth.
 *
 *   java TraverseCost <dbDir> <n> <d> <starts> [traverse <seconds> [bfs|match]]
 */
public class TraverseCost {
  public static void main(String[] a) throws Exception {
    final int n = Integer.parseInt(a[1]), d = Integer.parseInt(a[2]), starts = Integer.parseInt(a[3]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", out-degree " + d);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE E");
    final RID[] rids = new RID[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = db.newVertex("V").set("id", (long) i);
      v.save();
      rids[i] = v.getIdentity();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    final Random rnd = new Random(3);
    db.begin();
    int e = 0;
    for (int i = 0; i < n; i++)
      for (int k = 0; k < d; k++) {
        rids[i].asVertex().newEdge("E", rids[rnd.nextInt(n)]);
        if (++e % 5_000 == 0) {
          db.commit();
          db.begin();
        }
      }
    db.commit();
    final int[] st = new int[starts + 2];
    for (int i = 0; i < st.length; i++)
      st[i] = rnd.nextInt(n);
    final String TRAV = "SELECT count(*) AS c FROM (TRAVERSE out('E') FROM ? MAXDEPTH 4) WHERE $depth >= 1";
    if (a.length > 5 && a[4].equals("traverse")) {
      final String mode = a.length > 6 ? a[6] : "dfs";
      final String loopQ = mode.equals("bfs") ? TRAV.replace("MAXDEPTH 4", "MAXDEPTH 4 STRATEGY BREADTH_FIRST")
          : mode.equals("match") ? "SELECT count(*) AS c FROM (MATCH {type: V, where: (@rid = ?)}.out('E'){maxDepth: 4, where: ($depth > 0), as: b} RETURN DISTINCT b)"
          : TRAV;
      final long end = System.nanoTime() + Long.parseLong(a[5]) * 1_000_000_000L;
      long q = 0;
      while (System.nanoTime() < end)
        try (ResultSet rs = db.query("sql", loopQ, rids[st[(int) (q++ % st.length)]])) {
          rs.next();
        }
      System.out.println("\nRESULT traverse loop: " + q + " queries");
      db.close();
      return;
    }
    final int[] want = new int[st.length];
    long visited = 0;
    final double apiMs = time(st, i -> want[i] = bfs(rids[st[i]]));
    for (int i = 2; i < st.length; i++)
      visited += want[i];
    final double meanVisited = (double) visited / starts;
    System.out.printf("%nRESULT %-36s p50 %8.3f ms  (mean %.0f vertices reached)%n", "API BFS getVertices (the answer)", apiMs, meanVisited);
    final String[][] qs = { { "traverse", TRAV }, { "traverse BREADTH_FIRST",
        "SELECT count(*) AS c FROM (TRAVERSE out('E') FROM ? MAXDEPTH 4 STRATEGY BREADTH_FIRST) WHERE $depth >= 1" } };
    for (String[] q : qs) {
      final int[] bad = new int[1];
      final double ms = time(st, i -> {
        try (ResultSet rs = db.query("sql", q[1], rids[st[i]])) {
          if (((Number) rs.next().getProperty("c")).intValue() != want[i])
            bad[0]++;
        }
      });
      System.out.printf("%nRESULT %-36s p50 %8.3f ms  %s  (%.2f us per vertex reached; API %.2f)%n", "SQL " + q[0], ms, bad[0] == 0 ? "answers ok" : "WRONG " + bad[0],
          ms * 1000 / meanVisited, apiMs * 1000 / meanVisited);
    }
    final String[][] ms = {
        { "MATCH while $depth < 4", "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){while: ($depth < 4), where: ($depth > 0), as: b} RETURN DISTINCT b)" },
        { "MATCH while, no where", "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){while: ($depth < 4), as: b} RETURN DISTINCT b)" },
        { "MATCH maxDepth: 4", "SELECT count(*) AS c FROM (MATCH {type: V, where: (id = :id)}.out('E'){maxDepth: 4, where: ($depth > 0), as: b} RETURN DISTINCT b)" } };
    for (String[] q : ms) {
      final int[] bad = new int[1];
      final long[] firstGot = { -1 };
      final double t = time(st, i -> {
        try (ResultSet rs = db.query("sql", q[1], Map.of("id", (long) st[i]))) {
          final int got = ((Number) rs.next().getProperty("c")).intValue();
          if (got != want[i]) {
            bad[0]++;
            if (firstGot[0] < 0)
              firstGot[0] = got * 100000L + want[i];
          }
        }
      });
      System.out.printf("%nRESULT %-36s p50 %8.3f ms  %s%n", "SQL " + q[0], t,
          bad[0] == 0 ? "answers ok" : "differs " + bad[0] + "x (e.g. got " + firstGot[0] / 100000 + " want " + firstGot[0] % 100000 + ")");
    }
    final double cy = time(st, i -> {
      try (ResultSet rs = db.query("opencypher", "MATCH (a:V {id: $id})-[:E*1..4]->(b:V) RETURN count(DISTINCT b) AS c", Map.of("id", (long) st[i]))) {
        rs.next();
      }
    });
    System.out.printf("%nRESULT %-36s p50 %8.3f ms  (walk semantics, answer not compared)%n", "Cypher [*1..4] count(DISTINCT b)", cy);
    db.close();
  }

  interface Body { void run(int i); }

  /** WARM untimed passes over every start (the JIT), then PASSES timed passes; p50 over all timed calls. */
  static final int WARM = Integer.getInteger("warm", 10), PASSES = Integer.getInteger("passes", 5);

  static double time(int[] st, Body b) {
    final int m = st.length - 2;
    final double[] ms = new double[m * PASSES];
    for (int p = 0; p < WARM + PASSES; p++)
      for (int i = 0; i < st.length; i++) {
        final long t0 = System.nanoTime();
        b.run(i);
        if (i >= 2 && p >= WARM)
          ms[(p - WARM) * m + i - 2] = (System.nanoTime() - t0) / 1e6;
      }
    Arrays.sort(ms);
    return ms[ms.length / 2];
  }

  /** Distinct vertices first reached at depth 1..4 (the start excluded), as TRAVERSE visits them. */
  static int bfs(RID from) {
    final Set<RID> seen = new HashSet<>(List.of(from));
    List<RID> frontier = List.of(from);
    int count = 0;
    for (int h = 1; h <= 4; h++) {
      final List<RID> next = new ArrayList<>();
      for (RID r : frontier)
        for (Vertex w : r.asVertex().getVertices(Vertex.DIRECTION.OUT, "E"))
          if (seen.add(w.getIdentity())) {
            next.add(w.getIdentity());
            count++;
          }
      frontier = next;
    }
    return count;
  }
}
