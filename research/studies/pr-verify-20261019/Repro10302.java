// REMOVE WHEN: PRs ArcadeData/arcadedb#10313 and #10316 are verified or dropped (2026-10-19). Issue #10302 repro: stale list + concurrent lightweight edge, then delete it.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.concurrent.*;

public class Repro10302 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0] + "/r10302"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE EDGE TYPE L LIGHTWEIGHT").close(); db.command("sql", "CREATE EDGE TYPE F").close();
    RID[] v = new RID[2];
    db.transaction(() -> { for (int i = 0; i < 2; i++) v[i] = db.newVertex("V").set("id", i).save().getIdentity(); });
    ExecutorService other = Executors.newSingleThreadExecutor();
    String outcome;
    db.begin();
    v[0].asVertex().newEdge("F", v[1].asVertex());
    Edge added = other.submit(() -> { Edge[] e = new Edge[1]; db.transaction(() -> e[0] = v[0].asVertex().newEdge("L", v[1].asVertex())); return e[0]; }).get();
    try { added.delete(); outcome = "BROKEN delete accepted at delete()"; try { db.commit(); outcome += ", commit ok"; } catch (Exception e2) { outcome += ", commit failed " + e2.getClass().getSimpleName(); } }
    catch (Exception e) { outcome = "FIXED delete() refused: " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n"," ").substring(0, Math.min(90, String.valueOf(e.getMessage()).length())); }
    if (db.isTransactionActive()) db.rollback();
    int[] c = new int[2];
    db.transaction(() -> { c[0] = (int) v[0].asVertex().countEdges(Vertex.DIRECTION.OUT, "L"); c[1] = (int) v[1].asVertex().countEdges(Vertex.DIRECTION.IN, "L"); });
    System.out.println("RESULT repro10302 " + outcome + " L edges after: OUT " + c[0] + " IN " + c[1] + " (expected 1/1 after refused, 0/0 if deleted)");
    other.shutdownNow(); db.close(); System.exit(0);
  }
}
