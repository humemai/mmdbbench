<!-- REMOVE WHEN: the study is scored (results/score.txt), its verdict is folded into research/bindings-write-path-audit-20261109.md, and any PR it names (arcadedb-python #318, #324, #325) is opened or dropped. PREPARED 2026-11-09 17:59 KST, NOT RUN: no cell has run, nothing was timed, nothing was built, the mini was not touched. -->
# Both wheels, ingest shapes of the paper campaign: how much of the load wall is Python glue, and where #318, #324 and #325 would help (untimed profile, prepared 2026-11-09)

Question: for each ingest shape of the paper campaign (l1tpc LineItem and Part, l2 graph vertices, e2 products, l3d vectors, section 5 of `research/post1-paper-cell-scope-20261109.md`), how much of the load wall time of the released 26.11.1 wheels is Python-side preparation, how much is the foreign call plus the engine's own commit and write work, and which of the three open write-path issues would move a shape enough to deserve a timed A/B? The issues (`gh issue view N --repo ArcadeData/arcadedb-python`, bodies read 2026-11-09):

- #318: both wheels run a per-row Python validation loop (`json_bulk_dumps_tagged`, `type_conversion.py:931-983`) before `json.dumps` in `insert_many` and `create_vertices`; its own "measure first" asks for CPU per row of a plain scalar table, warmed.
- #324: the JVM wheel sends string and object columns across JPype one element at a time (`core.py:_column_to_java`); numeric columns already cross as one array. Its "measure first": a table with two string columns, and `insert_many` on the same table.
- #325: native `insert_columns(..., parallel=True)` skips the columnar entry (`_native/database.py:1333-1336`: the fast path is under `if not parallel`), so the LineItem load takes column-to-row conversion plus JSON text; its "measure first" is the LineItem-shaped table, native against JVM, with the interval rule fixed before the run.

THIS IS A PROFILE, NOT A BENCHMARK. It runs untimed on cores 8-11 (the untimed lane, DECISIONS #291), with accounting wrappers inside the process. Its seconds are phase shares for the decision rule below. No figure from it is a speed claim, goes on a benchmark page, or is quoted as a result outside the decision it feeds. The timed A/B that a verdict names is a separate study with its own pre-registration (DECISIONS #240).

## Shapes (the data shape and the call of the lane, not the lane harness)

Every shape is generated from the row number by pure functions (`profile.py`: `li_columns`, `part_columns`, `person_columns`, `product_columns`, `article_columns`, `vec_matrix`), so no download exists and every call, cell, wheel and repetition loads the same rows for the same row numbers. The lane's own data supply (parquet read, `astype(str)`, vector generation) is outside every window; its seconds are recorded as `supply_s` for reference only.

| shape | lane source | call, as the lane makes it | rows per call | measured calls | warm-up calls (dropped) | schema |
|---|---|---|---|---|---|---|
| `li` | `l1_tpc.py:346-349, 1160-1163, 1305-1315` | `db.insert_columns("LineItem", cols, parallel=True)`; 6 numeric columns (2 long, 4 float64 numpy) and 4 `str` object columns (`l_shipdate` a distinct 10-character string per row) | 122,880 | 4 (491,520 rows) | 1 | document type with `BUCKETS` = the async writer count (the lane's rule), 10 typed properties |
| `part` | `l1_tpc.py:1190-1193` | `db.insert_many("Part", rows, commit_every=10000)`; row dicts `{p_partkey, p_retailprice, stock}` built by the loader | 10,000 | 20 (200,000) | 3 | document type, `p_partkey LONG` |
| `g1` | `l2_graph.py:211-216, 250-259` | `gb.create_vertices("Person", chunk)` inside one `db.graph_batch(use_wal=True, expected_edge_count=...)`; the loader also fills the RID map as the lane does; `{id, name, age, city}` | 5,000 | 20 (100,000) | 4 | vertex type with the four properties and `CREATE INDEX ON Person (id) UNIQUE` |
| `e2` | `e2_hybrid.py:256-303` | ONE `create_vertices("Product", rows)` per measured call inside `graph_batch(batch_size=5000, bidirectional=True, commit_every=5000, use_wal=True)`; rows carry `a.to_java_float_array` of 64 float32 | 50,000 | 2 (100,000) | 1 | vertex type, `ARRAY_OF_FLOATS` embedding |
| `l3d` | `l3d_dense.py:660-676` | `gb.create_vertices("Article", chunk)` inside one `graph_batch(batch_size=10000, commit_every=10000, use_wal=True)` (open and close are their own windows); `a.to_java_float_array` of 96 float32 (the deep10m width) | 10,000 | 10 (100,000) | 2 | vertex type, `vid INTEGER`, `ARRAY_OF_FLOATS` |

Not in this study: the edge loads (`new_edges`), the vector index build, the 128-wide small l3d, the 500k e2 scale, the durability class sweep (the engine defaults are used, the relaxed class), the served arms, the dropped second-list lanes (l3s, l4, lifecycle). The lane's `expected_edge_count` is passed for the batch sizing but no edge is created.

## Variants and what each isolates

A cell is one fresh process of one (wheel, shape, variant). The wheel trees are the released pair of the result-transport study; the variant is the first column below.

| shape | wheel | variants | what the comparison isolates |
|---|---|---|---|
| `li` | native | `ic_par` (the lane's call), `ic_seq` (`insert_columns(parallel=False)`), `im_seq`, `im_par` (`insert_many` of the same rows, built by the loader, sequential and parallel) | #325: `ic_par` against `ic_seq` is the columnar entry against the row path with everything else equal; `im_par` against `ic_par` shows whether the call's own conversion costs more than the loader's |
| `li` | jvm | `ic_par`, `ic_seq`, `ic_num` (the 6 numeric columns only, parallel), `ic_str` (the 4 string columns only, parallel), `im_seq`, `im_par` | #324: the per-column conversion seconds of `ic_par` (the wheel's `_column_to_java` is timed per column), `ic_str` against `ic_num`, and `insert_many` on the same table (the issue's own control) |
| `part`, `g1`, `e2`, `l3d` | native | the lane variant (`im` or `cv`) | #318 on native: whether the validation function runs at all on this path (the cell counts its calls), and the columnar packing (`rows_to_columns`, `pack`) as Python-side preparation |
| `part`, `g1`, `e2`, `l3d` | jvm | the lane variant and the `noval` twin (`im_noval`, `cv_noval`) | #318 on the JVM: the same rows, the same call, with the per-row validation removed. `im_noval` replaces `json_bulk_dumps_tagged` in `core` by `json.dumps`. `cv_noval` rebuilds `GraphBatch._create_vertices_json_bulk` from its own source with the validation loop cut out (anchors asserted, the cell stops if the wheel differs) and `_json_bulk_ok` returning true. Both stay valid because the data are plain int, float and str values |

22 cells per repetition (8 native, 14 JVM), 66 processes in all. The native wheel has no per-row validation on `create_vertices` (rows are checked to be dicts only; `_create_vertices_json_bulk` has no caller, audit W4), so it has no `noval` twin; the standalone probe below still prices the loop on the same rows.

## Phases recorded per window (exclusive: the innermost open category owns the time)

| category | what is timed | how |
|---|---|---|
| `caller` | the lane's own row building and RID-map filling, kept inside the window because the lane's timer includes it (`part`, `g1`, `e2`, `l3d`; `im_*` of `li`) | context manager in `profile.py` |
| `prep` | Python-side preparation inside the wheel: native `columnar.rows_to_columns`, `columnar.pack`, `columnar.header_of`, `extras._enc`, `extras.encode_gb_args`; JVM `_column_to_java` (per column, listed by name), `split_float_vectors`, `declared_float_vectors` | wrapped at module level |
| `validate` | `json_bulk_dumps_tagged` (the validation loop and its `json.dumps`) and `bulk_row_ok` | wrapped at module level |
| `boundary` | foreign calls: native every `lib.call*` function (counted by entry name), JVM every method of `DocumentBatcher` and `VertexBatcher` (through a proxy of the class object, counted by method name). Includes the engine's own work done inside the call | wrapped |
| `commit` | `begin`, `commit`, `rollback` of the database class | wrapped |
| `rest` | everything else in the window: unwrapped Python and, on the JVM parallel paths, the wait for the writers (`waitCompletion`, which sits on a Java object and is not wrapped) | remainder |

Also per window: Python cyclic collections through `gc.callbacks` (count and seconds), RSS, and the cgroup files read inside the cell (`/sys/fs/cgroup/<own path>/memory.current` and `memory.stat` `anon`, `file`, `kernel`, `shmem`), at the start of the measured loads and after every window. Memory is reported as anon and file growth from before the first measured window to after the last, not as a process high-water mark. If the cell's cgroup holds other processes the figure includes them; the queue's memory scope (`JOB_MEM_GB`) is the cgroup of the job, so it holds this process and its children only (to be read from `RUN-INFO.txt`, which prints the script's own cgroup).

Standalone probe, once per cell after the loads and outside every window: the first chunk of scalar rows (up to 10,000) through `json.dumps` and through the wheel's own unpatched `json_bulk_dumps_tagged`, median of 15; the difference is the price of the validation loop on those rows. It corroborates the `noval` pair, and it is the only price of the loop on the native wheel.

Equality (outside every timer): every cell checks what it stored against the pure-function expectation: the row count, the sums of the numeric columns, the group counts of the string columns (`GROUP BY`), and three or six vector spot reads for `e2` and `l3d` (the vector read back within 1e-6). A mismatch makes the cell not ok (VOID). `score.py` also compares the stored digest between all cells of one shape and column set (both wheels, all variants): a difference makes the verdict INVALID.

## Pinned inputs

Read from the result-transport study, not modified by it. `run.sh` checks both tree hashes at every start and stops on a mismatch.

| input | pin |
|---|---|
| native wheel | `arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54` (bindings `2f28a328be`, engine `a3a5d12457`), tree `~/build-scratch/result-transport-ab-pair-release-26.11.1/x/native`, tree hash `501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9` |
| JVM wheel | `arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934` (same bindings commit, engine jars `a3a5d12457`), tree `.../x/jvm`, tree hash `1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74` |
| tools | Python 3.12 through `uv run --no-project --offline --python 3.12 --with numpy==2.5.4` (JVM cells add `--with JPype1==1.7.1`), one wheel tree first on `sys.path` (inserted by `profile.py`, which runs under `python -I`); no template data is used |
| heap | as the result-transport study: native `-Xmx` = 50 percent of MemTotal written out (Serial GC, no `-Xms`); JVM the wheel's default (`MaxRAMPercentage=50`, G1) |
| cores | 8-11 only, `taskset -c 8-11`, `nproc` asserted to be 4 by the script and the cell record (`cpus`) |

## Design

- One fresh process per cell, a fresh database in `~/build-scratch/bindings-ingest-profile-20261109/work/<label>/db` (removed afterwards). The schema and the warm-up load of the same shape into a twin type (`LineItemW`, `PartW`, `PersonW`, `ProductW`, `ArticleW`, same schema, same call, other row numbers) come first and are in no number; then `gc.collect()`, then the measured windows.
- 3 repetitions per cell, REP-MAJOR: the outer loop is the repetition, inside it the shape, then the wheel order (rotated by the repetition) and the variant order (rotated by the repetition), so no wheel and no variant has a fixed slot.
- Before every cell the script waits for quiet on cores 8-11 (busy share at most 0.05 over 3 s windows, up to 120 s). A cell that never got quiet leaves a nonempty `.foreign.txt` and is VOID. Each cell has a hard limit of 1800 s (`timeout`, the group is killed); a cell that hit it has no result file and is FAILED.
- VOID cells (rc not 0, `cpus` not 4, foreign load, an in-process check failed, wheel tree not the pinned one) are listed by `score.py` and left out of every median; a result file missing for a started cell is FAILED and fails the run.
- In-process checks: the backend is the wheel's own, the tree is the pinned one, each insert returns the row count it was given, each `create_vertices` returns that many RIDs, at least one foreign call was counted in a window (an instrumentation miss makes the cell not ok), the stored data equals the expectation.
- Perturbation, stated: the wrappers add a few hundred function calls per cell (per chunk, per column or per foreign call, never per row or per value), and the cgroup reads add two small file reads per window. No uninstrumented control cell exists; absolute seconds are not for quoting, and the shares are the product.
- Not controlled and said so: the JVM parallel paths hide the writers' drain inside `rest`; the engine's own work inside a synchronous foreign call is in `boundary` and cannot be split from the call without engine changes, so "engine side" is an upper bound for the engine and "Python in the wheel" (`prep` + `validate`) is a lower bound for the glue.

## Decision rule (written BEFORE any run, 2026-11-09 17:59 KST; `score.py` implements exactly this and prints the verdict)

Reference quantity per (wheel, shape, variant): W = the summed wall of the measured windows of the cell (calls, plus `open` and `close` windows of `g1` and `l3d`), median over the 3 repetitions. A share is a category's seconds over W. The spread of a variant is (max minus min over the repetitions) over the median of W. A difference between two variants counts only if it exceeds the spread of the reference variant.

| rule | holds when | meaning |
|---|---|---|
| R1 (#318), JVM | for a shape, the `noval` twin's W is at least 0.10 below the lane variant's W, and by more than the lane variant's spread | removing the per-row validation moves that shape: #318 is worth a timed A/B for the JVM wheel on that shape |
| R1 (#318), native | the lane variant's `validate` share is at least 0.10 (the native cells call the loop only on the JSON branch; the cell counts its calls) | the loop is on that native path and large; otherwise the native paths do not run it, and #318 can only concern the columnar packing |
| R2 (#325) | native `li`: W of `ic_seq` is at most 0.75 of W of `ic_par`, by more than the spread of `ic_par` | the columnar entry for parallel loads is worth a timed A/B (columnar parallel path, or the harness choice, owner decision) |
| R3 (#324) | JVM `li` `ic_par`: the four string columns' conversion seconds (`_column_to_java`) are at least 0.20 of W | the blob-plus-offsets bridge entry is worth a timed A/B; the `ic_str` over `ic_num` wall ratio (at least 1.5 is corroboration) is printed beside it, not an input |
| R4 | per lane cell: `prep` + `validate` at least 0.30 of W: PYTHON-GLUE-HEAVY; `boundary` + `commit` at least 0.70 of W: ENGINE-SIDE-DOMINANT; `caller` at least 0.30 of W: LANE-ROW-BUILDING-HEAVY (the bindings cannot reach it) | where a bindings change can reach a main share of a shape, and where it cannot |
| R5 | Python cyclic collection seconds at least 0.05 of W | Python GC matters for that load (noted, no fix named) |

Each of #318, #324, #325 is reported WORTH AN A/B, NOT WORTH AN A/B, or UNDECIDED (cells missing, or INVALID when the stored data differ between variants). R1 to R5 never turn into a speed claim: a report that quotes them says "profile, untimed" and gives the cell counts. A verdict of WORTH AN A/B only names a timed study; the interval rule and the repetition count of that study follow the timed-study standard (DECISIONS #240) and are written there, not here.

## How to run

Through the queue only (`MEASURE-QUEUE.txt`, lines `bindings-ingest-profile-test` and `bindings-ingest-profile`). `test.sh` first: `bash -n`, `compile(src, name, "exec")`, pyflakes, `profile.py --selfcheck` (generators, accounting, expectation comparison; no wheel), `score.py --selftest`, then `RP_SMOKE=1 run.sh` (the 22 cells at about 10,000 rows, 1 repetition, no void or failed cell, the noval variants built, the columnar entry seen on native `ic_seq`, the async writers seen on native `ic_par`, the batcher proxy seen on the JVM, the cgroup record present). The run line starts only after the test's `.done` marker exists. Output: `results/cells/` (one `.json`, `.stdout`, `.err`, `.wrap.txt`, `.foreign.txt`, `.waited.txt` per cell), `results/RUN-INFO.txt`, `results/score.txt` (the tables and the verdict). To re-score: `uv run --no-project python -I score.py --results results`.

Tables in `score.txt`: phases (seconds and shares per wheel, shape, variant), memory (cgroup anon and file growth, bytes per row, RSS), foreign calls by name, JVM per-column conversion seconds, the validation probe, then the verdict block.

## ESTIMATE (not measured; no cell has run)

About 30 minutes typical (0.4 to 0.8 h), cap about 3.5 h if the lane never gets quiet. Derivation: 66 processes. Per process about 10 s of fixed cost (uv start and numpy import 1 to 2 s, JVM or isolate start and database create 1 to 3 s, the schema and warm-up load, one 3 s quiet window, cleanup). Work per cell, from throughputs the lanes' own comments record on this laptop (not from any cell of this study): LineItem columnar about 245,000 rows per second on the JVM (`insert_columns` docstring, 2,000,000 rows in 8.2 s) and about 110,000 rows per second for `insert_many` (18.4 s), so 614,400 rows (warm-up plus 4 calls) take about 3 to 6 s on the JVM, and the native row path is assumed no better than `insert_many`, so up to about 10 s; `Part` 260,000 rows and the vertex shapes (about 22,000 to 32,000 vectors per second per the l3d comment, `e2` 50,000 vectors in about 2.8 s with arrays) 120,000 to 150,000 vertices each take about 5 to 15 s. So about 8 s of work per cell on average plus 10 s of fixed cost gives about 18 s, times 66 is about 20 minutes, plus the start-up hash checks of about 20 s, plus data generation in Python for the 4 string columns (about 1 to 2 s per `li` cell) gives about 30 minutes. The cap is 66 x (120 s wait + work), about 3.5 h, with the per-cell limit of 1800 s as the hang guard.

Memory (queue fields): the largest holders are the row-list variants of `li` (122,880 row dicts of 10 values, about 150 to 200 MB with the JSON text) and, on the JVM, the Java heap (default `MaxRAMPercentage=50` of what the job's cgroup shows) plus the page cache of the files written (reclaimable, but counted in the cgroup `file` share). Expected peak about 2 GiB; NEED_GB 4 and JOB_MEM_GB 6 (the hard cap), under the 8 GB heavy line. The native isolate gets the explicit 50 percent of host MemTotal as `-Xmx` like the result-transport study; a cap below its use would kill the cell rather than slow it, so if the first smoke shows a native peak above 3 GiB, lower the cap line before the run.

## State

Prepared 2026-11-09, not run. Static checks, `profile.py --selfcheck` and `score.py --selftest` only; the smoke is in `test.sh` and runs on the lane. Nothing built, nothing on the mini. Not verified without a run: that every wrapped name exists in the pinned trees (the cell records `patched` and `missing` lists), that `graph_batch` accepts `expected_edge_count` with no edge created, that `db.async_executor().get_parallel_level()` exists on both wheels (the lane calls it on both), and that the cgroup of the queue job exposes `memory.current` to the process (if not, the memory table prints n/a and nothing else changes).
