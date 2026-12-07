import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.index.*;
import com.arcadedb.query.select.*;
import com.arcadedb.schema.*;
import java.io.File;
import java.util.*;
import java.util.stream.*;

/** Java API page claims. arg0 = base path. */
public class JavaDocs {
  static void del(File f) { if (!f.exists()) return; if (f.isDirectory()) for (File c : f.listFiles()) del(c); f.delete(); }
  static void t(String name, Runnable r) { try { r.run(); } catch (Throwable e) { System.out.println(name + " -> EXC " + e.getClass().getName() + ": " + e.getMessage()); } }
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    String base = a[0];
    // A. Select API page, "Complete Example", copied verbatim
    del(new File(base + "-A"));
    t("A complete example", () -> {
      try (DatabaseFactory factory = new DatabaseFactory(base + "-A")) {
        Database database;
        if (factory.exists())
          database = factory.open();
        else
          database = factory.create();
        // Create schema
        database.getSchema().createVertexType("Person")
            .createProperty("name", Type.STRING)
            .createIndex(Schema.INDEX_TYPE.LSM_TREE, true);
        database.getSchema().createVertexType("Person")
            .createProperty("age", Type.INTEGER);
        database.getSchema().createEdgeType("FRIENDS");
        System.out.println("A schema created");
        database.close();
      }
    });
    // B. DatabaseFactory claims
    del(new File(base + "-B"));
    t("B create-existing", () -> {
      DatabaseFactory f = new DatabaseFactory(base + "-B");
      Database d = f.create(); d.close();
      System.out.println("B exists()=" + f.exists());
      try { Database d2 = f.create(); System.out.println("B second create returned, isOpen=" + d2.isOpen()); d2.close(); } catch (Throwable e) { System.out.println("B second create -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
    });
    t("B open-missing", () -> {
      DatabaseFactory f = new DatabaseFactory(base + "-B-missing");
      try { Database d = f.open(); System.out.println("B open missing returned, isOpen=" + d.isOpen()); d.close(); } catch (Throwable e) { System.out.println("B open missing -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
      try { Database d = f.open(com.arcadedb.engine.ComponentFile.MODE.READ_ONLY); System.out.println("B open RO missing returned"); d.close(); } catch (Throwable e) { System.out.println("B open RO missing -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
    });
    t("B readonly", () -> {
      DatabaseFactory f = new DatabaseFactory(base + "-B");
      Database d = f.open(com.arcadedb.engine.ComponentFile.MODE.READ_ONLY);
      try { d.transaction(() -> d.getSchema().createDocumentType("X")); System.out.println("B RO schema change succeeded"); } catch (Throwable e) { System.out.println("B RO schema change -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
      try { d.getSchema().createDocumentType("X2"); System.out.println("B RO schema change (no tx) succeeded"); } catch (Throwable e) { System.out.println("B RO schema change (no tx) -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
      d.close();
    });
    // C. query() with non-idempotent statements
    del(new File(base + "-C"));
    t("C query", () -> {
      Database d = new DatabaseFactory(base + "-C").create();
      d.getSchema().createDocumentType("T");
      for (String[] c : new String[][] { {"sql", "INSERT INTO T SET a = 1"}, {"sql", "CREATE DOCUMENT TYPE T2"}, {"sql", "DELETE FROM T"}, {"sql", "UPDATE T SET a = 2"}, {"sql", "TRUNCATE TYPE T"}, {"opencypher", "CREATE (:L {a: 1})"}, {"sql", "SELECT FROM T"}, {"sql", "TRAVERSE out() FROM T"}, {"sql", "EXPLAIN SELECT FROM T"}, {"sql", "MATCH {type: T, as: t} RETURN t"} }) {
        try (var rs = d.query(c[0], c[1])) { int n = 0; while (rs.hasNext()) { rs.next(); n++; } System.out.println("C query[" + c[0] + "] " + c[1] + " -> ok rows=" + n); }
        catch (Throwable e) { System.out.println("C query[" + c[0] + "] " + c[1] + " -> EXC " + e.getClass().getName() + ": " + e.getMessage()); }
      }
      d.close();
    });
    System.exit(0);
  }
}
