// REMOVE WHEN: the view's middle-node boolean predicate candidate (cypher-diff-20261017 view differential, 2026-10-20) is filed and verified.
// A chain a->b->c of N vertices with a BOOLEAN property b (true, false, null), a Graph Analytical View over them; each query answered with
// the view, then again after DROP GRAPH ANALYTICAL VIEW. Variants: where the predicate sits, bare vs compared, the view's PROPERTIES.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class GavBoolMid {
  static final String[] Q = {
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b = true RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE NOT b.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b = false RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE a.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE c.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N) WHERE b.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N) WHERE a.b RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b RETURN a.id AS x, c.id AS y",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b AND a.id <> c.id RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.i > 0 RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.s = 'x' RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b IS NULL RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b IS NOT NULL RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE coalesce(b.b, false) RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b OR b.i = 1 RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.b XOR false RETURN count(*) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) RETURN count(b.b) AS c",
    "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.i = 1 AND b.b RETURN count(*) AS c",
  };
  public static void main(String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    for (String props : new String[]{"(id, b, i, s)", "(id, i, s)", "(id)"}) for (String mode : new String[]{"SYNCHRONOUS", "OFF"}) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/g"); if (f.exists()) f.open().drop(); final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE N"); db.command("sql", "CREATE PROPERTY N.id LONG"); db.command("sql", "CREATE PROPERTY N.b BOOLEAN");
      db.command("sql", "CREATE PROPERTY N.i LONG"); db.command("sql", "CREATE PROPERTY N.s STRING"); db.command("sql", "CREATE EDGE TYPE R");
      Random r = new Random(5); List<RID> v = new ArrayList<>();
      db.transaction(() -> { for (int i = 0; i < 40; i++) { var x = db.newVertex("N").set("id", (long) i).set("i", (long) (i % 3)).set("s", i % 2 == 0 ? "x" : "y"); int t = i % 3; if (t < 2) x.set("b", t == 0); v.add(x.save().getIdentity()); }
        for (int i = 0; i < 120; i++) v.get(r.nextInt(40)).asVertex().modify().newEdge("R", v.get(r.nextInt(40)).asVertex()); });
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (N) EDGE TYPES (R) PROPERTIES " + props + " UPDATE MODE " + mode);
      for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(100); }
      List<String> with = new ArrayList<>(); for (String q : Q) with.add(ans(db, q));
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      for (int k = 0; k < Q.length; k++) { String wo = ans(db, Q[k]);
        System.out.printf("RESULT %-18s %-11s %-6s with view %-12s without %-12s %s%n", "PROPERTIES " + props, mode, with.get(k).equals(wo) ? "same" : "DIFF", trunc(with.get(k)), trunc(wo), Q[k]); }
      db.drop();
    }
  }
  static String trunc(String s) { return s.length() > 12 ? s.substring(0, 9) + "..." : s; }
  static String ans(Database db, String q) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) { Result r = rs.next(); rows.add(r.getPropertyNames().stream().sorted().map(n -> String.valueOf(r.<Object>getProperty(n))).toList().toString()); } }
    catch (Throwable t) { return "EXC " + t.getClass().getSimpleName(); }
    if (rows.size() == 1) return rows.get(0); Collections.sort(rows); return rows.size() + "rows#" + Integer.toHexString(rows.hashCode());
  }
}
