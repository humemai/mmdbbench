import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import java.util.concurrent.TimeUnit;

/**
 * A Graph Analytical View in UPDATE MODE SYNCHRONOUS, then edges added after it was built: between old vertices, to a
 * vertex created in an earlier transaction, and to a vertex created in the same transaction. Cypher count with the
 * view, then the same count after the view is dropped.
 *
 *   java SyncNewVertex <dbDir>
 */
public class SyncNewVertex {
  public static void main(String[] args) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE EDGE TYPE K");
      db.transaction(() -> {
        final MutableVertex a = db.newVertex("V").set("name", "a").save();
        final MutableVertex b = db.newVertex("V").set("name", "b").save();
        a.newEdge("K", b);
      });
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (K) UPDATE MODE SYNCHRONOUS");
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);
      report(db, "built, 1 edge a->b");

      db.transaction(() -> v(db, "b").newEdge("K", v(db, "a")));
      report(db, "+ b->a (old to old)");

      db.transaction(() -> db.newVertex("V").set("name", "c").save());
      report(db, "+ vertex c, no edge");

      db.transaction(() -> v(db, "a").newEdge("K", v(db, "c")));
      report(db, "+ a->c (c made in an earlier tx)");

      db.transaction(() -> {
        final MutableVertex d = db.newVertex("V").set("name", "d").save();
        v(db, "a").newEdge("K", d);
      });
      report(db, "+ vertex d and a->d in one tx");

      db.transaction(() -> v(db, "c").newEdge("K", v(db, "c")));
      report(db, "+ c->c (self-loop on new vertex)");

      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      report(db, "view dropped");
    }
  }

  static MutableVertex v(Database db, String name) {
    return db.query("sql", "SELECT FROM V WHERE name = ?", name).next().getVertex().get().modify();
  }

  static void report(Database db, String when) {
    final String q = "MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n";
    final Object n = db.query("opencypher", q).next().getProperty("n");
    final StringBuilder pairs = new StringBuilder();
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN x.name + '->' + y.name AS p ORDER BY p").stream()
        .forEach(r -> pairs.append(r.<String>getProperty("p")).append(' '));
    final long truth = db.query("sql", "SELECT count(*) AS n FROM K").next().<Number>getProperty("n").longValue();
    final String plan = db.query("opencypher", "EXPLAIN " + q).getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("");
    final boolean gav = plan.contains("GAV") || plan.contains("CSR") || plan.contains("Analytical");
    final String status = GraphAnalyticalViewRegistry.get(db, "g") == null ? "-" : String.valueOf(GraphAnalyticalViewRegistry.get(db, "g").getStatus());
    System.out.printf("RESULT %-36s view=%-6s gav=%-5s cypher count=%s | SELECT count(*) FROM K=%d | pairs: %s%n", when, status, gav, n, truth, pairs);
  }
}
