import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.WorkGuard;
import com.arcadedb.utility.Pair;

import java.util.*;

/**
 * Do the answers of findNeighbors(q, 10, 20, rerank) change from one pass over the same 1000 queries to the next inside one JVM?
 * Prints, for every pass, how many queries differ from the LAST pass in the RIDs of their top 10 and how many in the bits of the
 * scores only. usage: java Drift11298 dir=<dir holding binary-rerank-cost> label=<text> [passes=12 rerank=10]
 */
public class Drift11298 {
  public static void main(final String[] args) throws Exception {
    final Map<String, String> a = new HashMap<>();
    for (final String s : args) { final int i = s.indexOf('='); a.put(s.substring(0, i), s.substring(i + 1)); }
    final int dims = 1536, nq = 1000, k = 10, ef = 20, rerank = Integer.parseInt(a.getOrDefault("rerank", "10"));
    final int passes = Integer.parseInt(a.getOrDefault("passes", "12"));
    final long seed = 42;
    final DatabaseFactory factory = new DatabaseFactory(a.get("dir") + "/binary-rerank-cost");
    final Database db = factory.open();
    final TypeIndex ti = (TypeIndex) db.getSchema().getIndexByName("Doc[embedding]");
    final LSMVectorIndex idx = (LSMVectorIndex) ti.getIndexesOnBuckets()[0];
    final float[][] queries = new float[nq][];
    for (int i = 0; i < nq; i++) queries[i] = unitVector(-(seed * 7_919L + i) - 1, dims);
    final String[][] rids = new String[passes][nq], bits = new String[passes][nq];
    for (int p = 0; p < passes; p++)
      for (int i = 0; i < nq; i++) {
        final List<Pair<RID, Float>> r = idx.findNeighbors(queries[i], k, ef, rerank, null, WorkGuard.forCommandDeadline(null));
        final StringBuilder x = new StringBuilder(), y = new StringBuilder();
        for (final Pair<RID, Float> e : r) { x.append(e.getFirst()).append(' '); y.append(Integer.toHexString(Float.floatToIntBits(e.getSecond()))).append(' '); }
        rids[p][i] = x.toString(); bits[p][i] = y.toString();
      }
    System.out.printf("DRIFT label=%s java=%s rerank=%d%n", a.getOrDefault("label", "?"), System.getProperty("java.runtime.version"), rerank);
    for (int p = 0; p < passes - 1; p++) {
      int ridDiff = 0, bitDiff = 0;
      for (int i = 0; i < nq; i++) {
        if (!rids[p][i].equals(rids[passes - 1][i])) ridDiff++;
        else if (!bits[p][i].equals(bits[passes - 1][i])) bitDiff++;
      }
      System.out.printf("DRIFT pass %d vs last: queries with other RIDs %d, same RIDs but other score bits %d%n", p + 1, ridDiff, bitDiff);
    }
    db.close();
    factory.close();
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
}
