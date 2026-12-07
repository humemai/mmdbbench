// REMOVE WHEN: see GavLightFuzz.java. Positive control for the fuzz's in-transaction oracle: #10376's shape on a declared type
// (UNIDIRECTIONAL LIGHTWEIGHT W, two twins a->b committed, then in one transaction delete one twin and count the incoming side).
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;

public class Twin10376 {
  public static void main(String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    for (String decl : new String[]{"UNIDIRECTIONAL LIGHTWEIGHT", "LIGHTWEIGHT", "UNIDIRECTIONAL"}) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + decl.replace(' ', '_')); if (f.exists()) f.open().drop(); final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE W " + decl);
      RID[] ab = new RID[2];
      db.transaction(() -> { Vertex a = db.newVertex("P").save(), b = db.newVertex("P").save(); a.newEdge("W", b); a.newEdge("W", b); ab[0] = a.getIdentity(); ab[1] = b.getIdentity(); });
      db.begin();
      for (Edge e : ab[0].asVertex().getEdges(Vertex.DIRECTION.OUT, "W")) { e.delete(); break; }
      String in = c(db, "MATCH ()<-[r:W]-() RETURN count(r) AS c") + "/" + c(db, "MATCH ()-[r:W]->() RETURN count(r) AS c");
      db.commit();
      String after = c(db, "MATCH ()<-[r:W]-() RETURN count(r) AS c") + "/" + c(db, "MATCH ()-[r:W]->() RETURN count(r) AS c");
      System.out.printf("RESULT %-27s in-tx in/out %s  after commit in/out %s  (expected 1/1)%n", decl, in, after);
      db.drop();
    }
    System.out.println("RESULT DONE");
  }
  static String c(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return String.valueOf(rs.next().<Object>getProperty("c")); } catch (Throwable e) { return "EXC:" + e.getClass().getSimpleName(); } }
}
