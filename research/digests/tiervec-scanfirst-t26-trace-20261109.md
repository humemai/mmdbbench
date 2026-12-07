# tiervec scan-first, T26 failure of the scan-below rerun: root cause (read-only trace)

Written 2026-11-09 by a read-only analysis agent. Nothing was run: no Java, no benchmark, no Docker, nothing on the mini. Sources read at tiervec 981b0b753374468b0f947a82baf9789e3456f795 with `git show`, the harness at `repros/own-vector-20261107/src/harness/FilterBench.java`, rows from `$BUILD_SCRATCH/own-vector-20261107/results-filter-scanbelow-981b0b753374-<ds>/filter.jsonl` (and fix9 rows from `results/filter.jsonl`). Every number below was computed from those rows by scripts in the session scratchpad, none typed. Each cell is n=1 (DECISIONS #240): descriptive.

## Verdict

**Harness and scorer artifact, not a tiervec correctness bug.** The scan-first plan is exact where it runs. T26 fails because the rerun scorer reads `fallback_any_share >= 0.999` as 'every query was answered by an exact scan' on the multi-segment tier arm, and the column cannot say that: it counts queries whose predicate-call count exceeds the walk bound, which one exact scan in one segment is enough to cause, while another segment is answered by the (approximate) filtered walk. The recall shortfall is the filtered walk of the one segment that holds the `range` ids. It is not new: it is in the fix9 rows and in the scanBelow 0 control rows with the same size.

There is also a rule-scope change. The fix9 T26 text (`research/own-vector-t26-t29-filter-20261108.md:15`) says 'every graph (live or sealed) cell', no tier arm. The rerun registration (`research/filter-scanbelow-rerun-SECTION-20261108.md:20`) says 'every graph, sealed or tier cell' and calls it 'T26 unchanged', and the scorer excludes only `flat` (`research/own-vector-filter-scanbelow-rerun-20261108.py:98`, `k[0] != "flat"`). The tier arm joined T26 without anyone having established that `fallback_any_share` means 'all exact' there.

## Q1. Is the tier's scan-first exact: tail, every sealed segment, merges

Yes, in the code, for the configuration that ran. `TieredIndex.searchView` (`TieredIndex.java:656-695`) scans the active and frozen tail exactly with `flat.search` (lines 661-677), then loops over every segment newest first (line 685), skips only empty or fully dead segments (line 686), applies `segFilter` when the segment has hidden copies (line 688, defined at line 698), and calls `s.g.search(q, k, p, efS, scanBelow)` per segment (line 690). The lists are merged by `mergeTopK` (`TieredIndex.java:714`), first copy of an id wins, best score first. Scan-first is decided PER SEGMENT inside `SealedGraph.search` (`SealedGraph.java:138`, `FilterPlan.scanFirst`, `FilterPlan.java:29-40`), from a 256-slot golden-ratio sample of that segment's rows, and `scanExact` (`SealedGraph.java:184`) walks every row r in 0..n-1, skipping `isDead(r)` and failing predicates, with fp32 distances (`distFp`), so a segment that takes the scan returns the exact top k of its allowed rows. Nothing there depends on `tier_segmentSizes` or on how merges moved ids: a merge rebuilds from valid rows only (`TieredIndex.java:975-1000`) and carries `ids[]` with the rows.

What the rows show of the state at query time, over all tier rows of both datasets (432 rows, both layouts):
sift128: `tier_tailSize` [0], `tier_floorEntries` [0], `tier_failures` [0], `tier_live` [100000], `tier_segments` [1, 6], violations 0, duplicates 0, short queries 0, exceptions 0;
dbpedia768: `tier_tailSize` [0], `tier_floorEntries` [0], `tier_failures` [0], `tier_live` [100000], `tier_segments` [1, 6], violations 0, duplicates 0, short queries 0, exceptions 0;
so the tail was empty (the tail's SQ8 option is not in play), no id was hidden or superseded (no floor), all 100000 ids were live. One caveat outside these rows: with a non-empty tail and `tailQuant` SQ8 the tail scan runs over int8 codes and reranks the best 5 x k in fp32 (`TieredIndex.java:694`), so it is exact only when the tail is small; these rows have no tail.

## Q2. Recall and ground truth for `range` on the tier arm: harness artifact in the ground truth?

No. The set is built by `FilterBench.allowBits` (`FilterBench.java:99-143`): `range` is `start = new Random(seed + 202 + m).nextInt(n - m + 1)`, then ids start..start+m-1 (line 121-124). The ids are the insertion ids: `Bench.java:137` does `idx.add(i, row(i))` for i in 0..n-1, so id equals row index, and the tier holds exactly those 100000 ids (`tier_live` 100000, no deletes in this run, no id remapping). The truth is the exact top 10 over the allowed bit set (`FilterBench.java:146`, cached with a header check on the allow bits), recall is the mean of |returned intersect truth| over |truth| (`FilterBench.java:208-214`), and it is computed from the first timed pass (`FilterBench.java:342`). The ground truth and the tier hold the same id set; the allowed ids all exist in the tier. There is no artifact there, and the graph arms and `tier cap 1` use the identical truth and pass.

## Q3. Why only `tier default` and only `range`

The default tier has 6 segments (`tier_segmentSizes` oldest first: 4 x 8000, one merged 42k, one merged 26k), the cap 1 tier and the graph arms have one. With one segment, 'some segment scanned' and 'the answer is the scan' are the same event. With 6, the plan is chosen per segment, and `range` is the only pattern whose allowed ids sit in a few segments: ids are insertion order and each seal takes a contiguous id block, so a contiguous id window has share 0 or 1 in most segments. `random` has the same share in every segment, `clustered` is by vector distance, not id, so likewise (both then decide the same way in all segments, except near the threshold, see the clustered rows below).

The segment composition can be reconstructed from the `tier_taskRows` log (seals of 2023 then 12 x 8000, merge of the six oldest into 42023, seal of 1977, merge of 1977 plus the three oldest 8000 blocks into 25977; `pickMerge`, `TieredIndex.java:820-846`, sorts by live rows and takes the smallest, ties to the oldest). The `range` window is reproduced with Java's LCG (`java.util.Random`, seed 20261107 + 202 + m). For sift128 (dbpedia768 differs by under 20 rows per segment):

- s=0.5: window ids 49949..99948; share per segment: A 1.0000, B 1.0000, C 1.0000, D 1.0000, E 0.0000, F 0.6929
- s=0.1: window ids 64656..74655; share per segment: A 1.0000, B 0.0791, C 0.0000, D 0.0000, E 0.0000, F 0.0526
- s=0.01: window ids 51185..52184; share per segment: A 0.0000, B 0.0000, C 0.0000, D 0.0000, E 0.0000, F 0.0385

Check of this model against `calls_p50_frac` (sift128, `tier default`, `range`, ef 50). A segment takes scan-first when its sampled share is at most scanBelow; I use the exact share as the sample's estimate. A scanned segment costs rows + 256 calls, a walking segment costs an unknown number of calls (a few hundred to the budget `max(50 ef, rows/20)`, `SealedGraph.java:139`). The residual is observed calls minus the predicted scan cost, to be read as walk calls:

| s | scanBelow | segments predicted to walk | observed calls p50 | predicted scan cost | residual (walk calls) | recall10 | control recall10 (no option) |
|---|---|---|---|---|---|---|---|
| 0.5 | 0.03 | A,B,C,D,F | 44220 | 42279 | 1941 | 0.9984 | 0.9982 |
| 0.5 | 0.1 | A,B,C,D,F | 44240 | 42279 | 1961 | 0.9983 | 0.9982 |
| 0.1 | 0.03 | A,B,F | 61980 | 58791 | 3189 | 0.9978 | 0.9978 |
| 0.1 | 0.1 | A | 93660 | 93280 | 380 | 0.9976 | 0.9978 |
| 0.01 | 0.03 | F | 77490 | 75303 | 2187 | 0.9908 | 0.9902 |
| 0.01 | 0.1 | none | 101540 | 101536 | 4 | 1.0 | 0.9902 |

Predicted walk calls per walking segment are of the order of 400 to 2500, and the residuals fit that (s=0.5: 5 walking segments, s=0.1: about 3, s=0.01: F alone). The case that matters is s=0.01 at scanBelow 0.03: all 1000 allowed ids are in segment F (share 0.0385, just above 0.03), so F is walked, the other five segments take the scan, the call count is 0.77 of n, `fallback_any_share` is 1.0, and recall is the filtered walk's recall in F. At scanBelow 0.1 F also scans (0.0385 is at most 0.1), every segment scans, calls are 1.0154 n (= `scan_first_bound` / n = rows + 6 x 256), and recall is exactly 1.0 on both datasets.

## Q4. The same shortfall at scanBelow 0 (control, the old fallback)?

Yes, the same size in the control rows (no `scan_below` column, option off), in the fix9 rows, and in the option rows. Tier default, range, ef 50 and the other cells below the bar in the control (recall10 control, scanBelow 0.03, scanBelow 0.1):

sift128:

| s | ef | control | scanBelow 0.03 | scanBelow 0.1 | control calls p50 / n | control fallback_any_share |
|---|---|---|---|---|---|---|
| 0.5 | 50 | 0.9982 | 0.9984 | 0.9983 | 0.452 | 1.0 |
| 0.1 | 50 | 0.9978 | 0.9978 | 0.9976 | 0.6796 | 1.0 |
| 0.01 | 50 | 0.9902 | 0.9908 | 1.0 | 0.8847 | 1.0 |

dbpedia768:

| s | ef | control | scanBelow 0.03 | scanBelow 0.1 | control calls p50 / n | control fallback_any_share |
|---|---|---|---|---|---|---|
| 0.5 | 50 | 0.9924 | 0.9925 | 0.9925 | 0.4533 | 1.0 |
| 0.5 | 100 | 0.998 | 0.9982 | 0.9981 | 0.4844 | 1.0 |
| 0.1 | 50 | 0.9853 | 0.9865 | 0.9864 | 0.6844 | 1.0 |
| 0.1 | 100 | 0.9969 | 0.9969 | 0.9972 | 0.7871 | 1.0 |
| 0.01 | 50 | 0.9374 | 0.938 | 1.0 | 0.8831 | 1.0 |
| 0.01 | 100 | 0.987 | 0.987 | 1.0 | 1.0257 | 1.0 |
| 0.01 | 200 | 0.9991 | 0.9991 | 1.0 | 0.9104 | 1.0 |

The fix9 tier default range rows at ef 50 show it too: sift128 s=0.5 recall10 0.9982 fallback_any_share 1.0; sift128 s=0.1 recall10 0.9978 fallback_any_share 1.0; sift128 s=0.01 recall10 0.99 fallback_any_share 1.0; dbpedia768 s=0.5 recall10 0.9927 fallback_any_share 1.0; dbpedia768 s=0.1 recall10 0.9864 fallback_any_share 1.0; dbpedia768 s=0.01 recall10 0.9378 fallback_any_share 1.0. T26 of fix9 did not look at the tier arm, so it passed.

## Q5. Classification and the decisive count

Not float ties (the gaps are up to 0.062 recall, and the all-scan rows below are exactly 1.0, so ties cost nothing visible). Not a ground-truth or id-set artifact (Q2). Not a scan bug (Q1, and the count below). It is a mis-specified T26 clause, with the real effect being the filtered walk of the segment that holds the window, which T27 already describes for the graph arm.

The decisive count, tier default, rows with scanBelow above 0 and every segment on scan-first (p50 and p90 calls both equal `scan_first_bound` / n within 0.0002):

| dataset | rows where every segment scanned | min recall10 | max recall10 | rows failing the scorer's T26 | of those, rows with every segment scanned |
|---|---|---|---|---|---|
| sift128 | 33 | 1.0 | 1.0 | 6 | 0 |
| dbpedia768 | 33 | 1.0 | 1.0 | 13 | 0 |

Every row where the scan really ran everywhere has recall10 exactly 1.0 (33 rows per dataset, all three patterns), and every failing row is a mixed plan. Of the other arms, `tier cap 1`, `graph` and `graph sealed`: rows with `fallback_any_share` at least 0.999 and recall10 below 0.9995:
sift128 tier maxSegments=1,mergeFan=2,mergeRatePerSec=0: 0 of 49;
sift128 graph live: 0 of 51;
sift128 graph sealed=true: 0 of 51;
dbpedia768 tier maxSegments=1,mergeFan=2,mergeRatePerSec=0: 0 of 50;
dbpedia768 graph live: 0 of 50;
dbpedia768 graph sealed=true: 0 of 50;
one segment, so the column does mean 'exact' there.

The clustered rows in the failing list (sift128 s=0.1 ef 50 scanBelow 0.1 recall10 0.998, `walk_then_scan_any_share` 0.565; dbpedia768 s=0.1, ef 50 and 100, scanBelow 0.1) are the same thing by another route: the allowed share per segment is about 0.1, equal to the threshold 0.1, so the 256-slot sample puts some segments on the scan and some on the walk (calls 0.47 to 1.07 of n, a mix). That the same pattern is clean at scanBelow 0.03 follows (share 0.1 is above 0.03, every segment walks, no scan).

## T58 c row: `tier default range ef=50 s=0.1` with calls_p50_frac below 0.5 violated

Same cause: the call-count clause assumes the plan is all-walk or all-scan. At s=0.1 the window leaves segments E, C and D with share 0 (they scan, 42279 + 2 x 8256 = 58791 calls) and A, B, F walk, so calls_p50_frac is 0.6198 on sift128 and 0.6245 on dbpedia768, above 0.5 although the option did what it is specified to do: walk where the sampled share is above 0.03. T58 c's own Amendment 1 already calls this arm 'not comparable (layout differs)'. A per-segment mixed plan is by design under `TieredIndex.java:685-690`.

## What this means for the registered readings

- T26 as scored FAILS only because of the tier clause; with the fix9 scope (flat, graph, sealed) the rerun rows give no violation (zero rows below the bar among graph, sealed and the tier cap 1 arm). The tier default arm is not made exact by `filterScanBelow` when the allowed share of a segment is above the threshold; that is the designed behaviour and the same recall the option-off tier has.

- The clause that would have caught what the scorer wanted: recall10 at least 0.9995 for rows whose calls equal `scan_first_bound` (all segments scanned), which holds in 33 of 33 rows per dataset. A per-segment path signal would need a column that the harness does not write (the harness comment says so: 'the count of segments is not recoverable from the call count', `FilterBench.java:44-46`).

- The tiervec option is not at fault for the recall below the bar. A user-facing consequence worth stating, from the rows and not new: with `range`-like filters on a many-segment tier, a threshold below the allowed share of the segment holding the ids leaves that segment on the filtered walk, and its recall is the walk's (0.938 on dbpedia768 at s=0.01, ef 50). Raising scanBelow to 0.1 made all six segments scan in that cell and recall 1.0; whether that is the right setting is a latency question for the owner (the p50 of that cell is in the rows), not a correctness one.

## Proposed next step

No Java repro is needed: nothing in tiervec is wrong. If one wants to prove the per-segment point at the engine API, the probe is a test in the shape of `TierTests`/`TierSuiteTest`: build a tier with `tailLimit` 8000, `smallLimit` 2000, add ids 0..n-1 in order so seals take contiguous blocks, `awaitIdle`, `filterScanBelow(0.03)`, search with `allow = id in [a, a+1000)` inside one segment whose share is above 0.03, and assert that with a counting predicate the segments outside the window show rows + 256 calls (scan) while the window's segment shows fewer than rows calls (walk). That checks the design, not a bug, and does not need the untimed lane.

What the rerun record needs, as a scorer and registration decision for the owner of the digest (not edited here): (1) restate T26's tier clause as 'every query of the row took scan-first in every segment' using `calls_p50_frac` and `calls_p90_frac` equal to `scan_first_bound` / n (33 of 33 rows per dataset hold, 1.0 exactly), or restrict the `fallback_any_share` clause to the one-segment arms as in fix9; (2) restate T58 c's `calls_p50_frac` below 0.5 clause for the tier default arm, which is not comparable anyway under Amendment 1. If a new measurement is wanted, the cell is tier default `range` at s=0.01, ef 50, scanBelow 0.03 vs 0.1 vs 0 on dbpedia768 for a full-scan-latency comparison, not for correctness.
