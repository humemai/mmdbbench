import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

public class AutoCompact {
  static Map<RID, float[]> vectors = new HashMap<>();

  public static void main(String[] args) throws Exception {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 16, \"similarity\": \"COSINE\" }");
    Random random = new Random(42);
    db.transaction(() -> {
      for (int i = 0; i < Integer.parseInt(args[1]); i++)
        vectors.put(db.newDocument("Doc").set("vector", rnd(random)).save().getIdentity(), null);
    });
    for (RID rid : vectors.keySet())
      vectors.put(rid, (float[]) db.lookupByRID(rid, true).asDocument().get("vector"));
    LSMVectorIndex index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[vector]")).getIndexesOnBuckets()[0];
    check("after load", index, random);
    for (int round = 1; round <= 8; round++) {
      final List<RID> rids = new ArrayList<>(vectors.keySet()).subList(0, vectors.size() / 2);
      db.transaction(() -> {
        for (RID rid : rids) {
          float[] v = rnd(random);
          db.lookupByRID(rid, true).asDocument().modify().set("vector", v).save();
          vectors.put(rid, v);
        }
      });
      db.async().waitCompletion();
      Thread.sleep(500);
      System.out.println("round " + round + ": pages " + index.getTotalPages() + ", stats " + index.getStats().get("compactedPages") + " compacted pages, fileId " + index.getFileId());
      check("after re-embedding round " + round, index, random);
    }
    db.close();
  }

  static float[] rnd(Random random) {
    float[] v = new float[16];
    for (int d = 0; d < 16; d++)
      v[d] = random.nextFloat() * 2 - 1;
    return v;
  }

  static void check(String label, LSMVectorIndex index, Random random) {
    int wrongDistance = 0, missingSelf = 0;
    List<RID> rids = new ArrayList<>(vectors.keySet());
    for (int q = 0; q < 50; q++) {
      RID target = rids.get(q * 37 % rids.size());
      float[] query = vectors.get(target);
      List<Pair<RID, Float>> hits = index.findNeighborsFromVector(query, 5, 100);
      if (hits.isEmpty() || !hits.get(0).getFirst().equals(target))
        missingSelf++;
      for (Pair<RID, Float> hit : hits)
        if (Math.abs(hit.getSecond() - cosineDistance(query, vectors.get(hit.getFirst()))) > 1e-4)
          wrongDistance++;
    }
    System.out.println(label + ": 50 queries by a stored vector, its own record not first in " + missingSelf + ", hits with a wrong distance " + wrongDistance);
  }

  static double cosineDistance(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < a.length; i++) {
      dot += a[i] * b[i];
      na += a[i] * a[i];
      nb += b[i] * b[i];
    }
    return 1 - dot / Math.sqrt(na * nb);
  }
}
