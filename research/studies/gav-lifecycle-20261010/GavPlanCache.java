import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/** GavPlanCache DBDIR (2026-10-10, for lvca's explanation on #9587): a query that runs while an ASYNCHRONOUS view is rebuilding after a
 *  write is planned without the view; does the plan stay in use after the view turns READY? Times the 2-hop count: with the view READY,
 *  3 runs right after a write (view BUILDING), then 5 runs once READY. A second database repeats it with the first query only after READY. */
public class GavPlanCache {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    for (final boolean early : new boolean[] { true, false }) {
      final DatabaseFactory f = new DatabaseFactory(a[0] + "/" + (early ? "early" : "late"));
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.getSchema().createVertexType("P");
      db.getSchema().createEdgeType("K");
      final Random r = new Random(7);
      final int nv = 50000, deg = 8;
      final List<RID> rid = new ArrayList<>();
      db.begin();
      for (int i = 0; i < nv; i++) rid.add(db.newVertex("P").set("pid", i).save().getIdentity());
      for (int i = 0; i < nv; i++) for (int k = 0; k < deg; k++)
        db.lookupByRID(rid.get(i), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get((i + 1 + r.nextInt(nv - 1)) % nv), true).asVertex());
      db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE ASYNCHRONOUS");
      waitReady(db);
      System.out.println("RESULT " + (early ? "query during rebuild" : "query only after READY") + ": view READY, 3 warm runs " + times(db, 3));
      db.transaction(() -> db.lookupByRID(rid.get(0), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get(1), true).asVertex()));
      if (early) System.out.println("RESULT   right after a write (status " + status(db) + "): " + times(db, 3));
      waitReady(db);
      System.out.println("RESULT   after READY again: " + times(db, 6));
      db.close();
    }
    System.exit(0);
  }
  static String status(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; }
  }
  static void waitReady(Database db) throws Exception {
    for (int i = 0; i < 600 && !status(db).equals("READY"); i++) Thread.sleep(100);
  }
  static String times(Database db, int n) {
    final StringBuilder t = new StringBuilder();
    for (int i = 0; i < n; i++) {
      final long t0 = System.nanoTime();
      try (ResultSet rs = db.query("opencypher", Q)) { rs.next(); }
      t.append(String.format("%.0f ", (System.nanoTime() - t0) / 1e6));
    }
    return t.toString().trim() + " ms";
  }
}
