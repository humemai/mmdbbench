import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * SQL MATCH with a NOT pattern, against the same question in openCypher and in a loop over the engine API.
 *
 *   java MatchNotRepro <dbDir>
 *
 * Graph 1 (four vertices, edges 0->1, 1->0, 1->2, 2->3): the pairs x->y whose reverse y->x does not exist are
 * (1,2) and (2,3). Graph 2: 200 vertices, 800 distinct random edges without self loops (seed 7), the same question
 * counted.
 */
public class MatchNotRepro {
  static Database db;

  public static void main(final String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P");
    db.command("sql", "CREATE PROPERTY P.id LONG");
    db.command("sql", "CREATE EDGE TYPE K");

    load(4, new int[][] { { 0, 1 }, { 1, 0 }, { 1, 2 }, { 2, 3 } });
    final String sqlRows = "MATCH {type: P, as: x}.out('K'){as: y}, NOT {as: y}.out('K'){as: x} RETURN x.id AS x, y.id AS y";
    System.out.println("graph 1, SQL MATCH rows:   " + rows("sql", sqlRows));
    System.out.println("graph 1, openCypher rows:  "
        + rows("opencypher", "MATCH (x:P)-[:K]->(y) WHERE NOT (y)-[:K]->(x) RETURN x.id AS x, y.id AS y"));
    System.out.println("graph 1, API loop rows:    " + apiPairs());

    db.transaction(() -> db.command("sql", "DELETE FROM P"));
    final Random r = new Random(7);
    final Set<Long> seen = new HashSet<>(); // 800 distinct edges, no self loop
    final int[][] e = new int[800][];
    for (int i = 0; i < e.length; ) {
      final int a = r.nextInt(200), b = r.nextInt(200);
      if (a != b && seen.add(a * 1000L + b))
        e[i++] = new int[] { a, b };
    }
    load(200, e);
    System.out.println("graph 2, SQL MATCH count:  " + rows("sql", sqlRows).size());
    System.out.println("graph 2, openCypher count: "
        + rows("opencypher", "MATCH (x:P)-[:K]->(y) WHERE NOT (y)-[:K]->(x) RETURN x.id AS x, y.id AS y").size());
    System.out.println("graph 2, API loop count:   " + apiPairs().size());
    System.out.println("graph 2, SQL MATCH without the NOT pattern: "
        + rows("sql", "MATCH {type: P, as: x}.out('K'){as: y} RETURN x.id AS x, y.id AS y").size() + " pairs");
    db.close();
  }

  static void load(final int n, final int[][] edges) {
    db.begin();
    final RID[] v = new RID[n];
    for (int i = 0; i < n; i++) {
      final MutableVertex mv = db.newVertex("P").set("id", (long) i);
      mv.save();
      v[i] = mv.getIdentity();
    }
    for (final int[] e : edges)
      v[e[0]].asVertex().newEdge("K", v[e[1]]);
    db.commit();
  }

  static List<String> rows(final String lang, final String q) {
    final List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        out.add("(" + row.getProperty("x") + "," + row.getProperty("y") + ")");
      }
    }
    Collections.sort(out);
    return out;
  }

  static List<String> apiPairs() {
    final List<String> out = new ArrayList<>();
    db.iterateType("P", true).forEachRemaining(rec -> {
      final Vertex x = rec.asVertex();
      for (final Vertex y : x.getVertices(Vertex.DIRECTION.OUT, "K"))
        if (!y.isConnectedTo(x, Vertex.DIRECTION.OUT, "K"))
          out.add("(" + x.get("id") + "," + y.get("id") + ")");
    });
    Collections.sort(out);
    return out;
  }
}
