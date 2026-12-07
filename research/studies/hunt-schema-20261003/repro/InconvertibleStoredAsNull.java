import com.arcadedb.database.*;

import java.time.*;
import java.util.*;

public class InconvertibleStoredAsNull {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE VERTEX TYPE T");
      for (String t : new String[] { "BYTE", "SHORT", "INTEGER", "LONG", "FLOAT", "DOUBLE" })
        db.command("sql", "CREATE PROPERTY T." + t.toLowerCase() + " " + t);
      final Object[] values = { true, new ArrayList<>(List.of(1, 2)), new HashMap<>(Map.of("a", 1)), LocalDate.of(2026, 10, 3), "abc" };
      System.out.println("Java API, set(property, value).save():");
      for (String p : new String[] { "byte", "short", "integer", "long", "float", "double" }) {
        final StringBuilder sb = new StringBuilder(String.format("  %-8s", p));
        for (Object v : values) {
          String r;
          try {
            final RID[] rid = new RID[1];
            db.transaction(() -> rid[0] = db.newVertex("T").set(p, v).save().getIdentity());
            final Document d = db.lookupByRID(rid[0], true).asDocument();
            r = "stored " + d.get(p) + (d.has(p) ? "" : " (absent)");
          } catch (Exception e) {
            r = "refused";
          }
          sb.append(String.format("  %s -> %-12s", v instanceof String ? "\"" + v + "\"" : v, r));
        }
        System.out.println(sb);
      }
      System.out.println("SQL and openCypher:");
      for (String[] q : new String[][] { { "sql", "INSERT INTO T SET id = 1, integer = true" },
          { "sql", "INSERT INTO T SET id = 2, integer = [1, 2]" }, { "sql", "INSERT INTO T SET id = 3, integer = 'abc'" },
          { "opencypher", "CREATE (:T {id: 4, integer: true})" }, { "opencypher", "CREATE (:T {id: 5, integer: [1, 2]})" } }) {
        String r;
        try {
          db.transaction(() -> db.command(q[0], q[1]).close());
          r = "accepted";
        } catch (Exception e) {
          r = "refused (" + e.getClass().getSimpleName() + ")";
        }
        System.out.println("  " + q[1] + " -> " + r);
      }
      db.query("sql", "SELECT id, integer FROM T WHERE id IS NOT NULL ORDER BY id")
          .forEachRemaining(r -> System.out.println("  id " + r.getProperty("id") + ": integer = " + r.getProperty("integer")));
      System.out.println("  SELECT count(*) FROM T WHERE id IS NOT NULL AND integer IS NULL -> "
          + db.query("sql", "SELECT count(*) AS c FROM T WHERE id IS NOT NULL AND integer IS NULL").next().getProperty("c"));
    }
  }
}
