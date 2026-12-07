import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.serializer.json.JSONObject;

import java.time.*;
import java.util.*;

public class DateToJsonTimeZone {
  static String asUtc(final Object value) {
    return value instanceof Long ms ? "  = " + Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDateTime() + " UTC" : "";
  }

  static void show(final String label, final String value) {
    System.out.printf("  %-50s = %s%n", label, value);
  }

  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Event");
      db.command("sql", "CREATE PROPERTY Event.day DATE");
      db.command("sql", "CREATE PROPERTY Event.at DATETIME");
      db.transaction(() -> db.newDocument("Event").set("day", LocalDate.of(2024, 1, 2)).set("at", LocalDateTime.of(2024, 1, 2, 0, 0)).save());

      // with a second argument the JVM's own zone is used (java -Duser.timezone=...); otherwise each zone is set in turn
      final String[] zones = args.length > 1 ? new String[] { null } : new String[] { "UTC", "Asia/Seoul", "America/Los_Angeles" };
      for (final String zone : zones) {
        if (zone != null)
          TimeZone.setDefault(TimeZone.getTimeZone(zone));
        System.out.println("JVM default time zone " + ZoneId.systemDefault() + ":");
        final JSONObject direct = new JSONObject().put("day", (Object) LocalDate.of(2024, 1, 2));
        final JSONObject nested = new JSONObject().put("days", (Object) List.of(LocalDate.of(2024, 1, 2)));
        final JSONObject projected = db.query("sql", "SELECT day, at FROM Event").next().toJSON();
        final Result record = db.query("sql", "SELECT FROM Event").next();
        show("new JSONObject().put(\"day\", LocalDate)", direct + asUtc(direct.get("day")));
        show("new JSONObject().put(\"days\", List.of(LocalDate))", nested + asUtc(nested.getJSONArray("days").toList().get(0)));
        show("projection Result.toJSON()", projected + asUtc(projected.get("day")));
        show("record Result.toJSON()", record.toJSON().toString());
        show("record getProperty(\"day\")", Objects.toString((Object) record.getProperty("day")));
      }
    }
  }
}
