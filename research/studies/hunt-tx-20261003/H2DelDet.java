import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;

/** Thread A reads record R, thread B deletes R and commits, then A writes R. What does A get? */
public class H2DelDet {
  static Database db;
  static ExecutorService A = Executors.newSingleThreadExecutor(), B = Executors.newSingleThreadExecutor();

  static <T> T on(ExecutorService ex, Callable<T> c) throws Exception {
    try { return ex.submit(c).get(60, TimeUnit.SECONDS); } catch (ExecutionException e) { throw (Exception) e.getCause(); }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE K");
    db.command("sql", "CREATE PROPERTY K.key INTEGER");
    db.command("sql", "CREATE INDEX ON K (key) UNIQUE");
    String[] actions = {"java delete", "java update", "sql DELETE FROM WHERE key", "sql DELETE FROM rid", "sql UPDATE WHERE key", "sql DELETE VERTEX rid", "cypher DETACH DELETE", "cypher SET"};
    for (Database.TRANSACTION_ISOLATION_LEVEL iso : Database.TRANSACTION_ISOLATION_LEVEL.values()) {
      for (int i = 0; i < actions.length; i++) {
        final String act = actions[i];
        final int key = i + 100 * iso.ordinal();
        RID r = db.transaction(() -> {}, false) ? null : null;
        final RID[] rid = new RID[1];
        db.transaction(() -> rid[0] = db.newVertex("K").set("key", key).set("v", 0).save().getIdentity());
        final Vertex[] seen = new Vertex[1];
        String outcome;
        on(A, () -> { db.begin(iso); seen[0] = db.query("sql", "SELECT FROM K WHERE key = ?", key).next().getVertex().get(); return null; });
        on(B, () -> { db.begin(); db.lookupByRID(rid[0], true).asVertex().delete(); db.commit(); return null; });
        try {
          on(A, () -> {
            switch (act) {
            case "java delete" -> seen[0].delete();
            case "java update" -> seen[0].modify().set("v", 1).save();
            case "sql DELETE FROM WHERE key" -> db.command("sql", "DELETE FROM K WHERE key = ?", key).close();
            case "sql DELETE FROM rid" -> db.command("sql", "DELETE FROM " + rid[0]).close();
            case "sql UPDATE WHERE key" -> db.command("sql", "UPDATE K SET v = 1 WHERE key = ?", key).close();
            case "sql DELETE VERTEX rid" -> db.command("sql", "DELETE VERTEX " + rid[0]).close();
            case "cypher DETACH DELETE" -> db.command("opencypher", "MATCH (k:K {key: $k}) DETACH DELETE k", Map.of("k", key)).close();
            default -> db.command("opencypher", "MATCH (k:K {key: $k}) SET k.v = 1", Map.of("k", key)).close();
            }
            db.commit();
            return null;
          });
          outcome = "committed";
        } catch (Exception e) {
          outcome = e.getClass().getSimpleName() + (e instanceof NeedRetryException ? " (retryable)" : " (NOT retryable)");
          on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; });
        }
        System.out.printf("%-15s %-28s -> %s%n", iso, act, outcome);
      }
    }
    A.shutdown(); B.shutdown();
    db.close();
  }
}
