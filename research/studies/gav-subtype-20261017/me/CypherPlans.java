// REMOVE WHEN: the #10213 check on main is posted. The graph of Gav.java (V, W EXTENDS V; E, F EXTENDS E) with a SYNCHRONOUS view, and the
// PROFILE text of the four openCypher counts, to see whether the view serves them on main after #10212 and #10219.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import java.nio.file.Files;

public class CypherPlans {
  public static void main(String[] a) throws Exception {
    Database db = new DatabaseFactory(Files.createTempDirectory("gav").resolve("db").toString()).create();
    for (String s : new String[] { "CREATE VERTEX TYPE V", "CREATE VERTEX TYPE W EXTENDS V", "CREATE EDGE TYPE E", "CREATE EDGE TYPE F EXTENDS E",
        "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.x INTEGER" })
      db.command("sql", s);
    db.transaction(() -> {
      for (int i = 1; i <= 4; i++) db.command("sql", "CREATE VERTEX V SET id=" + i + ", x=" + (i % 2));
      for (int i = 5; i <= 6; i++) db.command("sql", "CREATE VERTEX W SET id=" + i + ", x=1");
      String[][] ed = { { "E", "1", "2" }, { "E", "2", "5" }, { "E", "5", "3" }, { "E", "3", "4" }, { "F", "2", "3" }, { "F", "5", "6" }, { "E", "6", "1" } };
      for (String[] e : ed)
        db.command("sql", "CREATE EDGE " + e[0] + " FROM (SELECT FROM V WHERE id=" + e[1] + ") TO (SELECT FROM V WHERE id=" + e[2] + ")");
    });
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (E) UPDATE MODE SYNCHRONOUS");
    for (int i = 0; i < 100; i++) {
      try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf((Object) rs.next().getProperty("status")))) break; }
      Thread.sleep(100);
    }
    String[] qs = { "MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS n", "MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) WHERE b.x = 1 RETURN count(*) AS n",
        "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS n", "MATCH ()-[r:E]->() RETURN count(r) AS n" };
    for (String q : qs) {
      long n; try (ResultSet rs = db.query("opencypher", q)) { n = ((Number) rs.next().getProperty("n")).longValue(); }
      StringBuilder p = new StringBuilder(); try (ResultSet rs = db.query("opencypher", "PROFILE " + q)) { while (rs.hasNext()) rs.next(); rs.getExecutionPlan().ifPresent(ep -> p.append(ep.prettyPrint(0, 2))); }
      String t = p.toString().replaceAll("\\s+", " ");
      System.out.println("Q " + q + " -> " + n + "\n  mentions view/CSR: " + (t.toLowerCase().contains("analytical") || t.contains("CSR")) + "\n  " + t.substring(0, Math.min(700, t.length())));
    }
    db.drop();
  }
}
