import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

// Extra8997: next to #8997. The same DELETE without an outer transaction (the PR keeps the step's own transaction open while
// a vertex is pending), a node still connected at the end (must fail and delete nothing, with and without an outer
// transaction), DETACH DELETE, and DELETE with RETURN.
public class Extra8997 {
  static Database db;

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    int i = 0;
    for (final boolean outer : new boolean[] { true, false }) {
      final String mode = outer ? "in db.transaction()" : "no outer transaction";
      fresh(args[0] + "-" + (i++));
      System.out.println("[" + mode + "] " + run("MATCH (n:N {id: 1})-[r]-() DELETE r, n", outer));
      System.out.println("[" + mode + "]   left: " + left());
      fresh(args[0] + "-" + (i++));
      System.out.println("[" + mode + "] " + run("MATCH (n:N {id: 1})-[r]->(m:N {id: 2}) DELETE r, n", outer));
      System.out.println("[" + mode + "]   left: " + left());
      fresh(args[0] + "-" + (i++));
      System.out.println("[" + mode + "] " + run("MATCH (n:N {id: 1})-[r]-(m) DELETE r, n RETURN m.id AS m ORDER BY m", outer));
      System.out.println("[" + mode + "]   left: " + left());
      fresh(args[0] + "-" + (i++));
      System.out.println("[" + mode + "] " + run("MATCH (n:N {id: 1}) DETACH DELETE n", outer));
      System.out.println("[" + mode + "]   left: " + left());
    }
  }

  static void fresh(final String path) {
    if (db != null)
      db.close();
    final DatabaseFactory factory = new DatabaseFactory(path);
    db = factory.create();
    db.transaction(() -> db.command("opencypher", "CREATE (n:N {id: 1}), (n)-[:R]->(:N {id: 2}), (n)-[:R]->(:N {id: 3}), (:N {id: 4})-[:R]->(n)"));
  }

  static String left() {
    final List<String> out = new ArrayList<>();
    db.query("opencypher", "MATCH (n:N) OPTIONAL MATCH (n)-[r]->() RETURN n.id AS id, count(r) AS out ORDER BY id")
        .forEachRemaining(r -> out.add(r.getProperty("id") + ":" + r.getProperty("out")));
    return out + ", transaction active " + db.isTransactionActive();
  }

  static String run(final String q, final boolean outer) {
    final List<String> out = new ArrayList<>();
    try {
      if (outer)
        db.transaction(() -> {
          try (ResultSet rs = db.command("opencypher", q)) {
            rs.stream().forEach(r -> out.add(r.toJSON().toString()));
          }
        });
      else
        try (ResultSet rs = db.command("opencypher", q)) {
          rs.stream().forEach(r -> out.add(r.toJSON().toString()));
        }
    } catch (Exception e) {
      if (db.isTransactionActive())
        db.rollback();
      return q + "  ->  " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get();
    }
    return q + "  ->  " + out;
  }
}
