import com.arcadedb.database.*;
import com.arcadedb.graph.*;

public class ProbeByteMixed {
  public static void main(String[] args) {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE EDGE TYPE F");
      db.command("sql", "CREATE EDGE TYPE E_BYTE");
      db.command("sql", "CREATE PROPERTY E_BYTE.p BYTE");
      final RID[] v = new RID[2];
      db.transaction(() -> { v[0] = db.newVertex("N").save().getIdentity(); v[1] = db.newVertex("N").save().getIdentity(); });
      try (GraphBatch b = db.batch().build()) {
        b.newEdge(v[0], "E_BYTE", v[1], "p", 12);
        b.newEdge(v[0], "F", v[1]);
      }
      for (Edge e : db.lookupByRID(v[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT))
        System.out.println(e.getTypeName() + " " + e.toMap(false));
    } catch (Exception e) { e.printStackTrace(System.out); }
  }
}
