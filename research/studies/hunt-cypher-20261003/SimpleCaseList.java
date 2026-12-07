import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class SimpleCaseList {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1, tags: []}), (:N {id: 2, tags: ['a']}), (:N {id: 3, tags: ['a', 'b']})"));

    String[] queries = {
        "MATCH (n:N) RETURN n.id AS id, CASE n.tags WHEN [] THEN 'empty' WHEN ['a'] THEN 'just a' ELSE 'other' END AS simple ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, CASE WHEN n.tags = [] THEN 'empty' WHEN n.tags = ['a'] THEN 'just a' ELSE 'other' END AS generic ORDER BY id",
        "RETURN CASE [1, 2] WHEN [1, 2] THEN 'match' ELSE 'no match' END AS r",
        "WITH [1, 2] AS w RETURN CASE [1, 2] WHEN w THEN 'match' ELSE 'no match' END AS r",
        "RETURN CASE {k: 1} WHEN {k: 1} THEN 'match' ELSE 'no match' END AS r" };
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
