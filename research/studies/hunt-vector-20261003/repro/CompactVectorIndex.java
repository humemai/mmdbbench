import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

public class CompactVectorIndex {
  static Map<RID, float[]> vectors = new LinkedHashMap<>();

  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 16, \"similarity\": \"COSINE\" }");

    Random random = new Random(42);
    db.transaction(() -> {
      for (int i = 0; i < 2000; i++) {
        float[] v = new float[16];
        for (int d = 0; d < 16; d++)
          v[d] = random.nextFloat() * 2 - 1;
        vectors.put(db.newDocument("Doc").set("vector", v).save().getIdentity(), v);
      }
    });

    // re-embed a quarter of the records, which leaves superseded vectors in the index file
    db.transaction(() -> {
      List<RID> rids = new ArrayList<>(vectors.keySet());
      for (int i = 0; i < 500; i++) {
        float[] v = new float[16];
        for (int d = 0; d < 16; d++)
          v[d] = random.nextFloat() * 2 - 1;
        db.lookupByRID(rids.get(i), true).asDocument().modify().set("vector", v).save();
        vectors.put(rids.get(i), v);
      }
    });

    check("before COMPACT INDEX", db);
    db.command("sql", "COMPACT INDEX `Doc[vector]`").close();
    check("after COMPACT INDEX", db);
    db.close();

    Database reopened = factory.open();
    check("after close and open", reopened);
    reopened.close();
  }

  // Queries the index with 100 stored vectors: each should find its own record first, at distance 0
  static void check(String label, Database db) {
    LSMVectorIndex index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[vector]")).getIndexesOnBuckets()[0];
    List<RID> rids = new ArrayList<>(vectors.keySet());
    int ownFirst = 0, wrongDistance = 0;
    for (int q = 0; q < 100; q++) {
      float[] query = vectors.get(rids.get(q * 20));
      List<Pair<RID, Float>> hits = index.findNeighborsFromVector(query, 5, 100);
      if (hits.get(0).getFirst().equals(rids.get(q * 20)))
        ownFirst++;
      for (Pair<RID, Float> hit : hits)
        if (Math.abs(hit.getSecond() - cosineDistance(query, vectors.get(hit.getFirst()))) > 1e-4)
          wrongDistance++;
      if (q == 0) {
        System.out.println(label + ", query = the vector of " + rids.get(0) + ":");
        for (Pair<RID, Float> hit : hits)
          System.out.printf("    %-8s reported distance %.4f, its stored vector is at %.4f%n", hit.getFirst(), hit.getSecond(),
              cosineDistance(query, vectors.get(hit.getFirst())));
      }
    }
    System.out.println("  100 queries by a stored vector: own record first in " + ownFirst + ", hits with a wrong distance " + wrongDistance + " of 500");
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
