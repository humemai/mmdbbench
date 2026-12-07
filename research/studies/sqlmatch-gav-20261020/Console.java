// REMOVE WHEN: see SqlMatchGav.java. The issue's console example of case 1, statement by statement (embedded).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class Console {
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    DatabaseFactory f = new DatabaseFactory(a[0] + "/c"); if (f.exists()) f.open().drop(); Database db = f.create();
    for (String s : new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A", "CREATE VERTEX TYPE C", "CREATE EDGE TYPE R"}) db.command("sql", s);
    db.transaction(() -> db.command("opencypher", System.getenv().getOrDefault("SETUP", "CREATE (v1:V), (v3:A), (v1)-[:R]->(v3), (v3)-[:R]->(v3)")).close());
    String[] q = {"SELECT count(*) AS n FROM (MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){type: C, as: d} RETURN a, b, c, d)",
                  "SELECT count(*) AS n FROM (MATCH {type: V, as: a}.out('R'){as: b}.out('R'){as: c}.out('R'){as: d} RETURN a, b, c, d)",
                  "SELECT count(*) AS n FROM (MATCH {type: V, as: a}.out('R'){as: b}.out('R'){type: C, as: c} RETURN a, b, c)"};
    for (String s : q) System.out.println("RESULT no view: " + c(db, s) + "   " + s);
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (V, A, C) EDGE TYPES (R) UPDATE MODE SYNCHRONOUS");
    for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(100); }
    for (String s : q) System.out.println("RESULT with view: " + c(db, s) + "   " + s);
    db.drop();
  }
  static Object c(Database db, String q) { try (ResultSet rs = db.query("sql", q)) { return rs.next().getProperty("n"); } }
}
