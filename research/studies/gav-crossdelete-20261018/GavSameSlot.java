// REMOVE WHEN: the view's lost-edge issue is fixed and verified (2026-10-18). GavViewDiag2's shape in a deterministic form.
// Two threads and a Graph Analytical View. Committed first: edges 2->3, 4->5, 0->1 (so later edges append to existing edge
// segments), then an edge 0->1 and an edge 6->7 that is deleted again, which frees a slot on the edge bucket's page. B begins and
// deletes that second 0->1 (B now holds its own copy of the page); A creates edge X 2->3, which takes the freed slot, and commits;
// B creates edge Y 4->5, which takes the same slot in B's copy, deletes Y again (variant "create-delete") and commits. The
// records and the OUT lists are then held against the view. Controls: B keeps Y ("create"); no commit of A in between.
//   java GavSameSlot.java <dir> <SYNCHRONOUS|ASYNCHRONOUS>
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

public class GavSameSlot {
  static Database db; static List<RID> v = new ArrayList<>();

  public static void main(String[] a) throws Exception {
    for (String variant : new String[] { "create-delete", "create", "create-delete, no concurrent commit" }) run(a[0] + "/" + variant.replaceAll("\\W", ""), a[1], variant);
  }

  static void run(String path, String mode, String variant) throws Exception {
    DatabaseFactory f = new DatabaseFactory(path); if (f.exists()) f.open().drop(); db = f.create(); v.clear();
    sql("CREATE VERTEX TYPE V"); sql("CREATE EDGE TYPE E BUCKETS 1"); sql("CREATE PROPERTY V.id INTEGER");
    db.transaction(() -> { for (int i = 0; i < 8; i++) v.add(db.newVertex("V").set("id", i).save().getIdentity()); });
    sql("CREATE GRAPH ANALYTICAL VIEW gv VERTEX TYPES (V) EDGE TYPES (E) UPDATE MODE " + mode); ready();
    RID[] e = new RID[2];
    db.transaction(() -> { edge(2, 3); edge(4, 5); edge(0, 1); });     // the endpoints' edge segments exist, so later edges append to them
    db.transaction(() -> { e[0] = edge(6, 7); e[1] = edge(0, 1); });
    db.transaction(() -> e[0].asEdge().delete());                       // frees E0's slot
    ready();
    CountDownLatch bTookPage = new CountDownLatch(1), aCommitted = new CountDownLatch(1);
    boolean concurrent = !variant.contains("no concurrent");
    RID[] x = new RID[1], y = new RID[1]; String[] outB = { "" }, outA = { "" };
    Thread tb = new Thread(() -> {
      try {
        db.begin(); e[1].asEdge().delete(); bTookPage.countDown();     // B's copy of the page
        if (concurrent) aCommitted.await(30, TimeUnit.SECONDS);
        y[0] = edge(4, 5); if (variant.startsWith("create-delete")) y[0].asEdge().delete();
        db.commit(); outB[0] = "committed";
      } catch (Exception ex) { if (db.isTransactionActive()) db.rollback(); outB[0] = "refused " + ex.getClass().getSimpleName() + ": " + ex.getMessage(); }
    });
    Thread ta = new Thread(() -> {
      try { bTookPage.await(30, TimeUnit.SECONDS); if (concurrent) { db.begin(); x[0] = edge(2, 3); db.commit(); outA[0] = "committed"; } else outA[0] = "not run"; }
      catch (Exception ex) { if (db.isTransactionActive()) db.rollback(); outA[0] = "refused " + ex.getClass().getSimpleName(); }
      finally { aCommitted.countDown(); }
    });
    tb.start(); ta.start(); ta.join(); tb.join();
    if (!concurrent) db.transaction(() -> x[0] = edge(2, 3));          // the control: X after B, no overlap
    ready();
    List<String> rec = new ArrayList<>();
    for (var it = db.iterateType("E", true); it.hasNext(); ) { Edge ed = it.next().asEdge(); rec.add(ed.getIdentity() + " " + id(ed.getOut()) + "->" + id(ed.getIn())); }
    List<String> adj = new ArrayList<>();
    for (RID vr : v) for (Edge ed : vr.asVertex().getEdges(Vertex.DIRECTION.OUT, "E")) adj.add(ed.getIdentity() + " " + id(vr) + "->" + id(ed.getIn()));
    List<String> view = new ArrayList<>();
    try (var rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN a.id AS a, b.id AS b")) { while (rs.hasNext()) { var r = rs.next(); Object p = r.getProperty("a"), q = r.getProperty("b"); view.add(p + "->" + q); } }
    long vc; try (var rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c")) { vc = ((Number) rs.next().getProperty("c")).longValue(); }
    Collections.sort(rec); Collections.sort(adj); Collections.sort(view);
    List<String> recPairs = new ArrayList<>(); for (String s : rec) recPairs.add(s.substring(s.indexOf(' ') + 1)); Collections.sort(recPairs);
    boolean ok = recPairs.equals(view) && vc == rec.size();
    System.out.println("RESULT " + mode + " | " + variant + " | B " + outB[0] + ", A " + outA[0] + " | X got " + x[0] + ", Y got " + y[0] + " (in B's transaction)"
        + " | records " + rec + " | OUT lists " + adj + " | view " + view + ", count(*) " + vc + (ok ? " | ok" : " | VIEW DIFFERS"));
    if (!ok) {
      sql("DROP GRAPH ANALYTICAL VIEW gv"); sql("CREATE GRAPH ANALYTICAL VIEW gv2 VERTEX TYPES (V) EDGE TYPES (E) UPDATE MODE " + mode); ready("gv2");
      try (var rs = db.query("opencypher", "MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS c")) { System.out.println("RESULT " + mode + " | " + variant + " | a view created fresh on the same records: count(*) " + rs.next().getProperty("c")); }
    }
    db.close();
  }

  static RID edge(int i, int j) { return v.get(i).asVertex().newEdge("E", v.get(j).asVertex()).save().getIdentity(); }
  static Object id(RID r) { return r.asVertex().get("id"); }
  static void sql(String s) { db.command("sql", s).close(); }
  static void ready() throws Exception { ready("gv"); }
  static void ready(String name) throws Exception {
    for (int i = 0; i < 300; i++) {
      try (var rs = db.query("sql", "SELECT status FROM schema:graphAnalyticalViews WHERE name = '" + name + "'")) { if (rs.hasNext()) { Object st = rs.next().getProperty("status"); if ("READY".equals(String.valueOf(st))) return; } }
      Thread.sleep(200);
    }
    System.out.println("INFO view not READY after 60 s");
  }
}
