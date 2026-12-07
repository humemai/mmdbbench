// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.Edge;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * GavCrash DIR write|verify MODE FLAVOR [LAST]: a graph (vertex type P, edge type K or K LIGHTWEIGHT) with a Graph Analytical View in UPDATE MODE MODE is loaded in a loop of
 * light-edge transactions, GraphBatch loads (regular and light) and edge deletions with "COMMITTED k" printed after each; the harness kills the container with SIGKILL.
 * verify reopens and compares the Cypher answers (1-, 2- and 3-hop counts, out and in degree aggregation; served by the view when READY) with a Java traversal of the stored
 * edge lists, right after the open and once the view is READY, then loads again (a light-edge tx and a GraphBatch) and compares again, reopens and compares again.
 */
public class GavCrash {
  static final String Q1 = "MATCH (a:P)-[:K]->(b:P) RETURN count(*) AS n";
  static final String Q2 = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final String Q3 = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P)-[:K]->(d:P) RETURN count(*) AS n";
  static final String QDO = "MATCH (a:P)-[:K]->(b:P) RETURN a.pid AS p, count(*) AS d";
  static final String QDI = "MATCH (a:P)-[:K]->(b:P) RETURN b.pid AS p, count(*) AS d";
  static final Random R = new Random(System.nanoTime());
  static final int N = 3000;

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final String path = a[0] + "/gavcrash_" + a[2] + "_" + a[3];
    final DatabaseFactory f = new DatabaseFactory(path);
    if (a[1].equals("write")) {
      final boolean fresh = !f.exists();
      final Database db = fresh ? f.create() : f.open();
      if (fresh) {
        db.getSchema().createVertexType("P");
        db.command("sql", "CREATE EDGE TYPE K" + (a[3].equals("light") ? " LIGHTWEIGHT" : ""));
        db.begin();
        final RID[] v = new RID[N];
        for (int i = 0; i < N; i++) v[i] = db.newVertex("P").set("pid", (long) i).save().getIdentity();
        for (int i = 0; i < N; i++) for (int k = 0; k < 3; k++) db.lookupByRID(v[i], true).asVertex().modify().newEdge("K", v[R.nextInt(N)]);
        db.commit();
        db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + a[2]);
        System.out.println("BASE"); System.out.flush();
      }
      final RID[] v = new RID[N];
      try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { final Vertex x = rs.next().getVertex().get(); v[((Number) x.get("pid")).intValue()] = x.getIdentity(); } }
      for (int k = 0; ; k++) {
        switch (k % 4) {
        case 0 -> { db.begin(); for (int i = 0; i < 300; i++) db.lookupByRID(v[R.nextInt(N)], true).asVertex().modify().newLightEdge("K", v[R.nextInt(N)]); db.commit(); }
        case 1 -> { try (GraphBatch b = db.batch().withBatchSize(2000).build()) { for (int i = 0; i < 1500; i++) b.newEdge(v[R.nextInt(N)], "K", v[R.nextInt(N)]); } }
        case 2 -> { try (GraphBatch b = (a[3].equals("light") ? db.batch().withLightEdges(true) : db.batch()).withBatchSize(2000).build()) { for (int i = 0; i < 1500; i++) b.newEdge(v[R.nextInt(N)], "K", v[R.nextInt(N)]); } }
        default -> { db.begin(); int d = 0; for (int i = 0; i < 200 && d < 60; i++) { final Vertex x = db.lookupByRID(v[R.nextInt(N)], true).asVertex(); for (final Edge e : x.getEdges(Vertex.DIRECTION.OUT, "K")) { e.delete(); d++; break; } } db.commit(); }
        }
        System.out.println("COMMITTED " + k); System.out.flush(); Thread.sleep(R.nextInt(600));
      }
    }
    final Database db0 = f.open();
    int bad = 0;
    Database db = db0;
    bad += check(db, a[2], "right after kill and open");
    db.begin();
    final RID[] v = new RID[N];
    db.rollback();
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { final Vertex x = rs.next().getVertex().get(); v[((Number) x.get("pid")).intValue()] = x.getIdentity(); } }
    db.begin(); for (int i = 0; i < 300; i++) db.lookupByRID(v[R.nextInt(N)], true).asVertex().modify().newLightEdge("K", v[R.nextInt(N)]); db.commit();
    bad += check(db, a[2], "after a light-edge tx");
    try (GraphBatch b = db.batch().withBatchSize(2000).build()) { for (int i = 0; i < 3000; i++) b.newEdge(v[R.nextInt(N)], "K", v[R.nextInt(N)]); }
    bad += check(db, a[2], "after a GraphBatch");
    db.close();
    db = f.open();
    bad += check(db, a[2], "after reopen");
    db.close();
    System.out.println("BAD " + bad);
    System.exit(0);
  }


  static long[] paths(final List<long[]> pp) {
    final Map<Long, Long> out = new HashMap<>(), in = new HashMap<>(), pair = new HashMap<>();
    long loops = 0;
    for (final long[] e : pp) { out.merge(e[0], 1L, Long::sum); in.merge(e[1], 1L, Long::sum); pair.merge(e[0] * 4_000_003L + e[1], 1L, Long::sum); if (e[0] == e[1]) loops++; }
    long q2 = 0, q3 = 0, a12 = 0, a23 = 0, a13 = 0;
    for (final long[] e : pp) {
      q2 += out.getOrDefault(e[1], 0L) - (e[0] == e[1] ? 1 : 0);
      q3 += in.getOrDefault(e[0], 0L) * out.getOrDefault(e[1], 0L);
      if (e[0] == e[1]) { a12 += out.getOrDefault(e[0], 0L); a23 += in.getOrDefault(e[0], 0L); }
      a13 += pair.getOrDefault(e[1] * 4_000_003L + e[0], 0L);
    }
    return new long[] { q2, q3 - (a12 + a23 + a13) + 2 * loops };
  }

  static String status(final Database db) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; } }
  static long count(final Database db, final String q) { try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
  static Map<Long, Long> degs(final Database db, final String q) { final Map<Long, Long> m = new HashMap<>(); try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) { final Result r = rs.next(); m.put(((Number) r.getProperty("p")).longValue(), ((Number) r.getProperty("d")).longValue()); } } return m; }

  static int check(final Database db, final String mode, final String step) throws Exception {
    // traversal oracle
    final Map<RID, Long> idOf = new HashMap<>();
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { final Vertex v = rs.next().getVertex().get(); idOf.put(v.getIdentity(), ((Number) v.get("pid")).longValue()); } }
    final Map<Long, Long> outPP = new HashMap<>(), din = new HashMap<>();
    final List<long[]> pp = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) {
      while (rs.hasNext()) {
        final Vertex v = rs.next().getVertex().get();
        final long p = ((Number) v.get("pid")).longValue();
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "K")) { final long d = idOf.get(e.getIn()); pp.add(new long[] { p, d }); outPP.merge(p, 1L, Long::sum); din.merge(d, 1L, Long::sum); }
      }
    }
    final long[] pq = paths(pp); final long q2 = pq[0], q3 = pq[1];
    final String s0 = status(db);
    final long a1 = count(db, Q1), a2 = count(db, Q2), a3 = count(db, Q3);
    final boolean imm = a1 == pp.size() && a2 == q2 && a3 == q3 && degs(db, QDO).equals(outPP) && degs(db, QDI).equals(din);
    String s = s0; final long t0 = System.nanoTime();
    if (!mode.equals("OFF")) while (!s.equals("READY") && System.nanoTime() - t0 < 90_000_000_000L) { Thread.sleep(25); s = status(db); }
    else s = status(db);
    final boolean later = count(db, Q1) == pp.size() && count(db, Q2) == q2 && count(db, Q3) == q3 && degs(db, QDO).equals(outPP) && degs(db, QDI).equals(din);
    final boolean ok = imm && later && (mode.equals("OFF") || s.equals("READY"));
    System.out.printf("%s %-28s status %s->%s (%.0f ms) | edges %d q2 %d q3 %d | immediate %s, settled %s%s%n", ok ? "ok " : "BAD", step, s0, s, (System.nanoTime() - t0) / 1e6, pp.size(), q2, q3,
        imm ? "ok" : "WRONG " + a1 + "/" + a2 + "/" + a3, later ? "ok" : "WRONG", mode.equals("OFF") || s.equals("READY") ? "" : " STATUS NOT READY");
    return ok ? 0 : 1;
  }
}
