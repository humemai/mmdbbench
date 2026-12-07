import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class CompositeOrderByNulls {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Plain", "Composite")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".a INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".b INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
    }
    db.command("sql", "CREATE INDEX ON Composite (a, b) NOTUNIQUE");
    db.transaction(() -> {
      for (String type : List.of("Plain", "Composite")) {
        db.newDocument(type).set("name", "r1", "a", 1, "b", 1).save();
        db.newDocument(type).set("name", "r2", "a", 2, "b", null).save();
        db.newDocument(type).set("name", "r3", "a", null, "b", 3).save();
        db.newDocument(type).set("name", "r4", "a", null, "b", null).save();
        db.newDocument(type).set("name", "r5", "b", 5).save(); // no a at all
      }
    });

    for (String type : List.of("Plain", "Composite")) {
      run(db, "SELECT name, a FROM " + type + " ORDER BY a");
      run(db, "SELECT name, a FROM " + type + " ORDER BY a DESC");
      run(db, "SELECT name FROM " + type + " ORDER BY a");
      run(db, "SELECT name FROM " + type + " ORDER BY a, b");
      run(db, "SELECT count(*) AS c FROM (SELECT name FROM " + type + " ORDER BY a)");
    }
    db.close();
  }

  static void run(Database db, String sql) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("sql", sql)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append((Object) r.getProperty(p)).append(" ");
        rows.add(sb.toString().trim());
      }
      System.out.println(sql + " -> " + rows.size() + " " + rows);
    } catch (Exception e) {
      System.out.println(sql + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
