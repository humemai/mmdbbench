// REMOVE WHEN: the deletion path of the #10411 fix (#10432, DenseNodeIdProvider.translate) is settled upstream and verified on the merge commit.
// GavOverlayDel DBDIR MODE: 50,000 vertices P, 8 random K edges each (seed 7), a view over them in MODE (SYNCHRONOUS|ASYNCHRONOUS), the
// GavOverlayCost graph. Per phase, two counts (1-hop and 2-hop, opencypher), 30 warm-up runs then 20 timed: median ms and the JVM's
// allocated bytes per query (all threads, com.sun.management.ThreadMXBean.getTotalThreadAllocatedBytes). Phases: compacted (fresh build);
// overlay-add (one commit of 100 new edges); rebuilt; overlay-delv (one commit deleting 10 vertices, which leaves holes in the id space);
// rebuilt2; overlay-dele (one commit deleting 100 edges). After the last phase the view is dropped and both counts are taken without it,
// which must equal overlay-dele's.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.lang.management.ManagementFactory;
import java.util.*;

public class GavOverlayDel {
  static final String Q1 = "MATCH (a:P)-[:K]->(b:P) RETURN count(*) AS n";
  static final String Q2 = "MATCH (a:P)-[:K]->(b:P)-[:K]->(c:P) RETURN count(*) AS n";
  static final com.sun.management.ThreadMXBean TM = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  public static void main(String[] a) throws Exception {
    final String mode = a[1];
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " mode " + mode);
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
    db.transaction(() -> { for (int j = 0; j < 100; j++)
      db.lookupByRID(rid.get(r.nextInt(nv)), true).asVertex().modify().newEdge("K", db.lookupByRID(rid.get(r.nextInt(nv)), true).asVertex()); });
    waitReady(db); phase(db, "overlay-add");
    rebuild(db); phase(db, "rebuilt");
    final Set<Integer> gone = new HashSet<>();
    db.transaction(() -> { while (gone.size() < 10) { final int i = r.nextInt(nv); if (gone.add(i)) db.lookupByRID(rid.get(i), true).asVertex().delete(); } });
    waitReady(db); phase(db, "overlay-delv");
    rebuild(db); phase(db, "rebuilt2");
    db.transaction(() -> { int done = 0; while (done < 100) { final int i = r.nextInt(nv); if (gone.contains(i)) continue;
      final Iterator<Edge> it = db.lookupByRID(rid.get(i), true).asVertex().getEdges(Vertex.DIRECTION.OUT, "K").iterator();
      if (it.hasNext()) { it.next().delete(); done++; } } });
    waitReady(db); phase(db, "overlay-dele");
    db.command("sql", "DROP GRAPH ANALYTICAL VIEW g");
    System.out.printf("RESULT noview q1 count %d q2 count %d%n", count(db, Q1), count(db, Q2));
    db.close(); System.out.println("RESULT DONE"); System.exit(0);
  }
  static void rebuild(Database db) throws Exception { db.command("sql", "REBUILD GRAPH ANALYTICAL VIEW g"); waitReady(db); }
  static long count(Database db, String q) { try (ResultSet rs = db.query("opencypher", q)) { return ((Number) rs.next().getProperty("n")).longValue(); } }
  static void phase(Database db, String name) {
    for (String q : new String[] { Q1, Q2 }) {
      final String qn = q == Q1 ? "q1" : "q2";
      for (int i = 0; i < 30; i++) count(db, q);
      final long[] t = new long[20]; long n = 0;
      final long b0 = TM.getTotalThreadAllocatedBytes();
      for (int i = 0; i < 20; i++) { final long t0 = System.nanoTime(); n = count(db, q); t[i] = System.nanoTime() - t0; }
      final long b1 = TM.getTotalThreadAllocatedBytes();
      Arrays.sort(t);
      System.out.printf("RESULT phase %s %s median %.2f ms alloc %.2f MB/query count %d status %s%n", name, qn, (t[9] + t[10]) / 2e6, (b1 - b0) / 20.0 / 1e6, n, status(db));
    }
  }
  static String status(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = 'g'")) { return rs.hasNext() ? String.valueOf(rs.next().<Object>getProperty("status")) : "none"; }
  }
  static void waitReady(Database db) throws Exception { for (int i = 0; i < 600 && !status(db).equals("READY"); i++) Thread.sleep(100); }
}
