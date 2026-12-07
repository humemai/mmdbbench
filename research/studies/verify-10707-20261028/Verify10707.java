// Verification of ArcadeData/arcadedb#10707 (fixed by #10812, merge abe9a1947d): a stopped server must not reopen or create a database,
// because a late thread (a security reload sweep, a request still finishing) that did so held the database file lock and made the next
// server on the same directory fail with OverlappingFileLockException. The issue gives the mechanism, not a program, so this is the
// mechanism with an embedded ArcadeDBServer: a thread other than the one that called stop() calls getDatabase / createDatabase afterwards.
// Prints one CHECK line per expectation and exits 1 on any FAIL. Scenario A: a late call after stop(). Scenario B: a thread calling
// getDatabase in a loop while stop() runs (a load racing the stop).
import com.arcadedb.ContextConfiguration;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.ComponentFile;
import com.arcadedb.server.ArcadeDBServer;
import java.io.File;
import java.nio.file.Files;
import java.util.Comparator;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class Verify10707 {
  static int fails = 0;
  static final String DB = "graph";

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static ArcadeDBServer newServer(String root) {
    final ContextConfiguration c = new ContextConfiguration();
    c.setValue(GlobalConfiguration.SERVER_ROOT_PATH, root);
    c.setValue(GlobalConfiguration.SERVER_DATABASE_DIRECTORY, root + "/databases");
    c.setValue(GlobalConfiguration.HA_ENABLED, false);
    c.setValue(GlobalConfiguration.SERVER_ROOT_PASSWORD, "playwithdata");
    return new ArcadeDBServer(c);
  }

  static String chain(Throwable t) {
    final StringBuilder sb = new StringBuilder();
    for (int i = 0; t != null && i < 6; t = t.getCause(), i++) sb.append(i == 0 ? "" : " <- ").append(t.getClass().getSimpleName()).append(": ").append(t.getMessage());
    return sb.toString();
  }

  static boolean chainHas(Throwable t, String simpleName) {
    for (int i = 0; t != null && i < 6; t = t.getCause(), i++) if (t.getClass().getSimpleName().equals(simpleName)) return true;
    return false;
  }

  static String chainMessages(Throwable t) {
    final StringBuilder sb = new StringBuilder();
    for (int i = 0; t != null && i < 6; t = t.getCause(), i++) sb.append(t.getMessage()).append(' ');
    return sb.toString();
  }

  static void wipe(String dir) throws Exception {
    final File f = new File(dir);
    if (f.exists()) try (var s = Files.walk(f.toPath())) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
  }

  /** What the next server on the directory does first and what a held file lock breaks: open the database directly. Null = it opened. */
  static String openProbe(String path) {
    try (Database d = new DatabaseFactory(path).open()) {
      return d.isOpen() ? null : "not open";
    } catch (Throwable t) {
      return chain(t);
    }
  }

  static void closeStrays(String path) {
    try {
      final Database d = DatabaseFactory.getActiveDatabaseInstance(path);
      if (d != null) d.close();
    } catch (Throwable ignored) {
    }
  }

  static void quietStop(ArcadeDBServer s) {
    try { s.stop(); } catch (Throwable ignored) { }
  }

  public static void main(String[] a) throws Exception {
    final String base = a[0];
    wipe(base + "-a");
    wipe(base + "-b");
    scenarioA(base + "-a");
    scenarioB(base + "-b");
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.out.flush();
    System.exit(fails == 0 ? 0 : 1);
  }

  static void scenarioA(String root) throws Exception {
    System.out.println("== scenario A: a late open / create on a stopped server");
    final ArcadeDBServer s1 = newServer(root);
    s1.start();
    final Database created = s1.createDatabase(DB, ComponentFile.MODE.READ_WRITE);
    created.getSchema().createDocumentType("Doc");
    created.transaction(() -> created.newDocument("Doc").set("n", 1).save());
    final String path = s1.getDatabase(DB).getDatabasePath();
    check("before stop(): the server serves " + DB, s1.getDatabase(DB).isOpen() && s1.getDatabase(DB).countType("Doc", true) == 1, s1.getDatabase(DB).countType("Doc", true));

    s1.stop();
    check("after stop(): the server reports the database as not registered", !s1.existsDatabase(DB), s1.existsDatabase(DB));

    // from another thread, as the security watcher or a late request would
    final CompletableFuture<Object> lateOpen = CompletableFuture.supplyAsync(() -> s1.getDatabase(DB));
    Throwable openErr = null;
    Object openGot = null;
    try { openGot = lateOpen.get(30, TimeUnit.SECONDS); } catch (Throwable t) { openErr = t; }
    check("late getDatabase(name) after stop() is refused with DatabaseNotAvailableException",
        openErr != null && chainHas(openErr, "DatabaseNotAvailableException"), openErr == null ? "returned " + openGot : chain(openErr));
    check("the refusal says why (message names the stopped server)", openErr != null && chainMessages(openErr).contains("stopped"), openErr == null ? "no error" : chain(openErr));

    Throwable clientErr = null;
    try { s1.getDatabaseForClient(DB); } catch (Throwable t) { clientErr = t; }
    check("late getDatabaseForClient(name) after stop() is refused with DatabaseNotAvailableException",
        clientErr != null && chainHas(clientErr, "DatabaseNotAvailableException"), clientErr == null ? "returned a database" : chain(clientErr));

    Throwable createErr = null;
    try { s1.createDatabase("late10707", ComponentFile.MODE.READ_WRITE); } catch (Throwable t) { createErr = t; }
    check("late createDatabase(name) after stop() is refused with DatabaseNotAvailableException",
        createErr != null && chainHas(createErr, "DatabaseNotAvailableException"), createErr == null ? "created a database" : chain(createErr));
    check("the refused create left no directory behind", !new File(root + "/databases/late10707").exists(), new File(root + "/databases/late10707").exists());

    check("no database is registered behind the stopped server", !s1.existsDatabase(DB), s1.existsDatabase(DB));
    check("no database instance is open in the process after stop()", DatabaseFactory.getActiveDatabaseInstance(path) == null, DatabaseFactory.getActiveDatabaseInstance(path) == null ? "none" : "an instance");
    final String probe = openProbe(path);
    check("no database file lock is held after stop(): the directory opens directly", probe == null, probe == null ? "opened" : probe);

    // the failure of the issue: a second server on the same root directory. State is left as the late calls made it (no clean-up in between).
    ArcadeDBServer s2 = newServer(root);
    Throwable startErr = null;
    try { s2.start(); } catch (Throwable t) { startErr = t; }
    check("a second server on the same root directory starts", startErr == null, startErr == null ? "started" : chain(startErr));
    Throwable s2Err = null;
    long s2Count = -1;
    try { s2Count = s2.getDatabase(DB).countType("Doc", true); } catch (Throwable t) { s2Err = t; }
    check("the second server opens " + DB + " with its data", s2Err == null && s2Count == 1, s2Err == null ? "count " + s2Count : chain(s2Err));
    quietStop(s2);
    closeStrays(path);

    // a new lifecycle lifts the refusal (the same instance started again)
    Throwable restartErr = null;
    boolean reopened = false;
    try { s1.start(); reopened = s1.getDatabase(DB).isOpen(); } catch (Throwable t) { restartErr = t; }
    check("the stopped server, started again, opens its database", restartErr == null && reopened, restartErr == null ? "open=" + reopened : chain(restartErr));
    quietStop(s1);
    closeStrays(path);
  }

  static void scenarioB(String root) throws Exception {
    System.out.println("== scenario B: getDatabase in a loop on another thread while stop() runs");
    final ArcadeDBServer s1 = newServer(root);
    s1.start();
    final Database created = s1.createDatabase(DB, ComponentFile.MODE.READ_WRITE);
    created.getSchema().createDocumentType("Doc");
    created.transaction(() -> created.newDocument("Doc").set("n", 1).save());
    final String path = created.getDatabasePath();

    final AtomicBoolean run = new AtomicBoolean(true);
    final AtomicInteger served = new AtomicInteger();
    final AtomicInteger refused = new AtomicInteger();
    final AtomicInteger servedAfterStop = new AtomicInteger();
    final AtomicBoolean stopped = new AtomicBoolean(false);
    final Thread t = new Thread(() -> {
      while (run.get()) {
        final boolean afterStop = stopped.get();
        try {
          s1.getDatabase(DB);
          served.incrementAndGet();
          if (afterStop) servedAfterStop.incrementAndGet();
        } catch (Throwable e) {
          refused.incrementAndGet();
        }
        try { Thread.sleep(1); } catch (InterruptedException ie) { return; }
      }
    }, "late-getDatabase");
    t.start();
    Thread.sleep(300);
    s1.stop();
    stopped.set(true);
    Thread.sleep(500);
    run.set(false);
    t.join(10000);

    check("calls made after stop() returned were all refused (served after stop=" + servedAfterStop.get() + ", refused=" + refused.get() + ")", servedAfterStop.get() == 0 && refused.get() > 0, servedAfterStop.get());
    check("no database is registered behind the stopped server", !s1.existsDatabase(DB), s1.existsDatabase(DB));
    final String probe = openProbe(path);
    check("no database file lock is held: the directory opens directly", probe == null, probe == null ? "opened" : probe);
    final ArcadeDBServer s2 = newServer(root);
    Throwable startErr = null;
    long count = -1;
    try { s2.start(); count = s2.getDatabase(DB).countType("Doc", true); } catch (Throwable e) { startErr = e; }
    check("a second server on the same root directory starts and opens " + DB, startErr == null && count == 1, startErr == null ? "count " + count : chain(startErr));
    quietStop(s2);
    closeStrays(path);
  }
}
