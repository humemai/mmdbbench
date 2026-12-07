import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;
import java.util.concurrent.*;

/**
 * RID-paginated reads (`SELECT ... FROM T WHERE @rid > <last> LIMIT n`), each page read to its end, the pattern of a
 * batch job walking a large type. Two modes on the same data:
 *   unclosed  every page is iterated until hasNext() is false, and the ResultSet is not closed
 *   closed    the same, inside try-with-resources
 * A page slower than STALL_S seconds ends the run and prints the producer-pool threads' states.
 *
 *   java ParallelScanLimitStall <dbPath> <nDocs> <pageSize> <mode: unclosed|closed>
 */
public class ParallelScanLimitStall {
  static final int STALL_S = 20;

  public static void main(String[] a) throws Exception {
    final String path = a[0];
    final int nDocs = Integer.parseInt(a[1]), pageSize = Integer.parseInt(a[2]);
    final boolean close = a[3].equals("closed");
    try (DatabaseFactory f = new DatabaseFactory(path)) {
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
          + ", java " + System.getProperty("java.version") + ", cores " + Runtime.getRuntime().availableProcessors()
          + ", parallelScan=" + db.getConfiguration().getValueAsBoolean(GlobalConfiguration.QUERY_PARALLEL_SCAN)
          + ", abandonedTimeout=" + db.getConfiguration().getValueAsLong(GlobalConfiguration.PARALLEL_SCAN_ABANDONED_TIMEOUT)
          + " ms, mode " + (close ? "closed" : "unclosed"));
      db.command("sql", "CREATE DOCUMENT TYPE Rating");
      db.begin();
      for (int i = 0; i < nDocs; i++) {
        db.newDocument("Rating").set("userId", (long) (i % 610), "movieId", (long) (i % 9742), "rating", (i % 10) / 2.0,
            "timestamp", 964_982_703L + i).save();
        if (i % 10_000 == 9_999) {
          db.commit();
          db.begin();
        }
      }
      db.commit();

      String last = "#-1:-1";
      int page = 0;
      long total = 0;
      final ExecutorService single = Executors.newSingleThreadExecutor(r -> {
        final Thread t = new Thread(r, "page-reader");
        t.setDaemon(true);
        return t;
      });
      while (true) {
        final String q = "SELECT @rid AS rid, userId, movieId, rating FROM Rating WHERE @rid > " + last + " LIMIT " + pageSize;
        final long t0 = System.nanoTime();
        final Future<Object[]> fut = single.submit(() -> {
          int n = 0;
          String lastRid = null;
          final ResultSet rs = db.query("sql", q);
          try {
            while (rs.hasNext()) {
              final Result r = rs.next();
              lastRid = r.getProperty("rid").toString();
              n++;
            }
          } finally {
            if (close)
              rs.close();
          }
          return new Object[] { n, lastRid };
        });
        final Object[] res;
        try {
          res = fut.get(STALL_S, TimeUnit.SECONDS);
        } catch (final TimeoutException e) {
          System.out.printf("RESULT page %d STALLED (> %d s) after %,d rows read%n", page + 1, STALL_S, total);
          for (final Map.Entry<Thread, StackTraceElement[]> t : Thread.getAllStackTraces().entrySet())
            if (t.getKey().getName().startsWith("ArcadeDB-ParallelScanProducer") || t.getKey().getName().equals("page-reader"))
              System.out.printf("  %s %s at %s%n", t.getKey().getName(), t.getKey().getState(),
                  t.getValue().length > 0 ? t.getValue()[0] : "-");
          System.exit(2);
          return;
        }
        final int n = (Integer) res[0];
        final double ms = (System.nanoTime() - t0) / 1e6;
        page++;
        total += n;
        System.out.printf("RESULT page %d: %,d rows in %.1f ms%n", page, n, ms);
        if (n < pageSize)
          break;
        last = (String) res[1];
      }
      System.out.printf("RESULT done: %d pages, %,d rows%n", page, total);
      single.shutdownNow();
      db.drop();
    }
    System.exit(0);
  }
}
