// REMOVE WHEN: see SqlMatchGav.java. SQL graph functions over a view: the SqlMatchGav graphs (variant sub: V > A > B, V > C, view over V;
// flat: unrelated V, A, B, C, view over all four); per vertex and per sampled pair, out/in/both (typed and untyped edge filter, chained,
// with a vertex-type filter), outE/inE, shortestPath, dijkstra (edge weight w), TRAVERSE out() to depth 3; answered with the view, then
// after DROP GRAPH ANALYTICAL VIEW; prints the differing queries.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class SqlFnGav {
  public static void main(String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    for (String variant : new String[]{"sub", "flat"}) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + variant); if (f.exists()) f.open().drop(); final Database db = f.create();
      boolean flat = variant.equals("flat");
      for (String s : flat ? new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A", "CREATE VERTEX TYPE B", "CREATE VERTEX TYPE C", "CREATE EDGE TYPE R", "CREATE EDGE TYPE R2"}
                           : new String[]{"CREATE VERTEX TYPE V", "CREATE VERTEX TYPE A EXTENDS V", "CREATE VERTEX TYPE B EXTENDS A", "CREATE VERTEX TYPE C EXTENDS V", "CREATE EDGE TYPE R", "CREATE EDGE TYPE R2"}) db.command("sql", s);
      Random r = new Random(3); List<RID> v = new ArrayList<>(); String[] T = {"V", "A", "B", "C"};
      db.transaction(() -> { for (int i = 0; i < 60; i++) v.add(db.newVertex(T[i % 4]).set("k", (long) (i % 3)).save().getIdentity());
        for (int i = 0; i < 180; i++) v.get(r.nextInt(60)).asVertex().newEdge(i % 3 == 0 ? "R2" : "R", v.get(r.nextInt(60)).asVertex()).set("w", (long) (1 + r.nextInt(5))).save(); });
      List<String> qs = new ArrayList<>();
      for (String t : T) for (String fn : new String[]{"out('R')", "in('R')", "both('R')", "out()", "both('R', 'R2')", "out('R').out('R')", "out('R').in('R2')", "out('R').out('R').out('R')", "outE('R')", "inE('R2')", "both('R')[@type = 'C']", "out('R').out('R')[@type = 'A']"})
        qs.add("SELECT @rid AS id, " + fn + ".asList() AS x FROM " + t + " ORDER BY @rid");
      for (String t : T) qs.add("SELECT count(*) AS x FROM (TRAVERSE out('R') FROM (SELECT FROM " + t + ") MAXDEPTH 3)");
      Random p = new Random(9); for (int i = 0; i < 25; i++) { RID a = v.get(p.nextInt(60)), b = v.get(p.nextInt(60));
        qs.add("SELECT shortestPath(" + a + ", " + b + ") AS x"); qs.add("SELECT shortestPath(" + a + ", " + b + ", 'OUT', 'R') AS x");
        qs.add("SELECT dijkstra(" + a + ", " + b + ", 'w') AS x"); qs.add("SELECT astar(" + a + ", " + b + ", 'w') AS x"); }
      String view = "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES " + (flat ? "(V, A, B, C)" : "(V)") + " EDGE TYPES (R, R2) PROPERTIES (k) EDGE PROPERTIES (w) UPDATE MODE SYNCHRONOUS";
      db.command("sql", view);
      String st = "?"; for (int i = 0; i < 300 && !st.equals("READY"); i++) { try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews")) { st = String.valueOf(rs.next().<Object>getProperty("status")); } if (!st.equals("READY")) Thread.sleep(100); }
      List<String> with = new ArrayList<>(); for (String q : qs) with.add(ans(db, q));
      db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
      int diff = 0; for (int k = 0; k < qs.size(); k++) { String wo = ans(db, qs.get(k)); if (!wo.equals(with.get(k))) { diff++; if (diff <= 12) System.out.println("RESULT DIFF " + variant + " " + qs.get(k) + "\n    with:    " + trunc(with.get(k)) + "\n    without: " + trunc(wo)); } }
      System.out.println("RESULT SUMMARY " + variant + " view " + st + ": " + qs.size() + " queries, " + diff + " differ");
      db.drop();
    }
  }
  static String trunc(String s) { return s.length() > 240 ? s.substring(0, 240) + "..." : s; }
  // a path answer is judged, not compared: shortest paths tie. "len=N w=W valid" with W the cheapest weight along the path's hops
  static String path(Database db, String q, List<?> p) {
    boolean out = q.contains("'OUT'"); String et = q.contains("'R')") ? "R" : null; boolean weighted = q.contains("dijkstra") || q.contains("astar");
    long w = 0; boolean valid = true;
    for (int i = 0; i + 1 < p.size(); i++) {
      RID x = ((Identifiable) p.get(i)).getIdentity(), y = ((Identifiable) p.get(i + 1)).getIdentity(); long best = Long.MAX_VALUE;
      for (Edge e : et == null ? x.asVertex().getEdges(weighted || out ? Vertex.DIRECTION.OUT : Vertex.DIRECTION.BOTH) : x.asVertex().getEdges(out ? Vertex.DIRECTION.OUT : Vertex.DIRECTION.BOTH, et))
        if ((e.getIn().equals(y) || (!out && !weighted && e.getOut().equals(y))) && (e.getOut().equals(x) || e.getIn().equals(x))) best = Math.min(best, e.has("w") ? ((Number) e.get("w")).longValue() : 1);
      if (best == Long.MAX_VALUE) valid = false; else w += best;
    }
    return "len=" + p.size() + (weighted ? " w=" + w : "") + (valid ? " valid" : " INVALID");
  }
  static String ans(Database db, String q) {
    if (q.contains("shortestPath") || q.contains("dijkstra") || q.contains("astar")) {
      try (ResultSet rs = db.query("sql", q)) { Object x = rs.hasNext() ? rs.next().getProperty("x") : null; return x instanceof List<?> l ? path(db, q, l) : String.valueOf(x); }
      catch (Throwable t) { return "EXC " + t.getClass().getSimpleName(); } }
    StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.query("sql", q)) { while (rs.hasNext()) { Object x = rs.next().getProperty("x"); if (x instanceof Collection<?> c && !(x instanceof List<?> l && q.contains("shortestPath") || q.contains("dijkstra") || q.contains("astar"))) { List<String> s = new ArrayList<>(); for (Object o : c) s.add(String.valueOf(o instanceof Identifiable i ? i.getIdentity() : o)); Collections.sort(s); x = s; } sb.append(x instanceof Identifiable i ? i.getIdentity() : x).append(';'); } }
    catch (Throwable t) { return "EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replaceAll("#\\d+:\\d+", "#") .substring(0, Math.min(80, String.valueOf(t.getMessage()).length())); }
    return sb.toString();
  }
}
