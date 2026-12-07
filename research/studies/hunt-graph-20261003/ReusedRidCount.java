import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import java.util.concurrent.TimeUnit;

public class ReusedRidCount {
  public static void main(String[] args) throws Exception {
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE PROPERTY V.age INTEGER");
      db.command("sql", "CREATE EDGE TYPE K");
      db.transaction(() -> {
        db.newVertex("V").set("name", "a").set("age", 30).save();
        db.newVertex("V").set("name", "c").set("age", 10).save();
      });
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V) EDGE TYPES (K) PROPERTIES (age) UPDATE MODE SYNCHRONOUS");
      GraphAnalyticalViewRegistry.get(db, "g").awaitReady(60, TimeUnit.SECONDS);

      final RID c = v(db, "c").getIdentity();
      db.transaction(() -> v(db, "c").delete());
      db.transaction(() -> {
        final MutableVertex d = db.newVertex("V").set("name", "d").set("age", 20).save();
        System.out.println("deleted c " + c + ", new vertex d " + d.getIdentity());
        v(db, "a").newEdge("K", d);
        d.newEdge("K", v(db, "a"));
      });
      print(db, "with view");
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      print(db, "no view");
    }
  }

  static MutableVertex v(Database db, String name) {
    return db.query("sql", "SELECT FROM V WHERE name = ?", name).next().getVertex().get().modify();
  }

  static void print(Database db, String when) {
    final StringBuilder rows = new StringBuilder(), groups = new StringBuilder();
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN x.name + '->' + y.name AS p ORDER BY p").stream()
        .forEach(r -> rows.append(r.<String>getProperty("p")).append(' '));
    db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN y.age AS age, count(*) AS n ORDER BY age").stream()
        .forEach(r -> groups.append("(").append(r.<Object>getProperty("age")).append(",").append(r.<Object>getProperty("n")).append(")"));
    System.out.printf("%-9s rows: %s| count(*) %s | WHERE y.age > 15 count(*) %s | y.age, count(*) %s | SQL count(*) FROM K %s%n", when, rows,
        db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n").next().getProperty("n"),
        db.query("opencypher", "MATCH (x:V)-[:K]->(y:V) WHERE y.age > 15 RETURN count(*) AS n").next().getProperty("n"), groups,
        db.query("sql", "SELECT count(*) AS n FROM K").next().getProperty("n"));
  }
}
