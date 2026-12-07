import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

/** Extras for #9029 (PR #9129 claims): a later constant partner still closes the range (u > 9 AND u <= id AND u < 45), constants and
 *  parameters still close it, the EXPLAIN plan keeps the record-dependent condition as a filter, and openCypher agrees.
 *  Same data as the filed repro. Usage: java Extra9029 DB_DIR */
public class Extra9029 {
  static Database db;

  static List<Object> sql(String t, String where, Object... p) {
    final List<Object> l = new ArrayList<>();
    final String q = "SELECT id FROM " + t + " WHERE " + where + " ORDER BY id";
    try (ResultSet rs = p.length == 1 && p[0] instanceof Map<?, ?> m ? db.query("sql", q, (Map<String, Object>) m) : db.query("sql", q, p)) {
      rs.forEachRemaining(r -> l.add(r.getProperty("id")));
    }
    return l;
  }

  static List<Object> cypher(String t, String where) {
    final List<Object> l = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "MATCH (n:" + t + ") WHERE " + where + " RETURN n.id AS id ORDER BY id")) {
      rs.forEachRemaining(r -> l.add(r.getProperty("id")));
    }
    return l;
  }

  static String plan(String where) {
    try (ResultSet rs = db.query("sql", "EXPLAIN SELECT id FROM I WHERE " + where)) {
      return rs.next().<String>getProperty("executionPlanAsString");
    }
  }

  static void line(String label, List<Object> idx, List<Object> scan) {
    System.out.printf("  %-40s index %-12s scan %-12s %s%n", label, idx, scan, idx.equals(scan) ? "same" : "DIFFERENT");
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database d = new DatabaseFactory(args[0]).create()) {
      db = d;
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".u INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".w INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (u) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" }) {
          db.newVertex(t).set("id", 32, "u", 26, "w", 1).save();
          db.newVertex(t).set("id", 3, "u", 5, "w", 2).save();
          db.newVertex(t).set("id", 40, "u", 50, "w", 3).save();
        }
      });
      System.out.println("SQL, rows (id) on I (index on u) and S (no index); rows (id, u, w): (32, 26, 1) (3, 5, 2) (40, 50, 3)");
      for (String w : new String[] { "u > 9 AND u <= id AND u < 45", "u > 9 AND u < 45", "u >= 5 AND u <= 26", "u > id AND u > 4 AND u < 60",
          "u < 60 AND u > id", "u > 9 AND u <= w * 100" })
        line(w, sql("I", w), sql("S", w));
      line("u > ? AND u <= ? (9, 30)", sql("I", "u > ? AND u <= ?", 9, 30), sql("S", "u > ? AND u <= ?", 9, 30));
      line("u > :a AND u <= :b (9, 30)", sql("I", "u > :a AND u <= :b", Map.of("a", 9, "b", 30)), sql("S", "u > :a AND u <= :b", Map.of("a", 9, "b", 30)));
      for (String w : new String[] { "u > 9 AND u <= id", "u > 9 AND u <= id AND u < 45", "u > 9 AND u < 45" }) {
        final String p = plan(w);
        final String fetch = p.lines().filter(s -> !s.isBlank()).dropWhile(s -> !s.contains("FETCH FROM INDEX")).skip(1).findFirst().orElse("").trim();
        System.out.println("  EXPLAIN " + w + ": FETCH FROM INDEX range [" + (p.contains("FETCH FROM INDEX") ? fetch : "no index") + "], FILTER ITEMS WHERE "
            + p.contains("FILTER ITEMS WHERE"));
      }
      System.out.println("openCypher");
      for (String w : new String[] { "n.u > 9 AND n.u <= n.id", "n.u < 60 AND n.u > n.id", "n.u > 9 AND n.u <= n.w * 100" })
        line(w, cypher("I", w), cypher("S", w));
    }
  }
}
