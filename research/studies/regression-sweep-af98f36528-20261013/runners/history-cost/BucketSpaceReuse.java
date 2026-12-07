import com.arcadedb.database.*;
import com.arcadedb.engine.LocalBucket;
import com.arcadedb.query.sql.executor.*;

/**
 * Space freed by deletes is reused for one batch of pages, then never again.
 * 1,000,000 documents (~140 bytes each) in one bucket, 90% deleted, the database reopened, the same number inserted
 * again in five chunks. For each chunk: how many of its records landed on the pages that existed before the refill.
 *
 *   java BucketSpaceReuse <dbDir>
 */
public class BucketSpaceReuse {
  public static void main(String[] a) {
    final int n = 1_000_000;
    final String pad = "x".repeat(100);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.id LONG");
    db.command("sql", "CREATE INDEX ON D (id) NOTUNIQUE");
    insert(db, 0, n, pad, -1, 0);
    LocalBucket bucket = (LocalBucket) db.getSchema().getType("D").getBuckets(false).get(0);
    System.out.printf("%n%,d documents: %,d pages%n", n, bucket.getTotalPages());

    for (long lo = 0; lo < n; lo += 10_000) {           // delete 9 of every 10, in 10,000-id transactions
      final long from = lo, to = lo + 10_000;
      final Database cur = db;
      cur.transaction(() -> cur.command("sql", "DELETE FROM D WHERE id >= ? AND id < ? AND id % 10 <> 0", from, to));
    }
    db.close();
    db = f.open();
    bucket = (LocalBucket) db.getSchema().getType("D").getBuckets(false).get(0);
    final int pagesBefore = bucket.getTotalPages();
    System.out.printf("%nafter deleting 90%% and reopening: %,d pages%n", pagesBefore);

    long next = n;
    for (int chunk = 0; chunk < 5; chunk++) {            // insert the same 900,000 back, 180,000 at a time
      final long reused = insert(db, next, next + 180_000, pad, pagesBefore, bucket.getMaxRecordsInPage());
      next += 180_000;
      System.out.printf("%nchunk %d: %,7d of 180,000 new records landed on the %,d pre-existing pages; bucket now %,d pages%n",
          chunk, reused, pagesBefore, bucket.getTotalPages());
    }
    db.close();
  }

  /** Inserts ids [from, to) in 10,000-record transactions; returns how many landed on a page below pagesBefore. */
  static long insert(Database db, long from, long to, String pad, int pagesBefore, int recordsPerPage) {
    long reused = 0;
    db.begin();
    for (long i = from; i < to; i++) {
      final MutableDocument d = db.newDocument("D").set("id", i).set("pad", pad);
      d.save();
      if (pagesBefore > 0 && d.getIdentity().getPosition() / recordsPerPage < pagesBefore)
        reused++;
      if ((i + 1) % 10_000 == 0) {
        db.commit();
        db.begin();
      }
    }
    db.commit();
    return reused;
  }
}
