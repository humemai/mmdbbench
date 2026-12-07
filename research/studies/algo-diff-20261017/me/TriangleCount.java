// REMOVE WHEN: the triangleCount candidate of 2026-10-17 is filed or dropped.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.*;

/** TriangleCount DIR: algo.triangleCount on small graphs that are not simple; prints triangles per vertex uid. */
public class TriangleCount {
  static void run(String dir, String name, int n, int[][] edges) {
    final DatabaseFactory f = new DatabaseFactory(new File(dir, name).getPath());
    if (f.exists()) f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("V"); db.getSchema().createEdgeType("E1");
    db.transaction(() -> {
      final MutableVertex[] v = new MutableVertex[n];
      for (int i = 0; i < n; i++) v[i] = db.newVertex("V").set("uid", i).save();
      for (int[] e : edges) v[e[0]].newEdge("E1", v[e[1]]);
    });
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "CALL algo.triangleCount('E1') YIELD node, triangles RETURN node.uid AS u, triangles ORDER BY u")) {
      while (rs.hasNext()) { final var r = rs.next(); out.add(r.getProperty("u") + ":" + r.getProperty("triangles")); }
    }
    final StringBuilder es = new StringBuilder();
    for (int[] e : edges) es.append(e[0]).append("->").append(e[1]).append(" ");
    System.out.println("RESULT " + name + " | edges " + es.toString().trim() + " | triangles per uid " + out);
    db.drop();
  }
  public static void main(String[] a) {
    run(a[0], "self-loop", 1, new int[][] { { 0, 0 } });
    run(a[0], "triangle", 3, new int[][] { { 0, 1 }, { 1, 2 }, { 2, 0 } });
    run(a[0], "triangle-parallel-edge", 3, new int[][] { { 0, 1 }, { 0, 1 }, { 1, 2 }, { 2, 0 } });
    run(a[0], "triangle-reciprocal-edge", 3, new int[][] { { 0, 1 }, { 1, 0 }, { 1, 2 }, { 2, 0 } });
    run(a[0], "triangle-plus-self-loop", 3, new int[][] { { 0, 1 }, { 1, 2 }, { 2, 0 }, { 0, 0 } });
    System.exit(0);
  }
}
