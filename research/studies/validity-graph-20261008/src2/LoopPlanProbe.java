import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/** scratch: plans of the comma-pattern and partitioned-triangle texts on the self-loop graphs. */
public class LoopPlanProbe {
  public static void main(final String[] args) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/d");
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE E");
    final Database d = db;
    db.transaction(() -> { final MutableVertex a = d.newVertex("P").set("id", 1).save(), b = d.newVertex("P").set("id", 2).save(), c = d.newVertex("P").set("id", 3).save();
      a.newEdge("E", b); b.newEdge("E", c); a.newEdge("E", c); b.newEdge("E", b); });
    db.close(); final Database d2 = f.open();
    String[] qs = { "MATCH (a:P)-[:E]->(b:P)-[:E]->(c:P), (a)-[:E]->(c) RETURN count(*) AS n", "MATCH (a:P)-[:E]->(b:P)-[:E]->(c:P), (a)-[:E]->(c) RETURN count(a) AS n",
      "MATCH (a:P)-[:E]->(b:P)-[:E]->(c:P) WHERE (a)-[:E]->(c) RETURN count(*) AS n" };
    for (String q : qs) { try (ResultSet rs = d2.query("opencypher", q)) { System.out.println(rs.next().getProperty("n") + " <= " + q); }
      try (ResultSet rs = d2.query("opencypher", "EXPLAIN " + q)) { System.out.println(rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("")); } }
    d2.close(); System.exit(0);
  }
}
