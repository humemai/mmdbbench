import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

/**
 * Supplement to the filed AllShortestParallel repro (#8995), not filed: parallel relationships on both hops
 * (2 x 2 = 4 paths), relationships pointing both ways under an undirected pattern, the singular shortestPath
 * (one row), and the RETURN allShortestPaths(...) expression form that PR #9120 also changed.
 * Graph: 1 -R10-> 2, 1 -R11-> 2, 2 -R20-> 3 (the filed graph), plus 4 -R40-> 5, 4 -R41-> 5, 5 -R50-> 6, 5 -R51-> 6,
 * and 7 -R70-> 8, 8 -R71-> 7, 8 -R80-> 9.
 */
public class Extra8995 {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:N {id: 1}), (b:N {id: 2}), (c:N {id: 3}),
               (a)-[:R {eid: 10}]->(b), (a)-[:R {eid: 11}]->(b), (b)-[:R {eid: 20}]->(c),
               (d:N {id: 4}), (e:N {id: 5}), (f:N {id: 6}),
               (d)-[:R {eid: 40}]->(e), (d)-[:R {eid: 41}]->(e), (e)-[:R {eid: 50}]->(f), (e)-[:R {eid: 51}]->(f),
               (g:N {id: 7}), (h:N {id: 8}), (i:N {id: 9}),
               (g)-[:R {eid: 70}]->(h), (h)-[:R {eid: 71}]->(g), (h)-[:R {eid: 80}]->(i)"""));

    String[] queries = {
        "MATCH p = allShortestPaths((a:N {id: 4})-[*]->(c:N {id: 6})) RETURN [r IN relationships(p) | r.eid] AS rels ORDER BY rels",
        "MATCH p = allShortestPaths((a:N {id: 4})-[*]->(c:N {id: 6})) RETURN count(DISTINCT p) AS distinctPaths, count(*) AS rows",
        "MATCH p = allShortestPaths((a:N {id: 7})-[*]-(c:N {id: 9})) RETURN [r IN relationships(p) | r.eid] AS rels ORDER BY rels",
        "MATCH p = allShortestPaths((a:N {id: 1})-[:R*]->(c:N {id: 3})) RETURN [r IN relationships(p) | r.eid] AS rels ORDER BY rels",
        "MATCH p = allShortestPaths((a:N {id: 1})-[*]->(c:N {id: 3})) WHERE all(r IN relationships(p) WHERE r.eid > 0) RETURN [r IN relationships(p) | r.eid] AS rels ORDER BY rels",
        "MATCH p = shortestPath((a:N {id: 1})-[*]->(c:N {id: 3})) RETURN count(*) AS rows, collect(size(relationships(p))) AS lens",
        "MATCH (a:N {id: 1}), (c:N {id: 3}) RETURN size(allShortestPaths((a)-[*]->(c))) AS paths" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    } catch (Exception e) {
      String m = e.getClass().getSimpleName() + ": " + e.getMessage();
      int i = m.indexOf('\n');
      out.add("ERROR " + (i < 0 ? m : m.substring(0, i)));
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
