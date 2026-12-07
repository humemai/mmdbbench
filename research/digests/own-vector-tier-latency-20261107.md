# The tiered vector index is slower than the graph tier at equal ef: code reading and diagnostic plan (2026-11-07 21:37 KST)

Written from the sources (`own-vector-20261107/src/tier/main/TieredIndex.java`, `src/graph/SealedGraph.java`, `src/graph/GraphIndex.java`, `src/harness/TierShims.java`, `Bench.buildPhase`) and the rows of `results/recall.jsonl` and `mixed.jsonl`. Nothing was run. The diagnostic is queued (`ownvec-tier-diag-test`, `ownvec-sift128-tier-diag`, `ownvec-dbpedia768-tier-diag`); its rules T6 to T8 are pre-registered in the own-vector README. Every figure below is printed by `src/harness/tier_diag_report.py --existing` or read from the rows by script; the layout numbers are PREDICTIONS from the code until the `tier_segmentSizes` column is read.

## 1. The observation

### sift128: the tier against the graph tier (rows already in the file; the latest row per key; graph = fp32, ctor empty)

| ef | tier recall | graph recall | tier minus graph | literal T1 (abs <= 0.01) | intended T1 (tier >= graph - 0.01) | tier p50 us | graph p50 us | p50 ratio at equal ef |
|---|---|---|---|---|---|---|---|---|
| 50 | 0.9979 | 0.9828 | +0.0151 | FAIL | pass | 441.2 | 124.2 | 3.55 |
| 100 | 0.9996 | 0.9967 | +0.0029 | pass | pass | 754.4 | 221.7 | 3.40 |
| 200 | 0.9999 | 0.9993 | +0.0006 | pass | pass | 1276.0 | 392.2 | 3.25 |

Equal recall (graph p50 interpolated at the tier's recall):

| tier ef | recall | tier p50 us | graph p50 us at that recall | ratio |
|---|---|---|---|---|
| 50 | 0.9979 | 441.2 | 300.4 | 1.47 |
| 100 | 0.9996 | 754.4 | 551.8 | 1.37 |
| 200 | 0.9999 | 1276.0 | 711.5 | 1.79 |

Both curves at fixed recall targets (each curve interpolated; n/a when the target is outside its measured range):

| recall | tier p50 us | graph p50 us | ratio |
|---|---|---|---|
| 0.98 | n/a | 121.5 | n/a |
| 0.99 | n/a | 174.7 | n/a |
| 0.995 | n/a | 209.7 | n/a |

### dbpedia768: the tier against the graph tier (rows already in the file; the latest row per key; graph = fp32, ctor empty)

| ef | tier recall | graph recall | tier minus graph | literal T1 (abs <= 0.01) | intended T1 (tier >= graph - 0.01) | tier p50 us | graph p50 us | p50 ratio at equal ef |
|---|---|---|---|---|---|---|---|---|
| 50 | 0.9865 | 0.9598 | +0.0267 | FAIL | pass | 2196.4 | 452.7 | 4.85 |
| 100 | 0.9956 | 0.9841 | +0.0115 | FAIL | pass | 3705.2 | 802.9 | 4.61 |
| 200 | 0.9988 | 0.9948 | +0.0040 | pass | pass | 6266.2 | 1447.5 | 4.33 |

Equal recall (graph p50 interpolated at the tier's recall):

| tier ef | recall | tier p50 us | graph p50 us at that recall | ratio |
|---|---|---|---|---|
| 50 | 0.9865 | 2196.4 | 947.5 | 2.32 |
| 100 | 0.9956 | 3705.2 | 1702.1 | 2.18 |
| 200 | 0.9988 | 6266.2 | n/a | n/a |

Both curves at fixed recall targets (each curve interpolated; n/a when the target is outside its measured range):

| recall | tier p50 us | graph p50 us | ratio |
|---|---|---|---|
| 0.98 | n/a | 743.8 | n/a |
| 0.99 | 2776.7 | 1158.3 | 2.40 |
| 0.995 | 3605.7 | 1511.1 | 2.39 |

Mixed workload on sift128 (500 turns, one insert then four queries, base built by the same path):

| ctor | q_p50 us | q_p99 us | ins_p99 us | fresh_hit_rate |
|---|---|---|---|---|
| (default) | 798.1 | 1252.2 | 12.5 | 1.0 |
| tailLimit=10000 | 585.1 | 1002.0 | 11.4 | 1.0 |
| tailLimit=500 | 737.4 | 1265.3 | 25.9 | 1.0 |

Reading the tables: at equal ef the tier is slower by 3.25 to 3.55x (sift128) and 4.33 to 4.85x (dbpedia768), and its recall is higher. At equal recall the gap is smaller (the equal-recall tables), which is what a fan-out predicts: the tier pays several beams and gets the union of their hits.

## 2. What the code does

Configuration of the `tier` group rows: `Config.defaults()` with the graph parameters M 16, efConstruction 200, efSearch 100: tailLimit 2000, tailAgeMs 60000, smallLimit 1000, maxSegments 8, mergeFan 4, deadFraction 0.3, mergeRatePerSec 50000, hardTailFactor 4, exact fp32 tail, buildThreads min(4, cpus - 1) (3 under the 4-core pin).

Base build (`Bench.buildPhase`): the caller thread runs `idx.add(i, row(i))` for i in 0 until 100000, then `Wrap.build()`, which calls `sealNow()` and then `awaitIdle()`. Each `add` clones the vector, takes the write lock, probes the segments for an older copy (a binary search per segment), puts the vector in the active tail (exact flat index plus a raw copy) and wakes the worker when the tail holds tailLimit vectors.

Seals: the worker (one thread, one task at a time) freezes the WHOLE active tail, builds a graph over it with efConstruction 200 on up to 3 threads, seals it into an immutable `SealedGraph` and publishes it as a new segment. A graph build of a few thousand rows takes far longer than the 2000 adds that trigger it, so the writer runs into the back-pressure limit `hardTailFactor x max(tailLimit, smallLimit)` = 4 x 2000 = 8000 and parks (200 us steps, 10 s bound) until the worker takes the tail. The first seal therefore holds about tailLimit rows (what the tail holds when the worker wakes), every later seal about 8000 rows. PREDICTION for 100k: 14 seals, sizes 2000, twelve of 8000, and 2000 from the final `sealNow()`.

Merges: `pickMerge` runs only when no seal is due, and during the add loop a seal is nearly always due, so merges happen after the loop, inside `awaitIdle()`. While there are more than maxSegments (8) segments it merges the k smallest by live rows, k = max(2, ns - 8 + 1, min(4, ns)), into ONE rebuilt segment (build threads, throttled to 50000 rows per second). Starting from 14 segments, k = 7: the two 2000-row segments and five of 8000 become one of about 44000, leaving seven of about 8000 and one of about 44000: PREDICTED 8 segments (a count of 11 or more seals always ends at exactly 8; 9 and 10 seals end at 6 and 7). The merged graph is rebuilt from the raw vectors; it is not an extension of an existing graph.

The tailLimit variants of the mixed rows move hardTail with them (4 x max(tailLimit, 1000)): tailLimit 500 gives 4000-row seals (about 26 seals, merged down to eight segments, one of about 76000 rows), 2000 gives the layout above, 10000 gives 40000-row seals (about four segments, no merge). PREDICTION: the faster larger tail in the mixed rows is the segment count, not the tail scan: in all three runs the tail only ever holds the 500 vectors inserted during the 500 turns (below every tailLimit except 500, which seals once), so the scanned tail is the same size in the 2000 and 10000 runs.

Query (`searchImpl`): one volatile read of the view; for FRESH, the active tail is scanned only if it holds vectors (after the build it is empty: 0 rows scanned, no list); then every non-empty segment is searched newest first with `SealedGraph.search(q, k, allow, ef)`, with `ef = max(k, efSearch)` and the SAME ef for every segment (ef is not divided among the segments and not scaled by their size); each search clones the query, descends the upper layers greedily and runs a layer-0 beam of width ef over that segment, then returns its k best as k `Hit` objects. `mergeTopK` concatenates the S lists (S x 10 hits), dedupes through an open-addressed hash table of the next power of two at or above twice the hit count, sorts by score and copies the first 10. The beam of the plain graph tier (`GraphIndex.search(q, k, allow, ef)`) has the same meaning of ef, so H4 is settled: the same beam, but run S times, on graphs of 1/S of the rows. Per query the tier allocates the list array, per segment a query clone (512 B at 128 dimensions, 3 KB at 768) plus a Hit[10] and ten Hit objects, and for the merge a key table, a used table and a Hit[S x 10] (roughly 10 KB at S = 8); all young garbage, nothing proportional to n except the one-time per-thread visited-stamp array of each segment.

Deletes and replaces: `segFilter` (floor map lookups and a binary search per candidate) is used only for a segment with `dead > 0`. The recall and mixed rows never delete or replace, so `dead` is 0, the floor map is empty and the allow list is passed straight through: H3 does not apply to these rows.

## 3. The hypotheses against the code

| hypothesis | what the code says | status |
|---|---|---|
| H1 many segments per query | the build leaves at most maxSegments = 8 segments (predicted 8, one large and seven of about 8000); every query runs a full ef beam in each; recall rises because the hits are a union of S beams; the build is fast because the graphs are small and built on 3 threads | leading cause, to be measured (T6, T7) |
| H2 flat tail scan costs 30 to 60 us | in the recall rows the tail is empty after `sealNow()`: nothing is scanned. In the mixed rows the tail holds at most the 500 inserted vectors | does not explain the recall rows; T8 measures the scan at 2000 rows |
| H3 floor map and merge cost per hit | no deletes, so no filter; the merge handles S x 10 hits (80 at S = 8): a hash table of 256 slots and a sort of 80 entries, a few microseconds | does not apply to the rows; bounded |
| H4 a different meaning of ef | the same beam width per segment as in the graph tier; the tier spends S times the budget | settled: same meaning, S-fold budget |

A beam on a smaller graph costs less (shorter descent, 8000 rows of 128 floats are 4 MB and stay in cache, 100k rows are 51 MB), so the cost is sub-linear in S; this is why the sift128 ratio (3.25 to 3.55x) is not 8.

One difference the code shows and the rows cannot: the plain graph tier rows search the LIVE `GraphIndex`, a tier segment is a `SealedGraph` (compact arrays). The diagnostic therefore also runs the graph in its sealed form (ctor `sealed=true`) as a control.

## 4. What was added

- `TieredIndex.Stats.segmentSizes` and `TieredIndex.segmentSizes()`; the other counters (seals, merges, tail size, segment count, sealed and merged vectors, seal and merge milliseconds, back-pressure waits, floor entries, failures) already existed in `stats()`.
- `Bench.common` writes every `stats()` component as a `tier_<name>` column of recall, mixed and build rows of a tier index (arrays as `;` text). The dbpedia1536 tier group that is still queued will carry them without the fix3 tag.
- `TierShims` knobs `sealEvery`, `noFinalSeal`, `mergeAll`. There is no `forceMergeAll()`: `TieredIndex.mergeNow()` merges every segment into one on the calling thread and is unthrottled with `mergeRatePerSec=0`.
- Group `tier-diag`, `tier_diag_report.py`, `harness-test/TierDiagTest.java`, `harness/test-tier-diag.sh`, queue lines `ownvec-tier-diag-test`, `ownvec-sift128-tier-diag`, `ownvec-dbpedia768-tier-diag`.

## 5. The diagnostic and its reading

Rules T6, T7 and T8, the equal-recall reading, the void rule and the merge policy that follows from a T6 pass are in PREREGISTRATION.md#tier-diagnosis, section "Tier diagnosis rules T6 to T8". If T6 holds: size-tiered merge when more than N segments exist or when the segments other than the largest sum to more than X percent of the largest (start N = 2, X = 25; N from the T7 curve). If T6 fails: a design change, located by the T7 intercept and the T8 difference.

## 6. Not verified

No Java was compiled or run (compile and test are queue lines). The layout (14 seals, 8 segments, the 44000-row segment) and the mixed-run layouts are predictions from the code. The per-query allocation figures are estimates from the code, not a measurement. A sealed-versus-live difference between the graph tier and a tier segment is untested until the control arm runs.
