import com.arcadedb.database.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/**
 * `? IN a` on a typed list without an index does not convert the operand to the list's OF type, while `a CONTAINS ?`
 * on the same list does, and so does a BY ITEM index. Three lists, each with an indexed property a and an unindexed
 * twin b holding the same value.
 *
 *   java InListSnippet <dbDir>
 */
public class InListSnippet {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final LocalDateTime at = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
    final Object[][] cases = { { "DOUBLE", 7.0, "7" }, { "DECIMAL", new BigDecimal("19.90"), "19.9" },
        { "DATETIME", at, at.toInstant(ZoneOffset.UTC) } };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (Object[] c : cases) {
        final String t = "T_" + c[0];
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".a LIST OF " + c[0]);
        db.command("sql", "CREATE PROPERTY " + t + ".b LIST OF " + c[0]);
        db.command("sql", "CREATE INDEX ON " + t + " (a BY ITEM) NOTUNIQUE");
        db.transaction(() -> db.newDocument(t).set("a", new ArrayList<>(List.of(c[1])), "b", new ArrayList<>(List.of(c[1]))).save());
        final Object v = c[2];
        System.out.printf("RESULT LIST OF %-8s holding %s, operand %s %s: ? IN a (index) %d, ? IN b (no index) %d, b CONTAINS ? (no index) %d%n",
            c[0], c[1], v.getClass().getSimpleName(), v, count(db, "SELECT FROM " + t + " WHERE ? IN a", v),
            count(db, "SELECT FROM " + t + " WHERE ? IN b", v), count(db, "SELECT FROM " + t + " WHERE b CONTAINS ?", v));
      }
    }
  }

  static long count(Database db, String q, Object v) {
    return db.query("sql", q, v).stream().count();
  }
}
