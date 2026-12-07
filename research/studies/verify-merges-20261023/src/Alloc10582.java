import com.arcadedb.database.*;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.*;

/** Allocated bytes per inserted document into a type with one UNIQUE index (10,000 rows per tx). args: rows */
public class Alloc10582 {
  public static void main(String[] a) throws Exception {
    final int rows = Integer.parseInt(a[0]), chunk = 10_000;
    final ThreadMXBean tm = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    Path dir = Files.createTempDirectory("alloc10582");
    Database db = new DatabaseFactory(dir.resolve("db").toString()).create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    for (String[] p : new String[][] { { "id", "INTEGER" }, { "grp", "INTEGER" }, { "cat", "STRING" }, { "val", "DOUBLE" }, { "txt", "STRING" } })
      db.command("sql", "CREATE PROPERTY D." + p[0] + " " + p[1]);
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
    // warm-up, outside the measurement
    db.begin();
    for (int k = -2000; k < 0; k++) db.newDocument("D").set("id", k, "grp", 1, "cat", "w", "val", 1.5, "txt", "w").save();
    db.commit();
    long m0 = tm.getCurrentThreadAllocatedBytes();
    for (int lo = 0; lo < rows; lo += chunk) {
      db.begin();
      for (int k = lo; k < Math.min(rows, lo + chunk); k++)
        db.newDocument("D").set("id", k, "grp", k % 1000, "cat", "c" + (k % 20), "val", (k * 37L % 10007) / 7.0, "txt", "row-" + k + "-" + "x".repeat(k % 24)).save();
      db.commit();
    }
    long b = tm.getCurrentThreadAllocatedBytes() - m0;
    System.out.printf("RESULT rows=%d alloc %.1f B/row (%d bytes)%n", rows, b / (double) rows, b);
    db.close();
  }
}
