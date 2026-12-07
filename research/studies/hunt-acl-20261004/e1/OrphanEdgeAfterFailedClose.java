import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.ResultSet;

public class OrphanEdgeAfterFailedClose {
  public static void main(String[] args) throws Exception {
    final DatabaseFactory factory = new DatabaseFactory(args[0] + "/orphan");
    if (factory.exists()) factory.open().drop();
    final Database db = factory.create();
    db.getSchema().createVertexType("V");
    db.getSchema().createEdgeType("E");
    final RID[] ids = new RID[1];
    db.transaction(() -> { ids[0] = db.newVertex("V").save().getIdentity(); });
    final RID missingTarget = new RID(ids[0].getBucketId(), 99999);   // a position that holds no record

    try (GraphBatch batch = db.batch().build()) {
      batch.newEdge(ids[0], "E", missingTarget);
    } catch (Exception e) {
      System.out.println("batch failed: " + e.getClass().getName() + ": " + e.getMessage());
    }

    final Vertex v = ids[0].asVertex();
    int out = 0;
    for (var it = v.getEdges(Vertex.DIRECTION.OUT).iterator(); it.hasNext(); it.next()) out++;
    System.out.println("source vertex out edges (traversal): " + out);
    System.out.println("countType(E): " + db.countType("E", true));
    ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM E");
    System.out.println("SELECT count(*) FROM E: " + rs.next().getProperty("n"));
    db.close();
    factory.close();
  }
}
