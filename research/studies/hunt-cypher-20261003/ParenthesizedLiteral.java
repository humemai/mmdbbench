import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class ParenthesizedLiteral {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1}), (:N {id: 2}), (:N {id: 3})"));

    String[] queries = {
        "WITH 1 AS x WHERE (true) RETURN x",
        "WITH 1 AS x WHERE NOT (true) RETURN x",
        "WITH 1 AS x WHERE NOT (false) RETURN x",
        "MATCH (n:N) WITH n WHERE n.id > 1 AND (true) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WITH n WHERE n.id > 1 AND true RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE n.id > 1 AND (true) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (n.id = 1) OR (false) RETURN n.id AS id ORDER BY id" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static String rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage();
    }
    return out.toString();
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
