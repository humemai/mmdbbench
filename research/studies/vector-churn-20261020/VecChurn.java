// REMOVE WHEN: the vector churn probe (2026-10-20) is read and anything real filed.
// java VecChurn.java DBDIR N DIM ROUNDS FRAC: N random unit vectors (seed 7) in an LSM_VECTOR index (EUCLIDEAN, maxConnections 16, beamWidth 64).
// Each round deletes FRAC*N random live vectors and inserts as many new ones (one transaction per 1,000 changes). After the load and after every round:
// recall@10 of 200 queries (random live vectors, perturbed) against brute force over the live set, the query p50/p99, and the share of returned
// ids that are not live. Then the index is compacted and measured, and finally dropped, rebuilt and measured.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

public class VecChurn {
  static int DIM; static Database db; static Map<Long, float[]> live = new HashMap<>(); static Map<Long, RID> rids = new HashMap<>(); static long next = 0; static Random R = new Random(7);
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[1]); DIM = Integer.parseInt(a[2]); int rounds = Integer.parseInt(a[3]); double frac = Double.parseDouble(a[4]);
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); db = f.create();
    System.out.println("RESULT engine " + com.arcadedb.Constants.getBuildNumber().substring(0, 10) + " n " + n + " dim " + DIM + " rounds " + rounds + " frac " + frac);
    var t = db.getSchema().createVertexType("P"); t.createProperty("pid", com.arcadedb.schema.Type.LONG); t.createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
    db.command("sql", "CREATE INDEX ON P (e) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64 }");
    long t0 = System.nanoTime(); insert(n); System.out.printf("RESULT load %d vectors in %.1f s%n", n, (System.nanoTime() - t0) / 1e9);
    measure("after-load");
    for (int r = 1; r <= rounds; r++) { int k = (int) (frac * n); t0 = System.nanoTime(); delete(k); insert(k); System.out.printf("RESULT round %d churn %d+%d in %.1f s%n", r, k, k, (System.nanoTime() - t0) / 1e9); measure("round-" + r); }
    t0 = System.nanoTime(); ((IndexInternal) db.getSchema().getIndexByName("P[e]")).compact(); System.out.printf("RESULT compact in %.1f s%n", (System.nanoTime() - t0) / 1e9); measure("after-compact");
    t0 = System.nanoTime(); db.command("sql", "DROP INDEX `P[e]`"); db.command("sql", "CREATE INDEX ON P (e) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64 }");
    System.out.printf("RESULT rebuild in %.1f s%n", (System.nanoTime() - t0) / 1e9); measure("after-rebuild");
    db.close(); System.out.println("RESULT DONE"); System.exit(0);
  }
  static float[] rv(Random r) { float[] v = new float[DIM]; double s = 0; for (int i = 0; i < DIM; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; } s = Math.sqrt(s); for (int i = 0; i < DIM; i++) v[i] /= s; return v; }
  static void insert(int k) { for (int i = 0; i < k; i += 1000) { final int m = Math.min(1000, k - i); db.transaction(() -> { for (int j = 0; j < m; j++) { long id = next++; float[] v = rv(R); RID x = db.newVertex("P").set("pid", id).set("e", v).save().getIdentity(); live.put(id, v); rids.put(id, x); } }); } }
  static void delete(int k) { List<Long> ids = new ArrayList<>(live.keySet()); Collections.shuffle(ids, R); List<Long> del = ids.subList(0, k);
    for (int i = 0; i < del.size(); i += 1000) { final List<Long> part = del.subList(i, Math.min(del.size(), i + 1000)); db.transaction(() -> { for (Long id : part) { rids.get(id).asVertex().delete(); live.remove(id); rids.remove(id); } }); } }
  static void measure(String phase) {
    Random q = new Random(99); List<Long> ids = new ArrayList<>(live.keySet()); double rec = 0; long dead = 0, ret = 0; List<Long> lat = new ArrayList<>();
    for (int i = 0; i < 200; i++) { float[] base = live.get(ids.get(q.nextInt(ids.size()))); float[] v = base.clone(); for (int d = 0; d < DIM; d++) v[d] += (float) (q.nextGaussian() * 0.05);
      PriorityQueue<double[]> top = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
      for (var e : live.entrySet()) { double s = 0; float[] w = e.getValue(); for (int d = 0; d < DIM; d++) { double z = w[d] - v[d]; s += z * z; } if (top.size() < 10) top.add(new double[] { s, e.getKey() }); else if (s < top.peek()[0]) { top.poll(); top.add(new double[] { s, e.getKey() }); } }
      Set<Long> truth = new HashSet<>(); for (double[] x : top) truth.add((long) x[1]);
      long t0 = System.nanoTime(); Set<Long> got = new HashSet<>();
      try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('P[e]', ?, 10, 64)))", (Object) v)) { while (rs.hasNext()) { Object p = rs.next().getProperty("pid"); if (p != null) got.add(((Number) p).longValue()); else dead++; ret++; } }
      lat.add(System.nanoTime() - t0); for (Long g : got) { if (!live.containsKey(g)) dead++; } int hit = 0; for (Long g : got) if (truth.contains(g)) hit++; rec += hit / 10.0; }
    Collections.sort(lat);
    System.out.printf("RESULT measure %s live %d recall@10 %.4f p50 %.2f ms p99 %.2f ms not-live %d of %d returned%n", phase, live.size(), rec / 200, lat.get(100) / 1e6, lat.get(197) / 1e6, dead, ret);
  }
}
