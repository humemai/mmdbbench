// REMOVE WHEN: see GavBoolMid.java. The issue's console reproduction, statement by statement (embedded).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

public class Console {
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    DatabaseFactory f = new DatabaseFactory(a[0] + "/c"); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE N"); db.command("sql", "CREATE PROPERTY N.flag BOOLEAN"); db.command("sql", "CREATE EDGE TYPE R");
    db.transaction(() -> db.command("opencypher", "CREATE (a:N {flag: false})-[:R]->(b:N {flag: true})-[:R]->(c:N {flag: false})").close());
    String q1 = "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.flag RETURN count(*) AS c", q2 = "MATCH (a:N)-[:R]->(b:N)-[:R]->(c:N) WHERE b.flag = true RETURN count(*) AS c";
    System.out.println("RESULT no view yet: " + c(db, q1) + " / " + c(db, q2));
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (N) EDGE TYPES (R) UPDATE MODE SYNCHRONOUS");
    for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(100); }
    System.out.println("RESULT with view: " + c(db, q1) + " / " + c(db, q2));
    db.drop();
  }
  static Object c(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return rs.next().getProperty("c"); } }
}
