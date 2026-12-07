import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.TimeUnit;

/**
 * A SYNCHRONOUS Graph Analytical View, then a vertex is deleted and a new vertex takes its RID. Edges of the new vertex
 * are missing from Cypher count(*) while the view exists; the rows of the same pattern are all there.
 *
 *   java SyncReusedRid <dbDir> [SYNCHRONOUS|ASYNCHRONOUS|OFF]
 */
public class SyncReusedRid {
  public static void main(String[] args) throws Exception {
    final String mode = args.length > 1 ? args[1] : "SYNCHRONOUS";
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", mode " + mode);
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE PROPERTY V.age INTEGER");
      db.command("sql", "CREATE EDGE TYPE K");
      db.transaction(() -> {
        db.newVertex("V").set("name", "a").set("age", 30).save();
        db.newVertex("V").set("name", "c").set("age", 10).save();
      });
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (K) PROPERTIES (age) UPDATE MODE " + mode);
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);

      db.transaction(() -> {
        final Vertex c = v(db, "c");
        System.out.println("RESULT delete c " + c.getIdentity());
        c.delete();
      });
      db.transaction(() -> {
        final MutableVertex d = db.newVertex("V").set("name", "d").set("age", 20).save();
        System.out.println("RESULT new vertex d " + d.getIdentity());
        v(db, "a").newEdge("K", d);
        d.newEdge("K", v(db, "a"));
      });
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);
      report(db, "view g (" + GraphAnalyticalViewRegistry.get(db, "g").getStatus() + ")");
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      report(db, "no view");
    }
  }

  static MutableVertex v(Database db, String name) {
    return db.query("sql", "SELECT FROM V WHERE name = ?", name).next().getVertex().get().modify();
  }

  static Object one(Database db, String lang, String q) {
    try (ResultSet rs = db.query(lang, q)) {
      return rs.next().getProperty("n");
    }
  }

  static void report(Database db, String when) {
    final StringBuilder rows = new StringBuilder();
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN x.name + '->' + y.name AS p ORDER BY p").stream()
        .forEach(r -> rows.append(r.<String>getProperty("p")).append(' '));
    System.out.printf("RESULT %-24s rows %s| count(*) %s | count(*) no labels %s | a out count %s | d degree %s | SQL FROM K %s%n", when, rows,
        one(db, "opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n"),
        one(db, "opencypher", "MATCH ()-[:K]->() RETURN count(*) AS n"),
        one(db, "opencypher", "MATCH (x:V {name: 'a'})-[:K]->(y) RETURN count(*) AS n"),
        one(db, "opencypher", "MATCH (x:V {name: 'd'})-[:K]-(y) RETURN count(*) AS n"),
        one(db, "sql", "SELECT count(*) AS n FROM K"));
    final StringBuilder grp = new StringBuilder();
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN y.age AS age, count(*) AS n ORDER BY age").stream()
        .forEach(r -> grp.append("(").append(r.<Object>getProperty("age")).append(",").append(r.<Object>getProperty("n")).append(")"));
    System.out.printf("RESULT   group by y.age %s | y.age > 15 count %s | y.age list %s%n", grp,
        one(db, "opencypher", "MATCH (x:V)-[:K]->(y:V) WHERE y.age > 15 RETURN count(*) AS n"),
        db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN collect(y.age) AS n").next().getProperty("n"));
    try (ResultSet rs = db.query("opencypher", "EXPLAIN MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n")) {
      final String plan = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse("");
      System.out.println("RESULT   count(*) plan: " + plan.replaceAll("\\s+", " ").trim());
    }
  }
}
