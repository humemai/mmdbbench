import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.File;

/**
 * Delete 90% of N documents, then insert as many new ones, and measure how much of the freed space the new ones reuse.
 * The refill is the variable: all at once, or in chunks with idle time between them.
 *
 *   java BulkRefill <dbDir> <n> <random|contiguous> <chunks> <pauseMs> [reopen=yes|no] [gather=no|yes] [padChars=100]
 *
 * gather=yes calls LocalBucket.gatherPageStatistics() on every bucket of D before each chunk, and prints how many
 * pages the free-space map holds after it (read by reflection: a diagnostic, not an API).
 *
 * random     deletes every document whose id % 10 != 0, so every page keeps a tenth of its records
 * contiguous deletes the documents with id < 0.9 N, so nine tenths of the pages are emptied outright
 *
 * The database is closed and reopened between the delete and the refill, the shape of a purge in one job and a
 * reload in the next.
 */
public class BulkRefill {
  static String PAD = "x".repeat(100);

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]);
    final String shape = a[2];
    final int chunks = Integer.parseInt(a[3]);
    final long pauseMs = Long.parseLong(a[4]);
    final boolean reopen = a.length <= 5 || a[5].equals("yes");
    final boolean gather = a.length > 6 && a[6].equals("yes");
    if (a.length > 7)
      PAD = "x".repeat(Integer.parseInt(a[7]));
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", delete=" + shape + ", refill in " + chunks
        + " chunk(s), pause " + pauseMs + " ms, reopen " + reopen + ", gather " + gather + ", pad " + PAD.length() + " chars");
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE PROPERTY D.pad STRING");
    db.command("sql", "CREATE INDEX ON D (id) NOTUNIQUE");
    insert(db, 0, n, false);
    final double full = mb(dir);

    for (int lo = 0; lo < n; lo += 10_000) {
      final long from = lo, to = Math.min(n, lo + 10_000);
      final Database cur = db;
      final String where = shape.equals("random") ? "id >= ? AND id < ? AND id % 10 <> 0" : "id >= ? AND id < ? AND id < " + (n / 10 * 9);
      cur.transaction(() -> cur.command("sql", "DELETE FROM D WHERE " + where, from, to));
    }
    if (reopen) {
      db.close();
      db = f.open();
    }
    final long liveAfterDelete = count(db);
    final com.arcadedb.engine.LocalBucket b0 = (com.arcadedb.engine.LocalBucket) db.getSchema().getType("D").getBuckets(false).get(0);
    final int pagesBefore = b0.getTotalPages();
    final int perPage = b0.getMaxRecordsInPage();
    final long toInsert = n - liveAfterDelete;

    final long t0 = System.nanoTime();
    final long per = (toInsert + chunks - 1) / chunks;
    long next = n;
    for (int c = 0; c < chunks; c++) {
      if (gather)
        System.out.printf("%nRESULT   chunk %d: free-space map after gather %s, D buckets %.1f MB%n", c, gatherAll(db), mb(dir));
      final long k = Math.min(per, n + toInsert - next);
      final long[] land = insertTracked(db, next, next + k, pagesBefore, perPage);
      if (gather)
        System.out.printf("%nRESULT   chunk %d: %,d of %,d new records landed on the %,d pages that existed before the refill (highest page %,d)%n", c, land[0], k, pagesBefore, land[1]);
      next += k;
      if (pauseMs > 0 && c < chunks - 1)
        Thread.sleep(pauseMs);
    }
    final double secs = (System.nanoTime() - t0) / 1e9;
    final double after = mb(dir);
    final double freed = full * (toInsert / (double) n);   // what the deleted records occupied, pro rata
    final double grown = after - full;
    System.out.printf("%nRESULT full %,d docs: D buckets %.1f MB | deleted %,d, then inserted %,d in %.1f s | D buckets %.1f MB"
            + " (+%.1f MB): reused %.1f of the ~%.1f MB freed (%.0f%%)%n", n, full, toInsert, toInsert, secs, after, grown,
        Math.max(0, freed - grown), freed, 100 * Math.max(0, freed - grown) / freed);
    db.close();
  }

  static void insert(Database db, long from, long to, boolean unused) {
    db.begin();
    for (long i = from; i < to; i++) {
      db.newDocument("D").set("id", i).set("pad", PAD).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static long[] insertTracked(Database db, long from, long to, int pagesBefore, int perPage) {
    long reused = 0, maxPage = 0;
    db.begin();
    for (long i = from; i < to; i++) {
      final MutableDocument d = db.newDocument("D").set("id", i).set("pad", PAD);
      d.save();
      final long page = d.getIdentity().getPosition() / perPage;
      if (page < pagesBefore)
        reused++;
      maxPage = Math.max(maxPage, page);
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    return new long[] { reused, maxPage };
  }

  static String gatherAll(Database db) throws Exception {
    final StringBuilder b = new StringBuilder();
    for (com.arcadedb.engine.Bucket bk : db.getSchema().getType("D").getBuckets(false)) {
      final com.arcadedb.engine.LocalBucket lb = (com.arcadedb.engine.LocalBucket) bk;
      final Database cur = db;
      cur.transaction(lb::gatherPageStatistics);
      final java.lang.reflect.Field fld = com.arcadedb.engine.LocalBucket.class.getDeclaredField("freeSpaceInPages");
      fld.setAccessible(true);
      final Object map = fld.get(lb);
      final java.lang.reflect.Method hint = com.arcadedb.engine.LocalBucket.class.getDeclaredMethod("getFreeSpaceHintForPage", int.class);
      hint.setAccessible(true);
      final StringBuilder pages = new StringBuilder();
      int shown = 0, lo = -1, hi = -1;
      for (int pg = 0; pg < lb.getTotalPages(); pg++) {
        final int h = (int) hint.invoke(lb, pg);
        if (h < 0)
          continue;
        if (lo < 0)
          lo = pg;
        hi = pg;
        if (shown++ < 6)
          pages.append(pg).append(':').append(h).append("B ");
      }
      b.append(lb.getName()).append('=').append(map.getClass().getMethod("size").invoke(map)).append(" pages, ids ")
          .append(lo).append("..").append(hi).append(" of ").append(lb.getTotalPages()).append(", first: ").append(pages.toString().trim());
    }
    return b.toString().trim();
  }

  static long count(Database db) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM D")) {
      return ((Number) rs.next().getProperty("n")).longValue();
    }
  }

  static double mb(String dir) {
    long b = 0;
    final File[] fs = new File(dir).listFiles();
    if (fs != null)
      for (File x : fs)
        if (x.getName().matches("D_\\d+\\..*"))
          b += x.length();
    return b / 1048576.0;
  }
}
