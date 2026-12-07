import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class Probe3 {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE G");
    db.command("sql", "CREATE PROPERTY G.k INTEGER");
    db.command("sql", "CREATE PROPERTY G.v INTEGER");
    db.transaction(() -> {
      int[][] rows = { { 1, 1 }, { 1, 100 }, { 2, 50 }, { 3, 60 }, { 3, 1 }, { 3, 1 } };
      for (int[] r : rows)
        db.newVertex("G").set("k", r[0], "v", r[1]).save();
    });
    for (String t : new String[] {
        "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY s DESC",
        "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) DESC",
        "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY c DESC",
        "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC",
        "SELECT k, max(v) AS m FROM G GROUP BY k ORDER BY max(v) DESC",
        "SELECT k, avg(v) AS a FROM G GROUP BY k ORDER BY avg(v) DESC",
    })
      q(db, "sql", t);
    q(db, "opencypher", "MATCH (n:G) RETURN n.k AS k, sum(n.v) AS s ORDER BY sum(n.v) DESC");
    q(db, "opencypher", "MATCH (n:G) RETURN n.k AS k, count(*) AS c ORDER BY count(*) DESC");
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
