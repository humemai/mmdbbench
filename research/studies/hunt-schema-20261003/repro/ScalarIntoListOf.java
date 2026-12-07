import com.arcadedb.database.*;

import java.util.*;

public class ScalarIntoListOf {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE T");
      db.command("sql", "CREATE PROPERTY T.anything LIST");
      db.command("sql", "CREATE PROPERTY T.longs LIST OF LONG");
      db.command("sql", "CREATE PROPERTY T.doubles LIST OF DOUBLE");
      for (String sql : new String[] { "INSERT INTO T SET anything = 5", "INSERT INTO T SET longs = [5]", "INSERT INTO T SET longs = 5",
          "INSERT INTO T SET doubles = [5]", "INSERT INTO T SET doubles = 5", "INSERT INTO T SET doubles = 5.0" }) {
        final String prop = sql.substring(sql.indexOf("SET ") + 4, sql.indexOf(" =", sql.indexOf("SET ")));
        try {
          final Object[] v = new Object[1];
          db.transaction(() -> v[0] = db.command("sql", sql).next().getElement().get().get(prop));
          final StringBuilder sb = new StringBuilder("[");
          for (Object e : (List<?>) v[0])
            sb.append(e.getClass().getSimpleName()).append(' ').append(e);
          System.out.println(sql + " -> stored " + sb.append("]"));
        } catch (Exception e) {
          System.out.println(sql + " -> refused: " + e.getMessage());
        }
      }
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.ints LIST OF INTEGER");
      db.command("sql", "CREATE PROPERTY V.longs LIST OF LONG");
      db.transaction(() -> db.command("opencypher", "CREATE (:V {id: 0})").close());
      for (String cy : new String[] { "CREATE (:V {id: 1, ints: 5})", "MATCH (n:V {id: 0}) SET n.ints = 5", "CREATE (:V {id: 2, longs: 5})",
          "MATCH (n:V {id: 0}) SET n.longs = 5" }) {
        try {
          db.transaction(() -> db.command("opencypher", cy).close());
          System.out.println(cy + " -> accepted");
        } catch (Exception e) {
          Throwable r = e;
          while (r.getCause() != null && r.getCause() != r)
            r = r.getCause();
          System.out.println(cy + " -> refused: " + r.getMessage());
        }
      }
      db.query("sql", "SELECT id, ints, longs FROM V ORDER BY id").forEachRemaining(r -> {
        final StringBuilder sb = new StringBuilder("  V id " + r.getProperty("id") + ":");
        for (String p : new String[] { "ints", "longs" })
          if (r.getProperty(p) instanceof List<?> l)
            sb.append(' ').append(p).append(" = ").append(l).append(" (").append(l.get(0).getClass().getSimpleName()).append(')');
        System.out.println(sb);
      });
    }
  }
}
