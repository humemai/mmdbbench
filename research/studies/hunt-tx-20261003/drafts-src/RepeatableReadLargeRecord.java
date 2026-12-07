import com.arcadedb.database.*;
import java.util.concurrent.*;

public class RepeatableReadLargeRecord {
  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    ExecutorService otherThread = Executors.newSingleThreadExecutor();

    for (int size : new int[] { 1_000, 70_000 }) {
      for (boolean changeTail : new boolean[] { false, true }) {
        RID[] rid = new RID[1];
        db.transaction(() -> rid[0] = db.newDocument("Doc").set("v", 0).set("s", "x".repeat(size)).save().getIdentity());

        db.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
        Document first = db.lookupByRID(rid[0], true).asDocument();
        String before = "v = " + first.getInteger("v") + ", s.length() = " + first.getString("s").length();

        // another transaction sets v = 1 (and, in the second case, also appends to s) and commits
        otherThread.submit(() -> db.transaction(() -> {
          MutableDocument d = db.lookupByRID(rid[0], true).asDocument().modify();
          d.set("v", 1);
          if (changeTail)
            d.set("s", d.getString("s") + "y");
          d.save();
        })).get();

        String after;
        try {
          Document again = db.lookupByRID(rid[0], true).asDocument();
          after = "v = " + again.getInteger("v") + ", s.length() = " + again.getString("s").length();
        } catch (Exception e) {
          after = e.getClass().getSimpleName() + ": " + e.getMessage();
        }
        db.rollback();
        System.out.println("size " + size + (changeTail ? ", other tx changes v and s: " : ", other tx changes v:      ") + "first read " + before
            + " | read again in the same REPEATABLE_READ transaction: " + after);
      }
    }
    otherThread.shutdown();
    db.close();
  }
}
