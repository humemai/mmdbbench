import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeLoop {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher",
        "CREATE (a:N {id: 1}), (b:N {id: 2}), (c:N {id: 3}), (a)-[:R]->(a), (a)-[:R]->(b), (c)-[:R]->(c), (c)-[:S]->(b)"));
    final String[] qs = { "MATCH (n:N) RETURN n.id AS id, COUNT { (n)-[:R]-() } AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { (n)--() } AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { (n)-[:R|S]-() } AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { (n)-[:R]-(m) } AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { MATCH (n)-[:R]-() } AS c ORDER BY id",
        "MATCH (n:N) WHERE COUNT { (n)-[:R]-() } >= 2 RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) WHERE COUNT { (n)--() } >= 2 RETURN n.id AS id ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, size([(n)-[:R]-() | 1]) AS c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, size([(n)--() | 1]) AS c ORDER BY id",
        "MATCH (n:N)-[:R]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N)-[r]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N)-[r]-(m) RETURN n.id AS id, count(r) AS c ORDER BY id",
        "MATCH (n:N)-[r]-(m) RETURN n.id AS id, collect(r) AS c ORDER BY id",
        "MATCH (n:N) OPTIONAL MATCH (n)--(m) RETURN n.id AS id, count(m) AS c ORDER BY id",
        "MATCH (n:N) OPTIONAL MATCH (n)-[:R]-(m) WITH n, count(m) AS c RETURN n.id AS id, c ORDER BY id",
        "MATCH (n:N)-[:R]-(m) WITH n, m RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N)-[r:R]-(m) RETURN n.id AS id, r AS r, m.id AS m ORDER BY id, m",
        "MATCH (n:N) RETURN n.id AS id, EXISTS { (n)-[:R]-() } AS e ORDER BY id" };
    for (String q : qs) {
      final List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext())
          out.add(rs.next().toJSON().toString());
      } catch (Exception e) {
        out.add("ERR " + e);
      }
      System.out.println(q + " -> " + out);
    }
    db.close();
  }
}
