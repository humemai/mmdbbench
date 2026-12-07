// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/** ReopenDin DIR [MODE] [N] [check-after-batch]: OFF (default) view, a GraphBatch load of regular edges, then two close/open cycles with no write; compares the in-degree aggregation with the stored edges at every step. */
public class ReopenDin {
  static boolean selfLoops = true;
  static final String QDI = "MATCH (a:P)-[:K]->(b:P) RETURN b.pid AS p, count(*) AS d";
  static final String QDO = "MATCH (a:P)-[:K]->(b:P) RETURN a.pid AS p, count(*) AS d";
  public static void main(String[] a) throws Exception {
    final String mode = a.length > 1 ? a[1] : "OFF";
    selfLoops = !(a.length > 4 && a[4].equals("no-self-loops"));
    final int n = a.length > 2 ? Integer.parseInt(a[2]) : 1000;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", mode " + mode + ", N " + n + ", self loops in the batch " + selfLoops);
    DatabaseFactory f = new DatabaseFactory(a[0] + "/r"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.getSchema().createVertexType("P"); db.getSchema().createVertexType("Q"); db.getSchema().createEdgeType("K");
    final RID[] v = new RID[n]; final Random r = new Random(5);
    db.begin(); for (int i = 0; i < n; i++) v[i] = db.newVertex("P").set("pid", (long) i).save().getIdentity();
    for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) db.lookupByRID(v[i], true).asVertex().modify().newEdge("K", v[r.nextInt(n)]);
    final RID[] q = new RID[n / 10]; for (int i = 0; i < q.length; i++) q[i] = db.newVertex("Q").set("pid", 1_000_000L + i).save().getIdentity();
    for (int i = 0; i < n / 5; i++) { db.lookupByRID(v[r.nextInt(n)], true).asVertex().modify().newEdge("K", q[r.nextInt(q.length)]); db.lookupByRID(q[r.nextInt(q.length)], true).asVertex().modify().newEdge("K", v[r.nextInt(n)]); }
    db.commit();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + mode);
    check(db, "view created");
    try (GraphBatch b = db.batch().withBatchSize(5000).build()) {
      final RID[] nv = b.createVertices("P", new Object[][] { { "pid", (long) n }, { "pid", (long) n + 1 }, { "pid", (long) n + 2 } });
      for (int i = 0; i < 1500; i++) { final RID src = i % 10 == 0 ? nv[i % 3] : v[r.nextInt(n)]; b.newEdge(src, "K", i % 19 == 0 && selfLoops ? src : i % 7 == 0 ? nv[i % 3] : v[r.nextInt(n)]); }
    }
    if (a.length > 3 && a[3].equals("check-after-batch")) check(db, "after GraphBatch of 3 new vertices and 1500 regular edges");
    for (int c = 1; c <= 3; c++) {
      if (c == 2) {
        try (GraphBatch b = db.batch().withLightEdges(true).build()) { b.newEdge(v[1], "K", v[2]); } catch (IllegalArgumentException e) { System.out.println("light batch on a non-LIGHTWEIGHT type refused: " + e.getMessage().substring(0, 40)); }
        check(db, "after the refused batch was closed");
      }
      db.close(); db = f.open(); check(db, "after close/open #" + c);
    }
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    check(db, "view dropped");
    db.close();
  }
  static void check(Database db, String step) {
    final Map<Long, Long> in = new HashMap<>(), out = new HashMap<>(); final Map<RID, Long> id = new HashMap<>();
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { Vertex x = rs.next().getVertex().get(); id.put(x.getIdentity(), ((Number) x.get("pid")).longValue()); } }
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { Vertex x = rs.next().getVertex().get(); long p = ((Number) x.get("pid")).longValue(); for (Edge e : x.getEdges(Vertex.DIRECTION.OUT, "K")) { Long t = id.get(e.getIn()); if (t == null) continue; out.merge(p, 1L, Long::sum); in.merge(t, 1L, Long::sum); } } }
    final Map<Long, Long> gi = degs(db, QDI), go = degs(db, QDO);
    String st; try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { st = rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; }
    long storeInBad = 0, countInBad = 0;
    try (ResultSet rs = db.query("sql", "SELECT FROM P")) { while (rs.hasNext()) { Vertex x = rs.next().getVertex().get(); long p = ((Number) x.get("pid")).longValue(); long want = in.getOrDefault(p, 0L); long viaList = 0; for (Vertex u : x.getVertices(Vertex.DIRECTION.IN, "K")) if (id.containsKey(u.getIdentity())) viaList++; if (viaList != want) storeInBad++; } }
    long sumIn = gi.values().stream().mapToLong(x -> x).sum(), sumOut = go.values().stream().mapToLong(x -> x).sum();
    System.out.println((gi.equals(in) && go.equals(out) ? "ok  " : "BAD ") + step + ": view status " + st + ", stored edges " + out.values().stream().mapToLong(x -> x).sum() + ", in-degree aggregation sums to " + sumIn + " (" + diff(gi, in) + "), out-degree aggregation sums to " + sumOut + " (" + diff(go, out) + ")");
  }
  static String diff(Map<Long, Long> a, Map<Long, Long> b) { int n = 0; for (Long k : new TreeSet<>(union(a, b))) if (!Objects.equals(a.get(k), b.get(k))) n++; return n + " keys differ"; }
  static Set<Long> union(Map<Long, Long> a, Map<Long, Long> b) { Set<Long> s = new HashSet<>(a.keySet()); s.addAll(b.keySet()); return s; }
  static Map<Long, Long> degs(Database db, String q) { Map<Long, Long> m = new HashMap<>(); try (ResultSet rs = db.query("opencypher", q)) { while (rs.hasNext()) { Result r = rs.next(); m.put(((Number) r.getProperty("p")).longValue(), ((Number) r.getProperty("d")).longValue()); } } return m; }
}
