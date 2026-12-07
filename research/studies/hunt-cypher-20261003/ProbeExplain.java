import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeExplain {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    db.transaction(() -> db.command("opencypher", "CREATE (a:N {id: 1}), (b:N {id: 2}), (c:N {id: 3}), (a)-[:R]->(a), (a)-[:R]->(b), (c)-[:R]->(c), (c)-[:S]->(b)"));
    for (String q : new String[] { "MATCH (n:N)-[:R]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N)-[r]-(m) RETURN n.id AS id, count(*) AS c ORDER BY id",
        "MATCH (n:N) OPTIONAL MATCH (n)-[:R]-(m) WITH n, count(m) AS c RETURN n.id AS id, c ORDER BY id",
        "MATCH (n:N) RETURN n.id AS id, COUNT { (n)-[:R]-() } AS c ORDER BY id",
        "MATCH (n:N) WHERE COUNT { (n)-[:R]-() } = 2 RETURN n.id AS id ORDER BY id",
        "MATCH (n:N:A)-[r]-(m) RETURN count(*) AS c" }) {
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) {
        while (rs.hasNext()) {
          Result r = rs.next();
          Object p = r.getProperty("executionPlanAsString");
          System.out.println("== " + q + "\n" + (p != null ? p : r.toJSON()));
        }
      }
    }
    db.close();
  }
}
