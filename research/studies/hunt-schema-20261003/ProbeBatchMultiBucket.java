import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;

public class ProbeBatchMultiBucket {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getBuildNumber());
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE EDGE TYPE E1");
      db.command("sql", "CREATE EDGE TYPE E2");
      db.command("sql", "CREATE PROPERTY E1.w INTEGER");
      final RID[] v = new RID[2];
      db.transaction(() -> { v[0] = db.newVertex("N").save().getIdentity(); v[1] = db.newVertex("N").save().getIdentity(); });
      final Map<String, Object> m = new LinkedHashMap<>(); m.put("w", 5);
      try (GraphBatch b = db.batch().build()) {
        b.newEdge(v[0], "E1", v[1], m);              // two edge types in one flush: per-edge fallback
        b.newEdge(v[0], "E2", v[1], "x", 1);
        b.newEdge(v[0], "E1", v[1], "w", null, "q", "z");

      }
      for (Edge e : db.lookupByRID(v[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT))
        System.out.println(e.getTypeName() + " " + e.toMap(false));
    } catch (Exception e) { System.out.println("ERR " + e); }
  }
}
