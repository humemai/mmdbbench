import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeMisc {
  public static void main(String[] a) throws Exception {
    final Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher",
        "CREATE (a:A {id: 1}), (b:B {id: 2}), (c:A:B {id: 3}), (d {id: 4}), (e:C {id: 5}), (a)-[:R]->(b), (a)-[:S]->(c), (b)-[:T]->(d), (c)-[:R]->(e)"));
    final String[] qs = {
        "MATCH (n) WHERE (false) RETURN n.id AS id", "MATCH (n) WHERE (true) RETURN n.id AS id ORDER BY id",
        "MATCH (n) WHERE (null) RETURN n.id AS id", "MATCH (n) WHERE (n.id > 2) AND (true) RETURN n.id AS id ORDER BY id",
        "MATCH (n) WHERE n.id > 2 AND (true) RETURN n.id AS id ORDER BY id", "MATCH (n) WHERE true RETURN count(*) AS c",
        "RETURN (true) AS x", "RETURN (true) AND (false) AS x", "WITH 1 AS x WHERE (true) RETURN x",
        "MATCH (n) WHERE (n.id = 1) OR (false) RETURN n.id AS id",
        "MATCH (n:!A) RETURN n.id AS id ORDER BY id", "MATCH (n) WHERE n:!A RETURN n.id AS id ORDER BY id",
        "MATCH (n:!B) RETURN n.id AS id ORDER BY id", "MATCH (n:%) RETURN n.id AS id ORDER BY id", "MATCH (n) WHERE n:% RETURN n.id AS id ORDER BY id",
        "MATCH (n:!%) RETURN n.id AS id ORDER BY id", "MATCH (n:A&!B) RETURN n.id AS id ORDER BY id", "MATCH (n:(A|C)&!B) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A|!B) RETURN n.id AS id ORDER BY id", "MATCH (n) WHERE n:A&!B RETURN n.id AS id ORDER BY id",
        "MATCH (a)-[r:!R]->(b) RETURN type(r) AS t ORDER BY t", "MATCH (a)-[r:!R&!S]->(b) RETURN type(r) AS t ORDER BY t",
        "MATCH (a)-[r:%]->(b) RETURN type(r) AS t ORDER BY t", "MATCH (a)-[r]->(b) WHERE r:!R RETURN type(r) AS t ORDER BY t",
        "MATCH (n IS !A) RETURN n.id AS id ORDER BY id", "MATCH (n:!A:B) RETURN n.id AS id ORDER BY id" };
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
