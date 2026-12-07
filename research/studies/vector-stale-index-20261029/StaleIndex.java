// Stale index object after SQL REBUILD INDEX (2026-10-29). REBUILD INDEX drops the index and creates a new object; an object obtained BEFORE the rebuild is then
// invalid (isValid() false). LSMVectorIndex.checkIsValid() ("Index '...' is not valid. Probably has been drop or rebuilt") guards only a few methods in the source
// (buildVectorGraphIfPending, buildVectorGraphNow, scheduleCompaction, compact, setMetadata); the search path (findNeighborsFromVector), countEntries() and getStats() do not call it.
// Question: does the old LSM_VECTOR object answer (0 rows) instead of throwing, and how does an old LSM_TREE object (checkIsValid in get/countEntries) compare?
// N random dim-16 vectors (seed 7). Every probe prints INFO with the result or exception class + first message line; nothing is thrown out of main. No timings: correctness only.
import com.arcadedb.database.*;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;
import java.util.concurrent.Callable;

public class StaleIndex {
  static int fails = 0, silent = 0;

  static String err(Throwable e) { return e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0]; }

  /** Runs one probe; prints INFO with the answer or the exception; returns true when it threw. */
  static boolean probe(String label, Callable<Object> c) {
    try {
      final Object o = c.call();
      System.out.println("INFO " + label + ": ANSWERED " + o);
      return false;
    } catch (Throwable t) {
      System.out.println("INFO " + label + ": THREW " + err(t));
      return true;
    }
  }

  static int drain(IndexCursor c) { int n = 0; while (c.hasNext()) { c.next(); n++; } return n; }

  /** Expectation = what the engine's own checkIsValid message promises: an invalid (dropped or rebuilt) object refuses to answer. */
  static void check(String what, boolean threw) {
    if (!threw) { fails++; silent++; }
    System.out.println("CHECK " + (threw ? "ok  " : "FAIL") + " " + what + (threw ? " throws on the stale object" : " ANSWERS on the stale object instead of throwing"));
  }

  static long count(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) { return ((Number) rs.next().getProperty("c")).longValue(); }
  }

  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = a.length > 1 ? Integer.parseInt(a[1]) : 2000, dim = 16;
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        final Random r = new Random(7);
        db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        db.command("sql", "CREATE VERTEX TYPE Tag BUCKETS 1"); db.command("sql", "CREATE PROPERTY Tag.name STRING");
        db.transaction(() -> { for (int i = 0; i < n; i++) {
          final float[] v = new float[dim]; for (int j = 0; j < dim; j++) v[j] = (float) r.nextGaussian();
          db.newVertex("Doc").set("embedding", v).save();
          db.newVertex("Tag").set("name", "t" + i).save(); } });
        final float[] q = new float[dim]; final Random rq = new Random(11); for (int j = 0; j < dim; j++) q[j] = (float) rq.nextGaussian();

        // ---------- A. LSM_VECTOR ----------
        try {
          db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"COSINE\"}");
          final TypeIndex oldType = (TypeIndex) db.getSchema().getIndexByName("Doc[embedding]");
          final LSMVectorIndex oldIdx = (LSMVectorIndex) oldType.getIndexesOnBuckets()[0];
          oldIdx.buildVectorGraphIfPending(null);
          System.out.println("INFO A before REBUILD: findNeighborsFromVector k=5 -> " + oldIdx.findNeighborsFromVector(q, 5).size() + " rows; countEntries " + oldIdx.countEntries()
              + "; getStats totalVectors " + oldIdx.getStats().get("totalVectors") + "; TypeIndex.countEntries " + oldType.countEntries() + "; isValid bucket/type " + oldIdx.isValid() + "/" + oldType.isValid());

          db.command("sql", "REBUILD INDEX `Doc[embedding]`");
          final TypeIndex newType = (TypeIndex) db.getSchema().getIndexByName("Doc[embedding]");
          final LSMVectorIndex newIdx = (LSMVectorIndex) newType.getIndexesOnBuckets()[0];
          System.out.println("INFO A after REBUILD: TypeIndex object " + (newType == oldType ? "same" : "replaced") + ", bucket index object " + (newIdx == oldIdx ? "same" : "replaced"));
          System.out.println("INFO A control, NEW bucket object: findNeighborsFromVector k=5 -> " + newIdx.findNeighborsFromVector(q, 5).size() + " rows; countEntries " + newIdx.countEntries()
              + "; getStats totalVectors " + newIdx.getStats().get("totalVectors"));
          System.out.println("INFO A control, SQL vector.neighbors on the new index: " + count(db, "SELECT count(*) AS c FROM (SELECT expand(vector.neighbors('Doc[embedding]', " + Arrays.toString(q) + ", 5)))") + " rows");

          System.out.println("INFO A OLD bucket LSMVectorIndex isValid(): " + oldIdx.isValid());
          System.out.println("INFO A OLD TypeIndex isValid(): " + oldType.isValid());
          check("A old bucket findNeighborsFromVector(k=5)", probe("A old bucket findNeighborsFromVector(k=5)", () -> oldIdx.findNeighborsFromVector(q, 5).size() + " rows"));
          check("A old bucket countEntries()", probe("A old bucket countEntries()", () -> oldIdx.countEntries()));
          check("A old bucket getStats()", probe("A old bucket getStats()", () -> "totalVectors " + oldIdx.getStats().get("totalVectors") + " activeVectors " + oldIdx.getStats().get("activeVectors")));
          check("A old bucket get(vector key, 5) [SQL-free index API]", probe("A old bucket get(vector key, 5)", () -> drain(oldIdx.get(new Object[]{q}, 5)) + " rows"));
          check("A old TypeIndex countEntries()", probe("A old TypeIndex countEntries()", () -> oldType.countEntries()));
          check("A old TypeIndex getStats()", probe("A old TypeIndex getStats()", () -> oldType.getStats()));
          check("A old TypeIndex get(vector key, 5)", probe("A old TypeIndex get(vector key, 5)", () -> drain(oldType.get(new Object[]{q}, 5)) + " rows"));
          // the methods that DO call checkIsValid, as a positive control for the guard itself
          probe("A old bucket buildVectorGraphIfPending(null) (calls checkIsValid)", () -> oldIdx.buildVectorGraphIfPending(null));
        } catch (Throwable t) { fails++; System.out.println("CHECK FAIL A LSM_VECTOR scenario aborted: " + err(t)); }

        // ---------- B. LSM_TREE on a STRING property (contrast) ----------
        try {
          db.command("sql", "CREATE INDEX ON Tag (name) NOTUNIQUE");
          final TypeIndex oldType = (TypeIndex) db.getSchema().getIndexByName("Tag[name]");
          final com.arcadedb.index.IndexInternal oldIdx = oldType.getIndexesOnBuckets()[0];
          System.out.println("INFO B before REBUILD: bucket class " + oldIdx.getClass().getSimpleName() + "; get(t5) -> " + drain(oldIdx.get(new Object[]{"t5"})) + " rows; countEntries " + oldIdx.countEntries() + "; isValid bucket/type " + oldIdx.isValid() + "/" + oldType.isValid());
          db.command("sql", "REBUILD INDEX `Tag[name]`");
          final TypeIndex newType = (TypeIndex) db.getSchema().getIndexByName("Tag[name]");
          final com.arcadedb.index.IndexInternal newIdx = newType.getIndexesOnBuckets()[0];
          System.out.println("INFO B after REBUILD: TypeIndex object " + (newType == oldType ? "same" : "replaced") + ", bucket index object " + (newIdx == oldIdx ? "same" : "replaced")
              + "; control NEW bucket get(t5) -> " + drain(newIdx.get(new Object[]{"t5"})) + " rows, countEntries " + newIdx.countEntries());
          System.out.println("INFO B OLD bucket isValid(): " + oldIdx.isValid());
          System.out.println("INFO B OLD TypeIndex isValid(): " + oldType.isValid());
          check("B old bucket LSMTreeIndex get(t5)", probe("B old bucket get(t5)", () -> drain(oldIdx.get(new Object[]{"t5"})) + " rows"));
          check("B old bucket LSMTreeIndex countEntries()", probe("B old bucket countEntries()", () -> oldIdx.countEntries()));
          check("B old bucket LSMTreeIndex getStats()", probe("B old bucket getStats()", () -> oldIdx.getStats()));
          check("B old TypeIndex get(t5)", probe("B old TypeIndex get(t5)", () -> drain(oldType.get(new Object[]{"t5"})) + " rows"));
          check("B old TypeIndex countEntries()", probe("B old TypeIndex countEntries()", () -> oldType.countEntries()));
          check("B old TypeIndex getStats()", probe("B old TypeIndex getStats()", () -> oldType.getStats()));
        } catch (Throwable t) { fails++; System.out.println("CHECK FAIL B LSM_TREE scenario aborted: " + err(t)); }
      }
    } catch (Throwable t) { fails++; System.out.println("CHECK FAIL setup: " + err(t)); }
    System.out.println("RESULT fails=" + fails + " silentAnswers=" + silent + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
