# Which bindings API calls the paper's embedded arms make, and what that does to tonight's candidate ranking

Written 2026-11-04. Read-only desk audit (no workload run, no number measured here). Sources: the harness `benchmarks/experiments/` of humemai/arcadedb-embedded-python at main 4cdf7815dd plus the diff of PR #554 (switches the import to `arcadedb`); the bindings at ArcadeData/arcadedb-python origin/main 7e64c5e (`~/repos/humemai/arcadedb-python`); `out-20261103/d2/CENSUS-REPORT.md`, `d3/PROFILE-SUMMARY.md`, `../../BACKLOG-bindings.md` (Try-all plan). Line numbers are of harness main and of the bindings origin/main; "~" means read from a window, not pinned.

Scope limit: lanes read in full for the embedded ArcadeDB arms: l1_tpc, l2_graph, l3d_dense, l3_sparse, e2_hybrid, l5_lifecycle. Only grepped: l1_tabular (retired per its own comment), l4_tsbs, e3_recovery, e4_decomp, l6_restart. The served arms (HTTP, `lean_http`) make no bindings call and are out of scope. Four-arm pass = embedded native, embedded JVM, served native, served JVM; only the two embedded arms touch the bindings.

## 1. Headline finding

The paper's timed paths use a narrow slice of the API. Everything is `db.query / db.command(language, text, params)` consumed by `.to_list()` or `.to_json_list()` (both already batched: one crossing per batch, not per row), explicit `begin()/commit()` or `with db.transaction()`, `graph_batch(...).create_vertices / new_edges`, `insert_columns / insert_many`, and `to_java_float_array` for vectors. The harness never calls `lookup_by_key`, `lookup_by_rid`, `find_nearest*`, `save/modify/delete`, `new_vertex/new_edge/new_document`, edge getters, `.first()/.one()/.count()`, `Result.get*`, `Document.get`, `run_in_transaction`, or `AsyncExecutor.command/query/create_record`. The two largest discovery signals (JVM `Document.to_dict` 18, `Result.to_dict` 14, property names 12, `ResultSet.__iter__` 2.2 per row) are on paths the paper does not time. Native small-op glue shares from D-3 (lookup_by_key 63%, edge ends 55%, in/out edges 48%, find_nearest 23%) are likewise for ops the paper does not make; the D-3 paths the paper does make are `txn_begin_commit` (58%), `txn_empty` (60%), `txn_insert` (8% glue), and the SELECT-by-id read behind `crud_read`.

Consequence: the glue share of any single timed paper operation is small, because the timed ops are mostly engine work (WAL commit, vector search, Cypher traversal, bulk build). Expected effects below are bounded accordingly. None is a measured claim.

## 2. API use per lane (inside the timer or not)

T = inside a timed region, U = untimed (setup, digest, readback).

### l1_tpc (embedded arm `ArcadeEmbedded`, l1_tpc.py:1052-1257)

| API | where | T/U |
|---|---|---|
| `create_database(jvm_kwargs=...)`, `command("sql", DDL)` | :1062, :1107-1126 | inside `build_s` (build timer :1958-1961) |
| `async_executor()`, `get_parallel_level`, `set_transaction_sync`, `get_commit_every` | :1096-1106 | setup, inside `build_s`, a handful of crossings |
| `insert_columns("LineItem", cols, parallel=True)` (else `insert_many(..., parallel=True)`) | :1160-1179 | T (build_s), dominant cost of the cell; batch-level crossings, Java-side async writers |
| `query("sql", "SELECT count(*)...").to_list()` | :1184 | T (inside build_s), once |
| `insert_many("Part", rows, commit_every=BATCH)` | :1190-1194 | T (build_s) |
| `command("sql", "CREATE INDEX ...")` | :1196 | T (build_s, `index_timer`) |
| `olap`: `query("sql", Q).to_list()` | :1198-1199, loop ~2016-2043 | T, OLAP_ITER repeats, result a few rows, query ms to s: engine-bound |
| `new_order`: `begin`, `query(...,{named}).to_list()`, `command` x2, `commit` | :1201-1210 | T, OLTP_OPS timed + OLTP_WARMUP untimed |
| `payment`: `begin`, `query().to_list()`, `command` x2, `commit` | :1212-1219 | T |
| `crud_insert/update/delete`: `begin`, `command(named)`, `commit` | :1223-1244 | T, CRUD_OPS = 1000 each |
| `crud_read`: `query("sql", SELECT ... WHERE ckey=:c).to_list()` | :1230-1232 | T, 1000 ops, the smallest timed op in the paper (tens of us) |
| `crud_scan / oltp_scan / stock_scan / payments_n`: `query().to_list()` | :1246-1257 | U (digests) |

### l2_graph (`ArcadeGraphEmbedded`, l2_graph.py:189-415)

| API | where | T/U |
|---|---|---|
| `graph_batch(use_wal=True, expected_edge_count=N)`, `create_vertices("Person", chunk)` (dict rows), `new_edges(src, "KNOWS", dst, [{"since": s}])` | :247-259 | T (`build_s`, :3500-3552) |
| same for the message half, `create_vertices(label, [{"id": v}])`, `new_edges(src, rel, dst)` | :337-361 | T (when the full network is loaded) |
| `command("sql", CREATE GRAPH ANALYTICAL VIEW)`, poll `query("sql", ...).to_json_list()` | :390-394 | T for OLAP: `post_build` is inside `build_s` (:3550-3552) and priced as `gav_build_s` |
| `run_cypher`: `query("opencypher", text, params).to_json_list()` | :401-404 | T: every OLTP read (1/2/3-hop, filtered), every OLAP and LSQB query (read loop ~3624-3626) |
| `run_cypher_write`: `with db.transaction(): command("opencypher", text, params)` | :406-411 | T: insert/update/delete phases, 1000 each (:3750-3800) |
| `index_readback`, `person_scan`, `edge_scan`, `run_visited` | :193-198, via run_cypher | U |
| `open_database` (reopen probe) | :221-229 | T for the reopen measurement |

### l3d_dense (`ArcadeEmbedded`, l3d_dense.py:562-740)

| API | where | T/U |
|---|---|---|
| `graph_batch(batch_size, commit_every, use_wal=True)` + `create_vertices("Article", [{"vid", "embedding": to_java_float_array(vec)}])` | :671-675 | T (`ingest_s` :3265-3270), one `to_java_float_array` per vector, up to deep10m scale |
| `command("sql", CREATE INDEX ... LSM_VECTOR METADATA ...)` | :683-688 | T (`index_s`) |
| `search`: `query("sql", "...vectorNeighbors(?,?,?,?)", name, to_java_float_array(q), k, ef).to_list()` | :711-718 | T (per-query latency, QPS: loop :3360-3370, warm-up :3346) |
| `insert_vectors`: `begin`, per vector `command("sql", INSERT ... :e)` with `to_java_float_array`, `commit` | :720-726 | T (`mutate_insert_s` :3447-3449) |
| `delete_vectors`: `begin`, `command(... IN :ids)`, `commit` | :728-737 | T (`mutate_delete_s` :3431-3433) |
| `schema.get_index_by_name(...).getIndexesOnBuckets()[0].getStats()` | :702-704 (also l5_lifecycle.py:325, bench_common.py:701) | U; JVM-only raw Java object, wrapped in try/except so the native arm records an `*_error` (a coverage note, not a speed issue) |

The harness uses the SQL function `vectorNeighbors` with a positional ndarray parameter, NOT `find_nearest`. On native a float ndarray among positional `?` goes through the float32 side buffer already (`_native/codec.py:62-109`, :162-173).

### l3_sparse (`ArcadeEmbedded`, l3_sparse.py:165-270)

On main this arm is JVM-only (`get_java_database()`, `jpype.JArray`, `idx.compact()`). PR #554 replaces all three:

| API after #554 | T/U |
|---|---|
| ingest: `db.insert_many("Doc", generator of {"id","tokens": list[int],"weights": list[float]}, commit_every=INGEST_BATCH)` | T (build_s), ragged int and float lists per document, both wheels |
| settle: `db.command("sql", "COMPACT INDEX `Doc[tokens,weights]`")` | T (settle step) |
| search: `db.query("sql", ARCADE_SPARSE_SEARCH_SQL, name, idx_list, vals_list, k).to_json_list()` | T (loop ~837-847): Python lists as parameters, converted by `core.Database._convert_args` / `type_conversion.convert_python_to_java` on JVM (already one Object[] for plain-scalar lists, `type_conversion.py:583-600`) and `encode_params` on native |

This is a NEW path for the paper's sparse numbers (the old ingest was a per-document `newDocument().set().save()` loop in Java objects, commented "1.8x faster than SQL INSERT batches"). Nobody has profiled `insert_many` with ragged list properties on native or JVM; N-04b/TA-9 only covers nulls, NaN, datetimes.

### e2_hybrid (`ArcadeE2`, e2_hybrid.py:225-415)

| API | where | T/U |
|---|---|---|
| `graph_batch(..., bidirectional=True, use_wal=True)`, `create_vertices("Product", rows with to_java_float_array)`, `new_edges(src, "RELATED", dst)` | :282-303 | T (ingest) |
| `hybrid_op`: `with db.transaction():` then `query(vectorNeighbors).to_list()`, `query(... out('RELATED')).to_list()`, `command("UPDATE ... IN :ids")` | :308-330 | T (the hybrid op, latency per op) |
| `_vec_topk`, `_hop`, `_docs`, `_rank_candidates`: `query("sql", ..., params).to_list()` | :368-408 | T (retrieval and filtered-search ops) |
| `total_views`: `query().to_list()` | :410-412 | U |

### l5_lifecycle (l5_lifecycle.py)

| API | where | T/U |
|---|---|---|
| `open_database(DB)` | :483-485 | T (`open_ms`) |
| `_read`: `list(db.query(...))` | :343-358 (vector :345-347, others :351-355) | T (inside the action window t1..t2), iterates the ResultSet with `__iter__/__next__`: 1 row (`count(*)`), up to 10 rows (`doc_idx10`, vector, sparse) |
| `_write`: `begin`, `command("sql", INSERT)`, `commit`; `_write_own` the same with situation-specific inserts | :378-424 | T (action window) |
| `r.to_dict()` of the kept rows | :505-510 | U: explicitly AFTER t2 ("no conversion is charged to the action timer") |
| `db.close()` | :532 | T (`close_ms`) |
| cold-start subprocess: `start_jvm()` / library load, `open_database` | :646-660 | T (`import_ms`, `jvm_start_ms`, `first_open_ms`, `cold_process_ms`) |
| `build()`: `create_database`, begin/command/commit loops, `close()` | :118-250 | untimed except the build session close time it returns |

### Not in the stated lane list (grepped only)

l4_tsbs (`ArcadeTS`, :272-362 and :606): `insert_many("Point", ...)`, a `async_executor()` at :606, reads `to_list()` or `to_arrow()` (`rs.to_arrow()` for large results, :257); timed. I did not trace the async executor use or whether `Point` rows carry datetimes (which would put TA-9/TA-12 on a paper path). Check before concluding for l4.

## 3. What the lanes do NOT call (so these candidates do not touch the paper)

`lookup_by_key`, `lookup_by_rid`, `find_nearest`, `find_nearest_by_key`, `find_nearest_approximate`, `find_nearest_hits_get`, `save`, `modify`, `delete`, `new_vertex`, `new_edge`, `new_document`, `Vertex` edge getters (`out_edges`, `in_edges`, `get_in`, `get_out`), `ResultSet.first/one/count/iter_dicts/iter_chunks`, `Result.get/get_raw/get_rid/get_vertex/get_edge/get_element/to_dict/get_property_names`, `Document.get/to_dict/get_property_names`, `run_in_transaction`, `AsyncExecutor.command/query/create_record`, `db.schema` writes. Untimed exceptions: l5 `r.to_dict()` (after t2), l2 index readback.

## 4. Ranking

Rule: score = used in a timed paper path x glue (non-engine) share x how often it runs, then discounted by the cost and risk of landing it before the freeze. Frequencies are counts per cell from the harness (OLTP_OPS and CRUD_OPS are 1,000 timed per phase, with OLTP_WARMUP = 2,000 untimed; OLAP_ITER = 100; vector searches = every test query; builds = once per cell but up to 10M vectors or 60M rows).

Every glue share quoted is a D-3 or D-2 figure for a similar op, not a measurement of the paper path.

| rank | candidate (id) | wheels | paper lanes, timed? | glue share evidence | expected effect on a paper number |
|---|---|---|---|---|---|
| 1 | Float vectors in `GraphBatch.create_vertices` on native: ndarray rows reach the library as `{"~": ["F", value.tolist()]}` JSON text (no float32 matrix, `_native/codec.py:108` default path with `_bin` unset, `_native/extras.py:37-40` `_enc`) while the JVM build sends a binary matrix (`graph_batch.py:246-277` `split_float_vectors`). NOT in the discovery list, found by reading the harness. | native (and check JVM, see below) | l3d build `ingest_s` (T, headline ingest column, up to deep10m), e2 ingest (T) | Bindings' own test header: "a list of 128 floats written as JSON text cost Python about 450 ns a number and the engine's parser about the same again, so a vector load spent most of its time on the text". Estimated dim-96 vector = about 85 us of text work per vector against an engine insert of tens of us; UNVERIFIED for native create_vertices, no probe exists | If confirmed: the largest single glue lever on a timed paper number, plausibly a large fraction of native dense/hybrid `ingest_s`. If not confirmed (a layer I did not read converts it), 0 |
| 2 | Native `NativeResultSet.to_json_list` builds dicts then converts every row a second time (`[json_native(row) for row in self._drain_dicts()]`, `_native/database.py:293-297`), plus the per-statement reply decode; tiny-result read path generally (`_exec` :501-567, `_drain_dicts`) | native (JVM `to_json_list` is already batched JSON) | l2 every read and OLAP/LSQB (T, the whole lane runs `to_json_list`), l3_sparse search (T), l1_tabular (retired) | D-3: native SELECT-by-id decomposition json_loads 4.9 us, encode_params 2.4 us of a 30 us call (BACKLOG N-03); `lookup_by_key` timers: glue 62.6% | Small per op (microseconds of 100s of us to ms for Cypher hops); most visible on the short 1-hop/2-hop reads of l2 and the sparse search. Bounded at a few percent |
| 3 | Transaction calls: (a) native `begin/commit` decode a JSON reply for a status (`_tx` -> `_call`, `_native/database.py:585-600`; D-3 `txn_begin_commit` 58% glue of 7.2 us, `txn_empty` 60% of 11.5 us); (b) JVM `with db.transaction()` = 4 crossings, the stack mark and commit witness in separate calls (`core.py` `_transaction_stack_mark` / `_transaction_commit_mark`, `transactions.py:17-33`; census 4 vs minimum 2; the TA-3 (d) part of PR #524, never ported) | both | OLTP of l1_tpc: new_order, payment, crud_insert/update/delete (explicit `begin/commit`, so (a) only), l2 writes (`with db.transaction()`, (a)+(b)), e2 hybrid_op (`with db.transaction()`), l5 `_write` (T) | census 6-8 crossings for transactions both wheels; 8 per `with` block with one INSERT on native | Applies to every write op in the paper (about 5 phases x 1,000 timed + 2,000 warm-up per cell in l1_tpc alone). Saves only a few us of a commit that waits on WAL: low single-digit percent of OLTP p50, more on `crud_*` and e2 if the engine part is fast. Python-only |
| 4 | G-01 Python cyclic GC during `insert_many` (TA-2): the JVM wheel spends 19-28% of the insert wall in GC (untimed, one run each, `python-gc-ingest-ab-laptop-20261025/step1.out`), 0 collections inside the call on native | JVM | l3_sparse ingest after PR #554 (now `insert_many` over a generator of list-valued dicts: exactly the allocation pattern of the step-1 probe), l1_tpc `Part` load (small), l4 `insert_many` (T) | measured share above; sure H that the cost exists | If the library pauses the collector inside `insert_many`: untimed 17-22% of the sparse JVM ingest wall. Also a fairness question (comparators do not get it) and a semantic risk (README of the held study). Decide docs tip vs library change; not a silent default |
| 5 | Sparse `insert_many` with ragged int/float list properties, both wheels (new path in PR #554; TA-9 N-04b-style): ragged lists keep the JSON text path (`test_float_vector_bulk.py` header: "pin which values keep the JSON path (... ragged or null vectors)") | both | l3_sparse build_s (T) | no profile; the only per-row figure is the datetime probe (native 17.7 to 24.4 us per row) | Unknown. Needs a 10-minute untimed probe (rows/s per wheel against the old Java-object path) BEFORE the freeze: if sparse build_s moves between main and PR #554 for reasons unrelated to the engine, the paper table moves with it. Implementation only if the probe shows a cliff |

Changing nothing is also an outcome: items 2 and 3 are real but small. Item 1 is the only candidate with a plausible lever above 10% on a headline number, and it has no measurement behind it yet.

### Where each of the top 5 changes code (ArcadeData/arcadedb-python, origin/main)

| # | file and function |
|---|---|
| 1 | `src/arcadedb/_native/extras.py` `GraphBatch.create_vertices` (:233-300) and `_op`/`_enc` (:37-40, :153-156); `src/arcadedb/_native/codec.py` `_default`/`_prep` (:62-135) and the binary-params builder (`encode_params`, :177-220); the JVM-side reference is `src/arcadedb/graph_batch.py` `create_vertices` (:172, `split_float_vectors` at :277). A Java-side change (`NativeExtras.java`, `arcadedb_n_gb` taking a side buffer) means an image rebuild (NEED_GB 13): decide with a probe first whether a Python-only route exists. Also verify on the JVM wheel that a `JArray(JFloat)` value (what the harness passes via `to_java_float_array`) reaches `split_float_vectors`, which accepts "a list or a numpy array" (`type_conversion.py:973-974`); if it does not, the harness should pass the float32 rows directly (harness change, not bindings) |
| 2 | `src/arcadedb/_native/database.py` `NativeResultSet.to_json_list` (:293-297) and `_drain_dicts`; `src/arcadedb/_native/codec.py` `json_native` and the reply `loads` object_hook (:360); `NativeDatabase._exec` (:501-567) |
| 3 | `src/arcadedb/_native/database.py` `NativeDatabase._tx`, `begin`, `commit` (:585-600), `transaction()` (:602) and `TransactionContext`; `src/arcadedb/core.py` `Database.transaction/begin/commit` (:625-649), `_transaction_stack_mark`, `_transaction_commit_mark` (~:596-600) and `src/arcadedb/transactions.py` `TransactionContext.__enter__/__exit__` (:17-33); Java side `src/java/com/arcadedb/python/DbCalls.java` if one bridge call returns the mark |
| 4 | `src/arcadedb/core.py` `Database.insert_many` (:691-905), around `_insert_many_bulk`/`_insert_many_chunk` (:837-905); optionally docs only |
| 5 | `src/arcadedb/core.py` `_insert_many_bulk`/`_insert_many_runs`, `src/arcadedb/type_conversion.py` `split_float_vectors` and the tagged-value encoders (:700-1000); native `src/arcadedb/_native/database.py` `_insert_chunk` (:798-836) and `_native/columnar.py` |

## 5. Candidates that touch a paper path by POLICY, not glue (do not change before the freeze without an explicit decision)

| candidate | what it touches |
|---|---|
| J-22 / TA-7 AOT cache default-on (`src/arcadedb/aot.py`, opt-in `ARCADEDB_AOT=1`; harness sets no AOT variable, grep found none) | l5 cold-start columns on the JVM arm (`import_ms`, `jvm_start_ms`, `first_open_ms`, `cold_process_ms`, cold subprocess :646-660). Flipping the default moves every JVM row of those columns |
| J-06 commit size / TA-8 (default `commit_every` of JVM `graph_batch`/`insert_many`) | l2 `graph_batch(use_wal=True, ...)` leaves batch size and commit cadence at defaults (:247); l3d and e2 pass `commit_every=BATCH` explicitly, l1_tpc `insert_many("Part", commit_every=BATCH)`. A default change moves the l2 JVM build |
| `commit_every` native default 1000 (`a215349`, already merged) | l2 native build (same graph_batch call): already in force, make sure the pinned native wheel has it |

## 6. Can wait for post1 (no timed paper path touches them)

- T-01 (J-03, J-10, J-13, J-15, J-21): `Document.get_raw` 2 to 1 crossing, `one()`, `count()`, `lookup_by_key` without Java arrays, Optional accessors, java.time getters, `find_nearest_by_key` metadata crossings. No lane calls them.
- TA-1 N-07/B-01 `find_nearest` (#203, #204) and the study find-nearest-native-ab-laptop-20261103: the harness searches through SQL `vectorNeighbors` with an ndarray positional parameter (already side-buffered), never `Database.find_nearest` or `VectorIndex.find_nearest`. Valuable for users, irrelevant to the paper.
- Discovery D-2 top rows: JVM `Document.to_dict` (18), `Result.to_dict` (14), `get_property_names` / `property_names` (12), `Result.get_rid` (5), `get_vertex/get_edge/get_element`, `Document.get`, `ResultSet.one`, `ResultSet.count`, `iter_dicts`, `iter_chunks`. Only `ResultSet.__iter__` is used, once per l5 `_read` (up to 10 rows, T), a small cost on the l5 action column of the JVM arm (about 2.2 crossings per row from D-2, at most about 22 for 10 rows); the `to_dict` in l5 is after t2. Cheap fix only if the harness cannot call `.to_list()` instead (a harness line, not a bindings change; that would also change what the l5 JVM row measures, so keep as is).
- D-3 paths with no caller: `lookup_by_rid`, `lookup_by_key`, `find_nearest`, `find_nearest_by_key`, `find_nearest_hits_get`, `save`, `modify_set`, `delete`, `new_vertex`, `new_edge`, `out_edges`, `in_edges`, `edge_ends`, `run_in_txn` (native #201 already shipped), `txn_insert` (92% engine on native already).
- TA-3 pieces (a) to (c) of PR #524 (get_raw, one/count, lookup_by_key); only piece (d) (transaction mark) is on the paper path, see rank 3.
- TA-4 / J-16 async callback proxy: `insert_many/insert_columns(parallel=True)` call `DocumentBatcher` Java-side (`core.py:906-1000`), no per-record callback. Verify l4's `async_executor()` use (l4_tsbs.py:606) before final classification.
- TA-5 N-10 `save()` echo; TA-6 J-06..J-08 `graph_batch` list/dict/datetime properties (the paper's graph properties are scalars: `{"since": int}`, `{"id": int}`; the vector property of l3d/e2 is rank 1, a different problem); TA-10 concurrency crossings; TA-11 N-13 streaming `to_arrow/to_polars` (only l4's large-result read uses `to_arrow`, rows are DuckDB comparisons; check l4 membership); TA-12 confirm #82; R-1..R-18 robustness rows; N-R2 binary results.
- Datetime/Decimal on the bulk path (TA-9 N-04 native half): not on a traced paper path (l1_tpc rows hold strings for dates: `str(t.l_shipdate)`, l1_tpc.py:1171). Re-check for l4 `Point` rows.

## 7. Two harness-side observations (not bindings work)

- `schema.get_index_by_name(...).getIndexesOnBuckets()` (l3d_dense.py:702, l5_lifecycle.py:325, bench_common.py:701) is a raw Java object call. PR #554 does not touch it; on the native build these record an `*_error` field instead of counters. Untimed, but the engine-stats columns will be empty on the native arm.
- `to_java_float_array` is called once per vector in l3d and e2 (timed ingest, search and mutate). On native it returns a float32 ndarray (`vector.py:36-52`), so `create_vertices` receives ndarrays: see rank 1.

## 8. What to run first (all untimed, minutes, no engine change)

1. Native vs JVM `create_vertices` with 96-d float32 vector rows (rank 1): rows/s and bytes of JSON text per vector, 50k rows, both wheels. Decides whether rank 1 is real.
2. `insert_many` with ragged `tokens/weights` lists, both wheels, 100k docs (rank 5): us per doc, plus GC collections inside the call on JVM (rank 4).
3. cProfile of one l2 read (`query("opencypher").to_json_list()`) and of one `with db.transaction()` write on native (ranks 2 and 3), using the D-3 harness `profile_paths.py` with a new `to_json_list` path (not among its 17).
