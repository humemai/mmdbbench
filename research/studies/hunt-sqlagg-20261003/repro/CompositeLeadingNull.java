import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class CompositeLeadingNull {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String type : List.of("Plain", "Composite")) {
      db.command("sql", "CREATE VERTEX TYPE " + type);
      db.command("sql", "CREATE PROPERTY " + type + ".a INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".b INTEGER");
      db.command("sql", "CREATE PROPERTY " + type + ".name STRING");
    }
    db.command("sql", "CREATE INDEX ON Composite (a, b) NOTUNIQUE"); // default NULL_STRATEGY SKIP
    db.transaction(() -> {
      for (String type : List.of("Plain", "Composite")) {
        db.newVertex(type).set("name", "r1", "a", 1, "b", 1).save();
        db.newVertex(type).set("name", "r2", "a", 2, "b", null).save();
        db.newVertex(type).set("name", "r3", "a", null, "b", 3).save();
        db.newVertex(type).set("name", "r4", "a", null, "b", null).save();
        db.newVertex(type).set("name", "r5", "b", 5).save(); // no a at all
      }
    });

    for (String type : List.of("Plain", "Composite")) {
      run(db, "sql", "SELECT name, a FROM " + type + " ORDER BY a");
      run(db, "sql", "SELECT name FROM " + type + " ORDER BY a, b");
      run(db, "sql", "SELECT a, count(*) AS n FROM " + type + " GROUP BY a ORDER BY a");
      run(db, "sql", "SELECT name FROM " + type + " WHERE a < 5");
      run(db, "sql", "SELECT count(*) AS n FROM " + type + " WHERE a <= 2");
      run(db, "opencypher", "MATCH (x:" + type + ") WHERE x.a < 5 RETURN x.name AS name");
    }
    db.close();
  }

  static void run(Database db, String language, String query) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(language, query)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append((Object) r.getProperty(p)).append(" ");
        rows.add(sb.toString().trim());
      }
      System.out.println(query + " -> " + rows.size() + " " + rows);
    } catch (Exception e) {
      System.out.println(query + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
