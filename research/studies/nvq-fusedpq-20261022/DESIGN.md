# NVQ + FusedPQ graph layout for PRODUCT indexes: design note (2026-10-22, written before the code)

Branch `nvq-fusedpq` in $BUILD_SCRATCH/wt-nvq, from upstream main 564fcc964f. jvector in the lib: 4.0.1.

## What jvector intends (read in the 4.0.1 tag, datastax/jvector)

- A graph file with features `FUSED_PQ` + `NVQ_VECTORS` and no `INLINE_VECTORS`. `Grid.ConfiguredSystem.scoreProviderFor` (jvector-examples) is the reference reader:
  `scoringView = (ImmutableGraphIndex.ScoringView) searcher.getView()`; `asf = scoringView.approximateScoreFunctionFor(q, vsf)` when the file has `FUSED_PQ`
  (else a resident `PQVectors.precomputedScoreFunctionFor`); `rr = scoringView.rerankerFor(q, vsf)`; `new DefaultSearchScoreProvider(asf, rr)`.
  `NvqExample` is the same without `FUSED_PQ` (resident PQ + NVQ rerank).
- Writer: `OnDiskSequentialGraphIndexWriter.Builder.with(new NVQ(nvq))` (and `.with(new FusedPQ(maxDegree, pq))`), states `NVQ.State(nvq.encode(v))`.
  `nvq = NVQuantization.compute(ravv, nSubVectors)`, or `create(mean, nSubVectors)`; jvector's own choice is `nSubVectors = dim == 2 ? 1 : 2`, 8 bits per dimension.
- `OnDiskGraphIndex.View.rerankerFor` prefers `INLINE_VECTORS` when the file has it, even with dimension 0, and `approximateScoreFunctionFor` hands that reranker to
  the fused decoder as its exact function. ArcadeDB always writes `InlineVectors(0 or dim)`; that is why the glue passes its own `exact` today.
  An NVQ file therefore has NO `InlineVectors`, and then jvector's two calls work as written.
- Neither `FusedPQ` nor `NVQ` is `@Experimental` (only two `OnHeapGraphIndex` methods are). No open jvector issue names either (searched NVQ, FusedPQ; only unrelated #722, #770, #585, #739).

## Finding about the current code (affects the fusedPQ gate in pq-speed-20261022)

`SQLFunctionVectorNeighbors` -> `LSMVectorIndex.findNeighbors` -> for PRODUCT `findNeighborsFromVectorApproximate`, which walks on the heap-resident
`pqVectors.precomputedScoreFunctionFor(...)`. `scoreProviderFor` (the only reader of `FUSED_PQ`) is called only from `findNeighborsFromVector`, which a SQL
`vectorNeighbors` on a PRODUCT index does not reach. So on main today `fusedPQ: true` makes the graph file bigger and changes nothing about what the SQL search
reads: the FUSED arm and the PRODUCT arm walk the same codes. This branch makes the approximate path read the fused codes when the loaded graph file has them.

## Decisions

1. METADATA key `nvq`, boolean, default false (same shape as `fusedPQ`). Opt-in; an index without it writes and reads exactly what it does today. It takes effect when
   a graph file is written: CREATE INDEX over rows, the first build, REBUILD INDEX, the rebuild after mutations. PRODUCT only; with another quantization it is
   ignored with a WARNING at CREATE (like `fusedPQ` with `pqClusters != 256`). `nvq` with `storeVectorsInGraph` is refused at CREATE: both fill the graph's one
   vector slot. `nvq` and `fusedPQ` are independent (the four arms: PRODUCT, +fusedPQ, +nvq, +fusedPQ+nvq). Builders get `withNvq(boolean)`; schema JSON and
   `USER_METADATA_KEYS` carry the key. No sub-vector knob: jvector's own rule (2 sub-vectors, 1 for dim 2, 8 bits).
2. Writer (`LSMVectorIndexGraphFile.writeGraph`): when `nvq` and PRODUCT and the graph has nodes, the feature set is `NVQ` [+ `FusedPQ` when `fusedPQ` and a 256-cluster PQ
   exist], with no `InlineVectors`. The quantizer is `NVQuantization.create(mean, nSubVectors)` where the mean is taken over the readable ordinals (deleted/unreadable
   ordinals, the sentinel, are skipped for the mean and encoded as the zero vector). One extra pass over the vectors, which the build already has cached.
3. Reader: which vectors re-rank is decided by the FILE, like `FUSED_PQ` today, not by the metadata: the graph file has `NVQ_VECTORS` -> jvector's `rerankerFor`; it has
   `FUSED_PQ` -> jvector's `approximateScoreFunctionFor` (with NVQ) or `FusedPQ.approximateScoreFunctionFor(q, vsf, searcherView, recordsExact)` (without). A file
   without either, and every in-memory graph, is searched as before (resident PQ walk, re-rank on the records' fp32). `rerank: 0` (PQ scores alone) keeps the resident
   PQ walk and reads nothing. Both are taken from the searcher's own view (the #10514 rule).
   Consequence to document: with NVQ the distances of a re-ranked answer are NVQ estimates (8-bit non-uniform, error measured in the test), not the records' exact
   distances. The records still hold the user's fp32 vectors; the exact paths (`findNeighborsFromVector`, grouped search, allow-list pre-filter plan, delta scan) still score on them.
4. Overlay / delta: rows not yet in the graph are scored exactly on fp32 by `mergeWithDeltaScan`, as in every re-ranked answer today. The two scales (NVQ for graph rows,
   fp32 for delta rows) differ by the NVQ error only; the mid-transaction test pins that a delta row identical to the query still comes first. Not encoded to NVQ: a delta row
   has no node to hold it, and the next graph write encodes it.
5. Deletes / updates: unchanged mechanism. A deleted ordinal keeps its node (and NVQ bytes) until the graph is rewritten; `LiveVectorBitsFilter` keeps it out of the results, and
   jvector only re-ranks results, so a dead node is never re-ranked. (Its NVQ bytes make it even safer than the records' sentinel.) An update is delete + insert: the new vector is
   in the delta buffer (exact) until the rewrite, which re-encodes everything and recomputes the mean.
6. Same-session behaviour: after the persist the graph is reloaded as `OnDiskGraphIndex` when `nvq` is set (the `storeVectorsInGraph` precedent), so the session that built the
   index searches through the file it wrote, not through the in-memory graph.
7. Memory (`VectorHeapBudget`): nothing new is charged. NVQ bytes live in the paged `.vecgraph`, read through the page cache; the heap holds only the `NVQuantization` header
   (mean = 4 * dim bytes + sub-vector table), and `residentGraphHeapBytes` already asks the loaded graph. The heap-resident `PQVectors` is still loaded (it is the walk for `rerank: 0`,
   the pre-filter plan, and the build); dropping it when the file is fused is the real heap saving and is a follow-up, not in this prototype.
8. Disk: the NVQ copy is EXTRA. The records keep the user's fp32 vector (the source of truth, the exact paths, REBUILD). Cost per node = `nvq.compressedVectorSize()` (about
   dim + 40 bytes at 2 sub-vectors: 128-d about 3x smaller than fp32, large dims approach 4x) added to the `.vecgraph`; the graph file of a PRODUCT index grows by that.
   `fusedPQ` adds `maxConnections * pqSubspaces` bytes per node on top.
9. ArcadeDB glue that goes away or shrinks: the NVQ re-rank needs none (jvector's `rerankerFor`); the fused+NVQ score provider is jvector's `approximateScoreFunctionFor`; the
   `FusedPQ` cast + `liveOnlyScoreFunction` re-rank remain only for the no-NVQ files. `ArcadePageVectorValues` is not touched on the NVQ path (no record reads, no deleted-sentinel
   checks).

## Not in this prototype
No timing (mini, through ab.py). No change of jvector version. No change to the default of any existing setting. No drop of the resident PQ.

## Dependency on the PRODUCT reopen fix (branch fix-pq-reopen-fastpath, another agent)

Added 2026-10-22 after the parent's message. This branch does not touch `reusePersistedGraphDespiteDeletions`, the "Deleted vectors detected" log line, or what the manifest
records for PRODUCT (no ordinal map today). What the NVQ design needs from the reopen path, and what it does not:
- Needs: a reopened PRODUCT index serves the persisted `.vecgraph` (the NVQ and FusedPQ bytes are read from it). When the reopen path refuses to reuse the graph (the PRODUCT case
  on the #8852 no-deletion path), the index rebuilds the graph in memory and the persist writes a new NVQ file: correct, but the reopen pays a full build and the first session
  searches the in-memory graph through the resident PQ codes and the records' fp32 (the NVQ/fused reader only runs on a loaded file). The recall/size numbers here are measured
  after a close and reopen of a database that had no deletions, which is the path that serves the file; the engine tests also reopen after deletes and REBUILD and pass.
- Does not need: any ordinal-map or manifest change. The reader picks NVQ and FusedPQ by the FEATURES of the loaded file, not by the manifest.
- Merge order: either; the fix only makes the reopen cheaper and lets the first post-reopen search read the file. Rebase `nvq-fusedpq` over it if it lands first; no shared lines are expected
  (this branch touches `writeGraph`, the approximate search's score provider, the metadata/builders, and the one-line reload condition after the persist).
