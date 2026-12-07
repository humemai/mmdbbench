// Verification of ArcadeData/arcadedb#10709 (fixed by #10836). Copy of repros/bucket-freespace-ab-20261022/control-check/repeat/java/GatherThrottleRepro.java (the
// reproducer posted in the issue); the measurement (400,000 tiny docs in a 1-bucket type, DELETE a % 10 < 3, sleep 0 or 6 s, reinsert rows*f, print LocalBucket.getTotalPages())
// is unchanged. Added: one database per reinsert fraction f (default 0.1, 0.2, 0.3: the issue's table), INFO line per cell, CHECK lines and a final RESULT line.
// Usage: java GatherThrottleRepro [rows=400000] [fractions=0.1,0.2,0.3]
// Pass criterion (the issue's "## Expected": "The reinsert should reuse the room on the old pages before it extends the file, whether or not 5 s have passed."), per f:
//   (a) newPages(sleep 0) <= newPages(sleep 6 s): where the rows land no longer depends on the wall clock (issue item 4: "where the rows land depends on wall-clock time since the bucket's first gather");
//   (b) newPages(sleep 0) <= the issue's own sleep-6 s figure for that f (0 / 14 / 34 for f = 0.1 / 0.2 / 0.3, from the issue's table; meaningful for rows=400000 only): the immediate reinsert is no worse than
//       the best the engine did before the fix. Before the fix sleep 0 gives 1 / 21 / 42, so (a) and (b) both FAIL there.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.engine.Bucket;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.database.MutableDocument;
import java.io.File;
import java.nio.file.*;

public class GatherThrottleRepro {
  static int fails = 0;

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static void fill(Database db, String type, int from, int n) {
    for (int c = 0; c < n; c += 10_000) {
      db.begin();
      for (int i = c; i < Math.min(n, c + 10_000); i++) {
        final MutableDocument d = db.newDocument(type);
        d.set("a", from + i); d.set("b", (from + i) * 7L); d.set("c", ""); d.set("d", (from + i) % 1000);
        d.save();
      }
      db.commit();
    }
  }

  static int pages(Database db, String type) {
    final Bucket b = db.getSchema().getType(type).getBuckets(false).get(0);
    return ((LocalBucket) b).getTotalPages();
  }

  static int cell(Database db, int n, double frac, long sleepMs, String tag) throws Exception {
    final String t = "T" + tag + sleepMs;
    db.getSchema().buildDocumentType().withName(t).withTotalBuckets(1).create();
    fill(db, t, 0, n);
    final int pagesAfterFill = pages(db, t);
    db.begin(); db.command("sql", "DELETE FROM " + t + " WHERE a % 10 < 3").close(); db.commit();
    Thread.sleep(sleepMs);            // 0: reinsert right away; 6000: past the 5 s MAX_TIMEOUT_GATHER_STATS
    final int more = (int) (n * frac);
    fill(db, t, n, more);
    final int pagesAfterReinsert = pages(db, t);
    System.out.printf("INFO f=%s sleep=%dms rows=%d deleted=%d reinserted=%d pagesAfterFill=%d pagesAfterReinsert=%d newPages=%d%n",
        frac, sleepMs, n, n * 3 / 10, more, pagesAfterFill, pagesAfterReinsert, pagesAfterReinsert - pagesAfterFill);
    return pagesAfterReinsert - pagesAfterFill;
  }

  public static void main(String[] args) throws Exception {
    final int n = args.length > 0 ? Integer.parseInt(args[0]) : 400_000;
    final String[] fr = (args.length > 1 ? args[1] : "0.1,0.2,0.3").split(",");
    for (final String fs : fr) {
      final double frac = Double.parseDouble(fs);
      final Path dir = Files.createTempDirectory("gather-throttle-");
      try (DatabaseFactory f = new DatabaseFactory(dir.resolve("db").toString()); Database db = f.create()) {
        final int new0 = cell(db, n, frac, 0, "a");
        final int new6 = cell(db, n, frac, 6000, "b");
        check("f=" + fs + " (a) newPages(sleep 0) <= newPages(sleep 6 s)", new0 <= new6, new0 + " vs " + new6);
        if (n == 400_000) {
          final int issue6 = fs.equals("0.1") ? 0 : fs.equals("0.2") ? 14 : fs.equals("0.3") ? 34 : -1;
          if (issue6 >= 0)
            check("f=" + fs + " (b) newPages(sleep 0) <= issue's sleep-6 s figure " + issue6, new0 <= issue6, new0);
        }
      } finally {
        try (var s = Files.walk(dir)) { s.sorted(java.util.Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete); }
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    System.exit(fails == 0 ? 0 : 1);
  }
}
