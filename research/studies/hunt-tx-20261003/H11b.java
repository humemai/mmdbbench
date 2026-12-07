import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
public class H11b {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    RID[] r = new RID[2];
    db.transaction(() -> { r[0] = db.newVertex("V").set("name", "a").save().getIdentity(); r[1] = db.newVertex("V").set("name", "b").save().getIdentity(); });
    ExecutorService other = Executors.newSingleThreadExecutor();
    db.begin();
    db.lookupByRID(r[0], true).asVertex().newEdge("U", db.lookupByRID(r[1], true).asVertex());
    other.submit(() -> db.transaction(() -> db.lookupByRID(r[1], true).asVertex().delete())).get();
    db.commit();
    other.shutdown();
    for (String[] q : new String[][] {{"sql", "SELECT expand(out('U')) FROM V WHERE name = 'a'"}, {"sql", "SELECT name, out('U').size() AS n FROM V"}, {"sql", "SELECT FROM U"},
        {"opencypher", "MATCH (x:V {name: 'a'})-[:U]->(y) RETURN y.name AS name, id(y) AS id"}, {"opencypher", "MATCH (x:V)-[e:U]->(y) RETURN count(e) AS c"}, }) {
      try (ResultSet rs = db.query(q[0], q[1])) { List<String> rows = new ArrayList<>(); while (rs.hasNext()) rows.add(rs.next().toJSON().toString()); System.out.println(q[0] + ": " + q[1] + " -> " + rows); }
      catch (Exception e) { System.out.println(q[0] + ": " + q[1] + " -> " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); }
    }
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) { Result cr = rs.next(); for (String p : cr.getPropertyNames()) { Object v = cr.getProperty(p); String sv = String.valueOf(v); if (!sv.equals("0") && !sv.equals("[]") && !sv.equals("{}")) System.out.println("CHECK DATABASE " + p + " = " + (sv.length() > 300 ? sv.substring(0, 300) : sv)); } }
    db.close();
  }
}
