// Does Python create_vector_index(build_graph_now=True) build the graph twice on a populated type? (2026-10-28) The same calls in Java:
// create `builder`: Schema.buildTypeIndex("Doc", {"embedding"}).withType(LSM_VECTOR)...create() (core.py create_vector_index), or `sql`: CREATE INDEX (the harness), then
// mode `now`: LSMVectorIndex.buildVectorGraphNow() (what VectorIndex.build_graph_now() calls today), or mode `ifpending`: buildVectorGraphIfPending(null)
// (the skip-if-current call, the candidate fix). The engine's own "Building JVector graph index" lines between the MARK lines count each step's graph builds.
import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import java.util.*;

public class DoubleBuild {
  public static void main(String[] a) throws Exception {
    final String dir = a[0], mode = a[3], how = a[4]; final int n = Integer.parseInt(a[1]), dim = Integer.parseInt(a[2]);
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (int b = 0; b < n; b += 5000) { final int s = b; db.transaction(() -> { for (int i = s; i < Math.min(n, s + 5000); i++) {
          final float[] v = new float[dim]; for (int j = 0; j < dim; j++) v[j] = (float) r.nextGaussian(); db.newVertex("Doc").set("embedding", v).save(); } }); }
        System.out.println("MARK create start"); long t = System.nanoTime();
        final TypeIndex ti;
        if (how.equals("sql")) { db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"}");
          ti = (TypeIndex) db.getSchema().getIndexByName("Doc[embedding]"); }
        else ti = ((TypeLSMVectorIndexBuilder) db.getSchema().buildTypeIndex("Doc", new String[]{"embedding"}).withType(Schema.INDEX_TYPE.LSM_VECTOR))
            .withDimensions(dim).withSimilarity("COSINE").create();
        System.out.printf(Locale.ROOT, "MARK create end %.2f s%n", (System.nanoTime() - t) / 1e9);
        final LSMVectorIndex idx = (LSMVectorIndex) ti.getIndexesOnBuckets()[0];
        System.out.println("MARK " + mode + " start"); t = System.nanoTime();
        final String ran = mode.equals("now") ? "-" : String.valueOf(idx.buildVectorGraphIfPending(null)); if (mode.equals("now")) idx.buildVectorGraphNow();
        System.out.printf(Locale.ROOT, "MARK %s end %.2f s ran=%s%n", mode, (System.nanoTime() - t) / 1e9, ran);
      }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
