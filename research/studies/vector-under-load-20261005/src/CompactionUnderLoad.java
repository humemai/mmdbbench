import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.lsm.*;
import com.arcadedb.index.sparsevector.*;
import com.arcadedb.query.sql.executor.*;
import com.sun.management.GarbageCollectionNotificationInfo;

import javax.management.*;
import javax.management.openmbean.CompositeData;
import java.io.*;
import java.lang.management.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.LockSupport;

/**
 * Compaction under load: what happens to a concurrent reader and writer while an index on a large type compacts?
 *
 *   java CompactionUnderLoad <dbDir> <outDir> <lsm|sparse> <n> <episodes> <tag>
 *
 * episodes: comma list run in order on ONE loaded database while one writer thread and one reader thread run throughout:
 *   ctl:S     S seconds of load, no compaction (the control)
 *   first     6 s, COMPACT INDEX (LSM: the index was loaded with automatic compaction off, so this merges every page), 6 s
 *   full      6 s, COMPACT INDEX with arcadedb.indexCompactionFullSeriesThreshold = 1 for the call (a FULL compaction of every
 *             series plus the mutable pages), 6 s
 *   compact   6 s, COMPACT INDEX (sparse: memtable flush + compactAll), 6 s
 *
 * lsmauto: as lsm, but loaded with automatic compaction on (engine default), then one settle compaction that also turns
 *         it off, so the measured episodes again see only the explicit compactions.
 * lsm:    type T (1 bucket), k LONG UNIQUE LSM_TREE. Static keys: the even numbers 0..2n-2, loaded in a scattered order,
 *         plus 50,000 churn keys (negative). Automatic compaction is off for the whole run (indexCompactionMinPagesSchedule 0)
 *         so every compaction is the explicit one being measured.
 *         writer: one transaction per op; 7 of 8 insert the next stream key 2s+1 (s = 0, 1, ...), 1 of 8 deletes a churn
 *         record, moves a churn record's key to a fresh negative key, or inserts a fresh churn key, in turn. The writer publishes s after the commit returns.
 *         reader: cycles three ops, each checked against the model: a static point lookup (exactly 1 RID whose k matches),
 *         a stream point lookup of a committed key (exactly 1), and an index range count over 1,000 keys (between the model
 *         count at the watermark read before and the one read after).
 * sparse: type D (1 bucket), tokens/weights LSM_SPARSE_VECTOR (30,000 dims, engine defaults), 40 postings per document drawn
 *         from a skewed distribution and reproducible from the document id. Automatic memtable flushes stay on (engine
 *         default). writer: one document per transaction (7 of 8 stream inserts, 1 of 8 deletes a churn document), with a
 *         1 ms pause after each stream insert.
 *         reader: the top-10 of a committed document's own vector must contain that document.
 *
 * 2026-10-05 copy (vector-under-load-20261005; the original stays in compaction-20261004): the vector kind's writer paces with
 * Thread.sleep(vector.writer.pause.ms, default 10 ms), the reader also counts duplicate and phantom RIDs and rank, every wrong
 * answer is kept and summarised per episode (WRONG-ANSWER WINDOWS), a monitor thread samples getStats() every 100 ms, and the
 * final check searches EVERY stream document (the writes concurrent with the compactions) plus 5,000 static ones.
 *
 * Every op is timed; the per-phase table (before, during, after the compaction; ctl episodes as one phase) gives counts,
 * p50/p99/p99.9/max in microseconds, and the longest op of the compaction window as a ratio to the p50 before it.
 * A final check (and the same after close and reopen) compares the whole index with the model.
 */
public class CompactionUnderLoad {
  static final int CHURN = 50_000, RANGE_W = 1_000, SPARSE_DIMS = 30_000, NNZ = 40;
  // the sparse writer pauses 1 ms after each insert (about 1,000 documents and 40,000 postings a second), so the index
  // grows by a few million postings over the run instead of tripling, and memtable flushes (every 1,000,000 postings) stay rare
  static final long SPARSE_WRITER_PAUSE_NS = 1_000_000L;
  static final long T0 = System.nanoTime();
  static long t0UptimeMs;

  static String kind, idxName, typeName;
  static int n;
  static Database db;
  static final AtomicLong committedStream = new AtomicLong();   // stream seqs below this are committed
  static final AtomicBoolean stop = new AtomicBoolean();
  static volatile String writerError = null;

  // ---- per-op recording ----
  static final class Rec {
    long[] start = new long[1 << 20];
    long[] dur = new long[1 << 20];
    byte[] type = new byte[1 << 20];
    int size;

    void add(long s, long d, int t) {
      if (size == start.length) {
        start = Arrays.copyOf(start, size * 2);
        dur = Arrays.copyOf(dur, size * 2);
        type = Arrays.copyOf(type, size * 2);
      }
      start[size] = s;
      dur[size] = d;
      type[size] = (byte) t;
      size++;
    }
  }

  static final Rec readerRec = new Rec(), writerRec = new Rec();
  static final List<long[]> EPS = new ArrayList<>();
  static final List<String> wrong = Collections.synchronizedList(new ArrayList<>());
  static final AtomicLong wrongCount = new AtomicLong();
  static final List<long[]> gcEvents = Collections.synchronizedList(new ArrayList<>()); // {startNsRel, durNs}
  static final List<String> gcNames = Collections.synchronizedList(new ArrayList<>());
  static final AtomicLong writerFailures = new AtomicLong();
  static final List<String> writerFailureMsgs = Collections.synchronizedList(new ArrayList<>());

  // LSM model (writer-owned during the run)
  static final HashMap<Long, RID> churn = new HashMap<>();
  static final ArrayList<Long> churnKeys = new ArrayList<>();
  static long nextChurnKey;
  // sparse model
  static RID[] staticRids;
  static final AtomicReferenceArray<RID> streamRids = new AtomicReferenceArray<>(4_000_000);
  static final HashSet<Long> sparseDeleted = new HashSet<>();

  static long now() {
    return System.nanoTime() - T0;
  }

  public static void main(final String[] a) throws Exception {
    final String path = a[0];
    final String outDir = a[1];
    kind = a[2];
    n = Integer.parseInt(a[3]);
    final String[] episodes = a[4].split(",");
    final String tag = a[5];
    t0UptimeMs = ManagementFactory.getRuntimeMXBean().getUptime();
    installGcListener();
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version") + ", maxHeap " + Runtime.getRuntime().maxMemory() / 1048576 + " MiB, cpus "
        + Runtime.getRuntime().availableProcessors() + ", kind " + kind + ", n " + n + ", episodes " + a[4] + ", tag " + tag);
    System.out.println("cgroup memory.pressure at start: " + cgPressure());

    final boolean lsm = kind.startsWith("lsm");
    if (kind.equals("lsm"))
      GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(0);

    final DatabaseFactory f = new DatabaseFactory(path);
    if (f.exists())
      f.open().drop();
    db = f.create();
    final long l0 = now();
    if (lsm)
      loadLsm();
    else if (kind.equals("vector"))
      loadVector();
    else
      loadSparse();
    System.out.printf("loaded in %.1f s; %s%n", (now() - l0) / 1e9, indexState());
    if (kind.equals("lsmauto")) {
      // loaded with automatic compaction on (engine default); turn it off for the measured episodes: a mutable file created
      // from now on reads 0, and the settle compaction below swaps in such a file
      db.getConfiguration().setValue(GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE, 0);
      db.getConfiguration().setValue(GlobalConfiguration.INDEX_COMPACTION_FULL_SERIES, 1);
      for (int i = 0; i < 600; i++) {
        try (ResultSet rs = db.command("sql", "COMPACT INDEX `" + idxName + "`")) {
          if (rs.next().getProperty("compacted").equals(Boolean.TRUE))
            break;
        }
        Thread.sleep(100);
      }
      db.getConfiguration().setValue(GlobalConfiguration.INDEX_COMPACTION_FULL_SERIES, 10);
      System.out.printf("settled (one full compaction, automatic compaction off from here) at %.1f s; %s%n", (now() - l0) / 1e9, indexState());
    }
    System.out.println("cgroup memory.pressure after load: " + cgPressure());

    final boolean vector = kind.equals("vector");
    final Thread writer = new Thread(lsm ? CompactionUnderLoad::lsmWriter : vector ? CompactionUnderLoad::vectorWriter : CompactionUnderLoad::sparseWriter, "writer");
    final Thread reader = new Thread(lsm ? CompactionUnderLoad::lsmReader : vector ? CompactionUnderLoad::vectorReader : CompactionUnderLoad::sparseReader, "reader");
    final Thread monitor = vector ? new Thread(CompactionUnderLoad::vectorMonitor, "monitor") : null;
    writer.start();
    reader.start();
    if (monitor != null)
      monitor.start();
    Thread.sleep(3000); // warm-up, not reported

    final List<long[]> eps = EPS; // {start, cStart, cEnd, end}
    final List<String> epNames = new ArrayList<>();
    final List<String> epInfo = new ArrayList<>();
    for (final String e : episodes) {
      final long s = now();
      if (e.startsWith("ctl")) {
        final int secs = Integer.parseInt(e.substring(4));
        Thread.sleep(secs * 1000L);
        eps.add(new long[] { s, -1, -1, now() });
        epInfo.add("");
      } else {
        Thread.sleep(6000);
        final String before = indexState();
        final String psi0 = cgPressure();
        if (e.equals("full"))
          db.getConfiguration().setValue(GlobalConfiguration.INDEX_COMPACTION_FULL_SERIES, 1);
        final long cs = now();
        final long csEpoch = System.currentTimeMillis();
        String result;
        try (ResultSet rs = db.command("sql", "COMPACT INDEX `" + idxName + "`")) {
          result = rs.hasNext() ? rs.next().toJSON().toString() : "(no row)";
        } catch (final Exception ex) {
          result = "EXCEPTION " + ex;
        }
        final long ce = now();
        final long ceEpoch = System.currentTimeMillis();
        if (e.equals("full"))
          db.getConfiguration().setValue(GlobalConfiguration.INDEX_COMPACTION_FULL_SERIES, 10);
        final String after = indexState();
        Thread.sleep(6000);
        eps.add(new long[] { s, cs, ce, now() });
        epInfo.add(String.format("compaction %.1f ms (epoch ms %d .. %d), result %s%n    before: %s%n    after:  %s%n    cgroup memory.pressure %s -> %s", (ce - cs) / 1e6,
            csEpoch, ceEpoch, result, before, after, psi0, cgPressure()));
      }
      epNames.add(e);
    }
    stop.set(true);
    writer.join();
    reader.join();
    if (monitor != null)
      monitor.join();
    if (writerError != null)
      System.out.println("WRITER ERROR " + writerError);

    // ---- report ----
    final PrintWriter tl = new PrintWriter(new FileWriter(outDir + "/" + tag + "-timeline.tsv"));
    tl.println("episode\tname\tbin_ms_rel_to_compaction_start\tcompacting\treader_n\treader_max_us\twriter_n\twriter_max_us\tgc_ms");
    for (int i = 0; i < eps.size(); i++) {
      final long[] ep = eps.get(i);
      System.out.println();
      System.out.println("EPISODE " + i + " " + epNames.get(i) + "  (" + String.format("+%.1f s .. +%.1f s", ep[0] / 1e9, ep[3] / 1e9) + ")");
      if (!epInfo.get(i).isEmpty())
        System.out.println("  " + epInfo.get(i));
      report("reader", readerRec, ep);
      report("writer", writerRec, ep);
      if (ep[1] >= 0)
        timeline(tl, i, epNames.get(i), ep);
    }
    tl.close();
    System.out.println();
    System.out.println("wrong answers during the run: " + wrongCount.get());
    for (int i = 0; i < Math.min(20, wrong.size()); i++)
      System.out.println("  " + wrong.get(i));
    System.out.println("writer failures: " + writerFailures.get() + " " + writerFailureMsgs.subList(0, Math.min(5, writerFailureMsgs.size())));
    System.out.println("stream commits: " + committedStream.get());
    if (kind.equals("vector")) {
      System.out.printf("vector reader: %,d checked; own RID present but not first %,d; answers with fewer than 10 results %,d; duplicate RIDs %,d; phantom RIDs %,d; in-flight RIDs (committed, not yet published) %,d; writer pause %d ms%n",
          vChecked.get(), vNotFirst.get(), vShort.get(), vDup.get(), vPhantom.get(), vInFlight.get(), VECTOR_WRITER_PAUSE_MS);
      System.out.println("INDEX MONITOR (getStats every 100 ms; a line per change of graph generation, async flag, graph node count, or a drop in mutable pages):");
      synchronized (vMonitor) {
        for (final String l : vMonitor)
          System.out.println("  " + l);
      }
      System.out.println("stats at end: " + vStatsLine());
      vWrongWindows();
    }

    System.out.println();
    System.out.println("FINAL CHECK (open): " + finalCheck());
    db.close();
    db = f.open();
    System.out.println("FINAL CHECK (after close and reopen): " + finalCheck());
    System.out.println("cgroup memory.pressure at end: " + cgPressure());
    db.close();
  }

  // ======================= LSM =======================

  static void loadLsm() {
    typeName = "T";
    idxName = "T[k]";
    db.command("sql", "CREATE DOCUMENT TYPE T BUCKETS 1");
    db.command("sql", "CREATE PROPERTY T.k LONG");
    db.command("sql", "CREATE PROPERTY T.v LONG");
    db.command("sql", "CREATE INDEX ON T (k) UNIQUE");
    final long P = 1_000_003L;
    final int batch = 20_000;
    for (int b = 0; b < n; b += batch) {
      final int fb = b;
      db.transaction(() -> {
        for (int j = fb; j < Math.min(n, fb + batch); j++) {
          final long i = (j * P) % n;
          db.newDocument("T").set("k", 2 * i).set("v", 14 * i).save();
        }
      });
    }
    db.transaction(() -> {
      for (int j = 0; j < CHURN; j++) {
        final MutableDocument d = db.newDocument("T").set("k", (long) -(j + 1)).set("v", 0L);
        d.save();
        churn.put((long) -(j + 1), d.getIdentity());
        churnKeys.add((long) -(j + 1));
      }
    });
    nextChurnKey = -(CHURN + 1);
  }

  static void lsmWriter() {
    final SplittableRandom r = new SplittableRandom(7);
    long op = 0;
    try {
      while (!stop.get()) {
        final long s0 = now();
        if (op % 8 == 7 && (op / 8) % 3 == 2) {
          // churn insert: a fresh negative key, so deletes and inserts keep the churn region at its size
          final long newKey = nextChurnKey;
          try {
            final RID[] out = new RID[1];
            db.transaction(() -> {
              final MutableDocument d = db.newDocument("T").set("k", newKey).set("v", 0L);
              d.save();
              out[0] = d.getIdentity();
            }, false, 0);
            churn.put(newKey, out[0]);
            churnKeys.add(newKey);
            nextChurnKey--;
            writerRec.add(s0, now() - s0, 3);
          } catch (final Exception e) {
            writerFailures.incrementAndGet();
            writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
            writerRec.add(s0, now() - s0, 9);
          }
        } else if (op % 8 == 7 && !churnKeys.isEmpty()) {
          final int pos = r.nextInt(churnKeys.size());
          final long key = churnKeys.get(pos);
          final RID rid = churn.get(key);
          final boolean delete = (op / 8) % 3 == 0;
          final long newKey = nextChurnKey;
          try {
            db.transaction(() -> {
              if (delete)
                db.lookupByRID(rid, true).delete();
              else
                db.lookupByRID(rid, true).asDocument().modify().set("k", newKey).save();
            }, false, 0);
            if (delete) {
              churn.remove(key);
              churnKeys.set(pos, churnKeys.get(churnKeys.size() - 1));
              churnKeys.remove(churnKeys.size() - 1);
            } else {
              churn.remove(key);
              churn.put(newKey, rid);
              churnKeys.set(pos, newKey);
              nextChurnKey--;
            }
            writerRec.add(s0, now() - s0, delete ? 1 : 2);
          } catch (final Exception e) {
            writerFailures.incrementAndGet();
            writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
            writerRec.add(s0, now() - s0, 9);
          }
        } else {
          final long s = committedStream.get();
          try {
            db.transaction(() -> db.newDocument("T").set("k", 2 * s + 1).set("v", 14 * s + 7).save(), false, 0);
            committedStream.set(s + 1);
            writerRec.add(s0, now() - s0, 0);
          } catch (final Exception e) {
            writerFailures.incrementAndGet();
            writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
            writerRec.add(s0, now() - s0, 9);
          }
        }
        op++;
      }
    } catch (final Throwable t) {
      writerError = t.toString();
      t.printStackTrace();
    }
  }

  /** the number of model keys in [a, a + RANGE_W) when stream keys below 2c are committed */
  static long expectedRange(final long a, final long c) {
    final long b = a + RANGE_W; // exclusive
    // evens in [a,b) within [0, 2n)
    final long eLo = Math.max(a, 0), eHi = Math.min(b, 2L * n);
    final long evens = eHi > eLo ? countParity(eLo, eHi, 0) : 0;
    final long oLo = Math.max(a, 1), oHi = Math.min(b, 2 * c);
    final long odds = oHi > oLo ? countParity(oLo, oHi, 1) : 0;
    return evens + odds;
  }

  static long countParity(final long lo, final long hi, final int parity) {
    long cnt = 0;
    for (long x = lo; x < hi; x++)
      if ((x & 1) == parity)
        cnt++;
    return cnt;
  }

  static void lsmReader() {
    final SplittableRandom r = new SplittableRandom(11);
    final TypeIndex idx = (TypeIndex) db.getSchema().getIndexByName(idxName);
    long op = 0;
    while (!stop.get()) {
      final int t = (int) (op % 3);
      final long s0 = now();
      boolean ok;
      String detail = null;
      try {
        if (t == 0) {
          final long i = r.nextLong(n);
          final IndexCursor c = db.lookupByKey("T", "k", 2 * i);
          int cnt = 0;
          long v = -1;
          while (c.hasNext()) {
            final Identifiable id = c.next();
            v = id.asDocument().getLong("v");
            cnt++;
          }
          ok = cnt == 1 && v == 14 * i;
          if (!ok)
            detail = "static key " + 2 * i + ": " + cnt + " rows, v " + v;
        } else if (t == 1) {
          final long c0 = committedStream.get();
          if (c0 == 0) {
            ok = true;
          } else {
            final long s = r.nextLong(c0);
            final IndexCursor c = db.lookupByKey("T", "k", 2 * s + 1);
            int cnt = 0;
            while (c.hasNext()) {
              c.next();
              cnt++;
            }
            ok = cnt == 1;
            if (!ok)
              detail = "stream key " + (2 * s + 1) + " (committed below " + c0 + "): " + cnt + " rows";
          }
        } else {
          final long a = r.nextLong(2L * n);
          final long c1 = committedStream.get();
          final IndexCursor c = idx.range(true, new Object[] { a }, true, new Object[] { a + RANGE_W - 1 }, true);
          long cnt = 0;
          while (c.hasNext()) {
            c.next();
            cnt++;
          }
          final long c2 = committedStream.get();
          // one stream key can be committed and not yet published (the writer publishes after commit() returns)
          final long lo = expectedRange(a, c1), hi = expectedRange(a, c2 + 1);
          ok = cnt >= lo && cnt <= hi;
          if (!ok)
            detail = "range [" + a + ", " + (a + RANGE_W) + "): " + cnt + " entries, model " + lo + ".." + hi;
        }
      } catch (final Exception e) {
        ok = false;
        detail = "exception " + e;
      }
      final long d = now() - s0;
      readerRec.add(s0, d, ok ? t : 8);
      if (!ok) {
        wrongCount.incrementAndGet();
        if (wrong.size() < 200)
          wrong.add(String.format("+%.3f s op %d: %s", s0 / 1e9, t, detail));
      }
      op++;
      LockSupport.parkNanos(20_000);
    }
  }

  static String finalCheckLsm() {
    final long c = committedStream.get();
    final long expected = n + c + churn.size();
    final long count = db.countType("T", false);
    final TypeIndex idx = (TypeIndex) db.getSchema().getIndexByName(idxName);
    final IndexCursor cur = idx.iterator(true);
    long entries = 0, matched = 0, unexpected = 0, dup = 0, badRecord = 0, outOfOrder = 0;
    long prev = Long.MIN_VALUE;
    boolean first = true;
    final List<String> samples = new ArrayList<>();
    while (cur.hasNext()) {
      final Identifiable id = cur.next();
      final Object[] keys = cur.getKeys();
      final long k = ((Number) keys[0]).longValue();
      entries++;
      if (!first) {
        if (k == prev)
          dup++;
        else if (k < prev)
          outOfOrder++;
      }
      first = false;
      prev = k;
      boolean exp;
      if (k >= 0 && k < 2L * n && (k & 1) == 0)
        exp = true;
      else if (k > 0 && (k & 1) == 1 && k < 2 * c)
        exp = true;
      else if (k < 0)
        exp = churn.containsKey(k) && churn.get(k).equals(id.getIdentity());
      else
        exp = false;
      if (exp)
        matched++;
      else {
        unexpected++;
        if (samples.size() < 5)
          samples.add("unexpected key " + k + " " + id.getIdentity());
      }
      if ((entries & 15) == 0) {
        try {
          final long rk = id.asDocument().getLong("k");
          if (rk != k)
            badRecord++;
        } catch (final Exception e) {
          badRecord++;
        }
      }
    }
    // keys missing from the index: find them only if the counts say so
    final long missing = expected - matched;
    if (missing > 0 && samples.size() < 10) {
      for (long i = 0; i < n && samples.size() < 10; i++) {
        final IndexCursor x = db.lookupByKey("T", "k", 2 * i);
        if (!x.hasNext())
          samples.add("missing static key " + 2 * i);
      }
      for (long s = 0; s < c && samples.size() < 10; s++) {
        final IndexCursor x = db.lookupByKey("T", "k", 2 * s + 1);
        if (!x.hasNext())
          samples.add("missing stream key " + (2 * s + 1));
      }
    }
    return String.format("records %,d (model %,d), index entries %,d, matched %,d, missing %,d, unexpected %,d, duplicate keys %,d, out of order %,d, "
            + "sampled entries whose record k differs %,d %s", count, expected, entries, matched, missing, unexpected, dup, outOfOrder,
        badRecord, samples);
  }

  // ======================= sparse =======================

  static int[] dims(final long id) {
    final SplittableRandom r = new SplittableRandom(id * 0x9E3779B97F4A7C15L + 1);
    final TreeSet<Integer> s = new TreeSet<>();
    while (s.size() < NNZ) {
      final double u = r.nextDouble();
      s.add((int) (SPARSE_DIMS * u * u));
    }
    final int[] out = new int[NNZ];
    int i = 0;
    for (final int d : s)
      out[i++] = d;
    return out;
  }

  static float[] weights(final long id) {
    final SplittableRandom r = new SplittableRandom(id * 31 + 17);
    final float[] w = new float[NNZ];
    for (int i = 0; i < NNZ; i++)
      w[i] = (float) (0.05 + 3 * r.nextDouble());
    return w;
  }

  static void loadSparse() {
    typeName = "D";
    db.command("sql", "CREATE DOCUMENT TYPE D BUCKETS 1");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.tokens ARRAY_OF_INTEGERS");
    db.command("sql", "CREATE PROPERTY D.weights ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON D (tokens, weights) LSM_SPARSE_VECTOR METADATA { \"dimensions\": " + SPARSE_DIMS + " }");
    idxName = db.getSchema().getType("D").getAllIndexes(false).iterator().next().getName();
    staticRids = new RID[n + CHURN];
    final int batch = 500;
    for (int b = 0; b < n + CHURN; b += batch) {
      final int fb = b;
      db.transaction(() -> {
        for (int j = fb; j < Math.min(n + CHURN, fb + batch); j++) {
          final long id = j < n ? j : 1_000_000_000L + (j - n);
          final MutableDocument d = db.newDocument("D").set("id", id).set("tokens", dims(id)).set("weights", weights(id));
          d.save();
          staticRids[j] = d.getIdentity();
        }
      });
    }
  }

  static LSMSparseVectorIndex sparseIndex() {
    final TypeIndex t = (TypeIndex) db.getSchema().getIndexByName(idxName);
    return (LSMSparseVectorIndex) t.getIndexesOnBuckets()[0];
  }

  static void sparseWriter() {
    final SplittableRandom r = new SplittableRandom(7);
    long op = 0;
    try {
      while (!stop.get()) {
        final long s0 = now();
        if (op % 8 == 7) {
          final int j = n + r.nextInt(CHURN);
          final long cid = 1_000_000_000L + (j - n);
          if (sparseDeleted.contains(cid)) {
            op++;
            continue;
          }
          try {
            db.transaction(() -> db.lookupByRID(staticRids[j], true).delete(), false, 0);
            sparseDeleted.add(cid);
            writerRec.add(s0, now() - s0, 1);
          } catch (final Exception e) {
            writerFailures.incrementAndGet();
            writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
            writerRec.add(s0, now() - s0, 9);
          }
        } else {
          final long s = committedStream.get();
          final long id = 2_000_000_000L + s;
          try {
            final RID[] out = new RID[1];
            db.transaction(() -> {
              final MutableDocument d = db.newDocument("D").set("id", id).set("tokens", dims(id)).set("weights", weights(id));
              d.save();
              out[0] = d.getIdentity();
            }, false, 0);
            streamRids.set((int) s, out[0]);
            committedStream.set(s + 1);
            writerRec.add(s0, now() - s0, 0);
            LockSupport.parkNanos(SPARSE_WRITER_PAUSE_NS);
          } catch (final Exception e) {
            writerFailures.incrementAndGet();
            writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
            writerRec.add(s0, now() - s0, 9);
          }
        }
        op++;
      }
    } catch (final Throwable t) {
      writerError = t.toString();
      t.printStackTrace();
    }
  }

  static boolean selfFound(final LSMSparseVectorIndex idx, final long id, final RID want) {
    final List<RidScore> top = idx.topK(dims(id), weights(id), 10, null);
    for (final RidScore rs : top)
      if (rs.rid().equals(want))
        return true;
    return false;
  }

  static void sparseReader() {
    final SplittableRandom r = new SplittableRandom(11);
    final LSMSparseVectorIndex idx = sparseIndex();
    long op = 0;
    while (!stop.get()) {
      final int t = (int) (op % 2);
      final long s0 = now();
      boolean ok;
      String detail = null;
      try {
        if (t == 0) {
          final int i = r.nextInt(n);
          ok = selfFound(idx, i, staticRids[i]);
          if (!ok)
            detail = "static doc " + i + " not in its own top 10";
        } else {
          final long c0 = committedStream.get();
          if (c0 == 0)
            ok = true;
          else {
            final long s = r.nextLong(c0);
            ok = selfFound(idx, 2_000_000_000L + s, streamRids.get((int) s));
            if (!ok)
              detail = "stream doc " + s + " (committed below " + c0 + ") not in its own top 10";
          }
        }
      } catch (final Exception e) {
        ok = false;
        detail = "exception " + e;
      }
      final long d = now() - s0;
      readerRec.add(s0, d, ok ? t : 8);
      if (!ok) {
        wrongCount.incrementAndGet();
        if (wrong.size() < 200)
          wrong.add(String.format("+%.3f s op %d: %s", s0 / 1e9, t, detail));
      }
      op++;
      LockSupport.parkNanos(20_000);
    }
  }

  static String finalCheckSparse() {
    final LSMSparseVectorIndex idx = sparseIndex();
    final long c = committedStream.get();
    final long expected = n + CHURN - sparseDeleted.size() + c;
    final long count = db.countType("D", false);
    long staticMiss = 0, streamMiss = 0, churnLiveMiss = 0, churnDeletedFound = 0;
    final List<String> samples = new ArrayList<>();
    final SplittableRandom r = new SplittableRandom(99);
    for (int q = 0; q < 5000; q++) {
      final int i = r.nextInt(n);
      if (!selfFound(idx, i, staticRids[i])) {
        staticMiss++;
        if (samples.size() < 5)
          samples.add("static " + i);
      }
    }
    // every stream document of the last 2,000 and 3,000 random others
    long streamChecked = 0;
    for (long q = 0; q < 5000 && q < c; q++) {
      final long s = q < 2000 ? c - 1 - q : r.nextLong(c);
      streamChecked++;
      if (!selfFound(idx, 2_000_000_000L + s, streamRids.get((int) s))) {
        streamMiss++;
        if (samples.size() < 10)
          samples.add("stream " + s);
      }
    }
    for (int j = n; j < n + CHURN; j += 25) {
      final long cid = 1_000_000_000L + (j - n);
      final boolean found = selfFound(idx, cid, staticRids[j]);
      if (sparseDeleted.contains(cid) && found)
        churnDeletedFound++;
      else if (!sparseDeleted.contains(cid) && !found)
        churnLiveMiss++;
    }
    return String.format("records %,d (model %,d); self top-10 misses: static %d of 5,000 sampled, stream %d of %,d checked (of %,d), live churn %d of every 25th; "
            + "deleted churn docs still returned %d %s", count, expected, staticMiss, streamMiss, streamChecked, c, churnLiveMiss, churnDeletedFound, samples);
  }

  // ======================= LSM_VECTOR =======================
  // vector: type V (1 bucket), emb ARRAY_OF_FLOATS with an LSM_VECTOR index (32 dimensions, COSINE, engine defaults).
  //         writer: one document per transaction with a fresh vector, then Thread.sleep(vector.writer.pause.ms, default 10 ms),
  //         about 100 documents a second (2026-10-05 copy: the 2026-10-04 run paced at 1 ms and its rebuilds outgrew the timeout;
  //         Thread.sleep instead of parkNanos so the pacing leaves no jdk.ThreadPark event in the recording).
  //         reader: a committed document's own vector must bring it back in the top 10 (static or stream document,
  //         alternately). Also counted: the same RID twice in one answer (duplicate), a RID that is not a committed record of
  //         the model (phantom; a stream record committed but not yet published by the writer is allowed), and the document's
  //         own RID present but not ranked first (rank>1: not wrong by itself, a renumbering symptom if it moves with compaction).
  //         A monitor thread samples getStats() every 250 ms (lock-free) and prints every change of the graph generation.
  static final int VDIM = 32;
  static final long VECTOR_WRITER_PAUSE_MS = Long.getLong("vector.writer.pause.ms", 10);
  static final java.util.concurrent.ConcurrentHashMap<RID, Long> vCommitted = new java.util.concurrent.ConcurrentHashMap<>();
  static final AtomicLong vNotFirst = new AtomicLong(), vDup = new AtomicLong(), vPhantom = new AtomicLong(), vShort = new AtomicLong(),
      vInFlight = new AtomicLong(), vChecked = new AtomicLong();
  static final List<String> vMonitor = Collections.synchronizedList(new ArrayList<>());
  static final List<long[]> vWrongEv = Collections.synchronizedList(new ArrayList<>()); // {startNs, type 0 static 1 stream, which (static i or stream s), published, rank}
  static final List<long[]> vCompactEv = Collections.synchronizedList(new ArrayList<>()); // {sampleNs, compactionCount}

  static float[] vvec(final long id) {
    final SplittableRandom r = new SplittableRandom(id * 0x9E3779B97F4A7C15L + 0x632BE59BD9B4E019L);
    final float[] v = new float[VDIM];
    for (int i = 0; i < VDIM; i++)
      v[i] = (float) (r.nextDouble() * 2 - 1);
    return v;
  }

  static void loadVector() {
    typeName = "V";
    idxName = "V[emb]";
    db.command("sql", "CREATE DOCUMENT TYPE V BUCKETS 1");
    db.command("sql", "CREATE PROPERTY V.id LONG");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": " + VDIM + ", \"similarity\": \"COSINE\" }");
    staticRids = new RID[n];
    for (int b = 0; b < n; b += 2000) {
      final int fb = b;
      db.transaction(() -> {
        for (int j = fb; j < Math.min(n, fb + 2000); j++) {
          final MutableDocument d = db.newDocument("V").set("id", (long) j).set("emb", vvec(j));
          d.save();
          staticRids[j] = d.getIdentity();
        }
      });
    }
    for (int j = 0; j < n; j++)
      vCommitted.put(staticRids[j], (long) j);
    // settle: one compaction and one search, so the measured episodes start from a built graph
    final long c0 = now();
    try (ResultSet rs = db.command("sql", "COMPACT INDEX `V[emb]`")) {
      System.out.printf("settle compaction %.1f s: %s%n", (now() - c0) / 1e9, rs.hasNext() ? rs.next().toJSON() : "(no row)");
    }
    final int[] r = vCheck(0, staticRids[0], -1);
    System.out.println("settle search of doc 0: rank " + r[0] + ", results " + r[1] + ", dup " + r[2] + ", phantom " + r[3]);
    if (r[0] != 1)
      throw new IllegalStateException("the harness check does not find doc 0 at rank 1 after the settle compaction: " + Arrays.toString(r));
    System.out.println("stats after settle: " + vStatsLine());
  }

  /** {rank of want (1-based, -1 absent), results, duplicate RIDs, phantom RIDs, in-flight RIDs} */
  static int[] vCheck(final long id, final RID want, final long publishedBefore) {
    final HashSet<RID> seen = new HashSet<>();
    int rank = -1, pos = 0, dup = 0, phantom = 0, inflight = 0;
    try (ResultSet rs = db.query("sql", "SELECT expand(vectorNeighbors('V[emb]', ?, 10))", vvec(id))) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        pos++;
        final RID rid = r.getIdentity().isPresent() ? r.getIdentity().get().getIdentity() : (RID) ((Identifiable) r.getProperty("@rid")).getIdentity();
        if (!seen.add(rid))
          dup++;
        if (rid.equals(want) && rank < 0)
          rank = pos;
        if (!vCommitted.containsKey(rid)) {
          // committed by the writer and not yet published (the writer publishes after commit() returns)?
          boolean ok = false;
          try {
            final Document d = db.lookupByRID(rid, true).asDocument();
            final long did = d.getLong("id");
            // a stream record the writer committed at or after the count this check read before its query
            ok = did >= 2_000_000_000L && (did - 2_000_000_000L) >= (publishedBefore < 0 ? 0 : publishedBefore);
            if (!ok) {
              // the writer may have published it between our check and the lookup
              ok = vCommitted.containsKey(rid);
            }
          } catch (final Exception e) {
            ok = false;
          }
          if (ok)
            inflight++;
          else
            phantom++;
        }
      }
    }
    return new int[] { rank, pos, dup, phantom, inflight };
  }

  static boolean vSelf(final long id, final RID want) {
    return vCheck(id, want, -1)[0] > 0;
  }

  static void vectorWriter() {
    try {
      while (!stop.get()) {
        final long s0 = now();
        final long s = committedStream.get();
        final long id = 2_000_000_000L + s;
        try {
          final RID[] out = new RID[1];
          db.transaction(() -> {
            final MutableDocument d = db.newDocument("V").set("id", id).set("emb", vvec(id));
            d.save();
            out[0] = d.getIdentity();
          }, false, 0);
          streamRids.set((int) s, out[0]);
          vCommitted.put(out[0], id);
          committedStream.set(s + 1);
          writerRec.add(s0, now() - s0, 0);
        } catch (final Exception e) {
          writerFailures.incrementAndGet();
          writerFailureMsgs.add(String.format("+%.3f s %s", s0 / 1e9, e));
          writerRec.add(s0, now() - s0, 9);
        }
        Thread.sleep(VECTOR_WRITER_PAUSE_MS);
      }
    } catch (final Throwable t) {
      writerError = t.toString();
      t.printStackTrace();
    }
  }

  static void vectorReader() {
    final SplittableRandom r = new SplittableRandom(11);
    long op = 0;
    while (!stop.get()) {
      final int t = (int) (op % 2);
      final long s0 = now();
      boolean ok;
      String detail = null;
      try {
        final long pub = committedStream.get();
        final int[] res;
        long which;
        if (t == 0) {
          final int i = r.nextInt(n);
          which = i;
          res = vCheck(i, staticRids[i], pub);
        } else if (pub == 0) {
          res = new int[] { 1, 10, 0, 0, 0 };
          which = -1;
        } else {
          final long s = r.nextLong(pub);
          which = 2_000_000_000L + s;
          res = vCheck(which, streamRids.get((int) s), pub);
        }
        vChecked.incrementAndGet();
        ok = res[0] > 0 && res[2] == 0 && res[3] == 0;
        if (res[0] > 1)
          vNotFirst.incrementAndGet();
        if (res[1] < 10)
          vShort.incrementAndGet();
        vDup.addAndGet(res[2]);
        vPhantom.addAndGet(res[3]);
        vInFlight.addAndGet(res[4]);
        if (!ok) {
          detail = (t == 0 ? "static" : "stream") + " doc " + which + " (published below " + pub + "): rank " + res[0] + ", results " + res[1] + ", dup "
              + res[2] + ", phantom " + res[3];
          vWrongEv.add(new long[] { s0, t, t == 0 ? which : which - 2_000_000_000L, pub, res[0] });
        }
      } catch (final Exception e) {
        ok = false;
        detail = "exception " + e;
      }
      readerRec.add(s0, now() - s0, ok ? t : 8);
      if (!ok) {
        wrongCount.incrementAndGet();
        if (wrong.size() < 200)
          wrong.add(String.format("+%.3f s op %d: %s", s0 / 1e9, t, detail));
      }
      op++;
      LockSupport.parkNanos(20_000);
    }
  }

  static final String[] V_STATS = { "totalVectors", "activeVectors", "deletedVectors", "graphState", "graphNodeCount", "mutationsSinceRebuild",
      "effectiveMutationsThreshold", "asyncRebuildInProgress", "rebuildSnapshotGeneration", "deltaVectorsCount", "unreachableGraphNodes",
      "mutablePages", "compactedPages", "compactionCount", "compactionBlockedBySharedIds", "recordsLeftOutBySharedIds" };

  static Map<String, Long> vStats() {
    final TypeIndex t = (TypeIndex) db.getSchema().getIndexByName(idxName);
    return ((IndexInternal) t.getIndexesOnBuckets()[0]).getStats();
  }

  static String vStatsLine() {
    try {
      final Map<String, Long> m = vStats();
      final StringBuilder sb = new StringBuilder();
      for (final String k : V_STATS)
        if (m.containsKey(k))
          sb.append(k).append('=').append(m.get(k)).append(' ');
      return sb.toString().trim();
    } catch (final Exception e) {
      return "stats: " + e;
    }
  }

  static void vectorMonitor() {
    long lastGen = -1, lastAsync = -1, lastNodes = -1, lastPages = -1, maxDelta = 0;
    while (!stop.get()) {
      try {
        final Map<String, Long> m = vStats();
        final long gen = m.getOrDefault("rebuildSnapshotGeneration", -1L), as = m.getOrDefault("asyncRebuildInProgress", -1L),
            nodes = m.getOrDefault("graphNodeCount", -1L), pages = m.getOrDefault("mutablePages", -1L), delta = m.getOrDefault("deltaVectorsCount", 0L);
        maxDelta = Math.max(maxDelta, delta);
        final long cc = m.getOrDefault("compactionCount", -1L);
        if (vCompactEv.isEmpty() || vCompactEv.get(vCompactEv.size() - 1)[1] != cc)
          vCompactEv.add(new long[] { now(), cc });
        if (gen != lastGen || as != lastAsync || nodes != lastNodes || pages < lastPages) {
          vMonitor.add(String.format("+%.3f s gen %d async %d graphNodes %d mutablePages %d delta %d (max delta since last line %d) total %d active %d",
              now() / 1e9, gen, as, nodes, pages, delta, maxDelta, m.getOrDefault("totalVectors", -1L), m.getOrDefault("activeVectors", -1L)));
          maxDelta = 0;
        }
        lastGen = gen;
        lastAsync = as;
        lastNodes = nodes;
        lastPages = pages;
      } catch (final Exception e) {
        vMonitor.add(String.format("+%.3f s stats exception %s", now() / 1e9, e));
      }
      try {
        Thread.sleep(100);
      } catch (final InterruptedException e) {
        return;
      }
    }
  }

  /** per episode: the wrong answers' window against the compaction, static vs stream, and which stream documents went missing */
  static void vWrongWindows() {
    System.out.println("WRONG-ANSWER WINDOWS (every wrong answer of the reader, by the episode it started in):");
    System.out.println("  compactionCount changes seen by the monitor: " + vCompactEv.stream().map(e -> String.format("+%.3f s -> %d", e[0] / 1e9, e[1])).toList());
    synchronized (vWrongEv) {
      for (int i = 0; i < EPS.size(); i++) {
        final long[] ep = EPS.get(i);
        long cnt = 0, st = 0, sm = 0, first = Long.MAX_VALUE, last = Long.MIN_VALUE, minS = Long.MAX_VALUE, maxS = Long.MIN_VALUE, pubAtFirst = -1;
        final HashSet<Long> distinct = new HashSet<>();
        for (final long[] w : vWrongEv) {
          if (w[0] < ep[0] || w[0] >= ep[3])
            continue;
          cnt++;
          if (w[1] == 0)
            st++;
          else {
            sm++;
            distinct.add(w[2]);
            minS = Math.min(minS, w[2]);
            maxS = Math.max(maxS, w[2]);
          }
          if (w[0] < first) {
            first = w[0];
            pubAtFirst = w[3];
          }
          last = Math.max(last, w[0]);
        }
        if (cnt == 0) {
          System.out.printf("  EPISODE %d: no wrong answers%n", i);
          continue;
        }
        final String rel = ep[1] >= 0 ? String.format("first at %+.1f ms, last at %+.1f ms from compaction start (compaction ends at %+.1f ms)", (first - ep[1]) / 1e6,
            (last - ep[1]) / 1e6, (ep[2] - ep[1]) / 1e6) : String.format("first at +%.3f s, last at +%.3f s", first / 1e9, last / 1e9);
        System.out.printf("  EPISODE %d: %d wrong (static %d, stream %d; %d distinct stream docs, s %d..%d, published %d at the first); %s%n", i, cnt, st, sm,
            distinct.size(), sm > 0 ? minS : -1, sm > 0 ? maxS : -1, pubAtFirst, rel);
      }
    }
  }

  static String finalCheckVector() {
    final long c = committedStream.get();
    final long count = db.countType("V", false);
    long staticMiss = 0, streamMiss = 0, notFirst = 0, dup = 0, phantom = 0;
    final List<String> samples = new ArrayList<>();
    final SplittableRandom r = new SplittableRandom(99);
    for (int q = 0; q < 5000; q++) {
      final int i = r.nextInt(n);
      final int[] res = vCheck(i, staticRids[i], c);
      if (res[0] < 0) {
        staticMiss++;
        if (samples.size() < 5)
          samples.add("static " + i);
      }
      if (res[0] > 1)
        notFirst++;
      dup += res[2];
      phantom += res[3];
    }
    // EVERY stream document committed during the run (these are the writes concurrent with the compactions)
    for (long s = 0; s < c; s++) {
      final int[] res = vCheck(2_000_000_000L + s, streamRids.get((int) s), c);
      if (res[0] < 0) {
        streamMiss++;
        if (samples.size() < 10)
          samples.add("stream " + s);
      }
      if (res[0] > 1)
        notFirst++;
      dup += res[2];
      phantom += res[3];
    }
    final Map<String, Long> st = vStats();
    final long ce = ((IndexInternal) ((TypeIndex) db.getSchema().getIndexByName(idxName)).getIndexesOnBuckets()[0]).countEntries();
    return String.format("records %,d (model %,d); index countEntries %,d activeVectors %,d totalVectors %,d; self top-10 misses: static %d of 5,000 sampled, "
            + "stream %d of ALL %,d; own RID present but not first %d; duplicate RIDs %d; phantom RIDs %d %s; stats %s", count, n + c, ce,
        st.getOrDefault("activeVectors", -1L), st.getOrDefault("totalVectors", -1L), staticMiss, streamMiss, c, notFirst, dup, phantom, samples, vStatsLine());
  }

  // ======================= common =======================

  static String finalCheck() {
    final long s = now();
    final String r = kind.startsWith("lsm") ? finalCheckLsm() : kind.equals("vector") ? finalCheckVector() : finalCheckSparse();
    return r + String.format(" [%.1f s]", (now() - s) / 1e9);
  }

  static String indexState() {
    try {
      final TypeIndex t = (TypeIndex) db.getSchema().getIndexByName(idxName);
      final IndexInternal b = t.getIndexesOnBuckets()[0];
      if (b instanceof LSMTreeIndex l) {
        final LSMTreeIndexMutable m = l.getMutableIndex();
        final LSMTreeIndexCompacted sub = m.getSubIndex();
        return String.format("mutable file %s pages %d, compacted %s", m.getName(), m.getTotalPages(),
            sub == null ? "none" : sub.getName() + " pages " + sub.getTotalPages() + " series " + sub.getSeriesCount());
      }
      if (kind.equals("vector"))
        return vStatsLine();
      return b.getClass().getSimpleName() + " stats " + b.getStats();
    } catch (final Exception e) {
      return "state: " + e;
    }
  }

  static void report(final String who, final Rec rec, final long[] ep) {
    final int size = rec.size; // threads have stopped
    final String[] phases = ep[1] < 0 ? new String[] { "ctl" } : new String[] { "before", "during", "after" };
    final long[][] bounds = ep[1] < 0 ? new long[][] { { ep[0], ep[3] } } : new long[][] { { ep[0], ep[1] }, { ep[1], ep[2] }, { ep[2], ep[3] } };
    double p50Before = -1;
    for (int p = 0; p < phases.length; p++) {
      final long lo = bounds[p][0], hi = bounds[p][1];
      int cnt = 0, bad = 0;
      long maxNs = 0, maxAt = 0;
      final long[] d = new long[size];
      for (int i = 0; i < size; i++) {
        // an op belongs to the phase it STARTED in, except that an op started before a compaction and still running when
        // it started counts in "during" (it is the one the compaction blocked)
        long st = rec.start[i];
        final long end = st + rec.dur[i];
        boolean in = st >= lo && st < hi;
        if (phases[p].equals("during") && st < lo && end > lo && st >= bounds[0][0])
          in = true;
        if (phases[p].equals("before") && end > hi)
          in = false;
        if (!in)
          continue;
        d[cnt++] = rec.dur[i];
        if (rec.type[i] >= 8)
          bad++;
        if (rec.dur[i] > maxNs) {
          maxNs = rec.dur[i];
          maxAt = st;
        }
      }
      final long[] s = Arrays.copyOf(d, cnt);
      Arrays.sort(s);
      final double secs = (hi - lo) / 1e9;
      if (cnt == 0) {
        System.out.printf("  %-6s %-6s %8s ops%n", who, phases[p], 0);
        continue;
      }
      final double p50 = s[cnt / 2] / 1e3;
      if (phases[p].equals("before") || phases[p].equals("ctl"))
        p50Before = p50;
      final String rel = ep[1] < 0 ? String.format("at +%.3f s", maxAt / 1e9) : String.format("starting %+.1f ms from compaction start", (maxAt - ep[1]) / 1e6);
      System.out.printf("  %-6s %-6s %8d ops %8.0f ops/s  p50 %8.1f us  p99 %8.1f  p99.9 %9.1f  max %10.1f us (%s)%s%s%s%n", who, phases[p], cnt,
          cnt / secs, p50, s[(int) (cnt * 0.99)] / 1e3, s[Math.min(cnt - 1, (int) (cnt * 0.999))] / 1e3, maxNs / 1e3, rel,
          p50Before > 0 ? String.format("  max/p50(before) %.0fx", maxNs / 1e3 / p50Before) : "", bad > 0 ? "  FAILED/WRONG " + bad : "",
          gcOverlap(maxAt, maxAt + maxNs));
    }
  }

  static String gcOverlap(final long s, final long e) {
    double ms = 0;
    synchronized (gcEvents) {
      for (final long[] g : gcEvents)
        if (g[0] < e && g[0] + g[1] > s)
          ms += Math.min(e, g[0] + g[1]) / 1e6 - Math.max(s, g[0]) / 1e6;
    }
    return ms > 0 ? String.format("  [GC pause overlap %.1f ms]", ms) : "";
  }

  static void timeline(final PrintWriter tl, final int i, final String name, final long[] ep) {
    final long bin = 50_000_000L;
    final long from = ep[0], to = ep[3], cs = ep[1], ce = ep[2];
    final int nb = (int) ((to - from) / bin) + 1;
    final int[] rn = new int[nb], wn = new int[nb];
    final long[] rmax = new long[nb], wmax = new long[nb];
    final double[] gc = new double[nb];
    for (int k = 0; k < readerRec.size; k++) {
      final long st = readerRec.start[k];
      if (st < from || st >= to)
        continue;
      final int b = (int) ((st - from) / bin);
      rn[b]++;
      rmax[b] = Math.max(rmax[b], readerRec.dur[k]);
    }
    for (int k = 0; k < writerRec.size; k++) {
      final long st = writerRec.start[k];
      if (st < from || st >= to)
        continue;
      final int b = (int) ((st - from) / bin);
      wn[b]++;
      wmax[b] = Math.max(wmax[b], writerRec.dur[k]);
    }
    synchronized (gcEvents) {
      for (final long[] g : gcEvents) {
        if (g[0] < from || g[0] >= to)
          continue;
        gc[(int) ((g[0] - from) / bin)] += g[1] / 1e6;
      }
    }
    for (int b = 0; b < nb; b++) {
      final long t = from + b * bin;
      tl.printf("%d\t%s\t%d\t%d\t%d\t%.1f\t%d\t%.1f\t%.1f%n", i, name, (t - cs) / 1_000_000, (t + bin > cs && t < ce) ? 1 : 0, rn[b], rmax[b] / 1e3, wn[b],
          wmax[b] / 1e3, gc[b]);
    }
  }

  static String cgPressure() {
    try {
      for (final String l : Files.readAllLines(Path.of("/sys/fs/cgroup/memory.pressure")))
        if (l.startsWith("some"))
          return l.substring(l.indexOf("total=") + 6) + " us";
    } catch (final Exception e) {
      return "n/a";
    }
    return "n/a";
  }

  static void installGcListener() {
    for (final GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
      if (!(gc instanceof NotificationEmitter em))
        continue;
      em.addNotificationListener((notification, handback) -> {
        if (!notification.getType().equals(GarbageCollectionNotificationInfo.GARBAGE_COLLECTION_NOTIFICATION))
          return;
        final GarbageCollectionNotificationInfo info = GarbageCollectionNotificationInfo.from((CompositeData) notification.getUserData());
        final long startMs = info.getGcInfo().getStartTime();
        final long durMs = info.getGcInfo().getDuration();
        // only stop-the-world pauses matter here; concurrent cycles are reported by their own beans and skipped
        if (info.getGcName().contains("Concurrent") || info.getGcName().contains("Cycles"))
          return;
        gcEvents.add(new long[] { (startMs - t0UptimeMs) * 1_000_000L, Math.max(durMs, 0) * 1_000_000L });
        gcNames.add(info.getGcName() + " " + info.getGcAction() + " " + durMs + " ms");
      }, null, null);
    }
  }
}
