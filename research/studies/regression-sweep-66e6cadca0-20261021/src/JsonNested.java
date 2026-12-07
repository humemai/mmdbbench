// Targeted check 5 of the 66e6cadca0 sweep: Result.toJSON() of nodes, edges, paths inside maps and lists (the AlgoAstarWeight and ByteArrayInListToJson differences). REMOVE WHEN: the 2026-10-13 sweep is handed back.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
public class JsonNested {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("opencypher","CREATE (:City {name:'Paris'})-[:ROAD {km:480}]->(:City {name:'Lyon'})").close();
    String[] qs = {
      "MATCH (a:City)-[r:ROAD]->(b:City) RETURN a, r",
      "MATCH (a:City)-[r:ROAD]->(b:City) RETURN {x: a, y: [a, b], z: r} AS m",
      "MATCH (a:City)-[r:ROAD]->(b:City) RETURN [a, r] AS l",
      "MATCH p=(a:City)-[r:ROAD]->(b:City) RETURN p",
      "MATCH p=(a:City)-[r:ROAD]->(b:City) RETURN nodes(p) AS ns",
      "MATCH (a:City {name:'Paris'}),(b:City {name:'Lyon'}) CALL algo.dijkstra(a, b, 'ROAD', 'km', 'OUT') YIELD path RETURN path",
      "MATCH (a:City {name:'Paris'}),(b:City {name:'Lyon'}) CALL algo.dijkstra(a, b, 'ROAD', 'km', 'OUT') YIELD path UNWIND path AS v RETURN v",
    };
    for (String q : qs) {
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext()) System.out.println(q.substring(0, Math.min(60, q.length())) + " -> " + rs.next().toJSON());
      } catch (Exception e) { System.out.println(q + " -> " + e); }
    }
    System.exit(0);
  }
}
