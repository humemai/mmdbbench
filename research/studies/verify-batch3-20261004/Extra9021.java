import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.util.*;

/** Extras for #9021 (PR #9126 claims): IN, BETWEEN (index and scan), two-sided and inverted ranges, a bound past the INTEGER range,
 *  the other operators, a SHORT key, a UNIQUE index, openCypher > and <=, and the fluent select(). Same data as the filed repro:
 *  i in 11..13 on an indexed type I and an unindexed type S. Usage: java Extra9021 DB_DIR */
public class Extra9021 {
  static Database db;

  static List<Object> sql(String t, String where, Object p) {
    final List<Object> l = new ArrayList<>();
    final String q = "SELECT i FROM " + t + " WHERE " + where + " ORDER BY i";
    try (ResultSet rs = p == null ? db.query("sql", q) : db.query("sql", q, p)) {
      rs.forEachRemaining(r -> l.add(r.getProperty("i")));
    }
    return l;
  }

  static List<Object> cypher(String t, String where) {
    final List<Object> l = new ArrayList<>();
    try (ResultSet rs = db.query("opencypher", "MATCH (n:" + t + ") WHERE " + where + " RETURN n.i AS i ORDER BY i")) {
      rs.forEachRemaining(r -> l.add(r.getProperty("i")));
    }
    return l;
  }

  static void line(String label, List<Object> idx, List<Object> scan) {
    System.out.printf("  %-44s index %-14s scan %-14s %s%n", label, idx, scan, idx.equals(scan) ? "same" : "DIFFERENT");
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database d = new DatabaseFactory(args[0]).create()) {
      db = d;
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".i INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
        db.command("sql", "CREATE PROPERTY " + t + ".s SHORT");
        db.command("sql", "CREATE PROPERTY " + t + ".u INTEGER");
      }
      db.command("sql", "CREATE INDEX ON I (i) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON I (l) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON I (s) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON I (u) UNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" })
          for (int k = 11; k <= 13; k++)
            db.newVertex(t).set("i", k, "l", Long.MAX_VALUE - 13 + k, "s", (short) k, "u", k).save();
      });
      final Object[][] queries = { //
          { "i IN [12.5, 13]", null }, { "i BETWEEN 11.5 AND 12.5", null }, { "i BETWEEN 12.2 AND 12.7", null }, //
          { "i > 12.2 AND i < 12.7", null }, { "i > 11.5 AND i <= 12.5", null }, { "i > 12.5", null }, { "i <= 12.5", null }, //
          { "i <= ?", 12.5d }, { "i > ?", 12.5d }, { "i < 3e9", null }, { "i > 3e9", null }, { "i > -3e9", null }, //
          { "l < ?", 1e19d }, { "l >= ?", -1e19d }, { "l < ?", -1e19d }, //
          { "s < 12.5", null }, { "s = 12.5", null }, { "s >= 12.5", null }, //
          { "u < 12.5", null }, { "u = 12.5", null }, { "u >= 12.5", null } };
      System.out.println("SQL, rows (values of i) on I (indexed) and S (no index)");
      for (Object[] q : queries)
        line(q[0] + (q[1] == null ? "" : " (? = " + q[1].getClass().getSimpleName() + " " + q[1] + ")"), sql("I", (String) q[0], q[1]),
            sql("S", (String) q[0], q[1]));
      try (ResultSet rs = db.query("sql", "EXPLAIN SELECT i FROM I WHERE i < 12.5")) {
        final String plan = rs.next().getProperty("executionPlanAsString");
        System.out.println("  EXPLAIN SELECT i FROM I WHERE i < 12.5 uses FETCH FROM INDEX: " + plan.contains("FETCH FROM INDEX"));
      }
      System.out.println("openCypher");
      for (String w : new String[] { "n.i > 12.5", "n.i <= 12.5", "n.i > 11.5 AND n.i < 12.5", "n.i > 12.2 AND n.i < 12.7", "n.s < 12.5" })
        line(w, cypher("I", w), cypher("S", w));
      System.out.println("fluent select()");
      for (String op : new String[] { "lt", "le", "gt", "ge", "eq" }) {
        final List<List<Object>> r = new ArrayList<>();
        for (String t : new String[] { "I", "S" }) {
          final var w = db.select().fromType(t).where().property("i");
          final var right = switch (op) {
            case "lt" -> w.lt();
            case "le" -> w.le();
            case "gt" -> w.gt();
            case "ge" -> w.ge();
            default -> w.eq();
          };
          final List<Object> l = new ArrayList<>();
          right.value(12.5d).documents().forEachRemaining(doc -> l.add(doc.get("i")));
          Collections.sort((List) l);
          r.add(l);
        }
        line("select().where().property(\"i\")." + op + "().value(12.5)", r.get(0), r.get(1));
      }
    }
  }
}
