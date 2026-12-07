import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import java.util.concurrent.TimeUnit;

/**
 * Synchronous view; delete things after it is built, then create new ones, and check edge counts with the view.
 *   java SyncReuse <dbDir> scenario
 *   scenario 1: delete an edge, then add a new edge
 *   scenario 2: delete a vertex (with its edges), then add a vertex and an edge to it
 *   scenario 3: delete a vertex and add a vertex plus an edge to it in the same tx
 */
public class SyncReuse {
  public static void main(String[] args) throws Exception {
    final int sc = Integer.parseInt(args[1]);
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + " scenario " + sc);
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE EDGE TYPE K");
      db.transaction(() -> {
        final MutableVertex a = db.newVertex("V").set("name", "a").save();
        final MutableVertex b = db.newVertex("V").set("name", "b").save();
        final MutableVertex c = db.newVertex("V").set("name", "c").save();
        a.newEdge("K", b);
        b.newEdge("K", c);
        c.newEdge("K", a);
      });
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (K) UPDATE MODE SYNCHRONOUS");
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);
      report(db, "built a->b b->c c->a");
      if (sc == 1) {
        db.transaction(() -> db.query("sql", "SELECT FROM K").next().getEdge().get().delete());
        report(db, "deleted one edge");
        db.transaction(() -> System.out.println("RESULT new edge rid " + v(db, "b").newEdge("K", v(db, "a")).getIdentity()));
        report(db, "+ b->a");
      } else if (sc == 2) {
        db.transaction(() -> {
          final Vertex c = v(db, "c");
          System.out.println("RESULT deleting c " + c.getIdentity());
          c.delete();
        });
        report(db, "deleted c");
        db.transaction(() -> System.out.println("RESULT new vertex d " + db.newVertex("V").set("name", "d").save().getIdentity()));
        report(db, "+ vertex d");
        db.transaction(() -> v(db, "a").newEdge("K", v(db, "d")));
        report(db, "+ a->d");
        db.transaction(() -> v(db, "d").newEdge("K", v(db, "b")));
        report(db, "+ d->b");
      } else {
        db.transaction(() -> {
          v(db, "c").delete();
          final MutableVertex d = db.newVertex("V").set("name", "d").save();
          System.out.println("RESULT new vertex d " + d.getIdentity());
          v(db, "a").newEdge("K", d);
        });
        report(db, "deleted c, + d and a->d in one tx");
      }
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      report(db, "view dropped");
    }
  }

  static MutableVertex v(Database db, String name) {
    return db.query("sql", "SELECT FROM V WHERE name = ?", name).next().getVertex().get().modify();
  }

  static void report(Database db, String when) {
    final Object n = db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n").next().getProperty("n");
    final StringBuilder pairs = new StringBuilder();
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN x.name + '->' + y.name AS p ORDER BY p").stream()
        .forEach(r -> pairs.append(r.<String>getProperty("p")).append(' '));
    final StringBuilder truth = new StringBuilder();
    db.query("sql", "SELECT @rid AS r, @out.name AS s, @in.name AS d FROM K ORDER BY s, d").stream()
        .forEach(r -> truth.append(r.<String>getProperty("s")).append("->").append(r.<String>getProperty("d")).append(' '));
    final GraphAnalyticalView g = GraphAnalyticalViewRegistry.get(db, "g");
    System.out.printf("RESULT %-34s view=%-6s cypher count=%s pairs: %s| FROM K: %s%n", when, g == null ? "-" : g.getStatus(), n, pairs, truth);
  }
}
