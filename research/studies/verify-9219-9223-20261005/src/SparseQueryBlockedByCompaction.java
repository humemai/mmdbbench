import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * A sparse-vector query that starts while COMPACT INDEX runs on its index waits for the whole compaction.
 *
 * Two types, each with an LSM_SPARSE_VECTOR index: D (200,000 documents) and E (20,000). One thread runs
 * vector.sparseNeighbors top-10 queries on D in a loop the whole time. The main thread adds 30,000 documents to D (40
 * postings each, so one automatic memtable flush and a second segment) and runs COMPACT INDEX on D, then does the same on
 * E (the control: a compaction of another index). Printed: the query
 * latency before any compaction, and the longest query on D that overlapped each compaction.
 *
 *   java -cp 'lib/*:.' SparseQueryBlockedByCompaction <dbDir>
 */
public class SparseQueryBlockedByCompaction {
  static final int DIMS = 30_000, NNZ = 40;

  static long mix(long z) { // splitmix64 finalizer: unrelated streams for neighbouring ids
    z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
    z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
    return z ^ (z >>> 31);
  }

  static int[] tokens(final long id) {
    final SplittableRandom r = new SplittableRandom(mix(id));
    final TreeSet<Integer> s = new TreeSet<>();
    while (s.size() < NNZ) {
      final double u = r.nextDouble();
      s.add((int) (DIMS * u * u));
    }
    return s.stream().mapToInt(Integer::intValue).toArray();
  }

  static float[] weights(final long id) {
    final SplittableRandom r = new SplittableRandom(mix(id + 0x5DEECE66DL));
    final float[] w = new float[NNZ];
    for (int i = 0; i < NNZ; i++)
      w[i] = (float) (0.05 + 3 * r.nextDouble());
    return w;
  }

  static void load(final Database db, final String type, final long from, final long to) {
    for (long b = from; b < to; b += 500) {
      final long fb = b;
      db.transaction(() -> {
        for (long id = fb; id < Math.min(to, fb + 500); id++)
          db.newDocument(type).set("id", id).set("tokens", tokens(id)).set("weights", weights(id)).save();
      });
    }
  }

  static void compact(final Database db, final String index) {
    db.command("sql", "COMPACT INDEX `" + index + "`").close();
  }

  public static void main(final String[] a) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    final Database db = f.create();
    for (final String t : List.of("D", "E")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t + " BUCKETS 1");
      db.command("sql", "CREATE PROPERTY " + t + ".id LONG");
      db.command("sql", "CREATE PROPERTY " + t + ".tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY " + t + ".weights ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON " + t + " (tokens, weights) LSM_SPARSE_VECTOR METADATA { \"dimensions\": " + DIMS + " }");
    }
    load(db, "D", 0, 200_000);
    load(db, "E", 0, 20_000);
    compact(db, "D[tokens,weights]");
    compact(db, "E[tokens,weights]");

    // the query thread: (start ns, duration ns) of every query on D
    final List<long[]> queries = Collections.synchronizedList(new ArrayList<>());
    final AtomicBoolean stop = new AtomicBoolean();
    final Thread reader = new Thread(() -> {
      final SplittableRandom r = new SplittableRandom(11);
      while (!stop.get()) {
        final long id = r.nextLong(200_000);
        final long s = System.nanoTime();
        try (ResultSet rs = db.query("sql", "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))", "D[tokens,weights]", tokens(id),
            weights(id), 10)) {
          while (rs.hasNext())
            rs.next();
        }
        queries.add(new long[] { s, System.nanoTime() - s });
      }
    });
    reader.start();
    Thread.sleep(3000);
    final long baselineEnd = System.nanoTime();

    final String[][] runs = { { "D", "COMPACT INDEX on D (the index being queried)" }, { "E", "COMPACT INDEX on E (another index, control)" } };
    final List<String> lines = new ArrayList<>();
    long next = 200_000;
    for (final String[] run : runs) {
      load(db, run[0], next, next + 30_000); // a second segment to merge, and a memtable to flush
      next += 30_000;
      Thread.sleep(1000);
      final long cs = System.nanoTime();
      compact(db, run[0] + "[tokens,weights]");
      final long ce = System.nanoTime();
      Thread.sleep(1000);
      long longest = 0;
      int overlapping = 0;
      synchronized (queries) {
        for (final long[] q : queries)
          if (q[0] < ce && q[0] + q[1] > cs) {
            overlapping++;
            longest = Math.max(longest, q[1]);
          }
      }
      lines.add(String.format("%s: compaction %.0f ms; %d queries overlapped it, the longest took %.1f ms", run[1], (ce - cs) / 1e6,
          overlapping, longest / 1e6));
    }
    stop.set(true);
    reader.join();

    final long[] before;
    synchronized (queries) {
      before = queries.stream().filter(q -> q[0] + q[1] <= baselineEnd).mapToLong(q -> q[1]).sorted().toArray();
    }
    System.out.printf("queries on D before any compaction: %d, median %.1f ms, max %.1f ms%n", before.length, before[before.length / 2] / 1e6,
        before[before.length - 1] / 1e6);
    lines.forEach(System.out::println);
    db.close();
  }
}
