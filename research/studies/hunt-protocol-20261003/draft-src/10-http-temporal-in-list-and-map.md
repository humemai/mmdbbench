Title: HTTP: datetimes inside a LIST arrive as epoch milliseconds and inside a MAP without fractional seconds, so 12:34:56.123456 and 12:34:56.123457 become the same value

Over the HTTP API, a `LocalDateTime` stored inside a `LIST` is sent as epoch milliseconds, and one stored as a `MAP` value is sent with the schema's date-time pattern, which has no fractional seconds. A record whose scalar `DATETIME_MICROS` property is 2026-10-03T12:34:56.123456 and whose list holds that value and 2026-10-03T12:34:56.123457 arrives as `"one":"2026-10-03 12:34:56.123456"`, `"many":[1791030896123,1791030896123]`, and `"byKey":{"k":"2026-10-03 12:34:56"}`. The two list elements, which differ by one microsecond, arrive as the same number, and the map value loses its milliseconds too. With `typeHints` the server tags the columns `many:9(6)` and `byKey:10(6)`, so a client that rebuilds the values gets milliseconds at best. Embedded, all three hold the microseconds.

The scalar path formats temporals with their precision (#4149, #7638). The collection path does not: [`serializeCollection`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L328-L347) puts each element into a `JSONArray`, whose [`objectToElement`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java#L681-L707) turns a `TemporalAccessor` into `DateUtils.dateTimeToTimestamp(..., ChronoUnit.MILLIS)`, and [`serializeMap`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L367-L381) puts each value into a `JSONObject` configured with `arcadedb.dateTimeFormat`. #4849 added the element-type hints, but the list values they describe are still epoch milliseconds, and the map values have no fraction at all.

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpTemporalList.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpTemporalList /tmp/HttpTemporalList-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpTemporalList}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:HttpTemporalList}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same values; 26.9.1 tags the scalar column `one:6` instead of `one:16`.

**Expected:** a datetime inside a list or a map keeps the precision it has as a scalar, so the two list elements stay distinct (`"2026-10-03 12:34:56.123456"` and `"2026-10-03 12:34:56.123457"`, or epoch microseconds or nanoseconds with a matching type hint), and the map value keeps `.123456`.
