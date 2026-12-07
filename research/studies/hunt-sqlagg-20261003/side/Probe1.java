import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.math.BigDecimal;
import java.util.*;

public class Probe1 {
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
    q(db, "sql", "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY s DESC");
    q(db, "sql", "SELECT k, sum(v) AS s FROM G GROUP BY k ORDER BY sum(v) DESC");
    q(db, "sql", "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY count(*) DESC");
    q(db, "sql", "SELECT k, count(*) AS c FROM G GROUP BY k ORDER BY c DESC");
    q(db, "sql", "SELECT k, max(v) AS m FROM G GROUP BY k ORDER BY max(v) ASC");
    q(db, "sql", "SELECT k, sum(v) FROM G GROUP BY k ORDER BY sum(v) DESC");

    // LONG overflow
    db.command("sql", "CREATE VERTEX TYPE L");
    db.command("sql", "CREATE PROPERTY L.n LONG");
    db.transaction(() -> {
      for (int i = 0; i < 3; i++)
        db.newVertex("L").set("n", 4_000_000_000_000_000_000L).save();
    });
    q(db, "sql", "SELECT sum(n) AS s, avg(n) AS a, count(n) AS c FROM L");
    q(db, "opencypher", "MATCH (x:L) RETURN sum(x.n) AS s, avg(x.n) AS a, count(x.n) AS c");
    q(db, "sql", "SELECT n + n AS s FROM L LIMIT 1");
    q(db, "opencypher", "MATCH (x:L) RETURN x.n + x.n AS s LIMIT 1");

    // strings
    db.command("sql", "CREATE VERTEX TYPE S");
    db.command("sql", "CREATE PROPERTY S.s STRING");
    db.transaction(() -> {
      db.newVertex("S").set("s", "ｚ").save(); // FULLWIDTH z
      db.newVertex("S").set("s", "😀").save(); // emoji U+1F600
      db.newVertex("S").set("s", "a").save();
    });
    q(db, "sql", "SELECT max(s) AS mx, min(s) AS mn FROM S");
    q(db, "sql", "SELECT max(s) AS mx FROM S");
    q(db, "sql", "SELECT s FROM S ORDER BY s DESC LIMIT 1");
    q(db, "opencypher", "MATCH (x:S) RETURN max(x.s) AS mx, min(x.s) AS mn");
    q(db, "opencypher", "MATCH (x:S) RETURN x.s AS s ORDER BY s DESC LIMIT 1");
    db.command("sql", "CREATE INDEX ON S (s) NOTUNIQUE");
    q(db, "sql", "SELECT max(s) AS mx FROM S");
    q(db, "sql", "SELECT min(s) AS mn FROM S");
    q(db, "sql", "SELECT max(s) AS mx, min(s) AS mn FROM S");

    // mixed Long/Double max
    db.command("sql", "CREATE VERTEX TYPE X");
    db.transaction(() -> {
      db.newVertex("X").set("v", 0.5d).save();
      db.newVertex("X").set("v", 9007199254740993L).save();
      db.newVertex("X").set("v", 9007199254740992L).save();
    });
    q(db, "sql", "SELECT max(v) AS mx, min(v) AS mn, sum(v) AS s FROM X");
    q(db, "opencypher", "MATCH (x:X) RETURN max(x.v) AS mx, min(x.v) AS mn, sum(x.v) AS s");
    q(db, "sql", "SELECT v FROM X ORDER BY v DESC LIMIT 1");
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
