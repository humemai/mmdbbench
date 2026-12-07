// REMOVE WHEN: the SQL MATCH candidates are filed and closed. Cand1 plus the EXPLAIN of the wrong query.
import com.arcadedb.database.*; import com.arcadedb.graph.MutableVertex; import com.arcadedb.query.sql.executor.*; import java.nio.file.*;
/** SQL MATCH: start node of a supertype V + .outE('R2'){as:e}.inV(){type:A} (subtype): the edge type 'R2' is ignored, edges of every type come back. */
public class Cand1Plan {
  public static void main(String[] a) throws Exception {
    int n = a.length > 0 ? Integer.parseInt(a[0]) : 0;
    Path d = Files.createTempDirectory("c1"); DatabaseFactory f = new DatabaseFactory(d.resolve("db").toString()); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE VERTEX TYPE A EXTENDS V"); db.command("sql", "CREATE VERTEX TYPE C EXTENDS V"); db.command("sql", "CREATE EDGE TYPE R"); db.command("sql", "CREATE EDGE TYPE R2");
    db.begin();
    MutableVertex p = db.newVertex("C").set("id", 1).save(), q = db.newVertex("A").set("id", 2).save(), r = db.newVertex("A").set("id", 3).save();
    p.newEdge("R2", q).save(); p.newEdge("R", r).save();      // exactly one R2 edge: 1 -> 2
    for (int i = 0; i < n; i++) { MutableVertex x = db.newVertex("C").set("id", 10 + i).save(); x.newEdge("R", r).save(); }
    db.commit();
    String q1 = "MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){type: A, as: b} RETURN a.id as a, b.id as b";
    String q2 = "MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){as: b} RETURN a.id as a, b.id as b";
    for (String s : new String[] {q1, q2}) {
      int c = 0; StringBuilder sb = new StringBuilder();
      try (ResultSet rs = db.query("sql", s)) { while (rs.hasNext()) { Result x = rs.next(); c++; if (c <= 5) sb.append(" (" + x.getProperty("a") + "," + x.getProperty("b") + ")"); } }
      System.out.println(com.arcadedb.Constants.getVersion().split(" ")[0] + " rows=" + c + " (expected 1)" + sb + "   " + s);
    }
    try (ResultSet rs = db.query("sql", "EXPLAIN " + q1)) { System.out.println((String) rs.next().getProperty("executionPlanAsString")); }
    db.close(); System.exit(0);
  }
}
