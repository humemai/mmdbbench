// REMOVE WHEN: see run.sh. ShortestMin: Cypher shortestPath()/allShortestPaths() with lower and upper hop bounds (the PR changed the upper bound handed to SQLFunctionShortestPath from max+1 to max); prints every answer so two builds can be diffed.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ShortestMin {
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.getSchema().createVertexType("V"); db.getSchema().createEdgeType("E"); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    Random r = new Random(11); int N = 9;
    db.transaction(() -> { MutableVertex[] vs = new MutableVertex[N]; for (int i = 0; i < N; i++) { vs[i] = db.newVertex("V").set("id", i); vs[i].save(); } for (int i = 0; i < 16; i++) vs[r.nextInt(N)].newEdge("E", vs[r.nextInt(N)]).save(); });
    String[] bounds = {"*", "*1", "*2", "*3", "*1..1", "*1..2", "*2..2", "*2..3", "*3..3", "*0..2", "*0..1", "*2..", "*..2", "*1..0", "*0", "*0..0"};
    String[] dirs = {"-%s->", "<-%s-", "-%s-"};
    int n = 0;
    for (String fn : new String[] {"shortestPath", "allShortestPaths"}) for (String b : bounds) for (String dr : dirs) for (int s = 0; s < N; s += 2) for (int t = 1; t < N; t += 2) {
      String q = "MATCH (a:V {id: " + s + "}), (b:V {id: " + t + "}) MATCH p = " + fn + "((a)" + String.format(dr, "[:E" + b + "]") + "(b)) RETURN length(p) AS l ORDER BY l";
      String res; try (ResultSet rs = db.query("opencypher", q)) { List<Object> ls = new ArrayList<>(); while (rs.hasNext()) ls.add(rs.next().getProperty("l")); res = ls.toString(); } catch (Throwable e) { res = "THROWS " + e.getClass().getSimpleName(); }
      System.out.println("RESULT " + fn + " " + b + " " + dr + " " + s + "->" + t + " : " + res); n++; }
    System.out.println("RESULT total " + n); db.close();
  }
}
