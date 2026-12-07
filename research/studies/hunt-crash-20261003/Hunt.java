import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.exception.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;

import java.io.*;
import java.lang.management.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.atomic.*;

/**
 * Crash and durability harness. One class, three roles chosen by the first argument:
 * <pre>
 *   init   DB ACK WORKLOAD SEED          create the database and the schema, close cleanly
 *   write  DB ACK WORKLOAD SEED          run the writer threads until killed (docker kill / docker stop / self halt)
 *   verify DB ACK WORKLOAD SEED [what]   open the database (recovery), check every invariant, print a digest
 *   open   DB ACK WORKLOAD SEED          open only (the host kills it at a random moment during recovery)
 * </pre>
 * The ack directory holds one file per writer thread: "I s" before commit(), "A s nanos" after commit() returned
 * and the line was fsynced. Everything the verifier requires is derived from those files.
 */
public class Hunt {
  static String mode, dbPath, workload;
  static File ackDir;
  static long seed;
  static int threads = Integer.getInteger("hunt.threads", 4);
  static int epoch = Integer.getInteger("hunt.epoch", 0);
  static long haltAfter = Long.getLong("hunt.haltAfter", 0);
  static final boolean WALSIZES = Boolean.getBoolean("hunt.walsizes");
  static volatile boolean stop;
  static long maxUnits = Long.getLong("hunt.maxUnits", 0);

  static boolean go(final long s) {
    return !stop && (maxUnits <= 0 || s < maxUnits);
  }
  static final AtomicLong ackCount = new AtomicLong();
  static final AtomicLong inflightRows = new AtomicLong();
  static final List<String> violations = Collections.synchronizedList(new ArrayList<>());
  static final List<String> notes = Collections.synchronizedList(new ArrayList<>());

  static volatile String phase = "";

  /** true once the JVM has begun to shut down (SIGTERM): adding a hook is refused then */
  static boolean shuttingDown() {
    try {
      final Thread t = new Thread(() -> {
      });
      Runtime.getRuntime().addShutdownHook(t);
      Runtime.getRuntime().removeShutdownHook(t);
      return false;
    } catch (final IllegalStateException e) {
      return true;
    }
  }

  static void viol(final String s) {
    violations.add(phase + s);
    System.out.println("VIOLATION " + s);
  }

  static void note(final String s) {
    notes.add(phase + s);
    System.out.println("NOTE " + phase + s);
  }

  // ---------------------------------------------------------------- deterministic content
  static String tagName(final long t, final long s) {
    return "dyn" + Long.toHexString(h(t, s, 99, 4) & 0xFFFFFFFL);
  }

  static long mix(long z) {
    z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
    z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
    return z ^ (z >>> 31);
  }

  static long h(final long a, final long b, final long c, final long d) {
    return mix(seed * 0x9E3779B97F4A7C15L ^ mix(a * 0xD6E8FEB86659FD93L ^ mix(b * 0xCF1BBCDCBFA56319L ^ mix(c * 0xFF51AFD7ED558CCDL ^ d))));
  }

  // ---------------------------------------------------------------- acks
  static class Ack implements Closeable {
    final FileChannel ch;

    Ack(final String name) throws IOException {
      ackDir.mkdirs();
      ch = FileChannel.open(new File(ackDir, name).toPath(), StandardOpenOption.CREATE, StandardOpenOption.WRITE, StandardOpenOption.APPEND);
    }

    synchronized void line(final String s, final boolean sync) throws IOException {
      final ByteBuffer b = ByteBuffer.wrap((s + "\n").getBytes(StandardCharsets.UTF_8));
      while (b.hasRemaining())
        ch.write(b);
      if (sync)
        ch.force(true);
    }

    void intent(final long s) throws IOException {
      line("I " + s, false);
    }

    void acked(final long s) throws IOException {
      final long now = System.nanoTime();
      String ws = "";
      if (WALSIZES) {
        final File[] fs = new File(dbPath).listFiles((d, n) -> n.endsWith(".wal"));
        if (fs != null) {
          final StringBuilder sb = new StringBuilder(" W ");
          for (final File f : fs)
            sb.append(f.getName()).append(':').append(f.length()).append(',');
          ws = sb.toString();
        }
      }
      line("A " + s + " " + now + ws, true);
      final long n = ackCount.incrementAndGet();
      if (haltAfter > 0 && n == haltAfter)
        Runtime.getRuntime().halt(137);
    }

    @Override
    public void close() throws IOException {
      ch.close();
    }
  }

  static class TA {
    int t;
    long maxIntent = -1, maxAck = -1;
    boolean setupAcked;
    final Map<Long, Long> ackNanos = new HashMap<>();
  }

  /** key = t = epoch * 100 + tid */
  static Map<Integer, TA> readAcks() throws IOException {
    final Map<Integer, TA> m = new TreeMap<>();
    final File[] fs = ackDir.listFiles((d, n) -> n.matches("e\\d+-t\\d+\\.log"));
    if (fs == null)
      return m;
    for (final File f : fs) {
      final String[] p = f.getName().replace(".log", "").split("-");
      final int t = Integer.parseInt(p[0].substring(1)) * 100 + Integer.parseInt(p[1].substring(1));
      final TA ta = m.computeIfAbsent(t, k -> new TA());
      ta.t = t;
      for (final String line : Files.readAllLines(f.toPath(), StandardCharsets.UTF_8)) {
        final String[] w = line.split(" ");
        if (w.length < 2 && !line.equals("S"))
          continue; // torn last line cannot happen with one write() per line, but be tolerant
        switch (w[0]) {
        case "S" -> ta.setupAcked = true;
        case "I" -> ta.maxIntent = Math.max(ta.maxIntent, Long.parseLong(w[1]));
        case "A" -> {
          if (w.length >= 3) {
            ta.maxAck = Math.max(ta.maxAck, Long.parseLong(w[1]));
            ta.ackNanos.put(Long.parseLong(w[1]), Long.parseLong(w[2]));
          }
        }
        default -> {
        }
        }
      }
    }
    return m;
  }

  // ---------------------------------------------------------------- main
  public static void main(final String[] a) throws Exception {
    mode = a[0];
    dbPath = a[1];
    ackDir = new File(a[2]);
    workload = a[3];
    seed = Long.parseLong(a[4]);
    System.out.println("HUNT mode=" + mode + " workload=" + workload + " engine=" + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber()
        + ") java=" + System.getProperty("java.version") + " txWalFlush=" + GlobalConfiguration.TX_WAL_FLUSH.getValueAsInteger() + " txWalFiles="
        + GlobalConfiguration.TX_WAL_FILES.getValueAsInteger() + " txWAL=" + GlobalConfiguration.TX_WAL.getValueAsBoolean() + " epoch=" + epoch + " threads=" + threads);
    int rc = 0;
    try {
      switch (mode) {
      case "init" -> init();
      case "write" -> write();
      case "verify" -> rc = verify(a.length > 5 ? a[5] : "full");
      case "open" -> openOnly();
      case "exportimport" -> rc = exportImport();
      case "writeserver" -> HuntServer.write();
      case "restoreserver" -> rc = HuntServer.restoreVerify(a[5], Integer.parseInt(a[6]), Long.parseLong(a[7]));
      case "restoreverify" -> rc = restoreVerify(a[5], Integer.parseInt(a[6]), Long.parseLong(a[7]));
      default -> throw new IllegalArgumentException(mode);
      }
    } catch (final Throwable e) {
      System.out.println("FATAL " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      e.printStackTrace(System.out);
      rc = e instanceof com.arcadedb.exception.ArcadeDBException ? 12 : 13;
    }
    System.out.flush();
    Runtime.getRuntime().halt(rc); // no hooks: the JVM must not wait for non-daemon threads
  }

  static Database openDb(final boolean create) {
    final DatabaseFactory f = new DatabaseFactory(dbPath);
    final Database db = create ? f.create() : f.open();
    if (System.getProperty("hunt.asyncFlush") != null)
      db.setAsyncFlush(Boolean.parseBoolean(System.getProperty("hunt.asyncFlush")));
    return db;
  }

  static void init() throws Exception {
    final DatabaseFactory f = new DatabaseFactory(dbPath);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    Workloads.schema(workload, db);
    final long pre = Long.getLong("hunt.preload", 0);
    if (pre > 0) {
      // preload: the same writer code, as a synthetic epoch, so the verifier models it like any other writer
      epoch = 9999;
      maxUnits = pre;
      threads = Integer.getInteger("hunt.preloadThreads", 2);
      Workloads.write(workload, db);
      stop = true;
      Thread.sleep(500);
      System.out.println("PRELOAD units=" + pre + " threads=" + threads);
      epoch = 0;
      maxUnits = 0;
    }
    db.close();
    System.out.println("INIT done");
  }

  static void write() throws Exception {
    final long t0 = System.nanoTime();
    final Database db = openDb(false);
    System.out.println("OPENED_FOR_WRITE ms=" + (System.nanoTime() - t0) / 1_000_000);
    Runtime.getRuntime().addShutdownHook(new Thread(() -> {
      stop = true;
      // a hung shutdown leaves its thread dump behind
      final Thread w = new Thread(() -> {
        try {
          Thread.sleep(15_000);
        } catch (final InterruptedException e) {
          return;
        }
        dumpThreads("shutdown still running after 15s");
      }, "hunt-shutdown-watch");
      w.setDaemon(true);
      w.start();
    }, "hunt-sigterm"));
    if (Boolean.getBoolean("hunt.backup"))
      backupLoop(db);
    if (Boolean.getBoolean("hunt.compact"))
      compactLoop(db);
    final long rs = Long.getLong("hunt.runSeconds", 0);
    if (rs > 0) {
      final Thread t = new Thread(() -> {
        try {
          Thread.sleep(rs * 1000);
        } catch (final InterruptedException e) {
        }
        stop = true;
      }, "hunt-runtimer");
      t.setDaemon(true);
      t.start();
    }
    Workloads.write(workload, db);
    if (rs > 0) {
      db.close();
      System.out.println("CLEAN_CLOSE");
    } else {
      // the writer threads stopped because SIGTERM arrived: do not halt, the JVM exits when the shutdown hooks have finished
      Thread.sleep(Long.MAX_VALUE);
    }
  }

  static void dumpThreads(final String why) {
    final StringBuilder sb = new StringBuilder("THREADDUMP " + why + "\n");
    for (final ThreadInfo ti : ManagementFactory.getThreadMXBean().dumpAllThreads(true, true, 64))
      sb.append(ti.toString().replace("\n\n", "\n")).append("\n");
    System.out.println(sb);
    System.out.flush();
  }

  /** Restores a backup into dbPath and checks it as a snapshot taken at startNanos of the given epoch's writer JVM. */
  static int restoreVerify(final String backupFile, final int backupEpoch, final long startNanos) throws Exception {
    final File target = new File(dbPath);
    if (target.exists())
      throw new IllegalStateException("target exists");
    final long t0 = System.nanoTime();
    new com.arcadedb.integration.restore.Restore(backupFile, dbPath).restoreDatabase();
    System.out.println("RESTORED ms=" + (System.nanoTime() - t0) / 1_000_000 + " file=" + backupFile);
    return verifyRestored(backupEpoch, startNanos);
  }

  static int verifyRestored(final int backupEpoch, final long startNanos) throws Exception {
    final Map<Integer, TA> acks = readAcks();
    for (final TA ta : acks.values()) {
      final int e = ta.t / 100;
      if (e > backupEpoch) {
        // a writer that started after this backup: nothing of it is required
        ta.maxAck = -1;
        ta.setupAcked = false;
        ta.ackNanos.clear();
      } else if (e == backupEpoch) {
        long m = -1;
        final Map<Long, Long> keep = new HashMap<>();
        for (final Map.Entry<Long, Long> en : ta.ackNanos.entrySet())
          if (en.getValue() < startNanos) {
            keep.put(en.getKey(), en.getValue());
            m = Math.max(m, en.getKey());
          }
        ta.ackNanos.clear();
        ta.ackNanos.putAll(keep);
        ta.maxAck = m;
        // the setup commit may be after the backup started; only require it when a later commit was acknowledged first
        ta.setupAcked = m >= 0;
      }
    }
    final Database db = openDb(false);
    System.out.println("OPEN_OK");
    try {
      Workloads.verify(workload, db, acks);
      checkDatabase(db, false);
      System.out.println("DIGEST " + digest(db));
    } catch (final Throwable e) {
      viol("verifier exception " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      e.printStackTrace(System.out);
    }
    System.out.println("RESULT violations=" + violations.size());
    db.close();
    return violations.isEmpty() ? 0 : 10;
  }

  /** Content of every non-time-series type as a multiset of property maps, record ids and edge endpoints left out. */
  static Map<String, List<String>> contentByType(final Database db) {
    final Map<String, List<String>> m = new TreeMap<>();
    for (final DocumentType dt : db.getSchema().getTypes()) {
      if (dt instanceof com.arcadedb.schema.LocalTimeSeriesType)
        continue;
      final List<String> rows = new ArrayList<>();
      final Iterator<com.arcadedb.database.Record> it = db.iterateType(dt.getName(), false);
      while (it.hasNext()) {
        final com.arcadedb.database.Record r = it.next();
        final TreeMap<String, Object> props = new TreeMap<>();
        for (final Map.Entry<String, Object> e : ((Document) r).toMap(false).entrySet()) {
          final String k = e.getKey();
          if (k.startsWith("@") || k.equals("@in") || k.equals("@out"))
            continue;
          Object v = e.getValue();
          if (v instanceof float[])
            v = Arrays.toString((float[]) v);
          else if (v instanceof byte[])
            v = "bytes" + ((byte[]) v).length + ":" + Arrays.hashCode((byte[]) v);
          props.put(k, v);
        }
        rows.add(props.toString());
      }
      Collections.sort(rows);
      m.put(dt.getName(), rows);
    }
    return m;
  }

  /** EXPORT DATABASE of the recovered database, IMPORT DATABASE into a new one, compare the content. */
  static int exportImport() throws Exception {
    final Database db = openDb(false);
    final String file = new File(dbPath).getParent() + "/export-" + System.nanoTime() + ".jsonl.tgz";
    final Map<String, List<String>> before = contentByType(db);
    try (ResultSet rs = db.command("sql", "EXPORT DATABASE file://" + file)) {
      System.out.println("EXPORT " + rs.next().toJSON());
    }
    db.close();
    final String target = new File(dbPath).getParent() + "/imported";
    com.arcadedb.utility.FileUtils.deleteRecursively(new File(target));
    final Database db2 = new DatabaseFactory(target).create();
    try (ResultSet rs = db2.command("sql", "IMPORT DATABASE file://" + file)) {
      System.out.println("IMPORT " + rs.next().toJSON());
    }
    final Map<String, List<String>> after = contentByType(db2);
    for (final String t : before.keySet()) {
      final List<String> a = before.get(t), b = after.get(t);
      if (b == null)
        viol("export/import: type " + t + " is missing after the import");
      else if (!a.equals(b))
        viol("export/import: type " + t + " has " + a.size() + " records before and " + b.size() + " after, content " + (a.size() == b.size() ? "differs" : "count differs"));
    }
    for (final String t : after.keySet())
      if (!before.containsKey(t))
        viol("export/import: type " + t + " appeared from nowhere");
    System.out.println("EXPORTIMPORT types=" + before.size());
    db2.close();
    com.arcadedb.utility.FileUtils.deleteRecursively(new File(target));
    new File(file).delete();
    System.out.println("RESULT violations=" + violations.size());
    return violations.isEmpty() ? 0 : 10;
  }

  /** Compacts a random LSM index of a random user type every 120 ms: compaction and commits run together when the kill lands. */
  static void compactLoop(final Database db) {
    final Thread t = new Thread(() -> {
      final Random rnd = new Random(seed ^ 0x5eed);
      try {
        Thread.sleep(300);
        while (!stop) {
          final List<TypeIndex> idx = new ArrayList<>();
          for (final DocumentType dt : db.getSchema().getTypes())
            for (final TypeIndex ti : dt.getAllIndexes(false))
              if (ti.getType() == Schema.INDEX_TYPE.LSM_TREE)
                idx.add(ti);
          if (!idx.isEmpty()) {
            final TypeIndex ti = idx.get(rnd.nextInt(idx.size()));
            try {
              ti.compact();
            } catch (final Throwable e) {
              if (stop)
                return;
              System.out.println("COMPACT_ERROR " + ti.getName() + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
            }
          }
          Thread.sleep(120);
        }
      } catch (final InterruptedException e) {
      }
    }, "hunt-compact");
    t.setDaemon(true);
    t.start();
  }

  static void backupLoop(final Database db) {
    final Thread t = new Thread(() -> {
      try (Ack log = new Ack("backup-e" + epoch + ".log")) {
        final Random rnd = new Random(seed + epoch);
        Thread.sleep(600);
        while (!stop) {
          final long start = System.nanoTime();
          log.line("S " + start, true);
          try (ResultSet rs = db.command("sql", "BACKUP DATABASE")) {
            final Result r = rs.next();
            log.line("B " + start + " " + System.nanoTime() + " " + r.getProperty("backupFile"), true);
          } catch (final Throwable e) {
            if (stop)
              return;
            log.line("F " + start + " " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], true);
          }
          Thread.sleep(300 + rnd.nextInt(1200));
        }
      } catch (final Throwable e) {
        System.out.println("BACKUP_THREAD_ERROR " + e);
      }
    }, "hunt-backup");
    t.setDaemon(true);
    t.start();
  }

  static void openOnly() {
    final long t0 = System.nanoTime();
    final Database db = openDb(false);
    System.out.println("OPENED ms=" + (System.nanoTime() - t0) / 1_000_000);
    System.out.flush();
    // stay alive a moment so a kill can also land after the open; then leave without closing (a crash after recovery)
    try {
      Thread.sleep(Long.getLong("hunt.holdMs", 300));
    } catch (final InterruptedException e) {
    }
  }

  // ---------------------------------------------------------------- verify
  static int verify(final String what) throws Exception {
    final Thread wd = new Thread(() -> {
      try {
        Thread.sleep(Long.getLong("hunt.openTimeoutSec", 150) * 1000);
      } catch (final InterruptedException e) {
        return;
      }
      System.out.println("WATCHDOG open/verify did not finish");
      dumpThreads("watchdog");
      System.out.flush();
      Runtime.getRuntime().halt(97);
    }, "hunt-watchdog");
    wd.setDaemon(true);
    wd.start();

    final long t0 = System.nanoTime();
    final Database db;
    try {
      db = openDb(false);
    } catch (final Throwable e) {
      System.out.println("OPEN_FAILED " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      final StringWriter sw = new StringWriter();
      e.printStackTrace(new PrintWriter(sw));
      System.out.println(sw);
      System.out.flush();
      return e instanceof com.arcadedb.exception.ArcadeDBException ? 11 : 12;
    }
    System.out.println("OPEN_OK ms=" + (System.nanoTime() - t0) / 1_000_000);
    wd.interrupt(); // the open (recovery) finished within its bound; the checks that follow get a much larger one
    final Thread wd2 = new Thread(() -> {
      try {
        Thread.sleep(Long.getLong("hunt.verifyTimeoutSec", 1500) * 1000);
      } catch (final InterruptedException e) {
        return;
      }
      System.out.println("VERIFY_TIMEOUT the checks after the open did not finish");
      dumpThreads("verify watchdog");
      System.out.flush();
      Runtime.getRuntime().halt(98);
    }, "hunt-verify-watchdog");
    wd2.setDaemon(true);
    wd2.start();

    final Map<Integer, TA> acks = readAcks();
    boolean closeClean = !what.equals("digest-halt");
    try {
      if (what.equals("full") || what.equals("fullfix")) {
        Workloads.verify(workload, db, acks);
        checkCounts(db);
        checkDatabase(db, false);
      }
      if (what.equals("fullfix")) {
        // CHECK DATABASE FIX must repair what it reports without losing an acknowledged commit
        phase = "after CHECK DATABASE FIX: ";
        final String d0 = digest(db);
        try (ResultSet rs = db.command("sql", "CHECK DATABASE FIX DELETE ORPHANS RECLAIM UNREFERENCED FILES")) {
          final Result r = rs.next();
          System.out.println("FIX result: removedRecords=" + r.getProperty("removedRecords") + " reclaimed=" + r.getProperty("reclaimedUnreferencedFiles") + " autoFix=" + r.getProperty("autoFix"));
        }
        final String d1 = digest(db);
        if (!d0.equals(d1))
          viol("the database content changed: before " + d0 + " after " + d1);
        violations.removeIf(x -> false);
        final int before = violations.size();
        Workloads.verify(workload, db, acks);
        checkDatabase(db, false);
        phase = "";
        System.out.println("FIX verified, new violations=" + (violations.size() - before));
      }
      final String digest = digest(db);
      System.out.println("DIGEST " + digest);
    } catch (final Throwable e) {
      viol("verifier exception " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      final StringWriter sw = new StringWriter();
      e.printStackTrace(new PrintWriter(sw));
      System.out.println(sw);
    }
    System.out.println("RESULT violations=" + violations.size());
    System.out.flush();
    if (closeClean) {
      try {
        db.close();
      } catch (final Throwable e) {
        System.out.println("CLOSE_FAILED " + e);
      }
    }
    return violations.isEmpty() ? 0 : 10;
  }

  static Map<String, Object> checkDatabase(final Database db, final boolean fix) {
    final Map<String, Object> out = new LinkedHashMap<>();
    try (ResultSet rs = db.command("sql", fix ? "CHECK DATABASE FIX" : "CHECK DATABASE")) {
      final Result r = rs.next();
      for (final String k : r.getPropertyNames()) {
        final Object v = r.getProperty(k);
        out.put(k, v);
      }
    }
    final StringBuilder sb = new StringBuilder();
    boolean unclean = false;
    final Set<String> keys = new LinkedHashSet<>(Arrays.asList("totalCorruptedRecords", "totalUndecodableRecords", "totalConstraintViolations", "corruptedIndexes", "corruptedTimeSeries",
        "invalidLinks", "edgesMissingOutReference", "edgesMissingInReference", "unreachableEdgeRecords", "totalWarnings", "distinctMissingReferences",
        "removedRecords", "rebuiltIndexes", "autoFix", "prunedDanglingEntries", "reconnectedEdges", "repairedTimeSeries"));
    for (final String k : keys) {
      final Object v = out.get(k);
      String s = String.valueOf(v);
      if (s.length() > 300)
        s = s.substring(0, 300) + "...";
      final boolean zero = v == null || (v instanceof Number && ((Number) v).longValue() == 0) || (v instanceof Collection && ((Collection<?>) v).isEmpty())
          || (v instanceof Map && ((Map<?, ?>) v).isEmpty()) || s.equals("[]") || s.equals("{}") || s.equals("0");
      if (!zero) {
        unclean = true;
        sb.append(' ').append(k).append('=').append(s);
      }
    }
    final Object unref = out.get("unreferencedFiles");
    if (unref instanceof Collection && !((Collection<?>) unref).isEmpty())
      note("unreferenced files left behind: " + unref);
    System.out.println("CHECK_DATABASE" + (fix ? "_FIX" : "") + (unclean ? " UNCLEAN" + sb : " clean"));
    if (unclean && !fix && workload.equals("w2b") && phase.isEmpty())
      note("graph batch sessions are not atomic, CHECK DATABASE reports the in-flight session:" + sb);
    else if (unclean && !fix)
      viol("CHECK DATABASE reports:" + sb);
    if (unclean && fix)
      note("CHECK DATABASE FIX reported:" + sb);
    return out;
  }

  /** SHA-256 over every record of every document/vertex/edge type (rid + json), in RID order, plus index entry counts. */
  static String digest(final Database db) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    final List<String> names = new ArrayList<>();
    for (final DocumentType dt : db.getSchema().getTypes())
      names.add(dt.getName());
    Collections.sort(names);
    long recs = 0;
    for (final String n : names) {
      final DocumentType dt = db.getSchema().getType(n);
      if (dt instanceof com.arcadedb.schema.LocalTimeSeriesType) {
        try (ResultSet rs = db.query("sql", "SELECT FROM `" + n + "`")) {
          final List<String> rows = new ArrayList<>();
          while (rs.hasNext())
            rows.add(rs.next().toJSON().toString());
          Collections.sort(rows);
          for (final String s : rows) {
            md.update(s.getBytes(StandardCharsets.UTF_8));
            recs++;
          }
        }
        continue;
      }
      final List<String> rows = new ArrayList<>();
      final Iterator<com.arcadedb.database.Record> it = db.iterateType(n, false);
      while (it.hasNext()) {
        final com.arcadedb.database.Record r = it.next();
        rows.add(r.getIdentity() + " " + r.toJSON());
      }
      Collections.sort(rows);
      for (final String s : rows) {
        md.update(s.getBytes(StandardCharsets.UTF_8));
        recs++;
      }
      md.update(("|" + n + ":" + rows.size()).getBytes());
    }
    final StringBuilder sb = new StringBuilder();
    for (final byte b : md.digest())
      sb.append(String.format("%02x", b));
    return sb.substring(0, 24) + " records=" + recs;
  }

  // ---------------------------------------------------------------- generic index vs scan check
  static void checkIndexes(final Database db, final String typeName) {
    final DocumentType dt = db.getSchema().getType(typeName);
    final List<Document> scan = new ArrayList<>();
    final Iterator<com.arcadedb.database.Record> it = db.iterateType(typeName, false);
    while (it.hasNext())
      scan.add((Document) it.next());
    for (final TypeIndex ti : dt.getAllIndexes(false)) {
      if (ti.getType() != Schema.INDEX_TYPE.LSM_TREE && ti.getType() != Schema.INDEX_TYPE.HASH)
        continue; // vector, sparse vector, full text, geospatial: no equality semantics
      try {
        checkOneIndex(db, ti, scan);
      } catch (final Throwable e) {
        viol("index " + ti.getName() + " check threw " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]);
      }
    }
  }

  @SuppressWarnings({ "unchecked", "rawtypes" })
  static void checkOneIndex(final Database db, final TypeIndex ti, final List<Document> scan) {
    final List<String> props = ti.getPropertyNames();
    final Map<List<Object>, Set<RID>> expect = new HashMap<>();
    for (final Document d : scan) {
      final List<Object> key = new ArrayList<>();
      boolean skip = false;
      for (final String p : props) {
        final Object v = d.get(p);
        if (v == null)
          skip = true;
        key.add(v);
      }
      if (!skip)
        expect.computeIfAbsent(key, k -> new HashSet<>()).add(d.getIdentity());
    }
    long expectedEntries = 0;
    for (final Set<RID> s : expect.values())
      expectedEntries += s.size();
    final long entries = ti.countEntries();
    if (entries != expectedEntries)
      viol("index " + ti.getName() + " (" + ti.getType() + ") countEntries=" + entries + " but a scan of " + ti.getTypeName() + " finds " + expectedEntries);

    // full iteration (ordered indexes; hash indexes may not support it)
    try {
      final Map<List<Object>, Set<RID>> got = new HashMap<>();
      final IndexCursor c = ti.iterator(true);
      long n = 0;
      while (c.hasNext()) {
        final Identifiable r = c.next();
        final List<Object> key = new ArrayList<>(Arrays.asList(c.getKeys()));
        got.computeIfAbsent(key, k -> new HashSet<>()).add(r.getIdentity());
        n++;
      }
      if (!got.equals(expect))
        viol("index " + ti.getName() + " iteration returned " + n + " entries over " + got.size() + " keys, the scan has " + expectedEntries + " over " + expect.size() + " keys; " + diffSummary(expect, got));
    } catch (final UnsupportedOperationException e) {
      // hash index
    }
    // equality for every key
    int bad = 0;
    String first = null;
    for (final Map.Entry<List<Object>, Set<RID>> e : expect.entrySet()) {
      final Set<RID> g = new HashSet<>();
      final IndexCursor c = ti.get(e.getKey().toArray());
      while (c.hasNext())
        g.add(c.next().getIdentity());
      if (!g.equals(e.getValue())) {
        bad++;
        if (first == null)
          first = e.getKey() + " index=" + g + " scan=" + e.getValue();
      }
    }
    if (bad > 0)
      viol("index " + ti.getName() + " equality lookup disagrees with the scan for " + bad + " of " + expect.size() + " keys, first " + first);
    // equality for keys that are absent must return nothing
    // range (ordered indexes)
    if (ti.supportsOrderedIterations() && !expect.isEmpty()) {
      final List<List<Object>> keys = new ArrayList<>(expect.keySet());
      try {
        Collections.sort((List) keys, (x, y) -> {
          for (int i = 0; i < ((List) x).size(); i++) {
            final int c = ((Comparable) ((List) x).get(i)).compareTo(((List) y).get(i));
            if (c != 0)
              return c;
          }
          return 0;
        });
      } catch (final ClassCastException e) {
        return;
      }
      final Random rnd = new Random(seed ^ ti.getName().hashCode());
      int rbad = 0;
      String rfirst = null;
      for (int q = 0; q < 25; q++) {
        final int i = rnd.nextInt(keys.size()), j = Math.min(keys.size() - 1, i + rnd.nextInt(Math.max(1, keys.size() / 4)));
        final Object[] lo = keys.get(i).toArray(), hi = keys.get(j).toArray();
        final Set<RID> g = new HashSet<>();
        final IndexCursor c = ti.range(true, lo, true, hi, true);
        while (c.hasNext())
          g.add(c.next().getIdentity());
        final Set<RID> e = new HashSet<>();
        for (int k = i; k <= j; k++)
          e.addAll(expect.get(keys.get(k)));
        if (!g.equals(e)) {
          rbad++;
          if (rfirst == null)
            rfirst = "[" + keys.get(i) + ".." + keys.get(j) + "] index=" + g.size() + " scan=" + e.size();
        }
      }
      if (rbad > 0)
        viol("index " + ti.getName() + " range query disagrees with the scan in " + rbad + " of 25 ranges, first " + rfirst);
    }
  }

  static String diffSummary(final Map<List<Object>, Set<RID>> expect, final Map<List<Object>, Set<RID>> got) {
    int missing = 0, extra = 0;
    String m = null, x = null;
    for (final Map.Entry<List<Object>, Set<RID>> e : expect.entrySet()) {
      final Set<RID> g = got.get(e.getKey());
      for (final RID r : e.getValue())
        if (g == null || !g.contains(r)) {
          missing++;
          if (m == null)
            m = e.getKey() + "->" + r;
        }
    }
    for (final Map.Entry<List<Object>, Set<RID>> e : got.entrySet()) {
      final Set<RID> s = expect.get(e.getKey());
      for (final RID r : e.getValue())
        if (s == null || !s.contains(r)) {
          extra++;
          if (x == null)
            x = e.getKey() + "->" + r;
        }
    }
    return "missing from index " + missing + " (first " + m + "), extra in index " + extra + " (first " + x + ")";
  }

  /** The cached record counters (count(*), countType) against a scan, for every type that is not a time series. */
  static void checkCounts(final Database db) {
    for (final DocumentType dt : db.getSchema().getTypes()) {
      if (dt instanceof com.arcadedb.schema.LocalTimeSeriesType)
        continue;
      long scan = 0;
      final Iterator<com.arcadedb.database.Record> it = db.iterateType(dt.getName(), false);
      while (it.hasNext()) {
        it.next();
        scan++;
      }
      final long viaSql = sqlLong(db, "SELECT count(*) AS c FROM `" + dt.getName() + "`");
      final long viaApi = db.countType(dt.getName(), false);
      if (viaSql != scan || viaApi != scan)
        viol("record count of " + dt.getName() + ": SELECT count(*) = " + viaSql + ", countType() = " + viaApi + ", a scan finds " + scan);
    }
  }

  static long sqlLong(final Database db, final String q, final Object... p) {
    try (ResultSet rs = db.query("sql", q, p)) {
      final Number n = rs.next().getProperty(rs.getExactSizeIfKnown() >= 0 ? "c" : "c");
      return n == null ? 0 : n.longValue();
    }
  }
}
