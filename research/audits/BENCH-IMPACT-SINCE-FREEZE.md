<!-- REMOVE WHEN: the 26.11.1 pass has landed and the post-paper instrument is decided (DECISIONS entry written). Private notes; read-only audit of 2026-10-21, nothing in the harness or git was changed. -->
# What changed since the DBBench instrument was frozen, and what the benchmark should do about it (2026-10-21)

## 1. Freeze point and the change rule

* Instrument id: `2026-10` (`benchmarks/experiments/bench_common.py:25`, introduced by cd03fefae5 on 2026-09-14: the #82 query set, the #81 durability rule, the ingest/index timer split, `bench_host`).
* Engine pin: official ArcadeDB 26.10.1, commit `d36b4ca3a` (CAMPAIGN.md:155, WORKLIST "The pin this campaign holds").
* Freeze moment: the pass-1 chain `qP01..qP34` on mini, launched 2026-10-06 (order in force from 12:08Z, DECISIONS around line 1932; the first qP01 row has pin d36b4ca3a, 26.10.1, undirected, 1,000 warm-up, JPype 1.7.1, issues-trail 2026-10-20 14:58). Pass 2 keeps this instrument by DECISIONS #185 and #186.
* So the audit window is 2026-10-06 12:08Z to 2026-10-21. 124 commits touched `benchmarks/` or `bindings/python/`; about 70 PRs merged in the fork.
* Not one commit: the freeze is a rule, and harness changes kept reaching the running chain because every stage pulls `main` at its start (DECISIONS #189 Facts). Default-off switches are how that was made safe.

The rule, quoted:

* CAMPAIGN.md:9, step 1: "Settle the instrument before any cell runs: the query set, the measurement set, the durability rule, the fairness invariants, and the answer checking. A change mid-campaign splits the rows, so this is the only free moment."
* CAMPAIGN.md:281: "The instrument is developed on `main`, never on a long-lived branch (BUGS F65): mini pulls `main` at every stage start, so the instrument is landed on `main` before the first cell and never during the run, and a change that must not reach a running campaign waits for the next one. Anything else lands on `main`, behind a flag if it must, or waits."
* DECISIONS around line 506: "An upstream fix landing mid-campaign is a dated changelog entry and a candidate for the next re-pin, not a restart."
* DECISIONS #185, decision (2): "The `avg(uu)` column, the `res_*_profile` fields and the new instrument id wait for the first campaign after the paper, where every arm runs again." Correction the same day: the 26.11.1 re-measure is ArcadeDB-only, so it keeps pass 1's instrument too; "the paper's rows are all on pass 1's instrument".
* `bench_common.py:19-24`: "Rows measured under different query sets, timers, or durability settings cannot share a table".

Action classes: NONE (no benchmark change), DECLARE (page or doc note only), NEXT INSTRUMENT (after the paper, new instrument id, every arm re-run), FIX NOW (current numbers or claims wrong or unfair).

## 2. The table

Short names: PB = `bindings/python`; UA = `repros/bindings-ab-20261021/UPSTREAM-ALIGNMENT.md`; BR = `repros/bindings-robust-20261021/FINDINGS.md`; BE = `benchmarks/experiments`.

### 2a. Bindings (merged PRs of the fork)

| # | change | source | lanes / arms | harness today | action | reason |
|---|---|---|---|---|---|---|
| 1 | Fewer JPype crossings: single-row statements, `first()`, `get()`, `lookup_by_key()` cross once; Java-array parameters take a short path; type-faithful batched `to_list()`/`iter_dicts()`; `to_list()` batch ends at 4 MiB | #277, #281, #286, #320 (2026-10-08 to 10-13); all before the 26.10.2 tag 6a1f0126ed (2026-10-16) | every ArcadeDB embedded arm; dense search passes a Java float array (`BE/l3d_dense.py:693`); all lanes read with `.to_list()` | the 26.10.1 pass ran the wheel built from tree 8989cbb0e8 (CAMPAIGN row 74), which has #214 but none of these. The qR pass (26.10.2) runs the PyPI wheel (WORKLIST row 2), which has them | FIX NOW (page text, no re-run) | `export_web._BINDINGS_FASTER_FROM = "26.11.1"` (`BE/export_web.py:3309`) says rows below that version predate the change, and the note goes away only at a wheel at or above it. The 26.10.2 rows already carry the change, so the note would be false for them. Set the constant to 26.10.2 (check the wheel's package version first) before the qR rows land (about Oct 26). Also: the #189 26.10.1 vs 26.10.2 comparison changes engine AND bindings, so its report must say it cannot split them (DECLARE in that report) |
| 2 | `insert_many` reads rows a chunk at a time (no 3x copy of the input) | #295 | `arcadedb_ts_doc` ingest at ts1000 (`BE/l4_tsbs.py:271`) | the 26.10.1 cell was OOM-killed; declared (CAMPAIGN row 86); the declaration ends itself when a clean row exists | NONE | already planned, self-removing |
| 3 | Failed parallel bulk load waits for writers; `insert_columns` length and str/bytes checks; `new_edges` length checks | #267, #269, #271, #321, #323 | LineItem load (`BE/l1_tpc.py:1156-1175`), graph loads | correctness guards, same engine path | NONE | no timing path changed |
| 4 | DataFrame / Arrow ingest, `to_polars()` | #390 (2026-10-21) | none today: l1 LineItem already uses `insert_columns` (`BE/l1_tpc.py:1156-1159`), other loads use `insert_many` dicts or `graph_batch` | same JVM-side columnar path as `insert_columns` | NEXT INSTRUMENT (conditional) | adopt only if `bindings-ab-20261021` tiers 1, 3, 6 show a win AND each comparator already uses its own columnar/Arrow bulk path (index parity rule, DECISIONS #178) |
| 5 | Read-only open, UDFs/callbacks (#391, not merged yet), vector SQL docs, `LSM_SPARSE_VECTOR` IndexType, guides | #385, #384, #389, #391 | none: the harness opens read-write (`BE/l3_sparse.py:207`, `BE/l5_lifecycle.py:483`), builds sparse via SQL (`BE/l3_sparse.py:189`) | DSL-first already | NONE | a read-only lifecycle condition could be added later only if DuckDB (`read_only`) and SQLite (`mode=ro`) get theirs; listed in section 4 |
| 6 | JPype pinned 1.7.1; our SIGINT fix is merged on JPype master, not released | `BE/bench_common.py:25`, jpype PR #1499 | every embedded arm | pin held, recorded per row | NEXT INSTRUMENT | "Moving the pin is a deliberate edit ... between campaigns" (CAMPAIGN row 73). Re-A/B the next JPype release with `ab.py` first |

### 2b. Best-practice findings (UA six DIFFER rows, BR)

| # | UA / BR row | what the harness does for the ArcadeDB arm | follows the engine authors? | action | reason |
|---|---|---|---|---|---|
| 7 | D1 / R06 parallel and buckets | LineItem: `CREATE DOCUMENT TYPE LineItem BUCKETS` = writers x `BENCH_ARCADE_BUCKETS_PER_WRITER` (default 1), `insert_many(parallel=True)`, executor sync set (`BE/l1_tpc.py:1078-1103`, `1173-1175`; `bench_common.py:411-420`) | yes, it is lvca's #8478 answer verbatim; the DIFFER is about our import.md wording, not the harness | NONE | harness is the aligned side |
| 8 | D2 / R10 async SQL command path | no `async_executor().command` anywhere; bulk goes through createRecord via `insert_many(parallel=True)` | yes | NONE | docs-only DIFFER |
| 9 | D3 / R14 commitEvery | `commit_every=10_000` for ts_doc (`BE/l4_tsbs.py:271`); LineItem commits writers x executor commit size (`BE/l1_tpc.py:1096`); no `IMPORT DATABASE` use | yes (lvca: "10_000 is a good value") | NONE | docs-only DIFFER |
| 10 | D4 / R09, R08 index before vs after the load (lvca: "Create any indexes after the load, not before") | BEFORE the load: `Part/OrderNew/Crud` UNIQUE_HASH (`BE/l1_tpc.py:1105-1117`), `Person.id` UNIQUE (`BE/l2_graph.py:216`), ts_doc `UNIQUE (host, ts)` (`BE/l4_tsbs.py:250`), `Product(pid)` (`BE/e2_hybrid.py:241`), sparse `LSM_SPARSE_VECTOR` (`BE/l3_sparse.py:189`). AFTER: LineItem `l_shipdate` (index_s about 6 s at tpch1 in the pass-1 rows copy), dense and e2 vector indexes (`BE/l3d_dense.py:654-660`, `BE/e2_hybrid.py:283`) | partly; no measurement of ours says before or after changes ArcadeDB's totals | DECLARE now; NEXT INSTRUMENT if D4 (planned in UA section (a)) shows a gain | measure D4 on 26.10.2 and 26.11.1 first (#10334 changes the answer for UNIQUE LSM). Hash indexes are the upstream-recommended type for equality keys, so the l1 choice stands |
| 11 | (same) the timing consequence | for the before-load arms the index DDL times as almost nothing: pass-1 rows `arcadedb_ts_doc` ts100 have `index_s` 0.04 against `load_s` 27.05 and `index_before_load` False; comparators that build after the load show a real `index_s` | the split reads as "ArcadeDB's index is free", the case `index_before_load` exists for (`bench_common.py:484-494`, SurrealDB sets it, `BE/l4_tsbs.py:1434`) | FIX NOW (report-time flag, no re-run) | set `index_before_load` for ArcadeDB arms whose index DDL runs on an empty type (ts_doc, l2 Person, e2 Product, sparse), at export time or in the adapter before the qR stages; the load total is unchanged and honest, only the split is misleading |
| 12 | D5 / R35 PQ | no PRODUCT arm: ArcadeDB is measured at fp32 and INT8 (`QUANTIZATION.md:13`); Qdrant is fp32 and scalar int8 | yes: upstream "INT8 quantization is recommended for all production workloads" (R34) | NONE now; NEXT INSTRUMENT (conditional) | add a PQ arm only after #10514 PRs (#10516, #10517) merge, D5 shows recall and speed, and QUANTIZATION.md's survey gives each comparator its PQ-class arm |
| 13 | D6 / R41 `mutations_before_rebuild` | never set; the vector index is created after the bulk load, so there is no rebuild to delay (`BE/l3d_dense.py:654-660`); `delta_scan_probe.py:74` sets it only inside a probe | yes (default) | NONE | upstream's advice targets inserts into an existing index |
| 14 | R12 to R13, R17, R25 to R28 durability, GraphBatch WAL | async `yes_nometadata` at strict, `use_wal=True`, `expected_edge_count` on l2 (`BE/l2_graph.py:250`, `BE/l3d_dense.py:644`, `BE/e2_hybrid.py:260`) | yes, cites #8287 and #8478 | NONE | |
| 15 | Heap: UA (b)5, upstream says "never pin -Xms to -Xmx when measuring memory" | `-Xms` = `-Xmx` on every JVM arm (`BE/l4_tsbs.py:230-239`, protocol invariant); the memory column is owned memory with the heap printed beside it (DECISIONS #116 item 7, #194) | DIFFER for memory readings | DECLARE now; NEXT INSTRUMENT | working set after a forced GC plus heap used and committed, per phase (DECISIONS #194, humemai#352) is already owed to the post-paper instrument |
| 16 | BR E1/E2, R50 to R54 (read-only close, REPEATABLE_READ count, batch-size heap rule, UDF/callback limits) | harness uses none of them | n/a | NONE | docs and bindings only |

### 2c. Engine fixes from our upstream issues

| # | fix | source | would it change ArcadeDB numbers | workaround in the harness | action |
|---|---|---|---|---|---|
| 17 | GAV point reads 3-6x slower under writes after #10432 (main only, not in 26.10.2) | #10471, fixed by #10496 (perf A/B on the merge still queued, WORKLIST "Routines") | only if the 26.11.1 pin lacks #10496 and an l2 view arm reads after writes (the CRUD phases run at `BE/l2_graph.py:3775`) | none | NONE. Add to the RC gate: confirm #10496 is an ancestor of the 26.11.1 pin |
| 18 | View correctness batch (#10432, #10456, #10457, #10458; #10433 to #10435, #10448) | issues-trail 2026-10-20/21 | the view arm's answers may change; the equivalence gate compares them across engines | none | NONE. The gate catches a digest change |
| 19 | READ_ONLY close rewrites statistics.json | #10507 / PR #10508 | no, harness never opens read-only | none | NONE |
| 20 | `profile=low-ram` loses `maxPageRAM` | #10446, fixed by #10469 (merged 0efb8be908) | no, "Our bindings and benchmarks do not use the profile" (issues-trail 2026-10-20 21:54) | none | NONE |
| 21 | Statement guard, JSONL round trip, non-BMP text, TS batch, HTTP nested list params, offset datetime, index build rollback, view after SUPERTYPE | #10482 to #10491 (all fixed and verified, issues-trail 2026-10-21 12:29) | no lane uses these shapes | none | NONE |
| 22 | PQ: SQL search ignores PQ, no re-rank, FusedPQ codes written but unread | #10514, PRs #10516, #10517 | no PQ arm | none | see row 12 |
| 23 | tpch10 `top_parts` GROUP BY refused at the default query heap budget | #9402, fixed by #9415, in 26.11.1 only | yes, the cell goes from refused to measured | override `BENCH_ARCADE_QUERY_MAX_HEAP_RAM_MB`, default OFF (`BE/runner.py:3170`, CAMPAIGN row 77); page declaration `export_web._top_parts_refusals` (`BE/export_web.py:7001`, row 79) | NONE now. REMOVE WHEN the 26.11.1 rows are clean; remove the declaration and keep the override off or delete it in the #189 sweep |
| 24 | Served `/api/v1/batch` body limit of 100 MiB | 26.10.1 default; our override | n/a | `HTTP_BODY_MAX_OPT` (`BE/runner.py:399-411`, CAMPAIGN row 75), stamped on rows | NONE. KEEP; re-read the default at the 26.11.1 pin, drop only if the default no longer refuses the payload |
| 25 | View must NOT list the `Message` supertype on 26.10.x (Q8 = 0 bug) and MUST list it from 26.11.1 (PR #9320) | WORKLIST "26.10.1 queue plan" item 4 | yes for graph analytics on the view arm | `_gav_types()` lists the sublabels only (`BE/l2_graph.py:285-290`) | DECLARE (the page prints `gav_types`). Change `_gav_types()` in the 26.11.1 prep and add a test that the covered types match the pin |
| 26 | Sorted index build chosen automatically from 10,000 records (UNIQUE LSM), NOTUNIQUE build correctness | #10334, #10267, #10422, #10475 | possibly `index_s` for the after-load `l_shipdate` index (`BE/l1_tpc.py`, NOTUNIQUE) | none | NONE. The scripted 26.10.2 vs 26.11.1 comparison will show it; the report names it as a cause |
| 27 | `txWalGroupCommit` (26.11.1) | settings page, UA (b)4 | only if on by default in the pin, for concurrent commits | none | NONE until the 26.11.1 default is read; DECLARE if on |
| 28 | Any engine fix landing mid-campaign | CAMPAIGN rule above | | | NONE: "a dated changelog entry and a candidate for the next re-pin" |

### 2d. Methodology and comparator changes

| # | change | source | affects | plan exists | action |
|---|---|---|---|---|---|
| 29 | Laptop `ab.py --noise` gate, nightly A/B timer, noise sampler | WORKLIST rows 55, 31 (off in December), memory "laptop-timing-via-ab-py" | laptop evidence only; no mini cell | yes | NONE |
| 30 | One ArcadeDB version at a time; scripted 26.10.1 vs 26.10.2 comparison, then removal sweep | DECISIONS #189, WORKLIST row 24 | page data, tests, docs | yes | NONE; DECLARE the engine+bindings confound (row 1) |
| 31 | Cap rule (10x the slower of ArcadeDB and the median engine, floor 1800 s; censored arms not run larger) | DECISIONS #188, #329, `cap_rule_2610.json` | qP24 onward, qR, report time for all rows | yes | NONE |
| 32 | Failure triage before any repair; resource values judged; disk readings are persisted footprints (FalkorDB relaxed SAVE) | DECISIONS #192, #193, #350, #351 | comparators; repairs qR17 to qR20 | yes (WORKLIST "Pending user decisions") | NONE |
| 33 | Memory column = owned memory (anonymous + shared) | #194, #354 | page column, every row already carries it | yes | NONE |
| 34 | Per-phase memory, post-GC working set, disk per phase | DECISIONS #194, humemai#352 | all arms | yes, "first full run after the paper" | NEXT INSTRUMENT |
| 35 | Second `avg(uu)` column in time-series `q_orderlimit`, `res_*_profile` fields, new instrument id | DECISIONS #185 (`BE/l4_tsbs.py:287-302` unchanged) | l4, all engines | yes | NEXT INSTRUMENT. DECLARE the saturated query on the l4 page now (WORKLIST "Next", about Oct 22) |
| 36 | Default-off switches planned to go ON at the 26.11.1 re-measure: `BENCH_ARCADEDB_HTTP_CLIENT=lean2` and the official driver as served headline (#171), PG wire A/B (#166), `BENCH_SPARSE_WARMUP` and `BENCH_CPU_DMA_LATENCY_US` (#177), `BENCH_DENSE_ID_INDEX` (#178), `to_arrow` as the headline for l4 `q_high`/`q_groupby` (#170 amendment; the harness still uses `.to_list()`, `BE/l4_tsbs.py:278-302`), `BENCH_ARCADEDB_TS_NDJSON` (measured mixed, stays off) | CAMPAIGN rows 81, 82, 84, 85; `BE/runner.py:3245-3251` | ArcadeDB served arms; sparse and every sub-ms cell for all engines; 7 dense engines | CONTRADICTION: WORKLIST "Next" row 28 lists `BENCH_DENSE_ID_INDEX` and TS `to_arrow` in the 26.11.1 prep "on pass 1's instrument", while #177 and #178 say the comparators are re-run in that batch and #185/#186 say the carried comparators and the instrument stay | NEXT INSTRUMENT for turning any of them ON in a headline; DECLARE now. Needs a user decision before Nov 5 (section 4) |
| 37 | Restart lane: PostgreSQL reattaches with autocommit on; vector fixed read taken once settled | #330, #338 | comparators; qR16 reruns MongoDB small dense | yes | NONE. These are repairs, not definition changes |
| 38 | Lifecycle, cold-open and durability class definitions | no commit to `l5_lifecycle*.py`, `e3_recovery.py` or the #81 durability code beyond #330/#338/#350 in the window | all | n/a | NONE |
| 39 | Reps 4-5 of comparators run on code that changed after reps 1-3 (#306, #330, #338, #345, #350, #354) | WORKLIST "Rules that ride along": compare the two batches before pooling | comparator pooling | yes | NONE; run the batch comparison at pass-2 landing |
| 40 | Milvus: recommended Docker Compose standalone; search equal, build side differs | WORKLIST row 8 (branch `milvus-compose-ab`, commit 3037c430e0), the user 2026-10-19 | Milvus ingest and index rows | yes, after the qR pass (about Oct 26) | FIX NOW (scheduled): the standalone rows run a setup Zilliz does not recommend; this is the fairness rule, and the plan is already decided |
| 41 | SurrealDB embedded arm is Python SDK `surrealdb==2.0.0` (core 2.3.10), a major version behind the v3.2.4 server; 3.x SDK still beta | DBBENCH-MIGRATION P2 per-vendor additions | SurrealDB embedded rows | yes: ask the vendor; re-measure at SDK 3.0 stable, keep the old row | NONE now (comparator living pin); the re-measure is a new row beside the old one |
| 42 | FAIRNESS, PROTOCOL, COMPARATORS, PAGE-SPEC, CAMPAIGN slimming; RESULTS-MAP folded into PUBLISHING | #361 to #374 | docs | n/a | NONE. Caveat in DBBENCH-MIGRATION "Open before P4": about 300 private DECISIONS/BUGS citations in tracked docs |
| 43 | DBBench page switch, code move to humemai/dbbench (mid-November), bindings move | DECISIONS #180, #182, #190; DBBENCH-MIGRATION P1, P4 | paths used by mini's stage scripts | yes, "never while a pass runs" | NONE |

### Counts

One class per row, 43 rows. Where a row names two classes (10, 12, 15, 36) it is counted under the first, and the second appears in section 4. FIX NOW 3 (rows 1, 11, 40). NEXT INSTRUMENT 6 (rows 4, 6, 12, 34, 35, 36). DECLARE 3 (rows 10, 15, 25). NONE 31.

## 3. FIX NOW items

1. Row 1: set `export_web._BINDINGS_FASTER_FROM` (`BE/export_web.py:3309`) from "26.11.1" to the first wheel that carries #277, #281, #286, #295, #320, which is 26.10.2 (tag 6a1f0126ed, 2026-10-16). Verify the PyPI wheel's package version and bindings commit, change the constant plus `test_next_remeasure_line.py`, before the qR rows land (about Oct 26) and before the page switch (about Oct 23 to 28). Without it the page tells readers the 26.10.2 embedded rows predate a speedup they already contain.
2. Row 11: flag the ArcadeDB arms that create their index on an empty type as `index_before_load`, so the near-zero `index_s` (0.04 s against 27.05 s `load_s` for `arcadedb_ts_doc` ts100) does not read as a free index beside comparators that build after the load. Report-time only; the totals are right.
3. Row 40: the Milvus Compose re-measure (merge `milvus-compose-ab` right before generating the stage; WORKLIST row 8). Already decided and scheduled; listed because it is a fairness correction to published comparator rows.

Not FIX NOW, but a decision the user must take before the 26.11.1 prep (about Nov 2): row 36. The notes contradict themselves. Recommendation: for the paper keep every switch OFF (the instrument is frozen, #185), drop `BENCH_DENSE_ID_INDEX` and TS `to_arrow` from the "26.11.1 prep" line in WORKLIST, and where a comparison is wanted add a stamped sensitivity arm beside the headline instead of replacing it. Flip them ON in the next instrument.

## 4. Proposed contents of the next instrument (after the paper; id `2026-11` or later, every arm re-run)

1. `avg(uu)` second column in l4 `q_orderlimit` and the `res_*_profile` fields (DECISIONS #185).
2. Memory and disk per phase: exact peaks via `memory.peak` resets, owned memory per phase, JVM working set after a forced GC with heap used and committed, disk per phase (#194, humemai#352); JVM arms not pinned `-Xms` = `-Xmx` when memory is the measurement, or both printed (row 15).
3. The planned switches ON, for all engines at once: sparse untimed warm-up, idle-state hold, dense id index on the seven engines, large-result reads on each engine's documented best path (`to_arrow` for ArcadeDB, Arrow/`fetchnumpy` for DuckDB), served client headline decision (official driver vs lean vs PG wire) with the others as sensitivity rows (DECISIONS #166, #170, #171, #177, #178).
4. Index timing: one rule for every engine. Either index after the load (lvca) with `index_s` real, or `index_before_load` flagged; choose after the D4 A/B on the 26.11.1 jars (row 10).
5. A PQ arm for ArcadeDB, only with merged #10516/#10517, D5 evidence, and PQ-class arms for the comparators in QUANTIZATION.md (row 12).
6. `_gav_types()` lists the `Message` supertype; a test ties the covered types to the engine pin (row 25).
7. JPype pin reviewed against the next release (row 6), bindings commit recorded per row, the pin test updated.
8. `insert_dataframe` / `insert_arrow` or `insert_columns` for ArcadeDB loaders only where each comparator uses its own columnar/Arrow bulk path (row 4); sparse generator yields NumPy and each adapter converts inside its own timer (CAMPAIGN section 7 "detail behind item 8").
9. Optional: a read-only reopen lifecycle condition, only with DuckDB `read_only`, SQLite `mode=ro` and the other embedded engines' equivalents (row 5).
10. Comparator pins that are not instrument changes but ride along: SurrealDB SDK 3.0 when stable, Milvus Compose, Apache AGE after #2577 is backported.

Unverified in this audit: the PyPI 26.10.2 wheel's embedded bindings commit (assumed to be the fork tag 6a1f0126ed because WORKLIST row 2 pins "PyPI wheel by sha256" for pin e854692736); `txWalGroupCommit`'s default in 26.11.1; whether `l2` runs reads after writes on a view arm (row 17). No performance numbers are quoted from outside named files: the index_s, load_s and ingest_s figures come from `repros/gap-triage-20261021/rows-20261021.jsonl`.
