import com.arcadedb.database.*; import com.arcadedb.query.sql.executor.*; import java.nio.file.*;
/** openCypher: undirected pattern over a self-loop.  Neo4j returns 1 row; expected 1. */
public class Cand3 {
  public static void main(String[] a) throws Exception {
    Path d = Files.createTempDirectory("c3"); DatabaseFactory f = new DatabaseFactory(d.resolve("db").toString()); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE EDGE TYPE R3");
    db.begin(); var x = db.newVertex("A").set("id", 1).save(); x.newEdge("R3", x).save(); db.commit();
    for (String s : new String[] {"MATCH (a:A)-[:R3]-(b:A) RETURN count(*) AS c", "MATCH (a:A)-[:R3]-(b) RETURN count(*) AS c", "MATCH (a)-[r:R3]-(b) RETURN count(*) AS c"}) {
      try (ResultSet rs = db.query("opencypher", s)) { System.out.println(com.arcadedb.Constants.getVersion().split(" ")[0] + " " + rs.next().getProperty("c") + " (expected 1)   " + s); }
    }
    db.close(); System.exit(0);
  }
}
