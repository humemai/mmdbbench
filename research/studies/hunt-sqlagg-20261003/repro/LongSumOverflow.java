import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class LongSumOverflow {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE L");
    db.command("sql", "CREATE PROPERTY L.n LONG");
    db.transaction(() -> {
      for (int i = 0; i < 3; i++)
        db.newVertex("L").set("n", 4_000_000_000_000_000_000L).save();
    });

    run(db, "sql", "SELECT count(n) AS c, min(n) AS mn, max(n) AS mx FROM L");
    run(db, "sql", "SELECT sum(n) AS s, avg(n) AS a FROM L");
    run(db, "opencypher", "MATCH (x:L) RETURN sum(x.n) AS s, avg(x.n) AS a");
    run(db, "sql", "SELECT n + n + n AS s FROM L LIMIT 1");
    run(db, "opencypher", "MATCH (x:L) RETURN x.n + x.n + x.n AS s LIMIT 1");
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
      System.out.println(language + ": " + query + "\n  -> " + rows);
    } catch (Exception e) {
      System.out.println(language + ": " + query + "\n  -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }
}
