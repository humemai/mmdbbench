# paper-ingest-probes-20261104: float vectors in `create_vertices` and ragged lists in `insert_many` (UNTIMED)

REMOVE WHEN: the 26.11.1 wheel freeze (2026-11-10) has passed and both verdicts are recorded in `../bindings-discovery-20261103/PAPER-PATHS.md` and `../../BACKLOG-bindings.md`.

Status: written 2026-11-04, NOT RUN (static checks only: compile, pyflakes, `bash -n`, shellcheck). The first run on the laptop is the plumbing proof. Read the "First run" notes before believing a number. Nothing here is timed evidence: per-row walls are for orientation (MEASURE 0).

## Question

`../bindings-discovery-20261103/PAPER-PATHS.md` ranks two candidates that touch the paper's embedded arms and have no measurement:

1. Rank 1: the l3d and e2 lanes build vectors with `to_java_float_array` and load them through `GraphBatch.create_vertices`. On native the vectors reach the library as JSON text; on the JVM wheel a declared `ARRAY_OF_FLOATS` column is meant to cross as one float32 matrix. Which path does each wheel take at the lanes' exact call shape, how many bytes cross, and how much does it cost per vertex?
2. Rank 5: PR #554 makes `db.insert_many("Doc", rows with ragged int and float lists)` the l3_sparse ingest on both wheels. Which internal branch does each chunk take, and is there a cliff?

Also the l4_tsbs control (`l4_point` shape), see "l4_tsbs findings".

## What the probes print

`probe_vertices.py` (shapes `l3d_sift` dim 128 batch 10,000, `l3d_deep` dim 96 batch 10,000, `e2_64` dim 64 batch 5,000 in one call; variants `harness`, `ndarray`, `list`, reference `columns_2d`):

| line | content |
|---|---|
| `PATH vertices` (native) | `encoder=` one of `F-tagged float list as JSON text`, `plain JSON number list`, `binary side buffer`, plus `text_bytes_per_vertex`, `f_tags`, `b_tags`, and `enc_us_per_vertex` (Python JSON encoding) and `crossing_us_per_vertex` (the `arcadedb_n_gb` call: engine parse and insert) |
| `PATH vertices` (jvm) | `encoder=` one of `json-bulk + binary float32 matrix`, `json-bulk DECLINED -> _to_java_property_matrix`, `json-bulk, vectors as JSON text`; `split_taken`, `matrix_bytes`, `json_chars`, `property_matrix_calls` |
| `RESULT vertices` | `rows_build_us_per_vertex` (the lane builds its row dicts inside the ingest timer, including `to_java_float_array`), `load_us_per_vertex` (create_vertices plus graph_batch close), `total_us_per_vertex`, GC collections inside the load |
| `BYTES` | per shape and batch: JSON text size of ndarray rows and of list rows against the float32 matrix size, and Python-side encode time against `matrix.tobytes()` time (what a binary path would save on the Python half) |
| `CHECK vertices.<wheel>.<shape>.<variant>` | row count equals N and a sample (every 97th id plus the last) reads back bit-equal to the float32 source |

`probe_sparse.py` (shapes `sparse30` with the lane's LSM_SPARSE_VECTOR index, `sparse30_noidx`, `sparse_ragged`, `l4_point`):

| line | content |
|---|---|
| `PATH insert_many` | per path: chunks and rows. Native labels: `columnar (by address, no JSON text)`, `json_rows (arcadedb_n_insert_rows, one JSON text)`, `exec_many`, `per_row`; also `columns_declined_by_columnar` (which columns made the chunk leave the columnar branch). JVM labels: `bulk + float32 matrix [col]`, `bulk, JSON text only`, `runs`; `per_row_rows`, `split_none_calls` |
| `RESULT insert_many` | `us_per_row`, the generator's own cost per row (`generator_us_per_row`, paid inside the lane's `build_s` too) and the net |
| `CHECK sparse.<wheel>.<shape>` | count equals N, `insert_many` returned N, a sample of 200 rows read back equal (tokens exactly, weights as float32; for `l4_point` host, ts and the three doubles) |

Exit status: nonzero if any mandatory CHECK is missing or ok=0 (the `columns_2d` reference variant is not mandatory: a failure prints `NOTE`).

## What each outcome means

Read from the code (no run yet), so these are predictions to be confirmed:

| probe | expected PATH | meaning |
|---|---|---|
| vertices, native, `harness` and `ndarray` | `F-tagged float list as JSON text`, `b_tags=0`. `NativeGraphBatch._op` sends `_enc(args)` (`_native/extras.py:166-167`, `_enc` :37-40) with no binary mode, and `codec._default` writes a float32 ndarray as `{"\u0001": ["F", value.tolist()]}` (`_native/codec.py:106-108`, `_bin` unset). `arcadedb_n_gb` takes only handle, op and a JSON text (`_native/lib.py:244`); the library has no side-buffer entry for graph batches | Rank 1 is real: vectors cross as text on native. `text_over_matrix` of `BYTES` says by how much (about 5x for normal floats, less for integer-valued SIFT) |
| vertices, jvm, `harness` | `json-bulk DECLINED -> _to_java_property_matrix`. `to_java_float_array` gives a `JArray(JFloat)` on the JVM wheel (`vector.py:51-60`, the native branch at :51-54 returns a float32 ndarray instead); `is_vector_candidate` accepts only `list` or `ndarray` (`type_conversion.py:972-974`) and `json_bulk_scalar_ok` rejects it (`:672-697`), so `_create_vertices_json_bulk` returns None (`graph_batch.py:259-270`) and the chunk goes through `_to_java_property_matrix` | The lanes' own call shape does NOT use the binary matrix on the JVM wheel. The `harness` vs `ndarray` rows on the JVM show what passing float32 rows directly would save: a harness change, not a bindings change, and it would change what the JVM arm measures (disclose) |
| vertices, jvm, `ndarray` and `list` | `json-bulk + binary float32 matrix`, `split_taken` equals the number of 100,000-row chunks | The documented fast path works at the lane shape |
| sparse, native, `sparse30` and `sparse_ragged` | `json_rows` for every chunk, `columns_declined_by_columnar=tokens` (`_list_column` has a float-matrix branch only for a list of lists declared `ARRAY_OF_FLOATS`, `_native/columnar.py:206-212`; int lists decline, and one declined column sends the whole chunk to the JSON branch, `columnar.pack` :328-330) | Native sparse ingest is JSON text for ids, tokens and weights. Compare `us_per_row` of `sparse30` with `sparse30_noidx` to see how much is the engine's index |
| sparse, jvm, `sparse30` | `bulk + float32 matrix [weights]` | weights cross as a matrix, tokens as JSON |
| sparse, jvm, `sparse_ragged` | `bulk, JSON text only`, `split_none_calls` equals chunks | ragged weights fall back to JSON text; the synthetic corpus is not ragged, so the paper's synthetic sparse numbers are on the matrix branch and a bigann-source cell would be on the text branch |
| `l4_point`, native | `columnar` | the document arm of l4 never builds JSON text on native |
| `l4_point`, jvm | `bulk, JSON text only` | no vectors, no datetimes: nothing to split |

## Decisions this feeds

1. Binary vector path for `create_vertices` before the 2026-11-10 wheel freeze (implement or not). Implement only if (a) native `PATH` shows text, (b) `BYTES` `text_over_matrix` is at least 3x, and (c) the native `ndarray` variant's `load_us_per_vertex` is at least 1.3x the `columns_2d` reference's on `l3d_deep` or `e2_64` (the engine inserts the same vertices from the same matrix by the existing binary entry `arcadedb_n_insert_colp`). If (c) is below 1.3x the text is not where the time goes and the answer is no. A real implementation needs a new library entry that takes a float32 side buffer (`NativeExtras.java`, an image rebuild, NEED_GB 13 per PAPER-PATHS); there is no Python-only route inside `create_vertices`. A harness-side alternative for the native arm is `insert_columns` with the 2-D matrix (a different API than `graph_batch`, which the lane picked on #8287 advice), so it is a protocol decision, not a bindings fix.
2. JVM harness shape: if the JVM `harness` variant is on the property-matrix path and `ndarray` is materially faster, record it in PAPER-PATHS rank 1 as a harness-side finding (pass `vecs[j]` rows on the JVM arm) and decide with the protocol owner; it does not need a wheel change.
3. Profile sparse further or not: profile further only if a `sparse30` or `sparse_ragged` `net_us_per_row` is far from `l4_point` and `sparse30_noidx` on the same wheel in a way the engine's index cannot explain (a cliff: for example native `json_rows` at more than 2x the JVM matrix branch with the index off). Otherwise PR #554 needs no bindings work.

## First run: what to distrust

- Wrapping adds Python call overhead (about a microsecond per wrapped call, a handful of calls per chunk), and the native encoder wrapper counts tags with `str.count` over the text: a few percent of wall. Per-row walls are for orientation, not for ratios between wheels (the wheels carry different engines: native 26.10.2, JVM 26.11.1-SNAPSHOT, see the discovery PINS).
- A reference variant (`columns_2d`) that fails prints `NOTE` and does not fail the run.
- If a wrapped name does not exist (a renamed internal), the probe dies at start with an AttributeError: that means main moved, not that the probe is wrong. Check "Encoder files" below first.

## Encoder files against origin/main

Checked 2026-11-04: `_native/extras.py`, `_native/codec.py`, `_native/database.py`, `_native/columnar.py`, `_native/bulk.py`, `_params.py` in both CI wheels are byte-identical to `~/repos/humemai/arcadedb-python` origin/main 7e64c5e; `type_conversion.py`, `graph_batch.py`, `core.py` and `vector.py` differ in the native wheel only by the build's `jpype` stub import (`from arcadedb import _jpype_stub as jpype`), and in the JVM wheel they are identical. `git diff --stat 413f54ffe1 origin/main -- src/arcadedb` is empty: main has not moved in the source tree since the wheels were built (only release-day files outside `src/arcadedb`). Re-check before running with newer wheels.

## l4_tsbs findings

(`benchmarks/experiments/l4_tsbs.py` at main 4cdf7815dd; #554 changes only the import in `ArcadeTS.connect`.)

- `ArcadeTS` (`arcadedb_ts_doc`, :272-320): `insert_many("Point", ({"host","ts","uu","us","ui"} ...), commit_every=10_000)` inside the timed ingest (`t0` .. `dt`, :1962-1965). Rows carry NO datetimes: `host` is a str, `ts` an int of epoch seconds (`int(ts) // 1_000_000_000`, `parse_lp` :186-222), `uu`, `us`, `ui` are Python floats (whole numbers read as `float(s.rstrip("i"))`). So TA-9 and TA-12 (datetime, Decimal on the bulk path) are not on this paper path; neither are ragged lists. It uses no async executor.
- `ArcadeNativeTS` (`arcadedb_ts_native`, :530-700): `ex = db.async_executor()` at :606 and `ex.append_samples("Point", ts_col, host_col, uu_col, us_col, ui_col, primitive=True)` per 100,000-point chunk, then `ex.wait_completion()`, all inside the same timed ingest. So the async executor IS on a timed paper path, through `append_samples`, not through callbacks (TA-4 / J-16, the async callback proxy, stays irrelevant: no callback is registered). On the native wheel `NativeAsyncExecutor.append_samples` (`_native/extras.py:597-622`) runs `.tolist()` on each column (the harness already converted them to numpy: `TS_NUMPY` default 1, so the data is converted list, array, list) and sends all columns as ONE JSON text per chunk (`_op("append_samples", ts=..., cols=[...])`); on the JVM wheel `primitive=True` goes through `TimeSeriesBatcher` with primitive arrays (`async_executor.py:_append_samples_primitive`). That is a third JSON-text candidate on native (5 columns x 100,000 points per chunk, hosts as strings) with the same shape as rank 1, and it is NOT probed here (no probe exists, and the TIMESERIES type needs its own schema). If rank 1 is confirmed, `append_samples` deserves the same probe.
- The `l4_point` shape of `probe_sparse.py` is the control for the document arm only (it prints PATH lines, which branch each chunk takes, and a CHECK).

## Run

Only through the queue (CORES.md, `quiet_build`). `run.sh` takes the two wheel paths, runs the four processes (`probe_vertices.py` then `probe_sparse.py` on native, then on JVM), each as `taskset -c 8-15 nice uv run --no-project --with <wheel> --with numpy==2.5.4 python -I probe_x.py` with the heap fixed at 2g on both wheels (`ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx2g`, `ARCADEDB_JVM_ARGS=-Xmx2g`) and a disk `TMPDIR` under `~/build-scratch/tmp/paper-ingest-probes` that it removes at the end. Logs and `SUMMARY.txt` (every ENV, PATH, RESULT, BYTES, CHECK, NOTE and DONE line, in order) go to `out-<UTC date>/`.

Wheels: the CI wheels already on disk for main 413f54ffe1, `~/build-scratch/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` and `.../jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`. They are the same wheels the discovery pass used, so the new PATH lines are comparable with D-2 and D-3. The encoder files are identical to origin/main (above).

Sizes: vertices 30,000 per l3d shape and 20,000 for e2 (three 10,000-row batches and four 5,000-row chunks), sparse 100,000 rows per shape (the lane's `tiny` scale). Estimated wall: a few minutes per process (a guess; the first run measures it). `PROC_TIMEOUT` is 900 s per process.

MEASURE-QUEUE line (text only, not queued; fields: name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command). MEASURE 0: it reports no timing that anyone may quote. NEED_GB 4 and JOB_MEM_GB 4: basis is one process at a time, a 2 GB heap (`-Xmx2g`) plus about 0.5 GB of runtime and native-library overhead, and under 0.5 GB of Python and numpy (the largest object is the `list` variant of 30,000 x 128 floats, about 120 MB); no containers, no server.

```
paper-ingest-probes | 0 | 4 | 4 | 8-15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/paper-ingest-probes-20261104 && UVOFF= bash run.sh $BUILD_SCRATCH/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl $BUILD_SCRATCH/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl > run.log 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/paper-ingest-probes-20261104
```

Priority: P4 (bindings evidence) in the global order, but its answer gates a change that must land before the 2026-11-10 freeze: place it ahead of other P4 lines, and review the pending items in the same step (CORES.md "Queue review at every addition").
