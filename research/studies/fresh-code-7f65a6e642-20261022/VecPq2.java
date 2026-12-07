// REMOVE WHEN: see run.sh. VecPq2: #10545 index settings matrix on PRODUCT (pqTrainingLimit, rerankOversample, fusedPQ, similarity, small N, dim not divisible by subspaces), before and after reopen.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class VecPq2 {
  static Database db; static DatabaseFactory f; static int seq = 0;
  static double d2(float[] a, float[] b) { double s = 0; for (int i = 0; i < a.length; i++) { double z = a[i] - b[i]; s += z * z; } return s; }
  static double dot(float[] a, float[] b) { double s = 0; for (int i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }
  static void run(String label, int n, int dim, String sim, String extra) {
    String t = "M" + (seq++); Random r = new Random(7);
    Map<Long, float[]> live = new LinkedHashMap<>();
    try {
      db.getSchema().createVertexType(t).createProperty("pid", com.arcadedb.schema.Type.LONG); db.getSchema().getType(t).createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      for (int i = 0; i < n; i += 500) { final int from = i; db.transaction(() -> { for (int j = from; j < Math.min(n, from + 500); j++) { float[] v = new float[dim]; for (int d = 0; d < dim; d++) v[d] = (float) r.nextGaussian(); db.newVertex(t).set("pid", (long) j).set("e", v).save(); live.put((long) j, v); } }); }
      String idx = "CREATE INDEX ON " + t + " (e) LSM_VECTOR METADATA { \"dimensions\": " + dim + ", \"similarity\": \"" + sim + "\", \"maxConnections\": 16, \"beamWidth\": 64, \"quantization\": \"PRODUCT\"" + extra + " }";
      try { db.command("sql", idx).close(); } catch (Throwable e) { System.out.println("CASE " + label + " CREATE-ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); drop(t); return; }
    } catch (Throwable e) { System.out.println("CASE " + label + " SETUP-ERR " + e); return; }
    measure(label, "built", t, live, sim, dim);
    db.close(); db = f.open();
    measure(label, "reopen", t, live, sim, dim);
    // insert more after reopen then measure again
    try { db.transaction(() -> { Random r2 = new Random(8); for (int j = 0; j < 50; j++) { float[] v = new float[dim]; for (int d = 0; d < dim; d++) v[d] = (float) r2.nextGaussian(); db.newVertex(t).set("pid", (long) (100000 + j)).set("e", v).save(); live.put((long) (100000 + j), v); } }); } catch (Throwable e) { System.out.println("CASE " + label + " INSERT-ERR " + e); }
    measure(label, "+50", t, live, sim, dim);
    drop(t);
  }
  static void drop(String t) { try { db.getSchema().dropType(t); } catch (Throwable e) { System.out.println("DROP-ERR " + t + " " + e.getMessage()); } }
  static void measure(String label, String phase, String t, Map<Long, float[]> live, String sim, int dim) {
    for (String opt : new String[] { "", ", {rerank: 0}", ", {rerank: 10}" }) {
      int notLive = 0, dup = 0, cntBad = 0, errs = 0, tot = 0; double rec = 0; String err = ""; Random q = new Random(5); List<Long> ids = new ArrayList<>(live.keySet());
      for (int qi = 0; qi < 20; qi++) {
        float[] base = live.get(ids.get(q.nextInt(ids.size()))).clone(); for (int d = 0; d < dim; d++) base[d] += (float) (q.nextGaussian() * 0.1);
        List<double[]> all = new ArrayList<>(); for (var e : live.entrySet()) all.add(new double[] { sim.equals("EUCLIDEAN") ? d2(e.getValue(), base) : sim.equals("DOT_PRODUCT") ? -dot(e.getValue(), base) : -cos(e.getValue(), base), e.getKey() });
        all.sort((x, y) -> Double.compare(x[0], y[0])); Set<Long> truth = new HashSet<>(); for (int i = 0; i < Math.min(10, all.size()); i++) truth.add((long) all.get(i)[1]);
        List<Long> got = new ArrayList<>();
        try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('" + t + "[e]', ?, 10" + opt + ")))", (Object) base)) { while (rs.hasNext()) { Number p = rs.next().getProperty("pid"); if (p == null || !live.containsKey(p.longValue())) notLive++; else got.add(p.longValue()); } }
        catch (Throwable e) { errs++; err = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; continue; }
        tot++; if (new HashSet<>(got).size() != got.size()) dup++; if (got.size() != Math.min(10, live.size())) cntBad++; int h = 0; for (Long g : got) if (truth.contains(g)) h++; rec += h / (double) truth.size();
      }
      System.out.printf("CASE %s %s opt=%-16s recall %.3f notLive %d dup %d cntBad %d errs %d %s%n", label, phase, opt, tot == 0 ? 0 : rec / tot, notLive, dup, cntBad, errs, err);
    }
  }
  static double cos(float[] a, float[] b) { return dot(a, b) / Math.sqrt(dot(a, a) * dot(b, b)); }
  public static void main(String[] a) throws Exception {
    f = new DatabaseFactory(a[0]); db = f.create();
    String SUB = ", \"pqSubspaces\": 8";
    for (String sim : new String[] { "EUCLIDEAN", "COSINE", "DOT_PRODUCT" }) run("sim=" + sim, 1500, 32, sim, SUB);
    for (String tl : new String[] { "0", "-1", "1", "100", "255", "256", "1500", "1000000000", "\"abc\"" }) run("pqTrainingLimit=" + tl, 1500, 32, "EUCLIDEAN", SUB + ", \"pqTrainingLimit\": " + tl);
    for (String ro : new String[] { "-1", "0", "1", "10", "2147483647", "\"abc\"", "2.5" }) run("rerankOversample=" + ro, 1500, 32, "EUCLIDEAN", SUB + ", \"rerankOversample\": " + ro);
    for (String fu : new String[] { "true", "false", "\"x\"", "1" }) run("fusedPQ=" + fu, 1500, 32, "EUCLIDEAN", SUB + ", \"fusedPQ\": " + fu);
    for (int n : new int[] { 1, 2, 10, 50, 200, 255, 256, 257, 300 }) run("N=" + n, n, 32, "EUCLIDEAN", SUB);
    run("dim30-sub8", 1500, 30, "EUCLIDEAN", SUB); run("dim32-sub0", 1500, 32, "EUCLIDEAN", ", \"pqSubspaces\": 0"); run("dim32-sub64", 1500, 32, "EUCLIDEAN", ", \"pqSubspaces\": 64"); run("dim32-sub-1", 1500, 32, "EUCLIDEAN", ", \"pqSubspaces\": -1");
    run("clusters=1", 1500, 32, "EUCLIDEAN", SUB + ", \"pqClusters\": 1"); run("clusters=300", 1500, 32, "EUCLIDEAN", SUB + ", \"pqClusters\": 300"); run("clusters=16", 1500, 32, "EUCLIDEAN", SUB + ", \"pqClusters\": 16");
    run("fused+tl500+ro0", 1500, 32, "EUCLIDEAN", SUB + ", \"fusedPQ\": true, \"pqTrainingLimit\": 500, \"rerankOversample\": 0");
    db.close(); System.exit(0);
  }
}
