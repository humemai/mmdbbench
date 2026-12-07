import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;

/** algo.astar next to algo.dijkstra on the same three-city graph (the shape of the example in the graph algorithms reference). Usage: java AlgoAstarWeight DB_ROOT. */
public class AlgoAstarWeight {
  static void run(Database db, String label, String query) {
    try (ResultSet rs = db.query("opencypher", query)) {
      int rows = 0;
      while (rs.hasNext()) {
        System.out.println("  " + label + " -> " + rs.next().toJSON());
        rows++;
      }
      if (rows == 0)
        System.out.println("  " + label + " -> no rows");
    } catch (Exception e) {
      System.out.println("  " + label + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }

  public static void main(String[] args) {
    System.out.println("java " + System.getProperty("java.version") + ", " + Constants.getRawVersion());
    DatabaseFactory factory = new DatabaseFactory(new File(args[0], "astar").getPath());
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.getSchema().createVertexType("City");
    db.getSchema().createEdgeType("ROAD");
    db.transaction(() -> {
      MutableVertex rome = db.newVertex("City").set("name", "Rome", "lat", 41.9, "lon", 12.5).save();
      MutableVertex milan = db.newVertex("City").set("name", "Milan", "lat", 45.5, "lon", 9.2).save();
      MutableVertex paris = db.newVertex("City").set("name", "Paris", "lat", 48.9, "lon", 2.4).save();
      rome.newEdge("ROAD", milan, "km", 480.0).save();
      milan.newEdge("ROAD", paris, "km", 850.0).save();
    });
    String m = "MATCH (src:City {name:'Rome'}), (dst:City {name:'Paris'}) ";
    run(db, "algo.dijkstra(src, dst, 'ROAD', 'km', 'OUT')     ", m + "CALL algo.dijkstra(src, dst, 'ROAD', 'km', 'OUT') YIELD path, weight RETURN weight, size(path.nodes) AS nodes");
    run(db, "algo.astar(src, dst, 'ROAD', 'km')              ", m + "CALL algo.astar(src, dst, 'ROAD', 'km') YIELD path, weight RETURN weight, size(path.nodes) AS nodes");
    run(db, "algo.astar(src, dst, 'ROAD', 'km', 'lat', 'lon')", m + "CALL algo.astar(src, dst, 'ROAD', 'km', 'lat', 'lon') YIELD path, weight RETURN weight, size(path.nodes) AS nodes");
    run(db, "algo.bellmanford(src, dst, 'ROAD', 'km')        ", m + "CALL algo.bellmanford(src, dst, 'ROAD', 'km') YIELD path, weight, negativeCycle RETURN weight, size(path.nodes) AS nodes");
    run(db, "path of dijkstra, relationships and length      ", m + "CALL algo.dijkstra(src, dst, 'ROAD', 'km', 'OUT') YIELD path RETURN size(path.relationships) AS rels, length(path) AS len, size(nodes(path)) AS nodesFn");
    run(db, "path of astar, relationships and length         ", m + "CALL algo.astar(src, dst, 'ROAD', 'km') YIELD path RETURN size(path.relationships) AS rels, length(path) AS len, size(nodes(path)) AS nodesFn");
    run(db, "path of bellmanford, relationships and length   ", m + "CALL algo.bellmanford(src, dst, 'ROAD', 'km') YIELD path RETURN size(path.relationships) AS rels, length(path) AS len, size(nodes(path)) AS nodesFn");
    run(db, "UNWIND path of dijkstra                         ", m + "CALL algo.dijkstra(src, dst, 'ROAD', 'km', 'OUT') YIELD path UNWIND path AS v RETURN v");
    run(db, "path[0] of dijkstra                             ", m + "CALL algo.dijkstra(src, dst, 'ROAD', 'km', 'OUT') YIELD path RETURN path[0] AS first");
    run(db, "algo.dijkstra from Paris to Rome, default       ", "MATCH (src:City {name:'Paris'}), (dst:City {name:'Rome'}) CALL algo.dijkstra(src, dst, 'ROAD', 'km') YIELD weight RETURN weight");
    run(db, "algo.astar from Paris to Rome, default          ", "MATCH (src:City {name:'Paris'}), (dst:City {name:'Rome'}) CALL algo.astar(src, dst, 'ROAD', 'km') YIELD weight RETURN weight");
    db.close();
    factory.open().drop();
    System.exit(0);
  }
}
