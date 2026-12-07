// OPEN-ITEMS #84 follow-up (2026-10-29): does the engine accept a scalar for an ARRAY_OF_FLOATS property, and what does an LSM_VECTOR
// index do with such a row? Per type kind (DOCUMENT, VERTEX): CREATE PROPERTY embedding ARRAY_OF_FLOATS + LSM_VECTOR index (3 dims);
// insert one row with a proper float[] and one row with a lone Double parameter (INSERT ... SET embedding = ?), then report the stored
// Java class of each value, the index entry count and whether a neighbors search finds each row. Prints RESULT lines; no assertions.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import java.util.ArrayList;
import java.util.List;

public class ScalarArrayFloats {
  public static void main(final String[] a) throws Exception {
    try (DatabaseFactory f = new DatabaseFactory(a[0])) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        for (final String kind : new String[] { "DOCUMENT", "VERTEX" }) {
          final String t = kind.equals("VERTEX") ? "V3" : "D3";
          db.command("sql", "CREATE " + kind + " TYPE " + t);
          db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
          db.command("sql", "CREATE PROPERTY " + t + ".embedding ARRAY_OF_FLOATS");
          db.command("sql", "CREATE INDEX ON " + t + " (embedding) LSM_VECTOR METADATA {\"dimensions\": 3, \"similarity\": \"COSINE\"}");
          String scalarError = "none";
          db.begin();
          db.command("sql", "INSERT INTO " + t + " SET id = 1, embedding = ?", (Object) new float[] { 0.9f, 0.1f, 0.0f });
          try {
            db.command("sql", "INSERT INTO " + t + " SET id = 2, embedding = ?", 0.5d);
          } catch (final Exception e) {
            scalarError = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
          }
          db.commit();
          final List<String> stored = new ArrayList<>();
          try (ResultSet rs = db.query("sql", "SELECT id, embedding FROM " + t + " ORDER BY id")) {
            while (rs.hasNext()) {
              final Result r = rs.next();
              final Object v = r.getProperty("embedding");
              stored.add("id" + r.getProperty("id") + "=" + (v == null ? "null" : v.getClass().getSimpleName()));
            }
          }
          long found1 = 0, found2 = 0;
          try (ResultSet rs = db.query("sql", "SELECT expand(vector.neighbors('" + t + "[embedding]', [0.9, 0.1, 0.0], 5))")) {
            while (rs.hasNext()) {
              final Object id = rs.next().getProperty("id");
              if (Integer.valueOf(1).equals(id)) found1++;
              if (Integer.valueOf(2).equals(id)) found2++;
            }
          }
          final long count = db.countType(t, false);
          System.out.println("RESULT kind=" + kind + " rows=" + count + " stored=[" + String.join(",", stored) + "] scalarInsert=" + scalarError
              + " neighborsFound id1=" + found1 + " id2=" + found2);
        }
      }
    }
    // Case B (the #84 order): the scalar row is loaded FIRST, the LSM_VECTOR index is created afterwards over existing rows.
    try (DatabaseFactory f = new DatabaseFactory(a[0] + "-b")) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        db.command("sql", "CREATE DOCUMENT TYPE B3");
        db.command("sql", "CREATE PROPERTY B3.id INTEGER");
        db.command("sql", "CREATE PROPERTY B3.embedding ARRAY_OF_FLOATS");
        String scalarError = "none";
        db.begin();
        db.command("sql", "INSERT INTO B3 SET id = 1, embedding = ?", (Object) new float[] { 0.9f, 0.1f, 0.0f });
        try {
          db.command("sql", "INSERT INTO B3 SET id = 2, embedding = ?", 0.5d);
        } catch (final Exception e) {
          scalarError = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
        }
        db.commit();
        final List<String> stored = new ArrayList<>();
        try (ResultSet rs = db.query("sql", "SELECT id, embedding FROM B3 ORDER BY id")) {
          while (rs.hasNext()) {
            final Result r = rs.next();
            final Object v = r.getProperty("embedding");
            stored.add("id" + r.getProperty("id") + "=" + (v == null ? "null" : v.getClass().getSimpleName() + (v instanceof float[] fa ? "[" + fa.length + "]" : "")));
          }
        }
        String indexError = "none";
        try {
          db.command("sql", "CREATE INDEX ON B3 (embedding) LSM_VECTOR METADATA {\"dimensions\": 3, \"similarity\": \"COSINE\"}");
        } catch (final Exception e) {
          indexError = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
        }
        long found1 = 0, found2 = 0;
        if (indexError.equals("none"))
          try (ResultSet rs = db.query("sql", "SELECT expand(vector.neighbors('B3[embedding]', [0.9, 0.1, 0.0], 5))")) {
            while (rs.hasNext()) {
              final Object id = rs.next().getProperty("id");
              if (Integer.valueOf(1).equals(id)) found1++;
              if (Integer.valueOf(2).equals(id)) found2++;
            }
          }
        System.out.println("RESULT case=B-load-then-index rows=" + db.countType("B3", false) + " stored=[" + String.join(",", stored) + "] scalarInsert=" + scalarError
            + " createIndex=" + indexError + " neighborsFound id1=" + found1 + " id2=" + found2);
      }
    }
    System.out.println("RESULT java=" + System.getProperty("java.version") + " engine=" + com.arcadedb.Constants.getVersion());
  }
}
