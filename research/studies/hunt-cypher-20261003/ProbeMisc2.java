import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeMisc2 {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher",
        "CREATE (a:A {id: 1}), (b:B {id: 2}), (c:A:B {id: 3}), (d {id: 4}), (e:C {id: 5}), (a)-[:R]->(b), (a)-[:S]->(c), (b)-[:T]->(d), (c)-[:R]->(e)"));
    final String[] qs = {
        "WITH 1 AS x WHERE (true) RETURN x", "WITH 1 AS x WHERE (false) RETURN x", "WITH 1 AS x WHERE NOT (true) RETURN x",
        "WITH 1 AS x WHERE NOT (false) RETURN x", "WITH 1 AS x WHERE (null) RETURN x", "WITH 1 AS x WHERE NOT (null) RETURN x",
        "MATCH (n) WITH n WHERE (true) RETURN count(*) AS c", "MATCH (n) WITH n WHERE NOT (false) RETURN count(*) AS c",
        "MATCH (n) WITH n WHERE n.id > 2 AND (true) RETURN count(*) AS c", "MATCH (n) WITH n WHERE n.id > 2 OR (false) RETURN count(*) AS c",
        "MATCH (n) WHERE ((true)) RETURN count(*) AS c", "MATCH (n) WHERE (TRUE) RETURN count(*) AS c",
        "UNWIND [1, 2] AS x WITH x WHERE (true) RETURN x", "MATCH (n) OPTIONAL MATCH (n)-->(m) WHERE (true) RETURN count(m) AS c",
        "WITH true AS b MATCH (n) WHERE (b) RETURN count(*) AS c", "WITH 1 AS x WHERE (1 = 1) RETURN x", "WITH 1 AS x WHERE true RETURN x" };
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
