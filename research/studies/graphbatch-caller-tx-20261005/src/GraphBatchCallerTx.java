import com.arcadedb.database.*;
import com.arcadedb.engine.TransactionManager;
import com.arcadedb.exception.ConcurrentModificationException;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.File;
import java.util.*;

/**
 * GraphBatch inside a transaction the caller opened: does the batch commit it, and with which WAL setting?
 *
 *   java -cp 'lib/*:.' GraphBatchCallerTx <dbDir>
 *
 * Every case: the caller begins a transaction, saves one Note document (a 4,000-character payload) and then calls one
 * GraphBatch method; afterwards it asks whether a transaction is still active and rolls back. A Note that is still
 * there after the rollback was committed by the batch. WAL bytes are the delta of the transaction manager's
 * bytesWritten and of the summed size of the database's *.wal files across the case; the same Note committed by the
 * caller alone is the yardstick (W0), and a batch call without a caller transaction (W2) shows what the batch's own
 * commit adds with the builder defaults.
 */
public class GraphBatchCallerTx {
  static Database db;
  static String path;
  static final String PAYLOAD = "x".repeat(4000);

  public static void main(final String[] a) throws Exception {
    path = a[0];
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Note");
    db.command("sql", "CREATE VERTEX TYPE V");
    db.command("sql", "CREATE EDGE TYPE E");
    final RID[] vs = new RID[4];
    db.transaction(() -> {
      for (int i = 0; i < vs.length; i++)
        vs[i] = db.newVertex("V").save().getIdentity();
    });

    // the first Note allocates the type's first page; committed here so every case below writes into an existing page
    db.transaction(() -> note("warm-up"));

    // W0: the yardstick, the same Note committed by the caller alone (no batch open)
    long[] w = wal();
    db.begin();
    note("W0");
    db.commit();
    System.out.println("W0 caller alone: begin, save Note, commit -> WAL " + delta(w));

    // A: createVertices(type, count) inside the caller's transaction, then rollback
    try (GraphBatch batch = db.batch().build()) {
      w = wal();
      db.begin();
      note("A");
      final RID[] rids = batch.createVertices("V", 2);
      afterCall("A createVertices(V, 2)", rids.length + " vertices", w);
    }
    report("A");

    // A2: createVertices(type, properties) - the other overload
    try (GraphBatch batch = db.batch().build()) {
      w = wal();
      db.begin();
      note("A2");
      final RID[] rids = batch.createVertices("V", new Object[][] { { "k", 1 }, { "k", 2 } });
      afterCall("A2 createVertices(V, properties)", rids.length + " vertices", w);
    }
    report("A2");

    // W2: the batch's own commit with the builder defaults, no caller transaction
    try (GraphBatch batch = db.batch().build()) {
      w = wal();
      batch.createVertices("V", 2);
      System.out.println("W2 createVertices(V, 2) with no caller transaction -> WAL " + delta(w));
    }

    // W3: same as A with the batch built withWAL(true): the instrument sees a batch commit when the WAL is on
    try (GraphBatch batch = db.batch().withWAL(true).build()) {
      w = wal();
      db.begin();
      note("W3");
      batch.createVertices("V", 2);
      afterCall("W3 createVertices(V, 2), batch withWAL(true)", "", w);
    }
    report("W3");

    // W4: while the batch from A is still open, an unrelated transaction of the caller on the same thread
    try (GraphBatch batch = db.batch().build()) {
      db.begin();
      note("W4a");
      batch.createVertices("V", 1);
      if (db.isTransactionActive())
        db.rollback();
      w = wal();
      db.begin();
      note("W4");
      db.commit();
      System.out.println("W4 batch still open, a later caller transaction (begin, save Note, commit) -> WAL " + delta(w));
    }
    w = wal();
    db.begin();
    note("W5");
    db.commit();
    System.out.println("W5 after close(), the same caller transaction -> WAL " + delta(w));

    // C1: newEdge + explicit flush()
    try (GraphBatch batch = db.batch().build()) {
      w = wal();
      db.begin();
      note("C1");
      batch.newEdge(vs[0], "E", vs[1]);
      batch.flush();
      afterCall("C1 newEdge + flush()", "", w);
    }
    report("C1");

    // C2: newEdge that fills the buffer (batch size 2: the second newEdge flushes)
    try (GraphBatch batch = db.batch().withBatchSize(2).build()) {
      w = wal();
      db.begin();
      note("C2");
      batch.newEdge(vs[1], "E", vs[2]);
      final boolean before = db.isTransactionActive();
      batch.newEdge(vs[2], "E", vs[3]);
      afterCall("C2 two newEdge calls, batch size 2 (transaction active after the first: " + before + ")", "", w);
    }
    report("C2");

    // C3: newEdge buffered, then close() inside the caller's transaction
    {
      final GraphBatch batch = db.batch().build();
      w = wal();
      db.begin();
      note("C3");
      batch.newEdge(vs[3], "E", vs[0]);
      batch.close();
      afterCall("C3 newEdge + close()", "", w);
    }
    report("C3");

    // D: the retry path - the first commit attempt fails with a retryable error (the class's own test hook,
    // standing in for a concurrent modification or a lost quorum)
    GraphBatch.TEST_BEFORE_VERTEX_COMMIT_HOOK = attempt -> {
      if (attempt == 1)
        throw new ConcurrentModificationException("injected on attempt 1");
    };
    try (GraphBatch batch = db.batch().build()) {
      w = wal();
      db.begin();
      note("D");
      final RID[] rids = batch.createVertices("V", 2);
      afterCall("D createVertices(V, 2), first commit attempt fails with a retryable error", rids.length + " vertices", w);
    } finally {
      GraphBatch.TEST_BEFORE_VERTEX_COMMIT_HOOK = null;
    }
    report("D");

    System.out.println("edges E: " + count("SELECT count(*) AS c FROM E") + ", vertices V: " + count("SELECT count(*) AS c FROM V"));
    db.close();
    db = f.open();
    System.out.println("after close and reopen: Notes " + count("SELECT count(*) AS c FROM Note") + " " + tags());
    db.close();
  }

  static void note(final String tag) {
    db.newDocument("Note").set("tag", tag).set("payload", PAYLOAD).save();
  }

  static void afterCall(final String what, final String extra, final long[] w0) {
    final boolean active = db.isTransactionActive();
    String rb;
    try {
      db.rollback();
      rb = "rollback() returned normally";
    } catch (final Exception e) {
      rb = "rollback() threw " + e.getClass().getSimpleName() + ": " + e.getMessage();
    }
    System.out.println(what + (extra.isEmpty() ? "" : " (" + extra + ")") + ": transaction active after the call: " + active + "; " + rb + "; WAL across the case "
        + delta(w0));
  }

  static void report(final String tag) {
    System.out.println("  Note '" + tag + "' rows after the rollback: " + count("SELECT count(*) AS c FROM Note WHERE tag = '" + tag + "'"));
  }

  static long count(final String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static String tags() {
    final List<String> t = new ArrayList<>();
    try (ResultSet rs = db.query("sql", "SELECT tag FROM Note ORDER BY tag")) {
      while (rs.hasNext())
        t.add(rs.next().getProperty("tag"));
    }
    return t.toString();
  }

  /** {transaction manager bytesWritten, summed size of the *.wal files} */
  static long[] wal() {
    final TransactionManager tm = ((DatabaseInternal) db).getTransactionManager();
    final long bytes = ((Number) tm.getStats().get("bytesWritten")).longValue();
    long files = 0;
    final File[] fs = new File(path).listFiles((d, n) -> n.endsWith(".wal"));
    if (fs != null)
      for (final File x : fs)
        files += x.length();
    return new long[] { bytes, files };
  }

  static String delta(final long[] w0) {
    final long[] w1 = wal();
    return String.format("bytesWritten +%,d, *.wal files +%,d bytes", w1[0] - w0[0], w1[1] - w0[1]);
  }
}
