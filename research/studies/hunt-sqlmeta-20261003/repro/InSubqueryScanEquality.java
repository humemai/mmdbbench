import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.util.*;

public class InSubqueryScanEquality {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (String t : new String[] { "I", "S" }) {
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".id INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".k INTEGER");
        db.command("sql", "CREATE PROPERTY " + t + ".l LONG");
        db.command("sql", "CREATE PROPERTY " + t + ".m DECIMAL");
        db.command("sql", "CREATE PROPERTY " + t + ".d DOUBLE");
      }
      for (String p : new String[] { "k", "l", "m", "d" }) db.command("sql", "CREATE INDEX ON I (" + p + ") NOTUNIQUE");
      db.command("sql", "CREATE DOCUMENT TYPE Src");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" }) db.newDocument(t).set("id", 1, "k", 7, "l", 7L, "m", new BigDecimal("1.5"), "d", -0.0).save();
        db.newDocument("Src").set("k", 7, "kd", 7.0, "kl", 7L, "m", new BigDecimal("1.50"), "d", 0.0).save();
      });
      System.out.println("I and S hold k = 7 (INTEGER), l = 7 (LONG), m = 1.5 (DECIMAL), d = -0.0 (DOUBLE); an index on each property of I, none on S");
      System.out.println("Src holds k = 7 (INTEGER), kd = 7.0 (DOUBLE), kl = 7 (LONG), m = 1.50 (DECIMAL), d = 0.0 (DOUBLE)");
      final String[] wheres = { "k IN (SELECT k FROM Src)", "k IN (SELECT kd FROM Src)", "k IN (SELECT kl FROM Src)", "l IN (SELECT k FROM Src)",
          "m IN (SELECT m FROM Src)", "d IN (SELECT d FROM Src)", "k IN [7.0]", "m IN [1.50]", "d IN [0.0]" };
      for (String where : wheres) {
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + where)) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-28s index %-5s scan %s%n", where, idx, scan);
      }
    }
  }
}
