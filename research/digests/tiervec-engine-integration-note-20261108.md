# tiervec engine integration design note (2026-11-08)

Private notes, never push. Read-only source study of ArcadeDB at commit a3a5d12457 (26.11.1, per the task; I did not check that the commit carries the tag). No Java, no build, no web fetch, nothing posted. Cap was 40 tool calls.

Reading marks used below:

- `[src]` = read in this pass from the a3a5d12457 tree, with file and line. Paths are under `engine/src/main/java/com/arcadedb/` unless a module is named. Abbreviations: `LVI` = `index/vector/LSMVectorIndex.java` (15,063 lines per LC), `TIC` = `database/TransactionIndexContext.java`, `TC` = `database/TransactionContext.java`, `TM` = `engine/TransactionManager.java`, `GC` = `GlobalConfiguration.java`, `LS` = `schema/LocalSchema.java`.
- `[LC]` = taken from `research/engine-vector-lifecycle-20261107.md` and not re-read here.
- `[file]` = a figure read from one of our result files (path given).
- `[inf]` = my inference from lines I read; not proved by a test.

Scope notes already cover criteria 1 to 10 (`research/tiervec-scope-now-next-later-20261108.md`) and the vector lifecycle (LC). This note adds the index seam, the commit path, the file machinery for backup and HA, and the proposal. Nothing from LC is repeated except where a line number is needed.

## 0. The answer in short

- The seam that exists today is thin and closed. `Schema.INDEX_TYPE` is an enum of six values (`schema/Schema.java:560-561`). `IndexFactory` is a string map, but `createIndex` looks the handler up by the builder's enum name (`index/IndexFactory.java:35`), the factory field in `LocalSchema` has package scope (`LS:214`), and it is filled in the constructor (`LS:586-591`). There is no public way to register an index kind from outside the engine.
- Every vector query door ends in one method on the concrete class: `LVI:10708` `findNeighbors(float[] q, int k, int efSearch, int rerankOversample, Set<RID> allowedRIDs, WorkGuard guard)` returning `List<Pair<RID, Float>>`. SQL `vector.neighbors`, the Cypher procedure and the fluent select share it (javadoc `LVI:10695-10697`). `vector.fuse` and `hybrid_search` sit above it and never touch an index.
- Commit visibility is carried by generic engine machinery, not by the vector index: the transaction queues entries on `TransactionIndexContext`, commit replays them through `putReplay` and `removeReplay`, and the in-transaction read is a vector-specific overlay. A tier that lives behind `LSMVectorIndex` inherits all of it. A new index type has to re-implement the overlay.
- The cheapest honest plug is a provider behind LSM_VECTOR's search and rebuild paths, with tier segments treated as node-local derived files exactly like `.vecgraph` (`engine/NodeLocalFiles.java:43-52`). Option ranking in section 6.

## 1. The seam

### 1.1 How an index type is registered and created

| step | what | where |
|---|---|---|
| kind list | closed enum `LSM_TREE, FULL_TEXT, LSM_VECTOR, LSM_SPARSE_VECTOR, GEOSPATIAL, HASH` | `schema/Schema.java:560-561` [src] |
| factory | `Map<String, IndexFactoryHandler>`; `register(String, handler)`; `createIndex(builder)` uses `builder.getIndexType().name()` and throws `IllegalArgumentException("Cannot create index of type ...")` if absent | `index/IndexFactory.java:28-42` [src] |
| handler | one method `IndexInternal create(IndexBuilder<? extends Index>)` | `index/IndexFactoryHandler.java:25-27` [src] |
| registration | six `indexFactory.register(INDEX_TYPE.X.name(), new ...Handler())` calls in the `LocalSchema` constructor; field `final IndexFactory indexFactory` has no modifier, so package-private | `LS:214`, `LS:586-591` [src]; no other use of the field in `LS` than 214, 586-591, 6587 (grep) |
| page component factory | `componentFactory.registerComponent(ext, handler)` per file extension, same constructor; the vector graph file is deliberately NOT registered ("a sub-component discovered by its parent") | `LS:575-584` [src] |
| creation | `createBucketIndex` (protected) builds an `IndexBuilder`, calls `indexFactory.createIndex(builder)`, then `registerFile(index.getComponent())`, `publishIndexDuringLoad`, `database.getTransactionManager().indexRegistered(indexName)`, and `index.build(batchSize, callback)` | `LS:6551`, `LS:6587`, `LS:6598-6626` [src] |
| SQL keyword | `CREATE INDEX ... <type>`: the parser lists `UNIQUE, NOTUNIQUE, FULL_TEXT, LSM_VECTOR, LSM_SPARSE_VECTOR, GEOSPATIAL, UNIQUE_HASH, NOTUNIQUE_HASH` and switches on the name | `query/sql/parser/CreateIndexStatement.java:105-116` [src] |
| LSM_VECTOR handler | validates `dimensions` (or `sizeOnFirstVector`), encoding against property type, then `new LSMVectorIndex(db, name, filePath, READ_WRITE, pageSize, metadata.copy(...))` | `LVI:1245-1303` [src] |
| reopen, files | the open-time scan only registers files whose extension is in a closed set; `lsmvecidx` and `vecgraph` are in it | `database/LocalDatabase.java:229-244`, used at 260 and 4525 [src]; `LSMVectorIndex.FILE_EXT = "lsmvecidx"` `LVI:159` [src] |
| reopen, component | `createOnLoad`: a `.vcidx` path becomes `LSMVectorIndexCompacted`, anything else `new LSMVectorIndex(...).mutable` | `LVI:1306-1317` [src] |
| reopen, schema.json | the load loop reads `"type"`; FULL_TEXT, GEOSPATIAL and LSM_SPARSE_VECTOR re-wrap the underlying LSM_TREE index; ANY other value that differs from the loaded index's type is logged "is different from definition ... Ignoring it" and parked as an orphan | `LS:4678-4722` [src] |

So a new kind that is not one of the six is not creatable (enum), not registrable (package field), not reopenable (closed switch), and not a recognised file (closed extension set), without engine edits at four places. [inf: that is four closed lists, I did not try to compile a plugin.]

### 1.2 Where LSM_VECTOR sits: the classes of `index/vector`

Roles marked "read" come from a javadoc or code I read; "name only" is a guess from the file name.

| class | role | basis |
|---|---|---|
| `LSMVectorIndex` | the whole index: `implements Index, IndexInternal` (`LVI:158`); owns put, remove, search, graph build, rebuild, compaction, persistence, locks, delta buffer | read |
| `LSMVectorIndexMutable` | `extends PaginatedComponent`; the data file with the vectors and tombstones, extension `lsmvecidx` | read (class decl at line 38, `FILE_EXT` at 39) |
| `LSMVectorIndexCompacted` | `extends PaginatedComponent`; extension `vcidx`; result of compaction (full graph rebuild plus sequential copy, LC) | read (class decl 50-51) |
| `LSMVectorIndexGraphFile` | `extends PaginatedComponent`; extension `vecgraph`; the jvector graph, written with the WAL off after a build (LC 4561-4640) | read (58-59) |
| `LSMVectorIndexGraphManifest`, `...OrdinalMapFile`, `...PQFile`, `...GraphSideFiles` | plain side files `.vecgraphfp`, `.vecordmap`, `.vecpq`, not page components; vouch for the graph; `GraphSideFiles.capture` is used by backup | read (`NodeLocalFiles.java:43-52`, `FullBackupFormat.java:291, 416-440`) |
| `VectorLocationIndex` | in-memory id to (file offset, RID) map, chunked arrays, tombstone bitset, reverse RID index; ids are monotonic, an update tombstones the id it supersedes | read (javadoc 39-78, `RidIndex` 326-343) |
| `TransactionVectorOverlay` | what one open transaction wrote and has not committed, in a form the search can merge (issue #7378) | read (javadoc 42-75; `open(DatabaseInternal, IndexInternal, ...)` at line 124, `augment` at 327) |
| `VectorIndexReplayUndo` | the journal `LSMVectorIndex` hands to the transaction so a rollback can take back what the replay published | read (`IndexReplayConclusion.java:39-41`, `LVI:11300-11306`) |
| `LSMVectorIndexMetrics` | package-private counters (search, insert, rebuild, compaction, fetch sources, latency) | read (`LSMVectorIndexMetrics.java:24-33`) |
| `VectorHeapBudget` | package-private static heap helpers (`maxHeapBytes` 86, `liveHeapBytes` 97) | read (lines 65-141) |
| `ComparableVector` | wrapper that makes a `float[]` a key for the transaction's ordered map | read (`LVI:11237, 11283`) |
| `PredicateRidSet` | `interface PredicateRidSet extends Set<RID>`, the lazy allow-list type; implemented by `function/sql/vector/RecordPredicateRidSet.java:117` | read (43; 117) |
| `LiveVectorBitsFilter`, `GraphSearcherPool` | dead-ordinal filter in the walk, searcher pool | [LC] |
| `ArcadePageVectorValues`, `ArcadePageReaderSupplier`, `ContiguousPage*`, `QuantizedBuild*`, `ProgressTrackingVectorValues`, `FlatVectorCache`, `VectorCache`, `BinaryCodeCache`, `GroupedTopUpPlanner`, `GroupAdmissionState`, `ScoredCandidateCursor`, `SimpleFileIndexWriter`, `LSMVectorIndexPageParser`, `VectorEncoding` | jvector value suppliers, caches, grouped search, page IO | name only |

My `ls-tree` listing was cut at 120 lines, so classes after `VectorLocationIndex` in alphabetical order (for example `VectorQuantizationType`, `VectorUtils`, `WorkGuard` are referenced elsewhere) are not in the table.

### 1.3 The minimal interface a new vector index must satisfy

To be created and driven by the engine, an implementation must satisfy `Index` and `IndexInternal` [src]:

- `Index` (`index/Index.java:34-131`): `get(Object[])` 42, `get(Object[], int)` 47, `put(Object[], RID[])` 55, `remove(Object[])` 62, `remove(Object[], Identifiable)` 67, `countEntries` 79, `getType` 81 (returns the closed enum), `getTypeName` 83, `getPropertyNames` 90, `getName` 111, `getNullStrategy`/`setNullStrategy` 113/115, `isUnique` 117, `getAssociatedBucketId` 119, `supportsOrderedIterations` 121, `isAutomatic` 131.
- `IndexInternal` abstract methods (`index/IndexInternal.java`): `build(int, boolean, BuildIndexCallback)` 57, `compact` 131, `getMetadata` 133, both `setMetadata` 135/137, `setStatus` 139, `close` 260, `drop` 262, `getStats` 264, `getFileId` 266, `getComponent` 268, `getKeyTypes` 270, `getBinaryKeyTypes` 272, `getFileIds` 274, `setTypeIndex`/`getTypeIndex` 276/278, `getPageSize` 280, `isCompacting` 314, `isValid` 331, `scheduleCompaction` 333, `getMostRecentFileName` 335, `toJSON` 337, `getAssociatedIndex` 339, `updateTypeName` 341.
- Defaults that matter for a tier: `putReplay` 351 and `removeReplay` 360 (the commit entry points), `isTransactionKeyOrderRequired` 383 (default true, `LVI` does not override it: no hit in a grep, so vector entries ride the ordered map keyed by `ComparableVector`), `flush` 141, `checkIntegrity` 173, `releaseBackgroundResources` 187, `onSuperseded` 201, `isWarm`/`warmUp` 210/219, `suspendBackgroundMaintenance`/`resumeBackgroundMaintenance` 237/247 (bulk-load hold-off, no-op by default), `isAwaitingFill` 321, `isResultApproximate` 398.
- Not enough to be searchable. The query layer casts to the concrete class (section 1.4). A tier index would need either to BE an `LSMVectorIndex` internally (provider option) or the consumers need an extracted interface for `findNeighbors`, `findNeighborsFromVectorGrouped`, `findNeighborsFromVectorForGroups`, `hasLiveVector` and the metadata getters.

The generic transaction hook for non-transactional state is `index/IndexReplayConclusion.java`: `undoIndexReplay()` (64) and default `publishIndexReplay()` (75); `LSMVectorIndex` uses the eager shape, `LSMSparseVectorIndex` the lazy shape (doc 39-47). Registered per index per transaction through `TC:3963-3973` [src].

### 1.4 How the SQL, Cypher and hybrid layers reach the index

| surface | class | what it calls | lines |
|---|---|---|---|
| SQL `vector.neighbors` | `function/sql/vector/SQLFunctionVectorNeighbors.java` | resolves the index spec (a `TypeIndex`, or a logical multi-type index through `MultiTypeIndexes`), collects bucket sub-indexes with `VectorUtils.collectSubIndexesOnce(bucketIndexes, LSMVectorIndex.class, ...)`, then `lsmIndex.findNeighbors(queryVector, fetchK, efSearch, rerank, allowedRIDs, guard)`; grouped: `findNeighborsFromVectorGrouped`, top-up `findNeighborsFromVectorForGroups` | NAME 68; resolve 156-195; cast 201-206, 232; search 343-376 [src] |
| row shape | same class | emits RID plus `distance` (lower is better), merges across bucket indexes sorted ascending, stops at `limit`, drops RIDs whose record is gone (issue #3717), and can skip the record read when `hasLiveVector(rid)` says the index still holds it (issue #10973) | 395-432, 467-516 [src]; `LVI:11160-11162` [src] |
| allow-list | same class | `parsePreFilter(opts.getList("filter"), opts.get("where"), NAME, context)` yields a `Set<RID>`; `RecordPredicateRidSet` is lazy | 108-123 [src]; `function/sql/vector/RecordPredicateRidSet.java:66, 117` [src] |
| `$score` | `function/sql/vector/SQLFunctionVectorAbstract.java` | reads `score`, then `$score`, else flips `distance`, so rows from `vector.neighbors`, sparse and full-text compose | 451-475 [src]; `$score` is SET by the full-text functions, `function/sql/text/FullTextFunctionSearch.java:98-125` [src] |
| `vector.fuse` | `function/sql/vector/SQLFunctionVectorFuse.java` | works on rows (RRF, DBSF, LINEAR), no index access | NAME 71; doc 55-64 [src] |
| `hybrid_search` | `query/search/HybridSearch.java`, `query/search/VectorLeg.java` | builds SQL and runs it through the SQL engine; the dense leg is `SELECT FROM (SELECT expand(`vector.neighbors`(:indexName, :queryVector, :candidateLimit, :options)))`; fusion is `vector.fuse` "never re-implemented here"; `VectorLeg.describe` does `instanceof LSMVectorIndex denseIndex` | `HybridSearch.java:59, 90, 525-538`; `VectorLeg.java:149-167, 267-269` [src] |
| Cypher | `query/opencypher/procedures/db/DbIndexVectorQueryNodes.java` | `lsmIndex.findNeighbors(queryVector, fetchK, -1, -1, allowedRIDs, guard)` | 171, 228-231 [src] |
| fluent select | `query/select/SelectVectorBuilder.java` | refers to `LSMVectorIndex.DEFAULT_APPROXIMATE_RERANK_OVERSAMPLE`; the select executor also references the class | 52-57 [src] |

Count of direct references: 41 files outside `LSMVectorIndex.java` mention the concrete class (`git grep -l '\bLSMVectorIndex\b'` over `*/src/main/*`); 24 of them are outside `index/vector` and `index/sparsevector`; the query-layer and import consumers are `SQLFunctionVectorNeighbors`, `ScoredRecordRow`, `DbIndexVectorQueryNodes`, `CypherSchemaCommands`, `OpenCypherQueryEngine`, `VectorLeg`, `SelectExecutor`, `SelectVectorBuilder`, `CreateIndexStatement`, `RebuildIndexStatement`, and in the `integration` module `JsonlImporterFormat` and `GraphImporter` (12 files) [src, scripted].

The contract a tier must honour on the search side, read from these call sites:

- Input: `float[] q`, `k`, optional `efSearch` and `rerankOversample` (negative means use the index's own), `Set<RID> allowedRIDs` that may be a lazy predicate set (its `contains` can cost), a `WorkGuard` (deadline and cancel).
- Output: `(RID, distance)` pairs, distance ascending, no duplicates required (the SQL layer dedups with `RidHashSet`, 395-419), RIDs may be stale (the SQL layer re-reads the record and skips a missing one, 424-431).

## 2. Commit visibility

### 2.1 How an index update reaches the index inside a transaction

1. `LSMVectorIndex.put(keys, rids)` inside a user transaction does not touch the index: after `checkIdAllocatorIsComplete()` (refused early so the failure comes at save time, issue #9892) it calls `getDatabase().getTransaction().addIndexOperation(this, ADD, new Object[]{ new ComparableVector(vector) }, rid)` (`LVI:11272-11283` [src]). `remove` queues a REMOVE with `removalKey(keys)` (`LVI:11930-11935` [src]); per the overlay javadoc that key is a zero-vector placeholder and the RID is the identity (`TransactionVectorOverlay.java:67-71` [src]).
2. `TransactionContext.addIndexOperation` hands it to `indexChanges.addIndexKeyLock(index, operation, keys, rid)` (`TC:4058` [src]). `TransactionIndexContext` holds either an ordered per-index `TreeMap` or, for indexes that return false from `isTransactionKeyOrderRequired`, an append-only lane (`TIC:46-54`; `IndexInternal.java:364-382` [src]). The vector index uses the ordered map (default).
3. The document layer drives it: delete calls `index.remove(keyValues, rid)` (`database/DocumentIndexer.java:835, 897, 908` [src]), an update calls `index.remove(oldKeyValues, rid)` then `index.put(newKeyValues, new RID[]{rid})` (`DocumentIndexer.java:750-751`, inside `updateDocument` at 682 [src]), with a content-aware equality test so an unchanged `float[]` writes nothing (comment at `DocumentIndexer.java:552` [src]).
4. At commit, `TC.commit1stPhase` calls `indexChanges.commit()` (`TC:3386` [src]). `TIC.commit` (497-537) replays, in this order: the append-only lanes; then in the ordered lanes every REMOVE through `index.removeReplay(key.keyValues, key.rid)` (513, 528), the replaced `oldRid` (531, 534); then a second pass for the ADDs (539 onward), which "can skip a RID whose last entry is a REMOVE" because that tombstone already happened [src].
5. `LSMVectorIndex.putReplay` (11212) re-enters `put(..., replay=true)`: under `lock.writeLock()` it opens the undo journal (11300), `allocateVectorId()` (11302), `persistVectorWithLocation(id, rid, vector)` which writes the vector to the index's data pages (11309), `queueDeltaEntry(new DeltaVectorEntry(id, rid, vf))` (11317), flips the graph to MUTABLE (11319-11323), bumps `mutationsSinceSerialize` (11326), and arms the inactivity rebuild outside the lock (11334) [src]. The comment at 11313-11316 says graph inserts are skipped on purpose (issue #3864); the delta scan gives freshness.
6. The page writes of step 5 belong to the transaction's own mutable pages, so they go through the normal commit and WAL. The WAL record is page-level, not an index operation. The graph file is the exception: written in chunked transactions with the WAL off (`setUseWALForThisTransaction`, `TC:252-263` defines the override; the use at `LVI` 4561-4640 is [LC]).
7. Replay runs BEFORE the page versions are validated (`TC:162-170` [src], `IndexReplayConclusion.java:25-28` [src]). `LSMVectorIndex` therefore publishes eagerly and returns a journal; a rollback calls `undoIndexReplay()` (`TC:1276, 3929, 3996-4010`), and every other conclusion reaches `reset()` which calls `publishIndexReplay()` (`TC:4039-4048, 4140`) [src]. Both run on the transaction's thread while it still holds its file locks (`IndexReplayConclusion.java:51-53` [src]).

### 2.2 What a reader sees before commit

- Another transaction or session: nothing. Until step 5 the entry lives only in the writer's `TransactionIndexContext`, and the index's `deltaVectors` and location map are untouched. [inf from steps 1 and 5.]
- The writing transaction: its own rows, through `TransactionVectorOverlay`. `LVI:11137-11143` `transactionOverlay()` calls `TransactionVectorOverlay.open(getDatabase(), this, vts, deltaPayloadCapacity())`; `LVI:11169-11172` `mergedDelta(overlay)` returns the committed volatile `deltaVectors` snapshot, or `overlay.augment(committed)` (drops this transaction's superseded rows, appends its pending rows) [src]. The overlay is "deliberately a model of what `TransactionIndexContext.commit()` would apply, entry for entry": ADD and REPLACE contribute the last vector per RID, REMOVE and a REPLACE's `oldRid` supersede the committed row (`TransactionVectorOverlay.java:54-75` [src]). The same overlay filters the graph walk and feeds the delta scan (`LVI` 9467, 9582 [LC]).
- A window I could not close: replay publishes before MVCC validation (7 above), and `LSMVectorIndex` takes the write lock per operation, not for the whole replay. [inf] A concurrent search between a replay and its undo could in principle see a vector of a transaction that then loses the MVCC check. I found no code that prevents it and no test that shows it. `vcc-A` checks "a rolled-back one visible" (scope note, criterion 4) and is unrun.

### 2.3 Read-your-writes for a new index implementation

- Inside the transaction: the overlay is the pattern, and it is only bound to `IndexInternal` at its `open(...)` signature (`TransactionVectorOverlay.java:124`), but it merges into `LSMVectorIndex`'s own `deltaVectors` and walk filter. A tier behind LSM_VECTOR reuses it unchanged: pending rows are searched exactly with the tail, superseded committed RIDs are masked. A new index type must write its own overlay (the file is 349 lines per LC) and read the lanes of `TransactionIndexContext`.
- After commit: the committed vector must be visible to the next query exactly. For the tier that means the commit replay appends to the tail under one lock and the tail is searched exactly; a seal publishes the new segment list and trims the tail in one volatile write of an immutable view. That is what `TierTests` assert standalone (scope note, criterion 3); inside the engine nothing is tested.
- On a follower, and in crash recovery, the commit replay does not run; instead page images are applied. `TM` page-apply loop: for `LSMVectorIndexMutable` and `LSMVectorIndexCompacted` it calls `mainIndex.applyReplicatedPageUpdate(modifiedPage, !recovery)` (`TM:1838-1853` [src]). `LVI:13911` parses the page, and under the write lock moves the id allocator, location index, delta buffer and mutation counter together; a "new" id is decided against the location index BEFORE publishing; the delta entry carries no payload (`LVI:13880-13896` [src]). In recovery (`fromPeer == false`) only the locations are rebuilt and "the first search reconciles the graph it loads against the pages" (`LVI:13906-13909` [src]). A tier that lives behind LSM_VECTOR keeps that path and must append the same ids to its tail there. A new type with its own pages needs a new branch in that `instanceof` chain in `TM`, which today lists `SparsePostingLog`, `TimeSeriesBucket`, `LSMVectorIndexMutable`, `LSMVectorIndexCompacted` (`TM:1826-1854` [src]).

### 2.4 What happens to an in-flight transaction when a segment swap happens

Three different things are in flight; the engine treats them differently.

| in flight | what the engine does today | basis |
|---|---|---|
| a query | pins `graphIndex` and snapshots `ordinalToVectorId` once and works on those for the whole query; holds the index READ lock through walk and delta scan; the publish takes the WRITE lock, so it waits for the query to leave | `LVI` 9177, 9507-9512, 9488-9646, 4466-4533 [LC] |
| a write transaction that has not committed | unaffected: its rows are in its own `TransactionIndexContext` lanes, not in `deltaVectors`; the overlay reads them per query | overlay javadoc 46-49 [src] |
| a commit replay during a build | the build snapshots a `deltaSnapshotId`; on publish the new delta list keeps only entries with `vectorId >= deltaSnapshotId` (written during the build) plus re-queued unreachable nodes | `LVI:4494-4498, 4516-4519` [src]; mutation counter reduced only by the count present at build start, 4522 [src] |

Why the delta scan exists: graph inserts are skipped in the commit path (issue #3864, `LVI:11313-11316`), so a committed vector is found by an exact linear scan of `deltaVectors` merged into the graph results (`mergeWithDeltaScan`, 8550-8657 [LC]). It is exact for new vectors, costs a term linear in pending writes, and the list is unbounded (`GC` `maxPendingMutations` doc, LC 1540-1554). A tier replaces exactly this pair: the bounded exact tail replaces the delta list and its scan, the atomic segment-list publish replaces the graph and ordinal-map swap.

## 3. Persistence

### 3.1 Where the current index keeps its state

- Vectors and tombstones: the data file `<name>.lsmvecidx`, a `PaginatedComponent` registered with the file manager under one file id; `getFileIds()` returns the mutable id plus the graph file id when a graph exists (`LVI:12185-12192` [src]), which puts the graph file into the commit lock set (comment cites #4937). `getFileId()` is the mutable id (12203). `registerFile(index.getComponent())` at creation (`LS:6598` [src]).
- Compacted copy: `<name>.vcidx`, graph: `.vecgraph` (page components), plus plain side files `.vecgraphfp` (manifest), `.vecordmap`, `.vecpq` (`NodeLocalFiles.java:43-52`, `LVI` extensions [src]). The side files are not registered with the file manager and not in `SUPPORTED_FILE_EXT` (`LocalDatabase.java:229-244`: only `lsmvecidx` and `vecgraph` appear) [src].
- Compaction and rebuild paths, reopen order, what is lost (the unbounded `deltaVectors`): LC sections 2 and 5 (not repeated). One addition from this pass: after a crash or a replicated apply, the delta buffer is repopulated from the pages by `applyReplicatedPageUpdate` (2.3), so the in-memory buffer is not "lost" on a follower, only the payloads and graph are.

### 3.2 What the existing machinery does with files beside the database files

| machinery | what it does with the vector graph | what it does with a plain unregistered file | lines |
|---|---|---|---|
| node-local declaration | `.vecgraph`, `.vecgraphfp`, `.vecordmap`, `.vecpq` are declared node-local: "may two healthy copies differ here?" | an undeclared extra file fails `Issue9638NodeLocalFilesChecksumTest` in `ha-raft` ("fails on a file that is neither shipped by a snapshot nor declared node-local") | `NodeLocalFiles.java:59-61, 84-105` [src]; the test itself not read |
| full backup | archives `.vecgraph` EMPTY (`isArchivedEmpty`); on the snapshot path, a graph whose side files are proved unchanged across t0 goes in WITH its pages and its side files (#9917) | plain files are neither in `FileManager.getFiles()` nor in the page snapshot window, so a backup misses them unless listed explicitly | `integration/.../FullBackupFormat.java:291, 416-440` [src] |
| TimeSeries precedent | `.ts.sealed` is opened with raw `FileChannel`, never registered; backup lists it under the read lock together with the page window, checks identity at the end, and restore needs nothing because it extracts every entry by name into the database directory | explicit code in backup, in the HA snapshot ship and in the Raft state machine (`sealedFileBlobs`, `sealedFileChunks`) | `FullBackupFormat.java:262-290, 474-492`; `ha-raft/.../SnapshotHttpHandler.java:498-532, 846-892`; `ha-raft/.../ArcadeStateMachine.java:4374-4423` [src] |
| HA snapshot | ships `.vecgraph` EMPTY so the follower keeps the file id registered and builds its own graph with its own manifest on first use; the three plain side files are not shipped | same sealed-store code path as above | `NodeLocalFiles.java:48-52` [src]; `SnapshotHttpHandler.java:1178-1183` [src] |
| post-verify (checksum compare across nodes) | skips node-local files | not read | `PostVerifyDatabaseHandler.java:726` [src] |
| replication of writes | WAL page diffs through the Raft log; each node builds its own graph on the inner database instance without the WAL, "the graph pages carry different bytes on every node" | n/a | `NodeLocalFiles.java:45-47` [src] |

### 3.3 What a tier segment file beside the database files needs

Two designs, one cheap and one expensive.

1. Segments as node-local derived data (recommended). The vectors stay in the index pages that backup, restore, WAL and Raft already carry; a segment file, its floor map and manifest are a cache rebuilt from them, as the graph is. Requirements: [inf from the sources in 3.2]
   - give the segment files an extension absent from `SUPPORTED_FILE_EXT`, or write them as plain files, so the file manager never registers them (the mechanism the comments at `LocalDatabase.java:4478, 4540` describe);
   - add the extension to `NodeLocalFiles.isNodeLocalFileName` (one method edit, `NodeLocalFiles.java:84-105`) so the HA checksum test does not flag them;
   - nothing in backup or HA snapshot code: a restored database or an installed snapshot has the vectors but no segments, and the first search or the warm-up builds them (cost: a rebuild, the same cost the graph has today);
   - a manifest that binds the segment set to the page state it was built from, as `.vecgraphfp` does ("an unverified reuse, of pages that may have been captured in the middle of a chunked graph persist", `FullBackupFormat.java:416-428` [src]).
2. Segments as replicated content (not recommended). The segment bytes would have to ride backup (list under the read lock, identity check), the HA snapshot ship, and a Raft entry type, as the TimeSeries sealed store needed (three modules, four sites at least). I would only do this if rebuilding a segment on restore proved too slow at the target size. Not measured.

Could not determine: how `DROP INDEX` removes plain side files (not read); whether a plain file with an unknown extension in the database directory is ignored silently at open (the extension set is applied at `LocalDatabase.java:260, 4525`, I did not read `FileManager`'s scan loop at `FileManager.java:181-190` beyond the listing line); the durability story of a segment written outside the WAL after a crash mid-write (the graph's manifest answers it for the graph, the tier would need its own); the HA checksum test body.

## 4. Record ids

### 4.1 How the index learns of a delete and of an update

- Delete: `DocumentIndexer.deleteDocument` (792) calls `index.remove(keyValues, record.getIdentity())` (835, 897, 908) [src]. The vector index queues a REMOVE (`LVI:11930-11935`); on replay it marks every live id of the RID: `locations.markDeleted(vectorId)` (11964), `deletedIds.add` (11965), `persistDeletionTombstones(deletedIds, rid)` (11973), then `deltaVectors.removeIf(entry.rid == rid)` (11984-11992) and flips the graph to MUTABLE (11998-12003) [src]. The graph node stays as a dead ordinal and is filtered at query time (LC).
- Update: `DocumentIndexer.updateDocument` (682) does `index.remove(oldKeyValues, rid)` then `index.put(newKeyValues, new RID[]{rid})` (750-751) [src]. `TIC.commit` replays the REMOVE first and the ADD second (520-545) [src]. Net effect: the old vector id is tombstoned, a new id is allocated for the same RID.

### 4.2 RID reuse

- I did not find the bucket code that hands a freed RID to a new record; the only mentions I saw in `engine/LocalBucket.java` are the `freeSpaceInPages` map (312) and "a plain insert into a free slot of a REUSED page" (3032, issue #5596) [src]. That ArcadeDB reuses deleted RIDs is from our memory note (`arcadedb-reuses-deleted-rids.md`), not re-proved here.
- How the vector index copes: it never keys on the RID alone. Ids are monotonic and "the write path never reuses an id" (`VectorLocationIndex.java:631-632`); the RID index is a hash table that "can never produce a wrong id, only miss one" because a slot "verifies" only if the id's RID equals the probe and the id is live; "nothing is ever removed" (326-337) [src]. A freed RID that is reused simply maps to a NEW id; the old id is dead by its tombstone bit. The ordering REMOVE-before-ADD in `TIC.commit` (520-545) makes a delete plus insert of the same RID in one transaction correct. So the engine avoids the reuse hazard by id indirection plus ordering, not by a delete-tracking entry per RID.
- Consequence for tiervec: if a segment stores RIDs as identity, a reused RID needs a version floor per RID (or a per-RID generation) so that a segment copy older than the floor is ignored. That is what the standalone tier does by its version floor map (scope note, criterion 2). The RID-reuse probe on the tier is still unrun (`ownvec-tier-ridreuse-test` is only a proposal).
- Stale entries after crash recovery, restore or storage inconsistency are tolerated by the SQL layer, not by the index: the record read returns null and the row is skipped (`SQLFunctionVectorNeighbors.java:424-431`, issue #3717) [src]; `StaleVectorEntryReporter` exists in `function/sql/vector/` (name only). `REBUILD INDEX` repairs (`LVI:11157-11158` javadoc [src]).

### 4.3 Where the allow-list reaches the search, and the thresholds

- SQL builds a `Set<RID>` (`SQLFunctionVectorNeighbors.java:108-123`) and passes it into `findNeighbors`. In `LVI` `searchNeighbors`, `preFilterPlan(allowedRIDs, ordinalMap, GlobalConfiguration.VECTOR_INDEX_PREFILTER_MAX_SELECTIVITY, 0)` is evaluated first (`LVI:9539`), and if the plan does not apply the graph walk uses `walkFilter(allowedRIDs, ordinalMap, overlay, guard, beam, VECTOR_INDEX_PREFILTER_MAX_SELECTIVITY)` (9550); the same threshold is used on the grouped path (10053-10093) [src].
- Thresholds: `arcadedb.vectorIndex.prefilterMaxSelectivity` default `0.2f` (key at `GC:1453`, default at `GC:1470`) for the exact path and the groupBy path; `arcadedb.vectorIndex.prefilterApproximateMaxSelectivity` default `0.05f` (key at `GC:1472`, default at `GC:1488`) for the PQ path, chosen "conservatively below the measured crossover" of 6 to 7 percent on a 20,000-vector 128-d index (javadoc `GC:1472-1488` [src]). The PQ path selects its threshold at `LVI:10885-10890` [src]. Below the threshold the allow-list is resolved to ordinals and scored exactly, no graph walk; above it a Bits-filtered walk, with `SelectiveWalkException` falling back to the listing plan (LC 9551-9559).
- For a tier: the allow-list arrives as a `Set<RID>` with `contains` and a size; a segment-level plan needs the live count to compute selectivity, and the lazy `PredicateRidSet` may make `size()` costly (`PredicateRidSet.java:43`, `RecordPredicateRidSet.java:117`; I did not read how selectivity is estimated).

## 5. Hooks

| hook | what exists | lines |
|---|---|---|
| configuration | `GlobalConfiguration` enum entries `arcadedb.vectorIndex.*` with `SCOPE.DATABASE` or `SCOPE.JVM`: `deltaCacheSize` 1421, `prefilterMaxSelectivity` 1453, `prefilterApproximateMaxSelectivity` 1472, `graphBuildParallelism` 1490, `mutationsBeforeRebuild` 1521, `maxPendingMutations` 1540, `inactivityRebuildTimeoutMs` 1587, `maxConcurrentRebuilds` (SCOPE.JVM) 1602, `rebuildMaxHeapPercent` 1626 (full table with defaults: LC section 6). Per-index overrides live in `LSMVectorIndexMetadata` and reach schema.json through `toJSON` (`LVI:12460`) | `GC` [src] |
| thread pools | engine has `utility/DedicatedThreadPool.java` and the server `monitor/PoolMetrics.java`; the engine-concurrency skill lists the engine's pools; the only vector row is `IndexWarmUpScheduler` (table lines 19-37, row 33). The vector index uses none of them for builds: per-index `ForkJoinPool`, `VectorIndex-AsyncRebuild-*` thread, per-index inactivity `Timer` | `.claude/skills/engine-concurrency/SKILL.md:19-37` [src]; `LVI` 463, 3321-3345, 5895-5977, 14939 [LC] |
| rebuild permit | `private static final Semaphore REBUILD_SEMAPHORE = new Semaphore(MAX_CONCURRENT_REBUILDS)`, JVM-wide; async rebuild uses `tryAcquire` with a timeout (`LVI:5905`) and skips the cycle on timeout | `LVI:176, 5900-5918` [src]; the search-decided build proceeding without a permit: [LC] |
| heap gate | `admitOnlineRebuild()` (`rebuildMaxHeapPercent` 90, cooldown 30 s); `VectorHeapBudget` is package-private static helpers (`maxHeapBytes`, `liveHeapBytes`) | `VectorHeapBudget.java:65-141` [src]; gate [LC 5932] |
| metrics | `LSMVectorIndexMetrics` is a package-private counter holder; `getStats()` returns `Map<String, Long>` (`LVI:12956`). A grep for Micrometer over `engine/src/main` finds `GlobalConfiguration`, `Profiler`, `QueryMetricsRecorder`, `QueryTracer`, `PageManager` and nothing in `index/vector`; a grep over `metrics` and `server/src/main` for the vector counters finds nothing. I found no Micrometer export of the vector counters, but I did not read the `metrics` module's reflective collection if there is one | `LSMVectorIndexMetrics.java:24-33` [src]; greps [src] |
| lifecycle callbacks a tier can implement without engine edits | `suspendBackgroundMaintenance`/`resumeBackgroundMaintenance` (237/247), `releaseBackgroundResources` (187), `onSuperseded` (201), `warmUp`/`isWarm` (219/210), `flush` (141), `checkIntegrity` (173), `isResultApproximate` (398) | `IndexInternal.java` [src]; `LVI` implements them at 14854, 14865, 12734, 12723, 1990/2001, 12554, 8314 [src] |
| transaction conclusion | `IndexReplayConclusion` (undo and publish) registered with `TC.addIndexReplayConclusion` | `TC:3963-4048` [src] |

## 6. SPI options, ranked

All counts are existing engine files I would expect to edit, from the reference list and the closed lists in section 1; they are my reading, not a compiled estimate. New files (tier classes, builder, metadata) are extra.

| | (b) provider behind LSM_VECTOR | (a) new index type through the factory | (c) external module with own persistence |
|---|---|---|---|
| idea | `LSMVectorIndex` keeps writes, pages, tombstones, overlay, RID tracking; an internal interface replaces the graph build, the graph swap and the delta scan; metadata key selects the provider, default = today's jvector graph plus delta | new `Schema.INDEX_TYPE` value, own `IndexInternal` class, builder and metadata | tiervec registers itself, owns a segment store, a SQL function and its own commit hook, no engine edit |
| engine files touched | about 4 to 6: `LVI` (call sites at `ensureGraphAvailable` 2016-2063, `rebuildGraphBeforeSearch` 5726-5758, build 3526+, publish 4465-4533, `searchNeighbors` 9421-9652, `mergeWithDeltaScan` 8550-8657, `flush` 12554), `LSMVectorIndexMetadata`, `GlobalConfiguration`, `NodeLocalFiles`, the metrics class, one test | about 12 to 15: `Schema` (enum), `LocalSchema` (register 586-591, load branch 4678-4722, component 575-583), `LocalDatabase` (extension set 229), `TransactionManager` (page-apply chain 1826-1854, only if own pages), `CreateIndexStatement`, `RebuildIndexStatement`, `CypherSchemaCommands`, `SQLFunctionVectorNeighbors`, `DbIndexVectorQueryNodes`, `VectorLeg`, `SelectVectorBuilder`, `SelectExecutor`, plus an interface extracted for the 12 consumers of the concrete class | 0 for search; and it cannot be reached by `vector.neighbors`, `hybrid_search` or Cypher without those same consumer edits |
| what stays transactional | all of it: writes ride `TransactionIndexContext`, `putReplay`/`removeReplay`, the overlay, `IndexReplayConclusion`, page WAL, follower page apply, backup and HA treatment of the vectors | only what the new class re-implements: replay entry points are generic (`IndexInternal.putReplay`/`removeReplay`, `IndexReplayConclusion`), the overlay and the follower page-apply hook are not | nothing by construction: its own persistence is outside the commit, the WAL, the Raft log and backup |
| main risk | the seam cuts a 15,063-line class whose graph state, ordinal map, delta list and mutation counter are interleaved; maintainers have to accept the refactor | parity burden: every consumer, Studio, protocols and our Python bindings must learn the new type; two vector index kinds to maintain | criteria 1, 3 and 4 return to unsolved: freshness inside a transaction, atomic publish with commit, crash safety |
| rank | 1 | 2 | 3 |

Reasoning for the rank:

- (b) keeps `vector.neighbors`, `hybrid_search`, Cypher, backup and HA exactly as they are, because the tier is derived state behind `findNeighbors`, the role `.vecgraph` has today. It is the only option where a tier segment needs no backup or HA change (3.3).
- (a) is the cleaner API but triples the surface and re-opens the overlay and follower page-apply problems that LSM_VECTOR already solved.
- (c) is cheapest in engine files and worst in correctness; it does not meet fitness criteria 1, 3, 4 of the scope note.

What the engine would have to change, for (b), in one list: extract an internal provider interface in `LSMVectorIndex` (build from the live vectors, append, tombstone, search with allow-list and overlay, publish, persist and load side files, close), route the six call sites above through it with the current code as the default provider, add one metadata key and one `GlobalConfiguration` entry, declare the tier files node-local, and expose the tier's counters in the existing metrics class. No change in SQL, Cypher, hybrid search, backup, HA or the transaction layer. [inf]

## 7. The question to the maintainers

Gate: the scope note (section 3, D265 A) files the upstream question only after the 2026-11-08 16:00 KST checkpoint holds, and proposes sending it right after the checkpoint whatever Kill 1 says about layout. I have not read D265 itself. Nothing is posted by this note.

Before posting: read the last comment of every issue we filed (memory: read open threads), grep upstream for an existing issue on a vector index seam or provider (memory: no duplicate upstream comments), read Discussion 11292 (`SQL prototype waits for Luca and Roberto`), check the numbers below by script against the cited files (memory: numcheck), post as one person (I, my), no em dash, one paragraph per line. The optional one-line link to the benchmark lane (memory: DBBench link in posts) is not included because I did not verify the URL of the vector lane after the MMDBBench rename.

### Draft issue (not posted)

Title: `LSM_VECTOR: would you accept an internal search and rebuild provider (or a new index type) for a segment-based vector index?`

Body skeleton:

> **Context**
>
> I benchmark ArcadeDB's vector path and I built a standalone tiered vector index, tiervec: immutable graph segments, a small exact tail for freshly written vectors, and tombstones through a version floor so a deleted or replaced vector (and a reused RID) is never returned from an older segment. The code is Apache-2.0 and not published yet. I read the engine at commit a3a5d12457 (26.11.1) to see where it could plug in, and I would like to ask before I write any engine code.
>
> **What I read in the source (commit a3a5d12457, no numbers)**
>
> - Every vector query door (SQL `vector.neighbors`, the Cypher `db.index.vector.queryNodes`, the fluent select) ends in `LSMVectorIndex.findNeighbors(...)` (`index/vector/LSMVectorIndex.java:10708`), and `hybrid_search` runs SQL through `vector.neighbors` and `vector.fuse`.
> - Committed writes never enter the jvector graph. They are found by an exact scan of the in-memory `deltaVectors` list (`LSMVectorIndex.java:11313-11317`), and every rebuild is from scratch over all live vectors. The list has no bound (`GlobalConfiguration.java`, `maxPendingMutations`, "Nothing here bounds the buffer").
> - `Schema.INDEX_TYPE` is a closed enum (`schema/Schema.java:560-561`), and `LocalSchema` registers handlers in its constructor into a package-private factory (`LocalSchema.java:214, 586-591`), so there is no way to add a vector index kind without editing the engine.
> - The vectors and tombstones live in the index pages that backup, the WAL and HA already carry, and the graph is already treated as node-local derived data that each node builds for itself (`engine/NodeLocalFiles.java:43-52`).
>
> **What I measured (n=1, 100,000 vectors, untimed lane, descriptive only; the baseline is my own harness graph tier, not `LSM_VECTOR`)**
>
> | dataset | tiervec layout | p50 at equal recall, ratio to the harness graph (ef 50 / ef 100) | build time |
> |---|---|---|---|
> | sift128 | 1 segment | 0.83 / 0.87 | 24.8 s |
> | sift128 | 2 segments | 0.97 / 0.96 | 13.6 s |
> | sift128 | 8 segments | 2.18 / 1.80 | 7.2 s |
> | dbpedia768 | 1 segment | 0.93 / 0.93 | 138.0 s |
> | dbpedia768 | 2 segments | 1.45 / 1.43 | not quoted |
>
> The harness graph itself is faster than raw jvector 4.0.2 at recall 0.95 (jvector over harness graph 1.32x on sift128 and 1.20x on dbpedia768, same lane). In the mixed read and write phase, at least one row missed one of my bars (fresh-hit rate 1.000, p99 at most 2.0 times the quiet p99, insert p99 at most 50 us) for 2, 4 and 8 segments on sift128, and every row met all three on dbpedia768. I have no row that compares tiervec with `LSM_VECTOR` yet, no disk or reopen number for the tier, and no crash result; I am not claiming a win over the current index.
>
> **What I propose**
>
> A vector index module backed by tiervec, either in-tree or as a dependency, where the segments are derived files in the same node-local category as `.vecgraph`, so backup, restore, HA snapshot and WAL replay keep treating the vectors exactly as they do now.
>
> **The one question**
>
> Which seam would you accept?
>
> - Option A: an internal provider interface behind `LSMVectorIndex` (build from live vectors, append, tombstone, search with the allowed-RID set and the transaction overlay, publish, side files), selected by an index metadata key, with the current jvector graph plus delta buffer as the default provider. I count about 4 to 6 existing files.
> - Option B: a new `Schema.INDEX_TYPE` value registered through `IndexFactory`, with its own builder, metadata, schema-load branch and `CREATE INDEX` keyword, and an interface extracted for the 12 query-layer and import files that reference `LSMVectorIndex`. I count about 12 to 15 existing files.
>
> **Next step**
>
> If you prefer A, I will open a PR that only extracts the provider interface with no behavior change (current code as the default provider), with the existing vector tests passing on JDK 21 and 25. tiervec would come later as a separate PR or dependency, after a timed A/B against the current path whose rows I will share here. If you prefer B, I will start with the interface extraction for the consumers. Either way I am happy to run the A/B of the current path on my bench host first and post the rows.

Notes on the draft:

- Every figure in the table is read from `repros/own-vector-20261107/logs/tier-policy-sift128-report.md` (rows 16, 17, 20, 21 and the policy tables at 90-98, T9 lines 101-107, T10 lines 126-128) and `tier-policy-dbpedia768-report.md` (rows 16, 17, 20, 21, 93, T9 lines 101-107, T10 lines 126-128); the jvector ratios are from `research/own-vector-results-digest-20261107.md` section 2 summary table. A script (`fix.sh` in the session scratchpad) matched 19 exact strings, each once: the 8 table cells above taken from the policy rows or the T9 lines, the three sift128 build times, the dbpedia768 cap 1 build time, the T10 verdict lines of both reports, and the digest row. The ef 100 cells and the dbpedia768 cap 2 ef 100 cell are included. The p50 ratio at equal recall is the report's own column, interpolated against the harness graph.
- The build time for sift128 8 segments is the `cap 8` row of the build-cost table (7.2 s); the "default config" row (cap 8, fan 4) is 8.1 s. The 138.0 s for dbpedia768 is the `cap 1` row of that report's build-cost table.
- The 12 consumers and the file counts are from section 1.4 and section 6 and are source reading, not a compiled estimate; say so in the issue if asked.
- The digest still says "tier: no rows yet" in its per-dataset sections (lines 205, 353); the scope note records that as stale. The tier numbers above come from the policy reports, not from the digest tables.
- Never post `.notes/` paths in the issue; the repro repo for a Java check does not exist yet. Memory says upstream repros are Java on the engine API: a Java repro of the replay-before-validation window (section 2.2) is the first concrete item to build if the maintainers ask.

## 8. What I could not determine

1. Whether a concurrent query can see vectors published by the commit replay of a transaction that later fails the MVCC check (2.2). Two doc statements imply a window; no test or lock I read closes it.
2. The bucket code that reuses a freed RID (4.2). I only found the `freeSpaceInPages` map and issue #5596 mentions in `LocalBucket`; the reuse itself rests on our memory note.
3. How `DROP INDEX` and restore treat plain side files, whether `FileManager` silently ignores a file with an unknown extension at open, and the body of `Issue9638NodeLocalFilesChecksumTest` (3.2, 3.3).
4. Whether the vector counters reach Micrometer through a reflective bridge in the `metrics` module (5). Direct references: none found.
5. Whether the tier's segment write needs its own crash-consistency protocol beyond a manifest that binds it to the page state (3.3). The graph's answer is the `.vecgraphfp` manifest; I did not read it.
6. The exact contract of `selectivity` for a lazy `PredicateRidSet` (4.3).
7. Everything marked `[LC]`: I did not re-read those lines in this pass (build pool, async rebuild thread, timer, heap gate, publish lines 4465-4470, the `TransactionVectorOverlay` internals past line 75).
8. Whether maintainers want a second vector index kind at all, and whether an in-tree Rust or native core is acceptable. That is the question of section 7 and the native-image notes (`research/tiervec-rust-core-options-20261107.md`), not something source can answer.
9. The 26.12.1 line: LC records `a3a5d12457..origin/main` touches only `LSMVectorIndex.java` (+125), a new `StoredVectorReader.java`, `ArcadePageVectorValues.java` and `GlobalConfiguration.java`; none of the seam files above; I did not re-diff them in this pass.
