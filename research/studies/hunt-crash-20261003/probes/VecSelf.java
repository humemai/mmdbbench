import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** Self-query every record of P (its own stored vector as the query) through the LSM_VECTOR index; list the records not returned first. */
public class VecSelf {
  static int misses(Database db, int ef, List<String> out) {
    TypeIndex vi = (TypeIndex) db.getSchema().getIndexByName("P[emb]");
    int n = 0, miss = 0;
    Iterator<com.arcadedb.database.Record> it = db.iterateType("P", false);
    while (it.hasNext()) {
      Document d = (Document) it.next();
      float[] q = (float[]) toF(d.get("emb"));
      List<Pair<RID, Float>> hits = new ArrayList<>();
      for (IndexInternal ii : vi.getIndexesOnBuckets()) hits.addAll(((LSMVectorIndex) ii).findNeighborsFromVector(q, 10, ef, null));
      hits.sort(Comparator.comparingDouble(Pair::getSecond));
      n++;
      boolean own = !hits.isEmpty() && (hits.get(0).getFirst().equals(d.getIdentity()) || Math.abs(hits.get(0).getSecond()) < 1e-4);
      boolean inTop = false;
      for (Pair<RID, Float> h : hits) if (h.getFirst().equals(d.getIdentity())) inTop = true;
      if (!own) { miss++; if (out.size() < 5) out.add(d.getIdentity() + " t=" + d.get("t") + " s=" + d.get("s") + " inTop10=" + inTop + " first=" + (hits.isEmpty() ? null : hits.get(0))); }
    }
    System.out.println("  ef=" + ef + ": " + n + " records, own record not first for " + miss + (out.isEmpty() ? "" : " " + out));
    return miss;
  }
  static float[] toF(Object o) { List<?> l = o instanceof List ? (List<?>) o : null; if (o instanceof float[]) return (float[]) o; float[] f = new float[l.size()]; for (int i = 0; i < f.length; i++) f[i] = ((Number) l.get(i)).floatValue(); return f; }
  public static void main(String[] a) {
    System.out.println("engine " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    Database db = new DatabaseFactory(a[0]).open();
    System.out.println("after crash recovery open:");
    misses(db, 100, new ArrayList<>()); misses(db, 400, new ArrayList<>());
    db.close();
    db = new DatabaseFactory(a[0]).open();
    System.out.println("after clean close and reopen:");
    misses(db, 100, new ArrayList<>());
    db.command("sql", "REBUILD INDEX `P[emb]`").close();
    System.out.println("after REBUILD INDEX:");
    misses(db, 100, new ArrayList<>());
    db.close();
  }
}
