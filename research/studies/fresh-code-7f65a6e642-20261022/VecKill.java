// REMOVE WHEN: see run.sh. VecKill MODE DIR QUANT N [DIM]: load | build | verify. build runs CREATE INDEX (to be killed -9 by kill.sh); verify reopens, reports index state and recall vs brute force.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class VecKill {
  static int DIM = 64;
  static float[] rv(Random r) { float[] v = new float[DIM]; for (int i = 0; i < DIM; i++) v[i] = (float) r.nextGaussian(); return v; }
  public static void main(String[] a) throws Exception {
    String mode = a[0]; String dir = a[1]; String quant = a[2]; int n = Integer.parseInt(a[3]); if (a.length > 4) DIM = Integer.parseInt(a[4]);
    DatabaseFactory f = new DatabaseFactory(dir);
    String idx = "CREATE INDEX ON V (e) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64, \"quantization\": \"" + quant + "\"" + (quant.equals("PRODUCT") ? ", \"pqSubspaces\": 8" : "") + " }";
    if (mode.equals("load")) {
      Database db = f.create(); db.getSchema().createVertexType("V").createProperty("pid", com.arcadedb.schema.Type.LONG); db.getSchema().getType("V").createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      Random r = new Random(1); for (int i = 0; i < n; i += 2000) { final int from = i; db.transaction(() -> { for (int j = from; j < Math.min(n, from + 2000); j++) db.newVertex("V").set("pid", (long) j).set("e", rv(r)).save(); }); }
      db.close(); System.out.println("LOADED"); System.exit(0);
    }
    Database db = f.open();
    if (mode.equals("build")) { System.out.println("BUILD-START " + System.currentTimeMillis()); long t0 = System.nanoTime(); db.command("sql", idx).close(); System.out.printf("BUILD-DONE %.1fs%n", (System.nanoTime() - t0) / 1e9); db.close(); System.exit(0); }
    // verify
    Map<Long, float[]> live = new HashMap<>(); Random r = new Random(1); for (int j = 0; j < n; j++) live.put((long) j, rv(r));
    boolean has = Arrays.stream(db.getSchema().getIndexes()).anyMatch(i -> i.getName().startsWith("V[e]"));
    System.out.println("VERIFY index-present=" + has + " count=" + db.countType("V", false));
    for (int pass = 0; pass < 3; pass++) {
      if (pass == 1) { try { db.command("sql", has ? "REBUILD INDEX `V[e]`" : idx).close(); } catch (Throwable e) { System.out.println("REBUILD-ERR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]); } }
      if (pass == 2) { db.close(); db = f.open(); }
      int errs = 0, notLive = 0, tot = 0; double rec = 0; String err = ""; Random q = new Random(5);
      for (int qi = 0; qi < 30; qi++) {
        float[] base = live.get((long) q.nextInt(n)).clone(); for (int d = 0; d < DIM; d++) base[d] += (float) (q.nextGaussian() * 0.1);
        PriorityQueue<double[]> top = new PriorityQueue<>((x, y) -> Double.compare(y[0], x[0]));
        for (var e : live.entrySet()) { double s = 0; for (int d = 0; d < DIM; d++) { double z = e.getValue()[d] - base[d]; s += z * z; } if (top.size() < 10) top.add(new double[] { s, e.getKey() }); else if (s < top.peek()[0]) { top.poll(); top.add(new double[] { s, e.getKey() }); } }
        Set<Long> truth = new HashSet<>(); for (double[] x : top) truth.add((long) x[1]);
        int hit = 0;
        try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('V[e]', ?, 10, {efSearch: 64})))", (Object) base)) { while (rs.hasNext()) { Number p = rs.next().getProperty("pid"); if (p == null || !live.containsKey(p.longValue())) notLive++; else if (truth.contains(p.longValue())) hit++; } }
        catch (Throwable e) { errs++; err = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; continue; }
        tot++; rec += hit / 10.0;
      }
      System.out.printf("VERIFY pass%d (%s) recall %.3f notLive %d errs %d %s%n", pass, pass == 0 ? "after-crash" : pass == 1 ? "after-rebuild" : "after-rebuild-reopen", tot == 0 ? 0 : rec / tot, notLive, errs, err);
    }
    db.close(); System.exit(0);
  }
}
