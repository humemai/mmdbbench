// OPEN-ITEMS #73 step (2) (2026-10-30): page reads per vector query under a BOUNDED page cache, NONE vs INT8 vs BINARY, three paths. See README.md.
// v2 (2026-10-30): real data. DATADIR holds base.npy (N x DIM float32, unit norm), q.npy (1000 held-out queries), gt.npy (1000 x 10 int32 exact top-10 over ALL N base rows, COSINE), meta.json
//   (vector-quant-screen/data/dbpedia-openai3-768-100000). The v1 random-Gaussian data had no neighbourhood structure (recall10 0.16 for NONE) and its run is void (README amendment).
//   prep  DIR DATADIR QUANT               build the Doc type (id INTEGER = base row, title STRING, score DOUBLE, embedding ARRAY_OF_FLOATS), LSM_VECTOR COSINE, only `quantization` varies; rows stream from base.npy
//   query DIR QUANT PATH CACHE_MIB SC NQ DATADIR   warm-up = q rows 800..999, measured = q rows 0..799 cycled to NQ, truth = gt.npy rows 0..199 (no truth step: gt.npy is exact over all N rows)
//         PATH = api-search (findNeighborsFromVector, no record read) | api-read (same, then load each of the k records and read id/title/score) | sql-rid (SELECT @rid ... vectorNeighbors)
//         SC   = default (engine default search cache, 0 = auto) | off (arcadedb.vectorIndex.searchCacheSize = -1)
// One fresh JVM per query step. Counters: PageManager.INSTANCE.getStats() cacheMiss (a logical page access that was not in the page cache = a page read from disk),
// cacheHits (an access answered by the page cache), pagesRead (pages physically loaded). Taken before and after the NQ measured queries (after WARMUP warm-up queries).
// Exit 3 on a wrong row, 4 when the page-cache setting is not in force or a counter is missing/negative or a SQL cell shows no page access. Untimed (us_per_query is information only).
import com.arcadedb.Constants;
import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.IntBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class BoundedPageReads {
  static final int K = 10, EF = 100, WARMUP = 200, NTRUTH = 200;

  static final int QBASE = 800;   // measured queries come from q rows 0..QBASE-1 (cycled up to NQ), warm-up from q rows QBASE..QBASE+WARMUP-1
  static void fail(int rc, String m) { System.out.println(); System.out.println("RESULT FAIL " + m); System.exit(rc); }

  /** a 2-D little-endian C-order .npy (format 1.0 or 2.0) mapped read-only; dtype must be <f4 (floats) or <i4 (ints) */
  static final class Npy {
    final int rows, cols; final FloatBuffer f; final IntBuffer in;
    Npy(Path p, String dtype) throws java.io.IOException {
      try (FileChannel ch = FileChannel.open(p)) {
        final ByteBuffer pre = ByteBuffer.allocate(12); ch.read(pre, 0); final byte[] b = pre.array();
        if ((b[0] & 0xff) != 0x93 || b[1] != 'N' || b[2] != 'U' || b[3] != 'M' || b[4] != 'P' || b[5] != 'Y') throw new IllegalArgumentException("not an npy file: " + p);
        final int major = b[6]; final int hl, off;
        if (major == 1) { hl = (b[8] & 0xff) | ((b[9] & 0xff) << 8); off = 10; }
        else if (major == 2) { hl = (b[8] & 0xff) | ((b[9] & 0xff) << 8) | ((b[10] & 0xff) << 16) | ((b[11] & 0xff) << 24); off = 12; }
        else throw new IllegalArgumentException("npy version " + major + " in " + p);
        final ByteBuffer hh = ByteBuffer.allocate(hl); ch.read(hh, off); final String h = new String(hh.array(), StandardCharsets.ISO_8859_1);
        if (!h.contains("'" + dtype + "'") || !h.contains("'fortran_order': False")) throw new IllegalArgumentException("need " + dtype + " C-order, header of " + p + ": " + h);
        final Matcher mm = Pattern.compile("\\((\\d+), (\\d+)\\)").matcher(h); if (!mm.find()) throw new IllegalArgumentException("no 2-D shape in " + p + ": " + h);
        rows = Integer.parseInt(mm.group(1)); cols = Integer.parseInt(mm.group(2));
        final long bytes = (long) rows * cols * 4; if (off + hl + bytes != ch.size()) throw new IllegalArgumentException(p + " size " + ch.size() + " != header " + (off + hl + bytes));
        final ByteBuffer mb = ch.map(FileChannel.MapMode.READ_ONLY, off + hl, bytes).order(ByteOrder.LITTLE_ENDIAN);
        if (dtype.equals("<f4")) { f = mb.asFloatBuffer(); in = null; } else { in = mb.asIntBuffer(); f = null; }
      }
    }
    float[] row(int i) { final float[] o = new float[cols]; f.get(i * cols, o); return o; }
    int[] irow(int i) { final int[] o = new int[cols]; in.get(i * cols, o); return o; }
  }
  static Npy base(String dir) throws java.io.IOException { return new Npy(Path.of(dir, "base.npy"), "<f4"); }

  // ---- prep ----
  static void prep(String dir, String data, String quant) throws Exception {
    final Npy base = base(data); final int n = base.rows, dim = base.cols;
    final String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}";
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.title STRING");
        db.command("sql", "CREATE PROPERTY Doc.score DOUBLE"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++)
          db.newDocument("Doc").set("id", i).set("title", "entity-" + i).set("score", i * 0.5).set("embedding", base.row(i)).save(); }); }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta);
        for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphNow();
        if (db.countType("Doc", false) != n) fail(4, "PREP-COUNT " + db.countType("Doc", false) + " != " + n);
        System.out.println(); System.out.println("RESULT prep n " + n + " dim " + dim + " quant " + quant + " index " + db.getSchema().getIndexByName("Doc[embedding]").getClass().getSimpleName() + " " + Constants.getVersion());
      }
    }
  }

  // ---- query ----
  static Database db; static LSMVectorIndex idx; static String path;
  static String vn() { return "(SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + ", { efSearch: " + EF + " })))"; }
  static Document load(RID rid) { return db.lookupByRID(rid, true).asDocument(); }
  static RID rid(Object o) { return o instanceof RID ? (RID) o : ((Identifiable) o).getIdentity(); }
  static List<RID> neighbors(float[] v) { List<RID> o = new ArrayList<>(K); for (Pair<RID, Float> p : idx.findNeighborsFromVector(v, K, EF)) o.add(p.getFirst()); return o; }
  static List<RID> sqlRids(float[] v) { List<RID> o = new ArrayList<>(K);
    try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM " + vn(), v)) { while (rs.hasNext()) o.add(rid(rs.next().getProperty("r"))); } return o; }

  /** one query on the chosen path; returns the result RIDs (api-read has also read id/title/score of each) */
  static List<RID> exec(float[] v) {
    switch (path) {
      case "api-search": return neighbors(v);
      case "api-read": { List<RID> r = neighbors(v); for (RID x : r) { Document d = load(x); int id = d.getInteger("id");
          if (!("entity-" + id).equals(d.getString("title")) || d.getDouble("score") != id * 0.5) fail(3, "wrong row " + x); } return r; }
      case "sql-rid": return sqlRids(v);
      default: throw new IllegalArgumentException(path);
    }
  }

  static void query(String dir, String quant, String pathArg, String cacheS, String sc, String nqS, String data) throws Exception {
    path = pathArg; final int cacheMib = Integer.parseInt(cacheS), nq = Integer.parseInt(nqS);
    // the page cache and the search cache are set BEFORE the database opens (PageManager.startup() reads MAX_PAGE_RAM on the first open); the stats below prove it is in force
    GlobalConfiguration.MAX_PAGE_RAM.setValue((long) cacheMib);
    if (sc.equals("off")) GlobalConfiguration.VECTOR_INDEX_SEARCH_CACHE_SIZE.setValue(-1);
    else if (!sc.equals("default")) throw new IllegalArgumentException(sc);
    final Npy bs = base(data), qs = new Npy(Path.of(data, "q.npy"), "<f4"), gt = new Npy(Path.of(data, "gt.npy"), "<i4");
    if (qs.cols != bs.cols || qs.rows < QBASE + WARMUP || gt.rows != qs.rows || gt.cols != K) fail(4, "DATA-SHAPE base " + bs.rows + "x" + bs.cols + " q " + qs.rows + "x" + qs.cols + " gt " + gt.rows + "x" + gt.cols);
    final float[][] warm = new float[WARMUP][], meas = new float[nq][]; final int[][] truth = new int[NTRUTH][];
    for (int i = 0; i < WARMUP; i++) warm[i] = qs.row(QBASE + i);
    for (int i = 0; i < nq; i++) meas[i] = qs.row(i % QBASE);
    for (int i = 0; i < NTRUTH; i++) { truth[i] = gt.irow(i); for (int t : truth[i]) if (t < 0 || t >= bs.rows) fail(4, "TRUTH-ID-RANGE " + t); }
    try (DatabaseFactory f = new DatabaseFactory(dir); Database d = f.open()) {
      db = d;
      final IndexInternal[] parts = ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets();
      idx = (LSMVectorIndex) parts[0];
      // verify the arm, not the file: the quantization the opened index reports must equal the arm label
      if (!idx.getMetadata().quantizationType.name().equals(quant)) fail(4, "ARM-MISMATCH index quantization " + idx.getMetadata().quantizationType + " arm " + quant);
      if (db.countType("Doc", false) != bs.rows) fail(4, "DB-COUNT " + db.countType("Doc", false) + " != base rows " + bs.rows);
      final PageManager.PPageManagerStats s0 = PageManager.INSTANCE.getStats();
      if (s0.maxRAM != (long) cacheMib * 1048576L) fail(4, "SETTING-NOT-IN-FORCE page cache maxRAM " + s0.maxRAM + " expected " + (long) cacheMib * 1048576L);
      System.out.println(); System.out.println("RESULT stamp engine \"" + Constants.getVersion() + "\" java " + System.getProperty("java.version") + " parts " + parts.length + " quant_arg " + quant
          + " max_page_ram_MiB " + s0.maxRAM / 1048576 + " search_cache " + sc + " path " + path + " n " + bs.rows + " dim " + bs.cols + " nq " + nq + " nq_distinct " + Math.min(nq, QBASE));
      for (int i = 0; i < WARMUP; i++) exec(warm[i]);
      final PageManager.PPageManagerStats a = PageManager.INSTANCE.getStats();
      final long t0 = System.nanoTime(); long rows = 0, short_ = 0;
      for (int i = 0; i < nq; i++) { final int n = exec(meas[i]).size(); rows += n; if (n != K) short_++; }
      final long t1 = System.nanoTime();
      final PageManager.PPageManagerStats b = PageManager.INSTANCE.getStats();
      final long miss = b.cacheMiss - a.cacheMiss, hit = b.cacheHits - a.cacheHits, loaded = b.pagesRead - a.pagesRead;
      if (miss < 0 || hit < 0 || loaded < 0) fail(4, "COUNTER-NEGATIVE miss " + miss + " hit " + hit + " loaded " + loaded);
      if (path.equals("sql-rid") && miss + hit == 0) fail(4, "COUNTER-MISSING no page access counted through SQL");
      // recall@10 on the first NTRUTH measured queries, after the counters were read (resolving RIDs to ids reads records, which must not count)
      double rec = 0; int answered = 0;
      for (int i = 0; i < NTRUTH; i++) {
        final Set<Integer> got = new HashSet<>(); for (RID x : exec(meas[i])) got.add(load(x).getInteger("id"));
        int c = 0; for (int t : truth[i]) if (got.contains(t)) c++; rec += c / (double) K; answered++;
      }
      System.out.printf(Locale.ROOT, "%nRESULT arm=%s cache_mib=%d path=%s reads_per_query=%.3f hits_per_query=%.3f recall10=%.4f search_cache=%s pages_loaded_per_query=%.3f cache_ram_after_MiB=%.1f short_results=%d zero_access=%s us_per_query=%.0f (information only, untimed)%n",
          quant, cacheMib, path, miss / (double) nq, hit / (double) nq, rec / answered, sc, loaded / (double) nq, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0, short_,
          (miss + hit == 0), (t1 - t0) / 1e3 / nq);
    }
  }

  public static void main(String[] a) throws Exception {
    switch (a[0]) {
      case "prep": prep(a[1], a[2], a[3]); break;
      case "query": query(a[1], a[2], a[3], a[4], a[5], a[6], a[7]); break;
      default: throw new IllegalArgumentException(a[0]);
    }
  }
}
