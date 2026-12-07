// ExplicitBuildBlocksSearch: does LSMVectorIndex.buildVectorGraphNow() block every search on that index for the whole build while inserts continue?
// Engine API only (no Python, no SQL for the measured operations). Usage: ExplicitBuildBlocksSearch DBDIR [N=20000] [DIM=128]
// Phases (one JVM):
//   0  N random unit vectors in document type V (id LONG, vec ARRAY_OF_FLOATS), LSM_VECTOR COSINE index, one bucket, first build untimed.
//   1  baseline: 200 searches (k=10, efSearch=100) alone in their own thread, then 200 inserts alone.
//   2  explicit: thread A runs buildVectorGraphNow(); thread B searches in a loop and thread C inserts in a loop for the whole build.
//   3  automatic: the graph is settled, then enough inserts to pass effectiveMutationsThreshold; thread B searches (the search path starts the asynchronous
//      rebuild, as getStats().asyncRebuildInProgress shows), thread C inserts, a monitor thread polls asyncRebuildInProgress to find the window.
// Output lines (the runner extracts them with grep -aoE "(CHECK|OBS|RESULT) .*", engine log lines end without a newline):
//   RESULT engine VERSION BUILD java VERSION     OBS key=value ...     CHECK ok|FAIL name: detail     RESULT fails=N
// A FAIL describes what was observed (a stall); the run is complete when exactly one "RESULT fails=" line exists, whatever N is.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;

public class ExplicitBuildBlocksSearch {
  static final int K = 10, EF = 100, BASE_OPS = 200, NQ = 1000;
  // 2026-11-02: SEARCH=sql searches through SQL vectorNeighbors (the path of our Python probes, which saw the block on engine e353330c5c);
  // SEARCH=api (default) calls findNeighborsFromVector directly (the first run on main 195354fd74 saw no block)
  static final String SEARCH = System.getenv().getOrDefault("SEARCH", "api");
  static volatile Database DB;
  // 2026-11-02: SETTINGS=explicit reproduces the explicit arm of the agent-memory study (and our Python probes, which saw the block): index metadata
  // mutationsBeforeRebuild 1e9, database setting arcadedb.vectorIndex.maxDeltaScanRatio 0, and STALE (1000) inserts in the delta buffer before the build.
  static final String SETTINGS = System.getenv().getOrDefault("SETTINGS", "default");
  static final int STALE = Integer.parseInt(System.getenv().getOrDefault("STALE", "1000"));
  static final boolean SKIP_ASYNC = "1".equals(System.getenv("SKIP_ASYNC"));
  // 2026-11-02: NO_WRITES=1 runs phase 2 with no inserter. A write promotes graphState from LOADING back to MUTABLE (put(), ~11245),
  // which reopens ensureGraphAvailable()'s fast path; with no write the state stays LOADING for the whole explicit build.
  static final boolean NO_WRITES = "1".equals(System.getenv("NO_WRITES"));
  // 2026-11-02: REOPEN=1 closes the database after phase 0 (create, load, index, first build) and reopens it from disk, then one search loads the saved graph;
  // phases 1-3 run on the reopened database, as our Python probes do with their prebuilt database (they saw the block, the in-process run did not).
  static final boolean REOPEN = "1".equals(System.getenv().getOrDefault("REOPEN", "0"));
  static int fails = 0;
  static int dim = 128;
  static final AtomicLong NEXT_ID = new AtomicLong();
  static final AtomicLong INSERTED = new AtomicLong(); // rows this program committed after the initial load

  static void out(final String line) {
    System.out.print("\n" + line + "\n"); // a leading newline: engine log lines end without one
    System.out.flush();
  }

  static String f(final String fmt, final Object... args) {
    return String.format(Locale.ROOT, fmt, args);
  }

  static void obs(final String text) {
    out("OBS " + text);
  }

  static void check(final boolean ok, final String name, final String detail) {
    if (!ok)
      fails++;
    out("CHECK " + (ok ? "ok" : "FAIL") + " " + name + ": " + detail);
  }

  static float[] unit(final Random r) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += v[i] * v[i];
    }
    final float n = (float) Math.sqrt(s);
    for (int i = 0; i < dim; i++)
      v[i] /= n;
    return v;
  }

  // ------------------------------------------------------------------ workers
  interface Op {
    int run(long i) throws Exception; // rows returned (search) or 1 (insert)
  }

  /** A thread that repeats one operation and records start and end (System.nanoTime) of every successful one. Read it only after join(). */
  static final class Worker extends Thread {
    final String kind;
    final Op op;
    final int expectRows;
    final long maxOps;
    volatile boolean stop;
    long[] starts = new long[1 << 12], ends = new long[1 << 12];
    int n;
    long errors, shorts;
    String firstError;

    Worker(final String kind, final Op op, final int expectRows, final long maxOps) {
      super("w-" + kind);
      setDaemon(true);
      this.kind = kind;
      this.op = op;
      this.expectRows = expectRows;
      this.maxOps = maxOps;
    }

    @Override
    public void run() {
      for (long i = 0; !stop && i < maxOps; i++) {
        final long t0 = System.nanoTime();
        try {
          final int rows = op.run(i);
          final long t1 = System.nanoTime();
          if (n == starts.length) {
            starts = Arrays.copyOf(starts, n * 2);
            ends = Arrays.copyOf(ends, n * 2);
          }
          starts[n] = t0;
          ends[n] = t1;
          n++;
          if (rows < expectRows)
            shorts++;
        } catch (final Throwable e) {
          errors++;
          if (firstError == null)
            firstError = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
          if (errors > 20000)
            return; // a failing loop must not spin for ever
        }
      }
    }

    double[] latenciesMs(final long from, final long to) { // operations that ended in [from, to]
      final double[] a = new double[n];
      int m = 0;
      for (int i = 0; i < n; i++)
        if (ends[i] >= from && ends[i] <= to)
          a[m++] = (ends[i] - starts[i]) / 1e6;
      final double[] r = Arrays.copyOf(a, m);
      Arrays.sort(r);
      return r;
    }

    /** Longest operation that overlapped [from, to] at all (started before to, ended after from), in ns. */
    long longestOverlapNs(final long from, final long to) {
      long best = 0;
      for (int i = 0; i < n; i++)
        if (starts[i] < to && ends[i] > from)
          best = Math.max(best, ends[i] - starts[i]);
      return best;
    }

    int completedIn(final long from, final long to) {
      int c = 0;
      for (int i = 0; i < n; i++)
        if (ends[i] >= from && ends[i] <= to)
          c++;
      return c;
    }
  }

  static double pct(final double[] sorted, final double q) {
    if (sorted.length == 0)
      return Double.NaN;
    return sorted[Math.max(0, (int) Math.ceil(q * sorted.length) - 1)];
  }

  static String latLine(final String phase, final double[] s) {
    return f("phase=%s n=%d p50_ms=%.3f p99_ms=%.3f max_ms=%.3f", phase, s.length, pct(s, 0.50), pct(s, 0.99), s.length == 0 ? Double.NaN : s[s.length - 1]);
  }

  /** The stats of the window [ws, we] for one worker: prints OBS lines, returns {completed, longestOverlapNs}. */
  static long[] windowObs(final String phase, final Worker w, final long ws, final long we) {
    final int done = w.completedIn(ws, we);
    final long longest = w.longestOverlapNs(ws, we);
    final double[] lat = w.latenciesMs(ws, we);
    obs(f("%s window_s=%.3f completed_in_window=%d longest_overlapping_s=%.3f ops_total=%d errors=%d short_results=%d first_error=%s", phase, (we - ws) / 1e9, done,
        longest / 1e9, w.n, w.errors, w.shorts, w.firstError));
    obs(latLine(phase + "_completed_in_window", lat));
    return new long[] { done, longest };
  }

  // ------------------------------------------------------------------ index helpers
  static long stat(final LSMVectorIndex idx, final String key) {
    return idx.getStats().getOrDefault(key, -1L);
  }

  static void statsObs(final String label, final LSMVectorIndex idx) {
    final Map<String, Long> st = idx.getStats();
    final StringBuilder b = new StringBuilder("stats=" + label);
    for (final String k : new String[] { "graphState", "graphNodeCount", "totalVectors", "mutationsSinceRebuild", "asyncRebuildInProgress", "effectiveMutationsThreshold",
        "deltaVectorsCount", "deltaScanBudget", "rebuildSnapshotGeneration" })
      b.append(' ').append(k).append('=').append(st.getOrDefault(k, -1L));
    obs(b.toString());
  }

  static boolean waitIdle(final LSMVectorIndex idx, final long deadlineMs) throws InterruptedException {
    final long end = System.currentTimeMillis() + deadlineMs;
    int idle = 0;
    while (System.currentTimeMillis() < end) {
      idle = stat(idx, "asyncRebuildInProgress") == 0 ? idle + 1 : 0;
      if (idle >= 5)
        return true;
      Thread.sleep(200);
    }
    return false;
  }

  static Worker searcher(final LSMVectorIndex idx, final long seed, final long maxOps) {
    final Random r = new Random(seed);
    final float[][] q = new float[NQ][];
    for (int i = 0; i < NQ; i++)
      q[i] = unit(r);
    return new Worker("search", i -> "sql".equals(SEARCH) ? sqlSearch(q[(int) (i % NQ)]) : idx.findNeighborsFromVector(q[(int) (i % NQ)], K, EF).size(), K, maxOps);
  }

  static int sqlSearch(final float[] v) {
    int n = 0;
    try (ResultSet rs = DB.query("sql", "SELECT FROM (SELECT expand(vectorNeighbors('V[vec]', ?, " + K + ", { efSearch: " + EF + " })))", (Object) v)) {
      while (rs.hasNext()) {
        rs.next();
        n++;
      }
    }
    return n;
  }

  static Worker inserter(final Database db, final long seed, final long maxOps) {
    final Random r = new Random(seed);
    return new Worker("insert", i -> {
      final long id = NEXT_ID.getAndIncrement();
      final float[] v = unit(r);
      db.transaction(() -> {
        db.newDocument("V").set("id", id).set("vec", v).save();
      });
      INSERTED.incrementAndGet();
      return 1;
    }, 1, maxOps);
  }

  static void insertMany(final Database db, final int count, final long seed) {
    final Random r = new Random(seed);
    for (int b = 0; b < count; b += 200) {
      final int s = b;
      db.transaction(() -> {
        for (int i = s; i < Math.min(count, s + 200); i++)
          db.newDocument("V").set("id", NEXT_ID.getAndIncrement()).set("vec", unit(r)).save();
      });
    }
    INSERTED.addAndGet(count);
  }

  static void joinAll(final Thread... ts) throws InterruptedException {
    for (final Thread t : ts)
      t.join(120_000);
  }

  /** Polls asyncRebuildInProgress every 10 ms; records the first window in which it was 1. */
  static final class Monitor extends Thread {
    final LSMVectorIndex idx;
    volatile boolean stop;
    volatile long firstStartNs = -1, firstEndNs = -1;
    volatile long maxPollNs;
    volatile int windows;
    volatile long busyNs;

    Monitor(final LSMVectorIndex idx) {
      super("monitor");
      setDaemon(true);
      this.idx = idx;
    }

    @Override
    public void run() {
      boolean busy = false;
      long since = 0;
      while (!stop) {
        final long t0 = System.nanoTime();
        long v = 0;
        try {
          v = stat(idx, "asyncRebuildInProgress");
        } catch (final Throwable e) {
          // a failed poll counts as "not busy" and shows up in maxPollNs
        }
        final long t1 = System.nanoTime();
        maxPollNs = Math.max(maxPollNs, t1 - t0);
        if (v == 1 && !busy) {
          busy = true;
          since = t0;
          windows++;
          if (firstStartNs < 0)
            firstStartNs = t0;
        } else if (v != 1 && busy) {
          busy = false;
          busyNs += t1 - since;
          if (firstEndNs < 0)
            firstEndNs = t1;
        }
        try {
          Thread.sleep(10);
        } catch (final InterruptedException e) {
          return;
        }
      }
    }
  }

  // ------------------------------------------------------------------ main
  public static void main(final String[] a) {
    final String dir = a.length > 0 ? a[0] : null;
    if (dir == null) {
      System.err.println("usage: ExplicitBuildBlocksSearch DBDIR [N] [DIM]");
      System.exit(2);
    }
    final int n = a.length > 1 ? Integer.parseInt(a[1]) : 20000;
    dim = a.length > 2 ? Integer.parseInt(a[2]) : 128;
    out("RESULT engine " + Constants.getVersion() + " " + Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    obs(f("config n=%d dim=%d k=%d efSearch=%d cpus_seen=%d maxMemory_mib=%d", n, dim, K, EF, Runtime.getRuntime().availableProcessors(), Runtime.getRuntime().maxMemory() >> 20));
    try {
      run(dir, n);
    } catch (final Throwable t) {
      fails++;
      out("CHECK FAIL harness_exception: " + t);
      t.printStackTrace(System.out);
    }
    out("RESULT fails=" + fails);
    Runtime.getRuntime().halt(0);
  }

  static LSMVectorIndex bucketIndex(final Database db) {
    final IndexInternal[] subs = ((TypeIndex) db.getSchema().getIndexByName("V[vec]")).getIndexesOnBuckets();
    check(subs.length == 1, "one_bucket_index", "index V[vec] has " + subs.length + " bucket index(es)");
    return (LSMVectorIndex) subs[0];
  }

  /** Phase 0: type, data, index, first build (the old first part of run(), moved here unchanged). */
  static void setup(final Database db, final int n) throws Exception {
    DB = db;
    System.out.println("OBS search_path=" + SEARCH);
    // ---- phase 0: data, index, first build
    db.command("sql", "CREATE DOCUMENT TYPE V BUCKETS 1");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS");
    final Random load = new Random(7);
    for (int b = 0; b < n; b += 5000) {
      final int s = b;
      db.transaction(() -> {
        for (int i = s; i < Math.min(n, s + 5000); i++)
          db.newDocument("V").set("id", (long) i).set("vec", unit(load)).save();
      });
    }
    NEXT_ID.set(n);
    final boolean explicitArm = "explicit".equals(SETTINGS);
    db.command("sql", "CREATE INDEX ON V (vec) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\""
        + (explicitArm ? ", \"mutationsBeforeRebuild\": 1000000000" : "") + "}");
    if (explicitArm)
      db.command("sql", "ALTER DATABASE `arcadedb.vectorIndex.maxDeltaScanRatio` 0.0");
    obs("settings=" + SETTINGS + " stale=" + (explicitArm ? STALE : 0));
    final LSMVectorIndex idx = bucketIndex(db);
    final long b0 = System.nanoTime();
    idx.buildVectorGraphNow();
    obs(f("initial_build_s=%.3f", (System.nanoTime() - b0) / 1e9));
    statsObs("after_initial_build", idx);
  }

  static void run(final String dir, final int n) throws Exception {
    if (REOPEN) {
      try (DatabaseFactory factory = new DatabaseFactory(dir)) {
        if (factory.exists())
          factory.open().drop();
        try (Database db0 = factory.create()) {
          setup(db0, n);
        }
      }
      obs("reopen=1 database closed after phase 0, reopened from disk below");
    }
    try (DatabaseFactory factory = new DatabaseFactory(dir)) {
      if (!REOPEN && factory.exists())
        factory.open().drop();
      try (Database db = REOPEN ? factory.open() : factory.create()) {
        DB = db;
        if (!REOPEN)
          setup(db, n);
        final boolean explicitArm = "explicit".equals(SETTINGS);
        final LSMVectorIndex idx = bucketIndex(db);
        if (REOPEN) {
          if (explicitArm)
            db.command("sql", "ALTER DATABASE `arcadedb.vectorIndex.maxDeltaScanRatio` 0.0"); // the study sets it on the open database after the reopen
          statsObs("after_reopen_before_search", idx);
          final float[] q0 = unit(new Random(5));
          final long r0 = System.nanoTime();
          final int rows = "sql".equals(SEARCH) ? sqlSearch(q0) : idx.findNeighborsFromVector(q0, K, EF).size();
          obs(f("reopen first_search_ms=%.3f rows=%d", (System.nanoTime() - r0) / 1e6, rows));
          statsObs("after_reopen_first_search", idx);
          check(rows == K, "reopen_first_search_returned_k", "rows=" + rows);
        }

        // ---- phase 1: baseline, in worker threads like the loaded phases
        final Worker bs = searcher(idx, 11, BASE_OPS + 50); // 50 untimed-by-analysis warm-up searches are the first 50 ops
        bs.start();
        joinAll(bs);
        // the first 50 operations (by time) are warm-up: drop them
        final double[] timed = new double[Math.max(0, bs.n - 50)];
        for (int i = 50; i < bs.n; i++)
          timed[i - 50] = (bs.ends[i] - bs.starts[i]) / 1e6;
        Arrays.sort(timed);
        obs(latLine("baseline_search_alone", timed) + f(" errors=%d short_results=%d first_error=%s", bs.errors, bs.shorts, bs.firstError));
        check(bs.errors == 0 && bs.n >= 50 + BASE_OPS, "baseline_search_ran", "ops=" + bs.n + " errors=" + bs.errors + " first_error=" + bs.firstError);
        final double baseSearchP99 = pct(timed, 0.99);
        final Worker bi = inserter(db, 12, BASE_OPS);
        bi.start();
        joinAll(bi);
        final double[] bil = bi.latenciesMs(Long.MIN_VALUE, Long.MAX_VALUE);
        obs(latLine("baseline_insert_alone", bil) + f(" errors=%d first_error=%s", bi.errors, bi.firstError));
        check(bi.errors == 0 && bi.n == BASE_OPS, "baseline_insert_ran", "ops=" + bi.n + " errors=" + bi.errors + " first_error=" + bi.firstError);
        final double baseInsertP99 = pct(bil, 0.99);
        statsObs("before_explicit", idx);

        // ---- phase 2: explicit buildVectorGraphNow() with a searcher and an inserter running
        if (explicitArm) {
          insertMany(db, STALE, 31);   // the delta the explicit build will fold in, as in the study's explicit arm
          statsObs("stale_before_explicit_build", idx);
        }
        final Worker sB = searcher(idx, 21, Long.MAX_VALUE);
        final Worker iC = inserter(db, 22, Long.MAX_VALUE);
        final long[] aT = new long[2];
        final Throwable[] aErr = new Throwable[1];
        final Thread tA = new Thread(() -> {
          aT[0] = System.nanoTime();
          try {
            idx.buildVectorGraphNow();
          } catch (final Throwable e) {
            aErr[0] = e;
          }
          aT[1] = System.nanoTime();
        }, "builder");
        tA.setDaemon(true);
        sB.start();
        if (!NO_WRITES)
          iC.start();
        obs("no_writes=" + NO_WRITES);
        Thread.sleep(500); // both loops running before the build starts
        tA.start();
        // 2026-11-02: the stall is all-or-nothing and intermittent; 8 s into the build, dump where the worker and builder threads are
        tA.join(8_000);
        if (tA.isAlive())
          dumpStacks("mid_build_8s");
        tA.join(292_000);
        final boolean built = aT[1] != 0;
        sB.stop = true;
        iC.stop = true;
        joinAll(sB, iC);
        check(built && aErr[0] == null, "explicit_build_returned", built ? "build thread ended, exception=" + aErr[0] : "build thread still running after 300 s");
        if (built) {
          final long ws = aT[0], we = aT[1];
          final double buildS = (we - ws) / 1e9;
          obs(f("explicit build_graph_now_s=%.3f", buildS));
          statsObs("after_explicit_build", idx);
          check(buildS >= 2.0, "explicit_build_long_enough_to_observe", f("build took %.2f s (need at least 2 s; raise N or DIM)", buildS));
          final long[] sr = windowObs("explicit_search", sB, ws, we);
          final long[] ir = windowObs("explicit_insert", iC, ws, we);
          final double window = we - ws;
          check(sr[0] >= 20 && sr[1] < 0.5 * window, "search_progresses_during_explicit_build",
              f("%d searches completed during a %.1f s build, longest search %.2f s (baseline p99 %.2f ms)", sr[0], buildS, sr[1] / 1e9, baseSearchP99));
          if (!NO_WRITES)
          check(ir[0] >= 20 && ir[1] < 0.5 * window, "insert_progresses_during_explicit_build",
              f("%d inserts completed during a %.1f s build, longest insert %.2f s (baseline p99 %.2f ms)", ir[0], buildS, ir[1] / 1e9, baseInsertP99));
          check(sB.errors == 0 && iC.errors == 0, "no_exception_during_explicit_build",
              f("search errors=%d (%s) insert errors=%d (%s)", sB.errors, sB.firstError, iC.errors, iC.firstError));
        }

        if (!SKIP_ASYNC) {   // 2026-11-02: SKIP_ASYNC=1 skips the settle build and phase 3 (the bisect needs only phase 2)
        // ---- settle: a build with nothing running, so the third phase starts with no pending mutation and no rebuild in flight
        check(waitIdle(idx, 180_000), "idle_before_async_phase", "asyncRebuildInProgress=" + stat(idx, "asyncRebuildInProgress"));
        final long s0 = System.nanoTime();
        idx.buildVectorGraphNow();
        obs(f("settle_build_s=%.3f", (System.nanoTime() - s0) / 1e9));
        statsObs("after_settle_build", idx);

        // ---- phase 3: the automatic asynchronous rebuild
        final long thr = stat(idx, "effectiveMutationsThreshold");
        final int fill = (int) Math.min(200_000, thr + 100);
        obs(f("async effective_mutations_threshold=%d fill_inserts=%d", thr, fill));
        insertMany(db, fill, 31);
        statsObs("after_fill_before_trigger", idx);
        check(stat(idx, "asyncRebuildInProgress") == 0, "no_rebuild_before_trigger", "asyncRebuildInProgress=" + stat(idx, "asyncRebuildInProgress"));
        final long rebuildsBefore = stat(idx, "rebuildSnapshotGeneration");
        final Monitor mon = new Monitor(idx);
        final Worker sB2 = searcher(idx, 41, Long.MAX_VALUE);
        final Worker iC2 = inserter(db, 42, Long.MAX_VALUE);
        mon.start();
        sB2.start(); // its first search is what starts the rebuild
        iC2.start();
        final long launch = System.nanoTime();
        while (mon.firstEndNs < 0 && System.nanoTime() - launch < 300_000_000_000L) {
          Thread.sleep(50);
          if (mon.firstStartNs < 0 && System.nanoTime() - launch > 30_000_000_000L)
            break;
        }
        sB2.stop = true;
        iC2.stop = true;
        joinAll(sB2, iC2);
        final boolean started = mon.firstStartNs >= 0, ended = mon.firstEndNs >= 0;
        check(started, "async_rebuild_started_by_search", started ? f("asyncRebuildInProgress=1 seen %.3f s after the threads started", (mon.firstStartNs - launch) / 1e9)
            : "asyncRebuildInProgress never became 1 within 30 s of the first search");
        if (started && ended) {
          final long ws = mon.firstStartNs, we = mon.firstEndNs;
          final double rebuildS = (we - ws) / 1e9;
          obs(f("async first_window_s=%.3f monitor_max_poll_ms=%.3f", rebuildS, mon.maxPollNs / 1e6));
          check(rebuildS >= 2.0, "async_rebuild_long_enough_to_observe", f("the rebuild window was %.2f s (need at least 2 s; raise N or DIM)", rebuildS));
          final long[] sr = windowObs("async_search", sB2, ws, we);
          final long[] ir = windowObs("async_insert", iC2, ws, we);
          final double window = we - ws;
          check(sr[0] >= 20 && sr[1] < 0.5 * window, "search_progresses_during_async_rebuild",
              f("%d searches completed during a %.1f s rebuild, longest search %.2f s (baseline p99 %.2f ms)", sr[0], rebuildS, sr[1] / 1e9, baseSearchP99));
          check(ir[0] >= 20 && ir[1] < 0.5 * window, "insert_progresses_during_async_rebuild",
              f("%d inserts completed during a %.1f s rebuild, longest insert %.2f s (baseline p99 %.2f ms)", ir[0], rebuildS, ir[1] / 1e9, baseInsertP99));
          check(sB2.errors == 0 && iC2.errors == 0, "no_exception_during_async_rebuild",
              f("search errors=%d (%s) insert errors=%d (%s)", sB2.errors, sB2.firstError, iC2.errors, iC2.firstError));
        } else if (started) {
          check(false, "async_rebuild_ended", "asyncRebuildInProgress still 1 after 300 s");
        }
        // an asynchronous rebuild can chain into another one (mutations that arrived during it): wait for the index to go idle before the final checks
        final boolean idle = waitIdle(idx, 300_000);
        mon.stop = true;
        check(idle, "idle_after_async_phase", f("asyncRebuildInProgress=%d windows_seen=%d busy_s=%.3f rebuildSnapshotGeneration %d -> %d", stat(idx, "asyncRebuildInProgress"), mon.windows,
            mon.busyNs / 1e9, rebuildsBefore, stat(idx, "rebuildSnapshotGeneration")));
        statsObs("end", idx);
        } else
          obs("skip_async=1 (settle build and phase 3 not run)");

        // ---- the rows: every committed insert is there
        final long expected = n + INSERTED.get();
        final long count = db.countType("V", false);
        check(count == expected, "row_count_matches", "countType=" + count + " expected=" + expected + " (n " + n + " + inserted " + INSERTED.get() + ")");
      }
    }
  }
  static void dumpStacks(final String label) {
    final java.lang.management.ThreadMXBean mx = java.lang.management.ManagementFactory.getThreadMXBean();
    for (final Thread t : Thread.getAllStackTraces().keySet()) {
      final String nm = t.getName();
      if (!(nm.equals("builder") || nm.startsWith("w-")))
        continue;
      final java.lang.management.ThreadInfo ti = mx.getThreadInfo(new long[] { t.getId() }, true, true)[0];
      if (ti == null)
        continue;
      System.out.println("\nOBS stack " + label + " thread=" + nm + " state=" + ti.getThreadState() + " lock=" + ti.getLockName() + " owner=" + ti.getLockOwnerName());
      final StackTraceElement[] st = ti.getStackTrace();
      for (int i = 0; i < Math.min(30, st.length); i++)
        System.out.println("OBS stack " + label + " thread=" + nm + " frame=" + i + " " + st[i]);
    }
  }
}
