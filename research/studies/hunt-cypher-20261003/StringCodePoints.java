import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.query.sql.executor.ResultSet;

import java.util.ArrayList;
import java.util.List;

public class StringCodePoints {
  public static void main(String[] args) {
    Database db = fresh(args[0]);
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    // U+1F600 (one character, two UTF-16 code units) followed by 'a'
    String s = new String(Character.toChars(0x1F600)) + "a";
    db.transaction(() -> db.command("opencypher", "CREATE (:N {s: $s})", "s", s));

    String[] queries = {
        "MATCH (n:N) RETURN size(n.s) AS size",
        "MATCH (n:N) RETURN left(n.s, 1) AS left1",
        "MATCH (n:N) RETURN substring(n.s, 1) AS from1",
        "MATCH (n:N) RETURN right(n.s, 2) AS right2" };
    for (String q : queries)
      System.out.println(q + "  ->  " + rows(db, q));
    db.close();
  }

  // values printed as their code points, so a lone surrogate is visible
  static List<String> rows(Database db, String q) {
    List<String> out = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", q)) {
      rs.stream().forEach(r -> {
        StringBuilder sb = new StringBuilder();
        for (String k : r.getPropertyNames()) {
          Object v = r.getProperty(k);
          sb.append(k).append('=');
          if (v instanceof String str) {
            sb.append('[');
            str.codePoints().forEach(cp -> sb.append(String.format(" U+%04X", cp)));
            sb.append(" ]");
          } else
            sb.append(v);
          sb.append(' ');
        }
        out.add(sb.toString().trim());
      });
    }
    return out;
  }

  static Database fresh(String path) {
    DatabaseFactory factory = new DatabaseFactory(path);
    if (factory.exists())
      factory.open().drop();
    return factory.create();
  }
}
