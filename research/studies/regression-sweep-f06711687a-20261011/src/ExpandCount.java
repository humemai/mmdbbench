import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/**
 * ExpandCount DBDIR [VERTICES DEGREE] (2026-10-10, bisect probe): the no-view Cypher expand path. GavAsyncReopen's "no view" 2-hop count and GavLsqbShape's "nogav"
 * times were 2 to 9 percent slower on 89100cb279 than on fd407f1bc0 in ab.py. This repro isolates it: one graph (default 30,000 vertices, degree 8, no view),
 * a 2-hop count and a 2-hop sum over a property, 3 warm-up runs and 9 timed runs each; the median of the timed runs is the figure.
 */
public class ExpandCount {
  static final String[][] Q = {
      { "2-hop count(*)", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n" },
      { "2-hop sum(c.pid)", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN sum(c.pid) AS n" },
      { "2-hop labelled a, b.pid > 0", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) WHERE b.pid > 0 RETURN count(*) AS n" } };

  public static void main(final String[] a) {
    final int nv = a.length > 1 ? Integer.parseInt(a[1]) : 30000, deg = a.length > 2 ? Integer.parseInt(a[2]) : 8;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + ", java " + System.getProperty("java.version") + ", " + nv + " vertices, degree " + deg);
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("P");
    db.getSchema().createEdgeType("K");
    final Random r = new Random(7);
    final List<RID> rid = new ArrayList<>();
    db.begin();
    for (int i = 0; i < nv; i++)
      rid.add(db.newVertex("P").set("pid", i).save().getIdentity());
    for (int i = 0; i < nv; i++)
      for (int k = 0; k < deg; k++)
        db.lookupByRID(rid.get(i), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get((i + 1 + r.nextInt(nv - 1)) % nv), true).asVertex());
    db.commit();
    for (final String[] q : Q) {
      long n = 0;
      for (int i = 0; i < 3; i++)
        n = run(db, q[1]);
      final double[] t = new double[9];
      for (int i = 0; i < t.length; i++) {
        final long t0 = System.nanoTime();
        n = run(db, q[1]);
        t[i] = (System.nanoTime() - t0) / 1e6;
      }
      Arrays.sort(t);
      System.out.printf("RESULT %-28s median %.1f ms (min %.1f ms) answer %d%n", q[0], t[4], t[0], n);
    }
    db.close();
    System.exit(0);
  }

  static long run(final Database db, final String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }
}
