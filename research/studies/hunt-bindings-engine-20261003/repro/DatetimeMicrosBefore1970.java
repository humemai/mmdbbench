import com.arcadedb.database.*;
import com.arcadedb.utility.DateUtils;

import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.concurrent.TimeUnit;

public class DatetimeMicrosBefore1970 {
  public static void main(String[] args) {
    System.out.println("ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    try (Database db = new DatabaseFactory(args[0]).create()) {
      db.command("sql", "CREATE DOCUMENT TYPE Declared");
      db.command("sql", "CREATE PROPERTY Declared.v DATETIME_MICROS");
      db.command("sql", "CREATE DOCUMENT TYPE Undeclared");

      final LocalDateTime[] values = { LocalDateTime.of(1969, 12, 31, 23, 59, 59, 999_999_000),
          LocalDateTime.of(1960, 6, 15, 12, 30, 45, 123_456_000), LocalDateTime.of(1969, 12, 31, 23, 59, 58, 500_000_000),
          LocalDateTime.of(1969, 12, 31, 23, 59, 59, 0), LocalDateTime.of(1970, 1, 1, 0, 0, 0, 1_000),
          LocalDateTime.of(2024, 5, 6, 7, 8, 9, 123_456_000) };
      db.transaction(() -> {
        for (int i = 0; i < values.length; i++)
          for (String type : new String[] { "Declared", "Undeclared" })
            db.newDocument(type).set("i", i).set("v", values[i]).save();
      });

      System.out.printf("%-28s %-28s %s%n", "written", "DATETIME_MICROS reads", "undeclared reads");
      for (int i = 0; i < values.length; i++) {
        final Object declared = db.query("sql", "SELECT FROM Declared WHERE i = ?", i).next().getProperty("v");
        final Object undeclared = db.query("sql", "SELECT FROM Undeclared WHERE i = ?", i).next().getProperty("v");
        final boolean same = values[i].equals(declared) && values[i].equals(undeclared);
        System.out.printf("%-28s %-28s %s%s%n", values[i], declared, undeclared, same ? "" : "   <-- not the value written");
      }

      // the same conversion called directly: -1 microsecond since the epoch, for each date-time class the engine can return
      System.out.println();
      System.out.println("java.time, Instant.EPOCH minus 1 microsecond: " + Instant.EPOCH.minus(1, ChronoUnit.MICROS));
      for (Class<?> c : new Class<?>[] { LocalDateTime.class, ZonedDateTime.class, Instant.class })
        System.out.printf("DateUtils.dateTime(-1 microsecond, MICROS -> %-13s) = %s%n", c.getSimpleName(),
            DateUtils.dateTime(db, -1L, ChronoUnit.MICROS, c, ChronoUnit.MICROS));
      System.out.printf("DateUtils.dateTime(-1 nanosecond,  NANOS  -> %-13s) = %s%n", "LocalDateTime",
          DateUtils.dateTime(db, -1L, ChronoUnit.NANOS, LocalDateTime.class, ChronoUnit.NANOS));
      System.out.printf("DateUtils.dateTime(-1 millisecond, MILLIS -> %-13s) = %s%n", "LocalDateTime",
          DateUtils.dateTime(db, -1L, ChronoUnit.MILLIS, LocalDateTime.class, ChronoUnit.MILLIS));
      System.out.println("TimeUnit.MICROSECONDS.toSeconds(-1) = " + TimeUnit.MICROSECONDS.toSeconds(-1) + ", Math.floorDiv(-1, 1_000_000) = "
          + Math.floorDiv(-1, 1_000_000) + ", Math.floorMod(-1, 1_000_000) = " + Math.floorMod(-1, 1_000_000));
    }
  }
}
