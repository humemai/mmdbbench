// REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.database.RID;
import com.arcadedb.utility.Pair;
import java.io.File;
import java.nio.file.*;
import java.util.*;

/** args: dbPath name quant(NONE|INT8|PRODUCT) pqSubspaces pqTrainingLimit trainNpy testNpy gtNpy out.jsonl */
public class ArcadeRun {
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
  static long usedHeapMb() { System.gc(); System.gc(); Runtime r = Runtime.getRuntime(); return (r.totalMemory() - r.freeMemory()) >> 20; }

  public static void main(String[] a) throws Exception {
    String path = a[0], name = a[1], quant = a[2];
    int m = Integer.parseInt(a[3]), trainLimit = Integer.parseInt(a[4]);
    Npy tr = new Npy(a[5]), te = new Npy(a[6]), gt = new Npy(a[7]);
    java.io.PrintStream out = new java.io.PrintStream(new java.io.FileOutputStream(a[8], true), true);
    Map<String, Long> before = sizes(path);
    Database db = new DatabaseFactory(path).open();
    int nb = db.getSchema().getType("Vec").getBuckets(false).size();
    String q = "NONE".equals(quant) ? "" : "\"quantization\": \"" + quant + "\", ";
    String pq = "PRODUCT".equals(quant) ? "\"pqSubspaces\": " + m + ", \"pqClusters\": 256, \"pqTrainingLimit\": " + trainLimit + ", " : "";
    long t0 = System.nanoTime();
    db.command("sql", "CREATE INDEX ON Vec (embedding) LSM_VECTOR METADATA { \"dimensions\": 128, \"similarity\": \"EUCLIDEAN\", "
        + "\"maxConnections\": 32, \"beamWidth\": 100, " + q + pq + "\"storeVectorsInGraph\": false, \"addHierarchy\": false }");
    double buildS = (System.nanoTime() - t0) / 1e9;
    long hwmBuild = Npy.vmKb("VmHWM"), heapBuild = usedHeapMb();
    out.println(jl("event", "build", "name", name, "quant", quant, "m", m, "trainLimit", trainLimit, "buckets", nb,
        "build_s", buildS, "vmhwm_mb", hwmBuild >> 10, "heap_live_mb", heapBuild));

    int NQ = te.rows;
    int[][] truth = new int[NQ][];
    for (int i = 0; i < NQ; i++) truth[i] = gt.ints(i, K);
    float[][] qs = new float[NQ][];
    for (int i = 0; i < NQ; i++) qs[i] = te.floats(i);
    // warm up (index load + JIT), not scored
    for (int i = 0; i < 100; i++) sql(db, qs[i], 100);

    // distance check on query 0 (what the row reports vs the true squared L2 and its sqrt)
    {
      ResultSet rs = db.query("sql", "SELECT vid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Vec[embedding]", qs[0], K, 100);
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) {
        Result r = rs.next();
        int vid = ((Number) r.getProperty("vid")).intValue();
        double d = ((Number) r.getProperty("distance")).doubleValue();
        double t = l2(qs[0], tr.floats(vid));
        sb.append(String.format("[vid=%d reported=%.4f trueSqL2=%.4f trueL2=%.4f]", vid, d, t, Math.sqrt(t)));
      }
      out.println(jl("event", "distance_check", "name", name, "rows", sb.toString()));
    }

    for (int ef : new int[] {10, 50, 100, 200, 400}) {
      long t1 = System.nanoTime();
      double rec = 0;
      for (int i = 0; i < NQ; i++) rec += recall(sql(db, qs[i], ef), truth[i]);
      double ms = (System.nanoTime() - t1) / 1e6 / NQ;
      out.println(jl("event", "recall", "name", name, "path", "sql_vectorNeighbors", "beam", ef, "recall10", rec / NQ,
          "ms_per_query_indicative", ms));
    }

    if ("PRODUCT".equals(quant)) {
      List<LSMVectorIndex> idx = new ArrayList<>();
      for (IndexInternal ii : ((TypeIndex) db.getSchema().getIndexByName("Vec[embedding]")).getIndexesOnBuckets())
        idx.add((LSMVectorIndex) ii);
      // PQ-only API (no beam argument): k' candidates, distances as reported (PQ estimates), no rerank, then with exact rerank
      for (int kk : new int[] {10, 50, 100, 200, 400}) {
        double rawRec = 0, rrRec = 0;
        long t1 = System.nanoTime();
        for (int i = 0; i < NQ; i++) {
          List<Pair<RID, Float>> all = new ArrayList<>();
          for (LSMVectorIndex li : idx) all.addAll(li.findNeighborsFromVectorApproximate(qs[i], kk));
          all.sort(Comparator.comparing(Pair::getSecond));
          int[] ids = new int[Math.min(kk, all.size())];
          for (int j = 0; j < ids.length; j++)
            ids[j] = ((Number) db.lookupByRID(all.get(j).getFirst(), true).asVertex().get("vid")).intValue();
          rawRec += recall(Arrays.copyOf(ids, Math.min(K, ids.length)), truth[i]);
          Integer[] ord = new Integer[ids.length];
          double[] dd = new double[ids.length];
          for (int j = 0; j < ids.length; j++) { ord[j] = j; dd[j] = l2(qs[i], tr.floats(ids[j])); }
          Arrays.sort(ord, Comparator.comparingDouble(j -> dd[j]));
          int[] top = new int[Math.min(K, ids.length)];
          for (int j = 0; j < top.length; j++) top[j] = ids[ord[j]];
          rrRec += recall(top, truth[i]);
        }
        double ms = (System.nanoTime() - t1) / 1e6 / NQ;
        out.println(jl("event", "recall", "name", name, "path", "findNeighborsFromVectorApproximate_k=" + kk + "_pqonly_top10", "beam", kk,
            "recall10", rawRec / NQ, "ms_per_query_indicative", ms));
        out.println(jl("event", "recall", "name", name, "path", "findNeighborsFromVectorApproximate_k=" + kk + "_exact_rerank_top10", "beam", kk,
            "recall10", rrRec / NQ, "ms_per_query_indicative", ms));
      }
    }
    long hwm = Npy.vmKb("VmHWM"), heap = usedHeapMb();
    db.close();
    Map<String, Long> after = sizes(path);
    long newBytes = 0; Map<String, Long> files = new TreeMap<>();
    for (var e : after.entrySet()) {
      Long b = before.get(e.getKey());
      if (b == null) { newBytes += e.getValue(); files.put(e.getKey(), e.getValue()); }
    }
    out.println(jl("event", "final", "name", name, "vmhwm_mb", hwm >> 10, "heap_live_mb", heap,
        "index_files_bytes", newBytes, "index_files", files.toString().replace("\"", "'"),
        "db_dir_bytes", after.values().stream().mapToLong(Long::longValue).sum()));
  }

  static int[] sql(Database db, float[] q, int ef) {
    ResultSet rs = db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance", "Vec[embedding]", q, K, ef);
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
