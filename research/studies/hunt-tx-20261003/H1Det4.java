import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import java.util.*;
import java.util.concurrent.*;

/** A reads; B (n+1, append gB bytes) commits; A (n+1 from its read, append gA bytes) saves and commits. Sizes across the page boundary. */
public class H1Det4 {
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
    int lost = 0, total = 0;
    for (String type : new String[] {"Vtx", "Doc"})
      for (int size = 60000; size <= 70000; size += 500)
        for (int gB : new int[] {0, 2000})
          for (int gA : new int[] {0, 2000}) {
            final int sz = size;
            RID[] r = new RID[1];
            db.transaction(() -> r[0] = (type.equals("Doc") ? db.newDocument(type) : db.newVertex(type)).set("n", 0).set("s", "x".repeat(sz)).save().getIdentity());
            Document[] seen = new Document[1];
            on(A, () -> { db.begin(); seen[0] = db.lookupByRID(r[0], true).asDocument(); return null; });
            on(B, () -> { db.begin(); MutableDocument d = db.lookupByRID(r[0], true).asDocument().modify(); d.set("n", d.getInteger("n") + 1); d.set("s", d.getString("s") + "b".repeat(gB)); d.save(); db.commit(); return null; });
            String outcome;
            try {
              on(A, () -> { MutableDocument d = seen[0].modify(); d.set("n", seen[0].getInteger("n") + 1); d.set("s", seen[0].getString("s") + "a".repeat(gA)); d.save(); db.commit(); return null; });
              outcome = "committed";
            } catch (Exception e) {
              outcome = e.getClass().getSimpleName();
              on(A, () -> { if (db.isTransactionActive()) db.rollback(); return null; });
            }
            Document fin = db.lookupByRID(r[0], true).asDocument();
            int n = fin.getInteger("n");
            boolean bLost = outcome.equals("committed") && n != 2;
            total++;
            if (bLost) lost++;
            if (bLost || a.length > 1)
              System.out.printf("%s size=%d gB=%d gA=%d A=%s n=%d len=%d %s%n", type, size, gB, gA, outcome, n, fin.getString("s").length(), bLost ? "LOST" : "ok");
          }
    System.out.println("RESULT lost=" + lost + " of " + total);
    A.shutdown(); B.shutdown();
    db.close();
  }
}
