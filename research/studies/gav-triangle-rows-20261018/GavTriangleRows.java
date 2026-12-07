import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Triangle count with ordered ids over a Graph Analytical View, against the same count by algo.triangleCount and two
 * controls (no view; the pattern without WHERE). Self-contained: a seeded random graph, no data files.
 *
 * java -cp "$LIB/*" GavTriangleRows.java /on-disk/dir [vertices edges reps]
 * (the database directory must be on a real filesystem, not tmpfs)
 */
public class GavTriangleRows {
  static final String TRI = "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n";
  static final String ALGO = "CALL algo.triangleCount(['KNOWS']) YIELD triangles RETURN sum(triangles) / 3 AS n";
  static final String CLOSED = "MATCH (a:Person)-[:KNOWS]-(b:Person)-[:KNOWS]-(c:Person)-[:KNOWS]-(a) RETURN count(*) AS n";

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("opencypher", q)) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static double median(Database db, String q, int reps) {
    count(db, q);                                       // warm-up, untimed
    double[] t = new double[reps];
    for (int i = 0; i < reps; i++) {
      long t0 = System.nanoTime();
      count(db, q);
      t[i] = (System.nanoTime() - t0) / 1e6;
    }
    Arrays.sort(t);
    return t[reps / 2];
  }

  public static void main(String[] a) {
    final String path = a[0];
    final int n = a.length > 1 ? Integer.parseInt(a[1]) : 10_000;
    final int m = a.length > 2 ? Integer.parseInt(a[2]) : 180_000;
    final int reps = a.length > 3 ? Integer.parseInt(a[3]) : 5;
    final DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS");
    final Random r = new Random(7);
    final RID[] p = new RID[n];
    db.begin();
    for (int i = 0; i < n; i++) {
      final MutableVertex v = db.newVertex("Person").set("id", (long) i);
      v.save();
      p[i] = v.getIdentity();
    }
    // a skewed graph (preferential-looking: the second endpoint is the minimum of two draws), like a social network
    final Set<Long> seen = new HashSet<>();
    final List<int[]> edges = new ArrayList<>();
    while (edges.size() < m) {
      final int x = r.nextInt(n), y = Math.min(r.nextInt(n), r.nextInt(n));
      if (x != y && seen.add(Math.min(x, y) * (long) n + Math.max(x, y))) {
        p[x].asVertex().newEdge("KNOWS", p[y]).save();
        edges.add(new int[] { x, y });
      }
    }
    db.commit();
    // the answer, from the edge list alone
    final List<Set<Integer>> adj = new ArrayList<>();
    for (int i = 0; i < n; i++) adj.add(new HashSet<>());
    for (int[] e : edges) { adj.get(e[0]).add(e[1]); adj.get(e[1]).add(e[0]); }
    long expected = 0;
    for (int[] e : edges) {
      final int lo = Math.min(e[0], e[1]), hi = Math.max(e[0], e[1]);
      for (int c : adj.get(lo))
        if (c > hi && adj.get(hi).contains(c)) expected++;
    }
    System.out.println("java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getVersion() + " vertices=" + n + " edges=" + edges.size() + " triangles(expected)=" + expected);

    System.out.printf("no view : answer=%d  median of %d = %.0f ms%n", count(db, TRI), reps, median(db, TRI, reps));
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (Person) EDGE TYPES (KNOWS) PROPERTIES (id) UPDATE MODE OFF");
    for (int i = 0; i < 240; i++) {
      try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'gav'")) {
        if (rs.hasNext() && "READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break;
      }
      try { Thread.sleep(500); } catch (InterruptedException e) { throw new RuntimeException(e); }
    }
    System.out.printf("with view: answer=%d  median of %d = %.0f ms%n", count(db, TRI), reps, median(db, TRI, reps));
    System.out.printf("control, with view, no WHERE (every closed walk, 6 per triangle): answer=%d  median of %d = %.0f ms%n", count(db, CLOSED), reps, median(db, CLOSED, reps));
    System.out.printf("control, algo.triangleCount (sorted-merge intersection), sum/3: answer=%d  median of %d = %.0f ms%n", count(db, ALGO), reps, median(db, ALGO, reps));
    try (ResultSet rs = db.query("opencypher", "EXPLAIN " + TRI)) {
      System.out.println(rs.getExecutionPlan().map(pl -> pl.prettyPrint(0, 2)).orElse("(no plan)"));
    }
    db.drop();
  }
}
