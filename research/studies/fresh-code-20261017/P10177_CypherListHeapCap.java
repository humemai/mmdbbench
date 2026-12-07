// REMOVE WHEN: candidates filed or dropped. PR 10177: openCypher list expressions (pattern comprehension, COLLECT subquery, list comprehension, range) under the per-operation element cap.
// One list per row, below the cap, over many rows, must never trip the cap; one list above the cap must. Same thresholds across the forms.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.MutableVertex;
import java.util.*;

public class P10177_CypherListHeapCap {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static String cy(String q, Map<String, Object> p) {
    try (var rs = p == null ? db.query("opencypher", q) : db.query("opencypher", q, p)) {
      int rows = 0; long sum = 0; while (rs.hasNext()) { Object o = rs.next().getProperty("n"); rows++; if (o instanceof Number x) sum += x.longValue(); }
      return "ok rows=" + rows + " sum=" + sum;
    } catch (Exception e) { return e.getClass().getSimpleName().contains("Heap") || String.valueOf(e.getMessage()).contains("MAX_HEAP") ? "HEAP" : "EXC " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n", " ").substring(0, Math.min(80, String.valueOf(e.getMessage()).length())); }
  }
  static String sql(String q, Map<String, Object> p) {
    try (var rs = p == null ? db.query("sql", q) : db.query("sql", q, p)) {
      int rows = 0; long sum = 0; while (rs.hasNext()) { Object o = rs.next().getProperty("n"); rows++; if (o instanceof Number x) sum += x.longValue(); }
      return "ok rows=" + rows + " sum=" + sum;
    } catch (Exception e) { return e.getClass().getSimpleName().contains("Heap") || String.valueOf(e.getMessage()).contains("MAX_HEAP") ? "HEAP" : "EXC " + e.getClass().getSimpleName(); }
  }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    final long cap = 50; final int m = 20, outer = 200;
    db.command("sql", "CREATE VERTEX TYPE A").close(); db.command("sql", "CREATE VERTEX TYPE B").close(); db.command("sql", "CREATE VERTEX TYPE S").close(); db.command("sql", "CREATE EDGE TYPE R").close();
    db.transaction(() -> {
      MutableVertex[] bs = new MutableVertex[100];
      for (int i = 0; i < bs.length; i++) bs[i] = db.newVertex("B").set("id", i).save();
      for (int i = 0; i < outer; i++) { MutableVertex av = db.newVertex("A").set("id", i).save(); for (int j = 0; j < m; j++) av.newEdge("R", bs[(i + j) % bs.length]); }
      for (long k : new long[] {0, cap - 1, cap, cap + 1, cap + 10}) { MutableVertex sv = db.newVertex("S").set("k", k).save(); for (int j = 0; j < k; j++) sv.newEdge("R", bs[j % bs.length]); }
    });
    db.getConfiguration().setValue(GlobalConfiguration.QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP, cap);
    String[][] forms = {
      {"pattern comprehension", "[(a)-[:R]->(b) | b.id]"},
      {"COLLECT subquery", "COLLECT { MATCH (a)-[:R]->(b) RETURN b.id }"},
      {"list comprehension over range", "[x IN range(1, a.k) | x]"},
      {"range", "range(1, a.k)"},
      {"pattern comprehension with WHERE", "[(a)-[:R]->(b) WHERE b.id >= 0 | b.id]"},
    };
    for (String[] fm : forms) {
      boolean overA = fm[1].contains("a.k");
      // multi row, list of m=20 per row, cap 50
      if (!overA) {
        line("many rows (" + outer + " x " + m + " < cap " + cap + "), no cap trip: " + fm[0], cy("MATCH (a:A) RETURN size(" + fm[1] + ") AS n", null), "ok rows=" + outer + " sum=" + (outer * m));
        line("many rows through WITH and ORDER BY: " + fm[0], cy("MATCH (a:A) WITH a, " + fm[1] + " AS l RETURN size(l) AS n ORDER BY n", null), "ok rows=" + outer + " sum=" + (outer * m));
      }
      // one row, list of k elements
      StringBuilder sb = new StringBuilder(); StringBuilder ex = new StringBuilder();
      for (long k : new long[] {0, cap - 1, cap, cap + 1, cap + 10}) {
        String q = "MATCH (a:S {k: $k}) RETURN size(" + fm[1] + ") AS n";
        sb.append(k).append("=").append(cy(q, Map.of("k", k))).append("; ");
        ex.append(k).append("=").append(k <= cap ? "ok rows=1 sum=" + k : "HEAP").append("; ");
      }
      line("single list at the cap: " + fm[0], sb, ex);
    }
    // the SQL twin, same data: expression subquery per row
    line("SQL twin many rows: per-row subquery below the cap", sql("SELECT (SELECT FROM B LIMIT 20).size() AS n FROM A", null), "ok rows=" + outer + " sum=" + (outer * m));
    line("SQL twin many rows: out('R') per row", sql("SELECT out('R').size() AS n FROM A", null), "ok rows=" + outer + " sum=" + (outer * m));
    line("Cypher size((a)-->()) per row", cy("MATCH (a:A) RETURN size((a)-[:R]->()) AS n", null), "ok rows=" + outer + " sum=" + (outer * m));
    line("Cypher collect() aggregate of 200 values vs cap 50 (an aggregate holding 200 elements)", cy("MATCH (a:A) RETURN size(collect(a.id)) AS n", null), "HEAP");
    line("Cypher UNWIND of an under-cap list", cy("MATCH (a:S {k: 49}) UNWIND [(a)-[:R]->(b) | b.id] AS x RETURN count(x) AS n", null), "ok rows=1 sum=49");
    line("Cypher count of (a)-->(b) over 200 rows x 20 (streams)", cy("MATCH (a:A)-[:R]->(b) RETURN count(*) AS n", null), "ok rows=1 sum=" + (outer * m));
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
