import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.index.vector.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.utility.Pair;
import java.util.*;

/** TRUNCATE TYPE, DROP and re-create, an empty index written inside a transaction, rollback, and a search by key. */
public class VecEdge2 {
  static Database db;

  public static void main(String[] args) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " java " + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    db.command("sql", "CREATE VERTEX TYPE V BUCKETS 2");
    db.command("sql", "CREATE PROPERTY V.id STRING");
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS");
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": 3, \"similarity\": \"EUCLIDEAN\", \"idPropertyName\": \"id\" }");
    final float[] q = { 0, 0, 0.1f };

    // empty index, insert inside a tx, search inside, then roll back
    db.begin();
    for (int i = 0; i < 20; i++)
      db.newVertex("V").set("id", "a" + i, "emb", new float[] { i, 0, 0 }).save();
    show("inside tx on an empty index (expect a0..a4)", q, 5);
    db.rollback();
    show("after rollback (expect [])", q, 5);

    db.transaction(() -> {
      for (int i = 0; i < 2000; i++)
        db.newVertex("V").set("id", "b" + i, "emb", new float[] { i, 1, 0 }).save();
    });
    show("2000 committed (expect b0..b4)", q, 5);
    show("search by key 'b10' (expect b10, b9|b11, ...)", null, 5);

    db.command("sql", "TRUNCATE TYPE V UNSAFE");
    show("after TRUNCATE TYPE (expect [])", q, 5);
    db.transaction(() -> {
      for (int i = 0; i < 30; i++)
        db.newVertex("V").set("id", "c" + i, "emb", new float[] { i, 2, 0 }).save();
    });
    show("30 new after TRUNCATE (expect c0..c4)", q, 5);

    final String idx = db.getSchema().getType("V").getPolymorphicIndexByProperties("emb").getName();
    db.command("sql", "DROP INDEX `" + idx + "`");
    db.command("sql", "CREATE INDEX ON V (emb) LSM_VECTOR METADATA { \"dimensions\": 3, \"similarity\": \"EUCLIDEAN\" }");
    show("after DROP and re-CREATE (expect c0..c4)", q, 5);
    db.transaction(() -> db.command("sql", "DELETE FROM V WHERE id IN ['c0', 'c1']"));
    show("after deleting c0, c1 (expect c2..c6)", q, 5);
    db.close();
    db = f.open();
    show("after reopen (expect c2..c6)", q, 5);
    db.close();
  }

  static void show(String label, float[] q, int k) {
    final List<String> l = new ArrayList<>();
    try (ResultSet rs = q == null ?
        db.query("sql", "SELECT id, distance FROM (SELECT expand(vectorNeighbors('V[emb]', 'b10', " + k + ")))") :
        db.query("sql", "SELECT id, distance FROM (SELECT expand(vectorNeighbors('V[emb]', ?, " + k + ")))", q)) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        l.add(r.getProperty("id") + "@" + r.getProperty("distance"));
      }
    } catch (Exception e) {
      l.add("threw " + e);
    }
    System.out.println("RESULT " + label + ": " + l);
  }
}
