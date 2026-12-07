// REMOVE WHEN: see GavBoolMid.java. Does SQL MATCH over the view show #10434's shape? Same graph as GavBoolMid, SQL MATCH forms, with the view
// and after DROP GRAPH ANALYTICAL VIEW.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class SqlMatch {
  static final String[] Q = {
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b, where: (b = true)}-R->{type: N, as: c} RETURN a, b, c)",
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b, where: (b)}-R->{type: N, as: c} RETURN a, b, c)",
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b, where: (NOT b)}-R->{type: N, as: c} RETURN a, b, c)",
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b}-R->{type: N, as: c, where: (b)} RETURN a, b, c)",
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b}-R->{type: N, as: c} WHERE b.b = true RETURN a, b, c)",
    "SELECT count(*) AS c FROM (MATCH {type: N, as: a}-R->{type: N, as: b}-R->{type: N, as: c} WHERE b.b RETURN a, b, c)",
  };
  public static void main(String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    final DatabaseFactory f = new DatabaseFactory(args[0] + "/s"); if (f.exists()) f.open().drop(); final Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE N"); db.command("sql", "CREATE PROPERTY N.id LONG"); db.command("sql", "CREATE PROPERTY N.b BOOLEAN");
    db.command("sql", "CREATE PROPERTY N.i LONG"); db.command("sql", "CREATE PROPERTY N.s STRING"); db.command("sql", "CREATE EDGE TYPE R");
    Random r = new Random(5); List<RID> v = new ArrayList<>();
    db.transaction(() -> { for (int i = 0; i < 40; i++) { var x = db.newVertex("N").set("id", (long) i).set("i", (long) (i % 3)).set("s", i % 2 == 0 ? "x" : "y"); int t = i % 3; if (t < 2) x.set("b", t == 0); v.add(x.save().getIdentity()); }
      for (int i = 0; i < 120; i++) v.get(r.nextInt(40)).asVertex().modify().newEdge("R", v.get(r.nextInt(40)).asVertex()); });
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (N) EDGE TYPES (R) PROPERTIES (id, i, s) UPDATE MODE SYNCHRONOUS");
    for (int i = 0; i < 300; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(100); }
    List<String> with = new ArrayList<>(); for (String q : Q) with.add(c(db, q));
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    for (int k = 0; k < Q.length; k++) { String wo = c(db, Q[k]); System.out.printf("RESULT %-5s with %-8s without %-8s %s%n", with.get(k).equals(wo) ? "same" : "DIFF", with.get(k), wo, Q[k]); }
    db.drop();
  }
  static String c(Database db, String q) { try (ResultSet rs = db.query("sql", q)) { return String.valueOf(rs.next().<Object>getProperty("c")); } catch (Throwable t) { return "EXC:" + t.getClass().getSimpleName(); } }
}
