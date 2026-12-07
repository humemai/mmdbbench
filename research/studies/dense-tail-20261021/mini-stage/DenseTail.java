// REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
import com.arcadedb.database.*;
import com.arcadedb.engine.PageManager;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.FileUtils;
import java.io.*;
import java.lang.management.*;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;
import jdk.jfr.*;

/**
 * The l3d dense lane's ArcadeDB arm in Java: Article(vid, embedding), GraphBatch load (WAL on, 10,000 per commit), then
 * CREATE INDEX ... LSM_VECTOR with the lane's DDL (EUCLIDEAN, maxConnections 32, beamWidth 100, addHierarchy true), then
 * 20 held-out warm-up queries and 980 timed ones through vectorNeighbors(k=10, ef=100), as l3d_dense.py does.
 *
 *   build <db> <trainNpy> <n> <NONE|INT8> <storeVectorsInGraph> <tag> [testNpy]   load + index (timed); with testNpy also queries in the same JVM
 *   query <db> <testNpy> <tag>                                                       reopen + queries (cold JVM)
 *
 * System properties: -Dextra=1  n above the file's rows is filled with perturbed copies (deterministic);
 * -Dpasses=3  query passes (pass 1 = lane-faithful first pass, 2 = 980 NEW queries, 3 = pass 1 again);
 * -Dwarm=warmUp|pretouch|both  before the queries; -Djfr=<file> -Djfrpass=<k> (0 = the build)  JFR around that phase only;
 * -Dout=<dir> per-query CSV (pass,q,us,dVecMiss,dDocFetch,dPagesRead,dPgCacheMiss,dEvictRuns,dGcCount,dGcMs).
 */
public class DenseTail {
  static final String Q = "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance";
  static Recording rec;

  static void jfrStart(String file) throws Exception {
    if (file == null) return;
    rec = new Recording(Configuration.getConfiguration("profile"));
    rec.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(1)).withStackTrace();
    rec.enable("jdk.FileRead").withThreshold(Duration.ZERO).withStackTrace();
    rec.enable("jdk.GarbageCollection"); rec.enable("jdk.GCPhasePause");
    rec.setDestination(Path.of(file));
    rec.start();
  }
  static void jfrStop() throws Exception { if (rec != null) { rec.stop(); rec.close(); rec = null; } }

  static float[] vec(Npy a, int i) {
    int rows = a.rows;
    float[] v = a.floats(i % rows);
    if (i >= rows) {
      Random r = new Random(1000003L * (i / rows) + i);
      for (int j = 0; j < v.length; j++) v[j] += (float) (r.nextGaussian() * 6.0);
    }
    return v;
  }
  static String j(Object... kv) {
    StringBuilder sb = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) {
      if (i > 0) sb.append(',');
      Object v = kv[i + 1];
      sb.append('"').append(kv[i]).append("\":").append(v instanceof String ? "\"" + v + "\"" : String.valueOf(v));
    }
    return sb.append('}').toString();
  }
  static void ev(Object... kv) { System.out.println("RESULT " + j(kv)); }
  static long gcCount() { long c = 0; for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) c += b.getCollectionCount(); return c; }
  static long gcMs() { long c = 0; for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) c += b.getCollectionTime(); return c; }

  static LSMVectorIndex idx(Database db) {
    return (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Article[embedding]")).getIndexesOnBuckets()[0];
  }
  static long st(Map<String, Long> m, String k) { Long v = m.get(k); return v == null ? 0 : v; }

  static double pct(double[] s, double p) { double[] c = s.clone(); Arrays.sort(c); return c[Math.min(c.length - 1, (int) Math.ceil(p * c.length) - 1)]; }

  /** one pass over test[from, to); returns per-query ms. */
  static double[] pass(Database db, Npy test, int from, int to, String tag, int passNo, PrintWriter csv) {
    LSMVectorIndex ix = idx(db);
    PageManager pm = ((DatabaseInternal) db).getPageManager();
    double[] ms = new double[to - from];
    long g0 = gcCount(), gm0 = gcMs();
    Map<String, Long> s0 = ix.getStats();
    var p0 = pm.getStats();
    for (int q = from; q < to; q++) {
      float[] qv = test.floats(q);
      Map<String, Long> a = ix.getStats();
      var pa = pm.getStats();
      long gc0 = gcCount(), gcm0 = gcMs();
      long t = System.nanoTime();
      ResultSet rs = db.query("sql", Q, "Article[embedding]", qv, 10, 100);
      int n = 0; while (rs.hasNext()) { rs.next().getProperty("vid"); n++; }
      rs.close();
      long us = (System.nanoTime() - t) / 1000;
      ms[q - from] = us / 1000.0;
      if (csv != null) {
        Map<String, Long> b = ix.getStats();
        var pb = pm.getStats();
        csv.println(passNo + "," + q + "," + us + "," + (st(b, "vectorCacheMisses") - st(a, "vectorCacheMisses")) + ","
            + (st(b, "vectorFetchFromDocuments") - st(a, "vectorFetchFromDocuments")) + "," + (pb.pagesRead - pa.pagesRead) + ","
            + (pb.cacheMiss - pa.cacheMiss) + "," + (pb.evictionRuns - pa.evictionRuns) + "," + (gcCount() - gc0) + "," + (gcMs() - gcm0));
      }
    }
    Map<String, Long> s1 = ix.getStats();
    var p1 = pm.getStats();
    ev("event", "pass", "tag", tag, "pass", passNo, "n", ms.length, "p50_ms", pct(ms, .5), "p95_ms", pct(ms, .95), "p99_ms", pct(ms, .99),
        "max_ms", pct(ms, 1.0), "mean_ms", Arrays.stream(ms).average().orElse(0), "first_ms", ms[0],
        "vec_cache_miss", st(s1, "vectorCacheMisses") - st(s0, "vectorCacheMisses"), "vec_cache_hit", st(s1, "vectorCacheHits") - st(s0, "vectorCacheHits"),
        "doc_fetch", st(s1, "vectorFetchFromDocuments") - st(s0, "vectorFetchFromDocuments"), "graph_fetch", st(s1, "vectorFetchFromGraph") - st(s0, "vectorFetchFromGraph"),
        "quant_fetch", st(s1, "vectorFetchFromQuantized") - st(s0, "vectorFetchFromQuantized"),
        "pages_read", p1.pagesRead - p0.pagesRead, "pgcache_hit", p1.cacheHits - p0.cacheHits, "pgcache_miss", p1.cacheMiss - p0.cacheMiss,
        "read_cache_pages", p1.readCachePages, "max_page_ram_mb", p1.maxRAM >> 20, "evict_runs", p1.evictionRuns - p0.evictionRuns, "pages_evicted", p1.pagesEvicted - p0.pagesEvicted, "gc_count", gcCount() - g0, "gc_ms", gcMs() - gm0);
    return ms;
  }

  static void queries(Database db, Npy test, String tag) throws Exception {
    String out = System.getProperty("out");
    int passes = Integer.getInteger("passes", 3);
    String warm = System.getProperty("warm", "");
    if (warm.equals("warmUp") || warm.equals("both")) {
      long t = System.nanoTime(); idx(db).warmUp(); ev("event", "warmUp", "tag", tag, "s", (System.nanoTime() - t) / 1e9);
    }
    if (warm.equals("pretouch") || warm.equals("both")) {
      long t = System.nanoTime();
      ResultSet rs = db.query("sql", "SELECT count(*) AS c, sum(embedding[0]) AS s FROM Article"); rs.next(); rs.close();
      ev("event", "pretouch", "tag", tag, "s", (System.nanoTime() - t) / 1e9);
    }
    PrintWriter csv = out == null ? null : new PrintWriter(new FileWriter(out + "/" + tag + ".csv"));
    if (csv != null) csv.println("pass,q,us,dVecMiss,dDocFetch,dPagesRead,dPgCacheMiss,dEvictRuns,dGcCount,dGcMs");
    // 20 held-out warm-up queries (test[980..1000)), first one is the cell's cold number; then 980 timed.
    long t = System.nanoTime();
    pass(db, test, 980, 1000, tag + "-warmup20", 0, csv);
    String jf = System.getProperty("jfr"); int jp = Integer.getInteger("jfrpass", 1);
    for (int p = 1; p <= passes; p++) {
      int from = p == 2 ? 1000 : 0, to = p == 2 ? 1980 : 980;
      if (p == jp) jfrStart(jf);
      pass(db, test, from, to, tag, p, csv);
      if (p == jp) jfrStop();
    }
    if (csv != null) csv.close();
  }

  static Database open(String path) { return new DatabaseFactory(path).open(); }

  public static void main(String[] a) throws Exception {
    ev("event", "env", "java", System.getProperty("java.version"), "cpus", Runtime.getRuntime().availableProcessors(), "maxHeapMb", Runtime.getRuntime().maxMemory() >> 20);
    if (a[0].equals("query")) {
      Npy test = new Npy(a[2]);
      long t = System.nanoTime();
      try (Database db = open(a[1])) {
        ev("event", "open", "tag", a[3], "s", (System.nanoTime() - t) / 1e9);
        queries(db, test, a[3]);
      }
      return;
    }
    Npy tr = new Npy(a[2]);
    int n = Integer.parseInt(a[3]);
    String quant = a[4]; boolean store = Boolean.parseBoolean(a[5]); String tag = a[6];
    FileUtils.deleteRecursively(new File(a[1]));
    try (Database db = new DatabaseFactory(a[1]).create()) {
      db.command("sql", "CREATE VERTEX TYPE Article");
      db.command("sql", "CREATE PROPERTY Article.vid INTEGER");
      db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS");
      long t0 = System.nanoTime();
      final int B = 10000;
      try (GraphBatch gb = GraphBatch.builder(db).withBatchSize(B).withCommitEvery(B).withWAL(true).build()) {
        for (int s = 0; s < n; s += B) {
          int m = Math.min(B, n - s);
          Object[][] props = new Object[m][];
          for (int i = 0; i < m; i++) props[i] = new Object[] { "vid", s + i, "embedding", vec(tr, s + i) };
          gb.createVertices("Article", props);
        }
      }
      double ingest = (System.nanoTime() - t0) / 1e9;
      ev("event", "ingest", "tag", tag, "n", n, "s", ingest);
      long gc0 = gcCount(), gm0 = gcMs();
      if (Integer.getInteger("jfrpass", 1) == 0) jfrStart(System.getProperty("jfr"));
      long t1 = System.nanoTime();
      db.command("sql", "CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { \"dimensions\": " + tr.cols + ", \"similarity\": \"EUCLIDEAN\", "
          + "\"maxConnections\": 32, \"beamWidth\": 100, " + (quant.equals("NONE") ? "" : "\"quantization\": \"" + quant + "\", ")
          + "\"storeVectorsInGraph\": " + store + ", \"addHierarchy\": true }");
      double index = (System.nanoTime() - t1) / 1e9;
      if (Integer.getInteger("jfrpass", 1) == 0) jfrStop();
      ev("event", "index", "tag", tag, "n", n, "s", index, "vec_per_s_index", n / index, "vec_per_s_total", n / (index + ingest), "gc_count", gcCount() - gc0, "gc_ms", gcMs() - gm0,
          "build_parallelism", idx(db).getStats().get("graphBuildParallelism"));
      if (a.length > 7) queries(db, new Npy(a[7]), tag + "-inproc");
    }
    long bytes = 0; for (File f : new File(a[1]).listFiles()) bytes += f.length();
    ev("event", "disk", "tag", tag, "bytes", bytes);
  }
}
