import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

/**
 * Does a read cost what is LIVE or what has HAPPENED? Two histories, each measured before, after, and after a reopen.
 *
 * A. Mass delete. N documents (an INTEGER id with a NOTUNIQUE index, a 100-character pad), then 90% of them deleted.
 *    A full scan (count over a predicate no index serves) and the bucket files' size, before and after; then the
 *    deleted share inserted again, to see whether the freed space is reused.
 * B. Update churn on an indexed column. 1,000 rows, k UNIQUE and v NOTUNIQUE; R rounds of updating every row's v to a
 *    new value. Point lookups by v (hits and misses), before, after, after a reopen, and after compacting the index.
 *
 *   java HistoryCost <dbDir> <n> <rounds>
 */
public class HistoryCost {
  static final String PAD = "x".repeat(100);

  public static void main(String[] a) throws Exception {
    final String dir = a[0];
    final int n = Integer.parseInt(a[1]);
    final int rounds = Integer.parseInt(a[2]);
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", rounds=" + rounds);
    final DatabaseFactory f = new DatabaseFactory(dir);
    if (f.exists())
      f.open().drop();
    Database db = f.create();

    // ---------------------------------------------------------------- A
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.id INTEGER");
    db.command("sql", "CREATE PROPERTY D.pad STRING");
    db.command("sql", "CREATE INDEX ON D (id) NOTUNIQUE");
    long t = System.nanoTime();
    insert(db, 0, n);
    System.out.printf("%nRESULT A. %,d documents inserted in %.1f s%n", n, (System.nanoTime() - t) / 1e9);
    scan(db, "A1 full", dir);
    t = System.nanoTime();
    final int chunk = 10_000;
    for (int lo = 0; lo < n; lo += chunk) {
      final int from = lo, to = Math.min(n, lo + chunk);
      final Database cur = db;
      cur.transaction(() -> cur.command("sql", "DELETE FROM D WHERE id >= ? AND id < ? AND id % 10 <> 0", from, to));
    }
    System.out.printf("%nRESULT    90%% deleted in %.1f s%n", (System.nanoTime() - t) / 1e9);
    scan(db, "A2 after delete", dir);
    db.close();
    db = f.open();
    scan(db, "A3 after reopen", dir);
    t = System.nanoTime();
    insertOnly90(db, n, 2 * n);
    System.out.printf("%nRESULT    the deleted share inserted again (new ids) in %.1f s%n", (System.nanoTime() - t) / 1e9);
    scan(db, "A4 after refill", dir);

    // ---------------------------------------------------------------- B
    db.command("sql", "CREATE DOCUMENT TYPE U");
    db.command("sql", "CREATE PROPERTY U.k INTEGER");
    db.command("sql", "CREATE PROPERTY U.v INTEGER");
    db.command("sql", "CREATE INDEX ON U (k) UNIQUE");
    db.command("sql", "CREATE INDEX ON U (v) NOTUNIQUE");
    final int rowsU = 1000;
    final Database d0 = db;
    d0.transaction(() -> {
      for (int k = 0; k < rowsU; k++)
        d0.newDocument("U").set("k", k).set("v", k).save();
    });
    System.out.printf("%nRESULT B. %,d rows, k UNIQUE, v NOTUNIQUE%n", rowsU);
    lookups(db, "B1 fresh", 0, rowsU, dir);
    t = System.nanoTime();
    for (int r = 1; r <= rounds; r++) {
      final int base = r * rowsU;
      final Database cur = db;
      cur.transaction(() -> cur.command("sql", "UPDATE U SET v = k + ?", base));
    }
    System.out.printf("%nRESULT    %,d rounds x %,d updates in %.1f s%n", rounds, rowsU, (System.nanoTime() - t) / 1e9);
    final int live = rounds * rowsU;
    lookups(db, "B2 after churn", live, rowsU, dir);
    db.close();
    db = f.open();
    lookups(db, "B3 after reopen", live, rowsU, dir);
    t = System.nanoTime();
    final boolean did = ((IndexInternal) db.getSchema().getIndexByName("U[v]")).compact();
    System.out.printf("%nRESULT    compact() on U[v] -> %s in %.1f ms%n", did, (System.nanoTime() - t) / 1e6);
    lookups(db, "B4 after compact", live, rowsU, dir);
    db.close();
  }

  static void insert(Database db, int from, int to) {
    db.begin();
    for (int i = from; i < to; i++) {
      db.newDocument("D").set("id", i).set("pad", PAD).save();
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static void insertOnly90(Database db, int from, int to) {
    // as many new documents as were deleted: 9 of every 10 ids in [from, to)
    db.begin();
    int c = 0;
    for (int i = from; i < to; i++) {
      if (i % 10 == 0)
        continue;
      db.newDocument("D").set("id", i).set("pad", PAD).save();
      if (++c % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
  }

  static void scan(Database db, String label, String dir) {
    final double[] ms = new double[5];
    long rows = 0;
    for (int it = -2; it < 5; it++) {
      final long t0 = System.nanoTime();
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS n FROM D WHERE pad LIKE 'x%'")) {
        rows = ((Number) rs.next().getProperty("n")).longValue();
      }
      if (it >= 0)
        ms[it] = (System.nanoTime() - t0) / 1e6;
    }
    System.out.printf("%nRESULT    %-18s scan p50 %8.1f ms over %,9d live rows | D buckets %,8.1f MB | D[id] index %,7.1f MB%n", label,
        p50(ms), rows, mb(dir, "D_\\d+\\..*"), mb(dir, "D_\\d+_.*"));
  }

  static void lookups(Database db, String label, int base, int rowsU, String dir) {
    final Random rnd = new Random(7);
    final double[] hit = new double[2000], miss = new double[2000];
    long found = 0;
    for (int it = 0; it < 2200; it++) {
      final int k = rnd.nextInt(rowsU);
      long t0 = System.nanoTime();
      try (ResultSet rs = db.query("sql", "SELECT k FROM U WHERE v = ?", base + k)) {
        while (rs.hasNext()) {
          rs.next();
          if (it >= 200)
            found++;
        }
      }
      final long t1 = System.nanoTime();
      try (ResultSet rs = db.query("sql", "SELECT k FROM U WHERE v = ?", -1 - k)) {
        while (rs.hasNext())
          rs.next();
      }
      final long t2 = System.nanoTime();
      if (it >= 200) {
        hit[it - 200] = (t1 - t0) / 1e3;
        miss[it - 200] = (t2 - t1) / 1e3;
      }
    }
    System.out.printf("%nRESULT    %-18s v = ? hit p50 %7.1f us, miss p50 %7.1f us (found %,d of 2,000) | U buckets %,6.1f MB, U indexes %,6.1f MB%n", label,
        p50(hit), p50(miss), found, mb(dir, "U_\\d+\\..*"), mb(dir, "U_\\d+_.*"));
  }

  static double mb(String dir, String regex) {
    long b = 0;
    final File[] fs = new File(dir).listFiles();
    if (fs != null)
      for (File x : fs)
        if (x.getName().matches(regex))
          b += x.length();
    return b / 1048576.0;
  }

  static double p50(double[] x) {
    final double[] s = x.clone();
    Arrays.sort(s);
    return s[s.length / 2];
  }
}
