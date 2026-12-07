import com.arcadedb.database.*;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Iterator;

/**
 * #10655 item 3: allocated bytes per scanned row, all threads (the SQL scan is parallel). Untimed.
 * args: load DIR ROWS | scan DIR RUNS   ("scan" opens the database DIR and measures two phases: the issue's SQL scan, and a plain iterateType loop)
 */
public class Alloc10655 {
  public static void main(String[] a) throws Exception {
    final ThreadMXBean tm = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    if (a[0].equals("load")) {
      final int rows = Integer.parseInt(a[2]), chunk = 10_000;
      final Database db = new DatabaseFactory(a[1]).create();
      db.command("sql", "CREATE DOCUMENT TYPE D");
      for (String[] p : new String[][] { { "id", "INTEGER" }, { "grp", "INTEGER" }, { "cat", "STRING" }, { "val", "DOUBLE" }, { "txt", "STRING" } })
        db.command("sql", "CREATE PROPERTY D." + p[0] + " " + p[1]);
      for (int lo = 0; lo < rows; lo += chunk) {
        db.begin();
        for (int k = lo; k < Math.min(rows, lo + chunk); k++)
          db.newDocument("D").set("id", k, "grp", k % 1000, "cat", "c" + (k % 20), "val", (k * 37L % 10007) / 7.0, "txt", "row-" + k + "-" + "x".repeat(k % 24)).save();
        db.commit();
      }
      db.close();
      System.out.println("LOADED " + rows);
      return;
    }
    final int runs = Integer.parseInt(a[2]);
    final Database db = new DatabaseFactory(a[1]).open();
    final long rows = db.countType("D", false);
    long n = 0;
    for (int w = 0; w < 3; w++) {
      db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", w).next();
      for (Iterator<com.arcadedb.database.Record> it = db.iterateType("D", true); it.hasNext(); it.next()) n++;
    }
    System.gc();
    long m0 = tm.getTotalThreadAllocatedBytes();
    long matched = 0;
    for (int r = 0; r < runs; r++)
      matched += ((Number) db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", r % 1000).next().getProperty("c")).longValue();
    long b1 = tm.getTotalThreadAllocatedBytes() - m0;
    System.out.printf("RESULT phase=sql_filtered_scan rows=%d runs=%d scanned_rows=%d matched=%d alloc_bytes=%d B_per_scanned_row=%.2f%n", rows, runs, rows * runs, matched, b1, b1 / (double) (rows * runs));
    m0 = tm.getTotalThreadAllocatedBytes();
    long seen = 0;
    for (int r = 0; r < runs; r++)
      for (Iterator<com.arcadedb.database.Record> it = db.iterateType("D", true); it.hasNext(); it.next()) seen++;
    long b2 = tm.getTotalThreadAllocatedBytes() - m0;
    System.out.printf("RESULT phase=iterate_type rows=%d runs=%d scanned_rows=%d seen=%d alloc_bytes=%d B_per_scanned_row=%.2f%n", rows, runs, rows * runs, seen, b2, b2 / (double) (rows * runs));
    db.close();
  }
}
