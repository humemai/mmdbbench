import com.arcadedb.database.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class ProbeGav2 {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher",
        "CREATE (a:P {id: 1, y: 1}), (b:P {id: 2, y: 1}), (c:P {id: 3, y: 2}), (d:Q {id: 4, y: 2}), (a)-[:T]->(b), (a)-[:T]->(c), (a)-[:T]->(d), (c)-[:T]->(b)"));
    final String[] qs = { "MATCH (x {id: 1})-[:T]->(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[:T]->(y) WHERE y.y = 1 RETURN y.id AS id ORDER BY id",
        "MATCH (x)-[:T]->(y {y: 1}) WHERE x.id = 1 RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[:T]->(y {y: 1, id: 2}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[r:T]->(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})<-[:T]-(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[:T]-(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-->(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[:T]->(y {y: 1})-[:T]->(z) RETURN y.id AS id, z.id AS z ORDER BY id",
        "MATCH (x)-[:T]->(y {y: 1}) RETURN count(*) AS c",
        "MATCH (x)-[:T]->(y {y: 1}) RETURN x.id AS x, y.id AS id ORDER BY x, id" };
    final Map<String, String> before = new LinkedHashMap<>();
    for (String q : qs)
      before.put(q, run(db, q));
    db.command("sql", a.length > 1 ? a[1].replace('_', ' ') : "CREATE GRAPH ANALYTICAL VIEW g");
    try (ResultSet rs = db.query("opencypher", "EXPLAIN MATCH (x {id: 1})-[:T]->(y {y: 1}) RETURN y.id AS id")) { while (rs.hasNext()) System.out.println("EXPLAIN " + rs.next().toJSON()); }
    final GraphAnalyticalView v = GraphAnalyticalViewRegistry.get(db, "g");
    System.out.println("view ready: " + v.awaitReady(60, TimeUnit.SECONDS));
    for (String q : qs) {
      final String after = run(db, q);
      System.out.println((after.equals(before.get(q)) ? "same " : "DIFF ") + q + "\n    no view:   " + before.get(q) + "\n    with view: " + after);
    }
    db.close();
  }

  static String run(Database db, String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      while (rs.hasNext())
        out.add(rs.next().toJSON().toString());
    } catch (Exception e) {
      out.add("ERR " + e);
    }
    return out.toString();
  }
}
