import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.atomic.*;

/**
 * Variant of SparseQueryMissesFlushedDocs (#9209, verification of PR #9219): the same writer and readers, plus a thread
 * that runs COMPACT INDEX on the index every 5 s (COMPACT INDEX starts with the same flush() since #8582), so the memtable
 * is also flushed by the compaction, not only automatically every 25,000 documents. Printed in addition: the number of
 * compactions and their durations.
 *
 * Original description:
 * A sparse-vector query that runs while the index flushes its memtable can miss committed documents.
 *
 * One LSM_SPARSE_VECTOR index on type D. Every document has 39 random dimensions below 30,000 plus one dimension that
 * only it has (30,000 + its id), 40 postings in all, so the memtable flushes on its own every 25,000 documents
 * (1,000,000 postings). A writer thread inserts one document per transaction for 40 s and, after each commit returns,
 * publishes the document's RID. Two reader threads query vector.sparseNeighbors with the one dimension only a published
 * document has, so that document must be in the answer, alternating between a RECENT document (one of the last 50
 * published, still in the memtable) and an OLD one (25,000 to 50,000 documents older, already in a segment; before 50,100
 * documents are published, recent ones only). Each miss prints the index stats right after it.
 *
 *   java -cp 'lib/*:.' SparseMissesDuringCompactIndex <dbDir>
 */
public class SparseMissesDuringCompactIndex {
  static final int DIMS = 1_000_000, SHARED_DIMS = 30_000, NNZ = 40;
  static final String INDEX = "D[tokens,weights]";

  static int[] tokens(final long id) {
    final SplittableRandom r = new SplittableRandom(id * 0x9E3779B97F4A7C15L);
    final TreeSet<Integer> s = new TreeSet<>();
    while (s.size() < NNZ - 1)
      s.add(r.nextInt(SHARED_DIMS));
    s.add(SHARED_DIMS + (int) id); // the dimension only this document has
    return s.stream().mapToInt(Integer::intValue).toArray();
  }

  static float[] weights() {
    final float[] w = new float[NNZ];
    Arrays.fill(w, 1f);
    return w;
  }

  static boolean found(final Database db, final long id, final RID rid) {
    try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", INDEX, new int[] { SHARED_DIMS + (int) id },
        new float[] { 1f }, 10)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        if (rid.equals(row.getProperty("@rid")))
          return true;
      }
    }
    return false;
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D BUCKETS 1");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.tokens ARRAY_OF_INTEGERS");
    db.command("sql", "CREATE PROPERTY D.weights ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON D (tokens, weights) LSM_SPARSE_VECTOR METADATA { \"dimensions\": " + DIMS + " }");
    final IndexInternal sparse = ((TypeIndex) db.getSchema().getIndexByName(INDEX)).getIndexesOnBuckets()[0];

    final RID[] rids = new RID[DIMS];
    final AtomicLong published = new AtomicLong();
    final AtomicBoolean stop = new AtomicBoolean();
    final long t0 = System.nanoTime();
    final Thread writer = new Thread(() -> {
      for (long id = 0; !stop.get() && id < DIMS - SHARED_DIMS; id++) {
        final long fid = id;
        final RID[] out = new RID[1];
        db.transaction(() -> {
          final MutableDocument d = db.newDocument("D").set("id", fid).set("tokens", tokens(fid)).set("weights", weights());
          d.save();
          out[0] = d.getIdentity();
        });
        rids[(int) id] = out[0];
        published.set(id + 1); // the commit has returned
      }
    });
    final AtomicLongArray queries = new AtomicLongArray(2), misses = new AtomicLongArray(2); // [recent, old]
    final List<String> missLines = Collections.synchronizedList(new ArrayList<>());
    final List<Thread> readers = new ArrayList<>();
    for (int t = 0; t < 2; t++) {
      final int seed = t;
      readers.add(new Thread(() -> {
        final SplittableRandom r = new SplittableRandom(seed);
        for (long n = 0; !stop.get(); n++) {
          final long c = published.get();
          if (c < 100)
            continue;
          final int kind = c < 50_100 ? 0 : (int) (n % 2); // 0 recent, 1 old
          final long id = kind == 0 ? c - 1 - r.nextInt(50) : c - 25_000 - r.nextInt(25_000);
          queries.incrementAndGet(kind);
          if (!found(db, id, rids[(int) id])) {
            misses.incrementAndGet(kind);
            final Map<String, Long> st = sparse.getStats();
            if (missLines.size() < 10)
              missLines.add(String.format("+%.3f s: %s document %d (%d published) not found; index stats then: memtablePostings %d, segmentCount %d",
                  (System.nanoTime() - t0) / 1e9, kind == 0 ? "recent" : "old", id, c, st.get("memtablePostings"), st.get("segmentCount")));
          }
        }
      }));
    }
    final List<Long> compactMs = Collections.synchronizedList(new ArrayList<>());
    final Thread compactor = new Thread(() -> {
      while (!stop.get()) {
        try {
          Thread.sleep(5_000);
        } catch (InterruptedException e) {
          return;
        }
        if (stop.get())
          return;
        final long s = System.nanoTime();
        db.command("sql", "COMPACT INDEX `" + INDEX + "`").close();
        compactMs.add((System.nanoTime() - s) / 1_000_000);
      }
    });
    writer.start();
    readers.forEach(Thread::start);
    compactor.start();
    Thread.sleep(40_000);
    stop.set(true);
    compactor.join();
    writer.join();
    for (final Thread t : readers)
      t.join();
    System.out.printf("%,d documents committed (%,d postings, %d automatic memtable flushes)%n", published.get(), published.get() * NNZ,
        published.get() * NNZ / 1_000_000);
    System.out.printf("recent documents: %,d queries, %d did not find the document%n", queries.get(0), misses.get(0));
    System.out.printf("old documents:    %,d queries, %d did not find the document%n", queries.get(1), misses.get(1));
    System.out.printf("COMPACT INDEX runs: %d, durations ms %s%n", compactMs.size(), compactMs);
    missLines.forEach(System.out::println);
    db.close();
  }
}
