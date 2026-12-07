Title: GraphBatch.newEdge() writes a null for a declared edge property as a type tag with no value, so the edge reads back weight=-1 or since=2, or is logged as corrupted (also through POST /api/v1/batch)

When an edge type declares a property and `GraphBatch.newEdge()` is given `null` for it, the stored edge does not hold null. The repro creates the same three edges through `Vertex.newEdge()` and through `GraphBatch.newEdge()`. `Vertex.newEdge()` stores `weight=null`, `since=null`, and `label=null`. `GraphBatch.newEdge()` stores edges that read back `weight=-1` (the edge where `note=hello` follows it), `since=2` (where `weight=7` follows it), and `label=null`, and reading that last edge logs `SEVER [BinarySerializer] Possible corrupted record #4:2050` with a `java.nio.BufferUnderflowException`. When the batch also holds an edge of a second type, the same three edges are stored correctly.

The batch path that serializes edges itself takes the type tag of a declared property from the schema ([GraphBatch.java#L1126-L1136](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1126-L1136)), writes the tag, and then writes no bytes for a null value ([#L1210-L1218](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1210-L1218), [#L1239-L1241](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1239-L1241)), so the reader takes the bytes that follow as the value, or runs past the end of the record. An undeclared property gets its tag from the value (`BinaryTypes.getTypeFromValue`), which is the null tag for null. When the edges of one flush span more than one bucket, the serialized buffers are discarded and each edge is created through `MutableEdge` instead ([#L1351-L1365](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1351-L1365)), which is the path the mixed batch takes.

The HTTP batch endpoint reaches the same method: `PostBatchHandler` passes the properties of a JSONL edge line to `GraphBatch.newEdge()` as they were parsed ([PostBatchHandler.java#L1784](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/handler/PostBatchHandler.java#L1784), [BatchRecord.java#L67-L79](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/handler/batch/BatchRecord.java#L67-L79)). The second repro posts `{"@type":"edge","@class":"E","@from":"a","@to":"b","name":"x","weight":null,"note":"hello"}` to `/api/v1/batch/repro`, and the edge reads back `weight=-1`. (Its other two lines belong to a separate report on the same path: a SHORT is wrapped and a MANDATORY property is not enforced.)

Related: #7448 (fixed) was the header offset of property-less GraphBatch edges; #4142 (fixed) was DATETIME parsing of edge properties in `/batch`; #6061 (fixed) was a Map value in `RemoteGraphBatch`. None of them is about a null value.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies; the second repro also needs arcadedb-server and arcadedb-network
javac -cp "lib/*" GraphBatchNullEdgeProperty.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." GraphBatchNullEdgeProperty ./db
```

```java
{{CODE:GraphBatchNullEdgeProperty}}
```

```java
{{CODE:HttpBatchEdgeProperties}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:GraphBatchNullEdgeProperty}}
```

Logged while the `GraphBatch.newEdge():` edges were read:

```
{{LOG:GraphBatchNullEdgeProperty:Possible corrupted record:2}}
```

```
{{OUT:HttpBatchEdgeProperties}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines for both repros, and each logs the same `Possible corrupted record #4:2050` line.

**Expected:** a null for a declared edge property is stored as null, as `Vertex.newEdge()` and the mixed batch store it, or the property is left out. No record is written with a type tag and no value.
