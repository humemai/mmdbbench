import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

/**
 * SelfLoopStar DBDIR (2026-10-10): the answers #9571 (#8750, #9540) changed, i.e. the openCypher count push-downs over an UNDIRECTED pattern with a self loop.
 * A self loop is one relationship and matches an undirected pattern once. Graph: a -K-> b, b -K-> c, a -K-> a, c -K-> c, c -K-> c (two parallel self loops).
 * Expected after the fix (and by the semantics): total relationships 5, undirected matches of ()-[:K]-() = 3 non-loop... printed as found; no verdict here, the sweep diffs it.
 */
public class SelfLoopStar {
  public static void main(final String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion());
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.getSchema().createVertexType("V");
    db.getSchema().createEdgeType("K");
    db.transaction(() -> {
      final MutableVertex va = db.newVertex("V").set("name", "a").save(), vb = db.newVertex("V").set("name", "b").save(), vc = db.newVertex("V").set("name", "c").save();
      va.newEdge("K", vb);
      vb.newEdge("K", vc);
      va.newEdge("K", va);
      vc.newEdge("K", vc);
      vc.newEdge("K", vc);
    });
    final String[] qs = {
        "MATCH (x:V)-[:K]->(y:V) RETURN count(*) AS n",
        "MATCH (x:V)-[:K]-(y:V) RETURN count(*) AS n",
        "MATCH (x:V)-[r:K]-(y:V) RETURN count(r) AS n",
        "MATCH (x:V {name:'a'})-[:K]-() RETURN count(*) AS n",
        "MATCH (x:V {name:'c'})-[:K]-() RETURN count(*) AS n",
        "MATCH (x:V {name:'c'})-[:K]-(y) RETURN count(*) AS n",
        "MATCH (x:V)-[:K]-(x) RETURN count(*) AS n",
        "MATCH (x:V)-[:K]-(y)-[:K]-(z) RETURN count(*) AS n",
        "MATCH (x:V) RETURN x.name AS nm, COUNT { (x)-[:K]-() } AS n ORDER BY nm",
        "MATCH (x:V) RETURN x.name AS nm, COUNT { (x)-[:K]->() } AS n ORDER BY nm" };
    for (final String q : qs) {
      final StringBuilder sb = new StringBuilder();
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext()) {
          final var r = rs.next();
          sb.append(r.getPropertyNames().contains("nm") ? r.getProperty("nm") + "=" : "").append((Object) r.getProperty("n")).append(' ');
        }
      } catch (final Exception e) {
        sb.append("EXC ").append(e.getClass().getSimpleName());
      }
      System.out.printf("%-72s -> %s%n", q, sb.toString().trim());
    }
    db.close();
    System.exit(0);
  }
}
