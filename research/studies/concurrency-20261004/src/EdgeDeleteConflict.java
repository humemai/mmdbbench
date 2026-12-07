import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.exception.ConcurrentModificationException;
import com.arcadedb.graph.MutableVertex;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;

/**
 * THREADS threads delete vertices that share no record: each thread deletes its own vertices, and each vertex has one
 * incoming edge from a hub that only that thread's vertices use. Every delete runs in database.transaction(...) with
 * the default retries (arcadedb.txRetries = 3, with the default backoff). Arms:
 *   edges          one bucket per type: the threads' vertices and hubs were created interleaved, so their edge list
 *                  segments share pages
 *   no-edges       control: the same vertices without edges (their records share pages too)
 *   edges-bucket   control: the same deletes, the vertex type has one bucket per thread and thread t's hubs and
 *                  vertices are saved in bucket t, so each thread's edge list segments are in their own files
 * args: dbPath verticesPerThread threads
 */
public class EdgeDeleteConflict {
  public static void main(String[] args) throws Exception {
    int n = Integer.parseInt(args[1]), threads = Integer.parseInt(args[2]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getVersion() + ", Java " + System.getProperty("java.version") + ", "
        + threads + " threads");
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String arm : new String[] { "edges", "no-edges", "edges-bucket" }) {
        String v = "V_" + arm.replace("-", "_"), e = "E_" + arm.replace("-", "_");
        db.command("sql", "CREATE VERTEX TYPE " + v + (arm.equals("edges-bucket") ? " BUCKETS " + threads : ""));
        db.command("sql", "CREATE EDGE TYPE " + e);
        RID[][] hubs = new RID[threads][100], victims = new RID[threads][n];
        db.transaction(() -> {
          for (int i = 0; i < 100; i++)
            for (int t = 0; t < threads; t++) hubs[t][i] = save(db, v, arm, t);
        });
        SplittableRandom r = new SplittableRandom(42);
        for (int start = 0; start < n; start += 500) {
          final int s = start;
          db.transaction(() -> {
            for (int i = s; i < Math.min(n, s + 500); i++)
              for (int t = 0; t < threads; t++) {
                victims[t][i] = save(db, v, arm, t);
                if (!arm.equals("no-edges"))
                  hubs[t][r.nextInt(100)].asVertex().newEdge(e, victims[t][i]);
              }
          });
        }
        AtomicLong attempts = new AtomicLong(), failedToCaller = new AtomicLong();
        var before = PageManager.INSTANCE.getStats();
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        List<Future<?>> futures = new ArrayList<>();
        for (int t = 0; t < threads; t++) {
          final int tt = t;
          futures.add(pool.submit(() -> {
            for (int i = 0; i < n; i++) {
              RID rid = victims[tt][i];
              try {
                db.transaction(() -> {
                  attempts.incrementAndGet();
                  db.lookupByRID(rid, true).delete();
                });
              } catch (ConcurrentModificationException ex) {
                failedToCaller.incrementAndGet();
              }
            }
          }));
        }
        for (Future<?> f : futures) f.get();
        pool.shutdown();
        var after = PageManager.INSTANCE.getStats();
        long deletes = (long) threads * n;
        System.out.printf("%-12s deletes=%d attempts=%d failed_to_caller=%d (%.1f%%) | page conflicts at commit=%d, rebased by the slot merge=%d, "
                + "by the edge-append merge=%d%n", arm, deletes, attempts.get(), failedToCaller.get(), 100.0 * failedToCaller.get() / deletes,
            after.concurrentModificationExceptions - before.concurrentModificationExceptions, after.txPageSlotMerges - before.txPageSlotMerges,
            after.edgeAppendMerges - before.edgeAppendMerges);
      }
    }
  }

  static RID save(Database db, String type, String arm, int thread) {
    MutableVertex v = db.newVertex(type);
    if (arm.equals("edges-bucket")) v.save(type + "_" + thread); else v.save();
    return v.getIdentity();
  }
}
