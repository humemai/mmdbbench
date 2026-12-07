import com.arcadedb.database.*; import com.arcadedb.query.sql.executor.*; import java.nio.file.*;
/** SQL MATCH: a typed target node with while/maxDepth and where:($depth >= 1) returns nothing. */
public class Cand2 {
  public static void main(String[] a) throws Exception {
    Path d = Files.createTempDirectory("c2"); DatabaseFactory f = new DatabaseFactory(d.resolve("db").toString()); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE A"); db.command("sql", "CREATE VERTEX TYPE C"); db.command("sql", "CREATE EDGE TYPE R");
    db.begin();
    var x = db.newVertex("A").set("id", 1).save(); var y = db.newVertex("C").set("id", 2).save();
    x.newEdge("R", y).save();
    db.commit();
    String[] qs = {
      "MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2)} RETURN a.id as a, b.id as b",
      "MATCH {type: A, as: a}.out('R'){as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b",
      "MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b",
      "MATCH {type: A, as: a}.out('R'){type: C, as: b, maxDepth: 2, where: ($depth >= 1)} RETURN a.id as a, b.id as b"};
    for (String s : qs) {
      int c = 0; try (ResultSet rs = db.query("sql", s)) { while (rs.hasNext()) { rs.next(); c++; } }
      System.out.println(com.arcadedb.Constants.getVersion().split(" ")[0] + " rows=" + c + "   " + s);
    }
    db.close(); System.exit(0);
  }
}
