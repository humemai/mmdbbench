// REMOVE WHEN: the 10258 stale-column finding is filed and verified on its fix.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
/** Triangle with ids 2, 3, 4 over a SYNCHRONOUS Graph Analytical View; one property edit committed after the view is built. */
public class StaleCol {
  static final String PUSH = "MATCH (a:P)-[:K]-(b:P)-[:K]-(c:P)-[:K]-(a) WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n";
  static final String ROWS = "MATCH (a:P)-[:K]-(b:P)-[:K]-(c:P)-[:K]-(a) WITH a, b, c WHERE a.id < b.id AND b.id < c.id RETURN count(*) AS n";
  static long q(Database db, String s) { try (ResultSet rs = db.query("opencypher", s)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
  public static void main(String[] args) throws Exception {
    System.out.println("java=" + System.getProperty("java.version"));
    for (String edit : new String[] { "remove id of b", "set id of b = 2.5 (b was 3 as LONG)", "set id of b = 'x'", "none" }) {
      DatabaseFactory f = new DatabaseFactory(args[0]); if (f.exists()) f.open().drop(); Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K");
      db.begin(); RID[] r = new RID[3]; long[] ids = {2, 3, 4};
      for (int i = 0; i < 3; i++) { var v = db.newVertex("P").set("id", ids[i]); v.save(); r[i] = v.getIdentity(); }
      r[0].asVertex().newEdge("K", r[1]).save(); r[1].asVertex().newEdge("K", r[2]).save(); r[2].asVertex().newEdge("K", r[0]).save(); db.commit();
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P) EDGE TYPES (K) PROPERTIES (id) UPDATE MODE SYNCHRONOUS"); Thread.sleep(4000);
      long before = q(db, PUSH);
      db.begin(); var m = r[1].asVertex().modify();
      switch (edit) { case "remove id of b" -> m.remove("id"); case "set id of b = 2.5 (b was 3 as LONG)" -> m.set("id", 2.5); case "set id of b = 'x'" -> m.set("id", "x"); default -> {} }
      m.save(); long inTx = q(db, PUSH); db.commit(); Thread.sleep(500);
      System.out.println("edit=" + edit + " | before=" + before + " | inTx=" + inTx + " | pushdown=" + q(db, PUSH) + " | rows(WITH)=" + q(db, ROWS)
        + " | idIsNull=" + q(db, "MATCH (n:P) WHERE n.id IS NULL RETURN count(*) AS n") + " | countId=" + q(db, "MATCH (n:P) RETURN count(n.id) AS n")
        + " | pairs a.id<b.id=" + q(db, "MATCH (a:P)-[:K]->(b:P) WHERE a.id < b.id RETURN count(*) AS n"));
      db.drop();
    }
  }
}
