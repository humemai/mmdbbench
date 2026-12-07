import com.arcadedb.database.*;
import com.arcadedb.engine.Bucket;
import com.arcadedb.engine.LocalBucket;
import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

/**
 * #10656: allocated bytes per record header read, all threads (the SQL scan is parallel). Untimed.
 * args: load DIR ROWS | scan DIR RUNS   ("scan" opens the database DIR and measures five phases)
 */
public class Alloc10656 {
  interface Op { long run(int rep) throws Exception; }

  static ThreadMXBean tm;

  static void phase(String name, int reps, Op op) throws Exception {
    System.gc();
    final long m0 = tm.getTotalThreadAllocatedBytes();
    long units = 0;
    for (int r = 0; r < reps; r++)
      units += op.run(r);
    final long bytes = tm.getTotalThreadAllocatedBytes() - m0;
    System.out.printf("RESULT phase=%s reps=%d units=%d alloc_bytes=%d B_per_op=%.2f%n", name, reps, units, bytes, bytes / (double) units);
  }

  public static void main(String[] a) throws Exception {
    tm = (ThreadMXBean) ManagementFactory.getThreadMXBean();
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
    final List<Bucket> buckets = db.getSchema().getType("D").getBuckets(false);
    final List<RID> sample = new ArrayList<>();
    long k = 0;
    for (Iterator<com.arcadedb.database.Record> it = db.iterateType("D", true); it.hasNext(); ) {
      final com.arcadedb.database.Record r = it.next();
      if (k++ % 20 == 0)
        sample.add(r.getIdentity());
    }
    final Op sql = r -> ((Number) db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", r % 1000).next().getProperty("c")).longValue() * 0 + rows;
    final Op iterate = r -> { long n = 0; for (Iterator<com.arcadedb.database.Record> it = db.iterateType("D", true); it.hasNext(); it.next()) n++; return n; };
    final Op bucketScan = r -> { final long[] n = { 0 }; for (Bucket b : buckets) b.scan((rid, view) -> { n[0]++; return true; }, null); return n[0]; };
    final Op countWalk = r -> { long n = 0; for (Bucket b : buckets) { ((LocalBucket) b).setCachedRecordCount(-1); n += b.count(); } return n; };
    final Op lookups = r -> { long n = 0; for (RID rid : sample) if (db.lookupByRID(rid, true) != null) n++; return n; };
    for (int w = 0; w < 3; w++) { sql.run(w); iterate.run(w); bucketScan.run(w); countWalk.run(w); lookups.run(w); }
    phase("sql_filtered_scan", runs, sql);
    phase("iterate_type", runs, iterate);
    phase("bucket_scan", runs, bucketScan);
    phase("count_walk", runs, countWalk);
    phase("point_lookup", 10, lookups);
    db.close();
  }
}
