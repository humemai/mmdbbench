// Targeted check 3 of the cdaade99c1 sweep: #9694 (concurrent inserts into one bucket no longer conflict at commit: in-flight page map, relisting of a
// released page, rejected-page handling) between a77e4fef37 and cdaade99c1. Data-layer change, so the check is about records and space, not speed.
// REMOVE WHEN: the 2026-10-13 regression sweep (cdaade99c1 against a77e4fef37) is handed back.
//
// Usage: java BucketInsertRace <dbDir> [threads=8] [txPerThread=300]
// Phase SYNC: `threads` threads insert into ONE bucket (and, second round, into a type with 2 buckets): transactions of 1..40 records with payloads of 8 B to
// 6 KB (a few over a page), about 10% rolled back, about 10% delete some of their own records in the same transaction, a commit that throws
// ConcurrentModificationException is retried (counted). Phase ASYNC: the same payloads through db.async() with commitEvery 50 and parallel level 4.
// After each phase: the committed set (each thread's own record of what it committed) against SELECT count(*) and a lookup of every record with its checksum,
// then again after close and reopen. RESULT lines: conflicts, lost, corrupt, duplicate, pages of the bucket per 1000 committed bytes (space), wall ms.
import com.arcadedb.database.*;
import com.arcadedb.engine.*;
import com.arcadedb.exception.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class BucketInsertRace {
  static Database db;
  static String path;

  static byte[] payload(Random r, int id) {
    final int len = switch (r.nextInt(10)) {
      case 0 -> 3000 + r.nextInt(3000);
      case 1, 2 -> 300 + r.nextInt(700);
      default -> 8 + r.nextInt(200);
    };
    final byte[] b = new byte[len];
    r.nextBytes(b);
    return b;
  }

  static long sum(byte[] b) {
    long s = 7;
    for (byte x : b)
      s = s * 31 + x;
    return s;
  }

  static final class Committed {
    final Map<Integer, Long> m = new HashMap<>(); // id -> checksum
    long bytes;
  }

  public static void main(String[] args) throws Exception {
    path = args[0];
    final int threads = args.length > 1 ? Integer.parseInt(args[1]) : 8, txs = args.length > 2 ? Integer.parseInt(args[2]) : 300;
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java "
        + System.getProperty("java.version") + " threads " + threads + " tx/thread " + txs);
    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    db = f.create();
    for (String t : new String[] { "One", "Two", "AsyncOne" }) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t + " BUCKETS " + (t.equals("Two") ? 2 : 1)).close();
      db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER").close();
      db.command("sql", "CREATE PROPERTY " + t + ".p BINARY").close();
    }
    sync("One", threads, txs);
    sync("Two", threads, txs);
    async("AsyncOne", threads * txs * 5);
    db.close();
    System.exit(0);
  }

  static void sync(String type, int threads, int txs) throws Exception {
    final List<Committed> per = new ArrayList<>();
    final AtomicInteger conflicts = new AtomicInteger(), errors = new AtomicInteger(), idGen = new AtomicInteger();
    final CountDownLatch go = new CountDownLatch(1);
    final List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      final Committed c = new Committed();
      per.add(c);
      final int tt = t;
      ts.add(new Thread(() -> {
        final Random r = new Random(1000 + tt);
        try { go.await(); } catch (InterruptedException e) { return; }
        for (int x = 0; x < txs; x++) {
          // one transaction's worth of records is generated once and retried as is
          final int n = 1 + r.nextInt(40);
          final int[] ids = new int[n];
          final byte[][] data = new byte[n][];
          for (int i = 0; i < n; i++) {
            ids[i] = idGen.getAndIncrement();
            data[i] = payload(r, ids[i]);
          }
          final boolean rollback = r.nextInt(10) == 0, delSome = r.nextInt(10) == 0;
          for (int attempt = 0; attempt < 50; attempt++) {
            try {
              db.begin();
              final List<RID> rids = new ArrayList<>();
              for (int i = 0; i < n; i++)
                rids.add(db.newDocument(type).set("id", ids[i], "p", data[i]).save().getIdentity());
              final Set<Integer> deleted = new HashSet<>();
              if (delSome)
                for (int i = 0; i < n; i += 3) {
                  db.deleteRecord(rids.get(i).asDocument());
                  deleted.add(i);
                }
              if (rollback) {
                db.rollback();
                break;
              }
              db.commit();
              for (int i = 0; i < n; i++)
                if (!deleted.contains(i)) {
                  c.m.put(ids[i], sum(data[i]));
                  c.bytes += data[i].length;
                }
              break;
            } catch (com.arcadedb.exception.ConcurrentModificationException e) {
              conflicts.incrementAndGet();
              try { if (db.isTransactionActive()) db.rollback(); } catch (Exception ignored) {}
            } catch (Exception e) {
              errors.incrementAndGet();
              if (errors.get() < 4)
                System.out.println("RESULT " + type + " thread error " + e);
              try { if (db.isTransactionActive()) db.rollback(); } catch (Exception ignored) {}
              break;
            }
          }
        }
      }));
    }
    final long t0 = System.nanoTime();
    ts.forEach(Thread::start);
    go.countDown();
    for (Thread t : ts) t.join();
    final long ms = (System.nanoTime() - t0) / 1_000_000;
    verify(type, per, "sync", conflicts.get(), errors.get(), ms);
  }

  static void verify(String type, List<Committed> per, String label, int conflicts, int errors, long ms) {
    for (int pass = 0; pass < 2; pass++) {
      if (pass == 1) {
        db.close();
        db = new DatabaseFactory(path).open();
      }
      final Map<Integer, Long> expect = new HashMap<>();
      long bytes = 0;
      for (Committed c : per) {
        expect.putAll(c.m);
        bytes += c.bytes;
      }
      int lost = 0, corrupt = 0, dup = 0, extra = 0, n = 0;
      final Set<Integer> seen = new HashSet<>();
      try (ResultSet rs = db.query("sql", "SELECT id, p FROM " + type)) {
        while (rs.hasNext()) {
          final Result r = rs.next();
          n++;
          final int id = ((Number) r.getProperty("id")).intValue();
          if (!seen.add(id))
            dup++;
          final Long want = expect.get(id);
          if (want == null) {
            extra++;
            continue;
          }
          final Object p = r.getProperty("p");
          if (!(p instanceof byte[] b) || sum(b) != want)
            corrupt++;
        }
      }
      for (Integer id : expect.keySet())
        if (!seen.contains(id))
          lost++;
      final long cnt = db.countType(type, true);
      long pages = 0;
      for (Bucket b : db.getSchema().getType(type).getBuckets(false))
        pages += ((LocalBucket) b).getTotalPages();
      System.out.println("RESULT " + type + " " + label + (pass == 0 ? " live" : " reopened") + ": committed " + expect.size() + " scanned " + n + " countType " + cnt
          + " lost " + lost + " corrupt " + corrupt + " duplicate " + dup + " extra " + extra + (pass == 0 ? " conflicts " + conflicts + " errors " + errors + " wall-ms " + ms : "")
          + " bytes " + bytes + " pages " + pages + " bytes-per-page " + (pages == 0 ? 0 : bytes / pages));
    }
  }

  static void async(String type, int total) throws Exception {
    final Committed c = new Committed();
    final AtomicInteger ok = new AtomicInteger(), err = new AtomicInteger();
    final Map<Integer, Long> sums = new ConcurrentHashMap<>();
    final com.arcadedb.database.async.DatabaseAsyncExecutor ax = db.async();
    ax.setCommitEvery(50);
    ax.setParallelLevel(4);
    ax.onError(e -> {
      if (err.incrementAndGet() < 4)
        System.out.println("RESULT " + type + " async error " + e);
    });
    final Random r = new Random(77);
    final long t0 = System.nanoTime();
    for (int i = 0; i < total; i++) {
      final byte[] data = payload(r, i);
      final int id = i;
      final MutableDocument d = db.newDocument(type).set("id", id, "p", data);
      sums.put(id, sum(data));
      ax.createRecord(d, rec -> ok.incrementAndGet());
    }
    ax.waitCompletion();
    final long ms = (System.nanoTime() - t0) / 1_000_000;
    final long errors = err.get();
    // records whose callback fired are committed; errors are reported, the rest must all be there
    final Set<Integer> have = new HashSet<>();
    int corrupt = 0, dup = 0;
    try (ResultSet rs = db.query("sql", "SELECT id, p FROM " + type)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        final int id = ((Number) row.getProperty("id")).intValue();
        if (!have.add(id))
          dup++;
        final Object p = row.getProperty("p");
        if (!(p instanceof byte[] b) || sum(b) != sums.get(id))
          corrupt++;
      }
    }
    long pages = 0;
    for (Bucket b : db.getSchema().getType(type).getBuckets(false))
      pages += ((LocalBucket) b).getTotalPages();
    System.out.println("RESULT " + type + " async: submitted " + total + " callbacks " + ok.get() + " present " + have.size() + " missing-vs-callbacks "
        + Math.max(0, ok.get() - have.size()) + " corrupt " + corrupt + " duplicate " + dup + " errors " + errors + " wall-ms " + ms + " pages " + pages);
  }
}
