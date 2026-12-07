import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

/** A pattern that names the same node at both ends, with a grouping key and count(*), counts every edge of the node instead of its self-loops.
 *  Three nodes: 0 has a self-loop and an edge to 1, 1 has an edge to 2, 2 has a self-loop. Expected answer (Neo4j, LadybugDB, and the
 *  same query without the shortcut): node 0 -> 1, node 2 -> 1. REMOVE WHEN: the issue is filed and fixed. */
public class SameVarGroupedCount {
  static void q(Database db, String text) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", text)) { while (rs.hasNext()) rows.add(rs.next().toJSON().toString()); }
    Collections.sort(rows);
    System.out.println("Q " + text + "\n  -> " + rows);
  }
  static void explain(Database db, String text) {
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + text)) {
      String plan = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("(no plan)");
      System.out.println("PLAN " + text + "\n" + plan.lines().map(l -> "  | " + l).reduce((x, y) -> x + "\n" + y).orElse(""));
    }
  }
  public static void main(String[] a) {
    String dir = a[0];
    DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists()) f.open().drop();
    try (Database db = f.create()) {
      db.command("sql", "CREATE VERTEX TYPE N");
      db.command("sql", "CREATE PROPERTY N.id LONG");
      db.command("sql", "CREATE EDGE TYPE R");
      db.transaction(() -> {
        MutableVertex[] v = new MutableVertex[3];
        for (int i = 0; i < 3; i++) v[i] = db.newVertex("N").set("id", (long) i).save();
        v[0].newEdge("R", v[0]); v[0].newEdge("R", v[1]); v[1].newEdge("R", v[2]); v[2].newEdge("R", v[2]);
      });
      System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
      String bad = "MATCH (a:N)-[:R]->(a) RETURN a.id AS id, count(*) AS n";
      q(db, bad);
      explain(db, bad);
      q(db, "MATCH (a:N)-[:R]->(a) RETURN a.id AS id, count(*) AS n ORDER BY id");
      q(db, "MATCH (a:N)<-[:R]-(a) RETURN a.id AS id, count(*) AS n");
      q(db, "MATCH (a:N)-[:R]->(a) RETURN a.id AS id");
      q(db, "MATCH (a:N)-[:R]->(a) RETURN count(*) AS n");
      q(db, "MATCH (a:N)-[:R]->(a) WITH a RETURN a.id AS id, count(*) AS n");
      q(db, "MATCH (a:N)-[:R]->(b) WHERE a = b RETURN a.id AS id, count(*) AS n");
      q(db, "MATCH (a:N)-[r:R]->(a) RETURN a.id AS id, count(r) AS n");
      q(db, "MATCH (a:N)-[:R]->(a) RETURN a.id AS id, sum(1) AS n");
    }
  }
}
