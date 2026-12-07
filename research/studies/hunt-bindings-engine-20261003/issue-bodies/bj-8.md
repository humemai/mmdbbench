`JSONObject.put(String, Object)` writes a `LocalDate` as the epoch milliseconds of that day's midnight in `ZoneId.systemDefault()`, and the same holds for a `LocalDate` inside a list. `Result.toJSON()` of a projection row (`SELECT day, at FROM Event`) goes through it, so the DATE `2024-01-02` is `1704153600000` with a UTC JVM, `1704121200000` with `Asia/Seoul`, and `1704182400000` with `America/Los_Angeles`. Read as an epoch in UTC, the Seoul value is `2024-01-01T15:00`, the previous day. The same record read as a record row (`SELECT FROM Event`) writes the DATE as epoch days, `19724`, in every zone, and a DATETIME in the record row is the same number in every zone, so only the DATE in a projection depends on where the JVM runs.

`JSONObject.put(String, Object)` turns a `LocalDate` into `localDate.atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli()` ([JSONObject.java#L169-L172](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java#L169-L172)), and `objectToElement`, which the elements of a list and the values of a map go through, has the same expression ([JSONObject.java#L698](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java#L698)). A projection row reaches it because `Result.toJSON()` puts each value with `result.put(prop, valueToJSON(getProperty(prop)))` ([ResultInternal.java#L513-L526](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/ResultInternal.java#L513-L526)) and `valueToJSON` hands a `LocalDate` back unchanged ([Result.java#L167-L216](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/query/sql/executor/Result.java#L167-L216)). A record row returns the record's own `toJSON()`, which converts a DATE to epoch days ([JsonSerializer.java#L485-L489](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L485-L489)), the encoding that `DateUtils.dateToEpochDays` calls "the canonical encoding for the {@link com.arcadedb.schema.Type#DATE} type both on disk and on the remote JSON wire" ([DateUtils.java#L205-L206](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L205-L206)). A `LocalDateTime` is written through `DateUtils.dateTimeToTimestamp` ([JSONObject.java#L177-L181](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java#L177-L181), [JsonSerializer.java#L492-L494](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L492-L494)), which reads it as UTC ([DateUtils.java#L310-L316](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/utility/DateUtils.java#L310-L316)).

The engine knows that the zone is a trap for this value. The comment in `JsonSerializer` that explains why it formats a DATE itself says "JSONObject's Date branch renders in the JVM's DEFAULT zone, while a DATE is stored as a count of days and read back as UTC midnight - so west of Greenwich every date came out one day early" (Javadoc tags removed, [JsonSerializer.java#L717-L719](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L717-L719)). The documentation says "A `DATE` is a calendar day, not an instant, so it is always rendered as the day it was stored: the result does not change with the time zone of the server that answers the request." ([managing dates](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/managing-dates.adoc#L56)); that sentence is about the formatted rendering with the schema's date format, not about the number that `JSONObject.put` writes, so it states the intent and not the behavior reported here.

Related: #6455 (closed) was the JSONL export writing a DATE through this same `JSONObject.put(Object)` branch as epoch milliseconds where the import reads epoch days, a different mismatch (the unit, not the zone); its fix (#6519) changed the exporter and left the branch as it was. #7638 and #7610 (closed) are DATE and Date formatting in `JsonSerializer`, and #9011 and #9005 (open) are datetimes in HTTP responses. Searches of the open and closed issues and pull requests for `LocalDate JSON time zone`, `DATE epoch milliseconds timezone`, `ZoneId.systemDefault JSON`, `Result toJSON DATE`, `toJSON date JVM time zone`, and `JSONObject LocalDate` found no issue about the JVM's zone changing this number.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies (not the shaded HA jar)
javac -cp "lib/*" DateToJsonTimeZone.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." DateToJsonTimeZone ./db

# the same with the JVM's own zone instead of TimeZone.setDefault in the file (second argument "jvm")
java -Duser.timezone=Asia/Seoul -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." DateToJsonTimeZone ./db jvm
```

```java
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
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```text
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
JVM default time zone UTC:
  new JSONObject().put("day", LocalDate)             = {"day":1704153600000}  = 2024-01-02T00:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704153600000]}  = 2024-01-02T00:00 UTC
  projection Result.toJSON()                         = {"day":1704153600000,"at":"2024-01-02 00:00:00"}  = 2024-01-02T00:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
JVM default time zone Asia/Seoul:
  new JSONObject().put("day", LocalDate)             = {"day":1704121200000}  = 2024-01-01T15:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704121200000]}  = 2024-01-01T15:00 UTC
  projection Result.toJSON()                         = {"day":1704121200000,"at":"2024-01-02 00:00:00"}  = 2024-01-01T15:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
JVM default time zone America/Los_Angeles:
  new JSONObject().put("day", LocalDate)             = {"day":1704182400000}  = 2024-01-02T08:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704182400000]}  = 2024-01-02T08:00 UTC
  projection Result.toJSON()                         = {"day":1704182400000,"at":"2024-01-02 00:00:00"}  = 2024-01-02T08:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
```

With `-Duser.timezone=Asia/Seoul` and the second argument, the run on `cecb369df9` printed this with Temurin 25 and the same lines apart from the first with Temurin 21, the same as the Seoul block above (the `America/Los_Angeles` run is also the same as its block):

```text
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
JVM default time zone Asia/Seoul:
  new JSONObject().put("day", LocalDate)             = {"day":1704121200000}  = 2024-01-01T15:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704121200000]}  = 2024-01-01T15:00 UTC
  projection Result.toJSON()                         = {"day":1704121200000,"at":"2024-01-02 00:00:00"}  = 2024-01-01T15:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and release 26.9.1 print the same lines. The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp `b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.

**Expected:** a DATE is written as the same number whatever the JVM's time zone. The record form already does that (epoch days); a UTC midnight in milliseconds would also do, since a DATETIME is read as UTC.

**A direction, tested:** `JSONObject` could anchor the day at UTC, as the rest of the DATE round trip does, by using `ZoneOffset.UTC` where lines 172 and 698 use `ZoneId.systemDefault()`. This keeps the millisecond form of the projection; it does not make it the epoch-day form of the record row.

```diff
-        object.addProperty(name, localDate.atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli());
+        object.addProperty(name, localDate.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli());
# and the same on line 698 in objectToElement
```

I built the engine at `cecb369df9` with that change alone and ran the same file with Temurin 25, which printed the following; Temurin 21 printed the same lines apart from the first. I did not run the engine's test suite with the change.

```text
ArcadeDB 26.10.1-SNAPSHOT (04bb03ebec07fce19101595d65ca1e3bdf516755), Java 25.0.4
JVM default time zone UTC:
  new JSONObject().put("day", LocalDate)             = {"day":1704153600000}  = 2024-01-02T00:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704153600000]}  = 2024-01-02T00:00 UTC
  projection Result.toJSON()                         = {"day":1704153600000,"at":"2024-01-02 00:00:00"}  = 2024-01-02T00:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
JVM default time zone Asia/Seoul:
  new JSONObject().put("day", LocalDate)             = {"day":1704153600000}  = 2024-01-02T00:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704153600000]}  = 2024-01-02T00:00 UTC
  projection Result.toJSON()                         = {"day":1704153600000,"at":"2024-01-02 00:00:00"}  = 2024-01-02T00:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
JVM default time zone America/Los_Angeles:
  new JSONObject().put("day", LocalDate)             = {"day":1704153600000}  = 2024-01-02T00:00 UTC
  new JSONObject().put("days", List.of(LocalDate))   = {"days":[1704153600000]}  = 2024-01-02T00:00 UTC
  projection Result.toJSON()                         = {"day":1704153600000,"at":"2024-01-02 00:00:00"}  = 2024-01-02T00:00 UTC
  record Result.toJSON()                             = {"day":19724,"at":1704153600000,"@cat":"d","@type":"Event","@rid":"#1:0"}
  record getProperty("day")                          = 2024-01-02
```
