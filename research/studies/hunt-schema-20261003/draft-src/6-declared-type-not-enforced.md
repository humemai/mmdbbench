Title: A declared BOOLEAN, DECIMAL, DATETIME, BINARY, or LINK property keeps a value of another type as it came (a list in a BOOLEAN, true in a DECIMAL, the string "1791000000000" in a DATETIME, "abc" in a LINK), and the same write fails at commit once the property is indexed

When the conversion to a declared type has no case for the value, the value is stored as it came, and nothing checks its type afterwards. In the repro, with no index on the property, a `BOOLEAN` stores `ArrayList [1, 2]` and `LocalDate 2026-10-03`, a `DECIMAL` stores `Boolean true`, a `DATETIME` stores the strings `"1791000000000"` and `""` and `Boolean true`, a `DATETIME_MICROS` stores a map, a `BINARY` stores `String abc`, and a `LINK` stores `String abc`. Two writes are converted into something else: `[1, 2]` written to a `LINK` is stored as an empty list (through the Java API and SQL `INSERT ... CONTENT {"p": [1, 2]}`, while SQL `INSERT ... SET p = [1, 2]` is refused with "Cannot assign a collection to a LINK property"), and a `byte[]` written to a `STRING` is stored as the array's identity string (`[B@15bcf458`). On an identical type with an index on the property, the same writes fail at commit, when the index writes its key, with a `ClassCastException` or a `NullPointerException`, except the BINARY and STRING ones, so whether a write is accepted depends on whether the property is indexed.

`Type.convert()` returns the value unchanged when the branch for the target type has no case for it: the `BigDecimal` branch handles only strings and numbers ([Type.java#L710-L714](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L710-L714)), the `LocalDateTime` branch skips any string `FileUtils.isLong()` accepts, which is every string of digits and the empty string ([#L848-L866](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L848-L866), and the comment at [#L911-L915](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L911-L915) notes that this was left alone), the LINK branch keeps only the RIDs it finds in a collection ([#L927-L958](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L927-L958)), STRING calls `toString()` ([#L539-L540](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L539-L540)), and the method ends with `return value` ([#L990](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L990)). `DocumentValidator` checks the value's type only for LINK, EMBEDDED, LIST, and MAP ([DocumentValidator.java#L405-L514](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L405-L514)). The [schema documentation](https://docs.arcadedb.com/arcadedb/concepts/schema.html) says "For declared properties, all writes are validated against the property's type and constraints", and [managing dates](https://docs.arcadedb.com/arcadedb/reference/managing-dates.html) lists the spellings a date string may use and says "A string that matches none of these is rejected: the INSERT or UPDATE fails with an error naming the property". `"1791000000000"` and `""` match none of them.

Related: #8090 (fixed) made unparseable date strings fail instead of storing NULL, but digit-only and empty strings still pass through unchanged; #5956 (fixed) was the comparison of numeric date strings; #6819 (fixed) was a plain map for an EMBEDDED property. A value of another type that is stored as NULL instead (true written to an INTEGER) is a separate report.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" DeclaredTypeNotEnforced.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." DeclaredTypeNotEnforced ./db
```

```java
{{CODE:DeclaredTypeNotEnforced}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line and the hash in the STRING line (`[B@6b5f8707`).

```
{{OUT:DeclaredTypeNotEnforced}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines, apart from the hash in the STRING line.

**Expected:** a value the declared type cannot hold is refused when it is written, with or without an index, as `'abc'` is refused for an INTEGER, and the error names the property.
