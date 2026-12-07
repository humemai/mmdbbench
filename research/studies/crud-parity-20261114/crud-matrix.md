# CRUD matrix of the Python bindings, both wheels (read-only inventory, 2026-11-14)

PRIVATE working note (it quotes `.notes/`). Do not copy text from it into a public issue; the numbers are generated from result files by `build_matrix.py` in this folder (template `template.md`), never typed. Nothing was run, built, posted or pushed to produce it.

Scope: every create, read, update and delete path of `arcadedb` (native, ctypes plus GraalVM native-image library) and `arcadedb-jvm` (JPype), what is measured on which build, what is not, what is filed. Tracker: ArcadeData/arcadedb-python#315.

## 1. The finding that changes decisions

1. **Nothing has been measured native against JVM on `26.11.1.post2`, the pair users now install.** Every valid cross-wheel figure on a released pair (reads in result-transport ab2 and ab3, OLTP and concurrency in concurrency-oltp ab) is on `26.11.1` (bindings 2f28a328be); the only others are clean cells of the dev-pair which-package ab2. The wheel-versus-wheel A/Bs of post1 (bindings-post1-glue ab2) ran the CI candidate against `26.11.1` on one wheel at a time and never pair the two wheels. The result-transport re-pin to post2 is announced in the README amendment of 2026-11-14 02:25 KST (`ab4` on the 26.11.1 pair was withdrawn before any run) but its new README section did not exist when I read the file on 2026-11-14, so no post2 study is runnable yet.
2. **The native columnar readers are FIXED in post1 and post2 by #331, but only information medians exist after the fix, and they still show a gap at 1M rows.** In bindings-post1-glue ab2 (information figures, no interval, no paired ratio, narrow table, candidate wheels): native over JVM ratio of medians for `to_arrow` is 1.38 (26.11.1 pair) then 0.91 (candidate pair) at 100k rows and 2.61 then 1.94 at 1M rows; `to_columns` 1M 2.33 then 1.85; `to_dataframe` 1M 2.04 then 1.83. These are medians of single arms in one study (native `to_arrow` 1M 2.136 s to 1.550 s, JVM 0.818 s to 0.800 s), indicative only, and the table and harness differ from result-transport (the same ratio of medians on the 26.11.1 pair is 2.61 here against 3.356 [3.289, 3.436] J (ab2) there), so compare before and after inside this study only. The 2.2 to 15.6 times of #312 is the stale pre-#331 baseline (26.11.1) and must not be quoted as the current state.
3. **The row read paths users call most (`to_list`, `list(rs)`, `iter_dicts`, `iter_dict`, `iter_get`, `count`, and the two `_rec` variants) have never produced a valid figure on any pair.** The study requested 15 paths; cells exist for 7 (first, to_json_list, iter_json_batches, to_columns, to_arrow, to_dataframe, to_polars); never measured on the release pair: iter_get, iter_dict, iter_dicts, list_rs, to_list, count, to_list_rec, iter_get_rec.
4. **The one-row OLTP gap is on 26.11.1 only and is not on GitHub.** concurrency-oltp ab (ab-score.md `Result: ok`) has the JVM wheel faster on create (1.626 [1.600, 1.745]), update (1.252 [1.193, 1.276]), lookup (1.267 [1.165, 1.315]) and select (1.104 [1.080, 1.123]) totals (native over JVM, above 1 JVM better). The verdict is in OPEN-ITEMS rows 4 and 40 (a grep of DECISIONS finds only scheduling mentions) and a GitHub search of the repository for `oltp` finds nothing, so there is no issue for it, and #317 (the native one-row issue) is open with the post1 fix measured GRAY. The only other cross-wheel one-row figures (which-package ab2, dev pair, clean cells in a study that ended WEAK as a whole) point the other way at 10k documents: native over JVM create 0.847 [0.817, 0.858], update 0.733 [0.694, 0.767], lookup 0.978 [0.968, 0.998], select 0.542 [0.535, 0.556]. The two studies differ in workload (documents against a reopened 200k-vertex graph with edges) and in pin, so neither says which wheel wins one-row operations on post2; one study on the post2 pair has to settle it.
5. **Delete has no study and no issue on either wheel** (native `Document.delete()` runs a SQL `DELETE` statement per record; the JVM wheel calls the Java record). Bulk update and delete (#360) was prepared in October and never run.

## 2. How to read this

Pins (the tag a figure was measured on decides whether it can be used for a post2 claim):

| label | meaning |
|---|---|
| 26.11.1 | released 2026-11-05, bindings 2f28a328be, engine a3a5d12457 |
| post1, post2 | tags `26.11.1.post1` (dbe1670) and `26.11.1.post2` (1454809); wheels only, same engine |
| dev | CI wheels `26.11.1.dev0` before the release (bindings 4d012f3114 to dd45b53947, engine e353330c5c); native-versus-native studies of merged PRs |
| cand | CI wheels of the `release/26.11.1` line before post1 (native 144091c9, JVM 7cc57106) that the post1 A/Bs used; not the published post2 files (the owner says so on #316, #317, #324) |

Ratios: cross-wheel figures are native over JVM (above 1 the JVM wheel is better). Wheel-versus-wheel figures are B over A (below 1 B is faster). Intervals are the 95 percent bootstrap of the median of paired ratios from `ab.py`. A study that ended WEAK at its cap reports nothing for its weak figures; `night_score.sh` counts pairs only, so every verdict here is read from `ab-score.md` or the study scorer.

PR to tag (generated by `git merge-base --is-ancestor` on the merge commit, tags fetched):

| PR | state | base | title | in 26.11.1 | in post1 | in post2 |
|---|---|---|---|---|---|---|
| #147 | MERGED | main | native: shorter Python call path for a point read (port of #525) | yes | yes | yes |
| #152 | MERGED | main | native: skip the decode hook when a reply holds no tagged value | yes | yes | yes |
| #201 | MERGED | main | Native: run_in_transaction takes the commit-count witness from the begin reply (4 to 3 cross | yes | yes | yes |
| #202 | MERGED | main | Native: record ids go to the engine as a parameter, not in the statement text | yes | yes | yes |
| #214 | MERGED | main | JVM read path: fewer crossings per call (get_raw, one, count, lookup_by_key, transaction mar | yes | yes | yes |
| #226 | MERGED | main | Native transactions: no JSON decode for a status the caller does not read | yes | yes | yes |
| #230 | MERGED | main | Native point operations: cut the repeated Python work around the one crossing | yes | yes | yes |
| #233 | MERGED | main | JVM readers: a record or row to dict, the property names and result-set iteration in one cro | yes | yes | yes |
| #236 | MERGED | main | insert_many (JVM build): pause the cyclic garbage collector for a list or tuple input | yes | yes | yes |
| #241 | MERGED | main | JVM async executor: define each JPype proxy class once per process, not once per callback | yes | yes | yes |
| #242 | MERGED | main | Native iter_json_batches reads the cursor one batch at a time | yes | yes | yes |
| #320 | MERGED | main | JVM to_json_list: a FLOAT and a float32 float[] arrive as the exact double, as on the native | no | no | no |
| #321 | MERGED | main | Native columnar readers: infer Arrow types first, skip per-key and per-row steps, one _kind  | no | no | no |
| #326 | MERGED | release/26.11.1 | 26.11.1.post1 prep: JVM to_json_list float parity (#320) and native columnar reads (#321) on | no | yes | yes |
| #327 | MERGED | release/26.11.1 | Native: read each library reply from its address, one copy, freed once (closes #323) | no | yes | yes |
| #328 | MERGED | release/26.11.1 | Native insert_columns(parallel=True) takes the columnar entry (closes #325) | no | yes | yes |
| #329 | MERGED | release/26.11.1 | Native: a created or updated record reads its row in the statement's crossing (closes #317) | no | yes | yes |
| #330 | MERGED | release/26.11.1 | insert_many and create_vertices: check the rows in the one json.dumps pass, not in a loop be | no | yes | yes |
| #331 | MERGED | release/26.11.1 | Native: column frames for to_arrow, to_columns, to_dataframe and to_polars, read by the deco | no | yes | yes |
| #333 | MERGED | release/26.11.1 | Native columnar insert: date-time, date, decimal and bytes columns stay columnar (refs #316) | no | yes | yes |
| #334 | MERGED | release/26.11.1 | JVM insert_columns: a column of str and None crosses as one UTF-8 blob plus int32 offsets (r | no | yes | yes |
| #335 | MERGED | release/26.11.1 | insert_dataframe and insert_arrow: a vertex type loads through the columnar insert (refs #31 | no | yes | yes |

#320 and #321 merged to main; their content reached post1 as the cherry-picks of #326 (the merge commits themselves are not ancestors of the tags, hence the `no`).

## 3. Matrix

Columns: operation, native status, JVM status, evidence (study folder, ab-score.md verdict, pin, issue or PR), what is VALID, what is WEAK or never measured, open issue or PR, priority guess with reason. Priority: P0 = measure before anything else (it decides what to fix), P1 = fix or measure next, P2 = soon, P3 = later.

### 3.1 Create

| operation | native status | JVM status | evidence | VALID | WEAK or never measured | open issue or PR | priority |
|---|---|---|---|---|---|---|---|
| C1 insert one row via SQL (`db.command("sql", "INSERT ...")` in `run_in_transaction`) | works; one ctypes crossing per statement, reply decoded in Python (single copy since #327, post1) | works; a statement call through JPype | concurrency-oltp-ab-laptop-20261026 ab, `Result: ok`, pin 26.11.1; which-package ab2 (dev, WEAK on other figures) | oltp1 create (INSERT plus CREATE EDGE, 20k ops, 200k-vertex graph) native over JVM 1.626 [1.600, 1.745], p50 2.087 [1.961, 2.130], p99 2.534 [2.392, 2.958]; peak RSS 0.261 [0.223, 0.265] (native lighter) | post1 and post2 never measured cross-wheel; no INSERT-only figure (oltp1 create includes a CREATE EDGE with two sub-SELECTs); which-package ab2 (dev pair, 10k documents, no edge) has the opposite direction, native over JVM 0.847 [0.817, 0.858], a different workload and a study that ended WEAK, so I do not use it | #317 (open; fix #329 in post1) | P1: JVM faster per create on 26.11.1 (total above) and nothing says what post1 changed cross-wheel |
| C2 object API create (`new_vertex`/`new_document`, `set`, `save`, `new_edge`) | `save()` = one statement plus the first row read; post1 (#329) reads the row in the statement's crossing | JPype calls on the Java record, count of crossings not audited here | bindings-post1-glue ab2 (cand against 26.11.1, native only), also quoted on #317 | native against itself: `save()` of a new vertex 0.911 [0.907, 0.913] (GRAY), `new_edge` 0.930 [0.924, 0.935] (GRAY); the owner reads it as a real but small gain and does not call it a win (#317 comment) | native against JVM never measured for the object API; the published post2 wheel was not re-run; the per-op profile of #229 (microseconds with crossings) is missing | #317 (open) | P2: owner's own open question on #317 |
| C3 `insert_many` (list of dicts) | columnar entry by address for scalar kinds, JSON bulk for the rest; commit every 1,000 rows by default (read at post2) | JSON bulk; the JVM default (10,000 in the study notes) was not re-read at post2 | python-gc-ingest-ab-laptop-20261025 (JVM, dev, ok): library-side pause shipped as #236; native-gc-ingest-ab-laptop-20261104 GRAY, not shipped (#237 closed); native-commitsize-ab-laptop-20261025 (ok); ingest-integrity-stress-20261110 and ingest-crash-20261110 (correctness, untimed) | JVM `insert_many` of 500,000 dicts, B (`gc.disable()`) over A, insert wall 0.854 [0.797, 0.875]; integrity: 56 (wheel, path) pairs, 16800 cycles, 0 silent losses or changes (stress covers `many` and `many_par`); crash: cand_jvm: 1 of 290 kill cycles failed (bound below 1.0 percent at 95 percent when 0); cand_native: 0 of 239 kill cycles failed (bound below 1.3 percent at 95 percent when 0); rel_jvm: 0 of 319 kill cycles failed (bound below 0.9 percent at 95 percent when 0); rel_native: 0 of 293 kill cycles failed (bound below 1.0 percent at 95 percent when 0) | native against JVM `insert_many` never paired; only the mini paper pass (DECISIONS #299, n=1 to 4, native build_s above the JVM's on the tpch loads per the DECISIONS #299 text, later split by #300: the dense-vector gap is the index build) and the running post2 n=3 chain, neither an ab.py A/B; `insert_many` against plain SQL INSERT loops never run | #356, #353 (both open, prepared, no result) | P1: ingest is the paper's path and has no paired figure on post2 |
| C4 `insert_columns` (dict of numpy columns, `parallel=True`) | columnar entry; post1 keeps it for date, date-time, decimal, bytes columns (#328, #333) | one UTF-8 blob plus offsets for string columns (#334, post1) | bindings-post1-glue ab2, `Result: ok`, cand against 26.11.1 | native `parallel=True` LineItem-like load B over A 0.480 [0.478, 0.482] (WIN), date column 0.316 [0.314, 0.318] (WIN), control 1.015 [1.013, 1.021]; JVM string columns 0.779 [0.756, 0.813] (WIN) | native against JVM never; memory of the date-column batch is higher (#316 comment) | #316, #324 (open, fixes merged in post1) | P2: each wheel improved, the pair never compared |
| C5 `insert_dataframe` / `insert_arrow`, document type | columnar | columnar (Arrow to Java arrays) | bindings-ab-laptop-20261023 re-pinned, NEVER RUN (#353, P4) | nothing valid on a released pair | all of it | #353 | P2 with C4 |
| C6 `insert_dataframe` / `insert_arrow`, vertex type, vector column | through the columnar insert since #335 (post1) | same; Arrow vector conversion fixed in post2 | post1 A/B ab2: DURABILITY-CONFOUNDED (WAL not matched); arrow-vector-fix-ab-20261110 ab2 `Result: ok` (JVM, WAL matched): FIX CONFIRMED (DECISIONS #314); controls: native 0.755 [0.749, 0.757], JVM 0.544 [0.527, 0.546] (both WIN) | JVM vector vertex load faster in all six gating cells (DECISIONS #314) | memory: JVM peak RSS above 26.11.1 on the vector shape (table in #348); native vertex load confounded by the WAL, never matched | #319, #348 (open) | P3: JVM-only memory, speed already fixed |
| C7 async create (`async_executor().create_record`, `new_edge`, `command`) | works since #67, #80; time series by address (#228) | works; proxy classes defined once (#241, merged) | jvm-async-proxy-ab-laptop-20261104 ab-r4: INVALID (A/A not clean, "report nothing"); stress paths `async_create`, `async_create_par` clean | integrity only (0 silent loss in the stress above) | no speed figure on either wheel for async create; native against JVM never | #306 (asyncio facade, #379 merged) | P3 |
| C8 graph batch (`create_vertices`, `new_edge(s)`) | float32 vectors in a binary side buffer (#224); other props JSON | `float[]` and property shapes fixed (#243) | native-gb-binary-vectors-ab-laptop-20261104 ab: SHIP (dev, native only) | native load B over A: sift 0.517 [0.515, 0.520], deep 0.218 [0.217, 0.219]; killed `create_vertices` on the JVM wheel can leave part of a call (DECISIONS: docs bullet in post1) | the native vertex route A/B was WAL-confounded (post1 ab2: n_e2_ar, n_g1_df, n_l3d_ar) and never matched; no edge-only study; native against JVM never paired | none open for speed | P2 |
| C9 time-series append (`append_samples`) | numeric columns by address (#228) | boxed path | native-timeseries-binary-ab-laptop-20261104 ab: SHIP (dev, native only) | native ingest wall B over A 0.370 [0.362, 0.390] | JVM wheel never timed; native against JVM never | #315 label `timeseries` | P3 |
| C10 import and export (`import_documents`, `export_database`) | works | works | #369 study (eix) | see #369 | outside this matrix | #369 (open) | P3 |

### 3.2 Read

| operation | native status | JVM status | evidence | VALID | WEAK or never measured | open issue or PR | priority |
|---|---|---|---|---|---|---|---|
| R1 `lookup_by_rid` | one crossing; RID kept in the statement text on purpose (#229) | fewer crossings since #214 | native-point-op-glue-ab-laptop-20261104 ab: SHIP (dev, native only) | native `lookup_by_rid` B over A 0.991 [0.988, 1.000] (no change by design) | cross-wheel never; not in concurrency-oltp | none | P2 |
| R2 point lookup by indexed key (`lookup_by_key`) | one crossing; call path shortened by #147 and #230 | fewer crossings since #214 (get_raw, one, count, lookup_by_key, transaction mark) | concurrency-oltp ab (26.11.1, `Result: ok`); native-point-read-ab-laptop-20261030 ab (dev); native-point-op-glue ab (dev) | oltp1 lookup native over JVM 1.267 [1.165, 1.315], p50 1.412 [1.404, 1.425] (JVM better), p99 0.776 [0.770, 0.798] (native better); native against itself: SQL by id with `first` 0.885 [0.874, 0.890] (#147), `lookup_by_key` 0.777 [0.772, 0.784] (#230) | which-package ab2 (dev pair, documents, UNIQUE key) lookup_key native over JVM 0.978 [0.968, 0.998] at 10k and 0.986 [0.935, 1.03] at 1M documents, select by id 0.542 [0.535, 0.556] and 0.652 [0.626, 0.678]: the direction is the opposite of oltp1 (native faster or equal), a different workload (documents against 200k graph vertices) on a study that ended WEAK; post1 and post2 (#327 reply copy) never measured cross-wheel | #361 (SQL against Cypher, not run), #357 (index read side, not run) | P1: the agent-memory read path, JVM faster at the median |
| R3 SQL select by id, `first()` / `one()` of a one-row result | up to 256 rows are encoded eagerly into the first reply (`_FIRST_BATCH`, still in post2) | one crossing, one row (`RowAccess.firstAndClose`, read at post2) | concurrency-oltp ab (26.11.1); bindings-readpath-profile-20261109 (untimed profile, 26.11.1, no speed claim) | oltp1 select native over JVM 1.104 [1.080, 1.123], p50 1.226 [1.189, 1.247] (JVM better), p99 0.526 [0.515, 0.533] (native better); profile (untimed, 26.11.1): a first batch of 1 row instead of 256 costs narrow 0.16 x the default / wide 0.02 x the default | the cost of `first()` on wide rows and big results is in R4; post2 unmeasured | none (only a code-reading comment on #312, 2026-11-09) | P1 |
| R4 `first()` on a large or wide result | eager 256-row JSON first batch (also what a columnar read still starts with after #331) | one crossing, one row (`firstAndClose`) | result-transport ab2 and ab3 (26.11.1, WEAK as a whole; only non-weak cells used) | `first` native over JVM: narrow 1M 1.311 [1.289, 1.335] J (ab2); wide 100k 11.494 [11.236, 11.494] J (ab3); vec128 1M 3.584 [3.413, 3.690] J (ab2); vec768 1M 9.434 [9.174, 9.524] J (ab2) | narrow 100k: weak in ab2 and ab3, not reportable; wide 1M: weak in ab2 and ab3, not reportable | #312 (comment only) | P1: the wide-row cells above are the largest cross-wheel ratios of any path on 26.11.1, no own issue, a constant fix |
| R5 row reads: `to_list`, `list(rs)`, `iter_dicts`, `iter_dict`, `iter_get`, `count`, `to_list_rec`, `iter_get_rec` | JSON rows through `_drain_dicts` (retained after #331 for the row APIs and the first reply); reply read from its address since #327 (post1) | typed JSON from the bridge (`TypedRows`); records and rows cross once each since #233 | result-transport-ab-laptop-20261026: `ab` (dev, WEAK), `ab2`, `ab3` (26.11.1, WEAK): no cells for these paths | nothing | NEVER measured on the release pair or on post2 (iter_get, iter_dict, iter_dicts, list_rs, to_list, count, to_list_rec, iter_get_rec); the 1k figures were withdrawn (cold first calls, DECISIONS #291) | #358 (open, planned) | P0: these are the default reads; no figure says which wheel is faster or by how much |
| R6 `to_json_list`, `iter_json_batches` | JSON path, as R5 | `iter_json_batches` and `to_json_list` through the bridge | result-transport ab2 (26.11.1) | native over JVM at 1M rows: narrow `to_json_list` 0.995 [0.987, 1.005] = (ab2), `iter_json_batches` 1.021 [1.013, 1.034] J (ab2); vec128 `to_json_list` 0.201 [0.195, 0.212] N (ab2), `iter_json_batches` 0.296 [0.292, 0.300] N (ab2) (JVM slower on vec128) | post1 changed both sides after the measured pin: JVM floats render as exact doubles (#320), native replies are read from their address (#327); the vec128 JVM-slower figures are therefore stale; not measured on post1 or post2 | #314, #358 (open) | P1 |
| R7 columnar reads: `to_arrow`, `to_columns`, `to_dataframe`, `to_polars` | **FIXED in post1 and post2 by #331 (column frames, `arcadedb_n_next_col`, decoder shared with the JVM wheel), NOT yet measured on post2**; leftovers: first reply still JSON, `_drain_dicts` and the old row path not retired, a query that fails mid frame stream has no test (stated in the PR text) | typed column buffers from `ColumnBatcher`, unchanged | result-transport ab2 and ab3 are the stale pre-#331 baseline (26.11.1); post-#331 only INFO medians (bindings-post1-glue ab2) | baseline (26.11.1, native over JVM): `to_arrow` narrow 1M 3.356 [3.289, 3.436] J (ab2), wide 1M 3.906 [3.690, 4.049] J (ab2), vec128 1M 12.346 [11.765, 12.821] J (ab2); `to_columns` narrow 1M 2.519 [2.481, 2.604] J (ab2); `to_dataframe` narrow 1M 2.232 [2.193, 2.278] J (ab2); `to_polars` narrow 1M 3.300 [3.175, 3.436] J (ab2); after #331 (INFO, ratio of medians): see section 1 point 2 | everything after #331 is unscored; the 100k cells of narrow `to_columns`, `to_dataframe`, `to_polars` were weak in ab2 and ab3 | #312 (open, stale baseline), #331 merged, #322 (reader) | P0: the owner's first-named gap; a matched A/B on post2 decides whether more work is needed |
| R8 streaming read (`iter_chunks`, `iter_json_batches`) | reads the cursor one batch at a time since #242 | native cursor in the bridge | native-streaming-ab-laptop-20261104 ab: SHIP (dev, native only) | native peak RSS B over A 0.286 [0.284, 0.289], wall 0.958 [0.952, 0.966] at 1M rows | cross-wheel memory per phase never measured (#315 asks for it) | #315 | P3 |
| R9 batched Arrow reader / `__arrow_c_stream__` | not implemented | not implemented | none | none | `to_arrow` materialises the whole table on both wheels; no peak-memory figure | #322 (open) | P2 |
| R10 graph reads through the API (`get_out_edges`, `get_in_edges`, `Edge.get_in/get_out`) | RID as a parameter (#202) and a shorter call path (#230) | record and row readers cross once each since #233 | native-point-op-glue ab (dev, SHIP); native-rid-param ab2 and ab (dev, ok); JVM #233 SHIP by its PR comment | native `get_out_edges` B over A 0.843 [0.836, 0.849] (#230); `save` with RID parameter B over A 0.857 [0.853, 0.864] in ab2 and 0.805 [0.801, 0.809] in ab (two runs that disagree beyond their intervals) | cross-wheel never; Cypher 2-hop readers only inside the concurrency-oltp mixed rows | #361 | P2 |
| R11 language per query shape, index type on reads | n/a | n/a | sql-vs-cypher and index-types-read studies prepared | nothing | both never run | #361, #357 (open, tier 3) | P3 |
| R12 reopen an existing database, first query, JVM cold start | open plus first call | JVM start plus first call (idle RSS higher) | reopen-first-query-ab-laptop-20261026 re-pinned to 26.11.1 on 2026-11-06, never run; which-package ab2 `cold` unit (dev) | cold create plus first query native over JVM 0.163 [0.157, 0.173] (native faster, dev pair, not a reopen) | reopen, first vector query and heap floor never measured on any pair | #355, #313 (open) | P1: agent-memory sessions reopen constantly |

### 3.3 Update

| operation | native status | JVM status | evidence | VALID | WEAK or never measured | open issue or PR | priority |
|---|---|---|---|---|---|---|---|
| U1 update one row via SQL (`UPDATE V SET val=? WHERE id=?` in `run_in_transaction`) | one statement crossing plus transaction crossings (3 since #201) | one statement call | concurrency-oltp ab (26.11.1, `Result: ok`) | native over JVM total 1.252 [1.193, 1.276], p50 1.290 [1.248, 1.365], p99 0.484 [0.460, 6.562] (interval spans 1.0: no difference at p99); which-package ab2 (dev, 10k documents) native over JVM 0.733 [0.694, 0.767] in the other direction, WEAK study, not used | post1 and post2 never cross-wheel; no update at 1M rows | #317 (open) | P1 |
| U2 object update (`set()` then `save()`) | SELECT plus UPDATE with the stale-record check in Python; lost-update fix #194; post1 reads the row in the statement's crossing (#329) | direct Java calls | bindings-post1-glue ab2 (cand against 26.11.1); native-save-echo ab (dev): GRAY final, PR #246 closed | native `save()` after `set()` B over A 0.947 [0.939, 0.952] (GRAY); merging only changed values on a 20-property record 0.797 [0.792, 0.802] (GRAY, not shipped: speed is the only motive) | native against JVM never; the JVM object-update path never timed | #317 (open) | P2 |
| U3 bulk update (one `UPDATE ... WHERE`, key loop, record-API loop, UPSERT loop) | works | works | bulk-update-delete-ab-laptop-20261026, re-pinned to 26.11.1 on 2026-11-06, NOT RUN (its dry run failed on lint on 2026-11-07; OPEN-ITEMS row 47: tier 3, no deadline) | nothing | all of it, both wheels, the share sweep and the N-10 cost | #360 (open) | P1 under the new CRUD rule (tier 3 was set before it) |

### 3.4 Delete

| operation | native status | JVM status | evidence | VALID | WEAK or never measured | open issue or PR | priority |
|---|---|---|---|---|---|---|---|
| D1 delete one record (`Document.delete()`) | runs `db.command("sql", DELETE ... WHERE @rid = :rid)` per record (`_native/records.py`, post2) | direct Java `record.delete()` | none found in `repros/` (folder names and READMEs read, not every script) | nothing | all of it: cost, crossings, both wheels | none | P1: a SQL statement per record against a direct Java call, and no figure either way |
| D2 delete one row via SQL (`DELETE FROM V WHERE id = ?`) | statement | statement | none | nothing | all of it | none | P1 (same study as D1) |
| D3 bulk delete and churn | works | works | bulk-delete-reuse-10709-laptop-20261026 ab (ok): engine page reuse after bulk delete; bulk-update-delete (not run) | verdict by its own rule: native: measured, small; jvm: measured, small (it measures reload time and file size after churn, not the delete call) | the delete shapes themselves (one statement, loop, record API) never timed | #360 (open); ArcadeData/arcadedb#10709 (engine) | P2 |
| D4 delete vertex with edges, drop type | `drop_type` on populated types fixed (#164, #166) | works | tests only | correctness tests | no cost figure | none | P3 |

### 3.5 Transactions, concurrency, footprint

| operation | native status | JVM status | evidence | VALID | WEAK or never measured | open issue or PR | priority |
|---|---|---|---|---|---|---|---|
| T1 `begin`, `commit`, `rollback`, `is_transaction_active`, `run_in_transaction` | no JSON decode of the status (#226); commit-count witness from the begin reply (#201) | marks in one crossing (#214) | native-tx-glue ab (dev, SHIP); native-tx-crossings ab (dev, ok); jvm-readpath-glue ab, ab2, ab3 all WEAK or INCONCLUSIVE ("never report") | native begin plus commit B over A 0.576 [0.570, 0.579], empty transaction 0.738 [0.735, 0.739] (#226), `run_in_transaction` empty 0.773 [0.770, 0.777] (#201); JVM #214 shipped on a mixed-window A/B in its PR comment | begin and commit cost cross-wheel never; JVM single-thread transaction figure never valid | none | P2 |
| T2 concurrent readers plus one writer, N parallel writers | works | works | concurrency-oltp ab (26.11.1, `Result: ok`, 28 gating figures) | JVM better on every gating figure except mixed_r4 writer p99: total ops native over JVM mixed_r1 1.214 [1.181, 1.229], mixed_r4 1.087 [1.066, 1.104], writers_w1 3.391 [3.284, 3.446], writers_w4 2.177 [2.125, 2.210]; mixed_r4 writer p99 0.664 [0.653, 0.783] (native better) | post1 and post2 never; the engine commit is the same in both wheels on this pair, so the difference is runtime plus glue | none | P1: rerun with T1/C1/U1 in one single-thread study |
| T3 durability settings (WAL off, flush levels, page cache) | works | works | #354 study not run | nothing | per-wheel effect of the settings | #354 (open) | P3 |
| T4 footprint: memory of a tiny or idle database | tiny database costs memory over a bare process (#370 title) | idle RSS higher than native (#315 comment) | oltp1 peak RSS from concurrency-oltp ab | native over JVM peak RSS 0.261 [0.223, 0.265] | #370, #346 are memory studies, not CRUD speed | #370, #346, #313 (open) | P2 |

## 4. Open and closed issues that matter here (filed, so do not file twice)

| issue | state | what it covers | tag status |
|---|---|---|---|
| #315 | open | tracker (widened to all CRUD) | n/a |
| #312 | open | native large reads slower than the JVM wheel | stale baseline: #331 fixed in post1 and post2, unmeasured |
| #358 | open | result transport: every read path, native against JVM | study planned, not run on post2 |
| #323 | open | native reply copied three times | fixed by #327 in post1, never timed |
| #322 | open | batched Arrow reader and `__arrow_c_stream__` | not started |
| #314 | open | float parity of `to_json_list` | JVM side fixed by #320 in post1, issue left open |
| #317 | open | native one-row create and update crossings | #329 in post1, GRAY |
| #316, #319, #324 | open | native datetime columns, vertex-type loads, JVM string columns | merged in post1 (#333, #335, #334) |
| #348 | open | JVM Arrow vertex load memory | speed fixed in post2, memory open |
| #355 | open | reopen and first query | not run |
| #356 | open | `insert_many` and graph batch against plain SQL and Cypher | not run |
| #357, #361, #362 | open | index read side, SQL against Cypher, index before or after the load | not run |
| #360 | open | bulk update and delete shapes | not run |
| #353 | open | bindings-ab ingest, UDF, callback arms on the release wheels | not run, P4 |
| #354 | open | durability settings per wheel | not run |
| #313, #346, #370 | open | JVM cold start, memory ladder, native idle memory | memory studies |
| #306 | open | agent-memory workloads, asyncio facade | #379 merged |
| #229, #213, #225, #227, #228, #243, #371, #318, #325 | closed | point operation, read crossings, transaction decode, row readers, time series, graph batch, glue | merged before or in post1 |

## 5. What has to be measured (timed A/B on the laptop, 5 to 8 h each per the parent's estimate; OPEN-ITEMS row 45 has the wall time of result-transport ab3)

All studies need the pair re-pinned to post2, a README section written before the run, and an A/A control. Order by priority:

1. result-transport on the post2 pair, all 15 paths (the 8 never measured and the 7 whose baseline is stale), 4 widths, 100k and 1M rows. Decides R4, R5, R6, R7.
2. A one-row CRUD study (new, or concurrency-oltp extended) on both wheels, post2: INSERT only, `save()` of a new vertex, SQL UPDATE, `set()` plus `save()`, SQL DELETE, `record.delete()`, `lookup_by_rid`, `lookup_by_key`, select with `first()`, empty `begin` plus `commit`, `count`. Per-operation microseconds with crossings; covers C1, C2, R1 to R3, U1, U2, D1, D2, T1.
3. concurrency-oltp on post2 (T2, C1, U1) if study 2 does not absorb it.
4. bulk-update-delete (#360) on post2 (U3, D3); prepared, needs a clean dry run.
5. reopen-first-query (#355) on post2 (R12); prepared.
6. Ingest paired: wrapper-vs-dsl-load (#356), ingest-index-matrix (#362), bindings-ab ingest arms (#353) on post2 (C3, C4, C5, C8); prepared. The mini post2 chain gives paper rows, not paired ratios.
7. Small new ones: async create and time-series append native against JVM (C7, C9), graph delete (D4), peak memory per phase of the large reads (R8, R9).

## 6. Appendix: result-transport figures on 26.11.1 (the stale baseline of #312; native columnar cells are pre-#331)

Source: `repros/result-transport-ab-laptop-20261026/ab2/ab-score.md` and `ab3/ab-score.md`, copied by script.

### ab2 (26.11.1 pair, bindings 2f28a328be): all 15 paths requested, 7 produced cells


**narrow** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.203 [0.172, 0.347] W | 1.170 [1.087, 1.230] W | 1.311 [1.289, 1.335] J |
| count | - | - | - |
| to_json_list | 0.171 [0.152, 0.204] W | 0.868 [0.858, 0.897] N | 0.995 [0.987, 1.005] = |
| iter_json_batches | 0.264 [0.251, 0.282] W | 0.962 [0.943, 0.971] N | 1.021 [1.013, 1.034] J |
| to_columns | 0.600 [0.543, 0.640] W | 1.912 [1.653, 2.137] W | 2.519 [2.481, 2.604] J |
| to_arrow | 0.808 [0.629, 0.963] W | 2.899 [2.809, 3.096] J | 3.356 [3.289, 3.436] J |
| to_dataframe | 0.878 [0.729, 1.016] W | 2.203 [2.151, 2.398] W | 2.232 [2.193, 2.278] J |
| to_polars | 1.326 [1.170, 1.429] W | 3.322 [3.106, 3.704] W | 3.300 [3.175, 3.436] J |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**wide** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.727 [1.555, 1.789] W | 12.048 [10.101, 12.346] W | 12.987 [11.236, 12.987] W |
| count | - | - | - |
| to_json_list | 0.519 [0.455, 0.567] W | 0.972 [0.943, 1.011] = | 1.060 [1.046, 1.091] J |
| iter_json_batches | 0.831 [0.823, 0.859] N | 1.042 [1.015, 1.070] J | 1.072 [1.022, 1.099] J |
| to_columns | 1.661 [1.443, 1.805] W | 2.632 [2.193, 2.732] W | 3.344 [3.115, 3.460] W |
| to_arrow | 2.066 [1.905, 2.703] W | 3.300 [2.865, 3.356] W | 3.906 [3.690, 4.049] J |
| to_dataframe | 1.901 [1.786, 1.923] J | 1.980 [1.845, 2.079] W | 2.198 [2.045, 2.212] J |
| to_polars | 2.193 [2.119, 2.584] W | 3.135 [2.907, 3.300] W | 3.831 [3.584, 3.984] W |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**vec128** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.445 [0.419, 1.181] W | 3.215 [2.809, 3.300] W | 3.584 [3.413, 3.690] J |
| count | - | - | - |
| to_json_list | 0.088 [0.085, 0.091] N | 0.225 [0.223, 0.228] N | 0.201 [0.195, 0.212] N |
| iter_json_batches | 0.120 [0.115, 0.145] W | 0.245 [0.240, 0.248] N | 0.296 [0.292, 0.300] N |
| to_columns | 3.663 [3.546, 4.184] W | 7.752 [7.407, 7.937] J | 15.625 [14.706, 16.129] J |
| to_arrow | 2.304 [1.866, 2.857] W | 5.814 [5.495, 6.711] W | 12.346 [11.765, 12.821] J |
| to_dataframe | 1.965 [1.590, 2.331] W | 4.167 [3.690, 4.762] W | 7.407 [7.143, 7.519] J |
| to_polars | 3.436 [2.710, 3.788] W | 6.289 [5.747, 7.143] W | 10.638 [10.000, 11.236] W |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**vec768** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.724 [1.534, 3.968] W | 9.259 [8.929, 9.524] J | 9.434 [9.174, 9.524] J |
| count | - | - | - |
| to_json_list | 0.113 [0.107, 0.115] N | - | - |
| iter_json_batches | 0.144 [0.142, 0.154] N | - | - |
| to_columns | 6.135 [3.106, 7.194] W | - | - |
| to_arrow | 3.788 [3.401, 4.695] W | - | - |
| to_dataframe | 2.941 [2.353, 3.106] W | - | - |
| to_polars | 4.673 [3.559, 6.369] W | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### ab3 (same pair; reruns of the weak ab2 paths; the study ended WEAK at its cap)


**narrow** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.213 [0.189, 0.538] W | 1.054 [1.014, 1.160] W | 1.245 [1.232, 1.269] J |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 0.349 [0.302, 0.454] W | 2.008 [1.887, 2.092] W | 2.747 [2.688, 2.755] J |
| to_arrow | 0.576 [0.525, 0.591] W | 2.857 [2.732, 2.924] J | 3.067 [2.950, 3.226] J |
| to_dataframe | 0.672 [0.575, 0.739] W | 2.336 [2.101, 2.639] W | 2.237 [2.212, 2.299] J |
| to_polars | 0.925 [0.803, 1.138] W | 3.623 [3.145, 3.690] W | 3.460 [3.344, 3.484] J |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**wide** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.709 [1.468, 1.880] W | 11.494 [11.236, 11.494] J | 12.346 [10.417, 12.821] W |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 0.785 [0.719, 1.093] W | 2.132 [1.953, 2.288] W | 2.825 [2.755, 2.915] J |
| to_arrow | 2.041 [1.698, 2.083] W | 3.067 [2.747, 3.106] W | 3.610 [3.390, 3.774] W |
| to_dataframe | 1.511 [1.499, 1.792] W | 1.721 [1.672, 2.008] W | 2.083 [1.980, 2.114] J |
| to_polars | 2.404 [1.976, 2.494] W | 3.215 [2.725, 3.610] W | 3.663 [3.571, 3.745] J |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**vec128** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.494 [0.440, 1.110] W | 2.778 [2.012, 3.115] W | 3.311 [3.145, 3.521] W |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 1.261 [0.824, 1.639] W | 7.519 [6.623, 9.259] W | 10.870 [10.309, 12.346] W |
| to_arrow | 0.983 [0.896, 1.351] W | 6.098 [5.376, 7.092] W | 12.821 [11.111, 14.286] W |
| to_dataframe | 0.995 [0.864, 1.068] W | 4.310 [3.571, 4.878] W | 8.065 [7.299, 8.475] W |
| to_polars | 2.114 [1.927, 2.421] W | 6.452 [5.155, 8.547] W | 11.765 [10.638, 12.658] W |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

**vec768** (native / JVM; below 1 native faster; letters N native faster, J JVM faster, = no difference, W weak = not reportable; `-` = path not run in this OUT)

| path | 1k (info) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 2.062 [1.580, 4.184] W | 8.547 [8.264, 8.850] J | 9.174 [9.009, 9.434] J |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 2.924 [2.469, 3.279] W | - | - |
| to_arrow | 2.469 [2.193, 2.667] W | - | - |
| to_dataframe | 1.901 [1.524, 2.421] W | - | - |
| to_polars | 3.448 [2.865, 4.255] W | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |
