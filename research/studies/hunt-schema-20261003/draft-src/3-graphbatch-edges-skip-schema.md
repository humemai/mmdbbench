Title: GraphBatch.newEdge() writes edge properties without the schema's conversion and constraints: SHORT 40000 is stored as -25536, a MANDATORY property can be missing, MIN and REGEXP are not checked, DEFAULT is not applied, and a BYTE property refuses 12

`Vertex.newEdge()` converts each edge property to its declared type and validates the record against the property's constraints. `GraphBatch.newEdge()` does neither when all the edges of a flush are of one type. With the same arguments, the repro gets:

| declared `p` | value | `Vertex.newEdge()` | `GraphBatch.newEdge()` |
|---|---|---|---|
| `SHORT` | `40000` | refused | `p = -25536` |
| `INTEGER` | `3000000000L` | refused | `p = -1294967296` |
| `BYTE` | `12` | `p = 12` | `ClassCastException` |
| `DATETIME_MICROS` | `1791000000000L` | `p = 2026-10-03T04:00` | `p = 1970-01-21T17:30` |
| `STRING (mandatory true)` | not set | refused | accepted, `p` absent |
| `INTEGER (min 10)` | `5` | refused | `p = 5` |
| `STRING (regexp '[a-z]+')` | `"ABC"` | refused | `p = ABC` |
| `STRING (default 'dflt')` | not set | `p = dflt` | `p` absent |

When the batch also holds an edge of a second type, every row but BYTE answers as `Vertex.newEdge()` does. The HTTP batch endpoint behaves like the single-type batch: a JSONL edge line with `"small":40000` on a `SHORT` property is stored as `small=-25536`, and a line without the MANDATORY `name` is accepted.

For a declared property, the bulk path takes only the binary type from the schema ([GraphBatch.java#L1126-L1136](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1126-L1136)) and casts the raw value to it ([#L1239-L1278](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1239-L1278)): `((Number) value).shortValue()` wraps, and `(Byte) value` throws for an `Integer`. The buffers go to `LocalBucket.createRecordsBulk()` ([#L1331](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1331)), so neither the property's conversion nor the document validation nor the defaults run. The buffers are serialized for every edge before the bucket check ([#L1296-L1316](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1296-L1316)), which is why the `BYTE` cast fails in the mixed batch too, although that batch then creates its edges through `MutableEdge` ([#L1351-L1365](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1351-L1365)). The [schema documentation](https://docs.arcadedb.com/arcadedb/concepts/schema.html) says "For declared properties, all writes are validated against the property's type and constraints"; the [GraphBatch page](https://docs.arcadedb.com/arcadedb/reference/java-api/java-batch-importer.html) says the property edge path "bypasses per-record overhead" and nothing about bypassing the schema.

Related: #4113 (fixed) was the UNIQUE index ignored by `RemoteGraphBatch` edges, which is why this path now updates indexes; #5905 (fixed) stopped INTEGER, SHORT, and BYTE from wrapping on the other write paths; #4142 (fixed) was DATETIME string parsing for `/batch` edges. The conversion and the other constraints are not covered by any of them. A null in a declared property on this path is a separate report.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies; the HTTP repro also needs arcadedb-server and arcadedb-network
javac -cp "lib/*" GraphBatchEdgeSkipsSchema.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." GraphBatchEdgeSkipsSchema ./db
```

```java
{{CODE:GraphBatchEdgeSkipsSchema}}
```

```java
{{CODE:HttpBatchEdgeProperties}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:GraphBatchEdgeSkipsSchema}}
```

```
{{OUT:HttpBatchEdgeProperties}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines for both repros.

**Expected:** an edge written through `GraphBatch.newEdge()` (and so through `POST /api/v1/batch`) gets the same conversion, validation, and defaults as one written through `Vertex.newEdge()`, whatever else is in the batch: 40000 and 3000000000 refused for SHORT and INTEGER, 12 stored in a BYTE, the number read as milliseconds for DATETIME_MICROS, the missing MANDATORY property, MIN, and REGEXP violations refused, and the DEFAULT applied.
