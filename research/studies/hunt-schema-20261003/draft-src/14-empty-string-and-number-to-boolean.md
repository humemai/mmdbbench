Title: Type conversion stores '' as 0 in SHORT, INTEGER, LONG, FLOAT, and DOUBLE properties (BYTE and DECIMAL refuse it), and reads a number as a BOOLEAN through intValue(), so 0.5 and 4294967296 are stored as false and WHERE flag = 0.5 matches the false records

Two conversions to a declared type turn a value into a different one without an error. First, the empty string: `INSERT INTO T SET <property> = ''` stores `0` in a `SHORT`, `INTEGER`, `LONG`, `FLOAT`, or `DOUBLE` property, while a `BYTE` and a `DECIMAL` property refuse the same write. Second, a number written to a `BOOLEAN`: `1`, `2`, and `1e10` are stored as `true`, and `0.5`, `-0.5`, and `4294967296` as `false`. The comparison uses the same rule, so `WHERE boolean = 0.5` counts the three `false` records. The [data types documentation](https://docs.arcadedb.com/arcadedb/reference/datatypes.html) says "A `BOOLEAN` property is matched by `true`/`false` as a string or by a number (`0` is false, anything else is true)", under which 0.5 and 4294967296 are true.

`Type.convert()` answers 0 for an empty string in the SHORT, INTEGER, LONG, FLOAT, and DOUBLE branches (`string.isEmpty() ? 0 : ...`, [Type.java#L674](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L674), [#L682](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L682), [#L690](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L690), [#L706](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L706), [#L720](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L720)), while the BYTE and DECIMAL branches parse it and fail ([#L666](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L666), [#L712](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L712)). The BOOLEAN branch answers `number.intValue() != 0` ([#L737-L738](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L737-L738)), which truncates a fraction toward zero and keeps only the low 32 bits of a LONG (4294967296 is 2^32).

Related: #8887 (fixed) made an indexed BOOLEAN looked up by `'true'` or `1` stop throwing; #5970 (fixed) was NaN narrowed to 0. Neither covers these two conversions.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" EmptyStringAndBooleanNumber.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." EmptyStringAndBooleanNumber ./db
```

```java
{{CODE:EmptyStringAndBooleanNumber}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:EmptyStringAndBooleanNumber}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** an empty string written to a numeric property is refused for every numeric type, as BYTE and DECIMAL refuse it (or stored as null, the same for every type); a number written to or compared with a BOOLEAN is false only when it is 0, as documented.
