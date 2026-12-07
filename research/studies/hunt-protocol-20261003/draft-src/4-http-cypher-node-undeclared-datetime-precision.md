Title: HTTP: openCypher `RETURN n` drops the fractional seconds of an undeclared datetime property (12:34:56.123456 arrives as 12:34:56), while SQL and `RETURN n.prop` keep them

Over the HTTP API, a node returned whole by openCypher (`MATCH (n:V) RETURN n`) carries an undeclared `DATETIME` value formatted with the schema's date-time pattern, which has no fractional seconds. A `LocalDateTime` of 2026-10-03T12:34:56.123456 stored in an undeclared property arrives as `"2026-10-03 12:34:56"`. The same property read with SQL (`SELECT FROM V`) arrives as `"2026-10-03 12:34:56.123456"`, and with `RETURN n.undeclared AS undeclared` as `"2026-10-03T12:34:56.123456"`. A declared `DATETIME_MICROS` property on the same node keeps its digits in all three, and embedded returns the full value for both properties. The client cannot tell that digits are missing, and two values that differ only below the second become the same string.

In [`JsonSerializer.serializeResult`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/JsonSerializer.java#L159-L168), an element row with `_projectionName` metadata (what openCypher sets for `RETURN n`) takes a branch that calls `formatTemporalForPrecision` only `if (type != null && type.existsProperty(entry.getKey()))`. An undeclared property skips it, so the `LocalDateTime` reaches `JSONObject` and is formatted with `arcadedb.dateTimeFormat`. The other branch of the same method, and `serializeDocument`, call `formatTemporalForPrecision` with a null type for an undeclared property, which keeps the value's own precision (the comment there cites #7638 and #7778 for exactly this).

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpCypherNodeDatetime.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpCypherNodeDatetime /tmp/HttpCypherNodeDatetime-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpCypherNodeDatetime}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:HttpCypherNodeDatetime}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** `MATCH (n:V) RETURN n` renders `undeclared` as `"2026-10-03 12:34:56.123456"`, the value SQL returns for the same record.
