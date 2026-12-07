// REMOVE WHEN: see run.sh. WPathFuzz DIR SEEDS: #10527 dijkstra()/astar() maxDepth (edges) vs a layered Bellman-Ford reference (cheapest path of at most d edges), directions OUT/IN/BOTH, parallel edges, loops, zero weights, ties.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class WPathFuzz {
  public static void main(String[] a) throws Exception {
    int seeds = Integer.parseInt(a[1]); int bad = 0, ok = 0, errs = 0; Map<String, Integer> kinds = new TreeMap<>();
    for (int seed = 0; seed < seeds; seed++) {
      DatabaseFactory f = new DatabaseFactory(a[0] + "/s" + seed); Database db = f.create(); Random r = new Random(seed);
      db.getSchema().createVertexType("V"); db.getSchema().createEdgeType("E");
      int n = 4 + r.nextInt(10), m = n + r.nextInt(2 * n + 1); List<double[]> edges = new ArrayList<>(); RID[] rid = new RID[n];
      db.transaction(() -> { for (int i = 0; i < n; i++) rid[i] = db.newVertex("V").set("nm", "v" + i).save().getIdentity(); });
      for (int i = 0; i < m; i++) { int u = r.nextInt(n), v = r.nextInt(n); double w = r.nextInt(4) == 0 ? 0 : 1 + r.nextInt(6); edges.add(new double[] { u, v, w }); }
      db.transaction(() -> { for (double[] e : edges) db.command("sql", "CREATE EDGE E FROM ? TO ? SET w = ?", rid[(int) e[0]], rid[(int) e[1]], e[2]).close(); });
      for (String fn : new String[] { "dijkstra", "astar" }) for (String dir : new String[] { "OUT", "IN", "BOTH" }) {
        for (int qi = 0; qi < 25; qi++) {
          int s = r.nextInt(n), t = r.nextInt(n), d = r.nextInt(n + 2);
          // reference
          double INF = 1e18; double[] cur = new double[n]; Arrays.fill(cur, INF); cur[s] = 0; double best = cur[t];
          for (int k = 1; k <= d; k++) { double[] nx = cur.clone(); for (double[] e : edges) { int u = (int) e[0], v = (int) e[1]; if (dir.equals("OUT") || dir.equals("BOTH")) { if (cur[u] + e[2] < nx[v]) nx[v] = cur[u] + e[2]; } if (dir.equals("IN") || dir.equals("BOTH")) { if (cur[v] + e[2] < nx[u]) nx[u] = cur[v] + e[2]; } } cur = nx; }
          best = cur[t];
          String q = "SELECT " + fn + "(?, ?, 'w', {direction: '" + dir + "', edgeTypeNames: ['E'], maxDepth: " + d + (fn.equals("astar") ? ", vertexAxisNames: []" : "") + "}) AS p";
          List<?> got;
          try (ResultSet rs = db.query("sql", q, rid[s], rid[t])) { got = rs.next().getProperty("p"); } catch (Throwable e) { errs++; kinds.merge("ERR " + fn + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], 1, Integer::sum); continue; }
          boolean refReach = best < INF / 2; String verdict = "OK";
          if (got == null) got = List.of();
          if (got.isEmpty()) { if (refReach) verdict = "MISSED-PATH(ref cost " + best + ", " + (s == t ? "s==t" : "s!=t") + ")"; }
          else {
            if (!refReach) verdict = "PATH-BEYOND-DEPTH";
            else {
              List<RID> p = new ArrayList<>(); for (Object o : got) p.add(o instanceof Identifiable i ? i.getIdentity() : null);
              if (!p.get(0).equals(rid[s]) || !p.get(p.size() - 1).equals(rid[t])) verdict = "ENDPOINTS";
              else if (p.size() - 1 > d) verdict = "TOO-MANY-EDGES(" + (p.size() - 1) + ">" + d + ")";
              else { double cost = 0; boolean valid = true; for (int i = 0; i + 1 < p.size() && valid; i++) { int u = idx(rid, p.get(i)), v = idx(rid, p.get(i + 1)); double mw = INF; for (double[] e : edges) { boolean fw = (int) e[0] == u && (int) e[1] == v, bw = (int) e[0] == v && (int) e[1] == u; if ((fw && !dir.equals("IN")) || (bw && !dir.equals("OUT"))) mw = Math.min(mw, e[2]); } if (mw >= INF) valid = false; else cost += mw; }
                if (!valid) verdict = "INVALID-PATH"; else if (Math.abs(cost - best) > 1e-9) verdict = "NOT-CHEAPEST(" + cost + " vs " + best + ")"; }
            }
          }
          if (verdict.equals("OK")) ok++; else { bad++; String key = fn + " " + dir + " " + verdict.replaceAll("\\(.*", ""); kinds.merge(key, 1, Integer::sum); if (kinds.get(key) == 1) System.out.println("FIRST " + key + " seed " + seed + " s=" + s + " t=" + t + " d=" + d + " " + verdict + " edges=" + edges.stream().map(Arrays::toString).toList()); }
        }
      }
      db.drop();
    }
    System.out.println("TOTAL ok " + ok + " bad " + bad + " errs " + errs); kinds.forEach((k, v) -> System.out.println("KIND " + k + " " + v)); System.exit(0);
  }
  static int idx(RID[] rid, RID x) { for (int i = 0; i < rid.length; i++) if (rid[i].equals(x)) return i; return -1; }
}
