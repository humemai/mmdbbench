Title: HTTP: a params array or list parameter that holds any number with a fraction is converted to float32, so positional parameter 123456789 is stored as 123456792, 1e300 as Infinity, and a lookup with the same parameters returns other rows than embedded

When `params` in a `POST /api/v1/command` or `/api/v1/query` body is a JSON array (the positional form the handler accepts), and any element has a decimal point or an exponent, every parameter in it is converted to a Java `Float`. `INSERT INTO T SET id = ?, i = ?, d = ?, u = ?` with `[2, 123456789, 3.141592653589793, 1e300]` stores `id` as `Float` 2.0, `i` (declared `INTEGER`) as 123456792, `d` (declared `DOUBLE`) as 3.1415927, and `u` (undeclared) as `Float` Infinity. The same statement run embedded with the same four values stores 123456789, 3.141592653589793, and 1.0E300. `SELECT id FROM T WHERE i = ? AND d > ?` with `[123456789, 3.0]` returns `[1]` embedded, and over HTTP it returns `[]` on main and `[1, 2.0]` on 26.9.1.

A named parameter whose value is a JSON array of numbers with a fraction is converted the same way: `"v": [0.1, 3.141592653589793]` is stored as `ARRAY_OF_FLOATS` `[0.1, 3.1415927]`, where the embedded `List.of(0.1, 3.141592653589793)` is stored as a `LIST` with both doubles intact. Any list parameter with a fractional element is narrowed to float precision, whether or not the query uses it as a vector.

[`PostCommandHandler`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/handler/PostCommandHandler.java#L210) parses the whole request with `json.toMap(true)`, and [`JSONArray.toPrimitiveNumericArrayOrNull`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONArray.java#L139) turns any all-numeric array with one non-integer element into a `float[]`. That is the fast path for vector embeddings (#3864), and #4148 kept integer-only arrays exact by sending them to `long[]`. The positional `params` array goes through the same conversion, so a single fractional parameter narrows every other parameter of the statement with it. The HTTP reference mentions the float32 round trip only for vectors, in the section on the `$bytes` and `$int8` markers. It describes `params` as a map, and the driver pages key positional parameters `"0"`, `"1"`, ...; that map form is not affected, because each of its values is a scalar.

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpFloatParams.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpFloatParams /tmp/HttpFloatParams-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpFloatParams}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:HttpFloatParams}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21) and main `417314c18` (2026-09-17) print the same lines. 26.9.1 stores the same narrowed values, and its HTTP lookup returns `"result":[{"id":1},{"id":2.0}]`: the float parameter 1.2345679E8 matches both stored integers there, and neither of them on main, where a `FLOAT` compares by its shortest decimal (123456790).

**Expected:** an HTTP parameter keeps the value and type the JSON number has, as it does in the map form: 123456789 stays an integer, 3.141592653589793 and 1e300 stay doubles, the lookup returns `[1]` as embedded does, and a list of doubles is stored as a list of doubles. If the `float[]` fast path is kept for vectors, applying it only where the value is used as a vector (or only to the elements of a named list parameter, never to the positional `params` array itself) would keep the rest exact.
