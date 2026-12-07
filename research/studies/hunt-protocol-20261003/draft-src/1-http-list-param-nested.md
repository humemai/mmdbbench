Title: HTTP: a JSON array parameter written to a declared LIST property is stored as a one-element list holding the array, so [1,2,3] becomes [[1,2,3]] and lst.size() is 1

Through `POST /api/v1/command`, a named parameter whose value is a JSON array of numbers is stored in a property declared `LIST` as a list with a single element, and that element is a Java `long[]` (every number is an integer) or a `float[]` (any number has a fraction). `INSERT INTO T SET lst = :v` with `"v": [1,2,3]` stores `[[1,2,3]]`, and `lst.size()` is 1. The same statement run embedded with `List.of(1, 2, 3)` as the parameter stores `[1, 2, 3]`, and `lst.size()` is 3. On an undeclared property the HTTP value is stored as the primitive array itself (`ARRAY_OF_LONGS` or `ARRAY_OF_FLOATS`) instead of a `LIST`.

The cause looks like two steps. [`PostCommandHandler`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/handler/PostCommandHandler.java#L210) parses the request with `json.toMap(true)`, which turns every all-numeric JSON array in `params` into a primitive `long[]` or `float[]` ([`JSONArray.toPrimitiveNumericArrayOrNull`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/serializer/json/JSONArray.java#L139), the vector fast path from #3864 and #4148). Then [`Type.convert`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/schema/Type.java#L754) wraps any value that is not a `Collection` in a singleton list when the target is a `LIST`, so the whole array becomes the one element.

A client that sends a list of numbers as a JSON parameter gets a different shape back than it wrote: `[[1,2,3]]` on the next read, with the whole array as the list's only element.

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpListParam.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpListParam /tmp/HttpListParam-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpListParam}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:HttpListParam}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** the HTTP parameter is stored as embedded stores it: `[1, 2, 3]` with `lst.size()` 3, and `[1.5, 2.5]` with size 2. The elements of a JSON array parameter become the elements of the list, and an undeclared property gets a `LIST`, as it does for the same value written embedded.
