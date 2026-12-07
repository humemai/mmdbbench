// REMOVE WHEN: the Graph Analytical View degree after a regular edge to a vertex deleted in the same transaction (algo fuzz, 2026-10-19) is filed and verified on its fix.
// java GavDegNeg.java <dir> <SYNCHRONOUS|ASYNCHRONOUS|none> <selfloop 0|1> ; prints algo.degree per vertex after the commit and after a reopen. RESULT lines only; ends with RESULT DONE.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.olap.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

public class GavDegNeg {
  static void deg(Database db, String tag) {
    StringBuilder sb = new StringBuilder("RESULT " + tag + " algo.degree [node,in,out,deg]:");
    try (ResultSet rs = db.query("opencypher", "CALL algo.degree() YIELD node, inDegree, outDegree, degree RETURN id(node) AS n, inDegree AS i, outDegree AS o, degree AS d ORDER BY n")) {
      while (rs.hasNext()) { Result r = rs.next(); sb.append(" [").append(r.<Object>getProperty("n")).append(',').append(r.<Object>getProperty("i")).append(',').append(r.<Object>getProperty("o")).append(',').append(r.<Object>getProperty("d")).append(']'); }
    }
    try (ResultSet rs = db.query("opencypher", "MATCH (x:P) RETURN id(x) AS n, size([(x)-[:L]->() | 1]) AS o ORDER BY n")) {
      sb.append("  | cypher out:"); while (rs.hasNext()) { Result r = rs.next(); sb.append(' ').append(r.<Object>getProperty("o")); }
    }
    for (String[] q : new String[][]{{"kcore", "CALL algo.kcore() YIELD node, coreNumber RETURN coreNumber AS x ORDER BY id(node)"}, {"pagerank", "CALL algo.pagerank({maxIterations: 20, tolerance: 0.0}) YIELD node, score RETURN score AS x ORDER BY id(node)"}, {"lcc", "CALL algo.localClusteringCoefficient() YIELD node, localClusteringCoefficient RETURN localClusteringCoefficient AS x ORDER BY id(node)"}, {"bfsOut", "MATCH (s:P) WITH s ORDER BY id(s) LIMIT 1 CALL algo.bfs(s, ['L'], 'OUT') YIELD node, depth RETURN depth AS x ORDER BY id(node)"}}) {
      sb.append("  | ").append(q[0]).append(':'); try (ResultSet rs = db.query("opencypher", q[1])) { while (rs.hasNext()) sb.append(' ').append(rs.next().<Object>getProperty("x")); } catch (Throwable e) { sb.append(" EXC ").append(e.getClass().getSimpleName()); }
    }
    System.out.println(sb);
  }
  public static void main(String[] a) throws Exception {
    String mode = a[1]; boolean self = a[2].equals("1");
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE L");
    // fuzz seed 12, minimized: view on the empty database, then four committed transactions
    if (!mode.equals("none")) {
      db.command("sql", "CREATE GRAPH ANALYTICAL VIEW gav VERTEX TYPES (P, Q) EDGE TYPES (L) PROPERTIES (id) UPDATE MODE " + mode).close();
      GraphAnalyticalViewRegistry.get(db, "gav").awaitReady(60, TimeUnit.SECONDS);
    }
    db.begin(); var v3 = db.newVertex("P").set("id", 3L).save(); var v4 = db.newVertex("P").set("id", 2L).save(); db.commit();
    db.begin(); var v6 = db.newVertex("P").set("w", 0.2).save(); db.commit();
    db.begin(); v3.newEdge("L", v4); var v7 = db.newVertex("Q").set("id", 5L).save(); db.commit();
    db.begin(); v6.newEdge("L", v7); v7.delete(); db.commit();
    if (!mode.equals("none")) { Thread.sleep(1500); }
    System.out.println("RESULT java=" + System.getProperty("java.version") + " mode=" + mode + " selfloop=" + self);
    deg(db, "after commit");
    db.close(); db = f.open();
    if (!mode.equals("none")) { for (int i = 0; i < 400; i++) { var v = GraphAnalyticalViewRegistry.get(db, "gav"); if (v != null && v.getStatus() == GraphAnalyticalView.Status.READY) break; Thread.sleep(25); } }
    deg(db, "after reopen");
    db.drop();
    System.out.println("RESULT DONE");
  }
}
