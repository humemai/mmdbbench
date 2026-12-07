import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import java.util.concurrent.TimeUnit;

/**
 * SQL in() / inE() / both() over a UNIDIRECTIONAL edge type, before and after a Graph Analytical View exists, and after
 * it is dropped. One edge a -U-> b.
 *
 *   java UnidirInView <dbDir>
 */
public class UnidirInView {
  public static void main(String[] args) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
      db.transaction(() -> {
        final MutableVertex a = db.newVertex("V").set("name", "a").save();
        final MutableVertex b = db.newVertex("V").set("name", "b").save();
        a.newEdge("U", b);
      });
      print(db, "no view");
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (U)");
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);
      print(db, "with view");
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      print(db, "view dropped");
    }
  }

  static void print(Database db, String when) {
    final Vertex b = db.query("sql", "SELECT FROM V WHERE name = 'b'").next().getVertex().get();
    long api = 0;
    for (Vertex ignored : b.getVertices(Vertex.DIRECTION.IN, "U"))
      api++;
    System.out.printf("RESULT %-12s in('U') %s, inE('U') %s, both('U') %s, out('U') of a %s, API getVertices(IN) %d, Cypher (b)<-[:U]-() %s%n", when,
        one(db, "SELECT in('U').size() AS n FROM V WHERE name = 'b'"), one(db, "SELECT inE('U').size() AS n FROM V WHERE name = 'b'"),
        one(db, "SELECT both('U').size() AS n FROM V WHERE name = 'b'"), one(db, "SELECT out('U').size() AS n FROM V WHERE name = 'a'"), api,
        db.query("opencypher", "MATCH (b:V {name: 'b'})<-[:U]-(a) RETURN count(*) AS n").next().getProperty("n"));
  }

  static Object one(Database db, String sql) {
    return db.query("sql", sql).next().getProperty("n");
  }
}
