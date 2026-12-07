import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;

/** algo.graphSummary on a four-vertex graph: A-B and B-C are connected, D has no edge at all. Usage: java AlgoGraphSummary DB_ROOT. */
public class AlgoGraphSummary {
  static void summary(Database db, String label, String call) {
    try (ResultSet rs = db.query("opencypher", call + " YIELD nodeCount, edgeCount, avgDegree, maxDegree, minDegree, density, isolatedNodes, selfLoops RETURN *")) {
      System.out.println("  " + label + " -> " + rs.next().toJSON());
    }
  }

  public static void main(String[] args) {
    System.out.println("java " + System.getProperty("java.version") + ", " + Constants.getRawVersion());
    DatabaseFactory f = new DatabaseFactory(new File(args[0], "summary").getPath());
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.getSchema().createVertexType("Person");
    db.getSchema().createEdgeType("KNOWS");
    db.transaction(() -> {
      MutableVertex a = db.newVertex("Person").set("name", "A").save();
      MutableVertex b = db.newVertex("Person").set("name", "B").save();
      MutableVertex c = db.newVertex("Person").set("name", "C").save();
      db.newVertex("Person").set("name", "D").save();
      a.newEdge("KNOWS", b).save();
      b.newEdge("KNOWS", c).save();
    });
    System.out.println("graph: A-[KNOWS]->B-[KNOWS]->C and an unconnected D. By hand: 4 vertices, 2 edges, degrees A=1 B=2 C=1 D=0,");
    System.out.println("so maxDegree 2, minDegree 0, avgDegree 2E/V = 1.0, isolatedNodes 1 (D), density 2E/(V(V-1)) = 0.3333");
    summary(db, "algo.graphSummary('KNOWS', 'Person')", "CALL algo.graphSummary('KNOWS', 'Person')");
    summary(db, "algo.graphSummary()                ", "CALL algo.graphSummary()");
    try (ResultSet rs = db.query("opencypher", "MATCH (p:Person) OPTIONAL MATCH (p)-[r:KNOWS]-() WITH p, count(r) AS degree RETURN p.name AS name, degree ORDER BY name")) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        var r = rs.next();
        sb.append(r.<String>getProperty("name")).append('=').append(r.<Object>getProperty("degree")).append(' ');
      }
      System.out.println("  degrees from MATCH (p)-[r:KNOWS]-() -> " + sb.toString().trim());
    }
    db.close();
    f.open().drop();
    System.exit(0);
  }
}
