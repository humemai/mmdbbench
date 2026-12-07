import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.util.*;

/**
 * Schema changes one at a time, each timed on its own: createDocumentType, createProperty, createTypeIndex, and
 * the same three through SQL. N rounds per statement kind, median and p90. Nothing else runs.
 *
 *   java DdlCost <dbDir> <rounds>
 */
public class DdlCost {
  public static void main(String[] a) {
    int rounds = Integer.parseInt(a[1]);
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", dir " + a[0]);
    try (DatabaseFactory f = new DatabaseFactory(a[0] + "/ddl")) {
      if (f.exists()) f.open().drop();
      try (Database db = f.create()) {
        List<Double> type = new ArrayList<>(), prop = new ArrayList<>(), idx = new ArrayList<>();
        List<Double> sqlType = new ArrayList<>(), sqlProp = new ArrayList<>(), sqlIdx = new ArrayList<>();
        for (int i = 0; i < rounds; i++) {
          long t0 = System.nanoTime();
          DocumentType t = db.getSchema().createDocumentType("A" + i);
          long t1 = System.nanoTime();
          t.createProperty("k", Type.LONG);
          long t2 = System.nanoTime();
          db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "A" + i, "k");
          long t3 = System.nanoTime();
          type.add((t1 - t0) / 1e6); prop.add((t2 - t1) / 1e6); idx.add((t3 - t2) / 1e6);
        }
        for (int i = 0; i < rounds; i++) {
          long t0 = System.nanoTime();
          db.command("sql", "CREATE DOCUMENT TYPE B" + i);
          long t1 = System.nanoTime();
          db.command("sql", "CREATE PROPERTY B" + i + ".k LONG");
          long t2 = System.nanoTime();
          db.command("sql", "CREATE INDEX ON B" + i + " (k) NOTUNIQUE");
          long t3 = System.nanoTime();
          sqlType.add((t1 - t0) / 1e6); sqlProp.add((t2 - t1) / 1e6); sqlIdx.add((t3 - t2) / 1e6);
        }
        // The same three statements for `rounds` more types, all inside ONE transaction: saveConfiguration() postpones
        // the schema write while a transaction is active, so if DDL is allowed here the file is written once.
        String batch = "ok";
        long b0 = System.nanoTime();
        try {
          db.begin();
          for (int i = 0; i < rounds; i++) {
            DocumentType t = db.getSchema().createDocumentType("C" + i);
            t.createProperty("k", Type.LONG);
            db.getSchema().createTypeIndex(Schema.INDEX_TYPE.LSM_TREE, false, "C" + i, "k");
          }
          db.commit();
        } catch (Exception e) {
          batch = e.getClass().getSimpleName() + ": " + e.getMessage();
          if (db.isTransactionActive()) db.rollback();
        }
        long b1 = System.nanoTime();
        System.out.printf("RESULT batched in one transaction: %d types+property+index in %.1f ms (%.2f ms per type), %s%n",
            rounds, (b1 - b0) / 1e6, (b1 - b0) / 1e6 / rounds, batch);
        System.out.printf("RESULT types in schema after: %d, C0 has index: %s%n", db.getSchema().getTypes().size(),
            db.getSchema().existsType("C0") && !db.getSchema().getType("C0").getAllIndexes(false).isEmpty());
        print("API createDocumentType", type); print("API createProperty", prop); print("API createTypeIndex", idx);
        print("SQL CREATE DOCUMENT TYPE", sqlType); print("SQL CREATE PROPERTY", sqlProp); print("SQL CREATE INDEX", sqlIdx);
        System.out.printf("RESULT schema files: %s%n", Arrays.toString(new java.io.File(a[0] + "/ddl").list((d, n) -> n.startsWith("schema"))));
      }
    }
  }

  static void print(String what, List<Double> v) {
    List<Double> s = new ArrayList<>(v.subList(Math.min(2, v.size()), v.size()));
    Collections.sort(s);
    System.out.printf("RESULT %-26s p50 %7.2f ms  p90 %7.2f ms  (n=%d after 2 warm-up)%n", what, s.get(s.size() / 2),
        s.get((int) (s.size() * 0.9)), s.size());
  }
}
