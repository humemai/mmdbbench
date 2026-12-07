import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class OrderByAggregate {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE G");
    db.command("sql", "CREATE PROPERTY G.k INTEGER");
    db.command("sql", "CREATE PROPERTY G.v INTEGER");
    db.transaction(() -> {
      int[][] rows = { { 1, 10 }, { 1, 200 }, { 2, 100 }, { 3, 50 }, { 3, 20 }, { 3, 20 } };
      for (int[] r : rows)
        db.newVertex("G").set("k", r[0], "v", r[1]).save();
    });

    run(db, "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY s DESC", "s");
    run(db, "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) DESC", "s");
    run(db, "SELECT k, max(v) AS m FROM G GROUP BY k ORDER BY max(v) DESC", "m");
    run(db, "SELECT k, avg(v) AS a FROM G GROUP BY k ORDER BY avg(v) DESC", "a");
    run(db, "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC", "c");
    run(db, "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC LIMIT 1", "c");
    run(db, "opencypher", "MATCH (n:G) RETURN n.k AS k, sum(n.v) AS s ORDER BY sum(n.v) DESC", "s");
    run(db, "opencypher", "MATCH (n:G) RETURN n.k AS k, count(*) AS c ORDER BY count(*) DESC", "c");
    db.close();
  }

  static void run(Database db, String sql, String col) {
    run(db, "sql", sql, col);
  }

  static void run(Database db, String language, String sql, String col) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(language, sql)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        rows.add("k=" + r.getProperty("k") + " " + col + "=" + r.getProperty(col));
      }
    }
    System.out.println(sql);
    System.out.println("  -> " + rows);
  }
}
