import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;

/** The options-map examples of dijkstra() and shortestPath() from the SQL path functions reference page, with the RIDs of a four-vertex chain. Usage: java SqlPathOptionsMap DB_ROOT. */
public class SqlPathOptionsMap {
  static Database db;

  static void run(String sql) {
    String out;
    try (ResultSet rs = db.query("sql", sql)) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext())
        sb.append(rs.next().toJSON());
      out = sb.toString();
    } catch (Exception e) {
      out = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0];
    }
    System.out.println("  " + sql + "\n      -> " + out);
  }

  public static void main(String[] args) {
    System.out.println("java " + System.getProperty("java.version") + ", " + Constants.getRawVersion());
    DatabaseFactory f = new DatabaseFactory(new File(args[0], "optmap").getPath());
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.getSchema().createVertexType("Person");
    db.getSchema().createEdgeType("KNOWS");
    RID[] r = new RID[4];
    db.transaction(() -> {
      MutableVertex[] v = new MutableVertex[4];
      for (int i = 0; i < 4; i++) {
        v[i] = db.newVertex("Person").set("name", "p" + i).save();
        r[i] = v[i].getIdentity();
      }
      for (int i = 0; i < 3; i++)
        v[i].newEdge("KNOWS", v[i + 1], "weight", 1.0).save();
    });
    String a = r[0].toString(), b = r[3].toString(), c = r[1].toString();
    System.out.println("chain p0 -> p1 -> p2 -> p3, RIDs " + java.util.Arrays.toString(r));
    System.out.println("-- the documented examples (the page writes #12:0 and #12:5 for the two vertices)");
    run("SELECT dijkstra(" + a + ", " + b + ", 'weight', { direction: 'OUT', maxDepth: 20 }) AS path");
    run("SELECT shortestPath(" + a + ", " + b + ", { direction: 'BOTH', edgeTypeNames: ['KNOWS'], maxDepth: 6 }) AS path");
    run("SELECT shortestPath(" + a + ", " + b + ", 'BOTH', 'KNOWS', { maxDepth: 6 }) AS path");
    System.out.println("-- the same maps without maxDepth");
    run("SELECT dijkstra(" + a + ", " + b + ", 'weight', { direction: 'OUT' }) AS path");
    run("SELECT shortestPath(" + a + ", " + b + ", { direction: 'BOTH', edgeTypeNames: ['KNOWS'] }) AS path");
    System.out.println("-- the same maps with the key quoted");
    run("SELECT dijkstra(" + a + ", " + b + ", 'weight', { direction: 'OUT', 'maxDepth': 20 }) AS path");
    run("SELECT shortestPath(" + a + ", " + b + ", { direction: 'BOTH', edgeTypeNames: ['KNOWS'], 'maxDepth': 6 }) AS path");
    System.out.println("-- the option works when quoted: maxDepth 1 on a 3 hop path");
    run("SELECT shortestPath(" + a + ", " + b + ", { 'maxDepth': 1 }) AS path");
    System.out.println("-- any map literal with an unquoted maxDepth key");
    run("SELECT { maxDepth: 1 } AS m");
    run("SELECT { MAXDEPTH: 1 } AS m");
    run("SELECT { 'maxDepth': 1 } AS m");
    run("SELECT { limit: 1, skip: 2, direction: 'OUT' } AS m");
    db.close();
    f.open().drop();
    System.exit(0);
  }
}
