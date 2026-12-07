// REMOVE WHEN: the E-09 re-verification (this folder, README.md) is read. Does a PRODUCT index with fusedPQ=true get its FusedPQ codes read by SQL vectorNeighbors?
// Modes: build DIR FUSED(true|false) N DIM | sql DIR | direct DIR.  Run: java [flags] -cp "JARS/*" E09FusedPq.java MODE DIR ...
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.*;
import java.io.File;
import java.util.*;

public class E09FusedPq {
  static float[] vec(Random r, int dim) { float[] v = new float[dim]; for (int i = 0; i < dim; i++) v[i] = (float) r.nextGaussian(); return v; }
  public static void main(String[] a) throws Exception {
    String mode = a[0], dir = a[1];
    if (mode.equals("build")) {
      boolean fused = Boolean.parseBoolean(a[2]); int n = Integer.parseInt(a[3]), dim = Integer.parseInt(a[4]);
      Database db = new DatabaseFactory(dir).create();
      db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
      Random r = new Random(7);
      db.transaction(() -> { for (int i = 0; i < n; i++) { db.command("sql", "INSERT INTO Doc SET id = ?, embedding = ?", i, vec(r, dim)); } });
      db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\", \"quantization\": \"PRODUCT\", \"pqSubspaces\": 16, \"pqClusters\": 256, \"fusedPQ\": " + fused + "}");
      for (IndexInternal i : ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()) ((LSMVectorIndex) i).buildVectorGraphNow();
      db.close();
      long total = 0; StringBuilder sb = new StringBuilder();
      for (File f : new File(dir).listFiles()) if (f.getName().contains("vecgraph") || f.getName().contains("vecpq")) { total += f.length(); sb.append(f.getName()).append("=").append(f.length()).append(" "); }
      System.out.println("RESULT build fusedPQ=" + fused + " n=" + n + " dim=" + dim + " | graph/pq files: " + sb + "| total=" + total);
      return;
    }
    Database db = new DatabaseFactory(dir).open();
    Random q = new Random(99); int dim = ((float[]) db.query("sql", "SELECT embedding FROM Doc LIMIT 1").next().getProperty("embedding")).length; long hits = 0, rows = 0;
    LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
    for (int i = 0; i < 100; i++) {
      float[] qv = vec(q, dim);
      if (mode.equals("sql")) { try (ResultSet rs = db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 50 })))", qv)) { while (rs.hasNext()) { rs.next(); rows++; } } }
      else { rows += idx.findNeighborsFromVector(qv, 10).size(); }
    }
    System.out.println("RESULT " + mode + " | 100 queries, " + rows + " rows | engine " + com.arcadedb.Constants.getVersion());
    db.close();
  }
}
