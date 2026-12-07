// REMOVE WHEN: the commits-during-BUILDING finding (fuzz candidate A, 2026-10-19; cf. closed #8378) is filed or ruled out, and verified on its fix.
// A base graph of n P vertices on a ring of K edges (regular), then CREATE GRAPH ANALYTICAL VIEW ... SYNCHRONOUS|ASYNCHRONOUS
// and, without waiting, k committed transactions, each adding one vertex and one K edge to vertex 0; then await READY and
// compare the view-served counts with the records, again after a reopen.   java GavBuildRace.java <dir> <mode> <n> <k> <plain|reuse>  (reuse: each transaction first deletes vertex j+1, so the new vertex can take a freed slot)
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.TimeUnit;

public class GavBuildRace {
  static long cnt(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("c")).longValue(); } }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; int n = Integer.parseInt(a[2]), k = Integer.parseInt(a[3]); boolean reuse = a[4].equals("reuse");
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " n=" + n + " k=" + k + " " + a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K");
    RID[] r = new RID[n];
    for (int i = 0; i < n; ) { db.begin(); for (int b = 0; b < 20_000 && i < n; b++, i++) r[i] = db.newVertex("P").set("id", (long) i).save().getIdentity(); db.commit(); }
    for (int i = 0; i < n; ) { db.begin(); for (int b = 0; b < 20_000 && i < n; b++, i++) r[i].asVertex().newEdge("K", r[(i + 1) % n]).save(); db.commit(); }
    long t0 = System.nanoTime();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (K) PROPERTIES (id) UPDATE MODE " + mode).close();
    GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "gav");
    System.out.printf("RESULT CREATE returned after %.0f ms, status %s%n", (System.nanoTime() - t0) / 1e6, v.getStatus());
    int during = 0;
    for (int j = 0; j < k; j++) {
      boolean building = !v.isReady();
      db.begin(); if (reuse) r[j + 1].asVertex().delete(); MutableVertex x = db.newVertex("P").set("id", (long) (n + j)).save(); x.newEdge("K", r[0]).save(); db.commit();
      if (building) during++;
    }
    System.out.println("RESULT " + k + " transactions committed, " + during + " of them while the view was not READY");
    if (!v.awaitReady(300, TimeUnit.SECONDS)) throw new IllegalStateException("view not ready");
    System.out.printf("RESULT READY after %.0f ms from CREATE%n", (System.nanoTime() - t0) / 1e6); Thread.sleep(2000);
    String qe = "MATCH ()-[e:K]->() RETURN count(e) AS c", qd = "MATCH (x:P)-[:K]->(y:P) WHERE y.id = 0 RETURN count(x) AS c";
    long expE = 0; for (var it = db.iterateType("P", false); it.hasNext(); ) expE += it.next().asVertex().countEdges(Vertex.DIRECTION.OUT, "K"); long expD = r[0].asVertex().countEdges(Vertex.DIRECTION.IN, "K");
    System.out.println("RESULT expected from the records: edges " + expE + ", into id 0 " + expD);
    for (String phase : new String[] { "after READY", "after reopen" }) {
      if (phase.equals("after reopen")) { db.close(); db = f.open(); GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(300, TimeUnit.SECONDS); Thread.sleep(2000); }
      long e = cnt(db, qe), d = cnt(db, qd);
      System.out.println("RESULT " + phase + " | " + qe + " -> " + e + (e == expE ? "" : "   WRONG, expected " + expE) + " | " + qd + " -> " + d + (d == expD ? "" : "   WRONG, expected " + expD));
    }
    db.close();
    System.out.println("RESULT DONE");
  }
}
