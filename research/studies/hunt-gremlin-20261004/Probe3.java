import com.arcadedb.database.Database;
import com.arcadedb.gremlin.ArcadeGraph;
import com.arcadedb.query.sql.executor.ResultSet;
import java.math.BigInteger;
public class Probe3 {
  public static void main(String[] a) throws Exception {
    java.util.logging.LogManager.getLogManager().reset();
    ArcadeGraph graph = ArcadeGraph.open(a[0] + "/probe3");
    Database db = (Database) graph.getDatabase();
    db.getSchema().createVertexType("Fresh");
    db.transaction(() -> db.newVertex("Fresh").set("i", 1).set("big", new BigInteger("12345678901234567890")).save());
    try (ResultSet rs = db.query("sql", "SELECT big, big.type() AS t FROM Fresh")) { var r = rs.next(); Object v = r.getProperty("big"); System.out.println("Document API, first value of a fresh type: " + v + " " + v.getClass().getSimpleName() + " type()=" + r.getProperty("t")); }
    System.out.println("schema properties of Fresh: " + db.getSchema().getType("Fresh").getPropertyNames());
    db.getSchema().createVertexType("Fresh2");
    graph.addVertex(com.arcadedb.gremlin.ArcadeGraph.class.getName().isEmpty() ? null : org.apache.tinkerpop.gremlin.structure.T.label, "Fresh2", "big", new BigInteger("12345678901234567890"));
    graph.tx().commit();
    try (ResultSet rs = db.query("sql", "SELECT big, big.type() AS t FROM Fresh2")) { var r = rs.next(); Object v = r.getProperty("big"); System.out.println("Gremlin addV, first value of a fresh type: " + v + " " + v.getClass().getSimpleName() + " type()=" + r.getProperty("t")); }
    System.out.println("schema properties of Fresh2: " + db.getSchema().getType("Fresh2").getPropertyNames());
    graph.close(); System.exit(0);
  }
}
