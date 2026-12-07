import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * Two patterns that share a vertex, joined over a first edge type that is stored as light edges (no edge record): a vertex type S holds the sources, T holds the targets of E1, U holds the targets of E2.
 * Every S vertex has one E1 edge to a T vertex and one E2 edge to a U vertex, so the join has exactly 3 rows. E1 is stored as a regular edge, as a light edge in a type declared LIGHTWEIGHT, or as a light edge in a
 * type declared without LIGHTWEIGHT, and E2 is regular. The same question is asked as two MATCH clauses, as one MATCH with a comma, and as one chain.
 * The database is closed and reopened before it is queried.
 *
 *   java LightEdgeJoin <empty directory>
 */
public class LightEdgeJoin {
  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    for (final String how : new String[] { "regular", "declared-lightweight", "undeclared-light" }) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + how);
      if (f.exists())
        f.open().drop();
      Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE S");
            db.command("sql", "CREATE VERTEX TYPE T");
      db.command("sql", "CREATE VERTEX TYPE U");
      db.command("sql", "CREATE EDGE TYPE E1" + (how.equals("declared-lightweight") ? " LIGHTWEIGHT" : ""));
      db.command("sql", "CREATE EDGE TYPE E2");
      final Database d = db;
      db.transaction(() -> {
        for (int i = 0; i < 3; i++) {
          final MutableVertex s = d.newVertex("S").set("id", i).save();
          final MutableVertex t = d.newVertex("T").set("id", i).save();
          final MutableVertex u = d.newVertex("U").set("id", i).save();
          if (how.equals("regular"))
            s.newEdge("E1", t);
          else
            s.newLightEdge("E1", t);
          s.newEdge("E2", u);
        }
      });
      db.close();
      db = f.open();
      System.out.println(how + " (correct answer 3 for every line)");
      for (final String lab : new String[] { "S" }) {
        one(db, "  " + lab + " two MATCH clauses", "MATCH (s:" + lab + ")-[:E1]->(t:T) MATCH (s)-[:E2]->(u:U) RETURN count(*) AS n");
        one(db, "  " + lab + " comma           ", "MATCH (s:" + lab + ")-[:E1]->(t:T), (s)-[:E2]->(u:U) RETURN count(*) AS n");
        one(db, "  " + lab + " chain           ", "MATCH (t:T)<-[:E1]-(s:" + lab + ")-[:E2]->(u:U) RETURN count(*) AS n");
        one(db, "  " + lab + " two MATCH, WITH ", "MATCH (s:" + lab + ")-[:E1]->(t:T) MATCH (s)-[:E2]->(u:U) WITH s, t, u RETURN count(*) AS n");
      }
      db.close();
    }
    System.exit(0);
  }

  static void one(final Database db, final String label, final String q) {
    String r;
    try (ResultSet rs = db.query("opencypher", q)) {
      r = String.valueOf(((Number) rs.next().getProperty("n")).longValue());
    } catch (final Exception e) {
      r = "EXC " + e.getClass().getSimpleName();
    }
    System.out.println(label + " -> " + r);
  }
}
