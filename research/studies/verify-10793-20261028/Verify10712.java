// Verification of ArcadeData/arcadedb#10712 (closed by #10793): at REPEATABLE_READ count(*) and countType() repeat inside a transaction,
// at READ_COMMITTED they follow commits, and LOCK TYPE in the reading transaction keeps a scan from seeing part of a concurrent commit.
// A scan without the lock can still see part of a commit: that is documented by design and is only REPORTED (INFO lines), never a CHECK.
// Usage: java -cp 'JARS/*:CLASSES' Verify10712 DBDIR   (env CHUNKS=30 REPS=3 READERS=4). Prints CHECK ok / CHECK FAIL / INFO lines, exits 1 on any FAIL.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.exception.LockTimeoutException;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public class Verify10712 {
  static int fails = 0;
  static final int C = 10_000;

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

  static long scan(Database d) {
    long c = 0;
    try (ResultSet rs = d.query("sql", "SELECT id FROM T")) {
      while (rs.hasNext()) {
        rs.next();
        c++;
      }
    }
    return c;
  }

  static long countStar(Database d) {
    return q(d, "SELECT count(*) AS c FROM T");
  }

  static long countType(Database d) {
    return d.countType("T", true);
  }

  static Database fresh(String path, boolean index, int rows) {
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    final Database d = f.create();
    d.command("sql", "CREATE DOCUMENT TYPE T");
    d.command("sql", "CREATE PROPERTY T.id INTEGER");
    if (index)
      d.command("sql", "CREATE INDEX ON T (id) UNIQUE");
    if (rows > 0)
      d.transaction(() -> {
        for (int i = 0; i < rows; i++)
          d.command("sql", "INSERT INTO T SET id = ?, v = 0", i);
      });
    return d;
  }

  /** The reporter's foreign commit from another thread: 50 inserts (ids 100..149), one update, one delete; 100 rows become 149. */
  static void foreignCommit(Database d) throws Exception {
    final AtomicReference<Throwable> failure = new AtomicReference<>();
    final Thread w = new Thread(() -> {
      try {
        d.begin();
        for (int i = 100; i < 150; i++)
          d.command("sql", "INSERT INTO T SET id = ?, v = 0", i);
        d.command("sql", "UPDATE T SET v = 1 WHERE id = 5");
        d.command("sql", "DELETE FROM T WHERE id = 6");
        d.commit();
      } catch (Throwable e) {
        failure.set(e);
      }
    });
    w.start();
    w.join();
    if (failure.get() != null)
      throw new RuntimeException("foreign commit failed", failure.get());
  }

  static void deterministic(String path) throws Exception {
    // S1: RR, scan first (pins the pages), then counts; a foreign commit; counts must repeat; own writes are added on top
    Database d = fresh(path + "-s1", true, 100);
    d.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    long s0 = scan(d), c0 = countStar(d), t0 = countType(d);
    foreignCommit(d);
    long s1 = scan(d), c1 = countStar(d), t1 = countType(d), ci = q(d, "SELECT count(id) AS c FROM T");
    check("RR: scan, count(*), countType before the foreign commit are 100", s0 == 100 && c0 == 100 && t0 == 100, s0 + "/" + c0 + "/" + t0);
    check("RR: scan stays 100 after the foreign commit (pages pinned)", s1 == 100, s1);
    check("RR: count(*) repeats (100) after the foreign commit", c1 == 100, c1);
    check("RR: countType repeats (100) after the foreign commit", t1 == 100, t1);
    check("RR: count(id) stays 100", ci == 100, ci);
    d.command("sql", "INSERT INTO T SET id = 1000, v = 0");
    long own1 = countStar(d), ownT = countType(d);
    check("RR: own insert is added on top of the pinned count (101)", own1 == 101 && ownT == 101, own1 + "/" + ownT);
    d.rollback();
    long out = countStar(d);
    check("RR: outside the transaction the count is the committed 149", out == 149, out);
    d.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    long n1 = countStar(d), n2 = scan(d);
    d.rollback();
    check("RR: the next transaction counts from the committed state (149, scan 149)", n1 == 149 && n2 == 149, n1 + "/" + n2);
    d.drop();

    // S2: RR, count first, own inserts and an own delete on top, a foreign commit in between
    d = fresh(path + "-s2", true, 100);
    d.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    long a0 = countStar(d);
    for (int i = 2000; i < 2003; i++)
      d.command("sql", "INSERT INTO T SET id = ?, v = 0", i);
    long a1 = countStar(d);
    foreignCommit(d);
    long a2 = countStar(d), a2t = countType(d);
    d.command("sql", "DELETE FROM T WHERE id = 2002");
    long a3 = countStar(d), a3t = countType(d);
    d.rollback();
    check("RR: count 100, +3 own inserts = 103", a0 == 100 && a1 == 103, a0 + "/" + a1);
    check("RR: after a foreign commit count(*)/countType stay 103 (own writes on top of the pinned count)", a2 == 103 && a2t == 103, a2 + "/" + a2t);
    check("RR: an own delete of an own insert gives 102", a3 == 102 && a3t == 102, a3 + "/" + a3t);
    d.drop();

    // S3: count first, scan second: the javadoc says each repeats but they can disagree (information only for the scan)
    d = fresh(path + "-s3", true, 100);
    d.begin(Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ);
    long b0 = countStar(d);
    foreignCommit(d);
    long bs = scan(d), b1 = countStar(d), bs2 = scan(d);
    d.rollback();
    check("RR: count taken before a foreign commit repeats (100)", b0 == 100 && b1 == 100, b0 + "/" + b1);
    System.out.println("INFO RR count-first order: scan after the commit = " + bs + " (then " + bs2 + "), count = " + b1 + " (by design they can differ, #10792 tracks a snapshot level)");
    d.drop();

    // S4: READ_COMMITTED still follows commits
    d = fresh(path + "-s4", true, 100);
    d.begin(Database.TRANSACTION_ISOLATION_LEVEL.READ_COMMITTED);
    long r0 = countStar(d);
    foreignCommit(d);
    long r1 = countStar(d), rt = countType(d), rs = scan(d);
    d.rollback();
    check("RC: count(*)/countType/scan follow the commit (100 -> 149)", r0 == 100 && r1 == 149 && rt == 149 && rs == 149, r0 + " -> " + r1 + "/" + rt + "/" + rs);
    d.drop();
  }

  static class Res {
    final AtomicLong scans = new AtomicLong(), partial = new AtomicLong(), countMismatch = new AtomicLong(), countPartial = new AtomicLong(),
        overlapped = new AtomicLong(), lockTimeouts = new AtomicLong(), writerRetries = new AtomicLong(), rcCountMoved = new AtomicLong();
    final AtomicReference<Throwable> error = new AtomicReference<>();
    final TreeMap<Long, Integer> ms = new TreeMap<>();
    volatile boolean writerDone = true;
    volatile long finalCount = -1;
  }

  static Res stress(String path, String level, boolean lock, int chunks, int readers) throws Exception {
    final Database d = fresh(path, false, 0);
    if (lock)
      d.getConfiguration().setValue(GlobalConfiguration.COMMIT_LOCK_TIMEOUT, 60_000L);
    final Res r = new Res();
    final AtomicInteger committed = new AtomicInteger();
    final java.util.concurrent.atomic.AtomicBoolean stop = new java.util.concurrent.atomic.AtomicBoolean();
    final Database.TRANSACTION_ISOLATION_LEVEL lv = Database.TRANSACTION_ISOLATION_LEVEL.valueOf(level);
    final List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < readers; t++) {
      final Thread th = new Thread(() -> {
        while (!stop.get()) {
          try {
            d.begin(lv);
            try {
              if (lock)
                try (ResultSet ignored = d.command("sql", "LOCK TYPE T")) {
                  // LOCK TYPE returns a status row
                }
              final int before = committed.get();
              final long c1 = countStar(d), t1 = countType(d);
              final long m = scan(d);
              final long c2 = countStar(d), t2 = countType(d);
              final int after = committed.get();
              r.scans.incrementAndGet();
              if (before != after)
                r.overlapped.incrementAndGet();
              if (m % C != 0)
                synchronized (r.ms) {
                  r.partial.incrementAndGet();
                  r.ms.merge(m, 1, Integer::sum);
                }
              if (lv == Database.TRANSACTION_ISOLATION_LEVEL.REPEATABLE_READ) {
                if (c1 != c2 || t1 != t2)
                  r.countMismatch.incrementAndGet();
              } else if (c1 != c2 || t1 != t2)
                r.rcCountMoved.incrementAndGet();
              if (c1 % C != 0 || t1 % C != 0)
                r.countPartial.incrementAndGet();
            } finally {
              d.rollback();
            }
          } catch (LockTimeoutException e) {
            r.lockTimeouts.incrementAndGet();
          } catch (Throwable e) {
            r.error.compareAndSet(null, e);
          }
          if (lock)
            try {
              Thread.sleep(2);
            } catch (InterruptedException ie) {
              return;
            }
        }
      });
      th.setDaemon(true);
      ts.add(th);
    }
    for (Thread th : ts)
      th.start();
    for (int k = 0; k < chunks; k++) {
      final int kk = k;
      boolean done = false;
      for (int attempt = 0; attempt < 100 && !done; attempt++) {
        try {
          d.transaction(() -> {
            for (int i = kk * C; i < (kk + 1) * C; i++)
              d.newDocument("T").set("id", i).set("txt", "row-" + i + "-" + "x".repeat(40)).save();
          }, false, 1);
          done = true;
        } catch (LockTimeoutException e) {
          r.writerRetries.incrementAndGet();
        }
      }
      if (!done) {
        r.writerDone = false;
        break;
      }
      committed.set(k + 1);
    }
    stop.set(true);
    for (Thread th : ts)
      th.join(120_000);
    r.finalCount = countStar(d);
    d.drop();
    return r;
  }

  static String top(Res r) {
    final List<String> l = new ArrayList<>();
    synchronized (r.ms) {
      for (var e : r.ms.entrySet()) {
        if (l.size() >= 5)
          break;
        l.add(e.getKey() + "x" + e.getValue());
      }
    }
    return l.toString();
  }

  public static void main(String[] a) throws Exception {
    final String path = a[0];
    final int chunks = Integer.parseInt(System.getenv().getOrDefault("CHUNKS", "30"));
    final int reps = Integer.parseInt(System.getenv().getOrDefault("REPS", "3"));
    final int readers = Integer.parseInt(System.getenv().getOrDefault("READERS", "4"));
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version") + " chunks=" + chunks + " reps=" + reps
        + " readers=" + readers + " cpus=" + Runtime.getRuntime().availableProcessors());
    deterministic(path);

    for (boolean lock : new boolean[] { false, true }) {
      for (String level : new String[] { "REPEATABLE_READ", "READ_COMMITTED" }) {
        long scans = 0, partial = 0, mismatch = 0, countPartial = 0, overlapped = 0, timeouts = 0, retries = 0, rcMoved = 0;
        boolean writerDone = true, finalOk = true;
        Throwable err = null;
        final List<String> tops = new ArrayList<>();
        for (int rep = 0; rep < reps; rep++) {
          final Res r = stress(path + "-st", level, lock, chunks, readers);
          scans += r.scans.get();
          partial += r.partial.get();
          mismatch += r.countMismatch.get();
          countPartial += r.countPartial.get();
          overlapped += r.overlapped.get();
          timeouts += r.lockTimeouts.get();
          retries += r.writerRetries.get();
          rcMoved += r.rcCountMoved.get();
          writerDone &= r.writerDone;
          finalOk &= r.finalCount == (long) chunks * C;
          if (r.error.get() != null && err == null)
            err = r.error.get();
          tops.add(top(r));
        }
        final String tag = (lock ? "LOCK TYPE, " : "no lock, ") + level;
        System.out.println("INFO stress [" + tag + "]: " + scans + " scans, " + partial + " saw part of a commit (" + String.format("%.3f", scans == 0 ? 0.0 : 100.0 * partial / scans)
            + " %), " + overlapped + " scan transactions overlapped a commit, count mismatches within a tx " + mismatch + ", RC counts that moved within a tx " + rcMoved
            + ", partial counts " + countPartial + ", lock timeouts " + timeouts + ", writer retries " + retries + ", m per rep " + tops);
        check("[" + tag + "] harness ran: scans > 0, no reader error, writer finished all chunks, final count " + (long) chunks * C,
            scans > 0 && err == null && writerDone && finalOk, "scans=" + scans + " err=" + err + " writerDone=" + writerDone + " finalOk=" + finalOk);
        check("[" + tag + "] count(*) / countType never a partial chunk (multiple of " + C + ")", countPartial == 0, countPartial);
        if (!lock && level.equals("REPEATABLE_READ")) {
          check("[" + tag + "] count(*) and countType repeat inside every transaction (overlap seen in " + overlapped + " of " + scans + " transactions)",
              mismatch == 0 && overlapped > 0, "mismatches=" + mismatch + " overlapped=" + overlapped);
        }
        if (!lock && level.equals("READ_COMMITTED"))
          System.out.println("INFO [" + tag + "] counts that followed a commit within one transaction: " + rcMoved + " (expected > 0 at READ_COMMITTED)");
        if (lock)
          check("[" + tag + "] a scan never sees part of a concurrent commit (0 of " + scans + ")", partial == 0, partial);
        else
          System.out.println("INFO [" + tag + "] by design: " + partial + " of " + scans + " scans saw part of a commit"
              + (partial == 0 ? " (none seen in this run: the LOCK TYPE result below is weaker evidence)" : ""));
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version"));
    System.exit(fails == 0 ? 0 : 1);
  }
}
