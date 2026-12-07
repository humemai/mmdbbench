// REMOVE WHEN: the SYNCHRONOUS view's edge-property rebuild window (GavLightFuzz race hunt, 2026-10-20) is filed or settled by #10432.
// 50,000 P vertices, 8 random K edges each with a LONG property ep (seed 7); a SYNCHRONOUS view with EDGE PROPERTIES (ep) or without
// (args[1] = ep|none). The answers of four queries are taken first; then one commit sets ep on one edge, and the queries run in a loop
// for 3 s right after the commit returns: per query, how many answers differ from the expected ones and how many throw. ep is in none of
// the queries, so no answer may change. Repeated for R commits (args[2]).
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class EdgePropRace {
  static final String[] Q = {"MATCH (a:P)-[:K]->(b:P) WHERE a.pid < b.pid RETURN count(*) AS c", "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS c",
    "MATCH (a:P)-[:K]-(b:P) WHERE a.pid < 100 RETURN count(*) AS c", "MATCH (a:P {pid: 7})-[:K]->(b:P) RETURN b.pid AS c ORDER BY c"};
  public static void main(String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " view edge properties: " + a[1]);
    final DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); final Database db = f.create();
    db.getSchema().createVertexType("P").createProperty("pid", Long.class); db.getSchema().createEdgeType("K").createProperty("ep", Long.class);
    final Random r = new Random(7); final int nv = 50000; final List<RID> rid = new ArrayList<>(); final List<RID> edges = new ArrayList<>();
    db.begin(); for (int i = 0; i < nv; i++) rid.add(db.newVertex("P").set("pid", (long) i).save().getIdentity());
    for (int i = 0; i < nv; i++) for (int j = 0; j < 8; j++) { var e = rid.get(i).asVertex().modify().newEdge("K", rid.get(r.nextInt(nv)).asVertex()); e.set("ep", (long) j); e.save(); if (edges.size() < 1000) edges.add(e.getIdentity()); }
    db.commit();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K)" + (a[1].equals("ep") ? " EDGE PROPERTIES (ep)" : "") + " UPDATE MODE SYNCHRONOUS");
    for (int i = 0; i < 600; i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { if ("READY".equals(String.valueOf(rs.next().<Object>getProperty("status")))) break; } Thread.sleep(100); }
    String[] exp = new String[Q.length]; for (int k = 0; k < Q.length; k++) exp[k] = ans(db, Q[k]);
    int R = Integer.parseInt(a[2]); long[] wrong = new long[Q.length], exc = new long[Q.length], runs = new long[Q.length]; Map<String, Integer> excKinds = new TreeMap<>(); String firstWrong = null;
    // args[3] = set+delete (one commit sets ep on one edge and deletes another) | delete (control) | set (ep only)
    final String kind = a.length > 3 ? a[3] : "set+delete"; long count = Long.parseLong(exp[0].replace(",", ""));
    final Map<RID, Boolean> forward = new HashMap<>(); for (int c = 0; c < R; c++) { Edge g = edges.get(500 + c).asEdge(); forward.put(g.getIdentity(), (long) g.getOutVertex().get("pid") < (long) g.getInVertex().get("pid")); }
    for (int c = 0; c < R; c++) {
      final RID e = edges.get(c), gone = edges.get(500 + c); final long v = 100 + c;
      db.transaction(() -> { if (kind.contains("set")) { MutableEdge m = e.asEdge().modify(); m.set("ep", v); m.save(); } if (kind.contains("delete")) gone.asEdge().delete(); });
      if (kind.contains("delete") && forward.get(gone)) count--;
      final String want = count + ",";
      long end = System.currentTimeMillis() + 1000;
      while (System.currentTimeMillis() < end) { String x = ans(db, Q[0]); runs[0]++;
        if (x.startsWith("EXC")) { exc[0]++; excKinds.merge(x, 1, Integer::sum); } else if (!x.equals(want)) { wrong[0]++; if (firstWrong == null) firstWrong = "commit " + c + ": " + Q[0] + " -> " + x + " (expected " + want + ")"; } }
    }
    System.out.println("RESULT commit kind " + kind + ", " + R + " commits, the 1-hop count queried for 1 s after each");
    for (int k = 0; k < 1; k++) System.out.printf("RESULT %-62s runs %6d wrong %5d threw %5d%n", Q[k], runs[k], wrong[k], exc[k]);
    System.out.println("RESULT exceptions " + excKinds + (firstWrong == null ? "" : " | first wrong: " + firstWrong));
    db.drop(); System.exit(0);
  }
  static String ans(Database db, String q) {
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) sb.append(rs.next().<Object>getProperty("c")).append(','); }
    catch (Throwable t) { return "EXC " + t.getClass().getSimpleName(); }
    return sb.toString();
  }
}
