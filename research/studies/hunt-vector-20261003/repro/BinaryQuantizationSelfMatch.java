import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

public class BinaryQuantizationSelfMatch {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();

    // 1) one record queried by its own vector
    for (String quantization : List.of("NONE", "BINARY")) {
      String type = "Small" + quantization;
      createType(db, type, 4, quantization);
      db.transaction(() -> {
        db.newDocument(type).set("name", "A", "vector", new float[] { 0.9f, -0.1f, -0.2f, -0.8f }).save();
        db.newDocument(type).set("name", "B", "vector", new float[] { 0.9f, 0.5f, 0.1f, 0.2f }).save();
      });
      List<String> hits = new ArrayList<>();
      for (Pair<RID, Float> hit : index(db, type).findNeighborsFromVector(new float[] { 0.9f, -0.1f, -0.2f, -0.8f }, 2, 100))
        hits.add(hit.getFirst().asDocument().getString("name") + " at " + hit.getSecond());
      System.out.println(quantization + ", query = A's own vector: " + hits);
    }

    // 2) 2000 random 64-dimension vectors, each index queried by 100 of its own stored vectors
    Random random = new Random(42);
    List<float[]> vectors = new ArrayList<>();
    for (int i = 0; i < 2000; i++) {
      float[] v = new float[64];
      for (int d = 0; d < 64; d++)
        v[d] = random.nextFloat() * 2 - 1;
      vectors.add(v);
    }
    for (String quantization : List.of("NONE", "INT8", "BINARY")) {
      String type = "Doc" + quantization;
      createType(db, type, 64, quantization);
      List<RID> rids = new ArrayList<>();
      db.transaction(() -> {
        for (float[] v : vectors)
          rids.add(db.newDocument(type).set("vector", v).save().getIdentity());
      });
      int selfFirst = 0, hitsInExactTop10 = 0;
      for (int q = 0; q < 100; q++) {
        float[] query = vectors.get(q * 20);
        List<Pair<RID, Float>> hits = index(db, type).findNeighborsFromVector(query, 10, 200);
        if (hits.get(0).getFirst().equals(rids.get(q * 20)))
          selfFirst++;
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < vectors.size(); i++)
          order.add(i);
        order.sort(Comparator.comparingDouble(i -> -cosine(query, vectors.get(i))));
        Set<RID> exactTop10 = new HashSet<>();
        for (int i = 0; i < 10; i++)
          exactTop10.add(rids.get(order.get(i)));
        for (Pair<RID, Float> hit : hits)
          if (exactTop10.contains(hit.getFirst()))
            hitsInExactTop10++;
      }
      System.out.printf("%-6s: the queried record is the first hit for %d of 100 queries, recall@10 %.2f (efSearch 200)%n", quantization,
          selfFirst, hitsInExactTop10 / 1000.0);
    }
    db.close();
  }

  static void createType(Database db, String type, int dimensions, String quantization) {
    db.command("sql", "CREATE DOCUMENT TYPE " + type + " BUCKETS 1");
    db.command("sql", "CREATE PROPERTY " + type + ".vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON " + type + " (vector) LSM_VECTOR METADATA { \"dimensions\": " + dimensions
        + ", \"similarity\": \"COSINE\", \"quantization\": \"" + quantization + "\" }");
  }

  static LSMVectorIndex index(Database db, String type) {
    return (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName(type + "[vector]")).getIndexesOnBuckets()[0];
  }

  static double cosine(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < a.length; i++) {
      dot += a[i] * b[i];
      na += a[i] * a[i];
      nb += b[i] * b[i];
    }
    return dot / Math.sqrt(na * nb);
  }
}
