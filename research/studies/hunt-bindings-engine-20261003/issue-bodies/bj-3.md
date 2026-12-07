A `DATETIME_MICROS` property that holds a time before 1970-01-01 with a fractional second reads back exactly one second later than it was written: `1969-12-31T23:59:59.999999` comes back as `1970-01-01T00:00:00.999999`, and `1960-06-15T12:30:45.123456` as `1960-06-15T12:30:46.123456`. The same happens on a property that is not declared in the schema when the value carries microseconds. A whole second before 1970, every value from 1970 on, and a pre-1970 value with only milliseconds on an undeclared property read back as written. Called directly, `DateUtils.dateTime` turns -1 microsecond since the epoch into `1970-01-01T00:00:00.999999` for a `LocalDateTime`, a `ZonedDateTime`, and an `Instant`, where `java.time` gives `1969-12-31T23:59:59.999999Z`, while the same call for -1 nanosecond and for -1 millisecond is right.

`DateUtils.dateTime` builds the result for microsecond precision from `Instant.ofEpochSecond(TimeUnit.MICROSECONDS.toSeconds(ts), TimeUnit.MICROSECONDS.toNanos(Math.floorMod(ts, 1_000_000)))` in three places: [LocalDateTime, L145-L146](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L145-L146), [ZonedDateTime, L157-L158](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L157-L158), and [Instant, L169-L170](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L169-L170). The nanoseconds are floored by `Math.floorMod` but the seconds are not: `TimeUnit.toSeconds` truncates toward zero, so for a negative count that is not a whole second the seconds are one too high and the nanoseconds are the floored remainder. The repro prints it: `toSeconds(-1) = 0`, `floorDiv(-1, 1_000_000) = -1`, `floorMod(-1, 1_000_000) = 999999`. The nanosecond and millisecond branches pass the whole count to `Instant.ofEpochSecond(0L, ts)` and `Instant.ofEpochMilli(ts)` ([L147-L148](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L147-L148)) and are not affected. A stored `DATETIME_MICROS` is read through this method ([BinarySerializer.java#L900-L902](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/BinarySerializer.java#L900-L902)).

The documentation says that an undeclared datetime keeps its precision ("If a property is not declared in the schema, ArcadeDB stores every datetime at the precision of the value itself, so a microsecond value keeps its microseconds without any declaration.", [managing dates](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/managing-dates.adoc#L20)); that sentence is about precision and does not mention dates before 1970, so it explains why an undeclared value goes through the same branch and is not a statement of the expected result. The engine already floors for instants before the epoch elsewhere in the same class: the Javadoc of `DateUtils.numberToEpochUnits` says "The value is FLOORED instead - the unit that contains the instant" ([DateUtils.java#L238-L240](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L238-L240)).

Related: #6824 and #4595 (both closed) were pre-1970 timestamps truncated toward zero in `ts.timeBucket()` and in time-series bucket alignment, and #8216 (closed) was a fractional epoch number truncated instead of floored in `DateUtils`; none of them is about the microsecond branch of `DateUtils.dateTime`. Searches of the open and closed issues and pull requests for `DATETIME_MICROS`, `DateUtils.dateTime`, `datetime before 1970`, `negative epoch microseconds`, `pre-1970`, `floorDiv`, and `toward zero` found nothing else on this.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies (not the shaded HA jar)
javac -cp "lib/*" DatetimeMicrosBefore1970.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." DatetimeMicrosBefore1970 ./db
```

```java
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
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```text
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
written                      DATETIME_MICROS reads        undeclared reads
1969-12-31T23:59:59.999999   1970-01-01T00:00:00.999999   1970-01-01T00:00:00.999999   <-- not the value written
1960-06-15T12:30:45.123456   1960-06-15T12:30:46.123456   1960-06-15T12:30:46.123456   <-- not the value written
1969-12-31T23:59:58.500      1969-12-31T23:59:59.500      1969-12-31T23:59:58.500   <-- not the value written
1969-12-31T23:59:59          1969-12-31T23:59:59          1969-12-31T23:59:59
1970-01-01T00:00:00.000001   1970-01-01T00:00:00.000001   1970-01-01T00:00:00.000001
2024-05-06T07:08:09.123456   2024-05-06T07:08:09.123456   2024-05-06T07:08:09.123456

java.time, Instant.EPOCH minus 1 microsecond: 1969-12-31T23:59:59.999999Z
DateUtils.dateTime(-1 microsecond, MICROS -> LocalDateTime) = 1970-01-01T00:00:00.999999
DateUtils.dateTime(-1 microsecond, MICROS -> ZonedDateTime) = 1970-01-01T00:00:00.999999Z[UTC]
DateUtils.dateTime(-1 microsecond, MICROS -> Instant      ) = 1970-01-01T00:00:00.999999Z
DateUtils.dateTime(-1 nanosecond,  NANOS  -> LocalDateTime) = 1969-12-31T23:59:59.999999999
DateUtils.dateTime(-1 millisecond, MILLIS -> LocalDateTime) = 1969-12-31T23:59:59.999
TimeUnit.MICROSECONDS.toSeconds(-1) = 0, Math.floorDiv(-1, 1_000_000) = -1, Math.floorMod(-1, 1_000_000) = 999999
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and release 26.9.1 print the same lines. The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** a `DATETIME_MICROS` value, declared or not, reads back as it was written for every instant, before 1970 included: -1 microsecond since the epoch is `1969-12-31T23:59:59.999999`.

**A direction, tested:** the seconds could be floored the way the nanoseconds already are, by replacing `TimeUnit.MICROSECONDS.toSeconds(convertedTimestamp)` with `Math.floorDiv(convertedTimestamp, 1_000_000L)` on lines 145, 157, and 169.

```diff
-        value = LocalDateTime.ofInstant(Instant.ofEpochSecond(TimeUnit.MICROSECONDS.toSeconds(convertedTimestamp),
+        value = LocalDateTime.ofInstant(Instant.ofEpochSecond(Math.floorDiv(convertedTimestamp, 1_000_000L),
# the same replacement in the ZonedDateTime and Instant branches
```

I built the engine at `cecb369df9` with that change alone and ran the same file with Temurin 25, which printed the following; Temurin 21 printed the same lines apart from the first. I did not run the engine's test suite with the change.

```text
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
written                      DATETIME_MICROS reads        undeclared reads
1969-12-31T23:59:59.999999   1969-12-31T23:59:59.999999   1969-12-31T23:59:59.999999
1960-06-15T12:30:45.123456   1960-06-15T12:30:45.123456   1960-06-15T12:30:45.123456
1969-12-31T23:59:58.500      1969-12-31T23:59:58.500      1969-12-31T23:59:58.500
1969-12-31T23:59:59          1969-12-31T23:59:59          1969-12-31T23:59:59
1970-01-01T00:00:00.000001   1970-01-01T00:00:00.000001   1970-01-01T00:00:00.000001
2024-05-06T07:08:09.123456   2024-05-06T07:08:09.123456   2024-05-06T07:08:09.123456

java.time, Instant.EPOCH minus 1 microsecond: 1969-12-31T23:59:59.999999Z
DateUtils.dateTime(-1 microsecond, MICROS -> LocalDateTime) = 1969-12-31T23:59:59.999999
DateUtils.dateTime(-1 microsecond, MICROS -> ZonedDateTime) = 1969-12-31T23:59:59.999999Z[UTC]
DateUtils.dateTime(-1 microsecond, MICROS -> Instant      ) = 1969-12-31T23:59:59.999999Z
DateUtils.dateTime(-1 nanosecond,  NANOS  -> LocalDateTime) = 1969-12-31T23:59:59.999999999
DateUtils.dateTime(-1 millisecond, MILLIS -> LocalDateTime) = 1969-12-31T23:59:59.999
TimeUnit.MICROSECONDS.toSeconds(-1) = 0, Math.floorDiv(-1, 1_000_000) = -1, Math.floorMod(-1, 1_000_000) = 999999
```
