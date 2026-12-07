// REMOVE WHEN: see ../run-idx.sh. Prints the openCypher plans of a few predicates on the indexed database, to confirm the indexes are used.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class Explain {
  public static void main(String[] a) {
    Database db = new DatabaseFactory(a[0]).open(com.arcadedb.engine.ComponentFile.MODE.READ_ONLY);
    for (String q : new String[]{"MATCH (n:N) WHERE n.i = 3 RETURN count(*) AS c", "MATCH (n:N) WHERE n.i IN [10, 2, 3] RETURN count(*) AS c",
        "MATCH (n:N) WHERE n.f > 2.0 RETURN count(*) AS c", "MATCH (n:N) WHERE n.s = 'a' RETURN count(*) AS c", "MATCH (n:N {g: 2}) RETURN count(*) AS c",
        "MATCH (p:Person) WHERE p.age >= 30 AND p.age < 40 RETURN count(*) AS c", "MATCH ()-[r:R]->() WHERE r.w = 3 RETURN count(*) AS c"}) {
      try (ResultSet rs = db.query("opencypher", "EXPLAIN " + q)) {
        String plan = rs.getExecutionPlan().map(p -> p.prettyPrint(0, 2)).orElse(rs.hasNext() ? rs.next().toJSON().toString() : "?");
        System.out.println("RESULT " + q + "\n" + plan.replaceAll("(?m)^", "    ").substring(0, Math.min(plan.length() + 4 * plan.split("\n").length, 900)));
      } catch (Throwable t) { System.out.println("RESULT " + q + " -> " + t); }
    }
  }
}
