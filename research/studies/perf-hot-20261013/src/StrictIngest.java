import com.arcadedb.database.*;
import com.arcadedb.engine.WALFile;
import com.arcadedb.database.async.DatabaseAsyncExecutor;

import java.util.concurrent.atomic.AtomicLong;

/**
 * The docs lane's LineItem bulk load as the engine sees it: async executor createRecord, BUCKETS = writers, the executor's own
 * flush class (NO = the relaxed class, YES_NOMETADATA = the strict class, DECISIONS #90 / l1_tpc.py), then the l_shipdate index.
 *   java StrictIngest <dbPath> <rows> <NO|YES_NOMETADATA|YES_FULL> <writers> [commitEvery]
 * Rows are synthetic with the lane's ten columns and value shapes (two LONG keys, four DOUBLE, four short STRING).
 */
public class StrictIngest {
  public static void main(String[] a) throws Exception {
    final String path = a[0];
    final int rows = Integer.parseInt(a[1]);
    final WALFile.FlushType ft = WALFile.FlushType.valueOf(a[2]);
    final int writers = Integer.parseInt(a[3]);
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE LineItem BUCKETS " + writers);
      for (String[] c : new String[][] { {"l_orderkey", "LONG"}, {"l_partkey", "LONG"}, {"l_quantity", "DOUBLE"}, {"l_extendedprice", "DOUBLE"},
          {"l_discount", "DOUBLE"}, {"l_returnflag", "STRING"}, {"l_linestatus", "STRING"}, {"l_shipdate", "STRING"}, {"l_shipmode", "STRING"}, {"l_tax", "DOUBLE"} })
        db.command("sql", "CREATE PROPERTY LineItem." + c[0] + " " + c[1]);
      final DatabaseAsyncExecutor ex = db.async();
      ex.setParallelLevel(writers);
      if (a.length > 5) ex.setCommitEvery(Integer.parseInt(a[5]));
      ex.setTransactionSync(ft);
      final AtomicLong errors = new AtomicLong();
      ex.onError(e -> errors.incrementAndGet());
      final String[] flags = { "A", "N", "R" }, status = { "O", "F" }, modes = { "AIR", "MAIL", "RAIL", "SHIP", "TRUCK", "REG AIR", "FOB" };
      final long t0 = System.nanoTime();
      final java.util.SplittableRandom rnd = new java.util.SplittableRandom(42);
      for (int i = 0; i < rows; i++) {
        final MutableDocument d = db.newDocument("LineItem");
        d.set("l_orderkey", (long) (i / 4 + 1)).set("l_partkey", (long) rnd.nextInt(200_000)).set("l_quantity", (double) (1 + rnd.nextInt(50)))
            .set("l_extendedprice", 900.0 + rnd.nextInt(100_000) / 100.0).set("l_discount", rnd.nextInt(11) / 100.0)
            .set("l_returnflag", flags[rnd.nextInt(3)]).set("l_linestatus", status[rnd.nextInt(2)])
            .set("l_shipdate", "199" + (2 + rnd.nextInt(7)) + "-0" + (1 + rnd.nextInt(9)) + "-1" + rnd.nextInt(9))
            .set("l_shipmode", modes[rnd.nextInt(7)]).set("l_tax", rnd.nextInt(9) / 100.0);
        ex.createRecord(d, null);
      }
      ex.waitCompletion();
      final long t1 = System.nanoTime();
      db.command("sql", "CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE");
      final long t2 = System.nanoTime();
      final long n = db.countType("LineItem", false);
      System.out.printf("RESULT rows %d stored %d errors %d sync %s writers %d commitEvery %d ingest_s %.3f index_s %.3f total_s %.3f%n", rows, n, errors.get(), ft, writers,
          ex.getCommitEvery(), (t1 - t0) / 1e9, (t2 - t1) / 1e9, (t2 - t0) / 1e9);
      try (var rs = db.query("sql", "SELECT count(*) AS n, sum(l_orderkey) AS a, sum(l_partkey) AS b, sum(l_extendedprice) AS c, sum(l_tax) AS d FROM LineItem")) {
        System.out.println("CHECK " + rs.next().toJSON());
      }
      final StringBuilder ids = new StringBuilder();
      for (Thread t : Thread.getAllStackTraces().keySet())
        if (t.getName().startsWith("AsyncExecutor"))
          ids.append(t.getName()).append('=').append(t.threadId()).append(" slot ").append(t.threadId() % Math.max(1, Runtime.getRuntime().availableProcessors())).append("; ");
      System.out.println("THREADS pool " + com.arcadedb.GlobalConfiguration.TX_WAL_FILES.getValueAsInteger() + " " + ids);
      db.close();
    }
  }
}
