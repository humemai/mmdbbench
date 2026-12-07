// REMOVE WHEN: PR ArcadeData/arcadedb#10332 (issue #10315) is verified or dropped (2026-10-19). Issue #10315 repro: tx creates k lightweight twins, concurrent commit appends one more, tx deletes k+1.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.concurrent.*;

public class Repro10315 {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0] + "/r10315"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE EDGE TYPE L LIGHTWEIGHT").close();
    RID[] v = new RID[2];
    db.transaction(() -> { for (int i = 0; i < 2; i++) v[i] = db.newVertex("V").set("id", i).save().getIdentity(); });
    ExecutorService other = Executors.newSingleThreadExecutor();
    final int k = 1;
    String outcome; int deleted = 0;
    db.begin();
    for (int i = 0; i < k; i++) v[0].asVertex().newEdge("L", v[1].asVertex());
    other.submit(() -> db.transaction(() -> v[0].asVertex().newEdge("L", v[1].asVertex()))).get();
    Edge twin = v[0].asVertex().getEdges(Vertex.DIRECTION.OUT, "L").iterator().next();
    try {
      for (int i = 0; i < k + 1; i++) { twin.delete(); deleted++; }
      outcome = "BROKEN delete accepted (" + deleted + " deletes accepted, tx created " + k + ", committed concurrently 1)";
      try { db.commit(); outcome += ", commit ok"; } catch (Exception e2) { outcome += ", commit failed " + e2.getClass().getSimpleName(); }
    } catch (Exception e) {
      String m = String.valueOf(e.getMessage()).replace("\n", " ");
      outcome = "FIXED delete #" + (deleted + 1) + " refused: " + e.getClass().getSimpleName() + " " + m.substring(0, Math.min(90, m.length()));
    }
    if (db.isTransactionActive()) db.rollback();
    int[] c = new int[2];
    db.transaction(() -> { c[0] = (int) v[0].asVertex().countEdges(Vertex.DIRECTION.OUT, "L"); c[1] = (int) v[1].asVertex().countEdges(Vertex.DIRECTION.IN, "L"); });
    boolean broken = outcome.startsWith("BROKEN") && c[0] == 0;
    String tag = outcome.startsWith("FIXED") && c[0] == 1 && c[1] == 1 ? "FIXED" : "BROKEN";
    System.out.println("RESULT repro10315 " + tag + " " + outcome.replaceFirst("^(FIXED|BROKEN) ", "") + "; L edges after: OUT " + c[0] + " IN " + c[1] + " (before: 1 committed + " + k + " created; expected 1/1 after refusal, concurrent twin must survive)");
    other.shutdownNow(); db.close(); System.exit(0);
  }
}
