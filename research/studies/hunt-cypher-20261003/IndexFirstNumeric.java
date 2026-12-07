import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class IndexFirstNumeric {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    String[] queries = {
        "MATCH (n:A {x: 3}) RETURN n.id AS id",
        "MATCH (n:A) WHERE n.x = 3 RETURN n.id AS id",
        "MATCH (n:A) WHERE n.x IN [3] RETURN n.id AS id",
        "MATCH (n:A) WHERE n.x = 7.0 RETURN n.id AS id",
        "MERGE (n:A {x: 3}) ON CREATE SET n.id = 99 RETURN n.id AS id",
        "MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id" };
    for (boolean index : new boolean[] { false, true }) {
      Database db = fresh(args[0] + (index ? "-index" : "-noindex"));
      if (index)
        db.command("opencypher", "CREATE INDEX FOR (n:A) ON (n.x)"); // created before any A exists
      db.transaction(() -> db.command("opencypher", "CREATE (:A {id: 1, x: 3.0}), (:A {id: 2, x: 7})"));
      System.out.println(index ? "-- CREATE INDEX FOR (n:A) ON (n.x) first, then the data" : "-- no index");
      for (String q : queries)
        System.out.println(q + "  ->  " + rows(db, q));
      db.close();
    }
  }

  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    db.transaction(() -> {
      try (ResultSet rs = db.command("opencypher", q)) {
        rs.stream().forEach(r -> out.add(r.toJSON().toString()));
      }
    });
    return out;
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
