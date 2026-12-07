import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class StringMinMax {
  public static void main(String[] args) {
    DatabaseFactory factory = new DatabaseFactory(args[0]);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();
    db.command("sql", "CREATE VERTEX TYPE S");
    db.command("sql", "CREATE PROPERTY S.s STRING");
    db.transaction(() -> {
      db.newVertex("S").set("s", "\uFF5A").save();       // U+FF5A FULLWIDTH LATIN SMALL LETTER Z
      db.newVertex("S").set("s", "\uD83D\uDE00").save(); // U+1F600 GRINNING FACE
    });

    System.out.println("no index:");
    run(db, "sql", "SELECT max(s) AS mx FROM S");
    run(db, "sql", "SELECT min(s) AS mn FROM S");
    run(db, "sql", "SELECT min(s) AS mn, max(s) AS mx FROM S");
    run(db, "sql", "SELECT s AS mx FROM S ORDER BY s DESC LIMIT 1");
    run(db, "sql", "SELECT s AS mn FROM S ORDER BY s ASC LIMIT 1");
    run(db, "sql", "SELECT count(*) AS c FROM S WHERE s > '\uFF5A'");
    run(db, "opencypher", "MATCH (n:S) RETURN min(n.s) AS mn, max(n.s) AS mx");

    db.command("sql", "CREATE INDEX ON S (s) NOTUNIQUE");
    System.out.println("with an index on S.s:");
    run(db, "sql", "SELECT max(s) AS mx FROM S");
    run(db, "sql", "SELECT min(s) AS mn FROM S");
    run(db, "sql", "SELECT min(s) AS mn, max(s) AS mx FROM S");
    db.close();
  }

  static void run(Database db, String language, String query) {
    List<String> rows = new ArrayList<>();
    try (ResultSet rs = db.query(language, query)) {
      while (rs.hasNext()) {
        Result r = rs.next();
        StringBuilder sb = new StringBuilder();
        for (String p : r.getPropertyNames())
          sb.append(p).append("=").append(show(r.getProperty(p))).append(" ");
        rows.add(sb.toString().trim());
      }
    }
    System.out.println("  " + language + ": " + query.replace("\uFF5A", "\\uFF5A") + "\n    -> " + rows);
  }

  static String show(Object v) {
    if (!(v instanceof String s))
      return String.valueOf(v);
    StringBuilder sb = new StringBuilder();
    s.codePoints().forEach(cp -> sb.append(String.format("U+%04X", cp)));
    return sb.toString();
  }
}
