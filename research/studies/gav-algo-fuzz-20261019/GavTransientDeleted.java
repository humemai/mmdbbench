// REMOVE WHEN: the Graph Analytical View transient deleted-vertex bug (seed 286 reduction, 2026-10-19) is fixed or reported and verified.
// java GavTransientDeleted.java <dir> <repeats>   [-Dpad=20000 -Dmode=SYNCHRONOUS|ASYNCHRONOUS -Dpause=ms (sleep before the query) -Dquery=wcc|scc|count]
// Fresh database per repeat: P vertices a,b; view; tx1 deletes b and creates c (c reuses b's slot); tx2 creates edge c->a and deletes c; then ONE view query.
// Fails when the answer still contains the deleted vertex (null-node row / extra row); a second query 1.5 s later is right (transient).
import com.arcadedb.database.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.TimeUnit;

public class GavTransientDeleted {
  static Database db;
  static int[] query(String q) {   // {rows, nullNodes}
    int rows = 0, nul = 0;
    String cy = q.equals("count") ? "MATCH (n) RETURN id(n) AS n" : "CALL algo." + q + "() YIELD node, componentId RETURN id(node) AS n, componentId AS c";
    try (ResultSet rs = db.query("opencypher", cy)) { while (rs.hasNext()) { rows++; if (rs.next().getProperty("n") == null) nul++; } }
    return new int[]{rows, nul};
  }
  public static void main(String[] a) throws Exception {
    String dir = a[0]; int reps = Integer.parseInt(a[1]); int pad = Integer.getInteger("pad", 20000); String mode = System.getProperty("mode", "SYNCHRONOUS");
    int pause = Integer.getInteger("pause", 0); String q = System.getProperty("query", "wcc");
    int bad = 0, persistent = 0;
    for (int rep = 0; rep < reps; rep++) {
      DatabaseFactory f = new DatabaseFactory(dir + "/r" + rep); if (f.exists()) f.open().drop(); db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE K"); db.command("sql", "CREATE EDGE TYPE L");
      db.begin(); for (int i = 0; i < pad; i++) db.newVertex("Q").set("id", (long) i).save();
      RID va = db.newVertex("P").set("id", 1L).set("w", 0.5).set("s", "a").save().getIdentity(), vb = db.newVertex("P").set("id", 2L).set("w", 0.5).set("s", "a").save().getIdentity(); db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id, w, s) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close();
      GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS);
      db.begin(); vb.asVertex().delete(); RID vc = db.newVertex("P").set("id", 3L).set("w", 0.5).set("s", "a").save().getIdentity(); db.commit(); // delete + create in ONE tx
      db.begin(); vc.asVertex().newEdge("L", va).save(); vc.asVertex().delete(); db.commit();
      if (pause > 0) Thread.sleep(pause);
      int expect = pad + 1; int[] r = query(q);
      if (r[0] != expect || r[1] > 0) { bad++; Thread.sleep(1500); int[] r2 = query(q); boolean pers = r2[0] != expect || r2[1] > 0; if (pers) persistent++;
        if (bad <= 2) System.out.println("RESULT rep " + rep + " first: rows=" + r[0] + " nullNodes=" + r[1] + " expected=" + expect + " | after 1.5 s: rows=" + r2[0] + " nullNodes=" + r2[1] + (pers ? " PERSISTENT" : "")); }
      db.drop();
    }
    System.out.println("RESULT SUMMARY failed=" + bad + "/" + reps + " persistent=" + persistent + " pad=" + pad + " mode=" + mode + " pause=" + pause + " query=" + q + " java=" + System.getProperty("java.version"));
    System.out.println("RESULT DONE");
  }
}
