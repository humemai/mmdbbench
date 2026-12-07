Title: Postgres wire: a prepared SELECT on a type with undeclared properties sends each row in its own column layout under a RowDescription taken from another row, so pgjdbc reads 3000000000 as 0 or -1294967296, 1.5 as 1073217536 or 1, and @rid in the column of another property

A `PreparedStatement` that returns whole records of a type with undeclared properties gives wrong values once its row description is fixed. Rows of such a type do not all have the same properties, or the same Java type for one property, but a prepared statement's columns are described once, and from then on the plugin still serializes every row with that row's own properties and types. The client decodes those bytes with the description it holds.

With pgjdbc's default settings, executions 1 to 5 of `SELECT FROM M WHERE id = ?` are right. The 5th describes the statement from the row it returns (id 1: `id`, `u` int4, `a`, `@rid`, `@type`, `@cat`), and from the 6th on pgjdbc reuses that description. Execution 6 (id 2, where `u` is the long 3000000000 and there is no `a`) reads `u` as 0, `a` as `#1:1`, `@rid` as `M`, `@type` as `d`, and fails on `@cat` with `Index 5 out of bounds for length 5`. Execution 7 (id 3, `u` = 1.5) reads `u` as 1073217536, the high half of the bits of the double 1.5.

With `prepareThreshold=-1`, pgjdbc describes the statement before its first execution, and the description comes from a sampled row of the type (`SELECT FROM M LIMIT 1`, here row 1), and the plugin converts each value to the announced type: `u` = 3000000000 arrives as -1294967296 and 1.5 as 1, with no error, and `a` is null for the rows that do not have it. Embedded, the rows are `{id=1, u=1, a=x}`, `{id=2, u=3000000000}`, and `{id=3, u=1.5}`.

This is close to #6725 (closed), which reported the decoder desync after a `Describe('S')`. Its fix keeps the promised columns, which ended the desync on that path, but each value is then written under the promised type, and an int4 column takes [`intValue()`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/postgresw/src/main/java/com/arcadedb/postgres/PostgresType.java#L848-L851). #8244 (closed) then stopped the extra `RowDescription` on later executions, so for a statement that pgjdbc described with `Describe('P')` at its 5th execution, nothing checks the layout any more: [`columnsToUse`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/postgresw/src/main/java/com/arcadedb/postgres/PostgresNetworkExecutor.java#L888) is the columns of the rows the new portal returns.

**Repro**

```bash
javac -cp 'lib/*' -d cls PgSchemalessPrepared.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' PgSchemalessPrepared /tmp/PgSchemalessPrepared-root
```

`lib/` holds the server's jars (engine, network, server, the Postgres plugin `arcadedb-postgresw`, and their dependencies) and the PostgreSQL JDBC driver 42.7.13. The program starts the server in-process with the Postgres plugin. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:PgSchemalessPrepared}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:PgSchemalessPrepared}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21) prints the lines above. Main `417314c18` (2026-09-17) and 26.9.1 print the same lines for `prepareThreshold=-1` (-1294967296 and 1), so the narrowing affects all three; with the default settings their executions 6 and 7 fail with `java.util.NoSuchElementException` instead (#8244, fixed after `417314c18`), and the misread rows appear only once that fix is in.

**Expected:** a prepared statement keeps one layout for all of its rows and every value either fits its announced column or comes as text: for example, a statement on a type with undeclared properties describes those columns from what the plugin can promise (the declared properties, plus the undeclared ones as `text` or `json`), and each row is written in that layout, with a missing property as NULL. No row is decoded with another row's layout, and 3000000000 and 1.5 are not narrowed to int4.
