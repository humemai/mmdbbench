import com.arcadedb.database.*;
import com.arcadedb.serializer.json.JSONObject;
import com.arcadedb.utility.DateUtils;

import java.time.*;
import java.util.*;

// Extra9037: the parts of #9163's #9037 change the filed repro does not print: a DATE as a map value, a projected list and
// map of DATEs, DateUtils.millisToLocalDate (changed to UTC by the PR, not asked for by the issue) on the new UTC number
// and on the numbers older builds wrote in Seoul and Los Angeles, and a JSON number written back into a DATE property.
public class Extra9037 {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Event");
      db.command("sql", "CREATE PROPERTY Event.day DATE");
      db.command("sql", "CREATE DOCUMENT TYPE Back");
      db.command("sql", "CREATE PROPERTY Back.day DATE");
      db.transaction(() -> db.newDocument("Event").set("day", LocalDate.of(2024, 1, 2)).save());
      final long utc = 1704153600000L, seoul = 1704121200000L, la = 1704182400000L;
      for (final String zone : new String[] { "UTC", "Asia/Seoul", "America/Los_Angeles" }) {
        TimeZone.setDefault(TimeZone.getTimeZone(zone));
        System.out.println("JVM default time zone " + ZoneId.systemDefault() + ":");
        System.out.printf("  %-58s = %s%n", "put(\"m\", Map.of(\"d\", LocalDate))",
            new JSONObject().put("m", (Object) Map.of("d", LocalDate.of(2024, 1, 2))));
        System.out.printf("  %-58s = %s%n", "projection SELECT [day] AS l, {\"d\": day} AS m toJSON()",
            db.query("sql", "SELECT [day] AS l, {\"d\": day} AS m FROM Event").next().toJSON());
        System.out.printf("  %-58s = %s%n", "DateUtils.millisToLocalDate(" + utc + ") (UTC midnight)", DateUtils.millisToLocalDate(utc));
        System.out.printf("  %-58s = %s%n", "DateUtils.millisToLocalDate(" + seoul + ") (old Seoul form)", DateUtils.millisToLocalDate(seoul));
        System.out.printf("  %-58s = %s%n", "DateUtils.millisToLocalDate(" + la + ") (old LA form)", DateUtils.millisToLocalDate(la));
        // the number a projection writes now, set back into a DATE property
        final long now = db.query("sql", "SELECT day FROM Event").next().toJSON().getLong("day");
        final Object[] back = new Object[1];
        try {
          db.transaction(() -> {
            final MutableDocument d = db.newDocument("Back").set("day", now);
            d.save();
            back[0] = d.get("day");
          });
        } catch (final Exception e) {
          back[0] = "throws " + e.getClass().getSimpleName() + ": " + e.getMessage().lines().findFirst().get();
        }
        System.out.printf("  %-58s = %s%n", "DATE property set from the projection number " + now, back[0]);
      }
    }
  }
}
