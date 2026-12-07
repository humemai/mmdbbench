// Can an LSM_VECTOR search return a deleted record while an async graph rebuild runs? (2026-10-28; the ext update study on dbpedia-1536 saw 1 deleted id
// among ~2000 returned in two churn measurements, both during a rebuild.) N random unit vectors (seed 7) in Doc (1 bucket), LSM_VECTOR COSINE, graph built;
// then delete FRAC of the records (one transaction per 1000) so the mutation count passes the rebuild threshold; while stats asyncRebuildInProgress > 0
// (and once after it ends), query with each deleted record's OWN vector (it is its own nearest neighbour if still indexed) through the Java API and SQL,
// count deleted RIDs returned. Then the same for records deleted while the rebuild runs. Prints CHECK/INFO/RESULT lines. Untimed.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;
import java.util.*;

public class DelDuringRebuild {
  static float[] unit(Random r, int dim) { float[] v = new float[dim]; double s = 0; for (int i = 0; i < dim; i++) { v[i] = (float) r.nextGaussian(); s += v[i] * v[i]; }
    float n = (float) Math.sqrt(s); for (int i = 0; i < dim; i++) v[i] /= n; return v; }
  static long st(LSMVectorIndex idx, String k) { try { Long v = idx.getStats().get(k); return v == null ? -1 : v; } catch (Exception e) { return -1; } }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), dim = Integer.parseInt(a[2]); final double frac = Double.parseDouble(a[3]);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7); final float[][] vec = new float[n][]; final RID[] rid = new RID[n];
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) { vec[i] = unit(r, dim);
          MutableDocument d = db.newDocument("Doc").set("id", i).set("embedding", vec[i]); d.save(); rid[i] = d.getIdentity(); } }); }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"}");
        final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
        idx.buildVectorGraphNow();
        System.out.println("INFO built n " + n + " dim " + dim + " stats " + new TreeMap<>(idx.getStats()));
        // phase 1: delete frac of the records
        final List<Integer> order = new ArrayList<>(); for (int i = 0; i < n; i++) order.add(i); Collections.shuffle(order, new Random(11));
        final int nd = (int) (n * frac); final List<Integer> del1 = order.subList(0, nd), later = order.subList(nd, Math.min(n, nd + 2000));
        final Set<RID> deleted = new HashSet<>();
        for (int b = 0; b < nd; b += 1000) { final int s = b; db.transaction(() -> { for (int k = s; k < Math.min(nd, s + 1000); k++) db.deleteRecord(db.lookupByRID(rid[del1.get(k)], true)); }); }
        for (int k : del1) deleted.add(rid[k]);
        System.out.println("INFO deleted " + nd + " stats " + new TreeMap<>(idx.getStats()));
        // query loop: during the rebuild (and up to 600 s waiting for one to start/end)
        long qDuring = 0, badDuringJ = 0, badDuringS = 0, qAfter = 0, badAfterJ = 0, badAfterS = 0; boolean sawRebuild = false; int deletedLater = 0;
        final long t0 = System.currentTimeMillis(); int qi = 0;
        while (System.currentTimeMillis() - t0 < 900_000) {
          final boolean rb = st(idx, "asyncRebuildInProgress") > 0; if (rb) sawRebuild = true;
          if (!rb && sawRebuild) break;
          final int id = del1.get(qi++ % nd); final float[] q = vec[id];
          int bj = 0; for (Pair<RID, Float> p : idx.findNeighborsFromVector(q, 10, 100)) if (deleted.contains(p.getFirst())) bj++;
          int bs = 0; try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))", q)) {
            while (rs.hasNext()) { Object o = rs.next().getProperty("r"); if (o instanceof Identifiable && deleted.contains(((Identifiable) o).getIdentity())) bs++; } }
          if (rb) { qDuring++; badDuringJ += bj; badDuringS += bs; } else if (!sawRebuild) { qAfter++; badAfterJ += bj; badAfterS += bs; }
          // phase 2: while the rebuild runs, delete more records (one at a time)
          if (rb && deletedLater < later.size() && qi % 5 == 0) { final int k = later.get(deletedLater++); db.transaction(() -> db.deleteRecord(db.lookupByRID(rid[k], true))); deleted.add(rid[k]); }
        }
        System.out.println("INFO rebuild seen " + sawRebuild + " stats " + new TreeMap<>(idx.getStats()));
        // after the rebuild: every deleted record's own vector once more
        long qPost = 0, badPostJ = 0, badPostS = 0;
        final List<RID> dl = new ArrayList<>(deleted); final Map<RID, float[]> byRid = new HashMap<>(); for (int i = 0; i < n; i++) byRid.put(rid[i], vec[i]);
        for (int k = 0; k < Math.min(3000, dl.size()); k++) { final float[] q = byRid.get(dl.get(k)); qPost++;
          for (Pair<RID, Float> p : idx.findNeighborsFromVector(q, 10, 100)) if (deleted.contains(p.getFirst())) badPostJ++;
          try (ResultSet rs = db.query("sql", "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))", q)) {
            while (rs.hasNext()) { Object o = rs.next().getProperty("r"); if (o instanceof Identifiable && deleted.contains(((Identifiable) o).getIdentity())) badPostS++; } } }
        System.out.println("RESULT before-rebuild-started queries " + qAfter + " deleted_returned java " + badAfterJ + " sql " + badAfterS);
        System.out.println("RESULT during-rebuild queries " + qDuring + " deleted_returned java " + badDuringJ + " sql " + badDuringS + " (deleted during the rebuild: " + deletedLater + ")");
        System.out.println("RESULT after-rebuild queries " + qPost + " deleted_returned java " + badPostJ + " sql " + badPostS);
        System.out.println((badDuringJ + badDuringS + badAfterJ + badAfterS + badPostJ + badPostS == 0 ? "CHECK ok   " : "CHECK FAIL ") + "no deleted record returned; rebuild seen " + sawRebuild);
      }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version"));
  }
}
