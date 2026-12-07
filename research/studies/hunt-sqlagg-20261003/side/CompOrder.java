import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class CompOrder {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    for (String t : List.of("Plain", "Comp")) {
      db.command("sql", "CREATE DOCUMENT TYPE " + t);
      db.command("sql", "CREATE PROPERTY " + t + ".a INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".b INTEGER");
      db.command("sql", "CREATE PROPERTY " + t + ".name STRING");
    }
    db.command("sql", "CREATE INDEX ON Comp (a, b) NOTUNIQUE");
    db.transaction(() -> {
      for (String t : List.of("Plain", "Comp")) {
        db.newDocument(t).set("name", "r1", "a", 1, "b", 1).save();
        db.newDocument(t).set("name", "r2", "a", 2, "b", null).save();
        db.newDocument(t).set("name", "r3", "a", null, "b", 3).save();
        db.newDocument(t).set("name", "r4", "a", null, "b", null).save();
        db.newDocument(t).set("name", "r5", "b", 5).save();
      }
    });
    for (String t : List.of("Plain", "Comp"))
      for (String q : new String[] {
          "SELECT name, a FROM " + t + " ORDER BY a",
          "SELECT name, a FROM " + t + " ORDER BY a DESC",
          "SELECT name FROM " + t + " ORDER BY a LIMIT 10",
          "SELECT count(*) AS c FROM (SELECT name FROM " + t + " ORDER BY a)",
          "SELECT name FROM " + t + " ORDER BY a, b",
      })
        run(db, q);
    db.close();
  }

  static void run(Database db, String q) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query("sql", q)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append((Object) r.getProperty(p)).append(" ");
        rows.add(sb.toString().trim());
      }
      System.out.println(q + " -> " + rows);
    } catch (Exception e) {
      System.out.println(q + " -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
