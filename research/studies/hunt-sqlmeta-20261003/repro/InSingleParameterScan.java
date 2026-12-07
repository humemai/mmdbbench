import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;

public class InSingleParameterScan {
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
        db.command("sql", "CREATE PROPERTY " + t + ".t DATETIME");
      }
      for (String p : new String[] { "k", "l", "m", "t" }) db.command("sql", "CREATE INDEX ON I (" + p + ") NOTUNIQUE");
      db.transaction(() -> {
        for (String t : new String[] { "I", "S" })
          db.newDocument(t).set("id", 1, "k", 7, "l", 5L, "m", new BigDecimal("1.5"), "t", new Date(946684800000L)).save();
      });
      System.out.println("one record per type: k = 7 (INTEGER), l = 5 (LONG), m = 1.5 (DECIMAL), t = 2000-01-01 00:00:00 (DATETIME); an index on each property of I, none on S");
      final Object[][] forms = { //
          { "k = ?", 7L }, { "k IN (?)", 7L }, { "k IN [?]", 7L }, { "k IN ?", List.of(7L) }, { "k IN (?, ?)", 7L, 8L }, //
          { "l IN (?)", 5 }, { "m IN (?)", new BigDecimal("1.50") }, { "t IN (?)", new Date(946684800000L) }, //
          { "t = ?", new Date(946684800000L) }, { "t IN [?]", new Date(946684800000L) } };
      for (Object[] f : forms) {
        final Object[] params = Arrays.copyOfRange(f, 1, f.length);
        final List<Object> idx = new ArrayList<>(), scan = new ArrayList<>();
        for (String t : new String[] { "I", "S" })
          try (ResultSet rs = db.query("sql", "SELECT id FROM " + t + " WHERE " + f[0], params)) {
            rs.forEachRemaining(r -> (t.equals("I") ? idx : scan).add(r.getProperty("id")));
          }
        System.out.printf("  WHERE %-14s %-48s index %-5s scan %s%n", f[0], Arrays.deepToString(params).replace("java.math.", ""), idx, scan);
      }
    }
  }
}
