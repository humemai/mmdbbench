import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class Probe5 {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    db.command("sql", "CREATE PROPERTY T.i INTEGER");
    db.command("sql", "CREATE PROPERTY T.s STRING");
    db.command("sql", "CREATE VERTEX TYPE U");
    db.command("sql", "CREATE PROPERTY U.i INTEGER");
    db.command("sql", "CREATE PROPERTY U.s STRING");
    db.command("sql", "CREATE INDEX ON U (i) NOTUNIQUE");
    db.command("sql", "CREATE INDEX ON U (s) NOTUNIQUE");
    db.transaction(() -> {
      for (String t : List.of("T", "U")) {
        db.newVertex(t).set("i", 10, "s", "abc").save();
        db.newVertex(t).set("i", 20, "s", "z").save();
        db.newVertex(t).set("s", "hello").save();
      }
    });
    for (String t : List.of("T", "U"))
      for (String q : new String[] {
          "SELECT count(*) AS c FROM " + t,
          "SELECT count(*) + 1 AS c FROM " + t,
          "SELECT count(*) * 10 AS c FROM " + t,
          "SELECT count(*) + 1 AS c FROM " + t + " WHERE i > 0",
          "SELECT count(*) AS c, count(*) + 1 AS d FROM " + t,
          "SELECT max(i) AS m FROM " + t,
          "SELECT max(i) + 1 AS m FROM " + t,
          "SELECT max(i) * 10 AS m FROM " + t,
          "SELECT min(i) - 1 AS m FROM " + t,
          "SELECT max(s.length()) AS m FROM " + t,
          "SELECT max(s.toUpperCase()) AS m FROM " + t,
          "SELECT min(s.length()) AS m FROM " + t,
          "SELECT max(-i) AS m FROM " + t,
          "SELECT i * 2 + 1 AS v FROM " + t,
          "SELECT sum(i * 2 + 1) AS v FROM " + t,
          "SELECT sum(i + 1) AS v FROM " + t,
      })
        run(db, q);
    run(db, "SELECT null + 1 AS a, null * 2 AS b, (null * 2) + 1 AS c, 1 + null AS d, null - 1 AS e FROM T LIMIT 1");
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
      System.out.println(q + "  -> " + rows);
    } catch (Exception e) {
      System.out.println(q + "  -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
