import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/** scratch probe behind the LightEdgeJoin issue: which join shapes over a LIGHTWEIGHT edge type answer 0, and the plan. */
public class LightJoinProbe {
  public static void main(final String[] args) throws Exception {
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/d");
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE S"); db.command("sql", "CREATE VERTEX TYPE T"); db.command("sql", "CREATE VERTEX TYPE U");
    db.command("sql", "CREATE EDGE TYPE E1 LIGHTWEIGHT"); db.command("sql", "CREATE EDGE TYPE E2 LIGHTWEIGHT"); db.command("sql", "CREATE EDGE TYPE E3");
    final Database d = db;
    db.transaction(() -> { for (int i = 0; i < 3; i++) { final MutableVertex s = d.newVertex("S").set("id", i).save(), t = d.newVertex("T").set("id", i).save(), u = d.newVertex("U").set("id", i).save();
      s.newLightEdge("E1", t); s.newLightEdge("E2", u); s.newEdge("E3", u); } });
    db.close(); final Database d2 = f.open(); db = d2;
    String[] qs = {
      "MATCH (s:S)-[:E1]->(t:T) MATCH (s)-[:E3]->(u:U) RETURN count(*) AS n",
      "MATCH (s:S)-[:E3]->(u:U) MATCH (s)-[:E1]->(t:T) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T) MATCH (s)-[:E2]->(u:U) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T) MATCH (s)-[:E1]->(t2:T) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T) MATCH (s)-[:E3]->(u:U) RETURN s.id AS n",
      "MATCH (s:S)-[:E1]->(t:T) MATCH (s)-[:E3]->(u:U) RETURN count(u) AS n",
      "MATCH (s:S)-[r:E1]->(t:T) MATCH (s)-[:E3]->(u:U) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T) WITH s MATCH (s)-[:E3]->(u:U) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T), (s)-[:E3]->(u:U) RETURN count(*) AS n",
      "MATCH (s:S)-[:E1]->(t:T), (s)-[:E3]->(u:U) RETURN count(u) AS n" };
    for (String q : qs) { String r; try (ResultSet rs = d2.query("opencypher", q)) { int rows = 0; Object v = null; while (rs.hasNext()) { v = rs.next().getProperty("n"); rows++; } r = rows + " rows, last " + v; } catch (Exception e) { r = "EXC " + e; }
      System.out.println(r + "  <= " + q); }
    try (ResultSet rs = d2.query("opencypher", "EXPLAIN " + qs[0])) { System.out.println(rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("")); }
    db.close(); System.exit(0);
  }
}
