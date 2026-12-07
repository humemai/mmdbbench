import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class DeleteNodeAndRels {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", """
        CREATE (n:N {id: 1}), (n)-[:R]->(:N {id: 2}), (n)-[:R]->(:N {id: 3}),
               (m:N {id: 4}), (m)-[:R]->(:N {id: 5})"""));

    // node 4 has one relationship, node 1 has two
    System.out.println(run(db, "MATCH (n:N {id: 4})-[r]-() DELETE r, n"));
    System.out.println(run(db, "MATCH (n:N {id: 1})-[r]-() DELETE r, n"));
    System.out.println(run(db, "MATCH (n:N {id: 1}) OPTIONAL MATCH (n)-[r]-() DELETE n, r"));
    System.out.println("left: " + run(db, "MATCH (n:N) OPTIONAL MATCH (n)-[r]->() RETURN n.id AS id, count(r) AS out ORDER BY id"));
    db.close();
  }

  static String run(Database db, String q) {
    List<String> out = new ArrayList<>();
    try {
      db.transaction(() -> {
        try (ResultSet rs = db.command("opencypher", q)) {
          rs.stream().forEach(r -> out.add(r.toJSON().toString()));
        }
      });
    } catch (Exception e) {
      return q + "  ->  " + e.getClass().getSimpleName() + ": " + e.getMessage();
    }
    return q + "  ->  " + out;
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
