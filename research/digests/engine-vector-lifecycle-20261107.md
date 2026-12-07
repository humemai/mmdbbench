# ArcadeDB LSM_VECTOR lifecycle: source map at 26.11.1 (a3a5d12457)

Written 2026-11-07. Private notes, never push. Read-only study, no job run.

Source: clone `$BUILD_SCRATCH/arcadedb-main-33e4747`, files read with `git show a3a5d12457:<path>`.
Commit a3a5d12457 is "chore: removed unused files", Wed Nov 4 2026. I did not check that this commit carries the tag 26.11.1 (no tag exists in that clone).
Unless a path is given, `file:line` means `engine/src/main/java/com/arcadedb/index/vector/LSMVectorIndex.java` at that commit (15,063 lines).
`GC` = `engine/src/main/java/com/arcadedb/GlobalConfiguration.java`. `Meta` = `engine/src/main/java/com/arcadedb/schema/LSMVectorIndexMetadata.java`.

## 0. Shape in one paragraph

A write never touches the jvector graph. `put()` persists the vector to the index pages, appends an entry to the in-memory list `deltaVectors`, and bumps `mutationsSinceSerialize` (11309-11326). Every rebuild is a from-scratch jvector build over all live vectors (`buildGraphFromScratchExclusively`, 3526+; builder constructed at 4220-4230), then a swap of the graph and ordinal map under the index write lock (4466-4470). Between rebuilds a new vector is found only by a linear exact scan of `deltaVectors` merged into the graph results (`mergeWithDeltaScan`, 8550-8657).

## 1. Insert / update / delete and what makes a vector searchable

Insert (`put`, ~11230-11335):
- Inside a user transaction the op is only queued on `TransactionIndexContext` (11281-11283); it is applied at commit through the replay branch of the same method (11285+). Uncommitted rows are visible only to the writing transaction, through `TransactionVectorOverlay` (`transactionOverlay()` 11137-11143, `mergedDelta` 11169-11172, overlay file 349 lines).
- Apply branch (11296-11331), under `lock.writeLock()`: `allocateVectorId()`, `persistVectorWithLocation(id, rid, vector)` (11309), `queueDeltaEntry(new DeltaVectorEntry(id, rid, vf))` (11317), graph state forced to MUTABLE (11319-11323), `mutationsSinceSerialize.incrementAndGet()` (11326). Then `scheduleInactivityRebuild()` outside the lock (11334).
- The comment at 11314-11316 says graph inserts are skipped on purpose ("issue #3864") and the inactivity timer folds delta vectors into the graph.
- A new committed vector is searchable immediately, exactly (not approximately), via the delta scan. No graph build is needed for it to be found.

The delta buffer `deltaVectors`:
- Field: `private volatile List<DeltaVectorEntry> deltaVectors = new ArrayList<>()` (513). Entry = `vectorId`, `rid`, optional `VectorFloat vector` (484-511). Appended and `removeIf`-ed in place under the write lock (7327, 11632); replaced wholesale by a rebuild (4516).
- Size limit on the list: none. `maxPendingMutations` doc says so explicitly: "Nothing here bounds the buffer" and a measured buffer of 45,000 entries with the cap at 500 (GC 1540-1554).
- Size limit on resident payloads: `queueDeltaEntry` (7308-7330) drops the payload (keeps id and RID, 32 bytes) once `deltaResidentPayloads >= deltaPayloadCapacity()`. Capacity is `deltaCacheSize` if set (negative = unbounded), else `deltaCacheMaxHeapPercent` (10) of -Xmx capped at 90% of available heap, re-measured at most every 1,000 ms (7355-7365, 7386-7388, `DELTA_PAYLOAD_CAPACITY_TTL_MS` 536). A declined entry costs a page read per query when scored (8595-8602).

Update: no in-place update. GC 1365-1366: "an update writes a new vector plus a tombstone for the one it replaces". The remove arm purges the old RID's delta entries (see below).

Delete (`remove`, 11927-12010 region):
- Under write lock: `locations.markDeleted(vectorId)` for each live id of the RID, `persistDeletionTombstones(...)`, `deltaVectors.removeIf(entry.rid == rid)` (11976-11990), graph state forced to MUTABLE, `mutationsSinceSerialize += deletedIds.size()`.
- The graph node stays (a dead ordinal). Dead ordinals are filtered at query time: `LiveVectorBitsFilter` in the walk (9550, 9558) and an `isDeleted` test in the delta scan (8600, 8634). Space is reclaimed by a rebuild or compaction: `compactionBloatFactor` default 3 (GC 1362-1373; compaction holds the index write lock for the copy).
- A tombstone-heavy graph is also charged to `mutationsSinceSerialize` when a persisted graph is reused with dead ordinals (2714).

Merge of the delta into the graph = a rebuild (section 2). After a rebuild, the new `deltaVectors` keeps only entries with `vectorId >= deltaSnapshotId`, that is those written during the build (4494-4498, 4516), plus "unreachable" re-queues (below).

Unreachable nodes: a build sometimes leaves a node with no in-edges (issue #5615). `findUnreachableOrdinals` (4435) collects them and they are re-queued into `deltaVectors` (4518-4519) so they stay searchable by the delta scan. The code comment says the count "does not converge downwards" (4459-4463). They are written to the graph manifest and re-queued on reopen (4429-4434, issue #7190).

## 2. When and how the graph is built or rebuilt

Rebuild triggers, all in-memory-state based:

A. Search path, `rebuildGraphBeforeSearch` (5726-5758), called from `searchNeighbors` (9461), `get()` (11052), grouped paths. Returns unless `graphState == MUTABLE && mutationsSinceSerialize > 0` (5727).
 - `isSmallGraph = graphIndex == null || graphIndex.size() < ASYNC_REBUILD_MIN_GRAPH_SIZE` (5732; the constant is 1000, line 5682).
 - Small arm (5734-5751): calls `buildGraphFromScratchAsSoleOwner(guard)` if `smallGraphRebuildIsDue()` (5985-5988). That predicate is `MUTABLE && mutations > 0 && (graphIndex == null || size < 1000)`. There is NO count threshold in this arm: the local `threshold` (5731) is used only by the large arm at 5752. So with a resident graph under 1000 nodes, the first query after any write rebuilds the whole graph on the caller's search thread (or a helper thread the caller waits on, section 2 "caller or background"). This is the "under 1000 nodes rebuilds on every query after a write" rule, confirmed as stated.
 - Large arm (5752-5757): `!asyncRebuildInProgress && (mutations >= getEffectiveMutationsBeforeRebuild() || deltaScanOverBudget())` then `startAsyncGraphRebuild()`.
 - `findNeighborsFromVectorApproximate` (the PQ path) never calls `rebuildGraphBeforeSearch`; it calls only `boundDeltaScanBeforeApproximateSearch` (5783-5795), which evaluates only `deltaScanOverBudget()` and only for graphs >= 1000 (javadoc 5760-5782).

B. Count threshold, `getEffectiveMutationsBeforeRebuild` (14434-14444) and `computeRebuildThreshold` (14461-14468): `max(mutationsBeforeRebuild, min(graphSize * rebuildGraphRatio, maxPendingMutations))`; `maxPendingMutations == 0` means no ceiling; with no graph it is `mutationsBeforeRebuild`. Per-index `metadata.mutationsBeforeRebuild` (> 0) overrides the global (14414-14420).

C. Delta-scan budget, `deltaScanOverBudget` (14571-14586), two conditions: buffer size >= `max(mutationsBeforeRebuild, ewma_visited_nodes * maxDeltaScanRatio)` (14543-14558; the EWMA is of jvector `visitedCount`, weight 1/4, 14502), AND accumulated delta-scan comparisons since the last build >= `graphSize * beamWidth * maxDeltaScanRatio` (14611-14639 region, `estimateRebuildWork` 14620-14622, `deltaScanPaysForARebuild` 14609-14611). Inert until a graph walk has run (14553) and for indexes queried only through pre-filter plans (14531-14538).

D. Inactivity timer (14895-15024): armed by every write (`scheduleInactivityRebuild`, 11334). Fires after `inactivityRebuildTimeoutMs` (default 15,000; per-index override in `Meta`) of quiet (14975-14979). Skipped while bulk-load maintenance is suspended (14985). Only runs if `inactivityRebuildIsWorthIt()` (14993; body not read). Scope >= 1000: `startAsyncGraphRebuild()` (15004-15009). Scope < 1000: synchronous `buildGraphFromScratch()` ON THE SHARED TIMER THREAD, after `REBUILD_SEMAPHORE.tryAcquire()` (15010-15024).

E. Chained: an async rebuild that completes starts another if `mutationsSinceSerialize >= effective threshold` (5972-5974).

F. First search after open or with no graph: `ensureGraphAvailable` (2016-2063) decides under `graphBuildLock` and then either loads the persisted graph, reuses a stale prefix, or `buildGraphForSearch(...)` (2056-2059; implementation at ~6091-6170).

G. Close: `flush()` (12554-12640): if `needsGraphBuild` (12645-12649: MUTABLE, or LOADING with no graph on disk) and `vectorIndex().size() >= 1000`, the build is DEFERRED to the next search and recorded in the manifest (12580 region, `markDeferred`); below 1000 it builds synchronously inside close (`buildGraphFromScratchReleasingResidentGraph`, 12595 region). The javadoc at 5677-5681 says the deferred build "is itself still synchronous on whichever search first reaches it".

H. Explicit `REBUILD INDEX` / `COMPACT INDEX`: never declined by the heap gate (GC 1640-1641). Compaction = full graph rebuild plus sequential copy (GC 1369-1370).

Caller or background:
- Small search-path rebuild: caller's thread, under the "small rebuild budget" exemption. `buildGraphForSearch` charges `chargeSmallRebuildBudget(scope)`; if `scope < 1000` and the budget (`1000 * maxConcurrentRebuilds` vectors in flight JVM-wide, 5706-5708) accepts, it calls `buildGraphFromScratch()` inline with no permit (6095-6105). Over budget it falls through to a helper thread path (6107+).
- Search-decided build of >= 1000 vectors: creates a `CountDownLatch built` and a `new Thread(... buildGraphFromScratchUnderRebuildPermit ...)` (6107-6135). I read the creation but not the lines after 6135 that wait on the latch; the surrounding javadoc (6001-6010, 2060-2063 `awaitPendingSearchRebuild`) describes concurrent searches waiting for it. I could not confirm from the lines I read that the owning search thread blocks on the latch; the javadoc at 5719-5720 and 5677-5680 says it is synchronous.
- Large rebuild after threshold: background. `startAsyncGraphRebuild()` (5874-5978) creates a `new Thread(...)`, daemon, named `VectorIndex-AsyncRebuild-<index>` (5975-5977). One at a time per index (`asyncRebuildInProgress`, 5875). Searches keep using the old graph while it runs.

Pools and permits:
- Not a `DedicatedThreadPool`. Graph construction uses a per-index `ForkJoinPool` (`graphBuildPool`, 463; `getOrCreateGraphBuildPool` 3321-3345 does `new ForkJoinPool(wanted)`). Width = `graphBuildParallelism` if > 0 (clamped to 0x7fff), else `max(1, cores - 1)` (3351-3362, 475-476). Used as both `simdExecutor` and `parallelExecutor` of `GraphIndexBuilder` (4229-4230). No queue limit or saturation policy applies (a plain ForkJoinPool); it is shut down on close (comment at 461-462).
- JVM-wide `Semaphore REBUILD_SEMAPHORE` (176), permits = `maxConcurrentRebuilds` (default 1, scope JVM; 174-175). Async rebuild: `tryAcquire(rebuildPermitTimeoutMs)` default 600,000 ms; on timeout it skips the cycle, logs WARNING (5905-5923). Search-decided build: waits up to the same timeout, then proceeds WITHOUT a permit and logs WARNING (6222-6320 region, issue #7814).
- Heap gate `admitOnlineRebuild()` (5932) defers an online rebuild when its estimated peak exceeds `rebuildMaxHeapPercent` (90) of available heap; cooldown `rebuildDeferralCooldownMs` 30,000 (checked at 5885 before spawning the thread). First builds, close-time builds, explicit REBUILD and COMPACT are never declined (GC 1640-1641).
- Inactivity: per-index `java.util.Timer`, daemon, named `VectorIndex-InactivityTimer-<index>` (14939).
- Engine-concurrency skill (`.claude/skills/engine-concurrency/SKILL.md`) pool inventory: none of the per-index graph-build ForkJoinPool, the `VectorIndex-AsyncRebuild-*` thread, the per-index inactivity Timer, nor `REBUILD_SEMAPHORE` is listed in its table. `IndexWarmUpScheduler` (vector warm-up after schema reload) is the only vector row. `queryParallelismPool` etc. are not used by these builds as far as I read.

## 3. Search path

Entry: `findNeighborsFromVector(...)` (9299-9304) -> `searchNeighbors` (9421-9652). For `quantizationType == BINARY` it goes through `rerankedBinarySearch` (9314+). `findNeighborsFromVectorApproximate` (10678) is the separate PQ path.

Order inside `searchNeighbors`:
1. Validate; `k == 0` returns empty (9451-9452).
2. `ensureGraphAvailable` (9458), `rebuildGraphBeforeSearch` (9461) (section 2).
3. `k = min(k, vectorIndex().size() + deltaVectors.size() + pending)` (9485).
4. `lock.readLock().lock()` held through the walk, the delta scan, and the fallback (9488-9646).
5. No graph or empty graph: delta-only (9491-9500).
6. Beam: `searchBeam(k, efSearch, graphSize)` (9077-9083): query `efSearch > 0` -> `max(k, efSearch)`; else if `metadata.efSearchConfigured` -> `max(k, metadata.efSearch)`; else `graphSize < 10,000 ? max(k, 100) : max(k*2, 100)` (`DEFAULT_SEARCH_BEAM_FLOOR = 100`, 222). `Meta.efSearch = 100`, `efSearchConfigured = false` by default (Meta 99-106 region). Index build-time `beamWidth = 100`, `maxConnections = 32` (Meta, `neighborOverflowFactor` 1.2, `alphaDiversityRelaxation` 1.2, `addHierarchy` false).
7. Pre-filter plan if an allow-list covers <= `prefilterMaxSelectivity` (0.2; approximate path 0.05) of live vectors: the allow-list is scored directly and merged with the delta, no graph walk (9539-9541, 9088-9098). Otherwise `walkGraph(queryVectorFloat, walkScore, k, beam, filter)` (9171-9193), which calls `searcher.search(ssp, k, beam, 0.0f, 0.0f, bitsFilter)` on a searcher borrowed from `GraphSearcherPool` (size `searcherPoolSize`, default 2x cores). I did not read jvector's parameter names; the call passes `k` and `beam` as the third and fourth arguments. A walk of a predicate that proves selective throws `SelectiveWalkException` and is answered by the listing plan (9551-9559).
8. Graph hits mapped through the ordinal map, RIDs post-filtered by allow-list and overlay (9571-9592).
9. `mergeWithDeltaScan(scorer, k, allowedRIDs, results, overlay, guard)` (9595; body 8550-8657): bounded max-heap of size k seeded with graph results, linear pass over every delta entry, exact score through the index scorer, skip RIDs already returned by the graph (`seenRIDs`), skip tombstones, prune on the current k-th distance, results sorted ascending by distance. It records the comparisons performed (`recordDeltaScanWork`, 8650).
10. Shortfall fallback: if `results.size() < min(k, min(ordinalMap.length, live size))`, log, `metrics.incrementBruteForceScans()`, then `bruteForceScan` over graph ordinals (9616-9628; method 8842+). The comment at 9607-9609 notes this count includes delta vectors the scan cannot reach.
11. `recordGraphWalkCost(searchResult.getVisitedCount())` (9561) feeds the delta-scan budget.

Quantization and rerank (as read):
- Default `NONE`. `Meta.quantizationType`; types in `VectorQuantizationType` (not read). A graph with the FusedPQ feature is walked on PQ codes and its best candidates are rescored on stored vectors; other graphs are walked on stored vectors, BINARY on one-bit codes (comment 9181-9183, 9515-9520).
- BINARY: candidates fetched = `max(k * max(1, rerankOversample), efSearch if set)`; reranked on the stored vectors; retried with the budget multiplied by `BINARY_RERANK_OVERSAMPLE` up to `BINARY_RERANK_MAX_ATTEMPTS` (9314-9350; the two constant values not read). `rerankOversample` default 10 (`DEFAULT_APPROXIMATE_RERANK_OVERSAMPLE`, 7908; Meta 120).
- PRODUCT: PQ approximate path rerank and `fusedPQ` (default false) not read in detail. `pqRetrainGrowthFactor` 2.0, `pqRetrainErrorRatio` 1.25 (GC 1503-1519).
- INT8 inline quantization: only the settings text (GC 1382-1385) read.

## 4. Locking and visibility

- Index lock: `ReentrantReadWriteLock lock` built with the default (non-fair) constructor (241, 1337, 1387). Searches hold the READ lock for the whole walk and delta scan (9488, 9643-9645). Puts, removes and the graph publish take the WRITE lock.
- Graph build lock: `ReentrantLock graphBuildLock` (388). Held by `buildGraphFromScratchWithRetry` for the whole build (3427-3450). The graph construction itself runs with "no lock held" on the index `lock` (comment at 4210), so searches and writes continue during a build.
- Publish (4465-4533): under the write lock, `ordinalToVectorId` and `graphIndex` are assigned together ("change together", 4468-4470), `releasePooledSearchers()` (4484), delta list replaced by survivors (4516), `mutationsSinceSerialize -= mutationsAtBuildStart` (4522), graph state set (4530). So the swap is atomic with respect to readers that take the read lock. A swap has to wait for every in-flight search to leave the read lock. Whether new readers queue behind a waiting writer is JDK behaviour of the non-fair `ReentrantReadWriteLock`; I did not read engine code that changes it.
- In-flight queries: each one pins `graphIndex` (9177) and snapshots `ordinalToVectorId` once (9507-9512, issue #4581) and works on those for the whole query. Searcher pool entries are tagged with graph identity and epoch (9174-9178, `borrow`/`release`).
- Searches during an async rebuild use the old graph plus the delta scan; vectors written during the build stay in the delta and are folded by a later rebuild (4494-4498, 5960-5974).
- If `graphIndex == null` (first build or after reopen) a search takes `ensureGraphAvailable`, which uses `graphBuildLock` and `searchRebuildPending`; concurrent searches wait (2016-2063, 6030-6040 `awaitPendingSearchRebuild`). Async-rebuild path publishes a persisted or prefix graph early so concurrent searches do not wait the full O(N) build (5797-5826).
- Read-your-own-writes inside a transaction: `TransactionVectorOverlay` (349 lines) supplies pending rows and superseded RIDs to the delta scan and the walk filter (9467, 9582, 11169-11172).
- Commit-time file locks: builds hold `CommittedReadScope` and, for compaction, the data-file commit lock (3445-3450, 3455+).

## 5. Persistence and reopen

On disk (extensions from source): `vcidx` compacted index (`LSMVectorIndexCompacted` 51), `vecgraph` graph (`LSMVectorIndexGraphFile` 59), `vecgraphfp` manifest sidecar `<graph>.vecgraphfp` (`LSMVectorIndexGraphManifest` 73, 134), `vecordmap` ordinal map (`LSMVectorIndexOrdinalMapFile` 73), `vecpq` PQ codebook (`LSMVectorIndexPQFile` 59). The mutable data file's extension is `LSMVectorIndex.FILE_EXT` (`LSMVectorIndexMutable` 39); its value I did not read. Vectors themselves are in the data file pages, written before the delta entry is queued (7300-7302).

Graph write: after a build, chunked transactions with WAL disabled (`setUseWALForThisTransaction(false)`), `gf.writeGraph(...)` then commit, then manifest certification (4561-4640; `graphCertified`, 4543-4547).

Not persisted: `deltaVectors` ("that buffer is in-memory only", 2814; 4429). What compensates:
- Open: vector locations are loaded lazily on first use via `loadVectorsFromPages()` (1583-1590); the graph is lazy-loaded on first search (comment 1590, 1923). The open itself does not build ("causes deadlock during database load", 1591-1592).
- `loadPersistedGraphOrDecidePrefix` (2150+): no graph file, or PRODUCT with no usable PQ file -> UNUSABLE (rebuild from scratch). If something was deleted, the recorded ordinal array is consulted. A persisted graph that is fully up to date is published outright. A stale but verified prefix is reused: `reuseStalePrefixGraph` publishes it and queues the gap (vectors written since) into `deltaVectors` (2796-2935), then `startAsyncGraphRebuild()` closes the gap (2987-2989, 5819-5825). Otherwise a from-scratch build on the search path.
- Manifest records unreachable ordinals and a "close deferred a rebuild" flag (12651-12660; 4429-4434).
- Schema reload (HA): the replaced instance starts cold; `warmUpAfterSchemaReloadDelayMs` (default 1000 ms) warms the vector indexes whose old instance had a resident graph, in the background (GC 1661-1671).

## 6. Settings (names, defaults) in GC 1348-1680

| Setting | Default | Scope | Notes |
|---|---|---|---|
| `arcadedb.vectorIndex.mutationsBeforeRebuild` | 100 | DB | floor of count trigger; per-index override |
| `arcadedb.vectorIndex.rebuildGraphRatio` | 0.2 | DB | 0 = absolute only |
| `arcadedb.vectorIndex.maxPendingMutations` | 50000 | DB | caps ratio term only; 0 = no ceiling; does not bound the buffer |
| `arcadedb.vectorIndex.maxDeltaScanRatio` | 1.0 | DB | 0 disables; see 14543-14586 |
| `arcadedb.vectorIndex.inactivityRebuildTimeoutMs` | 15000 | DB | 0 disables |
| `arcadedb.vectorIndex.maxConcurrentRebuilds` | 1 | JVM | `REBUILD_SEMAPHORE` permits |
| `arcadedb.vectorIndex.rebuildPermitTimeoutMs` | 600000 | JVM | |
| `arcadedb.vectorIndex.rebuildMaxHeapPercent` | 90 | DB | 0 disables the gate |
| `arcadedb.vectorIndex.rebuildDeferralCooldownMs` | 30000 | DB | |
| `arcadedb.vectorIndex.graphBuildParallelism` | 0 (cores-1, min 1) | DB | ForkJoinPool width |
| `arcadedb.vectorIndex.graphBuildCacheSize` | 0 (auto) | DB | |
| `arcadedb.vectorIndex.graphBuildCacheMaxHeapPercent` | 25 | DB | |
| `arcadedb.vectorIndex.deltaCacheSize` | 0 (auto) | DB | -1 = keep every payload |
| `arcadedb.vectorIndex.deltaCacheMaxHeapPercent` | 10 | DB | |
| `arcadedb.vectorIndex.searchCacheSize` | 0 (auto) | DB | -1 disables |
| `arcadedb.vectorIndex.searchCacheMaxHeapPercent` | 25 | DB | |
| `arcadedb.vectorIndex.searcherPoolSize` | 0 (2x cores) | DB | -1 disables pooling |
| `arcadedb.vectorIndex.prefilterMaxSelectivity` | 0.2 | DB | 0 disables pre-filter plan |
| `arcadedb.vectorIndex.prefilterApproximateMaxSelectivity` | 0.05 | DB | PQ path |
| `arcadedb.vectorIndex.compactionBloatFactor` | 3 | DB | 0 = explicit COMPACT only |
| `arcadedb.vectorIndex.pqRetrainGrowthFactor` / `pqRetrainErrorRatio` | 2.0 / 1.25 | DB | |
| `arcadedb.vectorIndex.warmUpAfterSchemaReloadDelayMs` | 1000 | DB | -1 off |
| `arcadedb.vectorIndex.nativeVectorization` | false | JVM | |
| `arcadedb.vectorIndex.graphBuildDiagnostics` | true | DB | |
| `arcadedb.vectorIndex.locationCacheSize` | -1 | DB | deprecated, ignored |

Per-index metadata (`Meta`): `maxConnections` 32, `beamWidth` 100, `efSearch` 100 with `efSearchConfigured` false, `neighborOverflowFactor` 1.2, `alphaDiversityRelaxation` 1.2, `addHierarchy` false, `mutationsBeforeRebuild` -1 (global), `inactivityRebuildTimeoutMs` -1 (global), `quantizationType` NONE, `rerankOversample` 10, `pqClusters` 256, `pqTrainingLimit` 128000, `fusedPQ` false, `storeVectorsInGraph` false. Compile-time constants: `ASYNC_REBUILD_MIN_GRAPH_SIZE` 1000 (5682), `DEFAULT_SEARCH_BEAM_FLOOR` 100 (222), `DELTA_PAYLOAD_CAPACITY_TTL_MS` 1000 (536).

## 26.12.1 development line (origin/main, ea13f05, Sat Nov 7 03:13 UTC, fetched into the same clone)

I cannot see a branch named 26.12.1; the comparison is `a3a5d12457..origin/main`.
- Diff of `engine/.../index/vector/` and `GlobalConfiguration.java`: 4 files, +573/-50. `LSMVectorIndex.java` +125, new `StoredVectorReader.java` (302 lines), `ArcadePageVectorValues.java` +22, `GlobalConfiguration.java` +174.
- `git log a3a5d12457..origin/main -- LSMVectorIndex.java`: `efe93a5 perf(#11298): the BINARY rerank reads each candidate's vector in place from its bucket page (#11319)` and `dcee425 feat(columnar): faceting 4/9 ...`.
- The `GlobalConfiguration` diff contains no changed `VECTOR_INDEX_*` line (grep of the diff returned nothing), so the vector settings above are unchanged there.
- Same rules on main (line numbers shifted by a few): `ASYNC_REBUILD_MIN_GRAPH_SIZE = 1000` (5687), `smallGraphRebuildIsDue` (5990), `DEFAULT_SEARCH_BEAM_FLOOR = 100` (227), beam expression `graphSize < 10_000 ? ...` (9114). I did not diff the bodies beyond these lines.

## Gaps for agent memory (what the code itself shows)

1. Synchronous full rebuild on the query path for graphs under 1000 nodes, with no count threshold. `rebuildGraphBeforeSearch` 5727-5751 (small arm has no use of `threshold`, 5731 vs 5752), `smallGraphRebuildIsDue` 5985-5988, inline build under the small-rebuild budget 6095-6105. Every query that follows a write on such an index pays an O(N) build. Timing studies on small indexes with interleaved writes measure this, not search.
2. Writes never enter the graph; all freshness comes from a linear exact scan of an unbounded in-memory list. `put` 11313-11317, `deltaVectors` 513, `maxPendingMutations` doc "Nothing here bounds the buffer" GC 1548-1549, scan `mergeWithDeltaScan` 8589-8644. Query cost has a term linear in pending writes until a rebuild drains it.
3. Every rebuild is from scratch over all live vectors, not incremental. `buildGraphFromScratchExclusively` 3526+, `GraphIndexBuilder` constructed per build 4220-4230, javadoc 14425-14429. Ingest cost is quadratic unless amortised by `rebuildGraphRatio`; `maxPendingMutations` 50,000 stops the amortisation scaling (GC 1550-1552).
4. Delta payload past the heap-relative cap is read from pages on every query. `queueDeltaEntry` 7321-7325, scan 8595-8602. Result: delta scan latency depends on heap, not only on buffer length.
5. A search arriving with no resident graph (first query after open, or after a schema reload) builds or loads on the query thread. `ensureGraphAvailable` 2016-2063 comment at 1590, close-time rebuild for >= 1000 vectors deferred to the next search (12577-12590 region, javadoc 5677-5680).
6. A search-decided build proceeds without a permit after the permit timeout, so concurrent rebuilds become unbounded. 6222-6320 region (WARNING text "proceeds WITHOUT one").
7. Small-graph inactivity rebuild runs on the per-index timer thread. 15010-15024.
8. The PQ approximate search path does not trigger count-based rebuilds. 5760-5782.
9. Orphaned (unreachable) graph nodes are served only through the delta scan and re-accumulate on every rebuild. 4435-4463 (comment "does not converge downwards"), reopen re-queue 4429-4434. A deferral of a rebuild for heap lengthens the delta scan (GC 1637-1639, cooldown 30 s).
10. The per-index graph-build ForkJoinPool, `VectorIndex-AsyncRebuild-*` thread, per-index inactivity `Timer` and the JVM `REBUILD_SEMAPHORE` are missing from the engine-concurrency skill's pool table. Source: 463, 3321-3345, 5895-5977, 14939, 174-176 versus `.claude/skills/engine-concurrency/SKILL.md` table (only `IndexWarmUpScheduler` is a vector row).
11. Search holds the index read lock through the whole walk and delta scan; the graph publish needs the write lock. 9488-9646 and 4466-4533. A long query delays a graph swap (and, by non-fair RW lock behaviour, may delay readers queued behind it; that second part is JDK semantics, not read in engine code).

## Questions for the maintainers

1. In `rebuildGraphBeforeSearch` the small-graph arm (5750) rebuilds when `mutationsSinceSerialize > 0` with no threshold, while the large arm (5752) uses `mutationsBeforeRebuild` and the ratio. Is the per-query rebuild below 1000 nodes intended, and would you accept honouring `mutationsBeforeRebuild` there?
2. `put` skips graph inserts (comment 11314, issue #3864) and rebuilds are always from scratch. Is incremental insertion into the live jvector builder a rejected direction, or only unscheduled?
3. The delta buffer has no bound (`maxPendingMutations` doc, GC 1548). Would you accept an optional hard cap that applies back-pressure or forces a rebuild, and what behaviour would you want at the cap?
4. The per-index graph-build `ForkJoinPool` (3344), `VectorIndex-AsyncRebuild-*` thread (5895) and inactivity `Timer` (14939) are not `DedicatedThreadPool`s and do not appear in the pool metrics. Is moving them behind `DedicatedThreadPool` or `PoolMetrics` wanted?
5. Search holds `lock.readLock()` during the entire walk and delta scan (9488-9646) and the graph publish takes the write lock (4466). Would publishing the graph and ordinal map as one immutable snapshot reference (as the sparse-vector engine does with `AtomicReference`) be acceptable here?
