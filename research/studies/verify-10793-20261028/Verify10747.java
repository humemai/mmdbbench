// Verification of ArcadeData/arcadedb#10747 (closed by #10793): a parallel scan stopped early (LIMIT) no longer logs "Error during parallel scan" WARNINGs.
// Usage: java -cp 'JARS/*:CLASSES' Verify10747 MODE DBDIR   MODE = natural (the issue's repro: reopen the database before every LIMIT query, cold page cache,
// ITER=2000 queries over 100,000 rows) | stall (deterministic: a listener on the bucket read makes a producer wait inside a read until the close interrupts it and then
// throws what the page load throws, as the engine's own test does). Log lines are counted by the caller from stderr (run-10747.sh). Exits 1 on any FAIL.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.event.AfterRecordReadListener;
import com.arcadedb.exception.DatabaseOperationException;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.InterruptedIOException;
import java.util.HashSet;
import java.util.List;
import java.util.ArrayList;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class Verify10747 {
  static int fails = 0;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok)
      fails++;
  }

  static long q(Database d, String sql) {
    try (ResultSet rs = d.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  static boolean parallelPlan(Database d, String query) {
    try (ResultSet rs = d.query("sql", "EXPLAIN " + query)) {
      return ((String) rs.next().getProperty("executionPlanAsString")).contains("(parallel)");
    }
  }

  static void build(String path, int rows) {
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    final Database d = f.create();
    d.command("sql", "CREATE DOCUMENT TYPE D");
    d.command("sql", "CREATE PROPERTY D.id INTEGER");
    d.command("sql", "CREATE PROPERTY D.grp INTEGER");
    d.command("sql", "CREATE PROPERTY D.val DOUBLE");
    d.command("sql", "CREATE PROPERTY D.cat STRING");
    d.command("sql", "CREATE INDEX ON D (id) UNIQUE");
    for (int lo = 0; lo < rows; lo += 50_000) {
      final int from = lo, to = Math.min(rows, lo + 50_000);
      d.transaction(() -> {
        for (int i = from; i < to; i++)
          d.newDocument("D").set("id", i).set("grp", i % 1000).set("val", i / 7.0).set("cat", "c" + (i % 20)).save();
      });
    }
    d.close();
  }

  static void natural(String path) {
    final int rows = 100_000, iter = Integer.parseInt(System.getenv().getOrDefault("ITER", "2000")), lim = 1000;
    build(path, rows);
    Database d = new DatabaseFactory(path).open();
    check("the LIMIT scan is planned in parallel (EXPLAIN shows (parallel))", parallelPlan(d, "SELECT id, grp, val, cat FROM D LIMIT " + lim), "");
    int bad = 0;
    for (int k = 0; k < iter; k++) {
      d.close();
      d = new DatabaseFactory(path).open(); // a fresh page cache: the first reads of a run are page loads
      final Set<Integer> ids = new HashSet<>();
      int n = 0;
      boolean ok = true;
      try (ResultSet rs = d.query("sql", "SELECT id, grp, val, cat FROM D LIMIT " + lim)) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          final int id = ((Number) r.getProperty("id")).intValue();
          n++;
          ids.add(id);
          if (((Number) r.getProperty("grp")).intValue() != id % 1000 || ((Number) r.getProperty("val")).doubleValue() != id / 7.0
              || !("c" + (id % 20)).equals(r.getProperty("cat")))
            ok = false;
        }
      }
      if (n != lim || ids.size() != lim || !ok)
        bad++;
    }
    check("every LIMIT answer is correct (" + iter + " queries)", bad == 0, bad + " bad");
    check("count(*) and sum(id) exact afterwards", q(d, "SELECT count(*) AS c FROM D") == rows && q(d, "SELECT sum(id) AS c FROM D") == (long) rows * (rows - 1) / 2, "");
    d.close();
    d.drop();
  }

  static void stall(String path) throws Exception {
    final int rows = 50_000, iters = Integer.parseInt(System.getenv().getOrDefault("STALL_ITER", "5"));
    final Database d = new DatabaseFactory(path).exists() ? new DatabaseFactory(path).open() : null;
    if (d != null)
      d.drop();
    final Database db = new DatabaseFactory(path).create();
    db.getConfiguration().setValue(GlobalConfiguration.QUERY_PARALLEL_SCAN_PAGES_PER_UNIT, 2);
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.transaction(() -> {
      for (int i = 0; i < rows; i++)
        db.newDocument("D").set("id", i).save();
    });
    final long halfWay;
    try (ResultSet rs = db.query("sql", "SELECT @rid AS rid FROM D WHERE id = ?", rows / 4)) {
      halfWay = ((com.arcadedb.database.Identifiable) rs.next().getProperty("rid")).getIdentity().getPosition();
    }
    check("the scan is planned in parallel", parallelPlan(db, "SELECT FROM D"), "");
    final Thread main = Thread.currentThread();
    final Thread watchdog = new Thread(() -> {
      try {
        Thread.sleep(300_000);
        System.out.println("CHECK FAIL stall arm hung for 300 s (harness invalid)");
        System.out.flush();
        Runtime.getRuntime().halt(4);
      } catch (InterruptedException e) {
      }
    });
    watchdog.setDaemon(true);
    watchdog.start();
    int notInterrupted = 0;
    for (int k = 0; k < iters; k++) {
      final CountDownLatch stalled = new CountDownLatch(1), thrown = new CountDownLatch(1);
      final AfterRecordReadListener stall = rec -> {
        if (rec.getIdentity().getPosition() < halfWay || Thread.currentThread() == main)
          return rec;
        stalled.countDown();
        try {
          Thread.sleep(60_000);
          return rec;
        } catch (InterruptedException e) {
          thrown.countDown();
          throw new DatabaseOperationException("Error during read lock", new InterruptedIOException("Interrupted while acquiring I/O lock for page"));
        }
      };
      db.getEvents().registerListener(stall);
      try {
        final ResultSet rs = db.query("sql", "SELECT FROM D");
        if (!rs.hasNext())
          throw new IllegalStateException("no row");
        rs.next();
        // the producers read ahead only as far as the bounded channels allow: keep draining rows until one of them is inside the stalled read
        final long until = System.currentTimeMillis() + 30_000;
        while (stalled.getCount() > 0 && System.currentTimeMillis() < until && !stalled.await(20, TimeUnit.MILLISECONDS)) {
          if (rs.hasNext())
            rs.next();
          else
            break;
        }
        final boolean inRead = stalled.getCount() == 0;
        rs.close();
        final boolean interrupted = thrown.await(30, TimeUnit.SECONDS);
        if (!inRead || !interrupted)
          notInterrupted++;
        Thread.sleep(1000); // the producer's catch runs right after the throw
      } finally {
        db.getEvents().unregisterListener(stall);
      }
    }
    check("a producer was inside a stalled read and was interrupted by the close in every iteration (" + iters + ")", notInterrupted == 0, notInterrupted + " not");
    check("count(*) exact afterwards", q(db, "SELECT count(*) AS c FROM D WHERE id >= 0") == rows, "");
    db.close();
  }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version") + " mode " + a[0] + " cpus "
        + Runtime.getRuntime().availableProcessors());
    if (a[0].equals("natural"))
      natural(a[1]);
    else
      stall(a[1]);
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.out.flush();
    System.exit(fails == 0 ? 0 : 1);
  }
}
