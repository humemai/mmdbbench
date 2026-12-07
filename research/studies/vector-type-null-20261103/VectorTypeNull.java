import com.arcadedb.Constants;
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * `@type` is null on the rows of SELECT FROM (SELECT expand(vectorNeighbors(...))), while `@rid` and the stored properties resolve.
 * Engine API only. Args: DB_DIR. Prints the engine version and one CHECK line per case; exits 3 when a case returned no row.
 * A CHECK line says FAIL when a row has no type "T", no name or no rid. The exit code is 0 for FAIL: the lines are the result.
 */
public class VectorTypeNull {
  static final int N = 20, DIM = 16, K = 3;
  static int emptyCases = 0;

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

  /** Runs one query, prints one OBS line per row and one CHECK line. ridKey, typeKey and nameKey are the keys of the result row. */
  static void run(final Database db, final String id, final String label, final String sql, final String ridKey, final String typeKey, final String nameKey,
      final int expectedRows, final Object... params) {
    final List<String> types = new ArrayList<>();
    int rows = 0;
    boolean ok = true;
    try (ResultSet rs = db.query("sql", sql, params)) {
      while (rs.hasNext()) {
        final Result row = rs.next();
        rows++;
        final Object rid = row.getProperty(ridKey), type = row.getProperty(typeKey), name = row.getProperty(nameKey);
        types.add(String.valueOf(type));
        System.out.println("OBS [" + id + "] row " + rows + ": " + ridKey + "=" + rid + " " + typeKey + "=" + type + " " + nameKey + "=" + name
            + " isElement=" + row.isElement() + " element=" + row.getElement().map(e -> e.getIdentity() + "/" + e.getTypeName()).orElse("none") + " names=" + row.getPropertyNames());
        if (rid == null || !"T".equals(type) || !(name instanceof String))
          ok = false;
      }
    }
    if (rows == 0)
      emptyCases++;
    if (rows != expectedRows)
      ok = false;
    System.out.println("CHECK " + id + " " + (ok ? "ok" : "FAIL") + ": " + label + " (rows=" + rows + ", " + typeKey + " per row=" + types + ")");
  }

  public static void main(final String[] a) {
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final DatabaseFactory factory = new DatabaseFactory(a[0]);
    if (factory.exists())
      factory.open().drop();
    try (Database db = factory.create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T BUCKETS 1");
      db.command("sql", "CREATE PROPERTY T.name STRING");
      db.command("sql", "CREATE PROPERTY T.vec ARRAY_OF_FLOATS");
      final Random r = new Random(11);
      final float[] q = unit(r, DIM);
      db.transaction(() -> {
        for (int i = 0; i < N; i++)
          db.newDocument("T").set("name", "n" + i).set("vec", i == 0 ? q : unit(r, DIM)).save();
      });
      db.command("sql", "CREATE INDEX ON T (vec) LSM_VECTOR METADATA {\"dimensions\": " + DIM + ", \"similarity\": \"COSINE\"}");
      for (final Object i : ((TypeIndex) db.getSchema().getIndexByName("T[vec]")).getIndexesOnBuckets())
        if (i instanceof LSMVectorIndex v)
          v.buildVectorGraphNow();

      final String vn = "vectorNeighbors('T[vec]', ?, " + K + ")";
      run(db, "a", "`SELECT FROM (SELECT expand(vectorNeighbors(...)))`, type read as `@type`", "SELECT FROM (SELECT expand(" + vn + "))", "@rid", "@type", "name", K,
          (Object) q);
      run(db, "b", "`SELECT @rid AS r, @type AS t, name FROM (SELECT expand(vectorNeighbors(...)))`", "SELECT @rid AS r, @type AS t, name FROM (SELECT expand(" + vn + "))",
          "r", "t", "name", K, (Object) q);
      run(db, "c", "control: `SELECT @rid AS r, @type AS t, name FROM T LIMIT 3`", "SELECT @rid AS r, @type AS t, name FROM T LIMIT " + K, "r", "t", "name", K);
      run(db, "d", "control: `SELECT @rid AS r, @type AS t, name FROM (SELECT FROM T LIMIT 3)`", "SELECT @rid AS r, @type AS t, name FROM (SELECT FROM T LIMIT " + K + ")",
          "r", "t", "name", K);
    }
    if (emptyCases > 0) {
      System.out.println("RESULT empty cases=" + emptyCases);
      System.exit(3);
    }
    System.out.println("RESULT done");
  }
}
