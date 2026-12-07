import com.arcadedb.database.*;
import com.arcadedb.graph.*;

public class GraphBatchNullEdgeProperty {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE EDGE TYPE F");
      db.command("sql", "CREATE PROPERTY E.weight INTEGER");
      db.command("sql", "CREATE PROPERTY E.since LONG");
      db.command("sql", "CREATE PROPERTY E.label STRING");
      final RID[] v = new RID[6];
      db.transaction(() -> {
        for (int i = 0; i < 6; i++)
          v[i] = db.newVertex("N").set("id", i).save().getIdentity();
      });

      // the same three edges through Vertex.newEdge() and through GraphBatch.newEdge()
      db.transaction(() -> {
        final MutableVertex a = db.lookupByRID(v[0], true).asVertex().modify();
        a.newEdge("E", v[1], "weight", null, "note", "hello");
        a.newEdge("E", v[1], "since", null, "weight", 7);
        a.newEdge("E", v[1], "weight", 7, "label", null);
      });
      try (GraphBatch batch = db.batch().build()) {
        batch.newEdge(v[2], "E", v[3], "weight", null, "note", "hello");
        batch.newEdge(v[2], "E", v[3], "since", null, "weight", 7);
        batch.newEdge(v[2], "E", v[3], "weight", 7, "label", null);
      }
      try (GraphBatch batch = db.batch().build()) {
        batch.newEdge(v[4], "E", v[5], "weight", null, "note", "hello");
        batch.newEdge(v[4], "E", v[5], "since", null, "weight", 7);
        batch.newEdge(v[4], "E", v[5], "weight", 7, "label", null);
        batch.newEdge(v[4], "F", v[5]); // an edge of a second type in the same batch
      }

      for (int from : new int[] { 0, 2, 4 }) {
        System.out.println(from == 0 ? "Vertex.newEdge():" : from == 2 ? "GraphBatch.newEdge():" : "GraphBatch.newEdge(), batch also holding an F edge:");
        for (Edge e : db.lookupByRID(v[from], true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E")) {
          final StringBuilder sb = new StringBuilder("  ");
          for (String p : e.getPropertyNames()) {
            Object val;
            try {
              val = e.get(p);
            } catch (Exception ex) {
              val = ex.getClass().getSimpleName();
            }
            sb.append(p).append('=').append(val).append(val == null ? "" : " (" + val.getClass().getSimpleName() + ")").append("  ");
          }
          System.out.println(sb);
        }
      }
    }
  }
}
