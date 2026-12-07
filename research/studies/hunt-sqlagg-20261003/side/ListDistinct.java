import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class ListDistinct {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE T");
    List<Object> values = List.of(List.of(1), List.of(1L), List.of(1.0d), List.of(new BigDecimal("1.00")), List.of(1, 2), List.of(1L, 2L),
        Map.of("a", 1), Map.of("a", 1L), 1, 1L, 1.0d);
    db.transaction(() -> {
      for (Object v : values)
        db.newVertex("T").set("x", v).save();
    });
    for (String q : new String[] {
        "SELECT count(DISTINCT x) AS c FROM T",
        "SELECT count(*) AS c FROM (SELECT DISTINCT x FROM T)",
        "SELECT count(*) AS c FROM (SELECT x, count(*) AS n FROM T GROUP BY x)",
        "SELECT x, count(*) AS n FROM T GROUP BY x",
        "SELECT DISTINCT x FROM T",
    })
      run(db, "sql", q);
    run(db, "opencypher", "MATCH (n:T) RETURN count(DISTINCT n.x) AS c");
    run(db, "opencypher", "MATCH (n:T) RETURN n.x AS x, count(*) AS n");
    db.close();
  }

  static void run(Database db, String lang, String q) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(lang, q)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append(show(r.getProperty(p))).append(" ");
        rows.add(sb.toString().trim());
      }
      System.out.println(lang + ": " + q + "\n  -> " + rows.size() + " " + rows);
    } catch (Exception e) {
      System.out.println(lang + ": " + q + "\n  -> " + e);
    }
  }

  static String show(Object v) {
    if (v instanceof Collection<?> c) {
      List<String> l = new ArrayList<>();
      for (Object o : c)
        l.add(show(o));
      return l.toString();
    }
    if (v instanceof Map<?, ?> m) {
      Map<Object, String> out = new LinkedHashMap<>();
      m.forEach((k, x) -> out.put(k, show(x)));
      return out.toString();
    }
    return v == null ? "null" : v + ":" + v.getClass().getSimpleName();
  }
}
