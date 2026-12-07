// REMOVE WHEN: PRs ArcadeData/arcadedb#10313 and #10316 are verified or dropped (2026-10-19). Issue #10304 repro: multi-page vertices under REPEATABLE_READ, concurrent edge add, then delete it.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.concurrent.*;

public class Repro10304 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0] + "/r10304"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.transaction(() -> { db.getSchema().createVertexType("V", 1); db.getSchema().createEdgeType("E", 1); });
    RID[] v = new RID[2];
    db.transaction(() -> {
      v[0] = db.newVertex("V").set("id", 0).set("blob", "x".repeat(200 * 1024)).save().getIdentity();
      v[1] = db.newVertex("V").set("id", 1).set("blob", "y".repeat(200 * 1024)).save().getIdentity();
    });
    ExecutorService other = Executors.newSingleThreadExecutor();
    String outcome;
    db.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    v[0].asVertex().modify().set("value", 1).save(); v[1].asVertex().modify().set("value", 1).save();
    RID added = other.submit(() -> { RID[] e = new RID[1]; db.transaction(() -> e[0] = v[0].asVertex().newEdge("E", v[1].asVertex()).getIdentity()); return e[0]; }).get();
    try { added.asEdge().delete(); outcome = "BROKEN delete accepted at delete()"; try { db.commit(); outcome += ", commit ok"; } catch (Exception e2) { outcome += ", commit failed " + e2.getClass().getSimpleName(); } }
    catch (Exception e) { outcome = "FIXED delete() refused: " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replace("\n"," ").substring(0, Math.min(90, String.valueOf(e.getMessage()).length())); }
    if (db.isTransactionActive()) db.rollback();
    int[] c = new int[3];
    db.transaction(() -> {
      c[0] = (int) v[0].asVertex().countEdges(Vertex.DIRECTION.OUT, "E"); c[1] = (int) v[1].asVertex().countEdges(Vertex.DIRECTION.IN, "E");
      for (var it = db.iterateType("E", true); it.hasNext(); it.next()) c[2]++;
    });
    System.out.println("RESULT repro10304 " + outcome + " list entries OUT " + c[0] + " IN " + c[1] + ", E records " + c[2] + " (expected 1/1/1 after refused; BROKEN leaves 1/1/0)");
    other.shutdownNow(); db.close(); System.exit(0);
  }
}
