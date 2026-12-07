import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Document;
import com.arcadedb.database.MutableDocument;
import com.arcadedb.database.RID;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;

import java.io.File;
import java.util.*;

/**
 * LSM_VECTOR with BINARY quantization: how much of a query goes to reading the rerank candidates through the record layer?
 *
 * Builds N seeded random unit vectors (property type ARRAY_OF_FLOATS, one bucket), creates the index with the same
 * SQL and metadata as the study this comes from (dimensions, COSINE, quantization BINARY; every graph setting at its default),
 * closes and reopens the database, then times three things per query, in microseconds, after warm-up:
 *
 *   A  findNeighbors(q, k, ef, rerank): the engine's BINARY search; the walk asks for max(k * rerank, ef) candidates
 *      and rerankOnStoredVectors reads each candidate's vector with one record lookup.
 *   B  the same with rerank 0 (the engine still reranks max(k, ef) candidates, so this has a smaller walk AND fewer reads).
 *   C  only the reads: lookupByRID(rid, false) + Document.get(vectorProperty) for the candidates of A, which is what
 *      readRecordVectorArray does per candidate (the pool is the answer of a k = pool search of the same walk).
 *
 * Usage: java BinaryRerankCost [key=value ...]   (defaults in brackets)
 *   n=[100000] dims=[1536] q=[1000] k=[10] ef=[20] rerank=[10] warm=[5] passes=[5] seed=[42] dir=[./db] recall=[false]
 * recall=true also prints recall@10 of A and B against a brute-force scan (first 200 queries; slow at large n).
 */
public class BinaryRerankCost {
  static final String TYPE = "Doc", PROP = "embedding";

  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>();
    for (final String s : args) { final int i = s.indexOf('='); a.put(s.substring(0, i), s.substring(i + 1)); }
    final int n = Integer.parseInt(a.getOrDefault("n", "100000")), dims = Integer.parseInt(a.getOrDefault("dims", "1536"));
    final int nq = Integer.parseInt(a.getOrDefault("q", "1000")), k = Integer.parseInt(a.getOrDefault("k", "10"));
    final int ef = Integer.parseInt(a.getOrDefault("ef", "20")), rerank = Integer.parseInt(a.getOrDefault("rerank", "10"));
    final int warm = Integer.parseInt(a.getOrDefault("warm", "5")), passes = Integer.parseInt(a.getOrDefault("passes", "5"));
    final long seed = Long.parseLong(a.getOrDefault("seed", "42"));
    final String dir = a.getOrDefault("dir", "./db");
    final boolean recall = Boolean.parseBoolean(a.getOrDefault("recall", "false"));

    System.out.printf("java %s, n=%d dims=%d q=%d k=%d ef=%d rerank=%d warm=%d passes=%d seed=%d%n",
        System.getProperty("java.version"), n, dims, nq, k, ef, rerank, warm, passes, seed);
    new File(dir).mkdirs();
    final String path = new File(dir, "binary-rerank-cost").getPath();

    // Build: the vectors are generated row by row from a per-row seed, so nothing keeps the whole set on the heap.
    final DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE " + TYPE);
    db.command("sql", "CREATE PROPERTY " + TYPE + ".id LONG");
    db.command("sql", "CREATE PROPERTY " + TYPE + "." + PROP + " ARRAY_OF_FLOATS");
    long t = System.nanoTime();
    for (int b = 0; b < n; b += 5000) {
      db.begin();
      for (int i = b; i < Math.min(n, b + 5000); i++) {
        final MutableDocument doc = db.newDocument(TYPE);
        doc.set("id", (long) i);
        doc.set(PROP, unitVector(seed * 1_000_003L + i, dims));
        doc.save();
      }
      db.commit();
    }
    System.out.printf("ingest %.1f s%n", (System.nanoTime() - t) / 1e9);
    t = System.nanoTime();
    db.command("sql", "CREATE INDEX ON " + TYPE + " (" + PROP + ") LSM_VECTOR METADATA "
        + "{\"dimensions\": " + dims + ", \"similarity\": \"COSINE\", \"quantization\": \"BINARY\"}");
    lsm(db).buildVectorGraphIfPending(null);
    System.out.printf("create index + graph %.1f s%n", (System.nanoTime() - t) / 1e9);
    db.close();
    factory.close();

    // Query on the reopened database, as a service would.
    final DatabaseFactory factory2 = new DatabaseFactory(path);
    db = factory2.open();
    final LSMVectorIndex idx = lsm(db);
    final float[][] queries = new float[nq][];
    for (int i = 0; i < nq; i++)
      queries[i] = unitVector(-(seed * 7_919L + i) - 1, dims);

    final int pool = Math.max(k * Math.max(1, rerank), ef);
    final long[] ta = new long[passes * nq], tb = new long[passes * nq], tc = new long[passes * nq];
    for (int pass = -warm; pass < passes; pass++) {
      for (int i = 0; i < nq; i++) {
        final float[] q = queries[i];
        long s = System.nanoTime();
        final List<Pair<RID, Float>> ra = idx.findNeighbors(q, k, ef, rerank, null, WorkGuard.forCommandDeadline(null));
        final long da = System.nanoTime() - s;
        s = System.nanoTime();
        final List<Pair<RID, Float>> rb = idx.findNeighbors(q, k, ef, 0, null, WorkGuard.forCommandDeadline(null));
        final long db_ = System.nanoTime() - s;
        if (ra.size() != k || rb.size() != k)
          throw new IllegalStateException("short answer: " + ra.size() + " / " + rb.size());
        // C: the candidate pool of A, then only the reads
        final List<Pair<RID, Float>> poolRids = idx.findNeighbors(q, pool, ef, 1, null, WorkGuard.forCommandDeadline(null));
        s = System.nanoTime();
        long sink = 0;
        for (final Pair<RID, Float> p : poolRids) {
          final Document d = db.lookupByRID(p.getFirst(), false).asDocument();
          final Object raw = d.get(PROP);
          sink += raw instanceof float[] f ? f.length : ((Collection<?>) raw).size();
        }
        final long dc = System.nanoTime() - s;
        if (sink != (long) poolRids.size() * dims)
          throw new IllegalStateException("unexpected vector length");
        if (pass >= 0) { ta[pass * nq + i] = da; tb[pass * nq + i] = db_; tc[pass * nq + i] = dc; }
      }
    }
    System.out.printf("A findNeighbors(k=%d, ef=%d, rerank=%d), %d candidates read: %s%n", k, ef, rerank, pool, stats(ta));
    System.out.printf("B findNeighbors(k=%d, ef=%d, rerank=0), %d candidates read: %s%n", k, ef, Math.max(k, ef), stats(tb));
    System.out.printf("C reads only: lookupByRID + get of the %d candidates of A: %s%n", pool, stats(tc));
    System.out.printf("C / A at p50 = %.3f%n", (double) median(tc) / median(ta));

    if (recall) {
      final int r = Math.min(nq, 200);
      final Map<RID, Integer> idOf = new HashMap<>();
      final Iterator<? extends com.arcadedb.database.Record> it = db.iterateType(TYPE, false);
      while (it.hasNext()) { final Document d = it.next().asDocument(); idOf.put(d.getIdentity(), ((Number) d.get("id")).intValue()); }
      final int[][] truth = bruteForce(seed, n, dims, queries, r, k);
      int hitA = 0, hitB = 0;
      for (int i = 0; i < r; i++) {
        hitA += overlap(truth[i], idx.findNeighbors(queries[i], k, ef, rerank, null, WorkGuard.forCommandDeadline(null)), idOf);
        hitB += overlap(truth[i], idx.findNeighbors(queries[i], k, ef, 0, null, WorkGuard.forCommandDeadline(null)), idOf);
      }
      System.out.printf("recall@%d over %d queries: A %.3f, B %.3f (random vectors: a timing fixture, not a quality claim)%n",
          k, r, hitA / (double) (r * k), hitB / (double) (r * k));
    }
    db.close();
    factory2.close();
  }

  static LSMVectorIndex lsm(final Database db) {
    final TypeIndex ti = (TypeIndex) db.getSchema().getIndexByName(TYPE + "[" + PROP + "]");
    if (ti.getIndexesOnBuckets().length != 1)
      throw new IllegalStateException("expected one bucket index");
    return (LSMVectorIndex) ti.getIndexesOnBuckets()[0];
  }

  static float[] unitVector(final long seed, final int dims) {
    final Random rnd = new Random(seed);
    final float[] v = new float[dims];
    double norm = 0;
    for (int i = 0; i < dims; i++) { v[i] = (float) rnd.nextGaussian(); norm += (double) v[i] * v[i]; }
    final float inv = (float) (1 / Math.sqrt(norm));
    for (int i = 0; i < dims; i++) v[i] *= inv;
    return v;
  }

  static int[][] bruteForce(final long seed, final int n, final int dims, final float[][] queries, final int r, final int k) {
    final float[][] score = new float[r][k]; final int[][] id = new int[r][k];
    for (final float[] s : score) Arrays.fill(s, -Float.MAX_VALUE);
    for (int row = 0; row < n; row++) {
      final float[] v = unitVector(seed * 1_000_003L + row, dims);
      for (int qi = 0; qi < r; qi++) {
        float dot = 0; final float[] q = queries[qi];
        for (int j = 0; j < dims; j++) dot += v[j] * q[j];
        int w = 0;
        for (int j = 1; j < k; j++) if (score[qi][j] < score[qi][w]) w = j;
        if (dot > score[qi][w]) { score[qi][w] = dot; id[qi][w] = row; }
      }
    }
    return id;
  }

  static int overlap(final int[] truth, final List<Pair<RID, Float>> got, final Map<RID, Integer> idOf) {
    int hit = 0;
    for (final Pair<RID, Float> p : got) { final int g = idOf.get(p.getFirst()); for (final int t : truth) if (t == g) { hit++; break; } }
    return hit;
  }

  static long median(final long[] ns) { final long[] c = ns.clone(); Arrays.sort(c); return c[c.length / 2]; }

  static String stats(final long[] ns) {
    final long[] c = ns.clone(); Arrays.sort(c);
    double sum = 0; for (final long x : c) sum += x;
    return String.format("p50 %.1f us, mean %.1f us, p99 %.1f us (%d timings)", c[c.length / 2] / 1e3, sum / c.length / 1e3, c[(int) (c.length * 0.99)] / 1e3, c.length);
  }
}
