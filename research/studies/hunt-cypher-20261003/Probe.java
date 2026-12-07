import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Probe {
  public static void main(String[] a) throws Exception {
    Database db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> {
      db.command("opencypher", "CREATE (a:A {id: 1, x: 5, n: null})-[:R {eid: 1, w: 2.5}]->(b:A:B {id: 2, x: 'abc', t: ['a','b']}), (c {id: 3})");
    });
    String[] qs = {
      "MATCH (n) RETURN n",
      "MATCH (n) RETURN n, n.id AS id",
      "MATCH p = (a)-[r]->(b) RETURN p, r, a.x, labels(b), keys(a), properties(a)",
      "RETURN 1 AS i, 1.0 AS f, 'x' AS s, [1, null] AS l, {a: 1, b: null} AS m, null AS z, true AS b",
      "MATCH (n) RETURN n.id ORDER BY n.id",
      "MATCH (n) RETURN count(*)",
      "MATCH (n) RETURN labels(n) AS l, n.id AS id",
    };
    for (String q : qs) {
      System.out.println("== " + q);
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext()) {
          Result r = rs.next();
          System.out.print("  isElement=" + r.isElement() + " names=" + r.getPropertyNames() + " :");
          for (String k : r.getPropertyNames()) {
            Object v = r.getProperty(k);
            System.out.print(" " + k + "=" + (v == null ? "null" : v.getClass().getName() + ":" + v));
          }
          System.out.println();
        }
      } catch (Exception e) {
        System.out.println("  ERR " + e);
      }
    }
    db.close();
  }
}
