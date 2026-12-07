import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class CompRange {
  public static void main(String[] args) {
    int n = Integer.parseInt(args.length > 1 ? args[1] : "5");
    int buckets = Integer.parseInt(args.length > 2 ? args[2] : "1");
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Plain", "Composite")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + type + " BUCKETS " + buckets);
      db.command("sql", "CREATE PROPERTY " + type + ".a INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".b INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
    }
    db.command("sql", "CREATE INDEX ON Composite (a, b) NOTUNIQUE");
    db.transaction(() -> {
      for (String type : List.of("Plain", "Composite"))
        for (int i = 0; i < n; i++) {
          db.newDocument(type).set("name", "r1", "a", 1, "b", 1).save();
          db.newDocument(type).set("name", "r2", "a", 2, "b", null).save();
          db.newDocument(type).set("name", "r3", "a", null, "b", 3).save();
          db.newDocument(type).set("name", "r4", "a", null, "b", null).save();
          db.newDocument(type).set("name", "r5", "b", 5).save();
        }
    });
    for (String mode : List.of("parallel", "sequential", "transaction")) {
      db.getConfiguration().setValue(GlobalConfiguration.QUERY_PARALLEL_SCAN, !mode.equals("sequential"));
      ((DatabaseInternal) db).getExecutionPlanCache().invalidate();
      if (mode.equals("transaction"))
        db.begin();
      for (String type : List.of("Plain", "Composite"))
        for (String w : new String[] { "a < 5", "a <= 2", "a < 2", "a > 0", "a BETWEEN 0 AND 5", "a < 5 AND b > 0" })
          run(db, mode, "SELECT count(*) AS c FROM " + type + " WHERE " + w);
      for (String type : List.of("Plain", "Composite"))
        run(db, mode, "SELECT name FROM " + type + " WHERE a < 5");
      if (mode.equals("transaction"))
        db.rollback();
    }
    db.close();
  }

  static void run(Database db, String mode, String sql) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add(String.valueOf(r.hasProperty("c") ? r.<Object>getProperty("c") : r.<Object>getProperty("name")));
      }
      System.out.println(mode + ": " + sql + " -> " + (rows.size() > 12 ? rows.size() + " rows" : rows));
    } catch (Exception e) {
      System.out.println(mode + ": " + sql + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
