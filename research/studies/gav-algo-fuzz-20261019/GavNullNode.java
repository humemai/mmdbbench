// REMOVE WHEN: the Graph Analytical View null/stale node in algo.* results after an edge created and its vertex deleted in one transaction (algo fuzz, 2026-10-19) is filed and verified on its fix.
// java GavNullNode.java <dir> <SYNCHRONOUS|ASYNCHRONOUS|none> ; per variant, prints algo.scc node ids (RID or null) at 0, 100, 500, 1500 ms after the commit. RESULT lines only; ends with RESULT DONE.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavNullNode {
  static String scc(Database db) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL algo.scc() YIELD node, componentId RETURN id(node) AS n")) { while (rs.hasNext()) out.add(String.valueOf(rs.next().<Object>getProperty("n"))); } catch (Throwable e) { return "EXC " + e.getClass().getSimpleName(); }
    Collections.sort(out); return out.toString();
  }
  public static void main(String[] a) throws Exception {
    String mode = a[1];
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode);
    for (String variant : new String[]{"edge-to-deleted", "self-loop-deleted", "edge-then-deleted-edge", "edge-to-deleted-no-other-vertex-props", "control-edge-then-delete-next-tx"}) {
      DatabaseFactory f = new DatabaseFactory(a[0] + "/" + variant); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K");
      if (!mode.equals("none")) { db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (K) PROPERTIES (id) UPDATE MODE " + mode).close(); GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS); }
      db.begin(); var x = db.newVertex("P").set("id", 1L).save(); var y = db.newVertex("P").set("id", 2L).save(); var z = db.newVertex("P").set("id", 3L).save(); db.commit();
      db.begin();
      switch (variant) {
        case "edge-to-deleted" -> { x.newEdge("K", y); y.delete(); }
        case "self-loop-deleted" -> { y.newEdge("K", y); y.delete(); }
        case "edge-then-deleted-edge" -> { var e = x.newEdge("K", y); e.delete(); y.delete(); }
        case "edge-to-deleted-no-other-vertex-props" -> { x.newEdge("K", y); x.newEdge("K", z); y.delete(); }
        default -> { x.newEdge("K", y); }
      }
      db.commit();
      if (variant.startsWith("control")) { db.begin(); y.delete(); db.commit(); }
      StringBuilder sb = new StringBuilder("RESULT " + variant + ":");
      long t0 = System.currentTimeMillis();
      for (long wait : new long[]{0, 100, 500, 1500}) { long left = wait - (System.currentTimeMillis() - t0); if (left > 0) Thread.sleep(left); sb.append("  +").append(wait).append("ms ").append(scc(db)); }
      System.out.println(sb);
      db.drop();
    }
    System.out.println("RESULT DONE");
  }
}
