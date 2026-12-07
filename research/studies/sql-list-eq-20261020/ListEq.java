// REMOVE WHEN: the SQL collection equality finding (2026-10-20, found by the bindings ingestion differential) is filed and verified.
// java ListEq.java DIR: three vertices hold the list [1, 2] and the map {a: 1}, with Long elements (as the Java API and the Python bindings
// store them), Integer elements, and from SQL CONTENT; each query prints which of them it returns.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
public class ListEq {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE D");
    db.transaction(() -> {
      db.newVertex("D").set("k", "long").set("li", List.of(1L, 2L)).set("mp", Map.of("a", 1L)).save();
      db.newVertex("D").set("k", "integer").set("li", List.of(1, 2)).set("mp", Map.of("a", 1)).save();
      db.command("sql", "CREATE VERTEX D CONTENT {\"k\": \"sql_content\", \"li\": [1, 2], \"mp\": {\"a\": 1}}");
    });
    String[][] qs = {
      {"sql", "SELECT k FROM D WHERE li = [1, 2] ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE li = :p ORDER BY k", "p=[1L, 2L]"},
      {"sql", "SELECT k FROM D WHERE mp = {\"a\": 1} ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE li <> [1, 2] ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE li CONTAINS 2 ORDER BY k"},
      {"sql", "SELECT k FROM D WHERE li CONTAINSALL [1, 2] ORDER BY k"},
      {"sql", "SELECT count(*) AS c FROM D GROUP BY li"},
      {"sql", "SELECT count(*) AS c FROM D GROUP BY mp"},
      {"opencypher", "MATCH (n:D) WHERE n.li = [1, 2] RETURN n.k AS k ORDER BY k"},
      {"opencypher", "MATCH (n:D) WHERE n.mp = {a: 1} RETURN n.k AS k ORDER BY k"}};
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    for (String[] q : qs) {
      Map<String, Object> params = new HashMap<>();
      if (q.length > 2) params.put("p", List.of(1L, 2L));
      List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query(q[0], q[1], params)) {
        while (rs.hasNext()) { Result r = rs.next(); Object v = r.hasProperty("k") ? r.<Object>getProperty("k") : r.<Object>getProperty("c"); out.add(String.valueOf(v)); }
      } catch (Exception e) { out.add("ERR " + e.getClass().getSimpleName()); }
      System.out.println("RESULT " + q[0] + " | " + q[1] + (q.length > 2 ? " (" + q[2] + ")" : "") + " | " + out);
    }
    db.drop();
  }
}
