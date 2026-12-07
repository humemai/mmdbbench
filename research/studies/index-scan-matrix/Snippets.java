import com.arcadedb.database.*;
import com.arcadedb.schema.Type;
import java.math.BigDecimal;
import java.time.*;
import java.util.Map;

/** The minimal forms quoted in the issues, run as written. java Snippets <dbDir> <decimal|datetime|boolean|cypher> */
public class Snippets {
  public static void main(String[] args) {
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + ", java "
        + System.getProperty("java.version"));
    final DatabaseFactory f = new DatabaseFactory(args[0]);
    if (f.exists())
      f.open().drop();
    try (Database db = f.create()) {
      switch (args[1]) {
      case "decimal" -> {
        db.command("sql", "CREATE DOCUMENT TYPE T");
        db.command("sql", "CREATE PROPERTY T.a DECIMAL");
        db.command("sql", "CREATE PROPERTY T.b DECIMAL");
        db.command("sql", "CREATE INDEX ON T (a) NOTUNIQUE");
        db.transaction(() -> db.newDocument("T").set("a", new BigDecimal("19.90"), "b", new BigDecimal("19.90")).save());
        final BigDecimal v = new BigDecimal("19.9");
        p(db.query("sql", "SELECT FROM T WHERE a = ?", v).stream().count()); // indexed
        p(db.query("sql", "SELECT FROM T WHERE b = ?", v).stream().count()); // not indexed
        p(db.query("sql", "SELECT FROM T WHERE b >= ? AND b <= ?", v, v).stream().count());
        p(db.query("sql", "SELECT FROM T WHERE b = '19.9'").stream().count());
      }
      case "datetime" -> {
        db.command("sql", "CREATE DOCUMENT TYPE T");
        db.command("sql", "CREATE PROPERTY T.a DATETIME");
        db.command("sql", "CREATE PROPERTY T.b DATETIME");
        db.command("sql", "CREATE INDEX ON T (a) NOTUNIQUE");
        final LocalDateTime t = LocalDateTime.of(2026, 10, 1, 12, 34, 56, 789_000_000);
        db.transaction(() -> db.newDocument("T").set("a", t, "b", t).save());
        final Instant i = t.toInstant(ZoneOffset.UTC); // the same moment; the JVM and the database run in UTC
        p(db.query("sql", "SELECT FROM T WHERE a = ?", i).stream().count()); // indexed
        p(db.query("sql", "SELECT FROM T WHERE b = ?", i).stream().count()); // not indexed
        p(db.query("sql", "SELECT FROM T WHERE b >= ? AND b <= ?", i, i).stream().count());
        p(db.query("sql", "SELECT FROM T WHERE b = ?", t.atZone(ZoneOffset.UTC)).stream().count());
        System.out.println("RESULT convertOrNull(null, i, LocalDateTime) = " + Type.convertOrNull(null, i, LocalDateTime.class) + ", convert(db, i, LocalDateTime) = "
            + Type.convert((DatabaseInternal) db, i, LocalDateTime.class) + " (" + Type.convert((DatabaseInternal) db, i, LocalDateTime.class).getClass().getSimpleName() + ")");
      }
      case "boolean" -> {
        db.command("sql", "CREATE DOCUMENT TYPE T");
        db.command("sql", "CREATE PROPERTY T.a BOOLEAN");
        db.command("sql", "CREATE PROPERTY T.b BOOLEAN");
        db.command("sql", "CREATE INDEX ON T (a) NOTUNIQUE");
        db.transaction(() -> db.newDocument("T").set("a", true, "b", true).save());
        p(db.query("sql", "SELECT FROM T WHERE b = 'true'").stream().count()); // not indexed
        try {
          p(db.query("sql", "SELECT FROM T WHERE a = 'true'").stream().count()); // indexed
        } catch (Exception e) {
          Throwable c = e;
          while (c.getCause() != null)
            c = c.getCause();
          System.out.println("RESULT " + c);
        }
        System.out.println("RESULT Type.convert(db, \"true\", Boolean.class) = " + Type.convert((DatabaseInternal) db, "true", Boolean.class));
      }
      case "cypher" -> {
        db.command("sql", "CREATE VERTEX TYPE V");
        db.command("sql", "CREATE PROPERTY V.a LONG");
        db.command("sql", "CREATE PROPERTY V.b LONG");
        db.command("sql", "CREATE INDEX ON V (a) NOTUNIQUE");
        db.transaction(() -> {
          db.newVertex("V").set("a", 9007199254740993L, "b", 9007199254740993L).save(); // 2^53 + 1
          db.newVertex("V").set("a", 9007199254740992L, "b", 9007199254740992L).save(); // 2^53
        });
        final Map<String, Object> v = Map.of("v", new BigDecimal("9007199254740993"));
        p(db.query("opencypher", "MATCH (n:V) WHERE n.a = $v RETURN n", v).stream().count()); // indexed
        p(db.query("opencypher", "MATCH (n:V) WHERE n.b = $v RETURN n", v).stream().count()); // not indexed
        p(db.query("sql", "SELECT FROM V WHERE b = ?", new BigDecimal("9007199254740993")).stream().count());
      }
      }
    }
  }

  static void p(long n) {
    System.out.println("RESULT " + n);
  }
}
