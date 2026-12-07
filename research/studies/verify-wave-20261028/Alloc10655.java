// Verification of ArcadeData/arcadedb#10655 (fixed in parts by #10660, #10681, #10819): allocated bytes per scanned row of a filtered full scan, SQL `SELECT count(*) AS c FROM D WHERE grp = ?`.
// ROWS documents {id, grp = id % 1000, cat, val, txt} (ROWS must be a multiple of 1000, so each grp matches ROWS/1000 rows), database closed and reopened (cold cache), warm-up scans,
// then REPS repetitions of K scans each; per repetition: System.gc(), then bytes allocated by ALL threads (the scan is parallel; com.sun.management.ThreadMXBean.getTotalThreadAllocatedBytes) over the K scans / (ROWS * K).
// Correctness: every scan must return exactly ROWS/1000. Untimed (no speed figure). Usage: java Alloc10655 DBDIR ROWS K REPS
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;

public class Alloc10655 {
  static int fails = 0;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  public static void main(String[] a) {
    final String dir = a[0];
    final int rows = Integer.parseInt(a[1]), k = Integer.parseInt(a[2]), reps = Integer.parseInt(a[3]);
    final ThreadMXBean tm = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      final Database w = f.create();
      w.command("sql", "CREATE DOCUMENT TYPE D");
      for (String[] p : new String[][] { { "id", "INTEGER" }, { "grp", "INTEGER" }, { "cat", "STRING" }, { "val", "DOUBLE" }, { "txt", "STRING" } })
        w.command("sql", "CREATE PROPERTY D." + p[0] + " " + p[1]);
      for (int lo = 0; lo < rows; lo += 10_000) {
        final int from = lo;
        w.transaction(() -> {
          for (int i = from; i < Math.min(rows, from + 10_000); i++)
            w.newDocument("D").set("id", i, "grp", i % 1000, "cat", "c" + (i % 20), "val", (i * 37L % 10007) / 7.0, "txt", "row-" + i + "-" + "x".repeat(i % 24)).save();
        });
      }
      w.close();
      final Database db = f.open();
      final long want = rows / 1000;
      long bad = 0;
      for (int wu = 0; wu < 6; wu++) bad += one(db, wu) == want ? 0 : 1;
      final double[] bpr = new double[reps];
      for (int r = 0; r < reps; r++) {
        System.gc();
        final long m0 = tm.getTotalThreadAllocatedBytes();
        for (int i = 0; i < k; i++) bad += one(db, (r * k + i) % 1000) == want ? 0 : 1;
        final long b = tm.getTotalThreadAllocatedBytes() - m0;
        bpr[r] = b / (double) ((long) rows * k);
        System.out.printf("RESULT rep=%d alloc_bytes=%d B_per_scanned_row=%.2f%n", r + 1, b, bpr[r]);
      }
      final double[] s = bpr.clone();
      Arrays.sort(s);
      final double med = reps % 2 == 1 ? s[reps / 2] : (s[reps / 2 - 1] + s[reps / 2]) / 2;
      System.out.printf("RESULT B_per_scanned_row median=%.2f min=%.2f max=%.2f spread=%.2f reps=%d rows=%d scans_per_rep=%d%n", med, s[0], s[reps - 1], s[reps - 1] - s[0], reps, rows, k);
      check("every scan returned exactly " + want + " matching rows", bad == 0, bad + " scans off");
      db.close();
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    System.exit(fails == 0 ? 0 : 1);
  }

  static long one(Database db, int grp) {
    try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", grp)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }
}
