// Verification of ArcadeData/arcadedb#10654 (items 1 to 4; item 1 fixed by #10821, merged as 886634a534): allocated bytes per inserted row of a bulk insert into a type with one UNIQUE index, plus bytes per
// index lookup and per SELECT ... WHERE id = ?. Bytes, never time. One JVM, one client thread. Copied from perf-10654-items23-20261023/Harness.java; changes: class name, wrong answers are counted
// (RESULT fails=) instead of thrown, each figure is also printed as "median= reps=" (one figure per JVM: the caller takes the median over JVMs), and a final RESULT line names java and engine.
// usage: java -XX:+UseSerialGC -Xmx4g -cp "<engine jar + deps>:<this class>" Alloc10654 ROWS DBDIR
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.Index;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.lsm.LSMTreeIndex;
import com.arcadedb.index.lsm.LSMTreeIndexCompacted;
import com.arcadedb.query.sql.executor.ResultSet;
import com.sun.management.ThreadMXBean;

import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.Comparator;
import java.util.stream.Stream;

public class Alloc10654 {
  static final ThreadMXBean TM = (ThreadMXBean) ManagementFactory.getThreadMXBean();
  static int fails = 0;

  static void out(String phase, String unit, double v) { System.out.printf("%nRESULT %s %s median=%.1f reps=1%n", phase, unit, v); }

  static void check(String what, boolean ok, Object got) {
    System.out.println((ok ? "CHECK ok   " : "CHECK FAIL ") + what + " (got " + got + ")");
    if (!ok) fails++;
  }

  static long mutablePagesOf(TypeIndex ti) {
    long n = 0;
    for (Index bi : ti.getIndexesOnBuckets()) n += ((LSMTreeIndex) bi).getMutableIndex().getTotalPages();
    return n;
  }

  public static void main(String[] a) throws Exception {
    final int rows = Integer.parseInt(a[0]);
    final Path dir = Path.of(a[1]);
    if (Files.exists(dir)) try (Stream<Path> s = Files.walk(dir)) { s.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete()); }
    System.out.println("INFO java " + System.getProperty("java.version") + " " + ManagementFactory.getRuntimeMXBean().getInputArguments() + " rows=" + rows);
    final DatabaseFactory factory = new DatabaseFactory(dir.toString());
    final Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.id INTEGER");
    db.command("sql", "CREATE PROPERTY D.grp INTEGER");
    db.command("sql", "CREATE PROPERTY D.cat STRING");
    db.command("sql", "CREATE PROPERTY D.val DOUBLE");
    db.command("sql", "CREATE PROPERTY D.txt STRING");
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE");

    // docs: the unique check of every inserted row is one lookup
    long b0 = TM.getTotalThreadAllocatedBytes();
    db.begin();
    for (int i = 0; i < rows; i++) {
      db.newDocument("D").set("id", i, "grp", i % 1000, "cat", "c" + (i % 50), "val", i * 0.5, "txt", "text-" + i).save();
      if ((i + 1) % 10_000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    out("docs", "B_per_row", (TM.getTotalThreadAllocatedBytes() - b0) / (double) rows);

    // settle: the layout must not depend on when a background compaction happened to finish (JDK 25 base vs the rest, 2026-10-23).
    // Wait for the async work, then compact to a fixed point (until compact() finds nothing to do), then add a tail of rows that stays
    // under the 10-page schedule threshold, so the lookups below run on compacted series AND a few mutable pages, the same on every run.
    db.async().waitCompletion();
    final TypeIndex ti = db.getSchema().getType("D").getIndexesByProperties("id").getFirst();
    // compact() answers false only below 2 mutable pages and otherwise turns all but the last page(s) into one more series, so "until it finds
    // nothing" never ends: compact while 3 or more mutable pages are left, which is the same state however the background rounds were timed.
    for (int round = 0; round < 10; round++) {
      while (ti.isCompacting()) Thread.sleep(200);
      Thread.sleep(2000);
      while (ti.isCompacting()) Thread.sleep(200);
      if (mutablePagesOf(ti) < 3) break;
      ti.scheduleCompaction();
      ti.compact();
    }
    final int tail = 500_000;
    db.begin();
    for (int i = rows; i < rows + tail; i++) {
      db.newDocument("D").set("id", i, "grp", i % 1000, "cat", "c" + (i % 50), "val", i * 0.5, "txt", "text-" + i).save();
      if ((i + 1) % 10_000 == 0) { db.commit(); db.begin(); }
    }
    db.commit();
    db.async().waitCompletion();
    Thread.sleep(5000);
    while (ti.isCompacting()) Thread.sleep(200);
    final int total = rows + tail;
    long series = 0, mutablePages = 0;
    for (Index bi : ti.getIndexesOnBuckets()) {
      final LSMTreeIndex l = (LSMTreeIndex) bi;
      mutablePages += l.getMutableIndex().getTotalPages();
      final LSMTreeIndexCompacted c = l.getMutableIndex().getSubIndex();
      if (c != null) series += c.getSeriesCount();
    }
    System.out.println("\nINFO layout buckets=" + ti.getIndexesOnBuckets().length + " mutablePagesTotal=" + mutablePages + " compactedSeriesTotal=" + series);

    final int n = 150_000;
    // warm, then measure; keys are fixed so both sides run the same lookups
    for (int pass = 0; pass < 2; pass++) {
      for (final boolean present : new boolean[] { false, true }) {
        long sink = 0; long before = TM.getTotalThreadAllocatedBytes();
        for (int i = 0; i < n; i++) {
          final int key = present ? (int) ((i * 7919L) % total) : total + 1 + i;
          try (IndexCursor c = ti.get(new Object[] { key })) { if (c.hasNext()) { c.next(); sink++; } }
        }
        final long bytes = TM.getTotalThreadAllocatedBytes() - before;
        if (pass == 1) {
          check((present ? "index_get_present: every key found" : "index_get_absent: no key found"), present ? sink == n : sink == 0, sink);
          out(present ? "index_get_present" : "index_get_absent", "B_per_lookup", bytes / (double) n);
        }
      }
    }
    // reads_point: SELECT ... WHERE id = ? (the issue's phase)
    for (int pass = 0; pass < 2; pass++) {
      long sink = 0; long before = TM.getTotalThreadAllocatedBytes();
      for (int i = 0; i < n; i++) {
        try (ResultSet rs = db.query("sql", "SELECT FROM D WHERE id = ?", (int) ((i * 104729L) % total))) { while (rs.hasNext()) { rs.next(); sink++; } }
      }
      final long bytes = TM.getTotalThreadAllocatedBytes() - before;
      if (pass == 1) {
        check("reads_point: one row per query", sink == n, sink);
        out("reads_point", "B_per_query", bytes / (double) n);
      }
    }
    db.close(); factory.close();
    System.out.println("DONE");
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    System.exit(fails == 0 ? 0 : 1);
  }
}
