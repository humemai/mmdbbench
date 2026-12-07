import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

// Extra9032: cases next to #9032 that the filed repro does not print: a list holding only null, NOT IN, an equality with a
// null parameter (the PR says equality keeps its own handling), the composite index with the null in the second slot, IN
// with an equality on the other slot, a UNIQUE NULL_STRATEGY INDEX index, a descending order, and the literal [null].
public class Extra9032 {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "C", "U", "S" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".x INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".z INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");
      db.command("sql", "CREATE INDEX ON C (x, z) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON U (x) UNIQUE NULL_STRATEGY INDEX");
      db.transaction(() -> {
        for (String t : new String[] { "I", "C", "S" }) {
          db.newDocument(t).set("id", 1, "x", 1, "z", 5).save();
          db.newDocument(t).set("id", 2, "x", 2, "z", 5).save();
          db.newDocument(t).set("id", 3, "x", null, "z", 5).save();
          db.newDocument(t).set("id", 4, "x", 1, "z", null).save();
        }
        db.newDocument("U").set("id", 1, "x", 1, "z", 5).save();
        db.newDocument("U").set("id", 2, "x", 2, "z", 5).save();
        db.newDocument("U").set("id", 3, "x", null, "z", 5).save();
      });
      System.out.println("I, C, S hold (id, x, z) = (1, 1, 5), (2, 2, 5), (3, null, 5), (4, 1, null); U (UNIQUE) holds ids 1 to 3");
      final List<Object> oneNull = Arrays.asList(1, null);
      final Object[][] queries = { //
          { "x IN ?", Collections.singletonList(null) }, { "x IN [null]" }, { "x NOT IN ?", oneNull }, { "x = ?", null },
          { "x IS NULL" }, { "x IN ? AND z = 5", oneNull }, { "x = 1 AND z IN ?", Arrays.asList(5, null) },
          { "x = 1 AND z IN [5, null]" }, { "x IN ? ORDER BY x DESC", oneNull }, { "x IN ? AND z > 3", oneNull } };
      for (Object[] q : queries) {
        final Object[] params = Arrays.copyOfRange(q, 1, q.length);
        final StringBuilder sb = new StringBuilder();
        for (String t : new String[] { "I", "C", "U", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + q[0], params)) {
            final List<Object> ids = new ArrayList<>();
            rs.forEachRemaining(r -> ids.add(r.getProperty("id")));
            if (!((String) q[0]).contains("ORDER BY"))
              ids.sort(Comparator.comparing(o -> (Integer) o));
            sb.append(String.format("%s %-12s ", t, ids));
          } catch (Exception e) {
            sb.append(String.format("%s %-12s ", t, e.getClass().getSimpleName()));
          }
        System.out.printf("  WHERE %-36s %s%n", q[0] + (params.length > 0 ? "  ? = " + params[0] : ""), sb);
      }
      System.out.println("first line of the plan:");
      for (Object[] q : new Object[][] { { "I", "x IN ?", Collections.singletonList(null) }, { "I", "x = ?", null },
          { "C", "x = 1 AND z IN ?", Arrays.asList(5, null) } })
        try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM " + q[0] + " WHERE " + q[1], Arrays.copyOfRange(q, 2, q.length))) {
          System.out.printf("  %s WHERE %-20s %s%n", q[0], q[1], rs.next().<String>getProperty("executionPlanAsString").split("\n")[0]);
        }
    }
  }
}
