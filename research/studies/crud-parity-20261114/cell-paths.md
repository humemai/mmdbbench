# Embedded-arm paper cells: bindings API paths in the timed section, per wheel, and glue sensitivity

PRIVATE working note (the owner's benchmark notes are private; do not paste this into a public issue, PR, or post). Read-only study, nothing was run, built, posted, or pushed. Every number and every file:line below was printed by `build_cell_paths.py` (same folder) from the files named in section 1.

## 0. The answer in one paragraph

13 of 13 paper embedded cells (each runs on both wheels) carry at least one metric whose path share exceeds its own noise or cannot be bounded from the rows; every cell loads inside its own timed `build()`, but that matters only where the share exceeds the noise. Count of cells by path family where the upper bound of the path's share of the metric exceeds the metric's own noise: ingest family 10 of 13, one-row writes and transactions 5, point lookups 4, result readers on query metrics 2. No paper cell calls to_arrow, to_columns, to_dataframe, to_polars, insert_arrow or insert_dataframe (section 3). Details and the exact rule follow.

Metric groups with path share at or below noise on both wheels (clearly insensitive, computed): l1tpc/olap/tpch1 query (SQL aggregate, 1 to 84 rows via to_list); l1tpc/olap/tpch10 query (SQL aggregate, 1 to 84 rows via to_list); l2/oltp/sf1 query (Cypher 2-hop and 3-hop filtered, aggregate result); l2/oltp/sf10 query (Cypher 2-hop and 3-hop filtered, aggregate result); l2/olap/sf1full query (Cypher analytics, 1 to 301 rows via to_json_list); e2/hybrid/e2 engine (CREATE INDEX LSM_VECTOR (index_s)); e2/hybrid/e2_500k engine (CREATE INDEX LSM_VECTOR (index_s)); e2/atomicity/e2 engine (CREATE INDEX LSM_VECTOR (index_s)); e2/atomicity/e2_500k engine (CREATE INDEX LSM_VECTOR (index_s)); l3d/search/small engine (CREATE INDEX LSM_VECTOR (index_s)); l3d/search/small query (vectorNeighbors query + to_list, 10 rows); l3d/search/deep10m engine (CREATE INDEX LSM_VECTOR (index_s)); l3d/search/deep10m query (vectorNeighbors query + to_list, 10 rows).

## 1. Sources and identity

| item | value |
|---|---|
| harness tree read | commit `00f9e7d723876fc7dd8ec37c885dda9f9fc5f69d` (the post2 rerun harness: live pin plus PR 584 plus the wheel names), extracted with `git archive` into `h/` in this folder; line numbers below are that tree's |
| how the wheels are imported | `_arcadedb_import.load()` (file `_arcadedb_import.py` of that tree): imports module `arcadedb` first, falls back to `arcadedb_embedded`. The lanes call `_arcadedb_import.load()`; the older harness pin imported `arcadedb_embedded` directly. Wheels: native = dist `arcadedb`, JVM = dist `arcadedb-jvm`, both import name `arcadedb`; legacy = `arcadedb-embedded` / `arcadedb_embedded` (no rows of it in the files used here). On the native wheel `load()` wraps create_database/open_database to turn `heap_size` and `jvm_args` into isolate arguments |
| rows, base (26.11.1, n=3 per durability class, pin a3a5d1245) | `rows/base_jvm.jsonl` sha256 `758b198311f6...`, `rows/base_native.jsonl` `f902e73c4ac7...`: copied read-only from the mini's `~/fourarm-wt/{jvm,native}/benchmarks/experiments/results/runs_page_a3a5d1245_2611.jsonl` |
| rows, post2 (26.11.1.post2, build-only, n=3) | `rows/post2_jvm.jsonl` `3340b6911dee...`, `rows/post2_native.jsonl` `8919d1455db3...`: from the mini's `~/post2-wt/{jvm,native}/.../runs_page_a3a5d1245_2611_post2.jsonl`. These rows carry the load phase only (`row_kind=build_only` per the post2 runbook), so post2 re-measured the ingest and index figures of each cell, not its query or write timers |
| row counts | base jvm 171, base native 147, post2 jvm 60, post2 native 60 (all backends); embedded-arm rows only are used |
| gav-like row keys found | ['gav', 'gav_types'] |
| paper profile | `make_2611_stages.py` `PROFILES['paper-2611']` drops the second list (sparse, time series, lifecycle) and the quantized dense arms (`DROP_SECOND_LIST`, `DROP_QUANTIZED_DENSE`, lines 449 and 459); so the 13 cells in section 2 are the paper's embedded cells. Section 5 lists the embedded cells outside the paper |

### The rule used for glue sensitivity

For each timed metric: path share = the part of the metric's clock that sits inside the named bindings path, as an upper bound (the glue part of the path is a subset of it, and the rows cannot separate glue from engine inside the path). Noise = relative range (max minus min over median) across the 3 reps of one durability class, the larger of the classes and chains. A metric is glue-sensitive when share > noise: if even a path that cost nothing could not move the metric by more than its own noise, no post3 change to that path can matter for that metric. If share > noise, the break-even path speedup S* with share x (1 - 1/S*) = noise is the speedup a change must reach (for the whole path share) to show; the table prints it for the ingest family. Shares are tagged FROM ROWS or GUESS.

## 2. Per-cell map (paper embedded cells)

Wheels: each cell runs on the JVM wheel and on the native wheel, same lane code (the arm is `arcadedb_dense_embedded`, `arcadedb_e2`, `arcadedb_embedded`, `arcadedb_graph_embedded`). Clock sites are the lines that start and stop the timer; API lines are the calls inside it. `to_list` = result rows as Python dicts.

| cell (lane / workload / scale) | timed API calls (file:line) | clock | result reader | glue-sensitive paths |
|---|---|---|---|---|
| l1tpc / oltp / tpch1 | load: `db.async_executor()` l1_tpc.py:1096, DDL l1_tpc.py:1107, `db.insert_columns('LineItem', ..., parallel=True)` l1_tpc.py:1163 (fallback `insert_many` l1_tpc.py:1177 is for a wheel without insert_columns), `db.insert_many('Part', ..., commit_every=BATCH)` l1_tpc.py:1190, `CREATE INDEX` via `db.command` l1_tpc.py:1196; new_order: begin, `db.query(...).to_list()` l1_tpc.py:1204, `db.command` INSERT l1_tpc.py:1206, UPDATE l1_tpc.py:1208, commit; payment: `db.query` l1_tpc.py:1215 then 2 `db.command`; crud: INSERT l1_tpc.py:1226, read l1_tpc.py:1231, UPDATE l1_tpc.py:1237, DELETE l1_tpc.py:1243 (each in begin/commit except the read) | build l1_tpc.py:1961 to l1_tpc.py:1962; new_order l1_tpc.py:2124; payment l1_tpc.py:2153; crud l1_tpc.py:2198 to l1_tpc.py:2207 | `.to_list()` | yes: ingest family, one-row writes/txns, point lookups;  |
| l1tpc / oltp / tpch10 | load: `db.async_executor()` l1_tpc.py:1096, DDL l1_tpc.py:1107, `db.insert_columns('LineItem', ..., parallel=True)` l1_tpc.py:1163 (fallback `insert_many` l1_tpc.py:1177 is for a wheel without insert_columns), `db.insert_many('Part', ..., commit_every=BATCH)` l1_tpc.py:1190, `CREATE INDEX` via `db.command` l1_tpc.py:1196; new_order: begin, `db.query(...).to_list()` l1_tpc.py:1204, `db.command` INSERT l1_tpc.py:1206, UPDATE l1_tpc.py:1208, commit; payment: `db.query` l1_tpc.py:1215 then 2 `db.command`; crud: INSERT l1_tpc.py:1226, read l1_tpc.py:1231, UPDATE l1_tpc.py:1237, DELETE l1_tpc.py:1243 (each in begin/commit except the read) | build l1_tpc.py:1961 to l1_tpc.py:1962; new_order l1_tpc.py:2124; payment l1_tpc.py:2153; crud l1_tpc.py:2198 to l1_tpc.py:2207 | `.to_list()` | yes: ingest family, one-row writes/txns, point lookups;  |
| l1tpc / olap / tpch1 | load as oltp (l1_tpc.py:1163, l1_tpc.py:1190, l1_tpc.py:1196); queries: `db.query('sql', ARCADE_OLAP[q]).to_list()` l1_tpc.py:1199 | build l1_tpc.py:1961 to l1_tpc.py:1962; query loop l1_tpc.py:2036 | `.to_list()`, 1 to 84 rows | yes: ingest family; insensitive: query result read |
| l1tpc / olap / tpch10 | load as oltp (l1_tpc.py:1163, l1_tpc.py:1190, l1_tpc.py:1196); queries: `db.query('sql', ARCADE_OLAP[q]).to_list()` l1_tpc.py:1199 | build l1_tpc.py:1961 to l1_tpc.py:1962; query loop l1_tpc.py:2036 | `.to_list()`, 1 to 84 rows | yes: ingest family; insensitive: query result read |
| l2 / oltp / sf1 | load: `db.graph_batch(use_wal=True, expected_edge_count=...)` l2_graph.py:252, `gb.create_vertices('Person', chunk)` l2_graph.py:255, `gb.new_edges(...)` l2_graph.py:259; reads: `db.query('opencypher', text, params).to_json_list()` l2_graph.py:417; writes: `with db.transaction():` l2_graph.py:421 + `db.command('opencypher', text, params)` l2_graph.py:423 | build l2_graph.py:3559 to l2_graph.py:3567; read l2_graph.py:3650; write l2_graph.py:3775; update l2_graph.py:3800; delete l2_graph.py:3819 | `.to_json_list()` (Java serializes, Python `json.loads`) | yes: one-row writes/txns, point lookups, ingest family (unknown, GUESS: loader dominates); insensitive: query result read |
| l2 / oltp / sf10 | load: `db.graph_batch(use_wal=True, expected_edge_count=...)` l2_graph.py:252, `gb.create_vertices('Person', chunk)` l2_graph.py:255, `gb.new_edges(...)` l2_graph.py:259; reads: `db.query('opencypher', text, params).to_json_list()` l2_graph.py:417; writes: `with db.transaction():` l2_graph.py:421 + `db.command('opencypher', text, params)` l2_graph.py:423 | build l2_graph.py:3559 to l2_graph.py:3567; read l2_graph.py:3650; write l2_graph.py:3775; update l2_graph.py:3800; delete l2_graph.py:3819 | `.to_json_list()` (Java serializes, Python `json.loads`) | yes: one-row writes/txns, point lookups, ingest family (unknown, GUESS: loader dominates); insensitive: query result read |
| l2 / olap / sf1full | load as oltp plus the message half: `graph_batch` l2_graph.py:352, `create_vertices` l2_graph.py:358; GAV DDL `db.command` l2_graph.py:399; queries: `db.query('opencypher', ...).to_json_list()` l2_graph.py:417 | build l2_graph.py:3559 to l2_graph.py:3567 (includes post_build); query loop l2_graph.py:3929 | `.to_json_list()`, 1 to 301 rows | yes: ingest family (unknown, GUESS: loader dominates); insensitive: query result read |
| e2 / hybrid / e2 | load: DDL and UNIQUE_HASH index e2_hybrid.py:263, `db.graph_batch(...)` e2_hybrid.py:282, one `b.create_vertices('Product', rows)` for all rows e2_hybrid.py:301 (each row holds `to_java_float_array` e2_hybrid.py:300), `b.new_edges` e2_hybrid.py:302, `CREATE INDEX ... LSM_VECTOR` via `db.command` e2_hybrid.py:305; retrieval: 3 `db.query(...).to_list()` (e2_hybrid.py:372, e2_hybrid.py:385, e2_hybrid.py:392); filtered: 3 `_hop` plus `_rank_candidates` e2_hybrid.py:407; hybrid op: `with db.transaction()` e2_hybrid.py:312 holding 2 queries and 1 `db.command` UPDATE e2_hybrid.py:329 | build e2_hybrid.py:2345; retrieval e2_hybrid.py:2411; filtered e2_hybrid.py:2441; hybrid e2_hybrid.py:2471 | `.to_list()`, about 16 to 50 small rows per op | yes: ingest family, query result read; insensitive: one-row writes/txns |
| e2 / hybrid / e2_500k | load: DDL and UNIQUE_HASH index e2_hybrid.py:263, `db.graph_batch(...)` e2_hybrid.py:282, one `b.create_vertices('Product', rows)` for all rows e2_hybrid.py:301 (each row holds `to_java_float_array` e2_hybrid.py:300), `b.new_edges` e2_hybrid.py:302, `CREATE INDEX ... LSM_VECTOR` via `db.command` e2_hybrid.py:305; retrieval: 3 `db.query(...).to_list()` (e2_hybrid.py:372, e2_hybrid.py:385, e2_hybrid.py:392); filtered: 3 `_hop` plus `_rank_candidates` e2_hybrid.py:407; hybrid op: `with db.transaction()` e2_hybrid.py:312 holding 2 queries and 1 `db.command` UPDATE e2_hybrid.py:329 | build e2_hybrid.py:2345; retrieval e2_hybrid.py:2411; filtered e2_hybrid.py:2441; hybrid e2_hybrid.py:2471 | `.to_list()`, about 16 to 50 small rows per op | yes: ingest family, query result read; insensitive: one-row writes/txns |
| e2 / atomicity / e2 | load as hybrid (e2_hybrid.py:282, e2_hybrid.py:301, e2_hybrid.py:302, e2_hybrid.py:305); the crash trials call `hybrid_op` (transaction, queries, UPDATE; e2_hybrid.py:312) but time nothing | build e2_hybrid.py:2345; no timed query | none timed | yes: ingest family;  |
| e2 / atomicity / e2_500k | load as hybrid (e2_hybrid.py:282, e2_hybrid.py:301, e2_hybrid.py:302, e2_hybrid.py:305); the crash trials call `hybrid_op` (transaction, queries, UPDATE; e2_hybrid.py:312) but time nothing | build e2_hybrid.py:2345; no timed query | none timed | yes: ingest family;  |
| l3d / search / small | load: `db.graph_batch(batch_size=BATCH, commit_every=BATCH, use_wal=True)` l3d_dense.py:671, `gb.create_vertices('Article', [...])` l3d_dense.py:673 with `to_java_float_array` per row l3d_dense.py:674; `CREATE INDEX ... LSM_VECTOR` l3d_dense.py:680; search: `db.query(vectorNeighbors ...).to_list()` l3d_dense.py:717; mutate (small only in the rows used): per-vector `db.command` INSERT l3d_dense.py:724 and DELETE l3d_dense.py:734 in begin/commit | build l3d_dense.py:3268; search loop l3d_dense.py:3369; delete l3d_dense.py:3438; insert l3d_dense.py:3454 | `.to_list()`, 10 rows | yes: ingest family, one-row writes/txns; insensitive: query result read |
| l3d / search / deep10m | load: `db.graph_batch(batch_size=BATCH, commit_every=BATCH, use_wal=True)` l3d_dense.py:671, `gb.create_vertices('Article', [...])` l3d_dense.py:673 with `to_java_float_array` per row l3d_dense.py:674; `CREATE INDEX ... LSM_VECTOR` l3d_dense.py:680; search: `db.query(vectorNeighbors ...).to_list()` l3d_dense.py:717; mutate (small only in the rows used): per-vector `db.command` INSERT l3d_dense.py:724 and DELETE l3d_dense.py:734 in begin/commit | build l3d_dense.py:3268; search loop l3d_dense.py:3369; delete l3d_dense.py:3438; insert l3d_dense.py:3454 | `.to_list()`, 10 rows | yes: ingest family; insensitive: query result read |

The overlay `dense_multipass_driver.py` (the `search multipass` job at l3d small and deep10m, rows in `mp_rows_*`) reuses the lane's `b.search` (it calls `b.search(q, K)` and `b.search(test[qi], K)`, grep of that file), so it shares the search path of l3d.

## 3. Which readers and loaders the paper cells call (counted in the ArcadeDB embedded adapter classes of the four lane files)

| file | adapter class | call | line numbers (inside the class only) |
|---|---|---|---|
| l1_tpc.py | class ArcadeTPC: | `to_arrow` | none |
| l1_tpc.py | class ArcadeTPC: | `to_columns` | none |
| l1_tpc.py | class ArcadeTPC: | `to_dataframe` | none |
| l1_tpc.py | class ArcadeTPC: | `to_polars` | none |
| l1_tpc.py | class ArcadeTPC: | `insert_arrow` | none |
| l1_tpc.py | class ArcadeTPC: | `insert_dataframe` | none |
| l1_tpc.py | class ArcadeTPC: | `insert_columns` | 1160, 1161, 1163 |
| l1_tpc.py | class ArcadeTPC: | `insert_many` | 1177, 1179, 1190 |
| l1_tpc.py | class ArcadeTPC: | `.to_list()` | 1050, 1184, 1199, 1205, 1215, 1232, 1247, 1250, 1253, 1256 |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `to_arrow` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `to_columns` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `to_dataframe` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `to_polars` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `insert_arrow` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `insert_dataframe` | none |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `create_vertices` | 255, 358 |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `new_edges` | 259, 371, 375 |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `to_json_list` | 404, 417, 418 |
| l2_graph.py | class ArcadeGraphEmbedded(Base): | `.to_list()` | 198 |
| e2_hybrid.py | class ArcadeE2: | `to_arrow` | none |
| e2_hybrid.py | class ArcadeE2: | `to_columns` | none |
| e2_hybrid.py | class ArcadeE2: | `to_dataframe` | none |
| e2_hybrid.py | class ArcadeE2: | `to_polars` | none |
| e2_hybrid.py | class ArcadeE2: | `insert_arrow` | none |
| e2_hybrid.py | class ArcadeE2: | `insert_dataframe` | none |
| e2_hybrid.py | class ArcadeE2: | `create_vertices` | 301 |
| e2_hybrid.py | class ArcadeE2: | `new_edges` | 302 |
| e2_hybrid.py | class ArcadeE2: | `.to_list()` | 232, 317, 324, 372, 385, 392, 407, 411 |
| e2_hybrid.py | class ArcadeE2: | `to_java_float_array` | 300, 316, 372, 407 |
| l3d_dense.py | class ArcadeEmbedded(Base): | `to_arrow` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `to_columns` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `to_dataframe` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `to_polars` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `insert_arrow` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `insert_dataframe` | none |
| l3d_dense.py | class ArcadeEmbedded(Base): | `create_vertices` | 673 |
| l3d_dense.py | class ArcadeEmbedded(Base): | `.to_list()` | 717 |
| l3d_dense.py | class ArcadeEmbedded(Base): | `to_java_float_array` | 674, 716, 725 |

## 4. Metric groups: share of the clock in the path, noise, and verdict (base rows, 26.11.1, n=3 per class)

Values are medians over all reps and classes, `jvm / native`. Noise is the relative range across the 3 reps of one class (max over classes and chains). Path share is the larger of the two chains. S* is only printed for the ingest family (the path speedup that would equal the noise).

| cell | path family | group | metric (median ms or s, jvm / native) | noise | path share (source) | sensitive |
|---|---|---|---|---|---|---|
| l1tpc/oltp/tpch1 | ingest | LineItem + Part load and index DDL (build_s, ingest_s) | `build_s` 50.4 / 132<br>`ingest_s` 44.7 / 120 | 2.0% / 1.6%<br>1.3% / 1.7% | 88.5% / 91.4%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.02x, native S*=1.02x) | Y<br>Y (2 of 2) |
| l1tpc/oltp/tpch1 | onerow | one-row SQL write in begin/commit | `crud_insert_p50_ms` 3.32 / 3.47<br>`crud_update_p50_ms` 3.32 / 3.47<br>`crud_delete_p50_ms` 3.55 / 3.71 | 7.7% / 2.2%<br>6.5% / 2.4%<br>9.4% / 1.1% | 100.0% / 100.0%<br>100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y<br>Y (3 of 3) |
| l1tpc/oltp/tpch1 | onerow | multi-statement txn (query.to_list + 2 commands + commit) | `neworder_p50_ms` 3.61 / 3.78<br>`payment_p50_ms` 3.51 / 3.69 | 38.1% / 4.3%<br>2.8% / 3.6% | 100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y (2 of 2) |
| l1tpc/oltp/tpch1 | point | point lookup, query + to_list, 1 row | `crud_read_p50_ms` 0.026 / 0.028 | 3.7% / 25.0% | 100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y (1 of 1) |
| l1tpc/oltp/tpch10 | ingest | LineItem + Part load and index DDL (build_s, ingest_s) | `build_s` 505 / 1,473<br>`ingest_s` 419 / 1,318 | 2.0% / 18.6%<br>1.3% / 20.9% | 83.1% / 89.5%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.02x, native S*=1.26x) | Y<br>Y (2 of 2) |
| l1tpc/oltp/tpch10 | onerow | one-row SQL write in begin/commit | `crud_insert_p50_ms` 6.71 / 3.44<br>`crud_update_p50_ms` 3.34 / 3.49<br>`crud_delete_p50_ms` 6.94 / 3.67 | 46.8% / 2.3%<br>42.2% / 27.8%<br>1.2% / 0.7% | 100.0% / 100.0%<br>100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y<br>Y (3 of 3) |
| l1tpc/oltp/tpch10 | onerow | multi-statement txn (query.to_list + 2 commands + commit) | `neworder_p50_ms` 3.68 / 3.72<br>`payment_p50_ms` 6.9 / 3.71 | 30.8% / 3.9%<br>33.3% / 2.1% | 100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y (2 of 2) |
| l1tpc/oltp/tpch10 | point | point lookup, query + to_list, 1 row | `crud_read_p50_ms` 0.026 / 0.027 | 3.8% / 0.0% | 100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y (1 of 1) |
| l1tpc/olap/tpch1 | ingest | LineItem + Part load and index DDL (build_s, ingest_s) | `build_s` 49.1 / 129<br>`ingest_s` 43.2 / 119 | 0.6% / 2.3%<br>0.8% / 2.5% | 88.2% / 91.7%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.01x, native S*=1.03x) | Y<br>Y (2 of 2) |
| l1tpc/olap/tpch1 | query | SQL aggregate, 1 to 84 rows via to_list | `q1_ms` 1,575 / 3,370<br>`q6_ms` 699 / 1,544<br>`top_parts_ms` 918 / 2,589<br>`ship_mode_ms` 317 / 562<br>`by_month_ms` 804 / 1,542 | 3.5% / 0.2%<br>20.4% / 0.3%<br>2.1% / 13.9%<br>4.5% / 0.5%<br>7.1% / 1.4% | 0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>(FROM ROWS (ratio): 1 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N<br>N<br>N<br>N<br>N (0 of 5) |
| l1tpc/olap/tpch10 | ingest | LineItem + Part load and index DDL (build_s, ingest_s) | `build_s` 487 / 1,449<br>`ingest_s` 404 / 1,296 | 14.6% / 11.9%<br>17.4% / 13.4% | 82.9% / 89.5%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.21x, native S*=1.15x) | Y<br>Y (2 of 2) |
| l1tpc/olap/tpch10 | query | SQL aggregate, 1 to 84 rows via to_list | `q1_ms` 18,876 / 44,552<br>`q6_ms` 8,453 / 23,469<br>`top_parts_ms` 13,373 / 35,051<br>`ship_mode_ms` 4,602 / 11,357<br>`by_month_ms` 9,677 / 22,482 | 2.0% / 2.7%<br>0.6% / 2.6%<br>2.2% / 2.0%<br>6.9% / 5.4%<br>5.6% / 0.8% | 0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>(FROM ROWS (ratio): 1 x crud_read_p50_ms of l1tpc/oltp/tpch10, same wheel divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N<br>N<br>N<br>N<br>N (0 of 5) |
| l2/oltp/sf1 | ingest | graph_batch create_vertices + new_edges (build_s) | `build_s` 2.79 / 1.9 | 2.9% / 2.1% | n/a / n/a<br>(GUESS: l2 rows carry build_s only, no ingest/index split) | ? (0 of 1) |
| l2/oltp/sf1 | point | Cypher point and 1-hop read, query + to_json_list | `point_p50_ms` 0.0305 / 0.025<br>`hop1_p50_ms` 0.059 / 0.049 | 13.3% / 4.0%<br>9.5% / 2.0% | 100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y (2 of 2) |
| l2/oltp/sf1 | query | Cypher 2-hop and 3-hop filtered, aggregate result | `hop2_p50_ms` 3.13 / 4.13<br>`hop3f_p50_ms` 325 / 482 | 9.6% / 1.5%<br>6.9% / 1.5% | 1.0% / 0.6%<br>0.0% / 0.0%<br>(FROM ROWS (ratio): 1 x point_p50_ms of l2/oltp/sf1, same wheel divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N<br>N (0 of 2) |
| l2/oltp/sf1 | onerow | Cypher write, update, delete in db.transaction() | `write_p50_ms` 3.85 / 4.14<br>`update_p50_ms` 3.3 / 3.3<br>`delete_p50_ms` 4 / 4.43 | 2.2% / 2.2%<br>6.3% / 2.7%<br>11.8% / 3.8% | 100.0% / 100.0%<br>100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y<br>Y (3 of 3) |
| l2/oltp/sf10 | ingest | graph_batch create_vertices + new_edges (build_s) | `build_s` 14.4 / 17.3 | 1.9% / 0.2% | n/a / n/a<br>(GUESS: l2 rows carry build_s only, no ingest/index split) | ? (0 of 1) |
| l2/oltp/sf10 | point | Cypher point and 1-hop read, query + to_json_list | `point_p50_ms` 0.0325 / 0.029<br>`hop1_p50_ms` 0.075 / 0.069 | 12.5% / 0.0%<br>8.0% / 1.4% | 100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y (2 of 2) |
| l2/oltp/sf10 | query | Cypher 2-hop and 3-hop filtered, aggregate result | `hop2_p50_ms` 7.72 / 10.1<br>`hop3f_p50_ms` 1,325 / 2,018 | 3.7% / 6.7%<br>7.7% / 0.5% | 0.4% / 0.3%<br>0.0% / 0.0%<br>(FROM ROWS (ratio): 1 x point_p50_ms of l2/oltp/sf10, same wheel divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N<br>N (0 of 2) |
| l2/oltp/sf10 | onerow | Cypher write, update, delete in db.transaction() | `write_p50_ms` 3.83 / 4.26<br>`update_p50_ms` 3.35 / 3.36<br>`delete_p50_ms` 3.98 / 4.36 | 6.1% / 45.7%<br>14.1% / 24.7%<br>10.5% / 2.3% | 100.0% / 100.0%<br>100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y<br>Y (3 of 3) |
| l2/olap/sf1full | ingest | graph_batch create_vertices + new_edges (build_s) | `build_s` 108 / 155 | 3.6% / 2.7% | n/a / n/a<br>(GUESS: l2 rows carry build_s only, no ingest/index split) | ? (0 of 1) |
| l2/olap/sf1full | query | Cypher analytics, 1 to 301 rows via to_json_list | `degree_dist_p50_ms` 149 / 287<br>`friend_age_by_city_p50_ms` 214 / 386<br>`lsqb_q1_p50_ms` 2,311 / 3,217<br>`lsqb_q2_p50_ms` 3,907 / 6,915<br>`lsqb_q3_p50_ms` 462 / 608<br>`lsqb_q4_p50_ms` 1,292 / 2,072<br>`lsqb_q5_p50_ms` 13,931 / 19,211<br>`lsqb_q7_p50_ms` 1,305 / 2,070<br>`lsqb_q8_p50_ms` 2,087 / 3,203<br>`same_city_edges_p50_ms` 208 / 383<br>`top_degree_p50_ms` 106 / 193<br>`triangles_p50_ms` 149 / 236 | 17.8% / 0.3%<br>11.8% / 0.7%<br>3.2% / 0.5%<br>2.6% / 0.5%<br>6.2% / 0.2%<br>2.2% / 7.5%<br>3.0% / 11.4%<br>1.8% / 0.5%<br>1.3% / 0.1%<br>13.1% / 2.2%<br>21.3% / 2.3%<br>3.8% / 11.0% | 0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>0.0% / 0.0%<br>(FROM ROWS (ratio): 1 x point_p50_ms of l2/oltp/sf1, same wheel divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N<br>N<br>N<br>N<br>N<br>N<br>N<br>N<br>N<br>N<br>N<br>N (0 of 12) |
| e2/hybrid/e2 | ingest | create_vertices + new_edges (build_s, ingest_s) | `build_s` 8.27 / 8.56<br>`ingest_s` 3.74 / 2.41 | 4.8% / 2.7%<br>3.7% / 3.3% | 45.4% / 28.3%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.12x, native S*=1.1x) | Y<br>Y (2 of 2) |
| e2/hybrid/e2 | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 4.52 / 6.16 | 8.7% / 2.4% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| e2/hybrid/e2 | query | 3 to 4 queries per op, small results | `retrieval_p50_ms` 4.04 / 3.15<br>`filtered_p50_ms` 1.68 / 0.879 | 5.7% / 0.7%<br>18.4% / 1.4% | 1.9% / 2.7%<br>6.2% / 12.7%<br>(FROM ROWS (ratio): 3 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | Y<br>Y (2 of 2) |
| e2/hybrid/e2 | onerow | hybrid op: transaction with 2 queries and 1 UPDATE | `hybrid_p50_ms` 6.3 / 6.02 | 3.9% / 5.5% | 1.7% / 1.9%<br>(FROM ROWS (ratio): 4 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N (0 of 1) |
| e2/hybrid/e2_500k | ingest | create_vertices + new_edges (build_s, ingest_s) | `build_s` 77 / 143<br>`ingest_s` 20.1 / 21.1 | 4.3% / 2.3%<br>6.1% / 1.0% | 26.1% / 14.9%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.2x, native S*=1.18x) | Y<br>Y (2 of 2) |
| e2/hybrid/e2_500k | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 56.7 / 121 | 7.8% / 2.6% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| e2/hybrid/e2_500k | query | 3 to 4 queries per op, small results | `retrieval_p50_ms` 12.6 / 14.4<br>`filtered_p50_ms` 2.24 / 3.74 | 7.4% / 0.4%<br>6.3% / 0.9% | 0.6% / 0.6%<br>4.6% / 3.0%<br>(FROM ROWS (ratio): 3 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | Y<br>Y (2 of 2) |
| e2/hybrid/e2_500k | onerow | hybrid op: transaction with 2 queries and 1 UPDATE | `hybrid_p50_ms` 13.6 / 16.1 | 13.7% / 1.5% | 0.8% / 0.7%<br>(FROM ROWS (ratio): 4 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N (0 of 1) |
| e2/atomicity/e2 | ingest | create_vertices + new_edges (build_s, ingest_s) | `build_s` 8.29 / 8.74<br>`ingest_s` 3.69 / 2.41 | 4.6% / 0.9%<br>2.7% / 3.3% | 44.8% / 27.9%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.11x, native S*=1.03x) | Y<br>Y (2 of 2) |
| e2/atomicity/e2 | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 4.54 / 6.33 | 8.8% / 2.5% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| e2/atomicity/e2_500k | ingest | create_vertices + new_edges (build_s, ingest_s) | `build_s` 75.7 / 229<br>`ingest_s` 20 / 21.3 | 12.7% / 21.0%<br>2.0% / 1.2% | 26.2% / 10.5%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.93x) | Y<br>Y (2 of 2) |
| e2/atomicity/e2_500k | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 55.9 / 208 | 17.6% / 23.3% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| l3d/search/small | ingest | graph_batch create_vertices with Java float[] (build_s, ingest_s) | `build_s` 148 / 276<br>`ingest_s` 22.5 / 22.5 | 6.6% / 2.0%<br>0.8% / 0.3% | 15.2% / 8.1%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl; jvm S*=1.77x, native S*=1.32x) | Y<br>Y (2 of 2) |
| l3d/search/small | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 125 / 253 | 7.8% / 2.1% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| l3d/search/small | query | vectorNeighbors query + to_list, 10 rows | `query_p50_ms` 1.91 / 2.11 | 11.0% / 2.8% | 1.4% / 1.3%<br>(FROM ROWS (ratio): 1 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N (0 of 1) |
| l3d/search/small | onerow | SQL INSERT or DELETE per vector in begin/commit (mutate) | `mutate_insert_per_op_ms` 0.116 / 0.042<br>`mutate_delete_per_op_ms` 0.186 / 0.153 | 10.3% / 0.0%<br>14.5% / 7.2% | 100.0% / 100.0%<br>100.0% / 100.0%<br>(FROM ROWS: the whole timer is the path (one call or one txn per sample)) | Y<br>Y (2 of 2) |
| l3d/search/deep10m | ingest | graph_batch create_vertices with Java float[] (build_s, ingest_s) | `build_s` 2,165 / 5,085<br>`ingest_s` 303 / 471 | 19.5% / 17.4%<br>0.2% / 0.7% | 15.9% / 9.3%<br>100.0% / 100.0%<br>(FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl) | N<br>Y (1 of 2) |
| l3d/search/deep10m | engine | CREATE INDEX LSM_VECTOR (index_s) | `index_s` 1,768 / 4,613 | 14.3% / 19.1% | 0.0% / 0.0%<br>(engine: CREATE INDEX runs inside the engine, one SQL command) | N (0 of 1) |
| l3d/search/deep10m | query | vectorNeighbors query + to_list, 10 rows | `query_p50_ms` 4.27 / 5.28 | 0.9% / 1.2% | 0.6% / 0.5%<br>(FROM ROWS (ratio): 1 x crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade divided by this metric's median; the fixed per-call part only, per-row part is GUESS) | N (0 of 1) |

## 5. What post2 already moved: build-only rows against the 26.11.1 rows (FROM ROWS)

post2 changed the bindings' glue only (the engine is byte-identical by construction, per the post2 runbook), and its rows hold the load phase, so this table is the measured effect of the post1 and post2 glue changes on the ingest family. `beyond noise` means |ratio - 1| is larger than the larger of the two noises.

| cell | wheel | metric | base median s | post2 median s | post2/base | noise | beyond noise |
|---|---|---|---|---|---|---|---|
| l1tpc/oltp/tpch1 | jvm | `build_s` | 50.4 (n=6) | 44.3 (n=6) | 0.879 | 2.0% | YES |
| l1tpc/oltp/tpch1 | jvm | `ingest_s` | 44.7 (n=6) | 38.5 (n=6) | 0.862 | 1.3% | YES |
| l1tpc/oltp/tpch1 | jvm | `index_s` | 5.86 (n=6) | 5.76 (n=6) | 0.984 | 7.2% | no |
| l1tpc/oltp/tpch1 | native | `build_s` | 132 (n=6) | 70 (n=6) | 0.532 | 4.3% | YES |
| l1tpc/oltp/tpch1 | native | `ingest_s` | 120 (n=6) | 59.8 (n=6) | 0.499 | 3.9% | YES |
| l1tpc/oltp/tpch1 | native | `index_s` | 11.4 (n=6) | 10.1 (n=6) | 0.889 | 20.1% | no |
| l1tpc/oltp/tpch10 | jvm | `build_s` | 505 (n=6) | 472 (n=6) | 0.936 | 19.6% | no |
| l1tpc/oltp/tpch10 | jvm | `ingest_s` | 419 (n=6) | 389 (n=6) | 0.928 | 24.3% | no |
| l1tpc/oltp/tpch10 | jvm | `index_s` | 84.1 (n=6) | 82.7 (n=6) | 0.983 | 5.2% | no |
| l1tpc/oltp/tpch10 | native | `build_s` | 1,473 (n=6) | 731 (n=6) | 0.496 | 18.6% | YES |
| l1tpc/oltp/tpch10 | native | `ingest_s` | 1,318 (n=6) | 581 (n=6) | 0.441 | 20.9% | YES |
| l1tpc/oltp/tpch10 | native | `index_s` | 155 (n=6) | 151 (n=6) | 0.975 | 7.2% | no |
| l1tpc/olap/tpch1 | jvm | `build_s` | 49.1 (n=3) | 42.7 (n=3) | 0.870 | 1.5% | YES |
| l1tpc/olap/tpch1 | jvm | `ingest_s` | 43.2 (n=3) | 36.8 (n=3) | 0.851 | 1.3% | YES |
| l1tpc/olap/tpch1 | jvm | `index_s` | 5.81 (n=3) | 5.9 (n=3) | 1.015 | 3.1% | no |
| l1tpc/olap/tpch1 | native | `build_s` | 129 (n=3) | 66.7 (n=3) | 0.516 | 3.0% | YES |
| l1tpc/olap/tpch1 | native | `ingest_s` | 119 (n=3) | 57.2 (n=3) | 0.482 | 2.6% | YES |
| l1tpc/olap/tpch1 | native | `index_s` | 10.8 (n=3) | 9.53 (n=3) | 0.879 | 5.7% | YES |
| l1tpc/olap/tpch10 | jvm | `build_s` | 487 (n=3) | 428 (n=3) | 0.878 | 14.6% | no |
| l1tpc/olap/tpch10 | jvm | `ingest_s` | 404 (n=3) | 344 (n=3) | 0.852 | 17.4% | no |
| l1tpc/olap/tpch10 | jvm | `index_s` | 83.6 (n=3) | 83 (n=3) | 0.993 | 2.2% | no |
| l1tpc/olap/tpch10 | native | `build_s` | 1,449 (n=3) | 693 (n=3) | 0.479 | 11.9% | YES |
| l1tpc/olap/tpch10 | native | `ingest_s` | 1,296 (n=3) | 544 (n=3) | 0.420 | 13.4% | YES |
| l1tpc/olap/tpch10 | native | `index_s` | 154 (n=3) | 150 (n=3) | 0.975 | 2.2% | YES |
| l2/oltp/sf1 | jvm | `build_s` | 2.79 (n=6) | 2.83 (n=6) | 1.014 | 6.4% | no |
| l2/oltp/sf1 | native | `build_s` | 1.9 (n=6) | 1.88 (n=6) | 0.992 | 2.1% | no |
| l2/oltp/sf10 | jvm | `build_s` | 14.4 (n=6) | 14.5 (n=6) | 1.007 | 1.9% | no |
| l2/oltp/sf10 | native | `build_s` | 17.3 (n=5) | 17.4 (n=6) | 1.003 | 0.3% | no |
| l2/olap/sf1full | jvm | `build_s` | 108 (n=6) | 108 (n=6) | 0.996 | 3.6% | no |
| l2/olap/sf1full | native | `build_s` | 155 (n=6) | 154 (n=6) | 0.994 | 2.7% | no |
| e2/hybrid/e2 | jvm | `build_s` | 8.27 (n=6) | 8.13 (n=6) | 0.983 | 8.1% | no |
| e2/hybrid/e2 | jvm | `ingest_s` | 3.74 (n=6) | 3.37 (n=6) | 0.902 | 5.0% | YES |
| e2/hybrid/e2 | jvm | `index_s` | 4.52 (n=6) | 4.82 (n=6) | 1.067 | 17.6% | no |
| e2/hybrid/e2 | native | `build_s` | 8.56 (n=4) | 8.99 (n=6) | 1.051 | 4.4% | YES |
| e2/hybrid/e2 | native | `ingest_s` | 2.41 (n=4) | 2.17 (n=6) | 0.904 | 4.7% | YES |
| e2/hybrid/e2 | native | `index_s` | 6.16 (n=4) | 6.83 (n=6) | 1.110 | 5.5% | YES |
| e2/hybrid/e2_500k | jvm | `build_s` | 77 (n=6) | 73.2 (n=6) | 0.951 | 6.9% | no |
| e2/hybrid/e2_500k | jvm | `ingest_s` | 20.1 (n=6) | 17.1 (n=6) | 0.849 | 9.3% | YES |
| e2/hybrid/e2_500k | jvm | `index_s` | 56.7 (n=6) | 56 (n=6) | 0.988 | 7.8% | no |
| e2/hybrid/e2_500k | native | `build_s` | 143 (n=4) | 143 (n=6) | 1.005 | 7.6% | no |
| e2/hybrid/e2_500k | native | `ingest_s` | 21.1 (n=4) | 19.1 (n=6) | 0.905 | 1.6% | YES |
| e2/hybrid/e2_500k | native | `index_s` | 121 (n=4) | 124 (n=6) | 1.022 | 8.8% | no |
| e2/atomicity/e2 | jvm | `build_s` | 8.29 (n=3) | 8.1 (n=3) | 0.977 | 15.1% | no |
| e2/atomicity/e2 | jvm | `ingest_s` | 3.69 (n=3) | 3.3 (n=3) | 0.894 | 5.2% | YES |
| e2/atomicity/e2 | jvm | `index_s` | 4.54 (n=3) | 4.87 (n=3) | 1.073 | 23.0% | no |
| e2/atomicity/e2 | native | `build_s` | 8.74 (n=2) | 8.88 (n=3) | 1.016 | 3.6% | no |
| e2/atomicity/e2 | native | `ingest_s` | 2.41 (n=2) | 2.1 (n=3) | 0.871 | 3.8% | YES |
| e2/atomicity/e2 | native | `index_s` | 6.33 (n=2) | 6.78 (n=3) | 1.071 | 5.9% | YES |
| e2/atomicity/e2_500k | jvm | `build_s` | 75.7 (n=3) | 74.7 (n=3) | 0.987 | 12.7% | no |
| e2/atomicity/e2_500k | jvm | `ingest_s` | 20 (n=3) | 17.2 (n=3) | 0.860 | 5.8% | YES |
| e2/atomicity/e2_500k | jvm | `index_s` | 55.9 (n=3) | 57.6 (n=3) | 1.030 | 17.6% | no |
| e2/atomicity/e2_500k | native | `build_s` | 229 (n=2) | 144 (n=3) | 0.628 | 21.0% | YES |
| e2/atomicity/e2_500k | native | `ingest_s` | 21.3 (n=2) | 19 (n=3) | 0.891 | 1.2% | YES |
| e2/atomicity/e2_500k | native | `index_s` | 208 (n=2) | 125 (n=3) | 0.600 | 23.3% | YES |
| l3d/search/small | jvm | `build_s` | 148 (n=3) | 145 (n=3) | 0.979 | 6.6% | no |
| l3d/search/small | jvm | `ingest_s` | 22.5 (n=3) | 16.3 (n=3) | 0.723 | 1.7% | YES |
| l3d/search/small | jvm | `index_s` | 125 (n=3) | 128 (n=3) | 1.023 | 7.8% | no |
| l3d/search/small | native | `build_s` | 276 (n=2) | 271 (n=3) | 0.982 | 2.0% | no |
| l3d/search/small | native | `ingest_s` | 22.5 (n=3) | 18.8 (n=3) | 0.835 | 3.6% | YES |
| l3d/search/small | native | `index_s` | 253 (n=2) | 251 (n=3) | 0.993 | 2.1% | no |
| l3d/search/deep10m | jvm | `build_s` | 2,165 (n=3) | 2,339 (n=3) | 1.081 | 19.5% | no |
| l3d/search/deep10m | jvm | `ingest_s` | 303 (n=2) | 265 (n=3) | 0.874 | 1.4% | YES |
| l3d/search/deep10m | jvm | `index_s` | 1,768 (n=3) | 2,073 (n=3) | 1.173 | 14.3% | YES |
| l3d/search/deep10m | native | `build_s` | 5,085 (n=3) | 4,704 (n=3) | 0.925 | 17.4% | no |
| l3d/search/deep10m | native | `ingest_s` | 471 (n=3) | 428 (n=3) | 0.908 | 1.1% | YES |
| l3d/search/deep10m | native | `index_s` | 4,613 (n=3) | 4,273 (n=3) | 0.926 | 19.1% | no |

Count of cells whose build_s moved beyond noise between base and post2: jvm: 2 of 13, native: 6 of 13.
### 5b. Reps set aside by the anomaly rule (a rep more than 50% off the other two, which agree within 25%)

| source | cell | wheel | metric | set-aside value | median of the other two |
|---|---|---|---|---|---|
| base | l1tpc/oltp/tpch10 | jvm | `crud_read_p50_ms` | 0.05 | 0.0275 |
| base | l2/oltp/sf10 | native | `build_s` | 133 | 17.3 |
| base | l2/oltp/sf10 | native | `point_p50_ms` | 0.224 | 0.029 |
| base | e2/hybrid/e2 | native | `build_s` | 57.1 | 8.56 |
| base | e2/hybrid/e2 | native | `build_s` | 56.5 | 8.56 |
| base | e2/hybrid/e2 | native | `ingest_s` | 16.2 | 2.41 |
| base | e2/hybrid/e2 | native | `ingest_s` | 16.1 | 2.41 |
| base | e2/hybrid/e2 | native | `index_s` | 40.9 | 6.16 |
| base | e2/hybrid/e2 | native | `index_s` | 40.4 | 6.16 |
| base | e2/hybrid/e2 | native | `retrieval_p50_ms` | 14.7 | 3.15 |
| base | e2/hybrid/e2 | native | `retrieval_p50_ms` | 14.7 | 3.15 |
| base | e2/hybrid/e2 | native | `filtered_p50_ms` | 6.3 | 0.879 |
| base | e2/hybrid/e2 | native | `filtered_p50_ms` | 6.25 | 0.884 |
| base | e2/hybrid/e2 | native | `hybrid_p50_ms` | 16.5 | 2.67 |
| base | e2/hybrid/e2 | native | `hybrid_p50_ms` | 23.6 | 9.63 |
| base | e2/hybrid/e2_500k | native | `build_s` | 789 | 144 |
| base | e2/hybrid/e2_500k | native | `build_s` | 768 | 142 |
| base | e2/hybrid/e2_500k | native | `ingest_s` | 156 | 21.2 |
| base | e2/hybrid/e2_500k | native | `ingest_s` | 155 | 21 |
| base | e2/hybrid/e2_500k | native | `index_s` | 633 | 122 |
| base | e2/hybrid/e2_500k | native | `index_s` | 613 | 121 |
| base | e2/hybrid/e2_500k | native | `retrieval_p50_ms` | 63 | 14.4 |
| base | e2/hybrid/e2_500k | native | `retrieval_p50_ms` | 63.1 | 14.4 |
| base | e2/hybrid/e2_500k | native | `filtered_p50_ms` | 25.3 | 3.74 |
| base | e2/hybrid/e2_500k | native | `filtered_p50_ms` | 25.3 | 3.73 |
| base | e2/hybrid/e2_500k | native | `hybrid_p50_ms` | 62.2 | 13 |
| base | e2/hybrid/e2_500k | native | `hybrid_p50_ms` | 69.9 | 19.3 |
| base | e2/atomicity/e2 | native | `build_s` | 57.4 | 8.74 |
| base | e2/atomicity/e2 | native | `ingest_s` | 16 | 2.41 |
| base | e2/atomicity/e2 | native | `index_s` | 41.4 | 6.33 |
| base | e2/atomicity/e2_500k | native | `build_s` | 765 | 229 |
| base | e2/atomicity/e2_500k | native | `ingest_s` | 156 | 21.3 |
| base | e2/atomicity/e2_500k | native | `index_s` | 609 | 208 |
| base | l3d/search/small | native | `build_s` | 534 | 276 |
| base | l3d/search/small | native | `index_s` | 511 | 253 |
| base | l3d/search/deep10m | jvm | `ingest_s` | 562 | 303 |
| base | l3d/search/deep10m | jvm | `query_p50_ms` | 8.24 | 4.27 |

37 set-aside values in the metrics checked (`build_s`, `ingest_s`, `index_s`, `query_p50_ms`, `retrieval_p50_ms`, `filtered_p50_ms`, `hybrid_p50_ms`, `crud_read_p50_ms`, `point_p50_ms`, `write_p50_ms`, `neworder_p50_ms`, `q1_ms`, `top_degree_p50_ms`). Medians and noise in sections 4 and 5 use the remaining reps; the raw rows are in `rows/`. Whether the paper's frozen table keeps or drops these reps is not decided here.

## 6. Embedded cells outside the paper (the registry has them; the paper profile drops them), API paths by code only

No rows of these cells are in the four row files, so no share can be taken from rows; any share is a GUESS and marked so.

| cell | arm | wheel(s) | timed API calls | result reader | note |
|---|---|---|---|---|---|
| l3s sparse search, tiny/small/medium | `arcadedb_sparse_embedded`, `_fp32`, `_nocompact` | both | `db.insert_many(...)` l3_sparse.py:232, `db.command` COMPACT INDEX l3_sparse.py:242, search `db.query(...).to_json_list()` l3_sparse.py:250 | `to_json_list` | ingest family + 10-row reads; share GUESS |
| l4 time series ingest, ts100/ts1000 | `arcadedb_ts_doc` | both | `db.insert_many('Point', ...)` l4_tsbs.py:316; 6 queries `.to_list()` (l4_tsbs.py:323); `q_groupby`, `q_high` read through `rs.to_arrow()` l4_tsbs.py:257 (headline) and `to_list` (labelled sensitivity) | `to_arrow` and `to_list` | the only lane whose headline read is a columnar reader (to_arrow); row counts from code comments, no rows here |
| l4 time series ingest | `arcadedb_ts_native` | both | `ex.append_samples('Point', ...)` l4_tsbs.py:623; same readers as above | `to_arrow`, `to_list` | native timeseries path |
| lifecycle (8 situations x 4 scales) | `arcadedb_embedded` | both | one `db.command` INSERT per row l5_lifecycle.py:241, vertices l5_lifecycle.py:253, `list(db.query(...))` l5_lifecycle.py:376, `_write` INSERT with begin/commit l5_lifecycle.py:445 | iterate ResultSet (`list(rs)`) | open and close are the published columns; action column holds the read or write |
| l3d int8 and PQ arms | `arcadedb_dense_embedded_int8` (+ PQ under `BENCH_DENSE_PQ=1`) | both | same class as the fp32 arm (inherits `search`, `build`) | `to_list` | dropped by `DROP_QUANTIZED_DENSE` |
| e4 decomposition | `arcadedb_e4` (embedded, in-process HTTP, separate container) | both | `db.query(...).to_json_list()` deployment_decomp_probe.py:393 at 1 to 100,000 rows | `to_json_list` | no stage in the 2026-11 chain; the one cell dominated by row materialization |

## 7. What this file does not settle

- Which API paths post3 changes: this file maps paths to cells, it does not read the post3 diff or measure any speedup. The break-even speedup S* in section 4 is the number a path measurement must beat.
- Glue versus engine inside the ingest phase: `ingest_s` is the whole load of the ingest family; the rows cannot split JPype crossings, JSON or array conversion from engine insertion. The post2 comparison in section 5 is the only measured effect of a glue change on these figures.
- Result-read per-row cost: only the fixed per-call part is bounded from rows (the one-row read timers). Per-row cost is not in any row of these cells; the paper cells return at most 301 rows per call.
- Rows of l3s, l4, lifecycle, int8 and e4 are not in the files used.
- Row noise here is the range of 3 reps; `host_throttled_ms` was not filtered (the earlier note records nonzero values on native cells).

## 8. Per-class medians of the one-row timers (computed; section 4 pools the two durability classes, which blurs these)

The pooled medians in section 4 for one-row writes sit between the relaxed class (no fsync per commit) and the strict class (a durable commit per transaction). The glue share is high only where the timer is not commit-bound, so the relaxed class is the one a bindings change can move.

| cell | metric | wheel | relaxed p50 ms | strict p50 ms | strict / relaxed |
|---|---|---|---|---|---|
| l1tpc/oltp/tpch1 | `crud_insert_p50_ms` | jvm | 0.052 | 6.7 | 129 |
| l1tpc/oltp/tpch1 | `crud_insert_p50_ms` | native | 0.089 | 6.87 | 77.2 |
| l1tpc/oltp/tpch1 | `crud_read_p50_ms` | jvm | 0.027 | 0.026 | 0.963 |
| l1tpc/oltp/tpch1 | `crud_read_p50_ms` | native | 0.028 | 0.028 | 1 |
| l1tpc/oltp/tpch1 | `crud_update_p50_ms` | jvm | 0.046 | 6.65 | 144 |
| l1tpc/oltp/tpch1 | `crud_update_p50_ms` | native | 0.084 | 6.96 | 82.8 |
| l1tpc/oltp/tpch1 | `crud_delete_p50_ms` | jvm | 0.117 | 6.98 | 59.7 |
| l1tpc/oltp/tpch1 | `crud_delete_p50_ms` | native | 0.18 | 7.24 | 40.2 |
| l1tpc/oltp/tpch1 | `neworder_p50_ms` | jvm | 0.197 | 7.1 | 36.1 |
| l1tpc/oltp/tpch1 | `neworder_p50_ms` | native | 0.232 | 7.47 | 32.2 |
| l1tpc/oltp/tpch1 | `payment_p50_ms` | jvm | 0.129 | 6.99 | 54.1 |
| l1tpc/oltp/tpch1 | `payment_p50_ms` | native | 0.197 | 7.19 | 36.5 |
| l1tpc/oltp/tpch10 | `crud_insert_p50_ms` | jvm | 0.06 | 6.77 | 113 |
| l1tpc/oltp/tpch10 | `crud_insert_p50_ms` | native | 0.086 | 6.89 | 80.2 |
| l1tpc/oltp/tpch10 | `crud_read_p50_ms` | jvm | 0.028 | 0.026 | 0.929 |
| l1tpc/oltp/tpch10 | `crud_read_p50_ms` | native | 0.027 | 0.027 | 1 |
| l1tpc/oltp/tpch10 | `neworder_p50_ms` | jvm | 0.195 | 7.12 | 36.5 |
| l1tpc/oltp/tpch10 | `neworder_p50_ms` | native | 0.237 | 7.38 | 31.1 |
| l2/oltp/sf1 | `point_p50_ms` | jvm | 0.031 | 0.03 | 0.968 |
| l2/oltp/sf1 | `point_p50_ms` | native | 0.025 | 0.025 | 1 |
| l2/oltp/sf1 | `write_p50_ms` | jvm | 0.551 | 7.26 | 13.2 |
| l2/oltp/sf1 | `write_p50_ms` | native | 0.545 | 7.79 | 14.3 |
| l2/oltp/sf1 | `update_p50_ms` | jvm | 0.111 | 6.5 | 58.6 |
| l2/oltp/sf1 | `update_p50_ms` | native | 0.093 | 6.65 | 71.5 |
| l2/oltp/sf1 | `delete_p50_ms` | jvm | 0.467 | 7.78 | 16.7 |
| l2/oltp/sf1 | `delete_p50_ms` | native | 0.77 | 8.29 | 10.8 |
| l2/oltp/sf10 | `point_p50_ms` | jvm | 0.033 | 0.032 | 0.97 |
| l2/oltp/sf10 | `point_p50_ms` | native | 0.029 | 0.029 | 1 |
| l2/oltp/sf10 | `write_p50_ms` | jvm | 0.396 | 7.29 | 18.4 |
| l2/oltp/sf10 | `write_p50_ms` | native | 0.532 | 7.89 | 14.8 |
| l2/oltp/sf10 | `update_p50_ms` | jvm | 0.099 | 6.64 | 67.1 |
| l2/oltp/sf10 | `update_p50_ms` | native | 0.093 | 6.69 | 71.9 |
| l2/oltp/sf10 | `delete_p50_ms` | jvm | 0.429 | 7.56 | 17.6 |
| l2/oltp/sf10 | `delete_p50_ms` | native | 0.71 | 8.21 | 11.6 |

Reading: where strict / relaxed is large (a durable commit dominates), the glue share of the strict timer is small and only the relaxed class is glue-sensitive; where the two are close the timer is not commit-bound and both classes are. This is computed from the same rows as section 4.
