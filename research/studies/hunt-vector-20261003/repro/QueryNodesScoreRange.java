import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class QueryNodesScoreRange {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String similarity : List.of("COSINE", "DOT_PRODUCT", "EUCLIDEAN")) {
      String type = "N" + similarity.charAt(0);
      db.command("sql", "CREATE VERTEX TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
      db.command("sql", "CREATE PROPERTY " + type + ".vector ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON " + type + " (vector) LSM_VECTOR METADATA { \"dimensions\": 2, \"similarity\": \"" + similarity + "\" }");
      db.transaction(() -> {
        db.newVertex(type).set("name", "same", "vector", new float[] { 1f, 0f }).save();
        db.newVertex(type).set("name", "orthogonal", "vector", new float[] { 0f, 1f }).save();
        db.newVertex(type).set("name", "opposite", "vector", new float[] { -1f, 0f }).save();
      });
      List<String> rows = new ArrayList<>();
      ResultSet rs = db.query("opencypher", "CALL db.index.vector.queryNodes('" + type + "[vector]', 3, $v) YIELD node, score RETURN node.name AS name, score",
          Map.of("v", new float[] { 1f, 0f }));
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add(r.getProperty("name") + " " + r.getProperty("score"));
      }
      System.out.println(similarity + ", query [1, 0], unit vectors: " + rows);
    }
    db.close();
  }
}
