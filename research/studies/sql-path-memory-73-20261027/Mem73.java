// OPEN-ITEMS #73 (2026-10-27): does the SQL path of a vector search (SELECT id FROM (SELECT expand(vectorNeighbors(...)))) fill the page cache with the
// documents' fp32 embeddings, so an INT8 index saves less memory through SQL than through the Java API? One fresh JVM per step:
//   build DIR N DIM QUANT          N random unit vectors (seed 7) in Doc (1 bucket), LSM_VECTOR COSINE, QUANT = NONE | INT8, graph built, closed
//   query DIR MODE NQ DIM              MODE = api (LSMVectorIndex.findNeighborsFromVector(q, 10, 100)) | sql (the SQL above, efSearch 100); NQ queries
// Prints RESULT lines: page read cache bytes, heap used after GC, VmRSS, before and after the queries. Untimed.
import com.arcadedb.database.*;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.nio.file.*;
import java.util.*;

public class Mem73 {
  static float[] unit(Random r, int dim) { float[] v = new float[dim]; double s = 0; for (int i = 0; i < dim; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; }
    float n = (float) Math.sqrt(s); for (int i = 0; i < dim; i++) v[i] /= n; return v; }
  static long rssKB() throws Exception { for (String l : Files.readAllLines(Path.of("/proc/self/status"))) if (l.startsWith("VmRSS:")) return Long.parseLong(l.replaceAll("\\D", "")); return -1; }
  static long heapAfterGC() { for (int i = 0; i < 3; i++) { System.gc(); try { Thread.sleep(200); } catch (InterruptedException e) { } } Runtime r = Runtime.getRuntime(); return r.totalMemory() - r.freeMemory(); }
  static void mem(String tag) throws Exception {
    System.out.printf(Locale.ROOT, "RESULT %s page_cache_MiB %.1f heap_gc_MiB %.1f rss_MiB %.1f%n", tag, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0, heapAfterGC() / 1048576.0, rssKB() / 1024.0);
  }

  public static void main(String[] a) throws Exception {
    final String mode = a[0], dir = a[1];
    if (mode.equals("build")) {
      final int n = Integer.parseInt(a[2]), dim = Integer.parseInt(a[3]); final String quant = a[4];
      try (DatabaseFactory f = new DatabaseFactory(dir)) {
        if (f.exists()) f.open().drop();
        try (Database db = f.create()) {
          db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
          final Random r = new Random(7);
          for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) db.newDocument("Doc").set("id", i).set("embedding", unit(r, dim)).save(); }); }
          db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}");
          for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphNow();
          System.out.println("RESULT build n " + n + " dim " + dim + " quant " + quant + " metadata " + db.getSchema().getIndexByName("Doc[embedding]").getClass().getSimpleName());
        }
      }
      return;
    }
    final String qmode = a[2]; final int nq = Integer.parseInt(a[3]), dim = Integer.parseInt(a[4]);
    try (DatabaseFactory f = new DatabaseFactory(dir); Database db = f.open()) {
      final IndexInternal[] parts = ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets();
      final LSMVectorIndex idx = (LSMVectorIndex) parts[0];
      final Random q = new Random(99);
      // warm-up: the first search loads the graph; measured after it so both modes start from a loaded index
      idx.findNeighborsFromVector(unit(q, dim), 10, 100);
      mem("before " + qmode);
      long rows = 0;
      for (int i = 0; i < nq; i++) {
        final float[] v = unit(q, dim);
        if (qmode.equals("api")) rows += idx.findNeighborsFromVector(v, 10, 100).size();
        else try (ResultSet rs = db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))", v)) { while (rs.hasNext()) { rs.next(); rows++; } }
      }
      mem("after " + qmode);
      System.out.println("RESULT rows " + rows + " parts " + parts.length + " java " + System.getProperty("java.version"));
    }
  }
}
