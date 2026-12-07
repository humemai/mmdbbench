// LsmScanAlloc DB FAMILY [BASE=2000000] [W1=300000] [PER_TX=10000] [CHUNK=100000] [SCANS=3] [LOOK=500000]  (engine-alloc-prs-ab-laptop-20261026; REMOVE WHEN the upstream PRs #10682 and #10681 are merged or withdrawn)
// Documents {id, grp, cat, val, txt} (the record of PendingInsertGC.java), one UNIQUE LSM index on id, one client thread. Every figure is printed as "RESULT name value unit"; the run is valid only with the last line "CHECK ok lsmscan".
//   setup  BASE documents (ids 0,2,4,..., PER_TX per transaction), then ONE explicit compaction of every bucket index: compacted series + bloom filters + (almost) no mutable pages. Background compaction is switched OFF
//          (INDEX_COMPACTION_MIN_PAGES_SCHEDULE = 0, as the PR's own allocation test does) so that the page structure every lookup walks is the same in every arm and round.
//   W1     W1 unique-key inserts in chunks of CHUNK documents: odd ids spread over the whole key range (a fixed permutation), so every unique check probes the bloom filters of the compacted series and searches the mutable pages.
//          Wall and allocation of the insert loops only; after every chunk an UNTIMED explicit compaction (compaction keeps up, as it does in the default configuration), so the mutable pages a check walks stay few and equal in every arm.
//   W2     SCANS full scans of the type (BASE+W1 rows) of each kind, with a WHERE on the UNINDEXED property grp or cat: SQL count(*), SQL projection (id, val) and the Java iterateType loop (BucketIterator, issue #10655).
//   W3     LOOK indexed point lookups of keys that exist (half base ids, half W1 ids) and LOOK of keys that do not exist (odd ids inside the key range, never inserted): db.lookupByKey, the index path only.
// Allocation is the client thread's own (com.sun.management.ThreadMXBean.getCurrentThreadAllocatedBytes): per inserted row, per scanned row, per lookup. Wall is System.nanoTime around the loops.
// Run with FAMILY g1 (JDK 25, default GC, -Xmx4g, no compact object headers: what the arcadedb-jvm wheel runs) or serial (JDK 21, -XX:+UseSerialGC -Xmn48m, -Xmx3g: the model of the native library); the program checks that the GC is the one named.
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.Record;
import com.arcadedb.index.Index;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Method;
import java.util.Iterator;
import java.util.SplittableRandom;

public class LsmScanAlloc {
  static final com.sun.management.ThreadMXBean TMX = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  static int base, w1;
  static int bad = 0;

  static void part(final boolean ok, final String what) {
    System.out.println("\nCHECK part " + (ok ? "ok " : "FAIL ") + what);
    if (!ok) bad++;
  }

  static long[] gc() { // collections, ms of the stop-the-world collectors (the concurrent G1 bean is not a pause)
    long c = 0, ms = 0;
    for (final GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      if (b.getName().contains("Concurrent") || b.getCollectionCount() < 0) continue;
      c += b.getCollectionCount();
      ms += b.getCollectionTime();
    }
    return new long[] { c, ms };
  }

  static long ns, al, gcCount, gcMs;                // the phase in progress
  static double accMs, accAl, accGcMs, accGcCount;  // totals of the closed laps of the phase

  static void lap() {
    final long[] g = gc();
    gcCount = g[0];
    gcMs = g[1];
    al = TMX.getCurrentThreadAllocatedBytes();
    ns = System.nanoTime();
  }

  static void endLap() {
    final long n = System.nanoTime(), a = TMX.getCurrentThreadAllocatedBytes();
    final long[] g = gc();
    accMs += (n - ns) / 1e6;
    accAl += a - al;
    accGcMs += g[1] - gcMs;
    accGcCount += g[0] - gcCount;
  }

  static void reset() { accMs = accAl = accGcMs = accGcCount = 0; }

  static void emit(final String name, final double ms, final double alloc, final double rows, final String perWhat) {
    System.out.printf("%nRESULT %s_ms %.1f ms%n", name, ms);
    System.out.printf("%nRESULT %s_alloc_per_%s %.1f B%n", name, perWhat, alloc / rows);
    System.out.printf("%nRESULT %s_gc_ms %.1f ms%n", name, accGcMs);
    System.out.printf("%nRESULT %s_gc_count %.0f n%n", name, accGcCount);
  }

  static int perm(final int j) { return (int) (((long) j * 1000003L) % base); }

  static int idOf(final int n) { return n < base ? 2 * n : 2 * perm(n - base) + 1; } // n = ordinal of the document

  static void insert(final Database db, final int a, final int b, final int perTx) {
    for (int from = a; from < b; from += perTx) {
      final int f = from, t = Math.min(from + perTx, b);
      db.transaction(() -> {
        for (int n = f; n < t; n++)
          db.newDocument("D").set("id", idOf(n)).set("grp", n % 1000).set("cat", "cat" + (n % 50)).set("val", n * 0.5).set("txt", "text-" + n + "-xxxxxxxxxxxxxxxxxxxxxxxx").save();
      });
    }
  }

  static Object call(final Object o, final String m) throws Exception {
    for (Class<?> c = o.getClass(); c != null; c = c.getSuperclass()) {
      try {
        final Method x = c.getDeclaredMethod(m);
        x.setAccessible(true);
        return x.invoke(o);
      } catch (final NoSuchMethodException e) { /* next superclass */ }
    }
    throw new NoSuchMethodException(m);
  }

  /** {bucket indexes, compacted series, bucket indexes with a bloom filter, mutable pages} summed over the bucket indexes of the type index (reflection: the accessors are not all public). */
  static int[] shape(final TypeIndex ti) throws Exception {
    int subs = 0, series = 0, bloom = 0, pages = 0;
    for (final IndexInternal ix : ti.getIndexesOnBuckets()) {
      subs++;
      final Object mut = call(ix, "getMutableIndex");
      pages += (Integer) call(mut, "getTotalPages");
      final Object sub = call(mut, "getSubIndex");
      if (sub != null) {
        series += (Integer) call(sub, "getSeriesCount");
        if (call(sub, "getBloomFilter") != null) bloom++;
      }
    }
    return new int[] { subs, series, bloom, pages };
  }

  static void compactAll(final TypeIndex ti) throws Exception {
    for (final IndexInternal ix : ti.getIndexesOnBuckets()) {
      ix.scheduleCompaction();
      ix.compact();
    }
  }

  public static void main(final String[] a) throws Exception {
    final String family = a[1];
    base = a.length > 2 ? Integer.parseInt(a[2]) : 2000000;
    w1 = a.length > 3 ? Integer.parseInt(a[3]) : 300000;
    final int perTx = a.length > 4 ? Integer.parseInt(a[4]) : 10000, chunk = a.length > 5 ? Integer.parseInt(a[5]) : 100000;
    final int scans = a.length > 6 ? Integer.parseInt(a[6]) : 3, look = a.length > 7 ? Integer.parseInt(a[7]) : 500000;
    final int total = base + w1;
    GlobalConfiguration.INDEX_COMPACTION_MIN_PAGES_SCHEDULE.setValue(0);
    // flags and GC: the figures mean nothing on another collector
    final StringBuilder gcs = new StringBuilder();
    for (final GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) gcs.append(b.getName()).append(';');
    final boolean g1 = gcs.toString().contains("G1 Young Generation"), copy = gcs.toString().contains("Copy");
    part(family.equals("g1") ? g1 : copy && !g1, "GC is the family's: " + family + " (" + gcs + ")");
    String compact = "n/a";
    try {
      compact = String.valueOf(java.lang.management.ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class).getVMOption("UseCompactObjectHeaders").getValue());
    } catch (final Exception e) { /* JDK 21 has no such option */ }
    part(!compact.equals("true"), "compact object headers off (" + compact + ")");
    System.out.printf("%nINFO engine %s, java %s, family %s, gc %s, base=%d w1=%d perTx=%d chunk=%d scans=%d look=%d%n", com.arcadedb.Constants.getVersion(), System.getProperty("java.version"), family, gcs, base, w1, perTx, chunk, scans, look);
    System.out.printf("%nRESULT heap_max_mib %.0f MiB%n", Runtime.getRuntime().maxMemory() / 1048576.0);


    final Database db = new DatabaseFactory(a[0]).create();
    try {
      db.command("sql", "CREATE DOCUMENT TYPE D");
      db.command("sql", "CREATE PROPERTY D.id INTEGER");
      db.command("sql", "CREATE PROPERTY D.grp INTEGER");
      db.command("sql", "CREATE PROPERTY D.cat STRING");
      db.command("sql", "CREATE PROPERTY D.val DOUBLE");
      db.command("sql", "CREATE PROPERTY D.txt STRING");
      db.command("sql", "CREATE INDEX ON D (id) UNIQUE");
      final TypeIndex ti = db.getSchema().getType("D").getIndexesByProperties("id").get(0);
      part(ti.isUnique(), "index D[id] is UNIQUE");

      // ---- setup: BASE documents, one explicit compaction
      reset();
      lap();
      insert(db, 0, base, perTx);
      endLap();
      emit("setup_load", accMs, accAl, base, "row");
      compactAll(ti);
      final int[] s0 = shape(ti);
      System.out.printf("%nRESULT bucket_indexes %d n%n", s0[0]);
      System.out.printf("%nINFO after the base compaction: bucket indexes %d, compacted series %d, with bloom filter %d, mutable pages %d%n", s0[0], s0[1], s0[2], s0[3]);
      part(db.countType("D", false) == base, "count after the base load = " + base);
      part(s0[1] >= s0[0] && s0[2] == s0[0], "every bucket index has a compacted series with a bloom filter after the base compaction");
      System.gc();

      // ---- W1: unique-key inserts, chunks, untimed compaction between them
      reset();
      for (int from = base; from < total; from += chunk) {
        final int to = Math.min(from + chunk, total);
        lap();
        insert(db, from, to, perTx);
        endLap();
        compactAll(ti);
      }
      emit("w1_insert", accMs, accAl, w1, "row");
      final int[] s1 = shape(ti);
      System.out.printf("%nINFO after W1: bucket indexes %d, compacted series %d, with bloom filter %d, mutable pages %d%n", s1[0], s1[1], s1[2], s1[3]);
      part(db.countType("D", false) == total, "count after W1 = " + total);
      part(s1[1] >= s0[1] + s1[0] && s1[2] == s1[0], "W1 compactions added a series to every bucket index");
      int sample = 0;
      for (int j = 0; j < w1; j += Math.max(1, w1 / 1000)) {
        final IndexCursor c = db.lookupByKey("D", "id", 2 * perm(j) + 1);
        if (c.hasNext()) sample++;
      }
      part(sample == (w1 + Math.max(1, w1 / 1000) - 1) / Math.max(1, w1 / 1000), "sampled W1 keys are all found (" + sample + ")");
      System.gc();

      // ---- W2: scans
      long expCount = 0, expRows = 0, expId = 0;
      double expVal = 0;
      for (int n = 0; n < total; n++) {
        if (n % 1000 == 17) expCount++;
        if (n % 50 == 7) { expRows++; expId += idOf(n); expVal += n * 0.5; }
      }
      double w2Ms = 0, w2Al = 0, w2Gc = 0, w2Gcn = 0;
      long gotCount = 0, gotRows = 0, gotId = 0, gotIter = 0;
      double gotVal = 0;
      reset();
      lap();
      for (int s = 0; s < scans; s++)
        try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = 17")) { gotCount += ((Number) rs.next().getProperty("c")).longValue(); }
      endLap();
      emit("w2_count", accMs, accAl, (double) scans * total, "row");
      w2Ms += accMs; w2Al += accAl; w2Gc += accGcMs; w2Gcn += accGcCount;
      reset();
      lap();
      for (int s = 0; s < scans; s++)
        try (ResultSet rs = db.query("sql", "SELECT id, val FROM D WHERE cat = 'cat7'")) {
          while (rs.hasNext()) { final Result r = rs.next(); gotRows++; gotId += ((Number) r.getProperty("id")).longValue(); gotVal += ((Number) r.getProperty("val")).doubleValue(); }
        }
      endLap();
      emit("w2_proj", accMs, accAl, (double) scans * total, "row");
      w2Ms += accMs; w2Al += accAl; w2Gc += accGcMs; w2Gcn += accGcCount;
      reset();
      lap();
      for (int s = 0; s < scans; s++) {
        final Iterator<Record> it = db.iterateType("D", false);
        while (it.hasNext()) { final Integer g = it.next().asDocument().getInteger("grp"); if (g != null && g == 17) gotIter++; }
      }
      endLap();
      emit("w2_iter", accMs, accAl, (double) scans * total, "row");
      w2Ms += accMs; w2Al += accAl; w2Gc += accGcMs; w2Gcn += accGcCount;
      System.out.printf("%nRESULT w2_scan_ms %.1f ms%n", w2Ms);
      System.out.printf("%nRESULT w2_scan_alloc_per_row %.1f B%n", w2Al / (3.0 * scans * total));
      System.out.printf("%nRESULT w2_scan_gc_ms %.1f ms%n", w2Gc);
      part(gotCount == expCount * scans, "SQL count(*) = " + expCount + " per scan (" + gotCount + " in " + scans + ")");
      part(gotRows == expRows * scans && gotId == expId * scans && Math.abs(gotVal - expVal * scans) < 1e-6 * Math.max(1, expVal * scans), "SQL projection rows " + expRows + ", sum(id) and sum(val) per scan (" + gotRows + ")");
      part(gotIter == expCount * scans, "iterateType filter count = " + expCount + " per scan (" + gotIter + ")");
      System.gc();

      // ---- W3: indexed point lookups, present then absent
      final SplittableRandom rnd = new SplittableRandom(42);
      final int[] present = new int[look], absent = new int[look];
      for (int i = 0; i < look; i++) {
        present[i] = (i % 2 == 0) ? 2 * rnd.nextInt(base) : 2 * perm(rnd.nextInt(w1)) + 1;
        absent[i] = 2 * perm(w1 + rnd.nextInt(base - w1)) + 1;
      }
      int foundP = 0, foundA = 0;
      reset();
      lap();
      for (int i = 0; i < look; i++) if (db.lookupByKey("D", "id", present[i]).hasNext()) foundP++;
      endLap();
      emit("w3_present", accMs, accAl, look, "lookup");
      double w3Ms = accMs, w3Al = accAl, w3Gc = accGcMs;
      reset();
      lap();
      for (int i = 0; i < look; i++) if (db.lookupByKey("D", "id", absent[i]).hasNext()) foundA++;
      endLap();
      emit("w3_absent", accMs, accAl, look, "lookup");
      w3Ms += accMs; w3Al += accAl; w3Gc += accGcMs;
      System.out.printf("%nRESULT w3_lookup_ms %.1f ms%n", w3Ms);
      System.out.printf("%nRESULT w3_lookup_alloc_per_lookup %.1f B%n", w3Al / (2.0 * look));
      System.out.printf("%nRESULT w3_lookup_gc_ms %.1f ms%n", w3Gc);
      part(foundP == look, "every present key found (" + foundP + " of " + look + ")");
      part(foundA == 0, "no absent key found (" + foundA + ")");

      // ---- uniqueness still enforced
      boolean dup = false;
      try {
        db.transaction(() -> db.newDocument("D").set("id", 0).set("grp", 0).set("cat", "x").set("val", 0.0).set("txt", "dup").save());
      } catch (final RuntimeException e) {
        dup = e.getClass().getSimpleName().contains("Duplicated") || String.valueOf(e.getMessage()).contains("Duplicated");
      }
      part(dup, "a duplicate id is refused");
      part(db.countType("D", false) == total, "count at the end = " + total);
    } finally {
      db.close();
    }
    System.out.println(bad == 0 ? "\nCHECK ok lsmscan" : "\nCHECK FAIL lsmscan (" + bad + " part(s))");
  }
}
