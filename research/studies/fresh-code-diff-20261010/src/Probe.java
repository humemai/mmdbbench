// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
public class Probe {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0] + "/p"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.getSchema().createVertexType("P"); db.getSchema().createEdgeType("K");
    db.transaction(() -> { MutableVertex[] v = new MutableVertex[5]; for (int i=0;i<5;i++) v[i]=db.newVertex("P").set("pid",(long)i).save();
      for (int i=0;i<5;i++) v[i].newEdge("K", v[(i+1)%5]).save(); });
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE SYNCHRONOUS");
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews")) { while (rs.hasNext()) System.out.println(rs.next().toJSON()); }
    for (String q : new String[]{"MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n", "MATCH (a:P)-[:K]->(b:P) RETURN a.pid AS p, count(*) AS d"})
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) { while (rs.hasNext()) System.out.println(rs.next().toJSON()); }
    db.close();
  }
}
