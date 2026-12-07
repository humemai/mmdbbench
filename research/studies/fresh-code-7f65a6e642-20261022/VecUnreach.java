// REMOVE WHEN: see run.sh. VecUnreach: every stored vector queried with its own value (k=10): how many are not returned at all, per phase, vs the "unreachable" count the build logs.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class VecUnreach {
  static int DIM = 32, N = 3000; static Database db;
  static float[] rv(Random r) { float[] v = new float[DIM]; for (int i = 0; i < DIM; i++) v[i] = (float) r.nextGaussian(); return v; }
  static int misses(String t, Map<Long, float[]> live, int k, String opt, List<Long> who) {
    int m = 0;
    for (var e : live.entrySet()) { boolean found = false;
      try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('" + t + "[e]', ?, " + k + opt + ")))", (Object) e.getValue())) { while (rs.hasNext()) if (((Number) rs.next().getProperty("pid")).longValue() == e.getKey()) { found = true; break; } }
      if (!found) { m++; who.add(e.getKey()); } }
    return m;
  }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create(); N = a.length > 1 ? Integer.parseInt(a[1]) : 3000; String quant = a.length > 2 ? a[2] : "NONE";
    for (int rep = 0; rep < 3; rep++) for (boolean first : new boolean[] { true, false }) {
      String t = "U" + rep + (first ? "f" : "d"); db.getSchema().createVertexType(t).createProperty("pid", com.arcadedb.schema.Type.LONG); db.getSchema().getType(t).createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      String idx = "CREATE INDEX ON " + t + " (e) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"" + (quant.equals("PRODUCT") ? ", \"pqSubspaces\": 8" : "")) + " }";
      Map<Long, float[]> live = new LinkedHashMap<>(); Random r = new Random(100 + rep);
      if (first) db.command("sql", idx).close();
      for (int i = 0; i < N; i += 500) { final int from = i; db.transaction(() -> { for (int j = from; j < Math.min(N, from + 500); j++) { float[] v = rv(r); db.newVertex(t).set("pid", (long) j).set("e", v).save(); live.put((long) j, v); } }); }
      if (!first) db.command("sql", idx).close();
      List<Long> w1 = new ArrayList<>(), w2 = new ArrayList<>(), w3 = new ArrayList<>();
      int m1 = misses(t, live, 10, "", w1); int m2 = misses(t, live, 10, ", {efSearch: 200}", w2);
      System.out.println("UNR " + quant + " " + t + " live-session k10 misses " + m1 + " " + w1 + " ef200 misses " + m2 + " " + w2);
      db.close(); db = f.open();
      int m3 = misses(t, live, 10, "", w3);
      System.out.println("UNR " + quant + " " + t + " after-reopen k10 misses " + m3 + " " + w3);
    }
    db.close(); System.exit(0);
  }
}
