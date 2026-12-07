import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class HardwiredAggregates {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Plain", "Indexed")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".i INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".s STRING");
    }
    db.command("sql", "CREATE INDEX ON Indexed (s) NOTUNIQUE");
    db.transaction(() -> {
      for (String type : List.of("Plain", "Indexed")) {
        db.newDocument(type).set("i", 10, "s", "abc").save();
        db.newDocument(type).set("i", 20, "s", "z").save();
        db.newDocument(type).set("s", "hello").save();
      }
    });

    run(db, "SELECT count(*) + 1 AS c FROM Plain");
    run(db, "SELECT count(*) * 10 AS c FROM Plain");
    run(db, "SELECT count(*) AS n, count(*) + 1 AS c FROM Plain");
    run(db, "SELECT count(*) + 1 AS c FROM Plain WHERE i > 0 OR i IS NULL");

    for (String type : List.of("Plain", "Indexed")) {
      run(db, "SELECT max(s.length()) AS m FROM " + type);
      run(db, "SELECT min(s.length()) AS m FROM " + type);
      run(db, "SELECT max(s.toUpperCase()) AS m FROM " + type);
    }
    run(db, "SELECT max(s.length()) AS m, count(*) AS n FROM Indexed");
    db.close();
  }

  static void run(Database db, String sql) {
    try (ResultSet rs = db.query("sql", sql)) {
      List<String> rows = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append((Object) r.getProperty(p)).append(" ");
        rows.add(sb.toString().trim());
      }
      System.out.println(sql + " -> " + rows);
    } catch (Exception e) {
      System.out.println(sql + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
