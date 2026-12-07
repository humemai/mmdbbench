import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

// Extras for #8994 beyond the seven filed queries: null and other spellings in parentheses, double parentheses,
// NOT (null), and pattern predicates in WHERE that must keep working. Same printing as ParenthesizedLiteral.java.
public class Extra8994 {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (a:N {id: 1}), (:N {id: 2}), (:N {id: 3}), (a)-[:R]->(:M {id: 4})"));

    String[] queries = {
        "MATCH (n:N) WHERE (null) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (TRUE) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (False) RETURN n.id AS id ORDER BY id",
        "WITH 1 AS x WHERE ((true)) RETURN x",
        "WITH 1 AS x WHERE (true) AND (false) RETURN x",
        "WITH 1 AS x WHERE NOT (null) RETURN x",
        "MATCH (n:N) WHERE n.id = 1 OR (true) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (n.id > 1) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (n)-[:R]->() RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE NOT (n)-[:R]->() RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE (n)-[:R]->() AND (true) RETURN n.id AS id ORDER BY id",
        "RETURN (true) AS x, (null) AS y" };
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
