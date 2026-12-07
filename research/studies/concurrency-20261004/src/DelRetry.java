import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.exception.NeedRetryException;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Concurrent vertex deletes: T threads (1-4) each delete their OWN vertices, one per transaction, and we count the
 * commit attempts that fail with a retryable exception, under three retry policies, on five layouts. Follow-up of
 * perf-profile-scaling-20261004/src/DelConflict.java (same delete, same one-incoming-edge victims).
 * Arms (layouts), each victim has exactly one incoming KNOWS edge from a hub unless noted:
 *   noedge        victims without edges, created interleaved (thread j % T): records share pages, nothing else.
 *   random-hub    the sweep's shape: victims interleaved, hub drawn at random from a pool of 250*T hubs every
 *                 thread uses (two threads can share a hub, i.e. the same out-edge segment record).
 *   private-hub   victims interleaved, but thread t only uses hubs h with h % 4 == t (250 hubs): no record is touched
 *                 by two threads; hubs were created interleaved, so their out-edge segments share pages.
 *   bucket        the documented practice for concurrent writers (one bucket per writer thread): type PersonB with 4
 *                 buckets; thread t's hubs and victims are saved into PersonB_t, so their in/out edge segments live in
 *                 PersonB_t_in_edges / PersonB_t_out_edges (edges stay in one KNOWSB type, round-robin buckets).
 *   separate      control: thread t has its own vertex type PersonS{t}, edge type KNOWSS{t} and hubs: no file shared.
 * Hub degree is about 10 at the start of every run in every arm (2,500 victims per thread over 250 hubs).
 * Modes: immediate (begin/delete/commit, retry at once, up to 5,000 attempts, as DelConflict did),
 *        engine3 (database.transaction(block, false, 3): the default arcadedb.txRetries, with the engine's backoff),
 *        engine100 (database.transaction(block, false, 100), like the docs' COMMIT RETRY 100).
 * args: db perThread threads(csv) arms(csv) modes(csv) rotation
 */
public class DelRetry {
  static Database db;
  static final int HUBS = 1000;
  static final RID[] sharedHubs = new RID[HUBS];      // type Person, created interleaved
  static final RID[][] bucketHubs = new RID[4][250];  // type PersonB, bucket PersonB_t
  static final RID[][] sepHubs = new RID[4][250];     // type PersonS{t}
  static long nextId = 10_000_000L;

  public static void main(String[] a) throws Exception {
    int per = Integer.parseInt(a[1]);
    int[] threadsList = Arrays.stream(a[2].split(",")).mapToInt(Integer::parseInt).toArray();
    String[] arms = a[3].split(","), modes = a[4].split(",");
    int rot = Integer.parseInt(a[5]);
    System.out.printf("ENGINE %s JVM %s cores %d%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"),
        Runtime.getRuntime().availableProcessors());
    db = new DatabaseFactory(a[0]).create();
    db.command("sql", "CREATE VERTEX TYPE Person");
    db.command("sql", "CREATE PROPERTY Person.id LONG");
    db.command("sql", "CREATE INDEX ON Person (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWS");
    db.command("sql", "CREATE PROPERTY KNOWS.since INTEGER");
    db.command("sql", "CREATE VERTEX TYPE PersonB BUCKETS 4");
    db.command("sql", "CREATE PROPERTY PersonB.id LONG");
    db.command("sql", "CREATE INDEX ON PersonB (id) UNIQUE");
    db.command("sql", "CREATE EDGE TYPE KNOWSB BUCKETS 4");
    for (int t = 0; t < 4; t++) {
      db.command("sql", "CREATE VERTEX TYPE PersonS" + t);
      db.command("sql", "CREATE PROPERTY PersonS" + t + ".id LONG");
      db.command("sql", "CREATE INDEX ON PersonS" + t + " (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE KNOWSS" + t);
    }
    db.begin();
    for (int h = 0; h < HUBS; h++) sharedHubs[h] = vertex("Person", null);
    for (int i = 0; i < 250; i++)
      for (int t = 0; t < 4; t++) {
        bucketHubs[t][i] = vertex("PersonB", "PersonB_" + t);
        sepHubs[t][i] = vertex("PersonS" + t, null);
      }
    db.commit();
    System.out.printf("BUCKETS PersonB=%s KNOWSB=%s%n", db.getSchema().getType("PersonB").getBuckets(false).stream().map(b -> b.getName()).toList(),
        db.getSchema().getType("KNOWSB").getBuckets(false).stream().map(b -> b.getName()).toList());

    for (int mi = 0; mi < modes.length; mi++)
      for (int ai = 0; ai < arms.length; ai++) {
        int k = (rot + mi + ai) % threadsList.length;
        for (int j = 0; j < threadsList.length; j++)
          run(arms[ai], modes[mi], threadsList[(k + j) % threadsList.length], per);
      }
    db.close();
  }

  static RID vertex(String type, String bucket) {
    MutableVertex v = db.newVertex(type).set("id", nextId++).set("name", "v" + nextId).set("age", 33);
    if (bucket == null) v.save(); else v.save(bucket);
    return v.getIdentity();
  }

  /** victims[t][i]: created in one setup thread, interleaved by thread, 1,000 per transaction. */
  static RID[][] setup(String arm, int T, int per) {
    RID[][] victims = new RID[T][per];
    SplittableRandom r = new SplittableRandom(5 + T);
    db.begin();
    int n = 0;
    for (int i = 0; i < per; i++)
      for (int t = 0; t < T; t++) {
        switch (arm) {
          case "noedge" -> victims[t][i] = vertex("Person", null);
          case "random-hub" -> {
            victims[t][i] = vertex("Person", null);
            sharedHubs[r.nextInt(250 * T)].asVertex().newEdge("KNOWS", victims[t][i], "since", 2026);
          }
          case "private-hub" -> {
            victims[t][i] = vertex("Person", null);
            sharedHubs[4 * r.nextInt(250) + t].asVertex().newEdge("KNOWS", victims[t][i], "since", 2026);
          }
          case "bucket" -> {
            victims[t][i] = vertex("PersonB", "PersonB_" + t);
            bucketHubs[t][r.nextInt(250)].asVertex().newEdge("KNOWSB", victims[t][i], "since", 2026);
          }
          case "separate" -> {
            victims[t][i] = vertex("PersonS" + t, null);
            sepHubs[t][r.nextInt(250)].asVertex().newEdge("KNOWSS" + t, victims[t][i], "since", 2026);
          }
          default -> throw new IllegalArgumentException(arm);
        }
        if (++n % 1000 == 0) { db.commit(); db.begin(); }
      }
    db.commit();
    return victims;
  }

  static void run(String arm, String mode, int T, int per) throws Exception {
    RID[][] victims = setup(arm, T, per);
    // where the victims' own in-edge segments are: bucket names of the head chunks (one sample per thread)
    StringBuilder seg = new StringBuilder();
    if (!arm.equals("noedge"))
      for (int t = 0; t < T; t++) {
        RID h = ((com.arcadedb.graph.VertexInternal) victims[t][0].asVertex()).getInEdgesHeadChunk();
        seg.append(String.format("t%d:%s(%s) ", t, h, db.getSchema().getBucketById(h.getBucketId()).getName()));
      }
    AtomicLong failed = new AtomicLong(), gaveUp = new AtomicLong(), slept = new AtomicLong();
    AtomicInteger maxStreak = new AtomicInteger();
    long[] streakHist = new long[8]; // 0, 1, 2, 3-4, 5-9, 10-99, 100-999, 1000+
    Map<String, Integer> why = new ConcurrentHashMap<>();
    double[] lat = new double[T * per];
    var s0 = PageManager.INSTANCE.getStats();
    ExecutorService ex = Executors.newFixedThreadPool(T);
    List<Future<?>> fs = new ArrayList<>();
    long start = System.nanoTime();
    for (int t = 0; t < T; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> {
        int[] attempts = new int[1];
        for (int i = 0; i < per; i++) {
          RID rid = victims[tt][i];
          long s = System.nanoTime();
          int fails;
          boolean ok = true;
          if (mode.equals("immediate")) {
            fails = 0;
            while (true) {
              db.begin();
              try {
                db.lookupByRID(rid, true).delete();
                db.commit();
                break;
              } catch (NeedRetryException e) {
                if (db.isTransactionActive()) db.rollback();
                fails++;
                note(why, e);
                if (fails >= 5000) { ok = false; break; }
              }
            }
          } else {
            int max = mode.equals("engine3") ? 3 : 100;
            attempts[0] = 0;
            try {
              db.transaction(() -> {
                attempts[0]++;
                db.lookupByRID(rid, true).delete();
              }, false, max, null, e -> note(why, e));
            } catch (NeedRetryException e) {
              ok = false;
            }
            fails = ok ? attempts[0] - 1 : attempts[0];
          }
          lat[tt * per + i] = (System.nanoTime() - s) / 1e3;
          failed.addAndGet(fails);
          if (!ok) gaveUp.incrementAndGet();
          else synchronized (streakHist) { streakHist[bin(fails)]++; }
          maxStreak.accumulateAndGet(fails, Math::max);
        }
        return null;
      }));
    }
    try {
      for (Future<?> f : fs) f.get();
    } finally {
      ex.shutdownNow();
    }
    double wall = (System.nanoTime() - start) / 1e9;
    var s1 = PageManager.INSTANCE.getStats();
    Arrays.sort(lat);
    long deletes = (long) T * per, ok = deletes - gaveUp.get();
    // the engine3 error callback also runs once more after the last attempt; count WHY from callbacks only as a breakdown
    System.out.printf("RES arm=%s mode=%s threads=%d deletes=%d gave_up=%d failed_attempts=%d per_delete=%.3f failed_share_of_attempts=%.1f%% "
            + "longest_streak=%d deletes/s=%.0f p50_us=%.0f p99_us=%.0f max_ms=%.1f streak_hist[0,1,2,3-4,5-9,10-99,100-999,1000+]=%s "
            + "stats_cme=%d stats_slot_merges=%d stats_edge_append_merges=%d stats_declined_by_coverage=%d%n",
        arm, mode, T, deletes, gaveUp.get(), failed.get(), failed.get() / (double) deletes,
        100.0 * failed.get() / (failed.get() + ok), maxStreak.get(), deletes / wall, lat[lat.length / 2], lat[(int) (lat.length * 0.99)],
        lat[lat.length - 1] / 1e3, Arrays.toString(streakHist), s1.concurrentModificationExceptions - s0.concurrentModificationExceptions,
        s1.txPageSlotMerges - s0.txPageSlotMerges, s1.edgeAppendMerges - s0.edgeAppendMerges,
        s1.mergesDeclinedByCoverage - s0.mergesDeclinedByCoverage);
    if (seg.length() > 0) System.out.printf("SEG arm=%s threads=%d first victim in-edge head chunk per thread: %s%n", arm, T, seg);
    why.entrySet().stream().sorted((x, y) -> y.getValue() - x.getValue()).limit(5)
        .forEach(e -> System.out.printf("WHY arm=%s mode=%s threads=%d %d x %s%n", arm, mode, T, e.getValue(), e.getKey()));
  }

  static int bin(int f) {
    return f <= 2 ? f : f <= 4 ? 3 : f <= 9 ? 4 : f <= 99 ? 5 : f <= 999 ? 6 : 7;
  }

  static void note(Map<String, Integer> why, Throwable e) {
    String m = String.valueOf(e.getMessage()).replaceAll("[0-9]+", "N");
    // keep the file kind, drop the rest
    int i = m.indexOf("in file '");
    String key = e.getClass().getSimpleName() + ": " + (i >= 0 ? m.substring(i, Math.min(m.length(), m.indexOf('\'', i + 9) + 1)) : (m.length() > 140 ? m.substring(0, 140) : m));
    why.merge(key, 1, Integer::sum);
  }
}
