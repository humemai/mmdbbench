import com.arcadedb.database.*;
import java.util.concurrent.*;

public class LostUpdateLargeDocument {
  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    ExecutorService threadA = Executors.newSingleThreadExecutor();
    ExecutorService threadB = Executors.newSingleThreadExecutor();

    for (int size : new int[] { 30_000, 70_000 }) {
      RID[] rid = new RID[1];
      db.transaction(() -> rid[0] = db.newDocument("Doc").set("n", 0).set("s", "x".repeat(size)).save().getIdentity());

      // A reads the document
      Document[] read = new Document[1];
      threadA.submit(() -> {
        db.begin();
        read[0] = db.lookupByRID(rid[0], true).asDocument();
      }).get();

      // B adds 1 to n and commits
      threadB.submit(() -> db.transaction(() -> {
        MutableDocument d = db.lookupByRID(rid[0], true).asDocument().modify();
        d.set("n", d.getInteger("n") + 1);
        d.save();
      })).get();

      // A adds 1 to the value it read and commits
      String outcome;
      try {
        threadA.submit(() -> {
          MutableDocument d = read[0].modify();
          d.set("n", read[0].getInteger("n") + 1);
          d.save();
          db.commit();
          return null;
        }).get();
        outcome = "A committed";
      } catch (ExecutionException e) {
        outcome = "A failed with " + e.getCause().getClass().getSimpleName();
        threadA.submit(() -> {
          if (db.isTransactionActive())
            db.rollback();
        }).get();
      }

      int n = db.lookupByRID(rid[0], true).asDocument().getInteger("n");
      int committed = outcome.equals("A committed") ? 2 : 1;
      System.out.println("size " + size + ": " + outcome + ", n = " + n + ", committed increments = " + committed
          + (n == committed ? "" : "  <-- B's increment is lost"));
    }
    threadA.shutdown();
    threadB.shutdown();
    db.close();
  }
}
