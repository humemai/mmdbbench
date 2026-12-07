import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** java QuantRebuild <db> <quant> <dim> <n> : recall@10 and self-hit before/after REBUILD INDEX and reopen */
public class QuantRebuild {
  static Map<RID, float[]> vectors = new LinkedHashMap<>();
  static int DIM;

  public static void main(String[] args) throws Exception {
    final String quant = args[1];
    DIM = Integer.parseInt(args[2]);
    final int n = Integer.parseInt(args[3]);
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db = factory.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": " + DIM + ", \"similarity\": \"COSINE\", \"quantization\": \"" + quant + "\" }");
    Random random = new Random(42);
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        float[] v = new float[DIM];
        for (int d = 0; d < DIM; d++)
          v[d] = random.nextFloat() * 2 - 1;
        vectors.put(db.newDocument("Doc").set("vector", v).save().getIdentity(), v);
      }
    });
    check("after load", db);
    db.command("sql", "REBUILD INDEX `Doc[vector]`").close();
    check("after REBUILD INDEX", db);
    db.close();
    Database db2 = factory.open();
    check("after reopen", db2);
    db2.command("sql", "REBUILD INDEX `Doc[vector]`").close();
    check("after 2nd REBUILD", db2);
    db2.close();
  }

  static void check(String label, Database db) {
    TypeIndex ti = db.getSchema().getType("Doc").getPolymorphicIndexByProperties("vector");
    LSMVectorIndex index = (LSMVectorIndex) ti.getIndexesOnBuckets()[0];
    List<RID> rids = new ArrayList<>(vectors.keySet());
    int self = 0;
    double recall = 0;
    for (int q = 0; q < 100; q++) {
      RID target = rids.get(q * 37 % rids.size());
      float[] query = vectors.get(target);
      List<Pair<RID, Float>> hits = index.findNeighborsFromVector(query, 10, 200);
      if (!hits.isEmpty() && hits.get(0).getFirst().equals(target))
        self++;
      List<Map.Entry<RID, float[]>> exact = new ArrayList<>(vectors.entrySet());
      exact.sort(Comparator.comparingDouble(e -> cos(query, e.getValue())));
      Set<RID> top = new HashSet<>();
      for (int i = 0; i < 10; i++)
        top.add(exact.get(i).getKey());
      int h = 0;
      for (Pair<RID, Float> p : hits)
        if (top.contains(p.getFirst()))
          h++;
      recall += h / 10.0;
    }
    System.out.printf("%-22s index %s: self first %d/100, recall@10 %.3f, stats %s%n", label, index.getName(), self, recall / 100,
        index.getStats().get("totalVectors"));
  }

  static double cos(float[] a, float[] b) {
    double dot = 0, na = 0, nb = 0;
    for (int i = 0; i < a.length; i++) {
      dot += a[i] * b[i];
      na += a[i] * a[i];
      nb += b[i] * b[i];
    }
    return 1 - dot / Math.sqrt(na * nb);
  }
}
