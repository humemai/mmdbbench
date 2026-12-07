import com.arcadedb.database.*;

import java.time.*;
import java.util.*;

public class DeclaredTypeNotEnforced {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    final Object[][] cases = { //
        { "BOOLEAN", new ArrayList<>(List.of(1, 2)) }, //
        { "BOOLEAN", LocalDate.of(2026, 10, 3) }, //
        { "DECIMAL", true }, //
        { "DATETIME", "1791000000000" }, //
        { "DATETIME", "" }, //
        { "DATETIME", true }, //
        { "DATETIME_MICROS", new HashMap<>(Map.of("a", 1)) }, //
        { "BINARY", "abc" }, //
        { "LINK", "abc" }, //
        { "LINK", new ArrayList<>(List.of(1, 2)) }, //
        { "STRING", new byte[] { 1, 2, 3 } } };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      int i = 0;
      for (Object[] c : cases) {
        final String plain = "P" + i, indexed = "I" + (i++);
        for (String t : new String[] { plain, indexed }) {
          db.command("sql", "CREATE DOCUMENT TYPE " + t);
          db.command("sql", "CREATE PROPERTY " + t + ".p " + c[0]);
        }
        db.command("sql", "CREATE INDEX ON " + indexed + " (p) NOTUNIQUE");
        final String in = c[1] instanceof String s ? "\"" + s + "\"" : c[1] instanceof byte[] b ? "byte" + Arrays.toString(b) : String.valueOf(c[1]);
        String plainResult, indexedResult;
        try {
          final RID[] rid = new RID[1];
          db.transaction(() -> rid[0] = db.newDocument(plain).set("p", c[1]).save().getIdentity());
          final Object v = db.lookupByRID(rid[0], true).asDocument().get("p");
          plainResult = "stored " + (v == null ? "null" : v.getClass().getSimpleName() + " " + v);
        } catch (Exception e) {
          plainResult = "refused";
        }
        try {
          db.transaction(() -> db.newDocument(indexed).set("p", c[1]).save());
          indexedResult = "stored";
        } catch (Exception e) {
          Throwable r = e;
          while (r.getCause() != null && r.getCause() != r)
            r = r.getCause();
          indexedResult = "refused at commit: " + r.getClass().getSimpleName() + ": " + r.getMessage();
        }
        System.out.printf("%-16s <- %-22s no index: %-40s with an index: %s%n", c[0], c[1].getClass().getSimpleName() + " " + in, plainResult,
            indexedResult);
      }
      // the LINK property given a list, through SQL (P9 is the LINK <- [1, 2] type above)
      for (String sql : new String[] { "INSERT INTO P9 SET p = [1, 2]", "INSERT INTO P9 CONTENT {\"p\": [1, 2]}" }) {
        try {
          final Object[] v = new Object[1];
          db.transaction(() -> v[0] = db.command("sql", sql).next().getElement().get().get("p"));
          System.out.println(sql + " -> stored " + v[0].getClass().getSimpleName() + " " + v[0]);
        } catch (Exception e) {
          System.out.println(sql + " -> refused: " + e.getMessage());
        }
      }
    }
  }
}
