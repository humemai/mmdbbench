import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.file.Files;

public class MatchDepthPrefetch {
  public static void main(String[] args) throws Exception {
    Database db = new DatabaseFactory(Files.createTempDirectory("match").resolve("db").toString()).create();
    db.command("sql", "CREATE VERTEX TYPE A");
    db.command("sql", "CREATE VERTEX TYPE C");
    db.command("sql", "CREATE EDGE TYPE R");
    db.transaction(() -> {
      MutableVertex a1 = db.newVertex("A").set("id", 1).save();
      MutableVertex c2 = db.newVertex("C").set("id", 2).save();
      a1.newEdge("R", c2).save(); // 1 -> 2, one hop
    });
    String[] queries = {
        "MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2)} RETURN a.id AS a, b.id AS b",
        "MATCH {type: A, as: a}.out('R'){as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id AS a, b.id AS b",
        "MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id AS a, b.id AS b",
        "MATCH {type: A, as: a}.out('R'){type: C, as: b, maxDepth: 2, where: ($depth >= 1)} RETURN a.id AS a, b.id AS b" };
    for (String q : queries) {
      StringBuilder rows = new StringBuilder();
      try (ResultSet rs = db.query("sql", q)) {
        rs.stream().forEach(r -> rows.append(" (").append(r.<Object>getProperty("a")).append(", ").append(r.<Object>getProperty("b")).append(")"));
      }
      System.out.println(q + "\n  ->" + rows);
    }
    try (ResultSet rs = db.query("sql", "EXPLAIN " + queries[2])) {
      System.out.println(rs.next().<String>getProperty("executionPlanAsString"));
    }
    db.drop();
  }
}
