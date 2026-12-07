import com.arcadedb.database.*;
import java.time.*;
import java.util.*;

/**
 * `p IN [?]` on a scalar property without an index, against `p = ?` and the same IN through an index. One type per
 * case, with an indexed property a and an unindexed twin b holding the same value.
 *
 *   java InScalarSnippet <dbDir>
 */
public class InScalarSnippet {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final LocalDateTime micros = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_123_000);
    final Object[][] cases = { { "STRING", "7", 7.0 }, { "DATE", LocalDate.of(2026, 10, 1), 1790812800000L },
        { "DATETIME_MICROS", micros, Date.from(micros.toInstant(ZoneOffset.UTC)) } };
    try (Database db = new DatabaseFactory(args[0]).create()) {
      for (Object[] c : cases) {
        final String t = "T_" + c[0];
        db.command("sql", "CREATE DOCUMENT TYPE " + t);
        db.command("sql", "CREATE PROPERTY " + t + ".a " + c[0]);
        db.command("sql", "CREATE PROPERTY " + t + ".b " + c[0]);
        db.command("sql", "CREATE INDEX ON " + t + " (a) NOTUNIQUE");
        db.transaction(() -> db.newDocument(t).set("a", c[1], "b", c[1]).save());
        final Object v = c[2];
        System.out.printf("RESULT %-15s holding %s, operand %s %s: b = ? %d, b IN [?] %d, a IN [?] (index) %d%n", c[0], c[1],
            v.getClass().getSimpleName(), v, count(db, "SELECT FROM " + t + " WHERE b = ?", v), count(db, "SELECT FROM " + t + " WHERE b IN [?]", v),
            count(db, "SELECT FROM " + t + " WHERE a IN [?]", v));
      }
    }
  }

  static long count(Database db, String q, Object v) {
    return db.query("sql", q, v).stream().count();
  }
}
