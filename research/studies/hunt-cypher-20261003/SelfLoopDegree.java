import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class SelfLoopDegree {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    // node 1: an R self-loop and an R edge to node 2; node 3: an R self-loop and an S edge to node 2
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:N {id: 1}), (b:N {id: 2}), (c:N {id: 3}),
               (a)-[:R]->(a), (a)-[:R]->(b), (c)-[:R]->(c), (c)-[:S]->(b)"""));

    String[] queries = {
        "MATCH (n:N)-[:R]-(m) RETURN n.id AS id, m.id AS m ORDER BY id, m",
        "MATCH (n:N)-[:R]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N)-[r]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N) OPTIONAL MATCH (n)-[:R]-(m) WITH n, count(m) AS c RETURN n.id AS id, c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { (n)-[:R]-() } AS c ORDER BY id",
        "MATCH (n:N) WHERE COUNT { (n)-[:R]-() } = 2 RETURN n.id AS id ORDER BY id",
        "MATCH (n:N)-[:R]-(m) WITH n, m RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, size([(n)-[:R]-() | 1]) AS c ORDER BY id" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> out.add(r.toJSON().toString()));
    }
    return out;
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
