// Vector capabilities that source reading alone does not settle (2026-10-28): SQL ALTER DATABASE of a database-scope vector setting (read back through the index stats),
// SQL REBUILD INDEX on an LSM_VECTOR index, Cypher CREATE VECTOR INDEX in Neo4j syntax (the source rejects it), and Cypher SHOW VECTOR INDEXES. N random vectors (seed 7).
// Every step prints INFO or CHECK; an engine error is printed, never thrown, so one failing step does not hide the others.
import com.arcadedb.database.*;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

public class Capability {
  static String err(Exception e) { return e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }
  static List<Map<String, Object>> rows(Database db, String lang, String q) {
    final List<Map<String, Object>> out = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) { while (rs.hasNext()) out.add(rs.next().toMap()); }
    return out;
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), dim = 16; int fails = 0;
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        db.command("sql", "CREATE VERTEX TYPE Doc2 BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc2.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7);
        for (String t : new String[]{"Doc", "Doc2"}) db.transaction(() -> { for (int i = 0; i < n; i++) {
          final float[] v = new float[dim]; for (int j = 0; j < dim; j++) v[j] = (float) r.nextGaussian(); db.newVertex(t).set("embedding", v).save(); } });
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"}");
        final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
        idx.buildVectorGraphIfPending(null);
        final long thr0 = idx.getStats().get("effectiveMutationsThreshold"), rb0 = idx.getStats().get("graphRebuildCount");
        System.out.println("INFO built " + n + " vectors; effectiveMutationsThreshold " + thr0 + " graphRebuildCount " + rb0);

        // 1. SQL ALTER DATABASE of a SCOPE.DATABASE vector setting, read back where the engine uses it
        String used = null;
        for (String stmt : new String[]{"ALTER DATABASE `arcadedb.vectorIndex.rebuildGraphRatio` 0.05", "ALTER DATABASE arcadedb.vectorIndex.rebuildGraphRatio 0.05"}) {
          try { db.command("sql", stmt); used = stmt; break; } catch (Exception e) { System.out.println("INFO alter variant refused: " + stmt + " -> " + err(e)); }
        }
        final long thr1 = idx.getStats().get("effectiveMutationsThreshold");
        final boolean okAlter = used != null && thr1 == Math.max(100, (long) (n * 0.05));
        if (!okAlter) fails++;
        System.out.println("CHECK " + (okAlter ? "ok  " : "FAIL") + " ALTER DATABASE sets rebuildGraphRatio: " + (used == null ? "no variant accepted" : "[" + used + "]") + "; effectiveMutationsThreshold " + thr0 + " -> " + thr1 + " (expected " + Math.max(100, (long) (n * 0.05)) + ")");

        // 2. SQL REBUILD INDEX on the vector index
        try {
          db.command("sql", "REBUILD INDEX `Doc[embedding]`");
          final LSMVectorIndex idx2 = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];   // REBUILD INDEX may replace the index object
          final long rb1 = idx2.getStats().get("graphRebuildCount"), cnt = idx2.countEntries();
          System.out.println("INFO REBUILD INDEX " + (idx2 == idx ? "kept the same index object" : "replaced the index object (the old one is stale)"));
          List<Map<String, Object>> hit = rows(db, "sql", "SELECT count(*) AS c FROM (SELECT expand(vector.neighbors('Doc[embedding]', [" + "0.1,".repeat(dim - 1) + "0.1], 5)))");
          final boolean okRebuild = cnt == n && !hit.isEmpty() && ((Number) hit.get(0).get("c")).longValue() == 5;
          if (!okRebuild) fails++;
          System.out.println("CHECK " + (okRebuild ? "ok  " : "FAIL") + " REBUILD INDEX on LSM_VECTOR: entries " + cnt + " of " + n + ", search answers " + (hit.isEmpty() ? "nothing" : hit.get(0).get("c")) + " of 5; graphRebuildCount " + rb0 + " -> " + rb1);
        } catch (Exception e) { fails++; System.out.println("CHECK FAIL REBUILD INDEX on LSM_VECTOR: " + err(e)); }

        // 3. Cypher CREATE VECTOR INDEX in Neo4j syntax on Doc2 (the source rejects it: recorded, not counted)
        try {
          db.command("opencypher", "CREATE VECTOR INDEX doc2v IF NOT EXISTS FOR (d:Doc2) ON d.embedding OPTIONS {indexConfig: {`vector.dimensions`: " + dim + ", `vector.similarity_function`: 'cosine'}}");
          System.out.println("INFO Cypher CREATE VECTOR INDEX accepted; Doc2 indexes now: " + db.getSchema().getType("Doc2").getAllIndexes(false).size());
        } catch (Exception e) { System.out.println("INFO Cypher CREATE VECTOR INDEX refused: " + err(e)); }

        // 4. Cypher SHOW VECTOR INDEXES
        try {
          final List<Map<String, Object>> show = rows(db, "opencypher", "SHOW VECTOR INDEXES");
          for (Map<String, Object> m : show) System.out.println("INFO SHOW VECTOR INDEXES row: name=" + m.get("name") + " state=" + m.get("state") + " populationPercent=" + m.get("populationPercent") + " type=" + m.get("type") + " options=" + m.get("options"));
          final boolean okShow = show.stream().anyMatch(m -> String.valueOf(m.get("name")).contains("Doc") || String.valueOf(m.get("labelsOrTypes")).contains("Doc"));
          if (!okShow) fails++;
          System.out.println("CHECK " + (okShow ? "ok  " : "FAIL") + " SHOW VECTOR INDEXES lists the Doc vector index (" + show.size() + " rows)");
        } catch (Exception e) { fails++; System.out.println("CHECK FAIL SHOW VECTOR INDEXES: " + err(e)); }
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
