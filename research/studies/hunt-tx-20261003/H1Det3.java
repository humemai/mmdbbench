import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

/**
 * Deterministic read-modify-write race: A reads the record; B increments n and commits; A then modifies the object it
 * read (n + 1), saves and commits. Expected: A's commit fails with a retryable conflict (n = 1), or A sees B's value.
 */
public class H1Det3 {
  static Database db;
  static ExecutorService A = Executors.newSingleThreadExecutor(), B = Executors.newSingleThreadExecutor();

  static <T> T on(ExecutorService ex, Callable<T> c) throws Exception {
    try { return ex.submit(c).get(60, TimeUnit.SECONDS); } catch (ExecutionException e) { throw (Exception) e.getCause(); }
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE VERTEX TYPE Vtx");
    for (String type : new String[] {"Doc", "Vtx"})
      for (int size : new int[] {100, 30000, 65000, 70000, 200000})
        for (String when : new String[] {"modify-after-B", "modify-before-B"}) {
          RID[] r = new RID[1];
          db.transaction(() -> r[0] = (type.equals("Doc") ? db.newDocument(type) : db.newVertex(type)).set("n", 0).set("s", "x".repeat(size)).save().getIdentity());
          Document[] seen = new Document[1];
          MutableDocument[] mod = new MutableDocument[1];
          on(A, () -> {
            db.begin();
            seen[0] = db.lookupByRID(r[0], true).asDocument();
            if (when.equals("modify-before-B")) mod[0] = seen[0].modify();
            return null;
          });
          on(B, () -> { db.begin(); MutableDocument d = db.lookupByRID(r[0], true).asDocument().modify(); d.set("n", d.getInteger("n") + 1); d.save(); db.commit(); return null; });
          String outcome;
          try {
            on(A, () -> {
              MutableDocument d = mod[0] != null ? mod[0] : seen[0].modify();
              d.set("n", d.getInteger("n") + 1);
              d.save();
              db.commit();
              return null;
            });
            outcome = "A committed";
          } catch (Exception e) {
            outcome = "A failed: " + e.getClass().getSimpleName();
            on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; });
          }
          int n = db.lookupByRID(r[0], true).asDocument().getInteger("n");
          int want = outcome.equals("A committed") ? 2 : 1;
          System.out.printf("%-4s size=%-6d %-16s %-48s n=%d %s%n", type, size, when, outcome, n, n == want ? "OK" : "LOST UPDATE (want " + want + ")");
        }
    A.shutdown(); B.shutdown();
    db.close();
  }
}
