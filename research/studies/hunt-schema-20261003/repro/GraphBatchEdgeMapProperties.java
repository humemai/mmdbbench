import com.arcadedb.database.*;
import com.arcadedb.graph.*;

import java.util.LinkedHashMap;
import java.util.Map;

public class GraphBatchEdgeMapProperties {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE EDGE TYPE F");
      final RID[] v = new RID[6];
      db.transaction(() -> {
        for (int i = 0; i < 6; i++)
          v[i] = db.newVertex("N").set("id", i).save().getIdentity();
      });
      final Map<String, Object> props = new LinkedHashMap<>();
      props.put("weight", 5);
      props.put("label", "x");

      db.transaction(() -> db.lookupByRID(v[0], true).asVertex().modify().newEdge("E", v[1], props));
      try (GraphBatch batch = db.batch().build()) {
        batch.newEdge(v[2], "E", v[3], props);
      }
      try (GraphBatch batch = db.batch().build()) {
        batch.newEdge(v[4], "E", v[5], props);
        batch.newEdge(v[4], "F", v[5]); // an edge of a second type in the same batch
      }

      for (Edge e : db.lookupByRID(v[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
        System.out.println("Vertex.newEdge(\"E\", to, Map):         " + e.toMap(false));
      for (Edge e : db.lookupByRID(v[2], true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
        System.out.println("GraphBatch.newEdge(from, \"E\", to, Map): " + e.toMap(false));
      for (Edge e : db.lookupByRID(v[4], true).asVertex().getEdges(Vertex.DIRECTION.OUT, "E"))
        System.out.println("GraphBatch.newEdge(from, \"E\", to, Map), batch also holding an F edge: " + e.toMap(false));
    }
  }
}
