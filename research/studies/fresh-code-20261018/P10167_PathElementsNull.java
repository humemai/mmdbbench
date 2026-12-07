// REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. PR 10167: path.elements(null) answers null. Differential across builds; expected per openCypher: null in -> null out.
import com.arcadedb.database.*;
import java.util.*;

public class P10167_PathElementsNull {
  static Database db; static int bad = 0;
  static void q(String name, String query, String expected, Map<String, Object> p) {
    StringBuilder sb = new StringBuilder();
    try (var rs = p == null ? db.query("opencypher", query) : db.query("opencypher", query, p)) { while (rs.hasNext()) sb.append(rs.next().toJSON()); }
    catch (Exception e) { sb.append("EXC ").append(e.getClass().getSimpleName()).append(' ').append(String.valueOf(e.getMessage()).replace("\n", " ")); }
    boolean ok = expected == null || sb.toString().equals(expected); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + sb + (expected == null ? "" : " | expected=" + expected) + (ok ? "" : " | BAD"));
  }
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion());
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1})-[:R]->(:N {id: 2}), (:N {id: 3})").close());
    q("literal null", "RETURN path.elements(null) AS r", "{\"r\":null}", null);
    q("null param", "RETURN path.elements($p) AS r", "{\"r\":null}", new HashMap<>(Map.of("p", "x")).entrySet().isEmpty() ? null : mapNull());
    q("OPTIONAL MATCH no path", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN path.elements(p) AS r", "{\"r\":null}", null);
    q("OPTIONAL MATCH no path IS NULL", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN path.elements(p) IS NULL AS r", "{\"r\":true}", null);
    q("OPTIONAL MATCH no path coalesce", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN size(coalesce(path.elements(p), [])) AS r", "{\"r\":0}", null);
    q("OPTIONAL MATCH no path nodes/relationships for comparison", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN nodes(p) AS a, relationships(p) AS b, length(p) AS c", "{\"a\":null,\"b\":null,\"c\":null}", null);
    q("OPTIONAL MATCH no path UNWIND", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) UNWIND path.elements(p) AS e RETURN count(e) AS c", "{\"c\":0}", null);
    q("OPTIONAL MATCH no path list comprehension", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN [e IN path.elements(p) | e.id] AS r", "{\"r\":null}", null);
    q("OPTIONAL MATCH no path = []", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN path.elements(p) = [] AS r", "{\"r\":null}", null);
    q("matched path", "MATCH p = (:N {id: 1})-[:R]->(:N {id: 2}) RETURN size(path.elements(p)) AS r", "{\"r\":3}", null);
    q("mixed rows: one matched one not", "MATCH (n:N) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN n.id AS id, size(path.elements(p)) AS s ORDER BY id", "{\"id\":1,\"s\":3}{\"id\":2,\"s\":null}{\"id\":3,\"s\":null}", null);
    q("WHERE path.elements(p) IS NOT NULL", "MATCH (n:N) OPTIONAL MATCH p = (n)-[:R]->(m) WITH n, p WHERE path.elements(p) IS NOT NULL RETURN n.id AS id", "{\"id\":1}", null);
    q("path.elements in CASE", "MATCH (n:N {id: 3}) OPTIONAL MATCH p = (n)-[:R]->(m) RETURN CASE WHEN path.elements(p) IS NULL THEN 'none' ELSE 'some' END AS r", "{\"r\":\"none\"}", null);
    System.out.println("SUMMARY bad=" + bad); db.close();
  }
  static Map<String, Object> mapNull() { Map<String, Object> m = new HashMap<>(); m.put("p", null); return m; }
}
