import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** java CompactVariants <db> <n> <reembed fraction> <delete fraction> <how: sqltype|sqlbucket|java|none> */
public class CompactVariants {
  static Map<RID, float[]> vectors = new LinkedHashMap<>();

  public static void main(String[] args) throws Exception {
    final int n = Integer.parseInt(args[1]);
    final double re = Double.parseDouble(args[2]), del = Double.parseDouble(args[3]);
    final String how = args[4];
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    final Database db0 = factory.create();
    Database db = db0;
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 16, \"similarity\": \"COSINE\"" + (args.length > 5 ? ", " + args[5] : "") + " }");
    Random random = new Random(42);
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        float[] v = rnd(random);
        vectors.put(db0.newDocument("Doc").set("vector", v).save().getIdentity(), v);
      }
    });
    LSMVectorIndex index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[vector]")).getIndexesOnBuckets()[0];
    check("after load", index);
    final List<RID> rids = new ArrayList<>(vectors.keySet());
    db.transaction(() -> {
      for (int i = 0; i < (int) (n * re); i++) {
        float[] v = rnd(random);
        db0.lookupByRID(rids.get(i), true).asDocument().modify().set("vector", v).save();
        vectors.put(rids.get(i), v);
      }
      for (int i = 0; i < (int) (n * del); i++) {
        RID rid = rids.get(n - 1 - i);
        db0.lookupByRID(rid, true).asDocument().delete();
        vectors.remove(rid);
      }
    });
    check("after changes", index);
    System.out.println("stats before: " + sub(index.getStats()));
    switch (how) {
    case "sqltype" -> db.command("sql", "COMPACT INDEX `Doc[vector]`").close();
    case "sqlbucket" -> db.command("sql", "COMPACT INDEX `" + index.getName() + "`").close();
    case "java" -> {
      index.scheduleCompaction();
      System.out.println("compact() -> " + index.compact());
    }
    default -> {
    }
    }
    System.out.println("stats after:  " + sub(index.getStats()));
    check("after compaction (" + how + ")", index);
    Thread.sleep(3000);
    check("3 s later", index);
    db.close();
    db = factory.open();
    index = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[vector]")).getIndexesOnBuckets()[0];
    check("after reopen", index);
    db.close();
  }

  static Map<String, Object> sub(Map<String, Long> s) {
    Map<String, Object> m = new TreeMap<>();
    for (String k : List.of("totalVectors", "activeVectors", "deletedVectors", "graphNodeCount", "graphState", "deltaVectorsCount", "mutationsSinceRebuild"))
      m.put(k, s.get(k));
    return m;
  }

  static float[] rnd(Random random) {
    float[] v = new float[16];
    for (int d = 0; d < 16; d++)
      v[d] = random.nextFloat() * 2 - 1;
    return v;
  }

  static void check(String label, LSMVectorIndex index) {
    int wrongDistance = 0, missingSelf = 0, hitsTotal = 0, dead = 0;
    List<RID> rids = new ArrayList<>(vectors.keySet());
    for (int q = 0; q < 100; q++) {
      RID target = rids.get(q * 37 % rids.size());
      float[] query = vectors.get(target);
      List<Pair<RID, Float>> hits = index.findNeighborsFromVector(query, 5, 100);
      if (hits.isEmpty() || !hits.get(0).getFirst().equals(target))
        missingSelf++;
      for (Pair<RID, Float> hit : hits) {
        hitsTotal++;
        if (!vectors.containsKey(hit.getFirst()))
          dead++;
        else if (Math.abs(hit.getSecond() - cosineDistance(query, vectors.get(hit.getFirst()))) > 1e-4)
          wrongDistance++;
      }
    }
    System.out.printf("%-32s 100 queries by a stored vector: own record not first %d, of %d hits %d deleted, %d with a wrong distance%n", label, missingSelf,
        hitsTotal, dead, wrongDistance);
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
