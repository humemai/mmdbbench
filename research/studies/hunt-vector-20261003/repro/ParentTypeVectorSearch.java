import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ParentTypeVectorSearch {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE Embedding");
    db.command("sql", "CREATE PROPERTY Embedding.name STRING");
    db.command("sql", "CREATE PROPERTY Embedding.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Embedding (vector) LSM_VECTOR METADATA { \"dimensions\": 2, \"similarity\": \"EUCLIDEAN\" }");
    db.command("sql", "CREATE VERTEX TYPE EmbeddingImage EXTENDS Embedding");
    db.command("sql", "CREATE VERTEX TYPE EmbeddingText EXTENDS Embedding");

    db.transaction(() -> {
      db.newVertex("Embedding").set("name", "parent", "vector", new float[] { 0.5f, 0.5f }).save();
      db.newVertex("EmbeddingImage").set("name", "image1", "vector", new float[] { 0.9f, 0.1f }).save();
      db.newVertex("EmbeddingImage").set("name", "image2", "vector", new float[] { 0.8f, 0.2f }).save();
      db.newVertex("EmbeddingText").set("name", "text1", "vector", new float[] { 0.2f, 0.8f }).save();
      db.newVertex("EmbeddingText").set("name", "text2", "vector", new float[] { 0.1f, 0.9f }).save();
    });

    float[] query = { 1.0f, 0.0f };
    System.out.println("SELECT FROM Embedding: " + names(db.query("sql", "SELECT name FROM Embedding ORDER BY name")));
    for (String type : List.of("Embedding", "EmbeddingImage", "EmbeddingText"))
      System.out.println("SQL    vectorNeighbors('" + type + "[vector]', [1, 0], 5): "
          + names(db.query("sql", "SELECT name FROM (SELECT expand(vectorNeighbors('" + type + "[vector]', ?, 5)))", query)));
    System.out.println("Cypher db.index.vector.queryNodes('Embedding[vector]', 5, [1, 0]): "
        + names(db.query("opencypher", "CALL db.index.vector.queryNodes('Embedding[vector]', 5, $v) YIELD node RETURN node.name AS name",
        Map.of("v", query))));
    db.close();
  }

  static List<String> names(ResultSet rs) {
    List<String> out = new ArrayList<>();
    while (rs.hasNext())
      out.add(rs.next().getProperty("name"));
    return out;
  }
}
