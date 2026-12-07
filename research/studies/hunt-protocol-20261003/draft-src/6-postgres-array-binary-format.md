Title: Postgres wire: a LIST column requested in binary format is sent as array text, so pgjdbc fails with BufferUnderflowException from the 6th execution of a PreparedStatement on

A `LIST` property read through the Postgres plugin is advertised as an array type (`_int4` for `[1, 2, 3]`), and when the client asks for that column in binary format the plugin sends the text array literal `{1,2,3}` instead of the binary array encoding. pgjdbc asks for binary results for array types once a `PreparedStatement` has been prepared on the server (at the 5th execution with the default `prepareThreshold=5`), so the same `SELECT lst FROM T WHERE id = ?` returns `[1, 2, 3]` five times and then throws `java.nio.BufferUnderflowException` on every execution from the 6th on. With `binaryTransfer=false` all seven executions return `[1, 2, 3]`. Embedded, the value is `[1, 2, 3]`.

[`PostgresType.serializeAsBinary`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/postgresw/src/main/java/com/arcadedb/postgres/PostgresType.java#L895-L897) falls back to `serializeAsText` for every type it has no binary case for, with the comment "Strings, JSON, and arrays do not have a separate binary representation: their wire format is identical to text for our purposes". That holds for `text`, `varchar`, and `json`, but not for arrays: the binary format of an array is a header (dimensions, null flag, element OID, length and lower bound per dimension) followed by length-prefixed binary elements.

**Repro**

```bash
javac -cp 'lib/*' -d cls PgListBinary.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' PgListBinary /tmp/PgListBinary-root
```

`lib/` holds the server's jars (engine, network, server, the Postgres plugin `arcadedb-postgresw`, and their dependencies) and the PostgreSQL JDBC driver 42.7.13. The program starts the server in-process with the Postgres plugin and connects with the JDBC driver at its default settings. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:PgListBinary}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:PgListBinary}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21). On main `417314c18` (2026-09-17) and 26.9.1 this program's 6th execution fails earlier, with `java.util.NoSuchElementException` with or without `binaryTransfer=false` (that is #8244, fixed after `417314c18`), so it cannot show the array defect there. The same program with `prepareThreshold=-1` (binary results from the first execution) and one execution per connection gets `java.nio.BufferUnderflowException` on its first execution on `cecb369df9`, `417314c18`, and 26.9.1, and `[1, 2, 3]` with `binaryTransfer=false`, so all three are affected.

**Expected:** every execution returns `[1, 2, 3]`, as the first five do and as embedded does, because the plugin writes an array column in the binary array format when the client asks for binary.
