import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** #10575: after close/open, schema:graphAnalyticalViews reports READY with nodeCount 0 / edgeCount 0 until a query uses the view. Merge: the row itself starts the restore.
 *  args: dir [vertices=2000] [fanout=3]. Prints ROW|+ms|status|nodeCount|edgeCount at the first read after open and at every change for 15 s; then FINAL and a SECOND row after a view-using query. */
public class Gav10575 {
  static String row(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'roadNet'")) {
      if (!rs.hasNext()) return "NOROW";
      Result r = rs.next(); return r.getProperty("status") + "|" + r.getProperty("nodeCount") + "|" + r.getProperty("edgeCount");
    }
  }
  public static void main(String[] a) throws Exception {
    final int n = a.length > 1 ? Integer.parseInt(a[1]) : 2000, fan = a.length > 2 ? Integer.parseInt(a[2]) : 3;
    DatabaseFactory f = new DatabaseFactory(a[0]);
    long edges = 0;
    try (Database db = f.create()) {
      System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
      db.command("sql", "CREATE VERTEX TYPE City"); db.command("sql", "CREATE PROPERTY City.code STRING"); db.command("sql", "CREATE EDGE TYPE ROAD");
      final List<MutableVertex> vs = new ArrayList<>();
      db.transaction(() -> { for (int i = 0; i < n; i++) vs.add(db.newVertex("City").set("code", "C" + i).save()); });
      db.transaction(() -> { for (int i = 0; i < n; i++) for (int k = 1; k <= fan; k++) vs.get(i).newEdge("ROAD", vs.get((int) ((i + (long) k * 7919) % n))); });
      edges = (long) n * fan;
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW roadNet VERTEX TYPES (City) EDGE TYPES (ROAD) PROPERTIES (code) UPDATE MODE OFF");
      String s = null; for (int i = 0; i < 240 && (s == null || !s.startsWith("READY|" + n)); i++) { Thread.sleep(250); s = row(db); }
      System.out.println("BEFORE-CLOSE|" + s + " (expected nodes " + n + " edges " + edges + ")");
    }
    try (Database db = f.open()) {
      long t0 = System.nanoTime(); String last = null, cur = null;
      while ((System.nanoTime() - t0) < 15_000_000_000L) {
        cur = row(db);
        if (!cur.equals(last)) System.out.println("ROW|+" + (System.nanoTime() - t0) / 1_000_000 + "ms|" + cur);
        last = cur;
        if (cur.endsWith("|" + n + "|" + edges)) break;
        Thread.sleep(50);
      }
      System.out.println("FINAL|" + cur + "|expected " + n + "|" + edges + "|" + (cur != null && cur.endsWith("|" + n + "|" + edges) ? "RESTORED" : "NOT-RESTORED-IN-15s"));
      try (ResultSet rs = db.query("opencypher", "MATCH (a:City)-[:ROAD]->(b:City) RETURN count(*) AS c")) { System.out.println("QUERY|edges counted " + rs.next().getProperty("c")); }
      Thread.sleep(2000); System.out.println("SECOND|" + row(db));
    }
    f.close();
  }
}
