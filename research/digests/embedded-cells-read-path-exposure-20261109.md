# Embedded ArcadeDB cells of the paper campaign: how much of each timer is the bindings' result-read path

Date: 2026-11-09. Scope: read-only map, nothing run, nothing committed. Question: would a bindings-only 26.11.1.post1 that changes the cost of reading a query result move any embedded row of the paper tables?

Legend: READ = read from the cited code or file in this session. INFERRED = deduced from READ code, not seen directly. NOT READ = file exists, I did not open it.

All paths below are under `$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/` unless a full path is given.

## 1. Which embedded cells exist in the chain (READ)

`make_2611_stages.py:171-190` (`STATIC_STAGES`) is the chain. The e4 decomposition has no stage in it (CAMPAIGN.md says the chain has no e4 stage), so `e4_decomp.py` is listed in section 4 but is not a paper cell. `l1_tabular.py` (the synthetic `l1` lane) is retired (PAGE-SPEC.md line 76), not in the chain. `l6_restart.py` has server arms only.

| stage | lane | embedded arm(s) | workloads | scales | cells (arm x workload x scale, durability classes folded) |
|---|---|---|---|---|---|
| qRA | l2 | `arcadedb_graph_embedded` | oltp | sf1, sf10 | 2 |
| qRB | l2 | `arcadedb_graph_embedded` (GAV on, plus the `BENCH_GAV=0` twin from `_GAV_OFF`) | olap | sf1full | 2 (INFERRED that the twin is a second job) |
| qRC | e2 | `arcadedb_e2` | hybrid, atomicity | e2, e2_500k | 4 |
| qRD | l1tpc | `arcadedb_embedded` | oltp, olap | tpch1, tpch10 | 4 |
| qRE | l3d | `arcadedb_dense_embedded`, `arcadedb_dense_embedded_int8` | search | small, deep10m | 4 |
| qRF | l3s | `arcadedb_sparse_embedded`, `_fp32`, `_nocompact` | search | tiny, small, medium | 9 |
| qRG | l4 | `arcadedb_ts_doc`, `arcadedb_ts_native` | ingest (carries the 6 queries) | ts100, ts1000 | 4 |
| qRH | lifecycle | `arcadedb_embedded` | 8 situations | lc10k..lc10m | 32 |
| | | | | total | 61 |

The multipass overlay drivers (`dense_multipass_driver.py`, `sparse_multipass_driver.py`, `OVERLAY_ENV` in `make_2611_stages.py:122-134`) feed extra dense and sparse columns. NOT READ; they presumably call the same adapters, so they inherit the lane's class below (INFERRED).

## 2. Cross-lane facts (READ)

- Every lane's timed window covers `db.query(...)` plus the read call, not only the engine call. The digest and the row counting happen after the timer stops, from the object the last timed call returned (comments "Collected AFTER the clock stops" and `record_result` outside the loop in each lane). Details per lane below.
- No lane times `fetchall`. The calls are `.to_list()` (l1tpc, dense, e2, l4 small results), `.to_json_list()` (l2 graph, sparse), `.to_arrow()` (l4 `q_groupby` and `q_high` headline) and `list(rs)` iteration (lifecycle).
- The bindings cost has two parts: a per-call fixed part (query dispatch, parameter binding, result object creation) and a per-row part. Result size only matters for the second. Section 3 tags cells whose whole timer is a few tens of microseconds, because there the per-call part is the entire number even though the result is one row.

## 3. Per-lane tables

Classes: negligible (aggregates, one row, ids only, about 10 rows or fewer), moderate (hundreds to about a thousand rows), dominant (thousands of rows or more materialized into Python objects or Arrow). Column "per-call" marks timers short enough that fixed per-call binding cost is a large share even for one row (sub-0.1 ms p50 in the mini probe of section 6).

### 3.1 l1tpc, `arcadedb_embedded` (class `ArcadeTPC`, `l1_tpc.py:1044`)

Timer includes query plus `.to_list()`: yes. OLAP loop `l1_tpc.py:2029-2034` times `b.olap(which)` = `db.query("sql", ARCADE_OLAP[which]).to_list()` (`l1_tpc.py:1198-1199`). 100 iterations per query (`OLAP_ITER`, `l1_tpc.py:82`), with budget and abandon rules (READ).

| cell / metric | read call | rows x cols per call | calls | class | timed call |
|---|---|---|---|---|---|
| olap q1 | `to_list()` | 4 rows (the `q1_rows` field of the mini probe rows, READ from file) | up to 100 | negligible | `l1_tpc.py:1199`, SQL at `l1_tpc.py:195-201` |
| olap q6 | `to_list()` | 1 row | up to 100 | negligible | same |
| olap top_parts | `to_list()` | 10 rows x 2 | up to 100 | negligible | same |
| olap ship_mode | `to_list()` | 7 rows x 2 | up to 100 | negligible | same |
| olap by_month | `to_list()` | 84 rows x 3 | up to 100 | negligible (84 rows) | same |
| oltp new_order | `to_list()` inside the txn, 1 row x 2 | 1 per op, 1,000 ops after 2,000 warm-up (`l1_tpc.py:66,76`) | 1,000 | negligible; the 3 to 4 ms timer is a durable commit | `l1_tpc.py:1203-1206` |
| oltp payment | `to_list()` 1 row x 2 | 1,000 | 1,000 | negligible | `l1_tpc.py:1215` |
| oltp crud_insert / update / delete | none (commands) | 0 | 1,000 each (`l1_tpc.py:319`) | not exposed | `l1_tpc.py:1219-1241` region |
| oltp crud_read | `to_list()`, 1 row x 3 | 1,000 | 1,000 | negligible by volume, **per-call** (p50 about 0.03 ms in the probe) | `l1_tpc.py:1230-1232`, timed in `_crud_phase` (`l1_tpc.py:2170-2180`) |
| scans for digests (`crud_scan`, `oltp_scan`, `stock_scan`) | `to_list()` up to 1M rows | thousands | a few | not timed (READ: only fed to `record_result`) | `l1_tpc.py:1246-1253` |

Cells: oltp x2 scales, olap x2 scales. Worst metric per cell: negligible, except oltp crud_read (per-call).

### 3.2 l2 graph, `arcadedb_graph_embedded` (`l2_graph.py:189`)

Timer includes query plus `.to_json_list()`: yes. `Base.run_read` -> `run_cypher` -> `self.db.query("opencypher", text, params).to_json_list()` (`l2_graph.py:142-145`, `l2_graph.py:400-404`). The read loop times `ad.run_read(op, pid)` (`l2_graph.py:3624-3626`); the analytics loop times `ad.run_olap(qname)` (`l2_graph.py:3902-3908`, cold pass `3888-3890`). The answers are digested after the clock stops. Note the json path: the Java side serializes the whole result to a JSON string and Python parses it, so the per-row part is `json.loads`, which is different from `to_list()`.

| cell / metric | read call | rows x cols per call | calls | class | timed call |
|---|---|---|---|---|---|
| oltp point | `to_json_list()` | 1 x 2 | the read id set (comment at `l2_graph.py` about 3740: 500 ids at small, 100 at large), two passes (cold, warm) | negligible by volume, **per-call** (p50 about 0.03 ms in the probe) | `l2_graph.py:3624`; Cypher at `graph_common.py:160-163` |
| oltp hop1 | same | 1 x 2 (aggregate) | same | negligible, **per-call** (about 0.06 to 0.08 ms) | `graph_common.py:164-165` |
| oltp hop2 | same | 1 x 1 | same | negligible | `graph_common.py:166-168` |
| oltp hop3f | same | 1 x 1 | same | negligible | `graph_common.py:173-175` |
| oltp write / update / delete | none (commands) | 0 | CRUD_OPS 1,000 (`l2_graph.py:3401`) | not exposed | `l2_graph.py:3749-3796` |
| olap top_degree, same_city_edges, friend_age_by_city | same | 10 rows x 2 | up to 100 (`OLAP_ITERATIONS`, `graph_common.py:25`) | negligible | `l2_graph.py:3902`; `graph_common.py:275-290` |
| olap degree_dist | same | 301 rows x 2 (`degree_dist_p50_ms` with `rows` in the mini probe, READ from file) | up to 100 | moderate by rows, but the timer is the whole-graph aggregation (about 150 ms JVM chain in the probe), so the read is a small share (INFERRED) | same; `graph_common.py:291-300` |
| olap triangles, lsqb_q1..q9 | same | 1 x 1 | up to 100 | negligible | same; `graph_common.py:338-379` |

Cells: oltp sf1, sf10 and olap sf1full (GAV on and off). Worst metric: negligible, with per-call exposure on point and hop1.

### 3.3 e2 cross-model, `arcadedb_e2` (`e2_hybrid.py:225`)

Timer includes queries plus `.to_list()` plus the Python id lists: yes. The timers wrap whole operations: `do_retrieval` at `e2_hybrid.py:2404-2406`, `do_filtered` at `2434-2436`, `b.hybrid_op` at `2464-2467`. READ_OPS=200 (`e2_hybrid.py:118`), OPS=300 with 20 warm-up (`55-56`), DIM=64, K=10, EDGES_PER=3, FILTER_HOPS=3 (`52-54,119`).

| cell / metric | read calls inside the timer | rows per call | classification | timed call |
|---|---|---|---|---|
| hybrid: retrieval (200 ops) | 3 queries: `_vec_topk` (K=10 pids), `_hop` (about 3 pids), `_docs` (about 3 x 2) | about 16 rows total | negligible | `e2_hybrid.py:197-203`, `370-373,381-392` |
| hybrid: filtered (200 ops) | 3 `_hop` calls (frontier grows 3, 9, 27: up to about 40 pids, the `filtered_cand_p50` field records it) plus `_rank_candidates` (10 rows x 2) | up to about 50 rows total | negligible (tens of rows, pid only) | `e2_hybrid.py:180-209`, `404-408` |
| hybrid: hybrid op (300 ops, relaxed and strict) | `vectorNeighbors` 10 pids, then `SELECT expand(out('RELATED')) FROM Product WHERE pid = :p` which returns about 3 FULL vertices including the 64-float `embedding`, then one UPDATE | about 13 rows, 3 of them wide | negligible to small (about 200 floats crossing) | `e2_hybrid.py:308-333` |
| atomicity | `hybrid_op` is run but not timed (`e2_hybrid.py:2486-2545`: counts torn transactions) | n/a | not exposed | n/a |

Cells: hybrid and atomicity x e2, e2_500k. Worst metric: negligible. The number of `db.query` calls per op is 3 to 6, so per-call overhead is multiplied, but each op is several ms (p50 of the JVM chain in the probe).

### 3.4 l3d dense, `arcadedb_dense_embedded` and `_int8` (`l3d_dense.py:562`, `2214`)

Timer includes the query-vector conversion, query, `.to_list()` and the id list: yes. `b.search(test[qi], K)` is inside `t1 ... lats` (`l3d_dense.py:3418-3423`). `search` is `l3d_dense.py:705-717`: `SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance`, `.to_list()`, `[int(r["vid"]) for r in rows]`. K=10 (`l3d_dense.py:40`), N_QUERIES=1,000 (`94`), EF 100 (`78`), plus a beam sweep (`dense_beam.run_sweep`, reuses `b.search`) and the mutate passes (`_pass`, same `b.search`). The int8 arm inherits `search` (class at `2214`).

| cell / metric | read call | rows x cols per call | calls | class |
|---|---|---|---|---|
| search p50/p99/qps, ef sweep, matched-recall latency, mutate query passes (small, deep10m, fp32 and int8) | `to_list()` | 10 x 1 | 1,000 per pass (fewer in mutate passes: `MUTATE_QUERIES`) | negligible; per-call exposure is moderate: the timer is about 1 to 6 ms and contains one `to_java_float_array` plus one query round trip |
| build, ingest, delete, insert vectors | none or input side only | 0 | n/a | not exposed (`to_java_float_array` is the input side) |

Cells: 4. All negligible by volume.

### 3.5 l3s sparse, three embedded arms (`l3_sparse.py:165-290`)

Timer includes JArray conversion of the query, query, `.to_json_list()` and the id list: yes (`b.search(idx, vals, K)` timed at `l3_sparse.py:844-849`; `search` at `258-261`). SQL `SELECT id, score FROM (SELECT expand(vector.sparseNeighbors(...)))` (`l3_sparse.py:98`). K=10 (`sparse_common.py:15`). Warm-up 1,000 untimed queries (row 81), timed queries `len(queries)` minus 5 discarded.

| cell / metric | read call | rows x cols per call | class |
|---|---|---|---|
| search latency percentiles, qps, cold first query (3 arms x tiny, small, medium) | `to_json_list()` | 10 x 2 | negligible |

Cells: 9. Per-call exposure: the timer is a few ms to tens of ms (the code comment at `l3_sparse.py:245` says p50 9.5 ms to 7.0 ms at 1M docs on a laptop; a comment, not a measurement of mine).

### 3.6 l4 time series, `arcadedb_ts_doc` and `arcadedb_ts_native` (`l4_tsbs.py:272`, `530`)

Timer includes query plus read: yes. The loop (`l4_tsbs.py` about 2060-2085) times `getattr(b, qn)()`, QITER=100 per query (`l4_tsbs.py:64`). Both arms: `q_last`, `q_range`, `q_global`, `q_orderlimit` use `.to_list()`; `q_groupby` and `q_high` go through `BulkRead._large` (`l4_tsbs.py:252-263`) which reads the typed Arrow table with `ResultSet.to_arrow()` as the headline, and the same queries are timed again with `.to_list()` as the labelled sensitivity (`q_*_plain_ms`, loop at `l4_tsbs.py` about 2113-2125, DECISIONS #170 amendment, CAMPAIGN section 7 item 4 of "What the 2026-11 instrument measures"). `q_last_windowed` also runs (`to_list`, 1 row).

| cell / metric | read call | rows x cols per call | calls | class | timed call |
|---|---|---|---|---|---|
| q_last | `to_list()` | 1 x 2 | 100 | negligible | `l4_tsbs.py:320-322` (doc), `640-648` (native) |
| q_range | `to_list()` | 60 x 2 (asserted, `l4_tsbs.py` shape check about 2150-2165) | 100 | negligible | `324-327`, `664-673` |
| q_global | `to_list()` | 12 x 2 (asserted) | 100 | negligible | `329-332`, `675-681` |
| q_orderlimit | `to_list()` | 5 x 2 (asserted) | 100 | negligible | `355-358`, `705-709` |
| q_groupby, ts100 | `to_arrow()` headline, `to_list()` sensitivity | hosts x 12 hours = 1,200 x 3 (INFERRED from the SQL; the lane asserts only more than 12 rows) | 100 each | moderate (Arrow headline), moderate to dominant for the plain `to_list` sensitivity (about a thousand rows x 3 values) | `l4_tsbs.py:334-343`, `683-692` |
| q_groupby, ts1000 | same | 1,000 x 12 = 12,000 x 3 (INFERRED) | 100 each | dominant | same |
| q_high, ts100 | `to_arrow()` headline, `to_list()` sensitivity | about 33,000 x 3 (comment `l4_tsbs.py:95-96`: 32,944 rows over the 12 h window on the laptop corpus) | 100 each | dominant | `l4_tsbs.py:345-353`, `694-703` |
| q_high, ts1000 | same | about 393,000 x 3 (comment `l4_tsbs.py:106`: "393k rows, about 20 MB") | 100 each, budget-capped | dominant | same |
| ingest, settle, disk, memory | `insert_many` / async writes | 0 | n/a | not exposed |

Cells: 4 (2 arms x ts100, ts1000). All four contain a dominant metric (`q_high`) and a dominant or moderate one (`q_groupby`). I found no 2026-11 l4 rows with `q_high_rows` on mini (grep of `*.jsonl` under `~` returned nothing), so the row counts here come from code comments and the SQL, not from rows.

### 3.7 lifecycle, `arcadedb_embedded` (`l5_lifecycle.py`)

I assume the ArcadeDB embedded arm runs the `l5_lifecycle.py` main (INFERRED: its `main()` routes `surrealdb*` away at the top; `l5_lifecycle_embedded.py` holds the single-model embedded engines, not ArcadeDB). The published columns are open, close and action. `cycle()` times three windows (`l5_lifecycle.py:475-520`): open (`open_database`), action (the mode's read or write, t1 to t2) and close. The read is `list(db.query(lang, text))` (`_read`, `l5_lifecycle.py:341-356`), so the iteration of the ResultSet is inside the action window; the row-to-dict conversion is after t2 on purpose. ITERS and WARMUP come from the stage: 5 and 2 (`make_2611_stages.py:155`), medians of the kept cycles.

| situation | read statement (READS, `l5_lifecycle.py` about 277-297) | rows per read | class |
|---|---|---|---|
| empty | no read | 0 | not exposed |
| doc | `SELECT count(*) FROM D` | 1 | negligible |
| doc_idx10 | `SELECT FROM D WHERE p0 = 5 LIMIT 10` | 10 full records | negligible |
| graph | `SELECT count(*) FROM (SELECT expand(out('E')) FROM P LIMIT 100)` | 1 | negligible |
| graph_gav | Cypher `... RETURN count(c) AS n` | 1 | negligible |
| vector | `SELECT FROM (SELECT expand(vectorNeighbors('V[emb]', [...], 10)))` | 10 full records, each with a 64-float embedding (`DIM=64`, `l5_lifecycle.py:52`) | negligible |
| sparse | `SELECT expand(vector.sparseNeighbors(...))` | 10 | negligible |
| ts | `SELECT count(*) FROM T` | 1 | negligible |

Cells: 32 (8 situations x 4 scales). Only the action column sees the read; the open and close columns that the lifecycle table is about do not (INFERRED from the three windows). The action window is open-handle read, with 5 samples, so a fixed per-call change is visible there but the volume is at most 10 records.

## 4. Outside the chain: e4 (READ, not a paper cell)

`e4_decomp.py` runs `deployment_decomp_probe.py`: `SELECT id, customer_id, amount, region FROM orders LIMIT n` for n in 1, 10, 100, 1,000, 10,000, 100,000 (`SIZES`, line 72 of the probe), embedded arm timed as `db.query(...).to_json_list()` (probe lines 385, 436; the module docstring says it was chosen to match what HTTP returns), REPS 15 and warm-up 3 (`e4_decomp.py`). This is the only harness cell that is read-path dominated at every size from 1,000 rows up, and it has no stage in the 2026-11 chain. If e4 is ever staged for the paper, it is the cell a bindings change moves.

## 5. Counts (each cell counted once, at its worst metric)

| class | cells | which |
|---|---|---|
| dominant | 4 | l4, both arms, ts100 and ts1000: `q_high` always (about 33k and 393k rows), `q_groupby` at ts1000, and the `*_plain` sensitivity rows |
| moderate | 2 | l2 olap sf1full, GAV on and GAV off: `degree_dist` returns 301 rows, but inside a whole-graph aggregation, so the read is a small share (INFERRED) |
| negligible | 55 | l1tpc 4, l2 oltp 2, e2 4, l3d 4, l3s 9, lifecycle 32 |
| total | 61 | |

Orthogonal tag, not a class: per-call exposed (the whole timer is tens of microseconds for a 1-row read). 4 of the 61 cells carry such a metric: l2 oltp sf1 and sf10 (`point`, `hop1`), l1tpc oltp tpch1 and tpch10 (`crud_read`). They are counted as negligible above because the row count is 1.

## 6. Can the JVM-versus-native gap in the embedded rows be the read path? Evidence from existing rows

Source: the mini probe worktrees `~/fourarm-wt/jvm/benchmarks/experiments/results/runs_page_a3a5d1245_2611.jsonl` (65 rows) and `~/fourarm-wt/native/.../runs_page_a3a5d1245_2611.jsonl` (66 rows), engine_version 26.11.1, instrument 2026-11, READ with `cat` over ssh and compared with a throwaway script (scratchpad `gap.py`, `uv run --no-project python -I`). They hold one rep per durability class (n=1 per cell for olap, 2 for oltp counting relaxed and strict), not the n=3 of the paper, and no l3s, l4 or lifecycle rows. Several native cells also show nonzero `host_throttled_ms`, so read these as direction and rough size only.

- Cells with 1 to 10 row results are slower on the native chain, not the JVM chain, the opposite sign of the read-path finding: l1tpc olap tpch1 and tpch10 (q1, q6, top_parts, ship_mode, by_month: native/JVM 1.8 to 3.0 on the median column), l2 olap sf1full (1.3 to 2.2 for the five hand-written queries and the LSQB ones I looked at), e2 hybrid (3 to 11), l3d search (1.1 to 1.5 at the matched settings), and the l2 oltp hop2 and hop3f at sf10 (about 6). With a 1-row result there is no read volume for the bindings to be slow at, so these gaps are engine, memory or process-level effects (what causes them is not established here).
- Where the timer is a pure binding round trip (l2 point and hop1 at sf1, l1tpc crud_read at tpch1) native/JVM is 0.84 to 1.2, i.e. no sign that the per-call part favors the JVM wheel.
- The one place where the JVM chain's read cost can appear is l4 `q_high` and `q_groupby`, which this probe does not contain. There the two wheels can differ in both directions (JVM slower on plain objects at 1k+ rows, native slower on `to_arrow` at 1M rows, from the caller's A/B), and the rows already hold both reads (`q_high_ms` on Arrow, `q_high_plain_ms`), so the read-path share can be taken from the paper's own rows once they land: compare `q_*_ms` with `q_*_plain_ms` per chain.

Conclusion: the embedded gaps visible so far (l1tpc, l2, e2, l3d) cannot be the read path. A gap in the l4 `q_high` and `q_groupby` columns could be, and is checkable from the rows themselves.

## 7. Final lists

Cells where a bindings change to result reading could move the number by a visible amount:

1. l4 `arcadedb_ts_doc` ts100, ts1000: `q_high` (Arrow headline and `q_high_plain`), `q_groupby` (Arrow headline and `q_groupby_plain`; moderate at ts100, dominant at ts1000).
2. l4 `arcadedb_ts_native` ts100, ts1000: the same four metrics each.
3. e4 decomposition embedded arm at 1,000 rows and up (only if it is ever staged; not in the 2026-11 chain).
4. Only for a change to the per-call path (not to row reading): l2 oltp sf1, sf10 `point` and `hop1`, and l1tpc oltp tpch1, tpch10 `crud_read`. These are 1-row reads with p50 of tens of microseconds in the probe, so a fixed per-call saving or cost is the whole number.

Cells where it cannot (by volume: 1 to about 300 rows, or timers dominated by engine work or durable commits):

1. l1tpc olap (q1, q6, top_parts, ship_mode, by_month) at both scales, and l1tpc oltp new_order, payment, insert, update, delete.
2. l2 olap sf1full: all 14 queries (GAV on and off); `degree_dist` returns 301 rows inside a timer of about 150 ms on the JVM chain.
3. l2 oltp hop2, hop3f, write, update, delete.
4. e2 hybrid (retrieval, filtered, hybrid) and atomicity at both sizes.
5. l3d dense search, sweeps and mutate passes (fp32 and int8), both scales.
6. l3s sparse search, all three arms, all three scales.
7. lifecycle, all 32 cells (the open and close columns do not contain a read; the action column reads at most 10 records).
8. l4 `q_last`, `q_range`, `q_global`, `q_orderlimit`, `q_last_windowed` (1 to 60 rows) and the ingest, settle, disk and memory columns of l4.

Open points: (a) overlay drivers for dense and sparse not read; (b) lifecycle driver routing for the ArcadeDB arm is INFERRED; (c) l4 row counts are from comments and the SQL, no 2026-11 l4 rows were found on mini to confirm them; (d) the probe rows in section 6 are n=1 per cell and partly throttled.
