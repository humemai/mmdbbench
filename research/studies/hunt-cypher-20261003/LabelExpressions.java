import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class LabelExpressions {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", """
        CREATE (a:A {id: 1}), (b:B {id: 2}), (c:A:B {id: 3}), (d {id: 4}), (e:C {id: 5}),
               (a)-[:R]->(b), (a)-[:S]->(c), (b)-[:T]->(d), (c)-[:R]->(e)"""));

    String[] queries = {
        "MATCH (n:!A) RETURN n.id AS id ORDER BY id",
        "MATCH (n) WHERE n:!A RETURN n.id AS id ORDER BY id",
        "MATCH (n:%) RETURN n.id AS id ORDER BY id",
        "MATCH (n:!%) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A&!B) RETURN n.id AS id ORDER BY id",
        "MATCH (n:(A|C)&!B) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A|!B) RETURN n.id AS id ORDER BY id",
        "MATCH ()-[r:!R]->() RETURN type(r) AS t ORDER BY t",
        "MATCH ()-[r]->() WHERE r:!R RETURN type(r) AS t ORDER BY t",
        "MATCH ()-[r:!R&!S]->() RETURN type(r) AS t ORDER BY t" };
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
