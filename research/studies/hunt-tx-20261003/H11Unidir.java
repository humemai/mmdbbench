import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Edge creation a -> b racing the deletion of b, for a UNIDIRECTIONAL and a bidirectional edge type.
 * S1: b deleted and committed first, then a -> b created from a stale handle.
 * S2: A reads b; B deletes b and commits; A creates a -> b and commits.
 * S3: A creates a -> b (uncommitted); B deletes b and commits; A commits.
 */
public class H11Unidir {
  static Database db;
  static ExecutorService A = Executors.newSingleThreadExecutor(), B = Executors.newSingleThreadExecutor();

  static <T> T on(ExecutorService ex, Callable<T> c) throws Exception {
    try { return ex.submit(c).get(60, TimeUnit.SECONDS); } catch (ExecutionException e) { throw (Exception) e.getCause(); }
  }

  public static void main(String[] a) throws Exception {
    try { body(a); } finally { A.shutdownNow(); B.shutdownNow(); }
  }

  static void body(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE U UNIDIRECTIONAL");
    db.command("sql", "CREATE EDGE TYPE E");
    for (String et : new String[] {"U", "E"})
      for (String sc : new String[] {"S1", "S2", "S3"}) {
        RID[] r = new RID[2];
        db.transaction(() -> { r[0] = db.newVertex("V").set("name", "a").save().getIdentity(); r[1] = db.newVertex("V").set("name", "b").save().getIdentity(); });
        Vertex[] bh = new Vertex[1];
        String aOut = "committed", bOut = "committed";
        try {
          if (sc.equals("S1")) {
            bh[0] = db.lookupByRID(r[1], true).asVertex();
            on(B, () -> { db.transaction(() -> db.lookupByRID(r[1], true).asVertex().delete()); return null; });
            on(A, () -> { db.transaction(() -> db.lookupByRID(r[0], true).asVertex().newEdge(et, bh[0])); return null; });
          } else if (sc.equals("S2")) {
            on(A, () -> { db.begin(); bh[0] = db.lookupByRID(r[1], true).asVertex(); return null; });
            on(B, () -> { db.transaction(() -> db.lookupByRID(r[1], true).asVertex().delete()); return null; });
            on(A, () -> { db.lookupByRID(r[0], true).asVertex().newEdge(et, bh[0]); db.commit(); return null; });
          } else {
            on(A, () -> { db.begin(); db.lookupByRID(r[0], true).asVertex().newEdge(et, db.lookupByRID(r[1], true).asVertex()); return null; });
            try { on(B, () -> { db.transaction(() -> db.lookupByRID(r[1], true).asVertex().delete()); return null; }); }
            catch (Exception e) { bOut = e.getClass().getSimpleName(); }
            on(A, () -> { db.commit(); return null; });
          }
        } catch (Exception e) {
          aOut = e.getClass().getSimpleName();
          try { on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; }); } catch (Exception ignore) { }
        }
        boolean bExists;
        try { db.lookupByRID(r[1], true); bExists = true; } catch (RecordNotFoundException e) { bExists = false; }
        long edges = db.countType(et, true);
        long dangling = 0;
        Iterator<? extends Identifiable> it = db.iterateType(et, true);
        while (it.hasNext()) { Edge e = it.next().asEdge(); try { db.lookupByRID(e.getIn().getIdentity(), true); } catch (RecordNotFoundException x) { dangling++; } }
        String sqlOut, cyOut;
        try (ResultSet rs = db.query("sql", "SELECT out('" + et + "').size() AS c FROM " + r[0])) { sqlOut = String.valueOf((Object) rs.next().getProperty("c")); } catch (Exception e) { sqlOut = e.getClass().getSimpleName(); }
        try (ResultSet rs = db.query("opencypher", "MATCH (x:V {name: 'a'})-[:" + et + "]->(y) RETURN count(y) AS c")) { cyOut = String.valueOf((Object) rs.next().getProperty("c")); } catch (Exception e) { cyOut = e.getClass().getSimpleName(); }
        long aOutEdges;
        try { aOutEdges = db.lookupByRID(r[0], true).asVertex().countEdges(Vertex.DIRECTION.OUT, et); } catch (Exception e) { aOutEdges = -1; }
        System.out.printf("%s %s: A=%s B=%s b exists=%s, %s edges=%d dangling=%d a.countEdges(OUT)=%d sql out().size()=%s cypher count=%s%n", et, sc, aOut, bOut, bExists, et, edges, dangling, aOutEdges, sqlOut, cyOut);
        db.transaction(() -> { db.command("sql", "DELETE FROM U").close(); db.command("sql", "DELETE FROM E").close(); db.command("sql", "DELETE FROM V").close(); });
      }
    A.shutdown(); B.shutdown();
    db.close();
  }
}
