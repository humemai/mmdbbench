// Page cache after N queries: Java API findNeighborsFromVector vs SQL "SELECT @rid FROM (SELECT expand(vectorNeighbors(...)))".
// Self-contained against the engine API (arcadedb-engine and its dependencies on the class path).
//   javac -cp 'lib/*' -d out RidOnlyPageCache.java
//   java -cp 'lib/*:out' RidOnlyPageCache build /tmp/ridonly INT8        (once per quantization: NONE | INT8)
//   java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly api         (one fresh JVM per mode: api | sql-rid)
//   java -cp 'lib/*:out' RidOnlyPageCache query /tmp/ridonly sql-rid
// Optional trailing arguments: N (default 50000), DIM (default 768), NQ (default 2000). K = 10, efSearch = 100.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.Identifiable;
import com.arcadedb.database.RID;
import com.arcadedb.engine.PageManager;
import com.arcadedb.index.IndexInternal;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.utility.Pair;

import java.util.Locale;
import java.util.Random;

public class RidOnlyPageCache {
  static final int K = 10, EF = 100;

  static float[] unit(final Random r, final int dim) {
    final float[] v = new float[dim];
    double s = 0;
    for (int i = 0; i < dim; i++) {
      v[i] = (float) r.nextGaussian();
      s += v[i] * v[i];
    }
    final float n = (float) Math.sqrt(s);
    for (int i = 0; i < dim; i++)
      v[i] /= n;
    return v;
  }

  static void build(final String dir, final String quant, final int n, final int dim) {
    final String meta = "{\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"" + (quant.equals("NONE") ? "" : ", \"quantization\": \"" + quant + "\"") + "}";
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists())
        f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.id INTEGER");
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (int b = 0; b < n; b += 5000) {
          final int s = b;
          db.transaction(() -> {
            for (int i = s; i < Math.min(n, s + 5000); i++)
              db.newDocument("Doc").set("id", i).set("embedding", unit(r, dim)).save();
          });
        }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + meta);
        for (final IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets())
          ((LSMVectorIndex) i).buildVectorGraphNow();
      }
    }
  }

  static void query(final String dir, final String mode, final int dim, final int nq) {
    try (DatabaseFactory f = new DatabaseFactory(dir); Database db = f.open()) {
      final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
      final String sql = "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, " + K + ", { efSearch: " + EF + " })))";
      final Random q = new Random(99);
      idx.findNeighborsFromVector(unit(q, dim), K, EF); // warm-up: loads the graph; the cache is read after it
      System.out.printf(Locale.ROOT, "before %s page_cache_MiB %.1f%n", mode, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0);
      for (int i = 0; i < nq; i++) {
        final float[] v = unit(q, dim);
        int rows = 0;
        if (mode.equals("api")) {
          for (final Pair<RID, Float> p : idx.findNeighborsFromVector(v, K, EF))
            rows++; // RIDs and distances only, no record is read
        } else {
          try (ResultSet rs = db.query("sql", sql, v)) {
            while (rs.hasNext()) {
              final Object o = rs.next().getProperty("r"); // only the RID is projected
              if (o instanceof Identifiable)
                rows++;
            }
          }
        }
        if (rows != K)
          throw new IllegalStateException("query " + i + " returned " + rows + " rows");
      }
      System.out.printf(Locale.ROOT, "after  %s page_cache_MiB %.1f (%d queries)%n", mode, PageManager.INSTANCE.getReadCacheRAM() / 1048576.0, nq);
    }
  }

  public static void main(final String[] a) {
    final int n = a.length > 3 ? Integer.parseInt(a[3]) : 50000, dim = a.length > 4 ? Integer.parseInt(a[4]) : 768, nq = a.length > 5 ? Integer.parseInt(a[5]) : 2000;
    if (a[0].equals("build"))
      build(a[1], a[2], n, dim);
    else
      query(a[1], a[2], dim, nq);
  }
}
