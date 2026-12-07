// REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.concurrent.atomic.*;

/** CountDuringCompaction DIR [SHARDS] [SECONDS]: one thread inserts 400-sample transactions into a TIMESERIES type and runs COMPACT TIMESERIES TYPE every third transaction; the main thread repeats SELECT count(*) FROM T (whole type) and, for a ts window of rows loaded before the thread started, SELECT count(*) WHERE ts window. Samples are only added, so the whole-type count must never go down and must stay between the rows committed before the query started and the rows committed after it ended (+ one transaction in flight). Prints how often it did not, and the worst deviations. */
public class CountDuringCompaction {
  public static void main(String[] a) throws Exception {
    final int shards = a.length > 1 ? Integer.parseInt(a[1]) : 1; final int secs = a.length > 2 ? Integer.parseInt(a[2]) : 15;
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version") + ", shards " + shards + ", " + secs + " s");
    DatabaseFactory f = new DatabaseFactory(a[0] + "/c"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE TIMESERIES TYPE T TIMESTAMP ts TAGS (host STRING) FIELDS (v DOUBLE) SHARDS " + shards);
    final long T0 = 1767225600000L;
    db.transaction(() -> { for (int i = 0; i < 3000; i++) db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = ?", T0 + i * 1000L, "h" + (i % 4), (double) (i % 50)); });
    final long STATIC = 3000, dyn = T0 + 10_000_000L;
    final AtomicBoolean stop = new AtomicBoolean(); final AtomicLong committed = new AtomicLong(STATIC); final AtomicReference<String> err = new AtomicReference<>();
    Thread w = new Thread(() -> { try { int k = 0; while (!stop.get()) { final int kk = k; db.transaction(() -> { for (int j = 0; j < 400; j++) db.command("sql", "INSERT INTO T SET ts = ?, host = ?, v = 1", dyn + (long) (kk * 400 + j) * 1000L, "h" + (j % 4)); }); committed.addAndGet(400); if (k % 3 == 2) db.command("sql", "COMPACT TIMESERIES TYPE T"); k++; } } catch (Throwable t) { err.set(t.toString()); } });
    w.start();
    long q = 0, below = 0, above = 0, dec = 0, prev = -1, worstBelow = 0, worstAbove = 0, winBad = 0, dynAbove = 0, dynBelow = 0, aggAbove = 0; String ex = "";
    final long end = System.nanoTime() + secs * 1_000_000_000L;
    while (System.nanoTime() < end) {
      final long lo = committed.get(); long c;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { c = ((Number) rs.next().getProperty("c")).longValue(); }
      final long hi = committed.get() + 400;
      if (c < lo) { below++; worstBelow = Math.max(worstBelow, lo - c); if (ex.length() < 200) ex += " [count " + c + " < committed-before " + lo + "]"; }
      if (c > hi) { above++; worstAbove = Math.max(worstAbove, c - hi); if (ex.length() < 200) ex += " [count " + c + " > committed-after+400 " + hi + "]"; }
      if (c < prev) dec++; prev = Math.max(prev, c); q++;
      if (q % 5 == 0) {
        final long lo2 = committed.get() - STATIC;
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE ts >= " + dyn)) { final long d = ((Number) rs.next().getProperty("c")).longValue(); final long hi2 = committed.get() - STATIC + 400; if (d > hi2) dynAbove++; if (d < lo2) dynBelow++; }
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(v) AS s FROM T WHERE ts >= " + dyn + " AND v >= 0")) { final long d = ((Number) rs.next().getProperty("c")).longValue(); final long hi2 = committed.get() - STATIC + 400; if (d > hi2) aggAbove++; }
      }
      if (q % 50 == 0) try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T WHERE ts >= " + T0 + " AND ts < " + (T0 + 3000_000L))) { if (((Number) rs.next().getProperty("c")).longValue() != STATIC) winBad++; }
    }
    stop.set(true); w.join();
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM T")) { System.out.println("final count " + rs.next().getProperty("c") + ", committed " + committed.get() + ", writer error " + err.get()); }
    System.out.println("queries " + q + ", below committed-before " + below + " (worst " + worstBelow + "), above committed-after+400 " + above + " (worst " + worstAbove + "), went down " + dec + ", static-window count wrong " + winBad + ex);
    System.out.println("windowed count WHERE ts >= dynamic start: above bound " + dynAbove + ", below bound " + dynBelow + "; count(*)+sum(v) with a field filter above bound " + aggAbove);
    db.close();
  }
}
