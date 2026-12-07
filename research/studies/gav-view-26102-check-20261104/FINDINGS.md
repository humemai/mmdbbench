# OPEN-ITEMS row 118: did the 26.10.2 sf1full with-view cells use the GAV?

Written 2026-11-04 (read-only check; no engine, container or benchmark was run; nothing on the mini was touched).

## Verdict: CANNOT TELL FROM ROWS, because there are no 26.10.2 ArcadeDB l2 rows yet. Engine source says USED when the cells do run.

1. The premise is empty. The current pass (instrument 2026-11, engine_commit e85469273, mini) has run NO ArcadeDB l2 cell.
   - Mini `~/rep-state-2026-11-e85469273.tsv` (456 lines) has l2/sf1full entries only for surrealdb, arangodb, pgage, mongodb, duckpgq, ladybug (reps 1-3); `grep -i arcade` on its cells returns nothing.
   - Mini `results/raw/` has 221 `l2_*` files and none is `l2_arcadedb_*`; `runs_page_e85469273_2611.jsonl` (417 rows) has no `"backend": "arcade..."` row and no `engine_version` 26.10.2 (the 40 lines that mention 26.10.2 are a client pin string on comparator rows).
   - No file on laptop (`.notes`, `~/build-scratch`, benchmarks/) or mini holds an l2 olap ArcadeDB row with engine_version 26.10.2. The newest ArcadeDB l2 rows are 26.10.1 (d36b4ca3a) and the 26.11.1-SNAPSHOT rehearsal.
   - Mini STATUS.txt tail: wheel `arcadedb_embedded-26.10.2` and server image `arcadedb-c25:e85469273` are loaded, but only for the comparator stages.
2. The harness cannot say whether the view was used. l2_graph.py stamps only: `gav` (bool, from env BENCH_GAV, the label), `gav_build_s`, `gav_types` (the types the ENGINE lists in `schema:graphAnalyticalViews`, checked against the DDL by `_gav_confirm`). `res_*_profile` fields are result-column profiles, not an engine PROFILE. There is no provider/view_used field and no EXPLAIN/PROFILE call in l2_graph.py.
3. Engine source (this repo is the ArcadeDB source; tags 26.10.1, 26.10.2):
   - PR 9320 (merge bad45eb7c0) is an ancestor of 26.10.2, not of 26.10.1.
   - `findProvider` at 26.10.2 requires `provider.coversVertexType(null)`.
   - Commit b2029f7c3a (fix(gav): a vertex type the view does not list keeps it usable while it holds no vertex, #9301 regression) is an ancestor of 26.10.2 and absent from 26.10.1. It makes `GraphAnalyticalView.coversVertexType(null)` treat an unlisted vertex type as covered while its own buckets hold no committed record. Its message names this exact case: LSQB's abstract `Message` over Post and Comment, and says the unlisted parent "sent every query back to the records, 10-60x slower ... while the view reported READY".
   - The harness schema: `CREATE VERTEX TYPE Message`, Post/Comment `EXTENDS Message`, vertices carry only id; Message never receives a record. The view lists Person, Country, City, Forum, Post, Comment, Tag, TagClass (all 8 vertex types except Message; `_gav_confirm` enforces it).
   - So on 26.10.2 the Message-less view should still be handed to walks. 26.11.1 (4fc3a75d65, vertex sub-types in the view, not in 26.10.2) is why the harness lists Message from there, not a 26.10.2 problem. This is a source reading, not a measurement.
4. Timing from the nearest real rows (warm p50 ms, embedded, sf1full, `warm_<q>_p50_ms`, median over reps; rows from `$BUILD_SCRATCH/cap-rule-188/runs_page_d36b4ca3a.jsonl`, engine_version 26.10.1, commit d36b4ca3a, tier paper, 3 reps view and 3 no-view): view vs no-view, e.g. lsqb_q1 85.140 vs 2957.300, lsqb_q5 188.550 vs 17944.010, lsqb_q8 103.580 vs 11671.130; server arm the same shape (lsqb_q5 190.460 vs 17907.520). That is the gap a used view gives. 26.10.1 predates PR 9320 so it hands the view over regardless; it shows the size of the effect, not the 26.10.2 answer.
   - Rehearsal 26.11.1-SNAPSHOT (54721c49f), tier sweep, person_limit 2000, msg_limit 30000, 1 rep: view and no-view are within ~5% on lsqb_q1..q8 (lsqb_q5 204.630 vs 194.770) but this is a capped slice where both paths are fast; not comparable and not evidence either way.
   - A 26.10.2 row with-view/no-view ratios near 1.0 on LSQB at the paper tier would mean NOT USED; ratios of 25-110x as above would mean USED.

## Single check that settles it (not run)
On the mini, once an ArcadeDB 26.10.2 l2 sf1full with-view row exists (or on any db built with `GAV_TYPES` as the harness): in the engine PROFILE of one LSQB query (e.g. lsqb_q5) on 26.10.2, look for a GAV step (`GAVExpandAll`, `GAVOneHopScanStep` or CSR count step) in the plan. Cheaper, row-only alternative: compare `warm_lsqb_q5_p50_ms` of the row against its `backend_arm=nogav` row (expect about 95x if used).

## Recommended page action
Nothing now: there are no 26.10.2 ArcadeDB l2 rows in this pass to mark. Row 118 can be re-scoped to: the four-arm 26.11.1 pass lists Message (threshold (26, 11, 1), export_web refuses a stale row), and any 26.10.2 sf1full row that is ever landed gets the with-view/no-view ratio check above before it stays on the page. Also note: export_web's `_refuse_gav_without_supertype` only checks 26.11.1 or later; a 26.10.2 row is not blocked by it, which fits the source reading.
