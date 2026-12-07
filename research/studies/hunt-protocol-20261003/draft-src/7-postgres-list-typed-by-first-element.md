Title: Postgres wire: a LIST column is typed from its first element, so [1, 2.5] is announced as int4[] and pgjdbc reads it back as [1, 2], and [1, 3000000000] or [1, "a"] cannot be read at all

The Postgres plugin chooses the array type of a `LIST` value from its first non-null element. A list whose first element is an `Integer` is announced as `int4[]` (`_int4`) whatever the other elements are, while the text it sends still carries them: `{1,2.5}`, `{1,3000000000}`, `{1,"a"}`. A client that decodes by the announced type gets a wrong value or an error. pgjdbc's `getArray()` returns `[1, 2]` for `[1, 2.5]`, silently dropping the fraction, and throws `Bad value for type int` for `[1, 3000000000]` and `[1, "a"]`. Embedded, the three lists are `[1, 2.5]`, `[1, 3000000000]`, and `[1, a]`.

The choice is made in [`PostgresType.getTypeForValue`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/postgresw/src/main/java/com/arcadedb/postgres/PostgresType.java#L616-L622) ("Determine element type from the first non-null element"). A `LIST` property can hold numbers of different Java types and values of different kinds, which is common for data loaded from JSON, where `[1, 2.5]` is an ordinary array. An element type that covers every element (`float8[]` for integers and doubles, `numeric[]` when a `BigDecimal` or a `long` beyond 2^53 is present, `text[]` or `json` otherwise) would keep the announced type and the data in agreement.

**Repro**

```bash
javac -cp 'lib/*' -d cls PgMixedList.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' PgMixedList /tmp/PgMixedList-root
```

`lib/` holds the server's jars (engine, network, server, the Postgres plugin `arcadedb-postgresw`, and their dependencies) and the PostgreSQL JDBC driver 42.7.13. The program starts the server in-process with the Postgres plugin and reads each row with a plain `Statement`. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:PgMixedList}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:PgMixedList}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** the announced array type can hold every element of the list, so `getArray()` returns `[1, 2.5]`, `[1, 3000000000]`, and `[1, a]`, the values embedded returns.
