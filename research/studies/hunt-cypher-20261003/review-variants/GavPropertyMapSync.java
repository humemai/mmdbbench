import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.olap.GraphAnalyticalViewRegistry;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public class GavPropertyMapSync {
  public static void main(String[] args) throws Exception {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:P {id: 1, y: 1}), (b:P {id: 2, y: 1}), (c:P {id: 3, y: 2}), (d:Q {id: 4, y: 2}),
               (a)-[:T]->(b), (a)-[:T]->(c), (a)-[:T]->(d), (c)-[:T]->(b)"""));

    String[] queries = {
        "MATCH (x {id: 1})-[:T]->(y {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x {id: 1})-[:T]->(y:P {y: 1}) RETURN y.id AS id ORDER BY id",
        "MATCH (x:P)-[:T]->(y {y: 1}) RETURN count(*) AS c",
        "MATCH (x:P) OPTIONAL MATCH (x)-[:T]->(y {y: 1}) RETURN x.id AS x, y.id AS y ORDER BY x, y",
        "MATCH (x {id: 1})-[:T]->(y) WHERE y.y = 1 RETURN y.id AS id ORDER BY id" };

    System.out.println("-- without a view");
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));

    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g PROPERTIES (y, id) UPDATE MODE SYNCHRONOUS");
    GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);

    System.out.println("-- with CREATE GRAPH ANALYTICAL VIEW g PROPERTIES (y, id) UPDATE MODE SYNCHRONOUS");
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    }
    return out;
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
