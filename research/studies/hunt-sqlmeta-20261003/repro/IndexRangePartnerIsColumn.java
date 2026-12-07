import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

public class IndexRangePartnerIsColumn {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".u INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".w INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (u) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" }) {
          db.newDocument(t).set("id", 32, "u", 26, "w", 1).save();
          db.newDocument(t).set("id", 3, "u", 5, "w", 2).save();
          db.newDocument(t).set("id", 40, "u", 50, "w", 3).save();
        }
      });
      System.out.println("rows (id, u, w): (32, 26, 1) (3, 5, 2) (40, 50, 3); an index on I(u), none on S");
      for (String where : new String[] { "u > 9 AND u <= id", "u <= id AND u > 9", "u < 60 AND u > id", "u > 9 AND u <= w * 100" }) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + where + " ORDER BY id")) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-24s index %-10s scan %s%n", where, idx, scan);
      }
      try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM I WHERE u > 9 AND u <= id")) {
        System.out.println("plan of the first query on I:");
        for (String line : rs.next().<String>getProperty("executionPlanAsString").split("\n")) System.out.println("  " + line);
      }
    }
  }
}
