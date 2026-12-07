// REMOVE WHEN: the protocol type differential of 2026-10-21 is read (issue-datetime-offset.md). java TzOffset.java DIR: the same instant, 2020-01-02 03:04:05 at +02:00 (01:04:05 UTC), written to a
// DATETIME property as a String (what HTTP JSON and SQL carry) and as an OffsetDateTime / ZonedDateTime (what a Bolt DateTime with an offset or a zone id decodes to); DB zone is the JVM zone (UTC here).
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.time.*;
import java.util.*;

public class TzOffset {
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version") + " zone " + ZoneId.systemDefault());
    DatabaseFactory f = new DatabaseFactory(a[0] + "/tz"); if (f.exists()) f.open().drop();
    Database db = f.create();
    db.command("sql", "CREATE DOCUMENT TYPE D");
    db.command("sql", "CREATE PROPERTY D.t DATETIME");
    String s = "2020-01-02T03:04:05+02:00";
    db.transaction(() -> {
      db.newDocument("D").set("k", "java String").set("t", s).save();
      db.newDocument("D").set("k", "java OffsetDateTime").set("t", OffsetDateTime.parse(s)).save();
      db.newDocument("D").set("k", "java ZonedDateTime").set("t", ZonedDateTime.parse("2020-01-02T03:04:05+02:00[Europe/Amsterdam]")).save();
      db.command("sql", "INSERT INTO D SET k = 'sql literal', t = '" + s + "'");
      db.command("sql", "INSERT INTO D SET k = 'sql String param', t = :t", Map.of("t", s));
      db.command("sql", "INSERT INTO D SET k = 'sql OffsetDateTime param', t = :t", Map.of("t", OffsetDateTime.parse(s)));
    });
    try (ResultSet rs = db.query("sql", "SELECT k, t FROM D")) {
      while (rs.hasNext()) { Result r = rs.next(); System.out.println("RESULT " + r.getProperty("k") + " | " + r.<Object>getProperty("t")); }
    }
    db.drop(); System.exit(0);
  }
}
