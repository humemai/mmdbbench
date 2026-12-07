// REMOVE WHEN: the SQL MATCH candidates are filed and closed.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.nio.file.*;

/** Cand2 with N extra unconnected C vertices: with N=0 the planner may start from b (type C); with N large it starts from a (type A). Prints rows and the plan's first step. */
public class Cand2Root {
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]);
    Path d = Files.createTempDirectory("c2r"); DatabaseFactory f = new DatabaseFactory(d.resolve("db").toString()); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE VERTEX TYPE C"); db.command("sql", "CREATE EDGE TYPE R");
    db.begin();
    var x = db.newVertex("A").set("id", 1).save(); var y = db.newVertex("C").set("id", 2).save();
    x.newEdge("R", y).save();
    for (int i = 0; i < n; i++) db.newVertex("C").set("id", 100 + i).save();
    db.commit();
    String q = "MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b";
    int c = 0; try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) { rs.next(); c++; } }
    String plan;
    try (ResultSet rs = db.query("sql", "EXPLAIN " + q)) { plan = rs.next().getProperty("executionPlanAsString"); }
    String first = plan.lines().filter(l -> l.contains("SET {") || l.contains("FETCH FROM") || l.contains("MATCH")).limit(3).reduce("", (p, l) -> p + " | " + l.trim());
    System.out.println(com.arcadedb.Constants.getVersion().split(" ")[0] + " extraC=" + n + " rows=" + c + " (expected 1)" + first); if (a.length > 1) System.out.println(plan);
    db.close(); System.exit(0);
  }
}
