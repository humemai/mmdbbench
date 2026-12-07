// REMOVE WHEN: the newEdges missing-destination exception is filed or explained (2026-10-19).
// A unidirectional edge type and a destination vertex that was deleted: GraphEngine.newEdges, Vertex.newEdge by RID and
// SQL CREATE EDGE, each in its own transaction; the exception type, whether it is retryable, and what is stored after.
//   java MissingDest.java <dir>
import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import java.util.*;

public class MissingDest {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL").close();
    RID[] r = new RID[2];
    db.transaction(() -> { r[0] = db.newVertex("V").save().getIdentity(); r[1] = db.newVertex("V").save().getIdentity(); });
    db.transaction(() -> r[1].asVertex().delete());
    for (boolean bi : new boolean[] { true, false })
      run(db, "GraphEngine.newEdges(bidirectional=" + bi + ")", () -> ((DatabaseInternal) db).getGraphEngine().newEdges((VertexInternal) r[0].asVertex(), List.of(new GraphEngine.CreateEdgeOperation("U", r[1], new Object[0])), bi));
    run(db, "Vertex.newEdge(type, RID)", () -> r[0].asVertex().newEdge("U", r[1]));
    run(db, "SQL CREATE EDGE", () -> db.command("sql", "CREATE EDGE U FROM " + r[0] + " TO " + r[1]).close());
    long n; try (var rs = db.query("sql", "SELECT count(*) AS c FROM U")) { Object c = rs.next().getProperty("c"); n = ((Number) c).longValue(); }
    System.out.println("RESULT U records after all three: " + n);
    db.close();
  }
  static void run(Database db, String label, Runnable r) {
    try { db.begin(); r.run(); db.commit(); System.out.println("RESULT " + label + " -> committed"); }
    catch (Exception e) { if (db.isTransactionActive()) db.rollback();
      System.out.println("RESULT " + label + " -> " + e.getClass().getSimpleName() + " (retryable: " + (e instanceof NeedRetryException) + "): " + String.valueOf(e.getMessage()).replaceAll("\\s+", " ")); }
  }
}
