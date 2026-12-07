Title: LIST OF DATE, DATETIME_SECOND, DATETIME_MICROS, or DATETIME_NANOS (and MAP OF them) refuses every element: a LocalDateTime fails with "declared as LIST of 'DATETIME_MICROS' but a value of type 'DATETIME' is used"

A property declared `LIST OF DATETIME_MICROS` cannot hold any value. A `LocalDateTime`, a `LocalDate`, a `java.util.Date`, and the string `"2026-10-03 10:20:30.123456"` are all refused through the Java API, SQL `INSERT ... SET p = ['2026-10-03 10:20:30.123456']` is refused, and openCypher `CREATE (:V {p: [localdatetime('2026-10-03T10:20:30.123456')]})` is refused, each with "has been declared as LIST of 'DATETIME_MICROS' but a value of type 'DATETIME' is used". `LIST OF DATETIME_SECOND`, `LIST OF DATETIME_NANOS`, `LIST OF DATE`, `MAP OF DATETIME_MICROS`, and `MAP OF DATE` refuse all four values too. `LIST OF DATETIME` stores the `LocalDateTime`, the `Date`, and the string.

The validator compares each element with `Type.getTypeByValue(item) != embType` ([DocumentValidator.java#L448-L456](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/DocumentValidator.java#L448-L456), and #L484-L492 for MAP). `getTypeByValue()` answers `DATETIME` for `LocalDateTime` and `java.util.Date` ([Type.java#L166-L171](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L166-L171)), and nothing in its class map or in its fallback over `LIST`, `MAP`, `LINK`, `STRING`, and `DATETIME` ([#L128](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L128), [#L279-L310](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L279-L310)) answers `DATE` or a precision type, so no element can pass. The element coercion that runs first ([#L458-L498](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L458-L498)) turns the string into a `LocalDateTime`, which then fails the same check. A scalar `DATETIME_MICROS` property stores the same `LocalDateTime` at microsecond precision.

Related: #5261 (fixed) added the element coercion for scalar `ofType` lists; #8890 and #8895 (fixed) are about lookups in typed lists; #9011 (open) is how the HTTP API renders datetimes inside a list. None is about writing a date element.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" ListOfDateTypes.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." ListOfDateTypes ./db
```

```java
{{CODE:ListOfDateTypes}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:ListOfDateTypes}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same table and refuse all three statements. On `417314c18` and 26.9.1 the SQL string element is refused with "a value of type 'null' is used. Value: [null]" instead, since the string was converted to null there.

**Expected:** `LIST OF DATETIME_MICROS` (and `MAP OF`) accepts the values a scalar `DATETIME_MICROS` property accepts and stores them at the declared precision; likewise `LocalDate` and date strings for `LIST OF DATE`, and the other precisions.
