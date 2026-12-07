// REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;

/** args: dbPath trainNpy N buckets(0=default). Loads N vectors as Vec(vid, embedding) with no index. */
public class ArcadeLoad {
  public static void main(String[] a) throws Exception {
    Npy tr = new Npy(a[1]);
    int n = Integer.parseInt(a[2]);
    int buckets = Integer.parseInt(a[3]);
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) throw new IllegalStateException("exists " + a[0]);
    try (Database db = f.create()) {
      db.command("sql", "CREATE VERTEX TYPE Vec" + (buckets > 0 ? " BUCKETS " + buckets : ""));
      db.command("sql", "CREATE PROPERTY Vec.vid INTEGER");
      db.command("sql", "CREATE PROPERTY Vec.embedding ARRAY_OF_FLOATS");
      long t0 = System.nanoTime();
      final int B = 5000;
      for (int s = 0; s < n; s += B) {
        final int s0 = s;
        db.transaction(() -> {
          for (int i = s0; i < Math.min(n, s0 + B); i++) {
            MutableVertex v = db.newVertex("Vec");
            v.set("vid", i);
            v.set("embedding", tr.floats(i));
            v.save();
          }
        });
      }
      System.out.println("{\"event\":\"load\",\"n\":" + n + ",\"seconds\":" + (System.nanoTime() - t0) / 1e9
          + ",\"buckets\":" + db.getSchema().getType("Vec").getBuckets(false).size() + "}");
    }
  }
}
