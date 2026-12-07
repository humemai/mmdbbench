import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/** GavAsyncReopen DBDIR: ASYNCHRONOUS view built, closed, reopened: is the restored view used? Times the 2-hop count 5 times in each
 *  state (fresh build, restored from gav-g.csr, dropped and rebuilt), prints the view row and the plan text. */
public class GavAsyncReopen {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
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
    wait(db);
    probe(db, "fresh build");
    db.close();
    db = f.open();
    wait(db);
    probe(db, "restored from disk");
    final long w0 = System.nanoTime();
    for (int i = 0; i < 40; i++) {
      Thread.sleep(1500);
      final long t0 = System.nanoTime();
      try (ResultSet rs = db.query("opencypher", Q)) { rs.next(); }
      final double ms = (System.nanoTime() - t0) / 1e6;
      String row;
      try (ResultSet rs = db.query("sql", "SELECT nodeCount, edgeCount, status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { row = rs.next().toJSON().toString(); }
      System.out.printf("RESULT restored, %.1f s after the first probe: query %.0f ms, %s%n", (System.nanoTime() - w0) / 1e9, ms, row);
      if (ms < 800) break;
    }
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE ASYNCHRONOUS");
    wait(db);
    probe(db, "dropped and rebuilt in the reopened session");
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    probe(db, "no view");
    db.close();
  }
  static void wait(Database db) throws Exception {
    for (int i = 0; i < 600; i++) {
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) {
        if (rs.hasNext() && "READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) return;
      }
      Thread.sleep(100);
    }
  }
  static void probe(Database db, String label) {
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews")) {
      while (rs.hasNext()) System.out.println("RESULT " + label + " view row: " + rs.next().toJSON());
    }
    final StringBuilder t = new StringBuilder();
    for (int i = 0; i < 5; i++) {
      final long t0 = System.nanoTime();
      try (ResultSet rs = db.query("opencypher", Q)) { rs.next(); }
      t.append(String.format("%.0f ", (System.nanoTime() - t0) / 1e6));
    }
    System.out.println("RESULT " + label + " 2-hop ms x5: " + t);
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + Q)) {
      System.out.println("RESULT " + label + " plan: " + rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2).replace("\n", " | ")).orElse("-"));
    }
  }
}
