import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * openCypher requires the relationships inside one MATCH clause (comma separated parts included) to be distinct, and puts no such rule across separate MATCH clauses. Graph: P vertices a, b, c with the
 * edges a -> b, b -> c, a -> c (type E, regular edges), then, in a second graph, the same plus a self loop b -> b. The expected answers follow from the rule and were counted by hand.
 * Every query is asked as written and with the relationships named and passed through a WITH (the row pipeline). The expected answer of each line is printed on it.
 *
 *   java CommaPatternUniqueness <empty directory>
 */
public class CommaPatternUniqueness {
  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    for (final boolean loop : new boolean[] { false, true }) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + loop);
      if (f.exists())
        f.open().drop();
      Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P");
      db.command("sql", "CREATE EDGE TYPE E");
      final Database d = db;
      db.transaction(() -> {
        final MutableVertex a = d.newVertex("P").set("id", 1).save(), b = d.newVertex("P").set("id", 2).save(), c = d.newVertex("P").set("id", 3).save();
        a.newEdge("E", b);
        b.newEdge("E", c);
        a.newEdge("E", c);
        if (loop)
          b.newEdge("E", b);
      });
      db.close();
      db = f.open();
      System.out.println(loop ? "graph with the self loop b -> b: edges a>b, b>c, a>c, b>b" : "graph without a self loop: edges a>b, b>c, a>c");
      // one MATCH: the three relationships are distinct. a>b>c with a>c: 1 row without the loop; with the loop b>b adds a>b, b>b, then a>c must reach b: a>b again (same relationship, excluded) so still 1.
      one(db, "transitive triples, one MATCH, comma", "MATCH (a:P)-[:E]->(b:P)-[:E]->(c:P), (a)-[:E]->(c) RETURN count(*) AS n", 1);
      one(db, "transitive triples, one MATCH, comma, count(a)", "MATCH (a:P)-[:E]->(b:P)-[:E]->(c:P), (a)-[:E]->(c) RETURN count(a) AS n", 1);
      one(db, "transitive triples, one MATCH, comma, WITH", "MATCH (a:P)-[r1:E]->(b:P)-[r2:E]->(c:P), (a)-[r3:E]->(c) WITH a, b, c, r1, r2, r3 RETURN count(*) AS n", 1);
      one(db, "transitive triples, three MATCH clauses", "MATCH (a:P)-[:E]->(b:P) MATCH (b)-[:E]->(c:P) MATCH (a)-[:E]->(c) RETURN count(*) AS n", loop ? 4 : 1);
      one(db, "same endpoints twice, one MATCH, comma", "MATCH (a:P)-[:E]->(b:P), (a)-[:E]->(b) RETURN count(*) AS n", 0);
      one(db, "same endpoints twice, two MATCH clauses", "MATCH (a:P)-[:E]->(b:P) MATCH (a)-[:E]->(b) RETURN count(*) AS n", loop ? 4 : 3);
      one(db, "out and back over one edge, one MATCH", "MATCH (a:P)-[:E]->(b:P)<-[:E]-(a) RETURN count(*) AS n", 0);
      one(db, "undirected, same endpoints twice, one MATCH, comma", "MATCH (a:P)-[:E]-(b:P), (a)-[:E]-(b) RETURN count(*) AS n", 0);
      one(db, "undirected, same endpoints twice, one MATCH, comma, WITH", "MATCH (a:P)-[r:E]-(b:P), (a)-[s:E]-(b) WITH a, b, r, s RETURN count(*) AS n", 0);
      one(db, "undirected, same endpoints twice, two MATCH clauses", "MATCH (a:P)-[:E]-(b:P) MATCH (a)-[:E]-(b) RETURN count(*) AS n", loop ? 7 : 6);
      db.close();
    }
    System.exit(0);
  }

  static void one(final Database db, final String label, final String q, final int expected) {
    String r;
    try (ResultSet rs = db.query("opencypher", q)) {
      r = String.valueOf(((Number) rs.next().getProperty("n")).longValue());
    } catch (final Exception e) {
      r = "EXC " + e.getClass().getSimpleName();
    }
    System.out.println("  " + label + " -> " + r + " (expected " + expected + ")");
  }
}
