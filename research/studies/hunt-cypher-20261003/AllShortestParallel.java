import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class AllShortestParallel {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    // two parallel R edges from 1 to 2, then one edge from 2 to 3
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:N {id: 1}), (b:N {id: 2}), (c:N {id: 3}),
               (a)-[:R {eid: 10}]->(b), (a)-[:R {eid: 11}]->(b), (b)-[:R {eid: 20}]->(c)"""));

    String[] queries = {
        "MATCH p = allShortestPaths((a:N {id: 1})-[*]->(c:N {id: 3})) RETURN [r IN relationships(p) | r.eid] AS rels",
        "MATCH p = allShortestPaths((a:N {id: 1})-[*]-(c:N {id: 3})) RETURN [r IN relationships(p) | r.eid] AS rels",
        "MATCH p = allShortestPaths((a:N {id: 1})-[*]->(c:N {id: 3})) RETURN count(DISTINCT p) AS distinctPaths, count(*) AS rows",
        "MATCH p = (a:N {id: 1})-[*2]->(c:N {id: 3}) RETURN [r IN relationships(p) | r.eid] AS rels" };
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
