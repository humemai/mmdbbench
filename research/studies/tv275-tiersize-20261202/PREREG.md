# tiervec#275, ranks 2 and 6 of docs/TIER-POLICY.md: rules written on 2026-12-01, before any timed run

PREPARED, NOT BUILT, NOT DRY RUN, NOT QUEUED (2026-12-01): the laptop's timed lane held the build lock all night. It needs the jar of `pin.sh` (`TierSizes.java` is not in any CI artifact and has never been compiled). Order: build under the laptop's build wrapper (`~/build-scratch/kits-20261202-prep.sh` builds and dry runs the three prepared kits), commit `config.env` and `SHA256SUMS`, then queue `smoke` and `main` (after smoke).

Ranks 2 ("tail kernel: SQ8 against fp32", not registered, never run) and 6 ("exact scan against one graph", after rank 3, which ran as S26). Nothing timed has run when this is committed; the smoke and a dry run are setup checks. These rules are in the private notes and are not posted on the issue.

## Questions

Rank 2: for a tail or a small collection, is an SQ8 scan with a rescore faster than the fp32 scan, at what recall, for rescore factors 2, 5, and 10 (`tailQuant`, a possible `tail.rerankFactor`)? Rank 6: from how many rows is one sealed graph faster than the exact scan at the same recall (`smallLimit`)?

## Pins

tiervec `c6cf1d25b510c3da9723f4d91b76d4860caf4613` (main), Temurin 25.0.5+8, `-Xms2g -Xmx2g`, G1, Vector API module on; jar sha256 in `config.env`. `TierSizes.java` (beside this file) uses `FlatIndex`, `GraphIndex` with `Params.defaults()` (one thread), and `SealedGraph`; the library is unchanged. Not the tier: no `TieredIndex`, no merges, no filters, no deleted rows.

## Cells, arms, run

21 cells: rows 500, 1,000, 2,000, 5,000, 8,000, 10,000, 20,000 on three data sets: `gen384` (the clustered Gaussian generator of `Bench`, 100 clusters, sigma 0.4, seed 42), `db768` and `db1536` (the first rows of the DBpedia OpenAI sets prepared for #217 and #12, `data.sha256`; the two sets were prepared differently and are not compared with each other). Cosine, k 10, 1,000 queries, one search thread. Arms in one JVM per cell and round: `fp32`, `fp32-aa` (the same index again, A/A), `sq8-r2`, `sq8-r5`, `sq8-r10`, and `graph` at the narrowest beam width of a fixed grid that reaches recall@10 0.95 and 0.99 against the fp32 scan, and the width below each. Warm-up at least 2 sets of queries and 4 s; 3 passes, in each every arm runs whole sets of queries for at least 0.3 s, the order rotating and reversing by round and pass. A figure of a run is the median over passes of the p50 per query.

Laptop compare1 (cpus 6, 7). Rounds of all cells in rotating order: at least 8 clean rounds per cell, at most 10, at most 1.8 h. A cell of a round is clean when its JVM finished and lost at most 1 percent of its wall time to core or package throttling.

## Reading

Ratios per clean round, median with a 95 percent percentile bootstrap interval (10,000 resamples, seed 1). A cell is INVALID when the median of `fp32-aa` over `fp32` is outside 0.97 to 1.03, and WEAK below 8 clean rounds. FASTER: median at most 0.90 and upper end below 1. SLOWER: median at least 1/0.90 and lower end above 1. Otherwise NO CLAIM.

**Rank 2.** A rescore factor is a candidate for `tailQuant=SQ8` when in all six cells at 2,000 and 8,000 rows it is FASTER with recall@10 of at least 0.99 in every round, and it is SLOWER in no cell at 500 rows. Otherwise `tailQuant` stays `NONE` as far as this study goes.

**Rank 6.** The graph's time at a target is interpolated linearly in recall between the two widths. Where the narrowest width is already above the target (floor), its time is used, which can only overstate the graph's time at the target. A target no width reaches is NOT JUDGED. At target 0.99: `smallLimit` is a candidate for lowering when the graph is faster at 500 rows on every data set; a candidate for raising when the graph is faster on no data set at 1,000 and 2,000 rows (up to the largest size where that holds); otherwise it stays. Build time per row, and the searches per written row that pay it (1.4 rows built per row written, S26, times the build time, over the time saved per search), are reported without a verdict.

A candidate changes no default by itself: TIER-POLICY asks for the real-data pool and generated data, and a default goes through its own issue.

## Reruns, changes, limits

One unchanged rerun (`main-r2`) after WEAK, INVALID, or a harness fault; both reported. A change after a timed run is a new study. One laptop, efficiency cores, two cpus (build and GC share them), one search thread, vectors on the heap, 1,000 queries, at most 20,000 rows.
