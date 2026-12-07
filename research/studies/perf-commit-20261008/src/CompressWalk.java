import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.DatabaseInternal;
import com.arcadedb.database.TransactionContext;
import com.arcadedb.engine.Bucket;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.engine.MutablePage;
import com.arcadedb.engine.PageId;

import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.*;

/**
 * What the commit pays to prove that a page has no hole, for a transaction that leaves none. Two document types of
 * 100,000 records each, loaded by appends only: Small (a key and two numbers, about 1,900 records in a 64 KB page) and
 * Wide (the same plus a 300-character string, about 200 records per page). Each has a UNIQUE_HASH index on k. Per round,
 * for each type in turn:
 *   (a) BATCH transactions, each begin(); UPDATE T SET v = v + 1 WHERE k = :k; commit() on a random key (the new value
 *       has the same size, so the page keeps no hole), timing the commit() call (wall and calling-thread CPU), and
 *   (b) CALLS calls of LocalBucket.compressPage(page, false) on one full page of the type, taken into a transaction the
 *       way a commit holds it (getPageToModify) and rolled back afterwards (wall and calling-thread CPU per call).
 * The type order rotates each round. The page's record count is read from its first two bytes.
 * usage: java CompressWalk DIR ROUNDS WARM BATCH CALLS
 */
public class CompressWalk {
  static final int N = 100_000;
  static final ThreadMXBean TMX = ManagementFactory.getThreadMXBean();

  static double med(double[] v) {
    final double[] s = v.clone();
    Arrays.sort(s);
    return s.length % 2 == 1 ? s[s.length / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  }

  static String rng(double[] v) {
    return String.format("%.2f (%.2f-%.2f)", med(v), Arrays.stream(v).min().orElse(0), Arrays.stream(v).max().orElse(0));
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int rounds = Integer.parseInt(a[1]), warm = Integer.parseInt(a[2]), batch = Integer.parseInt(a[3]), calls = Integer.parseInt(a[4]);
    if (new File(dir).exists())
      throw new IllegalStateException(dir + " exists: start from an empty directory");
    final Database db = new DatabaseFactory(dir).create();
    final String pad = "x".repeat(300);
    final String[] types = { "Small", "Wide" };
    for (String t : types) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".k LONG");
      db.command("sql", "CREATE INDEX ON " + t + " (k) UNIQUE_HASH");
      db.begin();
      for (int k = 0; k < N; k++) {
        var d = db.newDocument(t).set("k", (long) k).set("v", 100L).set("w", 1.5);
        if (t.equals("Wide"))
          d.set("pad", pad);
        d.save();
        if ((k + 1) % 10_000 == 0) {
          db.commit();
          db.begin();
        }
      }
      db.commit();
    }
    System.out.printf("CONF java=%s vm=%s engine=%s rounds=%d warm=%d batch=%d calls=%d%n", System.getProperty("java.version"),
        System.getProperty("java.vm.name"), com.arcadedb.Constants.getVersion(), rounds, warm, batch, calls);
    final int T = types.length;
    final double[][] commitW = new double[T][rounds], commitC = new double[T][rounds], packW = new double[T][rounds], packC = new double[T][rounds];
    final int[] records = new int[T];
    final Random rnd = new Random(11);
    for (int r = 0; r < warm + rounds; r++)
      for (int j = 0; j < T; j++) {
        final int x = (j + r) % T;
        final String t = types[x];
        long cw = 0, cc = 0;
        for (int b = 0; b < batch; b++) {
          db.begin();
          db.command("sql", "UPDATE " + t + " SET v = v + 1 WHERE k = :k", Map.of("k", (long) rnd.nextInt(N))).close();
          final long w0 = System.nanoTime(), c0 = TMX.getCurrentThreadCpuTime();
          db.commit();
          cc += TMX.getCurrentThreadCpuTime() - c0;
          cw += System.nanoTime() - w0;
        }
        final LocalBucket bucket = (LocalBucket) db.getSchema().getType(t).getBuckets(false).get(0);
        db.begin();
        final TransactionContext tx = ((DatabaseInternal) db).getTransaction();
        final MutablePage page = tx.getPageToModify(new PageId(db, bucket.getFileId(), 1), bucket.getPageSize(), false);
        records[x] = page.readShort(0);
        final long w0 = System.nanoTime(), c0 = TMX.getCurrentThreadCpuTime();
        for (int c = 0; c < calls; c++)
          bucket.compressPage(page, false);
        final long pc = TMX.getCurrentThreadCpuTime() - c0, pw = System.nanoTime() - w0;
        db.rollback();
        if (r >= warm) {
          commitW[x][r - warm] = cw / 1e3 / batch;
          commitC[x][r - warm] = cc / 1e3 / batch;
          packW[x][r - warm] = pw / 1e3 / calls;
          packC[x][r - warm] = pc / 1e3 / calls;
        }
      }
    for (int x = 0; x < T; x++) {
      final double[] share = new double[rounds];
      for (int r = 0; r < rounds; r++)
        share[r] = packC[x][r] / commitC[x][r];
      System.out.printf("RESULT %-5s records in page %4d | compressPage us per call: wall %s, CPU %s | commit() us: wall %s, CPU %s | one call / one commit (CPU) %.3f (%.3f-%.3f) | %.2f ns per record%n",
          types[x], records[x], rng(packW[x]), rng(packC[x]), rng(commitW[x]), rng(commitC[x]), med(share),
          Arrays.stream(share).min().orElse(0), Arrays.stream(share).max().orElse(0), med(packC[x]) * 1e3 / records[x]);
    }
    db.close();
  }
}
