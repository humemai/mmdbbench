import com.arcadedb.database.*;
import com.arcadedb.event.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class DeleteRaceNotRetried {
  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc");
    db.command("sql", "CREATE PROPERTY Doc.key INTEGER");
    db.command("sql", "CREATE INDEX ON Doc (key) UNIQUE");
    db.command("sql", "CREATE VERTEX TYPE Vtx");
    db.command("sql", "CREATE PROPERTY Vtx.key INTEGER");
    db.command("sql", "CREATE INDEX ON Vtx (key) UNIQUE");

    // When the statement on the main thread is about to write the target record, another thread deletes that
    // record and commits. This only fixes the timing of a race that concurrent deletes of the same key hit on their own.
    ExecutorService otherThread = Executors.newSingleThreadExecutor();
    AtomicReference<RID> target = new AtomicReference<>();
    AtomicBoolean armed = new AtomicBoolean();
    Runnable concurrentDelete = () -> {
      if (armed.compareAndSet(true, false))
        try {
          otherThread.submit(() -> db.transaction(() -> db.deleteRecord(db.lookupByRID(target.get(), true)))).get();
        } catch (Exception e) {
          throw new RuntimeException(e);
        }
    };
    db.getEvents().registerListener((BeforeRecordDeleteListener) record -> {
      if (record.getIdentity().equals(target.get()))
        concurrentDelete.run();
      return true;
    });
    db.getEvents().registerListener((BeforeRecordUpdateListener) record -> {
      if (record.getIdentity().equals(target.get()))
        concurrentDelete.run();
      return true;
    });

    run(db, target, armed, "Doc", "DELETE FROM Doc WHERE key = 1", Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    run(db, target, armed, "Doc", "DELETE FROM Doc WHERE key = 1", Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    run(db, target, armed, "Doc", "UPDATE Doc SET v = 1 WHERE key = 1", Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    run(db, target, armed, "Vtx", "DELETE FROM Vtx WHERE key = 1", Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    run(db, target, armed, "Vtx", "MATCH (x:Vtx {key: 1}) DELETE x", Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    otherThread.shutdown();
    db.close();
  }

  static void run(Database db, AtomicReference<RID> target, AtomicBoolean armed, String type, String sql,
      Database.TRANSACTION_ISOLATION_LEVEL isolation) {
    db.transaction(() -> target.set((type.equals("Doc") ? db.newDocument(type) : db.newVertex(type)).set("key", 1).save().getIdentity()));
    armed.set(true);
    db.setTransactionIsolationLevel(isolation);
    AtomicInteger attempts = new AtomicInteger();
    String language = sql.startsWith("MATCH") ? "opencypher" : "sql";
    long[] count = new long[1];
    String outcome;
    try {
      db.transaction(() -> {
        attempts.incrementAndGet();
        try (ResultSet rs = db.command(language, sql)) {
          count[0] = language.equals("sql") ? ((Number) rs.next().getProperty("count")).longValue() : rs.stream().count();
        }
      }, false, 3);
      outcome = "committed, " + (language.equals("sql") ? "count = " : "rows returned = ") + count[0];
    } catch (Exception e) {
      { StringBuilder sb = new StringBuilder(); for (Throwable t = e; t != null; t = t.getCause()) sb.append(" <- ").append(t.getClass().getName()).append(": ").append(String.valueOf(t.getMessage()).split("\n")[0]); outcome = sb.toString(); }
    }
    db.setTransactionIsolationLevel(Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    System.out.println(isolation + ", " + sql + ", concurrent delete ran: " + !armed.get() + ", transaction(..., 3): attempts "
        + attempts + ", " + outcome);
  }
}
