// LSM index file growth under a documents-only sliding-window churn with flat live data (2026-10-29).
// Follow-up to ArcadeData/arcadedb#10746 "Observation 2": per round insert 200 documents in one transaction, run 25 SQL updates, then delete the oldest round,
// over a 60-round window (live data flat at 12000 documents). UNIQUE LSM index on id (LONG), NOTUNIQUE LSM index on grp (INTEGER), payload STRING.
// Question: do the index files keep growing although the live set is flat? Sizes are the claim; ms_last is info only.
// Single-threaded, deterministic (fixed Random seed). Args: ROUNDS SAMPLE_EVERY [DB_DIR]
import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.Index;
import com.arcadedb.index.lsm.LSMTreeIndex;
import com.arcadedb.index.lsm.LSMTreeIndexCompacted;
import com.arcadedb.query.sql.executor.ResultSet;
import java.io.File;
import java.util.Arrays;
import java.util.Random;

public class LsmChurnSeries {
  private static final int  PER_ROUND = 200;
  private static final int  WINDOW    = 60;
  private static final int  UPDATES   = 25;
  private static final int  GROUPS    = 50;
  private static final long SEED      = 7L;

  private static long first(final Database db, final String sql) {
    try (final ResultSet rs = db.query("sql", sql)) {
      return ((Number) rs.next().getProperty("c")).longValue();
    }
  }

  private static String payload(final Random r) {
    final StringBuilder sb = new StringBuilder(96);
    for (int i = 0; i < 96; i++)
      sb.append((char) ('a' + r.nextInt(26)));
    return sb.toString();
  }

  private static boolean isIndexFile(final File f) {
    final String n = f.getName();
    final int dot = n.lastIndexOf('.');
    return dot >= 0 && n.substring(dot + 1).contains("idx");
  }

  private static boolean isDocBucket(final File f) {
    return f.getName().startsWith("Doc_") && f.getName().endsWith(".bucket");
  }

  /** Prints one SAMPLE line plus one FILE line per index file and Doc bucket (OTHER lines for all other files, e.g. dictionary and WAL); returns {total index bytes, largest index file bytes}. */
  private static long[] sample(final Database db, final File dir, final int round, final long msLast) {
    final File[] files = dir.listFiles(File::isFile);
    Arrays.sort(files);
    long total = 0, indexTotal = 0, largest = 0;
    for (final File f : files) {
      total += f.length();
      if (isIndexFile(f)) {
        indexTotal += f.length();
        largest = Math.max(largest, f.length());
      }
    }
    System.out.println("SAMPLE round=" + round + " live=" + first(db, "SELECT count(*) AS c FROM Doc") + " db_bytes=" + total + " files=" + files.length + " ms_last=" + msLast);
    for (final File f : files)
      System.out.println((isIndexFile(f) || isDocBucket(f) ? "FILE " : "OTHER ") + f.getName() + " " + f.length());
    // Diagnostic (2026-10-29): why the full compaction (INDEX_COMPACTION_FULL_SERIES, default 10) never replaces the compacted file
    for (final Index i : db.getSchema().getIndexes())
      if (i instanceof LSMTreeIndex l && i.getName().startsWith("Doc_")) {
        final LSMTreeIndexCompacted c = l.getMutableIndex().getSubIndex();
        System.out.println("SERIES index=" + i.getName() + " mutablePages=" + l.getMutableIndex().getTotalPages() + " series=" + (c == null ? 0 : c.getSeriesCount())
            + " compactedPages=" + (c == null ? 0 : c.getTotalPages()) + " compactedFile=" + (c == null ? "-" : c.getName()) + " deadEntriesSkipped=" + l.getStats().get("deadEntriesSkipped"));
      }
    return new long[] { indexTotal, largest };
  }

  public static void main(final String[] args) throws Exception {
    final int rounds = Integer.parseInt(args[0]);
    final int sampleEvery = Integer.parseInt(args[1]);
    final String path = args.length > 2 ? args[2] : "/tmp/db";
    final File dir = new File(path);
    final Random r = new Random(SEED);
    long[] firstSample = null, lastSample = null;
    long live = -1;
    try (final DatabaseFactory factory = new DatabaseFactory(path)) {
      if (factory.exists())
        factory.open().drop();
      final Database db = factory.create();
      try {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.id LONG");
        db.command("sql", "CREATE PROPERTY Doc.grp INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.payload STRING");
        db.command("sql", "CREATE INDEX ON Doc (id) UNIQUE");
        db.command("sql", "CREATE INDEX ON Doc (grp) NOTUNIQUE");

        long t0 = System.nanoTime();
        for (int round = 1; round <= rounds; round++) {
          final long base = (long) (round - 1) * PER_ROUND;
          db.transaction(() -> {
            for (int i = 0; i < PER_ROUND; i++) {
              final long id = base + i;
              db.newDocument("Doc").set("id", id).set("grp", (int) (id % GROUPS)).set("payload", payload(r)).save();
            }
          });
          // the 25 updates hit random documents of the current window (ids from the oldest live round to the newest)
          final long lowestLive = Math.max(0L, (long) (round - WINDOW) * PER_ROUND);
          for (int u = 0; u < UPDATES; u++) {
            final long id = lowestLive + (long) (r.nextDouble() * (base + PER_ROUND - lowestLive));
            final String pl = payload(r);
            final int grp = r.nextInt(GROUPS);
            db.transaction(() -> db.command("sql", "UPDATE Doc SET payload = ?, grp = ? WHERE id = ?", pl, grp, id));
          }
          // remove the oldest round once the window is full
          if (round > WINDOW) {
            final long cutoff = (long) (round - WINDOW) * PER_ROUND;
            db.transaction(() -> db.command("sql", "DELETE FROM Doc WHERE id < ?", cutoff));
          }

          if (round % sampleEvery == 0 || round == rounds) {
            final long ms = (System.nanoTime() - t0) / 1_000_000;
            final long[] s = sample(db, dir, round, ms);
            if (firstSample == null)
              firstSample = s;
            lastSample = s;
            live = first(db, "SELECT count(*) AS c FROM Doc");
            t0 = System.nanoTime();
          }
        }
      } finally {
        db.close();
      }
    }
    System.out.println("RESULT rounds=" + rounds + " index_bytes_first=" + firstSample[0] + " index_bytes_last=" + lastSample[0] + " largest_index_first=" + firstSample[1]
        + " largest_index_last=" + lastSample[1] + " live=" + live + " java=" + System.getProperty("java.version") + " engine=" + Constants.getRawVersion() + " " + Constants.getBuildNumber());
  }
}
