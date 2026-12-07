import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.nio.file.Files;

public class MatchReverseEdgeType {
  public static void main(String[] args) throws Exception {
    Database db = new DatabaseFactory(Files.createTempDirectory("match").resolve("db").toString()).create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE VERTEX TYPE A EXTENDS V");
    db.command("sql", "CREATE VERTEX TYPE C EXTENDS V");
    db.command("sql", "CREATE EDGE TYPE R");
    db.command("sql", "CREATE EDGE TYPE R2");
    db.transaction(() -> {
      MutableVertex c1 = db.newVertex("C").set("id", 1).save();
      MutableVertex a2 = db.newVertex("A").set("id", 2).save();
      MutableVertex a3 = db.newVertex("A").set("id", 3).save();
      c1.newEdge("R2", a2).save(); // the only R2 edge: 1 -> 2
      c1.newEdge("R", a3).save();  // an R edge: 1 -> 3
    });
    String[] queries = {
        "MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){type: A, as: b} RETURN a.id AS a, b.id AS b, e.@type AS t",
        "MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){as: b} RETURN a.id AS a, b.id AS b, e.@type AS t" };
    for (String q : queries) {
      StringBuilder rows = new StringBuilder();
      try (ResultSet rs = db.query("sql", q)) {
        rs.stream().forEach(r -> rows.append(" (").append(r.<Object>getProperty("a")).append(", ").append(r.<Object>getProperty("b"))
            .append(", ").append(r.<Object>getProperty("t")).append(")"));
      }
      System.out.println(q + "\n  ->" + rows);
    }
    try (ResultSet rs = db.query("sql", "EXPLAIN " + queries[0])) {
      System.out.println(rs.next().<String>getProperty("executionPlanAsString"));
    }
    db.drop();
  }
}
