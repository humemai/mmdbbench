// Part of the vector crash and concurrency study of humemai/mmdbbench#107 (experiments/vector_crash/README.md). Engine API only, no maven.
// Study B (R4 and R1: concurrent writers and readers while rebuilds trigger; many small indexes in one JVM). Modes (all through run_all.sh):
//   seed DB N0                         template database with N0 rows (type Memory, graph built), closed cleanly
//   cell DB W R SECONDS N0 LABEL       W writer threads (one insert per transaction, then an immediate query by the same thread), R reader threads, SECONDS of load on a COPY of the template
//   many DB M SECONDS LABEL            M types Mem0..Mem<M-1> of 200..800 vectors, each written by its own thread (insert + delete of an old own row + immediate query), one JVM
// Output: INFO lines, one "RES ..." line (counters; every correctness counter must be 0), "LAT ..." lines (descriptive latency per op kind and phase), "SERIES ..." lines (rebuild state over time).
// Phase of an operation = the state of the index at the operation's START as seen by a 2 ms sampler of LSMVectorIndex.getStats(): `rebuild` = asyncRebuildInProgress != 0; `swap` = the start lies in [end of a rebuild - 50 ms, end + 250 ms];
// `idle` = neither. A rebuild of a graph under 1000 nodes runs inline on the query thread and is NOT seen by the sampler (reported as rebuilds_not_seen_as_async = graphRebuildCount delta - async intervals; this holds inline rebuilds AND async rebuilds whose boundary the sampler missed (two back to back rebuilds can read as one busy interval), so it is a count of unobserved rebuilds, never of inline ones).
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;

import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public class ConcStudy {
  static final String T = "Memory";
  static final String NN = Common.nnSql(T, 10, 100);
  static final int INS = 0, INS_EXTRA = 1, Q_SAME = 2, Q_OTHER = 3, Q_PLAIN = 4, DEL = 5, Q_INTX = 6, Q_DIRTY = 7;
  static final String[] KN = { "insert", "insert_extra", "q_same", "q_other", "q_plain", "delete", "q_intx", "q_dirty" };
  static final long T0 = System.nanoTime();
  static volatile boolean stop;
  static final AtomicLong ops = new AtomicLong(), inserts = new AtomicLong(), deletes = new AtomicLong(), rywSameChecks = new AtomicLong(), rywSameMiss = new AtomicLong(),
      rywOtherChecks = new AtomicLong(), rywOtherMiss = new AtomicLong(), rywOtherDropped = new AtomicLong(), rywTxChecks = new AtomicLong(), rywTxMiss = new AtomicLong(),
      dirtyChecks = new AtomicLong(), dirtyRead = new AtomicLong(), delChecks = new AtomicLong(), delFound = new AtomicLong(), leak = new AtomicLong(), exceptions = new AtomicLong(),
      retries = new AtomicLong(), workersFailed = new AtomicLong();
  static final ConcurrentHashMap<String, AtomicLong> excKinds = new ConcurrentHashMap<>();
  static final List<String> stacks = Collections.synchronizedList(new ArrayList<>());
  static final List<String> missLog = Collections.synchronizedList(new ArrayList<>());

  static final class Rec {
    final Common.LongBuf t0 = new Common.LongBuf(), dur = new Common.LongBuf(), kind = new Common.LongBuf();

    void add(final int k, final long a, final long b) {
      t0.add(a - T0);
      dur.add(b - a);
      kind.add(k);
    }
  }

  static final class Cm {   // a committed row published to the reader threads
    final long id;
    volatile boolean deleted;

    Cm(final long id) {
      this.id = id;
    }
  }

  static final class Pending {   // a row inserted in a transaction that is still open
    final long id;
    final float[] v;
    volatile int state;   // 0 = open, 1 = the writer is about to call commit()

    Pending(final long id, final float[] v) {
      this.id = id;
      this.v = v;
    }
  }

  public static void main(final String[] a) throws Exception {
    switch (a[0]) {
    case "seed":
      Common.seed(a[1], T, 0, Integer.parseInt(a[2]));
      System.out.println("SEEDED " + a[1] + " n0 " + a[2]);
      break;
    case "cell":
      System.exit(cell(a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), Integer.parseInt(a[4]), Integer.parseInt(a[5]), a[6]));
      break;
    case "many":
      System.exit(many(a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4]));
      break;
    default:
      System.err.println("usage: see the header of ConcStudy.java");
      System.exit(2);
    }
  }

  static void record(final Throwable t) {
    exceptions.incrementAndGet();
    final String m = String.valueOf(t.getMessage());
    excKinds.computeIfAbsent(t.getClass().getName() + ":" + m.substring(0, Math.min(80, m.length())).replace(' ', '_').replace('\n', '_'), k -> new AtomicLong()).incrementAndGet();
    if (stacks.size() < 5) {
      final StringWriter sw = new StringWriter();
      t.printStackTrace(new PrintWriter(sw));
      stacks.add(sw.toString());
    }
  }

  static void rollbackQuiet(final Database db) {
    try {
      if (db.isTransactionActive())
        db.rollback();
    } catch (final Throwable ignore) {
      // nothing to roll back
    }
  }

  /** begin, body, commit with up to 10 retries on NeedRetryException (a concurrent modification of a page); returns {start, end} of the successful attempt. */
  interface Body {
    void run() throws Exception;
  }

  static long[] tx(final Database db, final Body body) throws Exception {
    for (int attempt = 0;; attempt++) {
      final long t0 = System.nanoTime();
      try {
        db.begin();
        body.run();
        db.commit();
        return new long[] { t0, System.nanoTime() };
      } catch (final NeedRetryException e) {
        retries.incrementAndGet();
        rollbackQuiet(db);
        if (attempt >= 10)
          throw e;
      } catch (final Throwable e) {
        rollbackQuiet(db);
        throw e;
      }
    }
  }

  // ------------------------------------------------------------------------------------------------ cell
  static int cell(final String dir, final int W, final int R, final int seconds, final int n0, final String label) throws Exception {
    final Rec[] recs = new Rec[W + R];
    for (int i = 0; i < recs.length; i++)
      recs[i] = new Rec();
    final BlockingQueue<Cm> committed = new ArrayBlockingQueue<>(2000);
    final BlockingQueue<Pending> pending = new ArrayBlockingQueue<>(200);
    final List<List<Cm>> ownAll = new ArrayList<>();
    final Common.LongBuf rbStart = new Common.LongBuf(), rbEnd = new Common.LongBuf();
    final List<String> series = Collections.synchronizedList(new ArrayList<>());
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.open();
      if (!Common.engineCheck(db))
        return 4;
      final LSMVectorIndex idx = Common.lsm(db, T);
      idx.warmUp();
      final long cnt0 = Common.stat(idx.getStats(), "graphRebuildCount");
      final Thread sampler = new Thread(() -> {
        boolean rb = false;
        long lastSeries = 0;
        while (!stop) {
          try {
            final Map<String, Long> st = idx.getStats();
            final long now = System.nanoTime();
            final boolean cur = Common.stat(st, "asyncRebuildInProgress") != 0;
            if (cur != rb) {
              rb = cur;
              if (cur)
                rbStart.add(now - T0);
              else
                rbEnd.add(now - T0);
            }
            if (now - lastSeries > 200_000_000L) {
              lastSeries = now;
              series.add("SERIES cell=" + label + " t_s=" + Common.f((now - T0) / 1e9) + " rb=" + (cur ? 1 : 0) + " rebuild_count=" + Common.stat(st, "graphRebuildCount") + " delta="
                  + Common.stat(st, "deltaVectorsCount") + " mutations=" + Common.stat(st, "mutationsSinceRebuild"));
            }
            Thread.sleep(2);
          } catch (final InterruptedException e) {
            return;
          } catch (final Throwable e) {
            record(e);
            return;
          }
        }
      }, "conc-sampler");
      sampler.setDaemon(true);
      final List<Thread> ts = new ArrayList<>();
      for (int w = 0; w < W; w++) {
        final int wi = w;
        final List<Cm> own = new ArrayList<>();
        ownAll.add(own);
        ts.add(new Thread(() -> writer(db, wi, recs[wi], committed, pending, own), "conc-writer-" + w));
      }
      for (int r = 0; r < R; r++) {
        final int ri = r;
        ts.add(new Thread(() -> reader(db, ri, recs[W + ri], committed, pending, n0), "conc-reader-" + r));
      }
      final long tStart = System.nanoTime();
      sampler.start();
      for (final Thread t : ts)
        t.start();
      final ThreadMXBean mx = ManagementFactory.getThreadMXBean();
      long lastOps = -1, lastProgress = System.nanoTime();
      boolean hang = false;
      while ((System.nanoTime() - tStart) / 1e9 < seconds) {
        Thread.sleep(1000);
        final long o = ops.get();
        if (o != lastOps) {
          lastOps = o;
          lastProgress = System.nanoTime();
        } else if ((System.nanoTime() - lastProgress) / 1e9 > 60) {
          hang = true;
          break;
        }
      }
      stop = true;
      final long tEnd = System.nanoTime();
      for (final Thread t : ts) {
        t.join(hang ? 5000 : 120_000);
        if (t.isAlive())
          hang = true;
      }
      if (hang) {
        System.out.println("RES cell=" + label + " hang=1");
        final long[] dl = mx.findDeadlockedThreads();
        System.out.println("INFO deadlocked_threads " + (dl == null ? 0 : dl.length));
        for (final Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
          System.out.println("STACK " + e.getKey().getName());
          for (final StackTraceElement s : e.getValue())
            System.out.println("STACK   at " + s);
        }
        System.out.flush();
        Runtime.getRuntime().halt(3);
      }
      sampler.join(5000);   // the sampler's buffers are read below: it has stopped (stop is set), so they are complete
      Thread.sleep(300);
      final long cnt1 = Common.stat(idx.getStats(), "graphRebuildCount");

      // ---- final integrity: row count and a sample of surviving ids
      long expected = n0 + inserts.get() - deletes.get(), rowsNow = -1;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM " + T)) {
        rowsNow = rs.next().<Number>getProperty("c").longValue();
      }
      final List<Cm> alive = new ArrayList<>();
      for (final List<Cm> l : ownAll)
        for (final Cm c : l)
          if (!c.deleted)
            alive.add(c);
      final Random rnd = new Random(99);
      long finalMiss = 0, finalChecked = 0;
      for (int i = 0; i < 1000 && !alive.isEmpty(); i++) {
        final Cm c = alive.get(rnd.nextInt(alive.size()));
        finalChecked++;
        if (!Common.ids(db, NN, Common.vec(c.id, 0)).contains(c.id))
          finalMiss++;
      }

      // ---- phases
      final int nrb = rbStart.n;
      final long[] rs0 = new long[nrb], re0 = new long[nrb], reSwap = new long[nrb];
      for (int i = 0; i < nrb; i++) {
        rs0[i] = rbStart.a[i];
        re0[i] = i < rbEnd.n ? rbEnd.a[i] : tEnd - T0;   // an unobserved end closes the `rebuild` interval at the end of the workload ...
        reSwap[i] = i < rbEnd.n ? rbEnd.a[i] : Long.MIN_VALUE;   // ... but is no swap: only an observed end opens a swap window
      }
      final StringBuilder res = new StringBuilder("RES cell=" + label + " W=" + W + " R=" + R + " n0=" + n0 + " secs=" + seconds + " hang=0");
      res.append(" inserts=").append(inserts.get()).append(" deletes=").append(deletes.get());
      res.append(" ryw_same_checks=").append(rywSameChecks.get()).append(" ryw_same_miss=").append(rywSameMiss.get());
      res.append(" ryw_other_checks=").append(rywOtherChecks.get()).append(" ryw_other_miss=").append(rywOtherMiss.get()).append(" ryw_other_dropped=").append(rywOtherDropped.get());
      res.append(" ryw_tx_checks=").append(rywTxChecks.get()).append(" ryw_tx_miss=").append(rywTxMiss.get());
      res.append(" dirty_checks=").append(dirtyChecks.get()).append(" dirty_read=").append(dirtyRead.get());
      res.append(" del_checks=").append(delChecks.get()).append(" del_found=").append(delFound.get());
      res.append(" exceptions=").append(exceptions.get()).append(" workers_failed=").append(workersFailed.get()).append(" retries=").append(retries.get()).append(" null_rows=").append(Common.NULL_ROWS.get());
      res.append(" rows=").append(rowsNow).append(" rows_expected=").append(expected).append(" count_mismatch=").append(rowsNow == expected ? 0 : 1);
      res.append(" final_checked=").append(finalChecked).append(" final_miss=").append(finalMiss);
      res.append(" async_rebuilds=").append(nrb).append(" rebuild_count_delta=").append(cnt1 - cnt0).append(" rebuilds_not_seen_as_async=").append(Math.max(0, cnt1 - cnt0 - nrb));
      System.out.println(res);
      for (final String s : Common.NULL_ROW_EXAMPLES)
        System.out.println("NULLROW " + s);
      for (final Map.Entry<String, AtomicLong> e : excKinds.entrySet())
        System.out.println("EXC " + e.getValue().get() + " " + e.getKey());
      for (final String s : stacks)
        System.out.println("STACKTRACE " + s.replace("\n", " | "));
      for (final String s : missLog)
        System.out.println("MISS " + s);
      for (final String s : series)
        System.out.println(s);
      printLat(label, recs, rs0, re0, reSwap, nrb, true);
      db.close();
      return 0;
    }
  }

  static void printLat(final String label, final Rec[] recs, final long[] rs0, final long[] re0, final long[] reSwap, final int nrb, final boolean phases) {
    final String[] pn = { "idle", "rebuild", "swap" };
    final Common.LongBuf[][] d = new Common.LongBuf[KN.length][3];
    for (int k = 0; k < KN.length; k++)
      for (int p = 0; p < 3; p++)
        d[k][p] = new Common.LongBuf();
    for (final Rec r : recs)
      for (int i = 0; i < r.t0.n; i++) {
        final long t = r.t0.a[i];
        int ph = 0;
        if (phases)
          for (int j = 0; j < nrb; j++) {
            if (reSwap[j] != Long.MIN_VALUE && t >= reSwap[j] - 50_000_000L && t <= reSwap[j] + 250_000_000L) {
              ph = 2;
              break;
            }
            if (t >= rs0[j] && t <= re0[j])
              ph = 1;
          }
        d[(int) r.kind.a[i]][ph].add(r.dur.a[i]);
      }
    for (int k = 0; k < KN.length; k++)
      for (int p = 0; p < 3; p++) {
        final Common.LongBuf b = d[k][p];
        if (b.n == 0)
          continue;
        long mx = 0;
        for (int i = 0; i < b.n; i++)
          mx = Math.max(mx, b.a[i]);
        System.out.println("LAT cell=" + label + " kind=" + KN[k] + " phase=" + pn[p] + " n=" + b.n + " p50_ms=" + Common.f(Common.pct(b.a, b.n, 50)) + " p99_ms="
            + Common.f(Common.pct(b.a, b.n, 99)) + " max_ms=" + Common.f(mx / 1e6));
      }
  }

  static void writer(final Database db, final int w, final Rec rec, final BlockingQueue<Cm> committed, final BlockingQueue<Pending> pending, final List<Cm> own) {
    final long wbase = 1_000_000_000L * (w + 1);
    final Random rnd = new Random(w * 31L + 5);
    long seq = 0;
    try {
      while (!stop && seq < 60_000) {
        final long id = wbase + (++seq);
        final float[] v = Common.vec(id, 0);
        final boolean hold = seq % 10 == 0, intx = seq % 10 == 5;
        final Pending pend = hold ? new Pending(id, v) : null;
        final long[] se = tx(db, () -> {
          Common.exec(db, String.format(Common.INS_FMT, T), id, v);
          if (intx) {   // read-your-writes inside the open transaction (the engine's transaction overlay)
            final long a = System.nanoTime();
            final List<Long> r = Common.ids(db, NN, v);
            rec.add(Q_INTX, a, System.nanoTime());
            rywTxChecks.incrementAndGet();
            if (!r.contains(id))
              rywTxMiss.incrementAndGet();
          }
          if (hold) {
            if (!pending.offer(pend))
              pend.state = 1;
            Thread.sleep(1);   // keep the transaction open so that reader threads can look for a dirty read
          }
          if (pend != null)
            pend.state = 1;   // before commit(): a reader that sees state 0 after its query returned queried while the row was uncommitted
        });
        rec.add(hold || intx ? INS_EXTRA : INS, se[0], se[1]);
        inserts.incrementAndGet();
        ops.incrementAndGet();
        final Cm cm = new Cm(id);
        own.add(cm);
        if (!committed.offer(cm))
          rywOtherDropped.incrementAndGet();
        final long a = System.nanoTime();
        final List<Long> r = Common.ids(db, NN, v);   // same thread, right after commit
        rec.add(Q_SAME, a, System.nanoTime());
        ops.incrementAndGet();
        rywSameChecks.incrementAndGet();
        if (!r.contains(id)) {
          rywSameMiss.incrementAndGet();
          if (missLog.size() < 20)
            missLog.add("same writer=" + w + " id=" + id + " t_s=" + Common.f((a - T0) / 1e9));
        }
        if (seq % 10 == 3 && own.size() > 500) {   // delete one of the older own rows, then look for it from the same thread
          final Cm old = own.get(rnd.nextInt(own.size() - 300));
          if (!old.deleted) {
            old.deleted = true;   // intent first: readers skip it
            final long[] de = tx(db, () -> Common.exec(db, "DELETE FROM " + T + " WHERE id = ?", old.id));
            rec.add(DEL, de[0], de[1]);
            deletes.incrementAndGet();
            ops.incrementAndGet();
            final List<Long> r2 = Common.ids(db, NN, Common.vec(old.id, 0));
            delChecks.incrementAndGet();
            if (r2.contains(old.id)) {
              delFound.incrementAndGet();
              if (missLog.size() < 20)
                missLog.add("deleted_found writer=" + w + " id=" + old.id);
            }
          }
        }
      }
    } catch (final Throwable t) {
      record(t);
      workersFailed.incrementAndGet();
    }
  }

  static void reader(final Database db, final int ri, final Rec rec, final BlockingQueue<Cm> committed, final BlockingQueue<Pending> pending, final int n0) {
    final Random rnd = new Random(ri * 17L + 3);
    try {
      while (!stop) {
        long a = System.nanoTime();
        Common.ids(db, NN, Common.vec(rnd.nextInt(Math.max(1, n0)), 0));
        rec.add(Q_PLAIN, a, System.nanoTime());
        ops.incrementAndGet();
        final Cm cm = committed.poll();
        if (cm != null && !cm.deleted) {   // visible from a different thread after commit
          a = System.nanoTime();
          final List<Long> r = Common.ids(db, NN, Common.vec(cm.id, 0));
          rec.add(Q_OTHER, a, System.nanoTime());
          ops.incrementAndGet();
          if (!cm.deleted) {
            rywOtherChecks.incrementAndGet();
            if (!r.contains(cm.id)) {
              rywOtherMiss.incrementAndGet();
              if (missLog.size() < 20)
                missLog.add("other reader=" + ri + " id=" + cm.id + " t_s=" + Common.f((a - T0) / 1e9));
            }
          }
        }
        final Pending p = pending.poll();
        if (p != null && p.state == 0) {   // never visible to another thread before commit
          a = System.nanoTime();
          final List<Long> r = Common.ids(db, NN, p.v);
          rec.add(Q_DIRTY, a, System.nanoTime());
          ops.incrementAndGet();
          if (p.state == 0) {
            dirtyChecks.incrementAndGet();
            if (r.contains(p.id)) {
              dirtyRead.incrementAndGet();
              if (missLog.size() < 20)
                missLog.add("dirty reader=" + ri + " id=" + p.id);
            }
          }
        }
      }
    } catch (final Throwable t) {
      record(t);
      workersFailed.incrementAndGet();
    }
  }

  // ------------------------------------------------------------------------------------------------ many small indexes
  static int many(final String dir, final int M, final int seconds, final String label) throws Exception {
    Common.deleteTree(Path.of(dir));
    final Rec[] recs = new Rec[M];
    for (int i = 0; i < M; i++)
      recs[i] = new Rec();
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      final Database db = f.create();
      if (!Common.engineCheck(db))
        return 4;
      final LSMVectorIndex[] idx = new LSMVectorIndex[M];
      final int[] size = new int[M];
      for (int i = 0; i < M; i++) {
        final String type = "Mem" + i;
        size[i] = 200 + (i * 137) % 601;
        Common.schema(db, type);
        db.begin();
        for (int j = 0; j < size[i]; j++)
          Common.exec(db, String.format(Common.INS_FMT, type), i * 10_000_000L + j, Common.vec(i * 10_000_000L + j, 0));
        db.commit();
        Common.vindex(db, type);
        idx[i] = Common.lsm(db, type);
        idx[i].warmUp();
      }
      long cnt0 = 0;
      for (int i = 0; i < M; i++)
        cnt0 += Common.stat(idx[i].getStats(), "graphRebuildCount");
      final long[] perThread = new long[M];
      final List<Thread> ts = new ArrayList<>();
      for (int i = 0; i < M; i++) {
        final int ti = i;
        ts.add(new Thread(() -> {
          final String type = "Mem" + ti;
          final String nn = Common.nnSql(type, 10, 100);
          final long base = ti * 10_000_000L;
          final List<Long> own = new ArrayList<>();
          long seq = 0;
          try {
            while (!stop) {
              final long id = base + size[ti] + (++seq);
              final float[] v = Common.vec(id, 0);
              final long[] se = tx(db, () -> Common.exec(db, String.format(Common.INS_FMT, type), id, v));
              recs[ti].add(INS, se[0], se[1]);
              own.add(id);
              inserts.incrementAndGet();
              if (own.size() > 50) {   // steady state: the index size stays near its start
                final long old = own.remove(0);
                final long[] de = tx(db, () -> Common.exec(db, "DELETE FROM " + type + " WHERE id = ?", old));
                recs[ti].add(DEL, de[0], de[1]);
                deletes.incrementAndGet();
              }
              final long a = System.nanoTime();
              final List<Long> r = Common.ids(db, nn, v);
              recs[ti].add(Q_SAME, a, System.nanoTime());
              perThread[ti]++;
              ops.incrementAndGet();
              rywSameChecks.incrementAndGet();
              if (!r.contains(id))
                rywSameMiss.incrementAndGet();
              for (final long x : r)
                if (x / 10_000_000L != ti)
                  leak.incrementAndGet();
            }
          } catch (final Throwable t) {
            record(t);
            workersFailed.incrementAndGet();
          }
        }, "many-" + i));
      }
      final long tStart = System.nanoTime();
      for (final Thread t : ts)
        t.start();
      long lastOps = -1, lastProgress = System.nanoTime();
      boolean hang = false;
      while ((System.nanoTime() - tStart) / 1e9 < seconds) {
        Thread.sleep(1000);
        final long o = ops.get();
        if (o != lastOps) {
          lastOps = o;
          lastProgress = System.nanoTime();
        } else if ((System.nanoTime() - lastProgress) / 1e9 > 60) {
          hang = true;
          break;
        }
      }
      stop = true;
      final double secs = (System.nanoTime() - tStart) / 1e9;
      for (final Thread t : ts) {
        t.join(hang ? 5000 : 120_000);
        if (t.isAlive())
          hang = true;
      }
      if (hang) {
        System.out.println("RES cell=" + label + " hang=1");
        for (final Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
          System.out.println("STACK " + e.getKey().getName());
          for (final StackTraceElement s : e.getValue())
            System.out.println("STACK   at " + s);
        }
        System.out.flush();
        Runtime.getRuntime().halt(3);
      }
      long cnt1 = 0;
      for (int i = 0; i < M; i++)
        cnt1 += Common.stat(idx[i].getStats(), "graphRebuildCount");
      final StringBuilder res = new StringBuilder("RES cell=" + label + " M=" + M + " secs=" + Common.f(secs) + " hang=0 inserts=" + inserts.get() + " deletes=" + deletes.get());
      res.append(" query_ops=").append(ops.get()).append(" query_ops_per_s=").append(Common.f(ops.get() / secs));
      res.append(" ryw_same_checks=").append(rywSameChecks.get()).append(" ryw_same_miss=").append(rywSameMiss.get()).append(" cross_index_leak=").append(leak.get());
      res.append(" exceptions=").append(exceptions.get()).append(" workers_failed=").append(workersFailed.get()).append(" retries=").append(retries.get()).append(" null_rows=").append(Common.NULL_ROWS.get());
      res.append(" rebuild_count_delta=").append(cnt1 - cnt0).append(" rebuilds_per_s=").append(Common.f((cnt1 - cnt0) / secs));
      res.append(" per_thread_ops=");
      for (int i = 0; i < M; i++)
        res.append(i == 0 ? "" : ",").append(perThread[i]);
      System.out.println(res);
      for (final String s : Common.NULL_ROW_EXAMPLES)
        System.out.println("NULLROW " + s);
      for (final Map.Entry<String, AtomicLong> e : excKinds.entrySet())
        System.out.println("EXC " + e.getValue().get() + " " + e.getKey());
      for (final String s : stacks)
        System.out.println("STACKTRACE " + s.replace("\n", " | "));
      printLat(label, recs, new long[0], new long[0], new long[0], 0, false);
      db.close();
      return 0;
    }
  }
}
