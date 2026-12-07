// REMOVE WHEN: see run.sh. VecSelf: updated vectors queried with their exact new value: is the record in the top 10? NONE index, index first / data first, rank of the misses.
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class VecSelf {
  static int DIM = 32, N = 3000; static Database db; static Random R = new Random(11);
  static float[] rv(Random r) { float[] v = new float[DIM]; for (int i = 0; i < DIM; i++) v[i] = (float) r.nextGaussian(); return v; }
  static int rank(String t, long id, float[] v, int k) { int pos = 0; try (ResultSet rs = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('" + t + "[e]', ?, " + k + ")))", (Object) v)) { while (rs.hasNext()) { if (((Number) rs.next().getProperty("pid")).longValue() == id) return pos; pos++; } } return -1; }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]); db = f.create(); String quant = a.length > 1 ? a[1] : "NONE";
    for (boolean first : new boolean[] { true, false }) {
      String t = "S_" + (first ? "f" : "d"); db.getSchema().createVertexType(t).createProperty("pid", com.arcadedb.schema.Type.LONG); db.getSchema().getType(t).createProperty("e", com.arcadedb.schema.Type.ARRAY_OF_FLOATS);
      String idx = "CREATE INDEX ON " + t + " (e) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"EUCLIDEAN\", \"maxConnections\": 16, \"beamWidth\": 64" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"" + (quant.equals("PRODUCT") ? ", \"pqSubspaces\": 8" : "")) + " }";
      Map<Long, float[]> live = new HashMap<>(); Map<Long, RID> rids = new HashMap<>(); Random r = new Random(1);
      if (first) db.command("sql", idx).close();
      for (int i = 0; i < N; i += 500) { final int from = i; db.transaction(() -> { for (int j = from; j < from + 500; j++) { float[] v = rv(r); rids.put((long) j, db.newVertex(t).set("pid", (long) j).set("e", v).save().getIdentity()); live.put((long) j, v); } }); }
      if (!first) db.command("sql", idx).close();
      { int m0 = 0; StringBuilder s0 = new StringBuilder(); for (long id = 0; id < N; id++) { if (id % 3 != 0) continue; if (rank(t, id, live.get(id), 100) != 0) { m0++; s0.append(" ").append(id); } } System.out.println("SELF0 " + quant + " " + t + " before-update top1-misses " + m0 + " of " + (N / 3) + s0); }
      Random ur = new Random(9); List<Long> up = new ArrayList<>(); for (long i = 0; i < 400; i++) up.add(i * 7);
      for (int i = 0; i < 400; i += 200) { final int from = i; db.transaction(() -> { for (int j = from; j < from + 200; j++) { long id = up.get(j); float[] nv = rv(ur); db.lookupByRID(rids.get(id), true).asVertex().modify().set("e", nv).save(); live.put(id, nv); } }); }
      for (String phase : new String[] { "updated", "reopen", "rebuild" }) {
        if (phase.equals("reopen")) { db.close(); db = f.open(); }
        if (phase.equals("rebuild")) db.command("sql", "REBUILD INDEX `" + t + "[e]`").close();
        int miss = 0; StringBuilder sb = new StringBuilder();
        for (long id : up) { float[] nv = live.get(id); int rank = -1; int pos = 0;
          try (ResultSet rs = db.query("sql", "SELECT pid, distance FROM (SELECT expand(vectorNeighbors('" + t + "[e]', ?, 100)))", (Object) nv)) { while (rs.hasNext()) { Result x = rs.next(); if (((Number) x.getProperty("pid")).longValue() == id) { rank = pos; break; } pos++; } }
          if (rank != 0) { miss++; if (sb.length() < 400) sb.append(" ").append(id).append("@").append(rank).append("/full=").append(rank(t, id, nv, N + 100)); } }
        System.out.println("SELF " + quant + " " + t + " " + phase + " top1-misses " + miss + " of 400 (id@rank in top100, -1 = absent)" + sb);
      }
    }
    db.close(); System.exit(0);
  }
}
