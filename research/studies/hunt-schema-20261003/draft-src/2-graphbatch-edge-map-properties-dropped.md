Title: GraphBatch.newEdge(from, type, to, Map) creates the edge without the map's properties, with no error, while Vertex.newEdge(type, to, Map) stores them

`Vertex.newEdge()` takes its properties either as name/value pairs or as a single `Map`, and `GraphBatch.newEdge()` takes the same varargs and already treats an empty `Map` as "no properties" (#8934). A non-empty `Map` is dropped without an error: in the repro, `Vertex.newEdge("E", to, Map)` stores `{weight=5, label=x}` and `GraphBatch.newEdge(from, "E", to, Map)` stores `{}`. When the same batch also holds an edge of a second type, the map's properties are stored.

`newEdge()` keeps the varargs as they were passed ([GraphBatch.java#L761-L769](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L761-L769)). The bulk serializer reads them as name/value pairs, `props.length / 2` of them ([#L1103-L1112](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1103-L1112)), which is zero for a one-element array that holds a `Map`, so the record is written with no properties. When the edges of one flush span more than one bucket, each edge is created through `GraphEngine.setProperties()` instead ([#L1351-L1365](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphBatch.java#L1351-L1365)), which reads a single `Map` as the properties ([GraphEngine.java#L2320-L2326](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/graph/GraphEngine.java#L2320-L2326)). That is why the result depends on what else is in the batch.

Related: #8934 (fixed) made `GraphBatch.newEdge()` accept an empty `Map` on a LIGHTWEIGHT type; #6061 (fixed) was a `Map` property value in `RemoteGraphBatch`. Neither covers a `Map` holding the properties.

**Repro**

```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp "lib/*" GraphBatchEdgeMapProperties.java
java -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "lib/*:." GraphBatchEdgeMapProperties ./db
```

```java
{{CODE:GraphBatchEdgeMapProperties}}
```

**Output** on main `cecb369df9` (the engine jar's build stamp is `04bb03ebec`, the newest commit in it that is not a merge), Temurin 25.0.4 with `-XX:+UseCompactObjectHeaders`. Temurin 21.0.12 printed the same lines apart from the Java version on the first line.

```
{{OUT:GraphBatchEdgeMapProperties}}
```

**Versions affected:** main `cecb369df9` on Temurin 25 and 21, main `417314c18` (2026-09-17), and 26.9.1 print the same lines. On 26.9.1 the property-less record also trips #7448 when it is read: `SEVER [BinarySerializer] Possible corrupted record #4:2048, returning 0 properties read so far` with `SerializationException: ... properties=0 do not fit in the -1 header bytes`.

**Expected:** `GraphBatch.newEdge()` stores the properties of a `Map` the way `Vertex.newEdge()` does, whatever else the batch holds, or refuses a `Map` it does not support. It never drops them without a word.
