import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** PRODUCT quantization: approximate search vs brute force, before and after changes, and after a reopen. */
public class VecPQ {
  static Map<RID, float[]> live = new LinkedHashMap<>();
  static Database db;

  public static void main(String[] args) {
    final int n = Integer.parseInt(args[1]);
    DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
    db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 32, \"similarity\": \"COSINE\", \"quantization\": \"PRODUCT\" }");
    Random r = new Random(4);
    db.transaction(() -> {
      for (int i = 0; i < n; i++) {
        float[] v = rnd(r);
        live.put(db.newDocument("Doc").set("vector", v).save().getIdentity(), v);
      }
    });
    check("after load");
    List<RID> rids = new ArrayList<>(live.keySet());
    db.transaction(() -> {
      for (int i = 0; i < n / 10; i++) {
        db.lookupByRID(rids.get(i), true).asDocument().delete();
        live.remove(rids.get(i));
      }
      for (int i = n / 10; i < n / 5; i++) {
        float[] v = rnd(r);
        db.lookupByRID(rids.get(i), true).asDocument().modify().set("vector", v).save();
        live.put(rids.get(i), v);
      }
    });
    check("after 10% deleted, 10% re-embedded");
    db.close();
    db = f.open();
    check("after reopen");
    db.close();
  }

  static void check(String label) {
    LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[vector]")).getIndexesOnBuckets()[0];
    Random qr = new Random(9);
    int dead = 0, dup = 0, shortA = 0;
    double recall = 0, recallExact = 0;
    for (int q = 0; q < 100; q++) {
      float[] v = rnd(qr);
      List<Pair<RID, Float>> got = idx.findNeighborsFromVectorApproximate(v, 10);
      List<Pair<RID, Float>> ex = idx.findNeighborsFromVector(v, 10, 200);
      List<Map.Entry<RID, float[]>> all = new ArrayList<>(live.entrySet());
      all.sort(Comparator.comparingDouble(e -> cos(v, e.getValue())));
      Set<RID> top = new HashSet<>();
      for (int i = 0; i < 10; i++)
        top.add(all.get(i).getKey());
      Set<RID> seen = new HashSet<>();
      if (got.size() < 10)
        shortA++;
      int h = 0, he = 0;
      for (Pair<RID, Float> p : got) {
        if (!seen.add(p.getFirst()))
          dup++;
        if (!live.containsKey(p.getFirst()))
          dead++;
        if (top.contains(p.getFirst()))
          h++;
      }
      for (Pair<RID, Float> p : ex)
        if (top.contains(p.getFirst()))
          he++;
      recall += h / 10.0;
      recallExact += he / 10.0;
    }
    System.out.printf("RESULT %-36s PQ available %s: approximate recall@10 %.3f (exact path %.3f), deleted returned %d, dup %d, short %d%n", label,
        idx.isPQSearchAvailable(), recall / 100, recallExact / 100, dead, dup, shortA);
  }

  static float[] rnd(Random r) {
    float[] v = new float[32];
    for (int d = 0; d < 32; d++)
      v[d] = r.nextFloat() * 2 - 1;
    return v;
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
