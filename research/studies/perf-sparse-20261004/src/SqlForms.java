import com.arcadedb.database.*;
import com.arcadedb.index.Index;
import com.arcadedb.index.sparsevector.LSMSparseVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.*;

/**
 * Functional check, untimed: which SQL forms of a sparse top-10 return only ids, and do they return the same RIDs in the
 * same order as the lane's form? 2,000 random sparse documents, one query.
 *   java SqlForms <dbPath> <ignored>
 */
public class SqlForms {
  public static void main(String[] a) throws Exception {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.id LONG");
      db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS");
      db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA {\"dimensions\": 1000}");
      final Random r = new Random(7);
      db.begin();
      for (int i = 0; i < 2000; i++) {
        final TreeSet<Integer> d = new TreeSet<>();
        while (d.size() < 30) d.add(r.nextInt(1000));
        final int[] t = d.stream().mapToInt(x -> x).toArray();
        final float[] w = new float[t.length];
        for (int j = 0; j < w.length; j++) w[j] = r.nextFloat();
        db.newDocument("Doc").set("id", (long) i, "tokens", t, "weights", w).save();
      }
      db.commit();
      for (Index idx : db.getSchema().getIndexes()) if (idx instanceof LSMSparseVectorIndex s) s.compact();
      final int[] qt = { 3, 17, 99, 250, 400, 777 };
      final float[] qw = { 0.5f, 1f, 0.3f, 0.9f, 0.2f, 0.7f };
      final String n = "Doc[tokens,weights]";
      final String[] forms = {
          "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))",
          "SELECT `@rid` AS rid, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))",
          "SELECT @rid AS rid, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))",
          "SELECT record.@rid AS rid, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))",
          "SELECT id, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))",
          "SELECT `vector.sparseNeighbors`(?, ?, ?, ?).`@rid` AS rids",
      };
      for (String sql : forms) {
        try (ResultSet rs = db.query("sql", sql, n, qt, qw, 10)) {
          final List<String> out = new ArrayList<>();
          String keys = null;
          while (rs.hasNext()) {
            final Result row = rs.next();
            if (keys == null) keys = row.getPropertyNames().toString();
            Object v = row.getPropertyNames().contains("@rid") ? row.getProperty("@rid")
                : row.getPropertyNames().contains("rid") ? row.getProperty("rid")
                : row.getPropertyNames().contains("rids") ? row.getProperty("rids")
                : row.getPropertyNames().contains("id") ? "id=" + row.getProperty("id") : "?";
            out.add(String.valueOf(v));
          }
          System.out.println("FORM " + sql + "\n  keys " + keys + "\n  " + out);
        } catch (Exception e) {
          System.out.println("FORM " + sql + "\n  FAILS " + e.getClass().getSimpleName() + ": " + e.getMessage().split("\n")[0]);
        }
      }
      db.drop();
    }
  }
}
