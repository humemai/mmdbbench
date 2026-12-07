import com.arcadedb.database.*;
import com.arcadedb.event.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Forces the race the 12-thread hunt hit: A's SQL statement has selected record R and is about to write it when B
 * deletes R and commits. A listener on A's thread runs B's transaction at that moment (once).
 */
public class H2DelForced {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE K");
    db.command("sql", "CREATE PROPERTY K.key INTEGER");
    db.command("sql", "CREATE INDEX ON K (key) UNIQUE");
    ExecutorService threadB = Executors.newSingleThreadExecutor();
    AtomicReference<RID> target = new AtomicReference<>();
    AtomicBoolean armed = new AtomicBoolean();
    Runnable bDeletes = () -> {
      try {
        threadB.submit(() -> db.transaction(() -> db.deleteRecord(db.lookupByRID(target.get(), true)))).get();
      } catch (Exception e) {
        throw new RuntimeException(e);
      }
    };
    db.getEvents().registerListener((BeforeRecordDeleteListener) r -> {
      if (r.getIdentity().equals(target.get()) && armed.compareAndSet(true, false)) bDeletes.run();
      return true;
    });
    db.getEvents().registerListener((BeforeRecordUpdateListener) r -> {
      if (r.getIdentity().equals(target.get()) && armed.compareAndSet(true, false)) bDeletes.run();
      return true;
    });
    String[] statements = {"DELETE FROM K WHERE key = ?", "UPDATE K SET v = 1 WHERE key = ?"};
    int key = 0;
    for (String sql : statements) {
      for (Database.TRANSACTION_ISOLATION_LEVEL iso : Database.TRANSACTION_ISOLATION_LEVEL.values()) {
        final int k = ++key;
        db.transaction(() -> target.set(db.newDocument("K").set("key", k).save().getIdentity()));
        armed.set(true);
        AtomicInteger attempts = new AtomicInteger();
        long[] rows = new long[1];
        String outcome;
        db.setTransactionIsolationLevel(iso);
        try {
          db.transaction(() -> {
            attempts.incrementAndGet();
            try (ResultSet rs = db.command("sql", sql, k)) { rows[0] = ((Number) rs.next().getProperty("count")).longValue(); }
          }, false, 3);
          outcome = "committed, count = " + rows[0];
        } catch (Exception e) {
          outcome = e.getClass().getSimpleName() + ": " + e.getMessage();
        }
        db.setTransactionIsolationLevel(Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
        System.out.println(iso + " | " + sql.replace("?", String.valueOf(k)) + " | attempts " + attempts + " | " + outcome);
      }
    }
    threadB.shutdown();
    db.close();
  }
}
