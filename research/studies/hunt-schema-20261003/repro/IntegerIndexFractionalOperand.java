import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigInteger;
import java.util.*;

public class IntegerIndexFractionalOperand {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE VERTEX TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".i INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
      }
      db.command("sql", "CREATE INDEX ON I (i) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON I (l) NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" })
          for (int k = 11; k <= 13; k++)
            db.newVertex(t).set("i", k, "l", Long.MAX_VALUE - 13 + k).save();
      });
      final Object[][] queries = { //
          { "i = 12.5", null }, { "i = ?", 12.5d }, { "i >= 12.5", null }, { "i < 12.5", null }, { "i < ?", 12.5d }, //
          { "l = ?", 1e19d }, { "l = ?", new BigInteger("18446744073709551615") }, { "l > ?", 1e19d } };
      System.out.println("rows (values of i) with an index on I, and on S without one");
      for (Object[] q : queries) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" }) {
          final String sql = "SELECT i FROM " + t + " WHERE " + q[0] + " ORDER BY i";
          try (ResultSet rs = q[1] == null ? db.query("sql", sql) : db.query("sql", sql, q[1])) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("i")));
          }
        }
        System.out.printf("  WHERE %-10s %-32s index %-12s scan %s%n", q[0], q[1] == null ? "" : "(? = " + q[1].getClass().getSimpleName() + " " + q[1] + ")", idx, scan);
      }
      System.out.println("openCypher, same data");
      for (String w : new String[] { "n.i = 12.5", "n.i >= 12.5", "n.i < 12.5" }) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("opencypher", "MATCH (n:" + t + ") WHERE " + w + " RETURN n.i AS i ORDER BY i")) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("i")));
          }
        System.out.printf("  WHERE %-43s index %-12s scan %s%n", w, idx, scan);
      }
    }
  }
}
