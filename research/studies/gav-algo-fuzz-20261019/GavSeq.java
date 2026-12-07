// REMOVE WHEN: the Graph Analytical View transient null node in algo.* right after commits that follow an edge-property update (background compaction) is filed and verified on its fix.
// each commit is followed by polling algo.wcc for 1 s.
// java GavSeq.java <dir> <SYNCHRONOUS|ASYNCHRONOUS> <repeats> <padVertices> <stepMask> ; replays the reduced seed-286 sequence; RESULT lines only; ends with RESULT DONE.
// steps: bit0 = update ep of the base edge, bit1 = edge K v3->v1, bit2 = (v0 gets edge L from v2, v0 deleted), bit3 = (v4,v5 created, v2 deleted), bit4 = (edge L v5->v1, edge K v1->v4, v5 deleted, v6 created)
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavSeq {
  static List<String> q(Database db) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL algo.wcc(['K','L']) YIELD node, componentId RETURN id(node) AS n")) { while (rs.hasNext()) out.add(String.valueOf(rs.next().<Object>getProperty("n"))); } catch (Throwable e) { out.add("EXC " + e); }
    return out;
  }
  static Vertex nv(Database db, long id) { return db.newVertex("P").set("id", id).save(); }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; int reps = Integer.parseInt(a[2]), pad = Integer.parseInt(a[3]), mask = Integer.parseInt(a[4]);
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " pad=" + pad + " mask=" + mask);
    int bad = 0, badAfter = 0; String sample = "";
    for (int r = 0; r < reps; r++) {
      DatabaseFactory f = new DatabaseFactory(a[0] + "/db"); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE K"); db.command("sql", "CREATE EDGE TYPE L");
      db.begin(); for (int i = 0; i < pad; i++) db.newVertex("Q").set("id", (long) i).save(); db.commit();
      db.begin(); Vertex v0 = nv(db, 0), v1 = nv(db, 1), v2 = nv(db, 2), v3 = nv(db, 3); Edge e0 = v0.newEdge("L", v3).set("ep", 7L).save(); db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (K, L) PROPERTIES (id) EDGE PROPERTIES (ep) UPDATE MODE " + mode).close(); GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(120, TimeUnit.SECONDS);
      boolean wrongHere = false; int step = 0; Vertex v4 = null, v5 = null;
      for (int s = 0; s < 5 && !wrongHere; s++) {
        if ((mask & (1 << s)) == 0) continue;
        db.begin();
        switch (s) {
          case 0 -> e0.modify().set("ep", 5L).save();
          case 1 -> v3.newEdge("K", v1).set("ep", 5L).save();
          case 2 -> { v2.newEdge("L", v0); v0.delete(); }
          case 3 -> { v4 = nv(db, 1); v2.delete(); v5 = nv(db, 1); }
          case 4 -> { if (v5 != null) v5.newEdge("L", v1); if (v4 != null) v1.newEdge("K", v4).set("ep", 7L).save(); if (v5 != null) v5.delete(); nv(db, 4); }
        }
        db.commit();
        long live = db.countType("P", true) + db.countType("Q", true); List<String> x1 = q(db); long until = System.currentTimeMillis() + 1000; boolean w = false;
        while (true) { w = x1.contains("null") || x1.size() != live || x1.get(0).startsWith("EXC"); if (w || System.currentTimeMillis() > until) break; Thread.sleep(3); x1 = q(db); }
        if (w) { wrongHere = true; bad++; if (sample.isEmpty()) sample = "afterStep=" + s + " rows=" + x1.size() + " expected=" + live + " nulls=" + Collections.frequency(x1, "null");
          Thread.sleep(1500); List<String> x2 = q(db); if (x2.contains("null") || x2.size() != live) badAfter++; }
      }
      db.drop();
    }
    System.out.println("RESULT wrong=" + bad + "/" + reps + " stillWrongAfter1.5s=" + badAfter + " sample=" + sample);
    System.out.println("RESULT DONE");
  }
}
