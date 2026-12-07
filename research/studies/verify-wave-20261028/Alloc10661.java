// Verification of ArcadeData/arcadedb#10661 (fixed by #10815): what a pending insert allocates and keeps alive until commit.
// Documents {id, grp, cat, val, txt} through newDocument(...).set(...).save(), one UNIQUE index on id (the issue's shape), ONE client thread, one large transaction per repetition of PENDING inserts, after BASE committed documents
// (10,000 per transaction) and a warm-up. Per repetition:
//   alloc_insert_B_per_record  bytes allocated by the client thread over the insert loop / PENDING  (com.sun.management.ThreadMXBean.getCurrentThreadAllocatedBytes)
//   alloc_all_B_per_record     the same for ALL threads (getTotalThreadAllocatedBytes)
//   alloc_commit_B_per_record  client thread bytes of commit() / PENDING
//   retained_B_per_record      live heap after 3 x System.gc() with the PENDING inserts still pending, minus the live heap after 3 x System.gc() at the begin() of the same transaction, / PENDING
//                              (includes the documents' own 64 KB bucket and index pages in the transaction; same on both sides of an A/B)
// Correctness: after commit the type holds BASE + all committed records; a sample of ids is found through the unique index; a UNIQUE violation is still refused; a disjoint-slot page merge (two threads inserting into the same
// single-bucket page, the later committer rebased) keeps both records. Untimed. Usage: java Alloc10661 DBDIR BASE PENDING REPS
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.PageManager;
import com.arcadedb.query.sql.executor.ResultSet;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;

public class Alloc10661 {
  static int fails = 0;
  static final ThreadMXBean TM = (ThreadMXBean) ManagementFactory.getThreadMXBean();

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static long live() {
    for (int i = 0; i < 3; i++) {
      System.gc();
      try { Thread.sleep(50); } catch (InterruptedException e) { }
    }
    final Runtime r = Runtime.getRuntime();
    return r.totalMemory() - r.freeMemory();
  }

  static void insert(Database db, int from, int to) {
    for (int i = from; i < to; i++)
      db.newDocument("D").set("id", i).set("grp", i % 1000).set("cat", "cat" + (i % 50)).set("val", i * 0.5).set("txt", "text-" + i + "-xxxxxxxxxxxxxxxxxxxxxxxx").save();
  }

  static void load(Database db, int first, int docs, int perTx) {
    for (int from = first; from < first + docs; from += perTx) {
      final int f = from, to = Math.min(from + perTx, first + docs);
      db.transaction(() -> insert(db, f, to));
    }
  }

  static double median(double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }

  static String stat(String name, double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return String.format("RESULT %s median=%.1f min=%.1f max=%.1f spread=%.1f reps=%d", name, median(v), s[0], s[s.length - 1], s[s.length - 1] - s[0], v.length);
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int base = Integer.parseInt(a[1]), pending = Integer.parseInt(a[2]), reps = Integer.parseInt(a[3]);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE D");
      db.command("sql", "CREATE PROPERTY D.id INTEGER");
      db.command("sql", "CREATE PROPERTY D.grp INTEGER");
      db.command("sql", "CREATE PROPERTY D.cat STRING");
      db.command("sql", "CREATE PROPERTY D.val DOUBLE");
      db.command("sql", "CREATE PROPERTY D.txt STRING");
      db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
      load(db, -50_000, 50_000, 10_000);   // warm-up (ids < 0)
      load(db, 0, base, 10_000);
      long next = base;
      final int warmReps = 2;   // discarded: the first transactions after the load still build sub-indexes and grow the page cache, which moves the heap baseline
      final PageManager pm0 = ((com.arcadedb.database.DatabaseInternal) db).getPageManager();
      final double[] ai = new double[reps], aa = new double[reps], ac = new double[reps], rt = new double[reps];
      for (int r = -warmReps; r < reps; r++) {
        final int from = (int) next, to = from + pending;
        pm0.waitAllPagesOfDatabaseAreFlushed(db);   // the previous commit's pages are on disk before the baseline is taken
        db.begin();
        final long h0 = live();
        final long t0 = TM.getCurrentThreadAllocatedBytes(), all0 = TM.getTotalThreadAllocatedBytes();
        insert(db, from, to);
        final long t1 = TM.getCurrentThreadAllocatedBytes(), all1 = TM.getTotalThreadAllocatedBytes();
        final long h1 = live();
        db.commit();
        final long t2 = TM.getCurrentThreadAllocatedBytes();
        final double bi = (t1 - t0) / (double) pending, ba = (all1 - all0) / (double) pending, bc = (t2 - t1) / (double) pending, br = (h1 - h0) / (double) pending;
        System.out.printf("%nRESULT rep=%s alloc_insert_B_per_record=%.1f alloc_all_B_per_record=%.1f alloc_commit_B_per_record=%.1f retained_B_per_record=%.1f%n", r < 0 ? "warm" + (r + warmReps + 1) : String.valueOf(r + 1), bi, ba, bc, br);
        if (r >= 0) { ai[r] = bi; aa[r] = ba; ac[r] = bc; rt[r] = br; }
        next = to;
      }
      System.out.println(stat("alloc_insert_B_per_record", ai));
      System.out.println(stat("alloc_all_B_per_record", aa));
      System.out.println(stat("alloc_commit_B_per_record", ac));
      System.out.println(stat("retained_B_per_record", rt));
      System.out.printf("RESULT base=%d pending=%d reps=%d java=%s engine=%s %s%n", base, pending, reps, System.getProperty("java.version"), com.arcadedb.Constants.getRawVersion(), com.arcadedb.Constants.getBuildNumber());

      // correctness
      final long expected = 50_000L + base + (long) (reps + warmReps) * pending;
      check("type holds every committed record", db.countType("D", false) == expected, db.countType("D", false) + " of " + expected);
      int miss = 0;
      for (long id = 0; id < next; id += Math.max(1, next / 500)) {
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM D WHERE id = ?", (int) id)) {
          if (((Number) rs.next().getProperty("c")).longValue() != 1) miss++;
        }
      }
      check("500 sampled ids are each found once through the unique index", miss == 0, miss + " wrong");
      boolean refused = false;
      try {
        db.transaction(() -> insert(db, 7, 8));
      } catch (final Exception e) {
        refused = true;
      }
      check("a duplicate id is still refused by the UNIQUE index", refused, refused);

      // disjoint-slot merge: two threads insert into the single page of a one-bucket type; the later committer is rebased onto the newer page and both records must survive
      db.command("sql", "CREATE DOCUMENT TYPE M BUCKETS 1");
      final PageManager pm = ((com.arcadedb.database.DatabaseInternal) db).getPageManager();
      final long merges0 = pm.getStats().txPageSlotMerges;
      int aOk = 0, bOk = 0, failed = 0;
      final int rounds = 50;
      for (int i = 0; i < rounds; i++) {
        final int id = i;
        final AtomicReference<Throwable> err = new AtomicReference<>();
        db.begin();
        db.newDocument("M").set("k", "a" + id).save();
        final Thread other = new Thread(() -> {
          try {
            db.begin();
            db.newDocument("M").set("k", "b" + id).save();
            db.commit();
          } catch (final Throwable t) {
            err.set(t);
          }
        });
        other.start();
        other.join();
        if (err.get() == null) bOk++;
        try {
          db.commit();
          aOk++;
        } catch (final Exception e) {
          failed++;
          if (db.isTransactionActive()) db.rollback();
        }
      }
      final long both = db.countType("M", false);
      final long merges = pm.getStats().txPageSlotMerges - merges0;
      System.out.println("RESULT merge_rounds=" + rounds + " later_commit_ok=" + aOk + " other_commit_ok=" + bOk + " later_commit_refused=" + failed + " records_in_M=" + both + " txPageSlotMerges=" + merges);
      check("the records in M are exactly the committed ones (" + aOk + " + " + bOk + ")", both == aOk + bOk, both);
      check("the later committer was rebased, not refused, in every round (later_commit_refused = 0)", failed == 0, failed);
      check("the disjoint-slot merge ran (txPageSlotMerges > 0)", merges > 0, merges);
      db.close();
    }
    System.out.println("RESULT fails=" + fails);
    System.exit(fails == 0 ? 0 : 1);
  }
}
