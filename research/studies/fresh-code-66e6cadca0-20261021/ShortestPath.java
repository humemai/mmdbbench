// REMOVE WHEN: see run.sh. ShortestPath: SQL shortestPath() and Cypher shortestPath()/allShortestPaths() against a brute-force BFS in Java on a random multigraph
// (two edge types, parallel edges, self-loops, unreachable vertices), for maxDepth 0..5 / none, OUT / IN / BOTH, edge type filter none / E1 / E1+E2.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class ShortestPath {
  static int N = 12;
  static List<int[]> edges = new ArrayList<>(); // from, to, type(1|2)
  static Map<String, Integer> kinds = new TreeMap<>(); static Map<String, List<String>> samples = new TreeMap<>();
  static void bad(String k, String d) { kinds.merge(k, 1, Integer::sum); samples.computeIfAbsent(k, x -> new ArrayList<>()); if (samples.get(k).size() < 4) samples.get(k).add(d); }
  static int[][] adj(String dir, int mask) { // dist/paths via BFS: returns {dist[], count[]} per source in caller
    return null; }
  // BFS from s: dist[] and number of shortest edge-paths
  static long[][] bfs(int s, String dir, int mask) {
    long[] dist = new long[N], cnt = new long[N]; Arrays.fill(dist, -1); dist[s] = 0; cnt[s] = 1; Deque<Integer> q = new ArrayDeque<>(); q.add(s);
    while (!q.isEmpty()) { int u = q.poll();
      for (int[] e : edges) { if ((mask & e[2]) == 0) continue; List<Integer> nxt = new ArrayList<>();
        if (!dir.equals("IN") && e[0] == u) nxt.add(e[1]); if (!dir.equals("OUT") && e[1] == u) nxt.add(e[0]);
        if (dir.equals("BOTH") && e[0] == e[1] && e[0] == u) nxt.remove(nxt.size() - 1); // a self-loop is one edge, one step
        for (int v : nxt) { if (dist[v] < 0) { dist[v] = dist[u] + 1; cnt[v] = cnt[u]; q.add(v); } else if (dist[v] == dist[u] + 1) cnt[v] += cnt[u]; } } }
    return new long[][] {dist, cnt};
  }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    db.getSchema().createVertexType("V"); db.getSchema().createEdgeType("E1"); db.getSchema().createEdgeType("E2"); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    Random r = new Random(7); String[] rid = new String[N];
    db.transaction(() -> { MutableVertex[] vs = new MutableVertex[N]; for (int i = 0; i < N; i++) { vs[i] = db.newVertex("V").set("id", i); vs[i].save(); rid[i] = vs[i].getIdentity().toString(); }
      for (int i = 0; i < 26; i++) { int x = r.nextInt(N - 2), y = r.nextInt(N - 2); int t = 1 + r.nextInt(2); edges.add(new int[] {x, y, t}); vs[x].newEdge("E" + t, vs[y]).save(); }
      edges.add(new int[] {3, 3, 1}); vs[3].newEdge("E1", vs[3]).save(); edges.add(new int[] {4, 5, 1}); vs[4].newEdge("E1", vs[5]).save(); edges.add(new int[] {4, 5, 1}); vs[4].newEdge("E1", vs[5]).save(); }); // parallel edges, self-loop; 10 and 11 isolated
    String[] dirs = {"OUT", "IN", "BOTH"}; int[] masks = {3, 1, 2}; String[] mname = {"all", "E1", "E2"};
    int sqlN = 0, cyN = 0, allN = 0, histo = 0;
    for (int s = 0; s < N; s++) for (int t = 0; t < N; t++) { if (r.nextInt(3) != 0 && s != t) continue;
      for (String dir : dirs) for (int mi = 0; mi < 3; mi++) { long[][] bf = bfs(s, dir, masks[mi]); long d = bf[0][t];
        for (int md = -1; md <= 5; md++) {
          // ---- SQL
          String filt = mi == 0 ? "null" : "'" + mname[mi] + "'"; String opts = md < 0 ? "" : ", {maxDepth: " + md + "}";
          boolean expect = d >= 0 && (md < 0 || d <= md); sqlN++;
          try (ResultSet rs = db.query("sql", "SELECT shortestPath(" + rid[s] + ", " + rid[t] + ", '" + dir + "', " + filt + opts + ") AS p")) {
            List<?> p = (List<?>) rs.next().getProperty("p"); int got = p == null ? -1 : p.size() - 1;
            String tag = "sql " + dir + " " + mname[mi] + " s=" + s + " t=" + t + " md=" + md + " bfs=" + d + " got=" + got;
            if (expect && got != d) bad(s == t ? "sql s==t" : "sql expectedPathMissingOrWrongLength", tag);
            else if (!expect && got >= 0) bad("sql pathBeyondMaxDepthOrUnreachable", tag);
          } catch (Throwable e) { bad("sql ERROR " + e.getClass().getSimpleName(), e.getMessage()); }
          if (s == t || md == 0) continue;
          // ---- Cypher
          String types = mi == 0 ? "" : ":" + mname[mi]; String rel = "[" + types + "*.." + (md < 0 ? "" : md) + "]";
          String pat = dir.equals("OUT") ? "-" + rel + "->" : dir.equals("IN") ? "<-" + rel + "-" : "-" + rel + "-";
          for (String fn : new String[] {"shortestPath", "allShortestPaths"}) {
            String q = "MATCH (a:V {id: " + s + "}), (b:V {id: " + t + "}) MATCH p = " + fn + "((a)" + pat + "(b)) RETURN length(p) AS l";
            try (ResultSet rs = db.query("opencypher", q)) { List<Long> ls = new ArrayList<>(); while (rs.hasNext()) ls.add(((Number) rs.next().getProperty("l")).longValue());
              String tag = fn + " " + dir + " " + mname[mi] + " s=" + s + " t=" + t + " md=" + md + " bfs=" + d + " rows=" + ls; if (fn.equals("shortestPath")) cyN++; else allN++;
              if (!expect) { if (!ls.isEmpty()) bad("cypher " + fn + " rowsBeyondMaxDepthOrUnreachable", tag); }
              else if (fn.equals("shortestPath")) { if (ls.size() != 1 || ls.get(0) != d) bad("cypher shortestPath wrong", tag); }
              else { if (ls.size() != bf[1][t] || ls.stream().anyMatch(x -> x != d)) bad("cypher allShortestPaths wrong", tag + " expectedPaths=" + bf[1][t]); }
            } catch (Throwable e) { bad("cypher ERROR " + e.getClass().getSimpleName(), q + " -> " + e.getMessage()); }
          }
        } } }
    System.out.println("RESULT queries sql=" + sqlN + " cypherShortest=" + cyN + " cypherAll=" + allN);
    for (var e : kinds.entrySet()) { System.out.println("RESULT kind " + e.getKey() + " | " + e.getValue()); for (String s : samples.get(e.getKey())) System.out.println("RESULT   e.g. " + s); }
    if (kinds.isEmpty()) System.out.println("RESULT all queries agree with BFS");
    db.close();
  }
}
