Title: Bolt: the numeric id in a Node structure is not the value id(n) returns (bucketId << 48 against << 47), so MATCH (m) WHERE id(m) = node.id() finds no node or a different one

The Bolt plugin encodes a record's numeric id as `bucketId << 48 | position`, while openCypher's `id(n)` encodes it as `bucketId << 47 | position` (the default `arcadedb.opencypher.idBucketBits` of 16 leaves 47 bits for the position). The id a driver reads from a returned node (`Node.id()` in the Java driver) is therefore twice the `id(n)` of the same node, and passing it back as a parameter looks up another RID: bucket `2 * bucketId`. In the repro, node `a` is `#3:0` with `id(n)` 422212465065984, its `Node.id()` is 844424930131968, and `MATCH (m) WHERE id(m) = $id` with that value returns node `b` (`#6:0`). For `b`, the same lookup returns nothing. Embedded, `id(n)` is 422212465065984 for `a` and 844424930131968 for `b`, the values the `id(n)` column also shows over Bolt.

The two encodings are [`BoltStructureMapper.ridToId`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/bolt/src/main/java/com/arcadedb/bolt/structure/BoltStructureMapper.java#L373-L391) and [`IdFunction.encodeRidAsLong`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/engine/src/main/java/com/arcadedb/function/graph/IdFunction.java#L69-L89). The relationship structures use `ridToId` for their own id and their start and end node ids too. `Node.id()` is deprecated in the 5.x and 6.x drivers in favor of `elementId()`, which works here (it is the RID), but the numeric id is the only id a 4.x driver has, and the Bolt compatibility page certifies the Java driver 4.4.x.

**Repro**

```bash
javac -cp 'lib/*' -d cls BoltNodeId.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' BoltNodeId /tmp/BoltNodeId-root
```

`lib/` holds the server's jars (engine, network, server, the Bolt plugin `arcadedb-bolt`, and their dependencies) and the Neo4j Java driver 6.3.0 with its dependencies. The program starts the server in-process with the Bolt plugin. Two one-bucket document types are created first only so that the two vertex types get buckets 3 and 6. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:BoltNodeId}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:BoltNodeId}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** the numeric id in a Bolt node or relationship structure is the value `id(n)` or `id(r)` returns for it, so `MATCH (m) WHERE id(m) = $id` with it finds that node: `a` for `a`'s id, `b` for `b`'s. Using `IdFunction.encodeRidAsLong` in `ridToId` would also make it follow `arcadedb.opencypher.idBucketBits`.
