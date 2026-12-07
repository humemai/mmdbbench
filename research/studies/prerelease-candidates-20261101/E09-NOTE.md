REMOVE WHEN: the pre-release candidates README.md next to this file is read.

# E-09: does SQL `vectorNeighbors` read the index's `fusedPQ`? (code reading, upstream main 4971f09ce2b5ee540e90082fa17523f25f053bcd, 2026-11-01)

Answer: yes now. It was a real gap and it is already filed and fixed: ArcadeData/arcadedb#10713 (ours, closed 2026-10-28), fixed by #10844 (merge `cfd380fae6`). Nothing to file, so no repro was written (the brief asked for one only if the code ignores the setting).

Path at `4971f09ce2` (all `engine/src/main/java/com/arcadedb/`):

1. `function/sql/vector/SQLFunctionVectorNeighbors.java:309`: the ungrouped call is `lsmIndex.findNeighbors(queryVector, fetchK, efSearch, rerank, allowedRIDs, guard)`. The grouped call (`:311`, `findNeighborsFromVectorGrouped`) is the exact walk and does not read the fused codes (by design, release note and #10713's last comment).
2. `index/vector/LSMVectorIndex.java:9040-9061` (`walkApproximateGraph`): the PRODUCT walk builds its score provider with `scoreProviderFor(searcher, pinnedGraph, queryVectorFloat, scoreFunction, reranker)` (`:9061`).
3. `index/vector/LSMVectorIndex.java:9316-9327` (`scoreProviderFor`): when the graph is an `OnDiskGraphIndex` whose feature set contains `FUSED_PQ` it uses `FusedPQ.approximateScoreFunctionFor(...)` through the searcher's own view and calls `metrics.incrementFusedPQWalks()` (`:9325`); every other graph walks on the memory-resident codes. The javadoc at `:9298-9312` names issue #10713.
4. The counter is `fusedPQWalks` in `getStats()` (`index/vector/LSMVectorIndexMetrics.java:54`, `:176`, `:346`).

Two conditions from the code, both stated in #10713's closing comment: the fused walk applies only once the graph is loaded from disk (a session that just built the graph still walks on the in-memory codes), and the file must contain the fused feature. `TypeLSMVectorIndexBuilder.java:362-364` ignores `fusedPQ` when `pqClusters` is not 256. Any graph file that has the feature is read fused, whatever the `fusedPQ` option says (`LSMVectorIndex.java:9312`).

Leftover, if wanted later (not a bug): whether walking on the fused codes is faster or smaller in memory has not been timed (#10713 says so); that is an A/B, not a repro.
