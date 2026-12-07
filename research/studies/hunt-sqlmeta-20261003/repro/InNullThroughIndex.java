import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class InNullThroughIndex {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      // I: index with NULL_STRATEGY INDEX, C: composite index with the default NULL_STRATEGY SKIP, S: no index, Src: the subquery source
      for (String t : new String[] { "I", "C", "S", "Src" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".x INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".z INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (x) NOTUNIQUE NULL_STRATEGY INDEX");
      db.command("sql", "CREATE INDEX ON C (x, z) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "C", "S" }) {
          db.newDocument(t).set("id", 1, "x", 1, "z", 5).save();
          db.newDocument(t).set("id", 2, "x", 2, "z", 5).save();
          db.newDocument(t).set("id", 3, "x", null, "z", 5).save();
        }
        db.newDocument("Src").set("id", 1, "x", 1).save();
        db.newDocument("Src").set("id", 2, "x", null).save();
      });
      System.out.println("every type holds (id, x, z) = (1, 1, 5), (2, 2, 5), (3, null, 5); Src holds x = 1 and x = null");
      final Object[][] queries = { //
          { "x IN [1, null]" }, { "x IN ?", Arrays.asList(1, null) }, { "x IN (SELECT x FROM Src)" }, //
          { "(x IN ?) IS NULL", Arrays.asList(1, null) }, { "NOT (x IN ?)", Arrays.asList(1, null) }, { "x IN [1, 2]" } };
      for (Object[] q : queries) {
        final Object[] params = Arrays.copyOfRange(q, 1, q.length);
        final StringBuilder sb = new StringBuilder();
        for (String t : new String[] { "I", "C", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + q[0], params)) {
            final List<Object> ids = new ArrayList<>();
            rs.forEachRemaining(r -> ids.add(r.getProperty("id")));
            sb.append(String.format("%s %-9s ", t, ids));
          }
        System.out.printf("  WHERE %-26s %s%n", q[0] + (params.length > 0 ? "  ? = " + params[0] : ""), sb);
      }
      System.out.println("first line of the plan on I:");
      for (Object[] q : new Object[][] { { "x IN [1, null]" }, { "x IN ?", Arrays.asList(1, null) } })
        try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM I WHERE " + q[0], Arrays.copyOfRange(q, 1, q.length))) {
          System.out.printf("  WHERE %-16s %s%n", q[0], rs.next().<String>getProperty("executionPlanAsString").split("\n")[0]);
        }
    }
  }
}
