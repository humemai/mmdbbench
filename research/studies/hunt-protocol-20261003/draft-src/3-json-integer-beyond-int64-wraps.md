Title: HTTP: a JSON integer parameter beyond the int64 range silently wraps around (18446744073709551617 becomes 1), so a lookup by it returns the record whose id is 1

A JSON integer parameter that does not fit in a Java `long` is silently reduced to its low 64 bits. Through `POST /api/v1/command`, `INSERT INTO T SET dec = :v` with `"v": 123456789012345678901234567890` stores -4362896299872285998 in the `DECIMAL` property, and `"v": 18446744073709551617` (2^64 + 1) stores 1. A lookup `SELECT id FROM T WHERE id = :id` with `"id": 18446744073709551617` returns the record whose `id` is 1. The same statements run embedded with a `BigDecimal` parameter store the exact values, and the embedded lookup returns no row.

A decimal with more digits than a double holds goes through `double` even when the target property is `DECIMAL`: `"v": 1.23456789012345678901234567890` is stored as 1.2345678901234567. JSON numbers have no precision limit, and the server has the exact digits in hand when it parses them.

The wrap comes from [`JSONObject.elementToObject`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java#L658). It calls `primitive.getAsLong()` and expects a `NumberFormatException` for a number that does not fit, with a fallback to `double`, but Gson's `LazilyParsedNumber.longValue()` (gson 2.14.0 in the distribution) catches that exception itself and returns `new BigDecimal(value).longValue()`, which keeps the low 64 bits. The fallback never runs. The class is the engine's JSON parser, so the same happens embedded: `new JSONObject("{\"x\":18446744073709551617}").toMap()` answers `{x=1}`. The SQL parser does not share the problem: the literal `SET x = 18446744073709551617` is refused with `Invalid integer`.

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpBigNumberParam.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpBigNumberParam /tmp/HttpBigNumberParam-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpBigNumberParam}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line. Records 1 to 3 were written embedded, records 11 to 13 with the same values over HTTP.

```
{{OUT:HttpBigNumberParam}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** an integer that does not fit in a `long` is kept exact (as a `BigDecimal` or `BigInteger`) or refused with a 400, never wrapped, so the lookup returns no row; and a JSON number written to a `DECIMAL` property keeps all of its digits, as the embedded write does.
