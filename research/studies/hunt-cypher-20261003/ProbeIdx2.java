import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ProbeIdx2 {
  static Database db;

  public static void main(String[] a) throws Exception {
    db = new DatabaseFactory(a[0]).create();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    db.transaction(() -> db.command("opencypher", "CREATE (:A {id: 1, x: 3}), (:A {id: 2, x: 'abc'}), (:A {id: 3, x: 2.5})"));
    run("CREATE INDEX FOR (n:A) ON (n.x)");
    System.out.println("after failed DDL: A.x property = " + db.getSchema().getType("A").getPropertyIfExists("x") + (db.getSchema().getType("A").getPropertyIfExists("x") != null ? " type " + db.getSchema().getType("A").getPropertyIfExists("x").getType() : "") + ", indexes " + db.getSchema().getType("A").getAllIndexes(true));
    run("MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id");
    run("MATCH (n:A {id: 2}) SET n.y = 1 RETURN n.id AS id, n.x AS x, n.y AS y");
    run("MATCH (n:A {id: 3}) SET n.y = 1 RETURN n.id AS id, n.x AS x, n.y AS y");
    run("CREATE (n:A {id: 4, x: 'def'}) RETURN n.id AS id, n.x AS x");
    run("CREATE (n:A {id: 5, x: 4.5}) RETURN n.id AS id, n.x AS x");
    run("MATCH (n:A {id: 1}) SET n:D RETURN n.id AS id, n.x AS x");
    run("MATCH (n:A {id: 2}) SET n:D RETURN n.id AS id, n.x AS x");
    run("MATCH (n:A) RETURN n.id AS id, n.x AS x ORDER BY id");
    db.close();
  }

  static void run(String q) {
    final List<String> out = new ArrayList<>();
    try {
      db.begin();
      try (ResultSet rs = db.command("opencypher", q)) {
        while (rs.hasNext())
          out.add(rs.next().toJSON().toString());
      }
      db.commit();
    } catch (Exception e) {
      if (db.isTransactionActive())
        db.rollback();
      Throwable c = e;
      while (c.getCause() != null)
        c = c.getCause();
      out.add("ERR " + e.getClass().getSimpleName() + " / root " + c);
    }
    System.out.println(q + " -> " + out);
  }
}
