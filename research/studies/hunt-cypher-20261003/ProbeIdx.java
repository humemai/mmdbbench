import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeIdx {
  static Database db;

  public static void main(String[] a) throws Exception {
    db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    final boolean pre = a.length < 2 || a[1].equals("pre");
    if (pre)
      db.command("opencypher", "CREATE INDEX FOR (n:A) ON (n.x)");
    db.transaction(() -> {
      db.command("opencypher", "CREATE (:A {id: 1, x: 3}), (:A {id: 2, x: 3.0}), (:A {id: 3, x: '3'}), (:A {id: 4, x: 2.5}), (:A {id: 5, x: true}), (:A {id: 6, x: [3]}), (:A {id: 7, x: 'abc'}), (:A {id: 8, x: 10}), (:A {id: 9, x: '10'})");
    });
    if (!pre)
      try {
        db.command("opencypher", "CREATE INDEX FOR (n:A) ON (n.x)");
      } catch (Exception e) {
        System.out.println("CREATE INDEX failed: " + e);
        Throwable c = e.getCause();
        while (c != null) {
          System.out.println("  cause: " + c);
          c = c.getCause();
        }
      }
    System.out.println("schema A.x: " + db.getSchema().getType("A").getPropertyIfExists("x") + " indexes: " + db.getSchema().getType("A").getAllIndexes(true));
    String[] qs = { "MATCH (n:A {x: 3}) RETURN n.id AS id ORDER BY id", "MATCH (n:A {x: 3.0}) RETURN n.id AS id ORDER BY id",
        "MATCH (n:A {x: '3'}) RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = 3 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x = 3.0 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = '3' RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x IN [3] RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x IN ['3', 2.5] RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x > 2 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x >= 3 AND n.x < 4 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x > '2' RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = true RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x = 'true' RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = [3] RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x = 10 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = '10' RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x STARTS WITH '1' RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x < 3 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id" };
    for (String q : qs) {
      final List<String> out = new ArrayList<>();
      try (ResultSet rs = db.query("opencypher", q)) {
        while (rs.hasNext()) {
          Result r = rs.next();
          out.add(r.toJSON().toString());
        }
      } catch (Exception e) {
        out.add("ERR " + e);
      }
      System.out.println(q + " -> " + out);
    }
    String[] ws = { "MERGE (n:A {x: 3.0}) RETURN n.id AS id", "MERGE (n:A {x: '3'}) RETURN n.id AS id", "MERGE (n:A {x: 3}) RETURN n.id AS id" };
    for (String w : ws) {
      db.begin();
      try (ResultSet rs = db.command("opencypher", w)) {
        final List<String> out = new ArrayList<>();
        while (rs.hasNext())
          out.add(rs.next().toJSON().toString());
        System.out.println(w + " -> " + out);
      } catch (Exception e) {
        System.out.println(w + " -> ERR " + e);
      }
      db.rollback();
    }
    db.close();
  }
}
