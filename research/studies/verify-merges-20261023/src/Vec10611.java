import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;
/** #10611: vectorNeighbors silently accepts rerank: 2.5 (truncated to 2) and a negative k (0 rows). Merge: both refused; the controls (rerank 2, k 2) still answer. args: dir. Prints CASE|name|rows=[..] or EXC|class|message. */
public class Vec10611 {
  static void run(Database db, String name, String sql, Object... args) {
    try {
      List<String> names = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT name FROM (SELECT expand(" + sql + "))", args)) { rs.forEachRemaining(r -> names.add(r.getProperty("name"))); }
      System.out.println("CASE|" + name + "|rows=" + names);
    } catch (Throwable t) { System.out.println("CASE|" + name + "|EXC " + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' ')); }
  }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    try (Database db = f.create()) {
      System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
      db.command("sql", "CREATE DOCUMENT TYPE Doc");
      db.command("sql", "CREATE PROPERTY Doc.name STRING");
      db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS");
      db.command("sql", "CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA { \"dimensions\": 2, \"similarity\": \"COSINE\" }");
      db.transaction(() -> {
        db.newDocument("Doc").set("name", "a", "vector", new float[] { 0.9f, 0.1f }).save();
        db.newDocument("Doc").set("name", "b", "vector", new float[] { 0.1f, 0.9f }).save();
        db.newDocument("Doc").set("name", "c", "vector", new float[] { 0.8f, 0.2f }).save();
      });
      float[] q = { 1f, 0f };
      run(db, "control k=3", "vectorNeighbors('Doc[vector]', ?, 3)", (Object) q);
      run(db, "control rerank=2 k=3", "vectorNeighbors('Doc[vector]', ?, 3, { rerank: 2 })", (Object) q);
      run(db, "rerank=2.5 (literal map)", "vectorNeighbors('Doc[vector]', ?, 3, { rerank: 2.5 })", (Object) q);
      run(db, "rerank=2.5 (param map)", "vectorNeighbors('Doc[vector]', ?, 3, ?)", q, Map.of("rerank", 2.5d));
      run(db, "rerank='2.5' (string)", "vectorNeighbors('Doc[vector]', ?, 3, ?)", q, Map.of("rerank", "2.5"));
      run(db, "efSearch=10.5", "vectorNeighbors('Doc[vector]', ?, 3, ?)", q, Map.of("efSearch", 10.5d));
      run(db, "k=-1", "vectorNeighbors('Doc[vector]', ?, -1)", (Object) q);
      run(db, "k=0", "vectorNeighbors('Doc[vector]', ?, 0)", (Object) q);
    }
    f.close();
  }
}
