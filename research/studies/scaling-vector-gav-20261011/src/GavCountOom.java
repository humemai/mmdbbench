import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * GavCountOom DBDIR VERTICES DEGREE: a plain count(*) over a 2-hop pattern served by a Graph Analytical View (GAVFusedChain) needs heap in proportion to the number of PATHS
 * (VERTICES * DEGREE^2), not to the graph. Builds a random graph (no self loops), creates the view, prints the plan, runs the count once and checks it against a Java oracle.
 * Run it with -Xmx set low (for example 300000 10 with -Xmx1400m: OutOfMemoryError; the same graph with -Xmx2000m: ok, 30,000,000 paths).
 */
public class GavCountOom {
  public static void main(String[] a) throws Exception {
    final int nv = Integer.parseInt(a[1]), deg = Integer.parseInt(a[2]);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version")
        + ", maxHeap_MB " + (Runtime.getRuntime().maxMemory() >> 20) + ", vertices " + nv + ", degree " + deg + ", paths " + (long) nv * deg * deg);
    Random r = new Random(7);
    int[] dst = new int[nv * deg];
    for (int i = 0; i < nv; i++) for (int k = 0; k < deg; k++) dst[i * deg + k] = (i + 1 + r.nextInt(nv - 1)) % nv;
    Database db = new DatabaseFactory(a[0] + "/d").create();
    db.getSchema().createVertexType("P");
    db.getSchema().createEdgeType("K");
    RID[] rid = new RID[nv];
    try (GraphBatch gb = db.batch().withBatchSize(50000).withCommitEvery(50000).withWAL(false).build()) {
      for (int s = 0; s < nv; s += 50000) {
        Object[][] rows = new Object[Math.min(nv, s + 50000) - s][];
        for (int i = 0; i < rows.length; i++) rows[i] = new Object[] { "pid", s + i };
        System.arraycopy(gb.createVertices("P", rows), 0, rid, s, rows.length);
      }
      for (int i = 0; i < nv; i++) for (int k = 0; k < deg; k++) gb.newEdge(rid[i], "K", rid[dst[i * deg + k]]);
    }
    rid = null;
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE SYNCHRONOUS");
    while (true) {
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; }
      Thread.sleep(20);
    }
    final String q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) { System.out.println(rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("-")); }
    long expected = 0;
    final int[] outdeg = new int[nv]; Arrays.fill(outdeg, deg);
    for (int e = 0; e < nv * deg; e++) expected += outdeg[dst[e]];
    final long t0 = System.nanoTime();
    try (ResultSet rs = db.query("opencypher", q)) {
      long got = ((Number) rs.next().getProperty("n")).longValue();
      System.out.printf(Locale.ROOT, "count(*) = %d, expected %d, %s, %.0f ms, live heap after: %d MB%n", got, expected, got == expected ? "OK" : "WRONG", (System.nanoTime() - t0) / 1e6,
          (Runtime.getRuntime().totalMemory() - Runtime.getRuntime().freeMemory()) >> 20);
    } catch (Throwable t) {
      Throwable c = t; while (c.getCause() != null) c = c.getCause();
      System.out.printf(Locale.ROOT, "QUERY FAILED after %.0f ms: %s%n", (System.nanoTime() - t0) / 1e6, c);
    }
    System.exit(0);
  }
}
