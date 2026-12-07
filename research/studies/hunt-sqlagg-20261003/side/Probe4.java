import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class Probe4 {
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
    for (String t : new String[] {
        "SELECT sum(n) AS s, avg(n) AS a FROM L",
        "SELECT n + n + n AS s FROM L LIMIT 1",
        "SELECT sum(n, n, n) AS s FROM L LIMIT 1",
        "SELECT avg(n, n, n) AS s FROM L LIMIT 1",
        "SELECT n * 3 AS s FROM L LIMIT 1",
    })
      q(db, "sql", t);
    q(db, "opencypher", "MATCH (x:L) RETURN sum(x.n) AS s, avg(x.n) AS a");
    q(db, "opencypher", "MATCH (x:L) RETURN x.n + x.n + x.n AS s LIMIT 1");
    q(db, "opencypher", "MATCH (x:L) WITH collect(x.n) AS c RETURN reduce(acc = 0, v IN c | acc + v) AS s");
    db.close();
  }

  static void q(Database db, String lang, String text) {
    try (ResultSet rs = db.query(lang, text)) {
      List<String> out = new ArrayList<>();
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder("{");
        for (String p : r.getPropertyNames()) {
          Object v = r.getProperty(p);
          sb.append(p).append("=").append(v instanceof String s ? esc(s) : String.valueOf(v))
              .append(v == null ? "" : "(" + v.getClass().getSimpleName() + ")").append(" ");
        }
        out.add(sb.toString().trim() + "}");
      }
      System.out.println(lang + ": " + text + "\n   -> " + out);
    } catch (Exception e) {
      System.out.println(lang + ": " + text + "\n   -> " + e.getClass().getSimpleName() + ": " + e.getMessage());
    }
  }

  static String esc(String s) {
    StringBuilder sb = new StringBuilder("'");
    s.codePoints().forEach(cp -> {
      if (cp < 0x7f)
        sb.appendCodePoint(cp);
      else
        sb.append(String.format("U+%04X", cp));
    });
    return sb.append("'").toString();
  }
}
