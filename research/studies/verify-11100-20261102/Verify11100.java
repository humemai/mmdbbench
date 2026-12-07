// Verification of ArcadeData/arcadedb#11099 (a full LSM_VECTOR rebuild loses the deletes and inserts committed while it reads the pages), fixed by lvca's PR #11100 (head 46454bba32, base bc35db341d), written 2026-11-02.
// NOT the PR's unit test (that one commits 25 deletes + 9 inserts from a hook between page read and publish). This is an end-to-end agent-memory-style churn with real concurrency:
//   one writer thread commits small transactions (2 inserts, 1 delete of an older churn-inserted record, 1 delete of a random preloaded record) and one search per turn, flat out,
//   while full rebuilds run on the same index: trigger=manual: a rebuilder thread calls buildVectorGraphNow() back to back (the async threshold is set so high it never fires on its own);
//   trigger=async: mutationsBeforeRebuild=500, so the searches fire the engine's own background rebuilds (what an application sees).
// Index: 64-d COSINE LSM_VECTOR on type Doc (1 bucket), N0 vectors preloaded (default 20000) and one full rebuild timed 3 times before the churn.
// Claim of the fix: after a rebuild, (a) a vector deleted while the rebuild read the pages is not live again (search must not return its record), (b) a vector inserted meanwhile keeps its location (so deleting its record later writes a tombstone).
// Checks per repetition (IDs are what make_comment.py groups on):
//   C1m  mid-churn, right after each rebuild: every record deleted since the START of the previous rebuild is searched with its own vector (exact vector, distance 0); none of the K=10 hits may be a deleted record
//   C2m  mid-churn, same windows: every inserted record still live is found in the top-10 of a search with its own vector
//   C1   at idle (async rebuilds finished, writers stopped), the same as C1m over ALL deleted records
//   C2   at idle, the same as C2m over ALL live churn-inserted records
//   C4   at idle: getStats().activeVectors == expected live count (N0 + inserted - deleted)
//   C4b  at idle: index.countEntries() == expected live count
//   C3   delete every remaining churn-inserted record, one full rebuild, then no churn-inserted vector may return a hit that is a deleted record (the lost-tombstone path: an insert that lost its location writes no tombstone on delete and the rebuild reads it back from the pages)
//   C5   after the C3 rebuild: activeVectors and countEntries == N0 - preloaded records deleted
// Usage: Verify11100 DBDIR MODE [N0 CHURN_SEC REPS_MANUAL REPS_ASYNC]   (MODE = parent | head, only printed). Output lines: "CHECK ok|FAIL [ID] rep=R trigger=T text: detail", "NOTE [ID] rep=R trigger=T ...", "RESULT fails=N ...".
// Time: one repetition is about 25 s of setup + CHURN_SEC + probes; the defaults (5 manual + 3 async) take about 10 minutes per JDK. A watchdog (VERIFY_DEADLINE_SEC, default 1500) halts the JVM without a RESULT line.
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.schema.Type;
import com.arcadedb.utility.Pair;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;

public class Verify11100 {
  static final int DIM = 64;
  static final int K = 10;
  static final int INS_PER_TURN = 2;
  static final int LAG = 30;                 // a churn-inserted record is deleted once this many newer ones are queued behind it
  static final int MAXPROBE = 30000;         // probes per check; above it a deterministic stride is used (not reached with the defaults)
  static final int MID_PROBE_CAP = 3000;     // probes per rebuild window
  static int N0 = 20000, CHURN_SEC = 20, REPS_MANUAL = 5, REPS_ASYNC = 3;
  static int fails = 0;
  static String mode;

  static String first(String m) { return String.valueOf(m).split("\n")[0]; }

  static Throwable root(Throwable t) {
    while (t.getCause() != null && t.getCause() != t) t = t.getCause();
    return t;
  }

  static String err(Throwable e) {
    final Throwable r = root(e);
    return r.getClass().getSimpleName() + ": " + first(r.getMessage()) + (r == e ? "" : " [top " + e.getClass().getSimpleName() + "]");
  }

  static synchronized void check(String id, Rep r, String what, boolean ok, String detail) {
    if (!ok) fails++;
    System.out.println("CHECK " + (ok ? "ok  " : "FAIL") + " [" + id + "] rep=" + r.rep + " trigger=" + r.trigger + " " + what + ": " + detail);
    System.out.flush();
  }

  static synchronized void note(String id, Rep r, String text) {
    System.out.println("NOTE [" + id + "] rep=" + r.rep + " trigger=" + r.trigger + " " + text);
    System.out.flush();
  }

  static long g(Map<String, Long> st, String key) {
    final Long v = st.get(key);
    return v == null ? -1L : v;
  }

  static float[] vec(Random r) {
    final float[] v = new float[DIM];
    for (int d = 0; d < DIM; d++) v[d] = (float) r.nextGaussian();
    return v;
  }

  static int stride(int n) { return Math.max(1, (n + MAXPROBE - 1) / MAXPROBE); }

  static void deleteRecursively(String dir) throws IOException {
    final Path p = Paths.get(dir);
    if (!Files.exists(p)) return;
    try (java.util.stream.Stream<Path> s = Files.walk(p)) {
      final List<Path> all = new ArrayList<>();
      s.forEach(all::add);
      Collections.reverse(all);
      for (final Path x : all) Files.deleteIfExists(x);
    }
  }

  static final class Rep {
    final int rep;
    final String trigger;
    final String dir;
    final long seed;
    DatabaseFactory factory;
    Database db;
    LSMVectorIndex idx;
    final List<RID> baseRid = new ArrayList<>();
    final List<float[]> baseVec = new ArrayList<>();
    final Object logLock = new Object();
    final List<Object[]> delLog = new ArrayList<>();      // {RID, float[]}; the index in the list is the delete sequence number
    final List<Object[]> insLog = new ArrayList<>();
    final ConcurrentHashMap<RID, Integer> deleteSeq = new ConcurrentHashMap<>();   // RIDs deleted NOW: a churn insert that reuses a freed slot removes its RID (ArcadeDB reuses record positions)
    final ConcurrentHashMap<RID, Integer> latestIns = new ConcurrentHashMap<>();   // RID -> index of its latest insLog entry; an older entry of a reused RID describes a record that no longer exists
    final Set<RID> endDeleted = ConcurrentHashMap.newKeySet();   // churn-inserted records deleted by the C3 step
    final AtomicInteger baseDeleted = new AtomicInteger();
    volatile boolean stopChurn, stopRebuild, stopPoll, ownRebuild, asyncFlag;
    final AtomicLong turns = new AtomicLong(), ops = new AtomicLong(), opsDuringOwn = new AtomicLong(), opsDuringAsync = new AtomicLong(), opsDuringAny = new AtomicLong();
    final AtomicLong queries = new AtomicLong(), writeErrors = new AtomicLong(), probeErrors = new AtomicLong();
    final AtomicInteger ownRebuilds = new AtomicInteger(), refused = new AtomicInteger(), asyncRebuilds = new AtomicInteger();
    final List<Double> rebuildMs = Collections.synchronizedList(new ArrayList<>());
    final Set<RID> ghostMid = ConcurrentHashMap.newKeySet();
    final Set<RID> selfGhostMid = ConcurrentHashMap.newKeySet();
    final Set<RID> missMid = ConcurrentHashMap.newKeySet();
    final AtomicLong probedDelMid = new AtomicLong(), probedInsMid = new AtomicLong(), notTop1Mid = new AtomicLong(), windows = new AtomicLong();
    final List<String> errors = Collections.synchronizedList(new ArrayList<>());
    int prevStartDel = 0, prevStartIns = 0;     // owned by the one thread that probes windows
    boolean probeOnAsync;

    Rep(int rep, String trigger, String dir) {
      this.rep = rep;
      this.trigger = trigger;
      this.dir = dir;
      this.seed = 1109900L + rep * 7L + (trigger.equals("async") ? 100L : 0L);
    }

    void addErr(String s) {
      if (errors.size() < 5) errors.add(s);
    }

    int delSize() { synchronized (logLock) { return delLog.size(); } }

    int insSize() { synchronized (logLock) { return insLog.size(); } }

    List<RID> hits(final float[] q) {
      final List<RID> out = new ArrayList<>(K);
      db.transaction(() -> {
        for (final Pair<RID, Float> p : idx.findNeighborsFromVector(q, K)) out.add(p.getFirst());
      });
      return out;
    }

    /** One full rebuild on the caller's thread, retried while the index is busy (a background rebuild owns it). Returns ms or -1. */
    double rebuildSync() {
      for (int i = 0; i < 40; i++) {
        final long t0 = System.nanoTime();
        try {
          idx.buildVectorGraphNow();
          return (System.nanoTime() - t0) / 1e6;
        } catch (final Throwable t) {
          addErr("rebuildSync: " + err(t));
          LockSupport.parkNanos(250_000_000L);
        }
      }
      return -1;
    }

    void setup() throws Exception {
      deleteRecursively(dir);
      factory = new DatabaseFactory(dir);
      db = factory.create();
      final int m = trigger.equals("manual") ? 100000000 : 500;
      db.transaction(() -> {
        db.getSchema().createDocumentType("Doc", 1).createProperty("vector", Type.ARRAY_OF_FLOATS);
        db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": " + DIM
            + ", \"similarity\": \"COSINE\", \"mutationsBeforeRebuild\": " + m + " }");
      });
      final Random r = new Random(seed);
      final long t0 = System.nanoTime();
      for (int from = 0; from < N0; from += 2000) {
        final int to = Math.min(N0, from + 2000);
        final List<MutableDocument> docs = new ArrayList<>();
        db.begin();
        for (int i = from; i < to; i++) {
          final float[] v = vec(r);
          baseVec.add(v);
          docs.add(db.newDocument("Doc").set("vector", v).save());
        }
        db.commit();
        for (final MutableDocument d : docs) baseRid.add(d.getIdentity());
      }
      final double ingestMs = (System.nanoTime() - t0) / 1e6;
      idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getType("Doc").getPolymorphicIndexByProperties("vector")).getIndexesOnBuckets()[0];
      final List<String> ms = new ArrayList<>();
      for (int i = 0; i < 3; i++) ms.add(String.format("%.0f", rebuildSync()));
      note("S", this, "preload n0=" + N0 + " dim=" + DIM + " ingest_ms=" + String.format("%.0f", ingestMs) + " full_rebuild_ms_x3=" + ms + " mutationsBeforeRebuild=" + m
          + " stats=" + pick(idx.getStats()));
    }

    static String pick(Map<String, Long> st) {
      return "{activeVectors=" + g(st, "activeVectors") + " totalVectors=" + g(st, "totalVectors") + " deletedVectors=" + g(st, "deletedVectors") + " mutationsThreshold=" + g(st, "mutationsThreshold")
          + " effectiveMutationsThreshold=" + g(st, "effectiveMutationsThreshold") + " asyncRebuildInProgress=" + g(st, "asyncRebuildInProgress") + "}";
    }

    // ---- the writer: agent-memory churn, small transactions, flat out
    void churn() {
      final Random r = new Random(seed ^ 0x9E3779B97F4A7C15L);
      final ArrayDeque<Object[]> recent = new ArrayDeque<>();
      final List<Integer> liveBase = new ArrayList<>(N0);
      for (int i = 0; i < N0; i++) liveBase.add(i);
      while (!stopChurn) {
        final Object[] victim = recent.size() > LAG ? recent.peekFirst() : null;
        final int bi = liveBase.isEmpty() ? -1 : r.nextInt(liveBase.size());
        final int baseIdx = bi >= 0 ? liveBase.get(bi) : -1;
        final List<float[]> newVecs = new ArrayList<>();
        final List<MutableDocument> newDocs = new ArrayList<>();
        final boolean preOwn = ownRebuild, preAsync = asyncFlag;
        boolean committed = false;
        try {
          db.begin();
          if (victim != null) db.lookupByRID((RID) victim[0], false).asDocument().delete();
          if (baseIdx >= 0) db.lookupByRID(baseRid.get(baseIdx), false).asDocument().delete();
          for (int i = 0; i < INS_PER_TURN; i++) {
            final float[] v = vec(r);
            newVecs.add(v);
            newDocs.add(db.newDocument("Doc").set("vector", v).save());
          }
          db.commit();
          committed = true;
        } catch (final Throwable t) {
          writeErrors.incrementAndGet();
          addErr("churn tx: " + err(t));
          try { if (db.isTransactionActive()) db.rollback(); } catch (final Throwable ignored) { /* the next turn starts clean */ }
        }
        if (!committed) {
          LockSupport.parkNanos(1_000_000L);
          continue;
        }
        final boolean postOwn = ownRebuild, postAsync = asyncFlag;
        final long n = (victim != null ? 1 : 0) + (baseIdx >= 0 ? 1 : 0) + INS_PER_TURN;
        turns.incrementAndGet();
        ops.addAndGet(n);
        if (preOwn && postOwn) opsDuringOwn.addAndGet(n);
        if (preAsync && postAsync) opsDuringAsync.addAndGet(n);
        if ((preOwn || preAsync) && (postOwn || postAsync)) opsDuringAny.addAndGet(n);
        synchronized (logLock) {
          if (victim != null) {
            deleteSeq.put((RID) victim[0], delLog.size());
            delLog.add(victim);
          }
          if (baseIdx >= 0) {
            final RID rid = baseRid.get(baseIdx);
            deleteSeq.put(rid, delLog.size());
            delLog.add(new Object[] { rid, baseVec.get(baseIdx) });
            baseDeleted.incrementAndGet();
          }
          for (int i = 0; i < INS_PER_TURN; i++) {
            final Object[] e = new Object[] { newDocs.get(i).getIdentity(), newVecs.get(i) };
            deleteSeq.remove((RID) e[0]);              // 2026-11-02: a reused RID is live again (the first run counted every reused slot as a ghost)
            latestIns.put((RID) e[0], insLog.size());
            insLog.add(e);
            recent.addLast(e);
          }
        }
        if (victim != null) recent.pollFirst();
        if (bi >= 0) {
          liveBase.set(bi, liveBase.get(liveBase.size() - 1));
          liveBase.remove(liveBase.size() - 1);
        }
        try {                                  // one query per turn, as an agent does; it is also what fires the engine's own rebuild trigger
          hits(newVecs.get(0));
          queries.incrementAndGet();
        } catch (final Throwable t) {
          probeErrors.incrementAndGet();
          addErr("churn query: " + err(t));
        }
        LockSupport.parkNanos(300_000L);
      }
    }

    // ---- after a rebuild: probe what was written around it, before the next rebuild can heal a loss
    void probeDeletes(int from, int to, int mark) {
      final int step = Math.max(1, (to - from + MID_PROBE_CAP - 1) / MID_PROBE_CAP);
      for (int i = from; i < to; i += step) {
        final Object[] e;
        synchronized (logLock) { e = delLog.get(i); }
        try {
          final List<RID> h = hits((float[]) e[1]);
          probedDelMid.incrementAndGet();
          for (final RID x : h) {
            final Integer s = deleteSeq.get(x);
            if (s != null && s < mark) {
              ghostMid.add(x);
              if (x.equals(e[0])) selfGhostMid.add(x);
            }
          }
        } catch (final Throwable t) {
          probeErrors.incrementAndGet();
          addErr("probeDeletes: " + err(t));
        }
      }
    }

    void probeInserts(int from, int to) {
      final int step = Math.max(1, (to - from + MID_PROBE_CAP - 1) / MID_PROBE_CAP);
      for (int i = from; i < to; i += step) {
        final Object[] e;
        synchronized (logLock) { e = insLog.get(i); }
        final RID rid = (RID) e[0];
        if (deleteSeq.containsKey(rid) || !Integer.valueOf(i).equals(latestIns.get(rid))) continue;
        try {
          final List<RID> h = hits((float[]) e[1]);
          probedInsMid.incrementAndGet();
          final int rank = h.indexOf(rid);
          if (rank < 0) {
            if (!deleteSeq.containsKey(rid) && db.existsRecord(rid)) missMid.add(rid);
          } else if (rank > 0)
            notTop1Mid.incrementAndGet();
        } catch (final Throwable t) {
          probeErrors.incrementAndGet();
          addErr("probeInserts: " + err(t));
        }
      }
    }

    /** Called when a rebuild that started with the given log sizes has finished. Deletes since the previous rebuild's start are probed: a lost delete of this rebuild, or a resurrected lost-insert delete. */
    void windowDone(int curStartDel, int curStartIns) {
      final int markDel = delSize(), markIns = insSize();
      probeDeletes(prevStartDel, markDel, markDel);
      probeInserts(prevStartIns, markIns);
      prevStartDel = curStartDel;
      prevStartIns = curStartIns;
      windows.incrementAndGet();
    }

    void rebuilder() {
      while (true) {
        final int startDel = delSize(), startIns = insSize();
        final long t0 = System.nanoTime();
        boolean ok = false;
        ownRebuild = true;
        try {
          idx.buildVectorGraphNow();
          ok = true;
        } catch (final Throwable t) {
          refused.incrementAndGet();
          addErr("rebuilder: " + err(t));
        } finally {
          ownRebuild = false;
        }
        if (ok) {
          ownRebuilds.incrementAndGet();
          rebuildMs.add((System.nanoTime() - t0) / 1e6);
          windowDone(startDel, startIns);
        } else
          LockSupport.parkNanos(5_000_000L);
        if (stopRebuild) break;
      }
    }

    void poller() {
      boolean prev = false;
      int startDel = 0, startIns = 0;
      while (!stopPoll) {
        try {
          final boolean a = g(idx.getStats(), "asyncRebuildInProgress") == 1L;
          asyncFlag = a;
          if (a && !prev) {
            asyncRebuilds.incrementAndGet();
            startDel = delSize();
            startIns = insSize();
          }
          if (!a && prev && probeOnAsync) windowDone(startDel, startIns);
          prev = a;
        } catch (final Throwable t) {
          addErr("poller: " + err(t));
        }
        LockSupport.parkNanos(25_000_000L);
      }
      asyncFlag = false;
    }

    boolean waitIdle(int sec) {
      int quiet = 0;
      final long end = System.nanoTime() + sec * 1_000_000_000L;
      while (System.nanoTime() < end) {
        if (g(idx.getStats(), "asyncRebuildInProgress") == 0L) quiet++;
        else quiet = 0;
        if (quiet >= 5) return true;
        LockSupport.parkNanos(100_000_000L);
      }
      return false;
    }

    // ---- everything after the churn, in one thread
    void finalChecks() {
      final int D = delSize(), I = insSize();
      final long expected = (long) N0 + I - D;

      // C1: every deleted record, searched with its own vector
      final Set<RID> ghosts = new HashSet<>(), selfBack = new HashSet<>();
      int probed = 0, ghostProbes = 0;
      for (int i = 0; i < D; i += stride(D)) {
        final Object[] e = delLog.get(i);
        final List<RID> h = hits((float[]) e[1]);
        probed++;
        boolean gp = false;
        for (final RID x : h)
          if (deleteSeq.containsKey(x)) {
            ghosts.add(x);
            gp = true;
            if (x.equals(e[0])) selfBack.add(x);
          }
        if (gp) ghostProbes++;
      }
      check("C1", this, "no deleted record returned by a search with its own vector", ghosts.isEmpty(),
          "ghost records " + ghosts.size() + " (own record returned " + selfBack.size() + ") in " + ghostProbes + " of " + probed + " probes, deleted " + D + (ghosts.isEmpty() ? "" : ", e.g. " + ghosts.iterator().next()));

      // C2: every live churn-inserted record, searched with its own vector
      int liveProbed = 0, miss = 0, notTop1 = 0;
      RID firstMiss = null;
      for (int i = 0; i < I; i += stride(I)) {
        final Object[] e = insLog.get(i);
        final RID rid = (RID) e[0];
        if (deleteSeq.containsKey(rid) || !Integer.valueOf(i).equals(latestIns.get(rid))) continue;
        final List<RID> h = hits((float[]) e[1]);
        liveProbed++;
        final int rank = h.indexOf(rid);
        if (rank < 0) {
          miss++;
          if (firstMiss == null) firstMiss = rid;
        } else if (rank > 0)
          notTop1++;
      }
      check("C2", this, "every live inserted record found in the top 10 by its own vector", miss == 0,
          "missing " + miss + " of " + liveProbed + " probes (found below rank 1: " + notTop1 + ")" + (firstMiss == null ? "" : ", e.g. " + firstMiss));

      // C4 / C4b: the live count
      final Map<String, Long> st = idx.getStats();
      final long active = g(st, "activeVectors"), entries = idx.countEntries();
      check("C4", this, "getStats activeVectors equals the expected live count", active == expected,
          "activeVectors " + active + " expected " + expected + " (n0 " + N0 + " + inserted " + I + " - deleted " + D + ") stats " + pick(st));
      check("C4b", this, "countEntries equals the expected live count", entries == expected, "countEntries " + entries + " expected " + expected);

      // C3: delete every remaining churn-inserted record, one rebuild, nothing of them may come back
      final List<Object[]> live = new ArrayList<>();
      for (int i = 0; i < I; i++)
        if (!deleteSeq.containsKey((RID) insLog.get(i)[0]) && Integer.valueOf(i).equals(latestIns.get((RID) insLog.get(i)[0]))) live.add(insLog.get(i));
      boolean deleted = true;
      try {
        for (int from = 0; from < live.size(); from += 500) {
          final int to = Math.min(live.size(), from + 500);
          db.begin();
          try {
            for (int i = from; i < to; i++) db.lookupByRID((RID) live.get(i)[0], false).asDocument().delete();
            db.commit();
          } catch (final Throwable t) {
            if (db.isTransactionActive()) db.rollback();
            throw t;
          }
          for (int i = from; i < to; i++) endDeleted.add((RID) live.get(i)[0]);
        }
      } catch (final Throwable t) {
        deleted = false;
        addErr("C3 delete: " + err(t));
      }
      final double ms = rebuildSync();
      final Set<RID> back = new HashSet<>();
      int probed3 = 0;
      for (int i = 0; i < I; i += stride(I)) {
        final Object[] e = insLog.get(i);
        final List<RID> h = hits((float[]) e[1]);
        probed3++;
        for (final RID x : h)
          if (deleteSeq.containsKey(x) || endDeleted.contains(x)) back.add(x);
      }
      check("C3", this, "no deleted inserted record returned after deleting them all and one rebuild", deleted && ms >= 0 && back.isEmpty(),
          "ghost records " + back.size() + " in " + probed3 + " probes, deleted at the end " + endDeleted.size() + " of " + live.size() + ", rebuild_ms " + String.format("%.0f", ms)
              + (back.isEmpty() ? "" : ", e.g. " + back.iterator().next()));

      // C5: the count after that rebuild
      final long expected5 = (long) N0 - baseDeleted.get();
      final Map<String, Long> st5 = idx.getStats();
      final long active5 = g(st5, "activeVectors"), entries5 = idx.countEntries();
      check("C5", this, "live count after the last rebuild equals n0 minus preloaded records deleted", active5 == expected5 && entries5 == expected5,
          "activeVectors " + active5 + " countEntries " + entries5 + " expected " + expected5 + " (n0 " + N0 + " - " + baseDeleted.get() + ")");
    }

    void run() throws Exception {
      Thread poll = null, churn = null, reb = null;
      try {
        setup();
        probeOnAsync = trigger.equals("async");
        final Map<String, Long> st0 = idx.getStats();
        poll = new Thread(this::poller, "poller");
        churn = new Thread(this::churn, "churn");
        poll.start();
        churn.start();
        final boolean manual = trigger.equals("manual");
        if (manual) {
          reb = new Thread(this::rebuilder, "rebuilder");
          reb.start();
        }
        final long t0 = System.nanoTime();
        Thread.sleep(CHURN_SEC * 1000L);
        if (manual) {                           // the last rebuild still runs with the writer going
          stopRebuild = true;
          reb.join();
        }
        stopChurn = true;
        churn.join();
        final double churnSec = (System.nanoTime() - t0) / 1e9;
        final boolean idle = waitIdle(180);
        stopPoll = true;
        poll.join();
        final List<Double> ms = new ArrayList<>(rebuildMs);
        Collections.sort(ms);
        note("W", this, String.format("churn_s=%.1f turns=%d ops=%d queries=%d rebuilds_own=%d rebuilds_async=%d refused=%d windows_probed=%d rebuild_ms_median=%s rebuild_ms_max=%s"
                + " ops_during_own_rebuild=%d ops_during_async_flag=%d ops_during_any_rebuild=%d idle=%s write_errors=%d probe_errors=%d (ops during a rebuild bound the writes that overlapped its page read; the page read itself is not observable)",
            churnSec, turns.get(), ops.get(), queries.get(), ownRebuilds.get(), asyncRebuilds.get(), refused.get(), windows.get(),
            ms.isEmpty() ? "NA" : String.format("%.0f", ms.get(ms.size() / 2)), ms.isEmpty() ? "NA" : String.format("%.0f", ms.get(ms.size() - 1)),
            opsDuringOwn.get(), opsDuringAsync.get(), opsDuringAny.get(), idle, writeErrors.get(), probeErrors.get()));
        note("W2", this, "stats at start " + pick(st0) + " at idle " + pick(idx.getStats()) + (errors.isEmpty() ? "" : " errors " + errors));

        check("C1m", this, "mid-churn no deleted record returned right after a rebuild", ghostMid.isEmpty() && windows.get() > 0,
            "ghost records " + ghostMid.size() + " (own record returned " + selfGhostMid.size() + ") in " + probedDelMid.get() + " probes over " + windows.get() + " rebuild windows"
                + (ghostMid.isEmpty() ? "" : ", e.g. " + ghostMid.iterator().next()));
        check("C2m", this, "mid-churn every live inserted record found right after a rebuild", missMid.isEmpty() && windows.get() > 0,
            "missing " + missMid.size() + " of " + probedInsMid.get() + " probes (found below rank 1: " + notTop1Mid.get() + ")" + (missMid.isEmpty() ? "" : ", e.g. " + missMid.iterator().next()));
        finalChecks();
      } finally {
        stopChurn = true;
        stopRebuild = true;
        stopPoll = true;
        for (final Thread t : new Thread[] { reb, churn, poll })
          if (t != null) try { t.join(120000); } catch (final InterruptedException ignored) { /* shutting down */ }
        try { if (db != null) db.drop(); } catch (final Throwable t) { System.out.println("NOTE [X] drop failed " + err(t)); }
        try { if (factory != null) factory.close(); } catch (final Throwable ignored) { /* nothing left to do */ }
      }
    }
  }

  public static void main(String[] args) throws Exception {
    final String dir = args[0];
    mode = args[1];
    if (args.length > 2) N0 = Integer.parseInt(args[2]);
    if (args.length > 3) CHURN_SEC = Integer.parseInt(args[3]);
    if (args.length > 4) REPS_MANUAL = Integer.parseInt(args[4]);
    if (args.length > 5) REPS_ASYNC = Integer.parseInt(args[5]);
    final long deadline = Long.parseLong(System.getenv().getOrDefault("VERIFY_DEADLINE_SEC", "1500"));
    final Thread dog = new Thread(() -> {
      try { Thread.sleep(deadline * 1000L); } catch (final InterruptedException e) { return; }
      System.out.println("NOTE [WATCHDOG] deadline " + deadline + " s reached, halting without a RESULT line");
      System.out.flush();
      Runtime.getRuntime().halt(3);
    }, "watchdog");
    dog.setDaemon(true);
    dog.start();
    System.out.println("\nNOTE [I] mode=" + mode + " java=" + System.getProperty("java.version") + " vm=" + System.getProperty("java.vm.name") + " engine=" + Constants.getVersion() + " n0=" + N0
        + " dim=" + DIM + " churn_s=" + CHURN_SEC + " reps_manual=" + REPS_MANUAL + " reps_async=" + REPS_ASYNC + " cpus_seen=" + Runtime.getRuntime().availableProcessors() + " heap_max_mb=" + (Runtime.getRuntime().maxMemory() >> 20));
    for (final String trigger : new String[] { "manual", "async" }) {
      final int reps = trigger.equals("manual") ? REPS_MANUAL : REPS_ASYNC;
      for (int rep = 1; rep <= reps; rep++) {
        final Rep r = new Rep(rep, trigger, dir);
        try {
          r.run();
        } catch (final Throwable t) {
          fails++;
          System.out.println("CHECK FAIL [X0] rep=" + rep + " trigger=" + trigger + " repetition aborted: " + err(t));
          System.out.flush();
        }
      }
    }
    System.out.println("RESULT fails=" + fails + " mode=" + mode + " java=" + System.getProperty("java.version") + " engine=" + Constants.getVersion() + " n0=" + N0 + " churn_s=" + CHURN_SEC
        + " reps_manual=" + REPS_MANUAL + " reps_async=" + REPS_ASYNC);
    System.out.flush();
    System.exit(0);
  }
}
