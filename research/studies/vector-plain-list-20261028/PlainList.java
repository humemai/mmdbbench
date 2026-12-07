// Does a vector given as a List<Double> (what the Python bindings send for a plain list of floats, also after arcadedb-python #107) reach an LSM_VECTOR index
// over an ARRAY_OF_FLOATS property? (2026-10-28; seen on the 26.10.2.post1 wheel: SQL INSERT with a plain list, then CREATE INDEX logged SEVERE "Expected float
// array ... as key for vector" per record.) Three groups of N rows on one type: SQL INSERT with an ArrayList<Double> parameter, newDocument().set() with an
// ArrayList<Double>, and SQL INSERT with a float[] (the control, what to_java_float_array sends). Prints the stored Java class per group, the index entry count,
// and whether vectorNeighbors answers a row of the same group for each group's first vector (only an indexed group finds itself). CHECKs: every group indexed and found.
import com.arcadedb.database.*;
import com.arcadedb.index.TypeIndex;
import com.arcadedb.index.vector.LSMVectorIndex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.*;

public class PlainList {
  public static void main(String[] a) throws Exception {
    final String dir = a[0]; final int n = Integer.parseInt(a[1]), dim = Integer.parseInt(a[2]); int fails = 0;
    try (DatabaseFactory f = new DatabaseFactory(dir)) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE Doc BUCKETS 1");
        db.command("sql", "CREATE PROPERTY Doc.grp STRING"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS");
        final Random r = new Random(7); final String[] groups = {"sql-list", "set-list", "sql-floatarray"}; final Map<String, float[]> first = new HashMap<>();
        final Set<String> inserted = new LinkedHashSet<>();
        for (String g : groups) try { db.transaction(() -> { for (int i = 0; i < n; i++) {
          final float[] v = new float[dim]; for (int j = 0; j < dim; j++) v[j] = (float) r.nextGaussian(); if (i == 0) first.put(g, v);
          final List<Double> l = new ArrayList<>(dim); for (float x : v) l.add((double) x);
          switch (g) {
            case "sql-list" -> db.command("sql", "INSERT INTO Doc SET grp = ?, embedding = ?", g, l);
            case "set-list" -> db.newDocument("Doc").set("grp", g).set("embedding", l).save();
            default -> db.command("sql", "INSERT INTO Doc SET grp = ?, embedding = ?", g, v);
          } } }); inserted.add(g); }
          catch (Exception ex) { fails++; System.out.println("CHECK FAIL insert " + g + ": " + ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0]); }
        for (String g : inserted) try (ResultSet rs = db.query("sql", "SELECT embedding FROM Doc WHERE grp = ? LIMIT 1", g)) {
          final Object e = rs.next().getProperty("embedding"); System.out.println("INFO stored " + g + ": " + (e == null ? "null" : e.getClass().getName())); }
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {\"dimensions\": " + dim + ", \"similarity\": \"EUCLIDEAN\"}");
        final LSMVectorIndex idx = (LSMVectorIndex) ((TypeIndex) db.getSchema().getIndexByName("Doc[embedding]")).getIndexesOnBuckets()[0];
        idx.buildVectorGraphIfPending(null);
        final long cnt = idx.countEntries(); final boolean all = cnt == (long) inserted.size() * n && inserted.size() == 3; if (!all) fails++;
        System.out.println("CHECK " + (all ? "ok  " : "FAIL") + " index entries " + cnt + " of " + inserted.size() * n + " rows inserted (" + 3 * n + " attempted)");
        for (String g : inserted) {
          String top = "none";
          try (ResultSet rs = db.query("sql", "SELECT grp FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 1)))", (Object) first.get(g))) {
            if (rs.hasNext()) { final Result x = rs.next(); top = String.valueOf((Object) x.getProperty("grp")); } }
          catch (Exception ex) { top = "error " + ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage()).split("\n")[0]; }
          final boolean ok = top.equals(g); if (!ok) fails++;
          System.out.println("CHECK " + (ok ? "ok  " : "FAIL") + " " + g + ": nearest neighbour of its own first vector = " + top);
        }
      }
    }
    System.out.println("RESULT fails=" + fails + " java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
  }
}
