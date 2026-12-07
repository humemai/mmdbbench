import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
public class H11c {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    RID[] r = new RID[3];
    db.transaction(() -> { r[0] = db.newVertex("V").set("name", "a").save().getIdentity(); r[1] = db.newVertex("V").set("name", "b").save().getIdentity(); });
    ExecutorService other = Executors.newSingleThreadExecutor();
    db.begin();
    db.lookupByRID(r[0], true).asVertex().newEdge("U", db.lookupByRID(r[1], true).asVertex());
    other.submit(() -> db.transaction(() -> db.lookupByRID(r[1], true).asVertex().delete())).get();
    db.commit();
    other.shutdown();
    db.transaction(() -> r[2] = db.newVertex("V").set("name", "c").save().getIdentity());
    System.out.println("b was " + r[1] + ", new vertex c is " + r[2]);
    for (String[] q : new String[][] {{"sql", "SELECT expand(out('U')) FROM V WHERE name = 'a'"}, {"opencypher", "MATCH (x:V {name: 'a'})-[:U]->(y) RETURN y.name AS name"}, {"opencypher", "MATCH (x)-[:U]->(y:V {name: 'c'}) RETURN x.name AS name"}}) {
      try (ResultSet rs = db.query(q[0], q[1])) { List<String> rows = new ArrayList<>(); while (rs.hasNext()) rows.add(rs.next().toJSON().toString()); System.out.println(q[1] + " -> " + rows); }
      catch (Exception e) { System.out.println(q[1] + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
    }
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) { Result cr = rs.next(); System.out.println("CHECK DATABASE invalidLinks = " + cr.getProperty("invalidLinks") + ", warnings = " + cr.getProperty("warnings")); }
    db.close();
  }
}
