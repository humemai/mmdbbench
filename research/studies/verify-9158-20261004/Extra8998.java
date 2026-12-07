import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

// Extras for #8998 beyond the four filed queries: char_length (named in the closing comment), character_length,
// substring with a length, several supplementary characters, lengths past the end, reverse and split, and BMP text
// that must not change. Same printing as StringCodePoints.java (strings as code points), errors printed.
public class Extra8998 {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    String g = new String(Character.toChars(0x1F600));
    // s = U+1F600 'a';  t = U+1F600 U+1F600 'b' U+1F600 'c';  u = 'h' 'e' U+00E9 'l' 'o' (BMP only)
    String s = g + "a", t = g + g + "b" + g + "c", u = "heélo";
    db.transaction(() -> db.command("opencypher", "CREATE (:N {s: $s, t: $t, u: $u})", "s", s, "t", t, "u", u));

    String[] queries = {
        "MATCH (n:N) RETURN char_length(n.s) AS a, character_length(n.s) AS b, size(n.t) AS c, char_length(n.t) AS d",
        "MATCH (n:N) RETURN substring(n.s, 0, 1) AS a, substring(n.s, 1, 1) AS b, substring(n.s, 2) AS c, substring(n.s, 0, 10) AS d",
        "MATCH (n:N) RETURN substring(n.t, 1, 3) AS a, substring(n.t, 3) AS b, left(n.t, 3) AS c, right(n.t, 3) AS d",
        "MATCH (n:N) RETURN left(n.s, 5) AS a, right(n.s, 5) AS b, left(n.s, 0) AS c, right(n.s, 1) AS d",
        "MATCH (n:N) RETURN reverse(n.s) AS a, split(n.t, 'b') AS b",
        "MATCH (n:N) RETURN size(n.u) AS a, left(n.u, 3) AS b, right(n.u, 2) AS c, substring(n.u, 1, 3) AS d",
        "RETURN size([1, 2, 3]) AS a, size('') AS b, left('', 2) AS c, substring('abc', 5) AS d" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  static String fmt(Object v) {
    if (v instanceof String str) {
      StringBuilder sb = new StringBuilder("[");
      str.codePoints().forEach(cp -> sb.append(String.format(" U+%04X", cp)));
      return sb.append(" ]").toString();
    }
    if (v instanceof List<?> l) {
      List<String> parts = new ArrayList<>();
      for (Object x : l)
        parts.add(fmt(x));
      return parts.toString();
    }
    return String.valueOf(v);
  }

  static String rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> {
        StringBuilder sb = new StringBuilder();
        for (String k : r.getPropertyNames())
          sb.append(k).append('=').append(fmt(r.getProperty(k))).append(' ');
        out.add(sb.toString().trim());
      });
    } catch (Exception e) {
      return e.getClass().getSimpleName() + ": " + e.getMessage();
    }
    return out.toString();
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
