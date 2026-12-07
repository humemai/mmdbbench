import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeIdx3 {
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    final String[] qs = { "MATCH (n:A {x: 2.5}) RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x = 2.5 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x > 2.2 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x >= 2.5 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x < 2.7 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x > 2 AND n.x < 3 RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) WHERE n.x = 2 RETURN n.id AS id ORDER BY id", "MATCH (n:A) WHERE n.x IN [2.5, 7] RETURN n.id AS id ORDER BY id",
        "MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id" };
    for (String mode : new String[] { "noindex", "index" }) {
      final Database db = new DatabaseFactory(a[0] + "-" + mode).create();
      db.transaction(() -> db.command("opencypher", "CREATE (:A {id: 1, x: 3}), (:A {id: 2, x: 2.5}), (:A {id: 3, x: 2}), (:A {id: 4, x: 7.9})"));
      if (mode.equals("index"))
        db.command("opencypher", "CREATE INDEX FOR (n:A) ON (n.x)");
      System.out.println("== " + mode + ": A.x " + (db.getSchema().getType("A").getPropertyIfExists("x") == null ? "undeclared" : db.getSchema().getType("A").getPropertyIfExists("x").getType()));
      for (String q : qs) {
        final List<String> out = new ArrayList<>();
        try (ResultSet rs = db.query("opencypher", q)) {
          while (rs.hasNext())
            out.add(rs.next().toJSON().toString());
        }
        System.out.println(q + " -> " + out);
      }
      db.close();
    }
  }
}
