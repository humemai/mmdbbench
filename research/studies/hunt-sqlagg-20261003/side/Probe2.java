import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class Probe2 {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE G");
    db.command("sql", "CREATE PROPERTY G.k INTEGER");
    db.command("sql", "CREATE PROPERTY G.v INTEGER");
    db.transaction(() -> {
      int[][] rows = { { 1, 10 }, { 1, 20 }, { 2, 100 }, { 3, 5 }, { 3, 6 }, { 3, 7 }, { 4, 50 } };
      for (int[] r : rows)
        db.newVertex("G").set("k", r[0], "v", r[1]).save();
    });
    for (String t : new String[] {
        "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) DESC LIMIT 2",
        "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) DESC SKIP 1 LIMIT 2",
        "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC",
        "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC LIMIT 2",
        "SELECT k, count(*) FROM G GROUP BY k ORDER BY count(*) DESC",
        "SELECT k, count(v) AS c FROM G GROUP BY k ORDER BY count(v) DESC",
        "SELECT k, count(*) AS c, sum(v) AS s FROM G GROUP BY k ORDER BY count(*) DESC",
        "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) ASC",
        "SELECT k, avg(v) AS a FROM G GROUP BY k ORDER BY avg(v) DESC",
        "SELECT k, min(v) AS a FROM G GROUP BY k ORDER BY min(v) DESC",
        "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) * -1",
        "SELECT k FROM G GROUP BY k ORDER BY count(*) DESC",
        "SELECT k FROM G GROUP BY k ORDER BY sum(v) DESC",
        "SELECT count(*) AS c FROM G ORDER BY count(*)",
    })
      q(db, "sql", t);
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
