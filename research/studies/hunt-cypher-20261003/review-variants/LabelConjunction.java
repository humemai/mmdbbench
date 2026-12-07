import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

public class LabelConjunction {
  public static void main(String[] args) {
    Database db = new DatabaseFactory(args[0]).create();
    db.transaction(() -> db.command("opencypher", "CREATE (:N {id: 1}), (:A {id: 2}), (:N:A {id: 3}), (:N:A {id: 4})-[:R]->(:N {id: 5}), (:N {id: 6})-[:R]->(:N {id: 7})"));
    for (String q : new String[] {
        "MATCH (n:N:A) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N&A) RETURN n.id AS id ORDER BY id",
        "MATCH (n:N:A)-[r]-(m) RETURN n.id AS id, m.id AS m ORDER BY id, m",
        "MATCH (n:N:A)-[r]-(m) RETURN count(*) AS c",
        "EXPLAIN MATCH (n:N:A) RETURN n.id AS id ORDER BY id" }) {
      try (ResultSet rs = db.query("opencypher", q)) {
        StringBuilder sb = new StringBuilder();
        while (rs.hasNext()) { var r = rs.next(); Object p = r.getProperty("executionPlanAsString"); sb.append(p != null ? "\n" + p : r.toJSON() + " "); }
        System.out.println(q + "  ->  " + sb);
      } catch (Exception e) { System.out.println(q + "  ->  " + e); }
    }
    db.close();
  }
}
