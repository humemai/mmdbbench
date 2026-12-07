// REMOVE WHEN: the GAV overlay read cost (sweep 6d7e4400a3 lead, bisected to #10212, 2026-10-20) is filed or dropped, and verified.
// GavOverlayCost DBDIR MODE K: 50,000 vertices P, 8 random K edges each (seed 7), a view over them in MODE (SYNCHRONOUS|ASYNCHRONOUS).
// Times the 2-hop count (opencypher) in phases, 20 runs each after 30 warm-up runs: compacted (fresh build), after one commit of K new edges
// (view READY again), the same 20 s later, after REBUILD GRAPH ANALYTICAL VIEW, and without the view (3 runs). Prints the median per phase,
// the count per phase (must agree), and the view's row from schema:graphAnalyticalViews after the commit.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class GavOverlayCost {
  static final String Q = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  public static void main(String[] a) throws Exception {
    final String mode = a[1]; final int k = Integer.parseInt(a[2]);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " mode " + mode + " k " + k);
    final DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); final Database db = f.create();
    db.getSchema().createVertexType("P"); db.getSchema().createEdgeType("K");
    final Random r = new Random(7); final int nv = 50000, deg = 8; final List<RID> rid = new ArrayList<>();
    db.begin();
    for (int i = 0; i < nv; i++) rid.add(db.newVertex("P").set("pid", i).save().getIdentity());
    for (int i = 0; i < nv; i++) for (int j = 0; j < deg; j++)
      db.lookupByRID(rid.get(i), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get((i + 1 + r.nextInt(nv - 1)) % nv), true).asVertex());
    db.commit();
    db.command("sql", "CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (P) EDGE TYPES (K) UPDATE MODE " + mode);
    waitReady(db);
    phase(db, "compacted");
    db.transaction(() -> { for (int j = 0; j < k; j++)
      db.lookupByRID(rid.get(r.nextInt(nv)), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get(r.nextInt(nv)), true).asVertex()); });
    waitReady(db);
    try (ResultSet rs = db.query("sql", "SELECT FROM schema:graphAnalyticalViews WHERE name = 'g'")) { if (rs.hasNext()) System.out.println("RESULT view row: " + rs.next().toJSON()); }
    phase(db, "overlay");
    Thread.sleep(20000); waitReady(db);
    phase(db, "overlay+20s");
    db.command("sql", "REBUILD GRAPH ANALYTICAL VIEW g"); waitReady(db);
    phase(db, "rebuilt");
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    final long[] t = new long[3]; long n = 0;
    for (int i = 0; i < 3; i++) { final long t0 = System.nanoTime(); n = count(db); t[i] = System.nanoTime() - t0; }
    Arrays.sort(t); System.out.printf("RESULT phase noview median %.1f ms count %d%n", t[1] / 1e6, n);
    db.close(); System.out.println("RESULT DONE"); System.exit(0);
  }
  static long count(Database db) { try (ResultSet rs = db.query("opencypher", Q)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
  static void phase(Database db, String name) {
    for (int i = 0; i < 30; i++) count(db);
    final long[] t = new long[20]; long n = 0;
    for (int i = 0; i < 20; i++) { final long t0 = System.nanoTime(); n = count(db); t[i] = System.nanoTime() - t0; }
    final long[] s = t.clone(); Arrays.sort(s);
    final StringBuilder all = new StringBuilder(); for (long x : t) all.append(String.format("%.1f ", x / 1e6));
    System.out.printf("RESULT phase %s median %.1f ms count %d status %s | %s%n", name, (s[9] + s[10]) / 2e6, n, status(db), all.toString().trim());
  }
  static String status(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; }
  }
  static void waitReady(Database db) throws Exception { for (int i = 0; i < 600 && !status(db).equals("READY"); i++) Thread.sleep(100); }
}
