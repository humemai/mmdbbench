// REMOVE WHEN: ArcadeData/arcadedb#10545 is merged and verified on a release (or closed).
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

/**
 * args: dbPath name quant(NONE|INT8|PRODUCT) pqSubspaces pqTrainingLimit rerankOversampleIndexSetting(-1 = not set) trainNpy testNpy gtNpy out.jsonl
 * Same dataset, graph parameters and queries as the pq-diagnosis-20261021 ArcadeRun; adds the rerank dimension, the one-result check
 * and the training sample size.
 */
public class PqVerify {
  static final int K = 10;
  static String jl(Object... kv) {
    StringBuilder sb = new StringBuilder("{");
    for (int i = 0; i < kv.length; i += 2) {
      if (i > 0) sb.append(',');
      sb.append('"').append(kv[i]).append("\":");
      Object v = kv[i + 1];
      sb.append(v instanceof String ? "\"" + v + "\"" : String.valueOf(v));
    }
    return sb.append('}').toString();
  }
  static double l2(float[] a, float[] b) { double s = 0; for (int i = 0; i < a.length; i++) { double d = a[i] - b[i]; s += d * d; } return s; }
  static Map<String, Long> sizes(String dir) {
    Map<String, Long> m = new TreeMap<>();
    File[] fs = new File(dir).listFiles();
    if (fs != null) for (File f : fs) if (f.isFile()) m.put(f.getName(), f.length());
    return m;
  }

  public static void main(String[] a) throws Exception {
    String path = a[0], name = a[1], quant = a[2];
    int m = Integer.parseInt(a[3]), trainLimit = Integer.parseInt(a[4]), ro = Integer.parseInt(a[5]);
    Npy tr = new Npy(a[6]), te = new Npy(a[7]), gt = new Npy(a[8]);
    java.io.PrintStream out = new java.io.PrintStream(new java.io.FileOutputStream(a[9], true), true);
    Map<String, Long> before = sizes(path);
    Database db = new DatabaseFactory(path).open();
    String q = "NONE".equals(quant) ? "" : "\"quantization\": \"" + quant + "\", ";
    String pq = "PRODUCT".equals(quant) ? "\"pqSubspaces\": " + m + ", \"pqClusters\": 256, \"pqTrainingLimit\": " + trainLimit + ", " : "";
    String rr = ro >= 0 ? "\"rerankOversample\": " + ro + ", " : "";
    long t0 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON Vec (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", "
        + "\"maxConnections\": 32, \"beamWidth\": 100, " + q + pq + rr + "\"storeVectorsInGraph\": false, \"addHierarchy\": false }");
    double buildS = (System.nanoTime() - t0) / 1e9;

    List<LSMVectorIndex> idx = new ArrayList<>();
    for (IndexInternal ii : ((TypeIndex) db.getSchema().getIndexByName("Vec[embedding]")).getIndexesOnBuckets())
      idx.add((LSMVectorIndex) ii);
    long sample = -2;
    try {
      var f = LSMVectorIndex.class.getDeclaredMethod("getLastPqTrainingSampleSize");
      f.setAccessible(true);
      sample = (Integer) f.invoke(idx.get(0));
    } catch (Throwable t) { sample = -3; }
    int roMeta = -9;
    try { roMeta = idx.get(0).getMetadata().rerankOversample; } catch (Throwable t) { }
    out.println(jl("event", "build", "name", name, "quant", quant, "m", m, "trainLimit", trainLimit, "index_rerankOversample_set", ro,
        "metadata_rerankOversample", roMeta, "pq_training_sample_size", sample, "buckets", idx.size(), "build_s", buildS));

    int NQ = te.rows;
    int[][] truth = new int[NQ][];
    for (int i = 0; i < NQ; i++) truth[i] = gt.ints(i, K);
    float[][] qs = new float[NQ][];
    for (int i = 0; i < NQ; i++) qs[i] = te.floats(i);
    for (int i = 0; i < 100; i++) sql(db, qs[i], 100, -1);   // warm-up

    // distance check on query 0 at the default
    {
      ResultSet rs = db.query("sql", "SELECT vid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Vec[embedding]", qs[0], K, 100);
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        Result r = rs.next();
        int vid = ((Number) r.getProperty("vid")).intValue();
        double d = ((Number) r.getProperty("distance")).doubleValue();
        sb.append(String.format("[vid=%d reported=%.4f trueSqL2=%.4f]", vid, d, l2(qs[0], tr.floats(vid))));
      }
      out.println(jl("event", "distance_check", "name", name, "rows", sb.toString()));
    }

    // SQL vectorNeighbors: the statement the harness uses (no rerank option), then rerank 0, 4, 10, 40 per query (ignored by non-PRODUCT)
    int[] rerankArms = "PRODUCT".equals(quant) ? new int[] {-1, 0, 4, 10, 40} : new int[] {-1};
    for (int rk : rerankArms) {
      for (int ef : new int[] {10, 50, 100, 200, 400}) {
        double rec = 0; int minRes = Integer.MAX_VALUE; long sumRes = 0;
        for (int i = 0; i < NQ; i++) {
          int[] r = sql(db, qs[i], ef, rk);
          rec += recall(r, truth[i]); minRes = Math.min(minRes, r.length); sumRes += r.length;
        }
        out.println(jl("event", "recall", "name", name, "path", "sql_vectorNeighbors", "rerank", rk, "beam", ef,
            "recall10", rec / NQ, "min_results_per_query", minRes, "mean_results_per_query", sumRes / (double) NQ));
      }
    }
    // distance with rerank 0 (PQ estimate) vs the default (exact)
    if ("PRODUCT".equals(quant)) {
      ResultSet rs = db.query("sql", "SELECT vid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?, {efSearch: 100, rerank: 0})))", "Vec[embedding]", qs[0], K);
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        Result r = rs.next();
        int vid = ((Number) r.getProperty("vid")).intValue();
        sb.append(String.format("[vid=%d reported=%.4f trueSqL2=%.4f]", vid, ((Number) r.getProperty("distance")).doubleValue(), l2(qs[0], tr.floats(vid))));
      }
      out.println(jl("event", "distance_check_rerank0", "name", name, "rows", sb.toString()));
      // old PQ-only overload, as the diagnosis called it
      for (int kk : new int[] {10, 100}) {
        double raw = 0;
        for (int i = 0; i < NQ; i++) {
          List<com.arcadedb.utility.Pair<RID, Float>> all = new ArrayList<>();
          for (LSMVectorIndex li : idx) all.addAll(li.findNeighborsFromVectorApproximate(qs[i], kk));
          all.sort(Comparator.comparing(com.arcadedb.utility.Pair::getSecond));
          int[] ids = new int[Math.min(kk, all.size())];
          for (int j = 0; j < ids.length; j++)
            ids[j] = ((Number) db.lookupByRID(all.get(j).getFirst(), true).asVertex().get("vid")).intValue();
          raw += recall(Arrays.copyOf(ids, Math.min(K, ids.length)), truth[i]);
        }
        out.println(jl("event", "recall", "name", name, "path", "findNeighborsFromVectorApproximate(q,k)_pqonly_top10", "k", kk, "recall10", raw / NQ));
      }
    }
    db.close();
    Map<String, Long> after = sizes(path);
    long newBytes = 0; Map<String, Long> files = new TreeMap<>();
    for (var e : after.entrySet()) {
      Long b = before.get(e.getKey());
      if (b == null) { newBytes += e.getValue(); files.put(e.getKey(), e.getValue()); }
    }
    out.println(jl("event", "final", "name", name, "index_files_bytes", newBytes, "index_files", files.toString().replace("\"", "'")));
  }

  static int[] sql(Database db, float[] q, int ef, int rerank) {
    String opt = rerank < 0 ? "?" : "{efSearch: " + ef + ", rerank: " + rerank + "}";
    ResultSet rs = rerank < 0
        ? db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Vec[embedding]", q, K, ef)
        : db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, " + opt + "))) ORDER BY distance", "Vec[embedding]", q, K);
    int[] r = new int[K]; int n = 0;
    while (rs.hasNext() && n < K) r[n++] = ((Number) rs.next().getProperty("vid")).intValue();
    return Arrays.copyOf(r, n);
  }
  static double recall(int[] got, int[] truth) {
    int h = 0;
    for (int g : got) for (int t : truth) if (g == t) { h++; break; }
    return h / (double) K;
  }
}
