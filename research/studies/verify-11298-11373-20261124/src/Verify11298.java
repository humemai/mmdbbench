import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;

import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.security.MessageDigest;
import java.util.*;

/**
 * Queries an EXISTING database built by BinaryRerankCost (the repro of ArcadeData/arcadedb#11298; type Doc, property embedding,
 * LSM_VECTOR BINARY) and prints, for the engine on the classpath: p50 / p99 of findNeighbors(q, k, ef, rerank) and of the same
 * call with rerank 0, the bytes the calling thread allocates per call (p50), and a SHA-256 over every answer (RID and the bits of the
 * score of each of the k results, every query), so two engines can be compared on the same database bytes.
 *
 * usage: java Verify11298 dir=<dir holding binary-rerank-cost> label=<text> [dims=1536 q=1000 k=10 ef=20 rerank=10 warm=5 passes=5 seed=42 dump=<file>]
 */
public class Verify11298 {
  static final String TYPE = "Doc", PROP = "embedding";

  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>();
    for (final String s : args) { final int i = s.indexOf('='); a.put(s.substring(0, i), s.substring(i + 1)); }
    final int dims = Integer.parseInt(a.getOrDefault("dims", "1536")), nq = Integer.parseInt(a.getOrDefault("q", "1000"));
    final int k = Integer.parseInt(a.getOrDefault("k", "10")), ef = Integer.parseInt(a.getOrDefault("ef", "20"));
    final int rerank = Integer.parseInt(a.getOrDefault("rerank", "10"));
    final int warm = Integer.parseInt(a.getOrDefault("warm", "5")), passes = Integer.parseInt(a.getOrDefault("passes", "5"));
    final long seed = Long.parseLong(a.getOrDefault("seed", "42"));
    final String dir = a.get("dir"), label = a.getOrDefault("label", "?"), dump = a.get("dump");

    final DatabaseFactory factory = new DatabaseFactory(dir + "/binary-rerank-cost");
    final Database db = factory.open();
    final LSMVectorIndex idx = lsm(db);
    final float[][] queries = new float[nq][];
    for (int i = 0; i < nq; i++)
      queries[i] = unitVector(-(seed * 7_919L + i) - 1, dims);

    final com.sun.management.ThreadMXBean tmx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
    final long tid = Thread.currentThread().threadId();
    final long[] ta = new long[passes * nq], tb = new long[passes * nq], ma = new long[passes * nq], mb = new long[passes * nq];
    String firstDigest = null;
    boolean stable = true;
    PrintWriter out = dump != null ? new PrintWriter(dump) : null;
    for (int pass = -warm; pass < passes; pass++) {
      final MessageDigest md = MessageDigest.getInstance("SHA-256");
      for (int i = 0; i < nq; i++) {
        final float[] q = queries[i];
        long m0 = tmx.getThreadAllocatedBytes(tid);
        long s = System.nanoTime();
        final List<Pair<RID, Float>> ra = idx.findNeighbors(q, k, ef, rerank, null, WorkGuard.forCommandDeadline(null));
        final long da = System.nanoTime() - s;
        final long allocA = tmx.getThreadAllocatedBytes(tid) - m0;
        m0 = tmx.getThreadAllocatedBytes(tid);
        s = System.nanoTime();
        final List<Pair<RID, Float>> rb = idx.findNeighbors(q, k, ef, 0, null, WorkGuard.forCommandDeadline(null));
        final long dbn = System.nanoTime() - s;
        final long allocB = tmx.getThreadAllocatedBytes(tid) - m0;
        if (ra.size() != k || rb.size() != k)
          throw new IllegalStateException("short answer: " + ra.size() + " / " + rb.size());
        final String la = line("A", i, ra), lb = line("B", i, rb);
        md.update(la.getBytes()); md.update(lb.getBytes());
        if (out != null && pass == passes - 1) { out.println(la); out.println(lb); }
        if (pass >= 0) { final int j = pass * nq + i; ta[j] = da; tb[j] = dbn; ma[j] = allocA; mb[j] = allocB; }
      }
      final String digest = HexFormat.of().formatHex(md.digest());
      if (firstDigest == null) firstDigest = digest; else if (!firstDigest.equals(digest)) stable = false;
    }
    if (out != null) out.close();
    System.out.printf("RESULT label=%s java=%s runtime=%s k=%d ef=%d rerank=%d queries=%d timings=%d%n", label,
        System.getProperty("java.version"), System.getProperty("java.runtime.version"), k, ef, rerank, nq, passes * nq);
    System.out.printf("RESULT label=%s A_p50_us=%.1f A_p99_us=%.1f A_alloc_p50_bytes=%d B_p50_us=%.1f B_p99_us=%.1f B_alloc_p50_bytes=%d%n", label,
        pct(ta, 0.5) / 1e3, pct(ta, 0.99) / 1e3, pct(ma, 0.5), pct(tb, 0.5) / 1e3, pct(tb, 0.99) / 1e3, pct(mb, 0.5));
    System.out.printf("RESULT label=%s answers_sha256=%s stable_across_passes=%b%n", label, firstDigest, stable);
    db.close();
    factory.close();
  }

  static String line(final String tag, final int qi, final List<Pair<RID, Float>> r) {
    final StringBuilder sb = new StringBuilder(tag).append(' ').append(qi);
    for (final Pair<RID, Float> p : r)
      sb.append(' ').append(p.getFirst()).append(':').append(Integer.toHexString(Float.floatToIntBits(p.getSecond())));
    return sb.append('\n').toString().stripTrailing();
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

  static long pct(final long[] ns, final double p) { final long[] c = ns.clone(); Arrays.sort(c); return c[(int) Math.min(c.length - 1, c.length * p)]; }
}
