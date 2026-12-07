Title: A value that cannot be converted to a declared numeric type is stored as NULL and the write reports success: true, [1, 2], {a: 1}, and a LocalDate written to an INTEGER property all read back null (the string 'abc' is refused)

Writing a value of a type that a declared `BYTE`, `SHORT`, `INTEGER`, `LONG`, `FLOAT`, or `DOUBLE` property cannot take stores NULL without an error. In the repro, `true`, `[1, 2]`, `{a=1}`, and `LocalDate 2026-10-03` written with `set(property, value).save()` read back `null` from all six properties, except that `LONG` turns the date into epoch milliseconds. SQL `INSERT INTO T SET integer = true` and `... integer = [1, 2]`, and openCypher `CREATE (:T {integer: true})` and `CREATE (:T {integer: [1, 2]})`, are accepted and store null, and `WHERE integer IS NULL` then counts those four records, although no null was written. The string `'abc'` is refused on every one of these properties.

`Type.convert()` casts the value to `Number` for these targets (for INTEGER, [Type.java#L684](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L684)), and its last catch block answers `null` for the `ClassCastException` ([#L985-L988](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L985-L988)), which `MutableDocument.convertValueToSchemaType()` stores ([MutableDocument.java#L580-L606](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/database/MutableDocument.java#L580-L606)). The javadoc of `Type.convertOrKeep()` already names the case: `convert()` "can also give up SILENTLY, through its own blanket handler, and that answers null for any target: a List handed to an Integer column, say" ([#L356-L362](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L356-L362)). The [schema documentation](https://docs.arcadedb.com/arcadedb/concepts/schema.html) says "For declared properties, all writes are validated against the property's type and constraints", and #8090 already removed the same silent NULL for date strings ([managing dates](https://docs.arcadedb.com/arcadedb/reference/managing-dates.html): "It is never stored as `NULL`").

Related: #8090 (fixed) was this outcome for unparseable date strings; #5905 and #5970 (fixed) were out-of-range and NaN values narrowed into INTEGER, SHORT, and BYTE; #4601 (fixed) was a `java.util.Date` stored as null in a DATE property by the remote client. None covers a boolean, a collection, a map, or a date written to a numeric property.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" InconvertibleStoredAsNull.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." InconvertibleStoredAsNull ./db
```

```java
{{CODE:InconvertibleStoredAsNull}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:InconvertibleStoredAsNull}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** the write is refused with an error naming the property, as it is for `'abc'`; a value that cannot be converted is never replaced by NULL.
