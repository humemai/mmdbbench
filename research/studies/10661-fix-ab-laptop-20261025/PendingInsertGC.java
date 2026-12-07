// PendingInsertGC DB [DOCS=600000] [PER_TX=10000]: documents {id, grp, cat, val, txt} through newDocument(...).set(...).save(), PER_TX per transaction, one UNIQUE index on id, one client thread (issue #10661).
// Run with -XX:+UseSerialGC -Xmn48m (the native library's young generation) and a heap that never needs a full collection. Timed figures: the insert loop and the young-collection pauses (ms); the survivors
// of the young collections show as growth of the old generation (MB) and the collection count: both information for the PR table (summ.py), not ab.py figures.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

public class PendingInsertGC {
  static long[] gc() { // young count, young ms, full count
    long yc = 0, ym = 0, fc = 0;
    for (final GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      final String n = b.getName();
      if (n.equals("Copy") || n.contains("Young") || n.contains("Scavenge")) { yc += b.getCollectionCount(); ym += b.getCollectionTime(); }
      else fc += b.getCollectionCount();
    }
    return new long[] { yc, ym, fc };
  }

  static long oldUsed() {
    for (final MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans())
      if (p.getName().contains("Tenured") || p.getName().contains("Old Gen")) return p.getUsage().getUsed();
    return -1;
  }

  static void load(final Database db, final int first, final int docs, final int perTx) {
    for (int from = first; from < first + docs; from += perTx) {
      final int f = from, to = Math.min(from + perTx, first + docs);
      db.transaction(() -> {
        for (int i = f; i < to; i++)
          db.newDocument("D").set("id", i).set("grp", i % 1000).set("cat", "cat" + (i % 50)).set("val", i * 0.5).set("txt", "text-" + i + "-xxxxxxxxxxxxxxxxxxxxxxxx").save();
      });
    }
  }

  public static void main(final String[] a) throws Exception {
    final int docs = a.length > 1 ? Integer.parseInt(a[1]) : 600000, perTx = a.length > 2 ? Integer.parseInt(a[2]) : 10000;
    final Database db = new DatabaseFactory(a[0]).create();
    try {
      db.command("sql", "CREATE DOCUMENT TYPE D");
      db.command("sql", "CREATE PROPERTY D.id INTEGER");
      db.command("sql", "CREATE PROPERTY D.grp INTEGER");
      db.command("sql", "CREATE PROPERTY D.cat STRING");
      db.command("sql", "CREATE PROPERTY D.val DOUBLE");
      db.command("sql", "CREATE PROPERTY D.txt STRING");
      db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
      load(db, -100000, 100000, perTx);                              // warm-up: ids -100000..-1, JIT and the first pages
      System.gc();                                                   // baseline: nothing of the warm-up is pending
      final long[] g0 = gc();
      final long o0 = oldUsed(), t0 = System.nanoTime();
      load(db, 0, docs, perTx);
      final double ms = (System.nanoTime() - t0) / 1e6;
      final long[] g1 = gc();
      final long o1 = oldUsed();
      System.out.printf("RESULT engine %s, java %s, docs=%d, perTx=%d%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"), docs, perTx);
      System.out.printf("RESULT insert loop total              %.1f ms%n", ms);
      System.out.printf("RESULT young GC pauses total          %.1f ms%n", (double) (g1[1] - g0[1]));
      System.out.printf("RESULT young collections              %d%n", g1[0] - g0[0]);
      System.out.printf("RESULT old generation growth          %.1f MB%n", (o1 - o0) / 1048576.0);
      System.out.printf("RESULT full collections (must be 0)   %d%n", g1[2] - g0[2]);
    } finally {
      db.close();
    }
  }
}
