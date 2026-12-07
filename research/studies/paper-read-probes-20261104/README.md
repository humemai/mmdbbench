# paper-read-probes-20261104: `to_json_list` double walk (rank 2) and `append_samples` text path (rank 6) (UNTIMED)

REMOVE WHEN: the 26.11.1 wheel freeze (2026-11-10) has passed and both verdicts are recorded in `../bindings-discovery-20261103/PAPER-PATHS.md` and `../../BACKLOG-bindings.md` ("Paper-path ranking"). Needs `../paper-ingest-probes-20261104/_common.py` (loaded by path): delete this folder first.

Status: written 2026-11-04, NOT RUN (static checks only: compile, pyflakes, `bash -n`, shellcheck). The first run on the laptop is the plumbing proof: read "First run" before believing a number. Nothing here is timed evidence (MEASURE 0): per-call and per-point walls are for orientation, and the two wheels carry different engines (native 26.10.2, JVM 26.11.1-SNAPSHOT, see the discovery PINS), so compare shares within a wheel, not engine time across wheels.

## Question

Two candidates of the paper-path ranking still have no measurement:

1. Rank 2: native `NativeResultSet.to_json_list` drains decoded dicts and then walks every row a second time with `codec.json_native` (`_native/database.py:293-296`: `[json_native(row) for row in self._drain_dicts()]`). `codec.loads` already skips the per-object hook when the reply text has no tag (`_native/codec.py:364`), so for an untagged reply the walk looks like pure overhead. (a) What share of a paper read is that walk, on the result shapes the paper's timed paths read with `.to_json_list()`? (b) Can `to_json_list` today return a value `json.dumps` refuses (binary replies carry `["B", offset, count]` tags that decode to arrays)?
2. Rank 6: l4_tsbs `ArcadeNativeTS` calls `ex.append_samples("Point", ts, host, uu, us, ui, primitive=True)` with numpy columns per 100,000-point chunk; the native wheel `.tolist()`s every column and sends one JSON text per chunk (`_native/extras.py:597-622`, `NativeAsyncExecutor.append_samples`). Where does a chunk's wall go (tolist, JSON encode, crossing, engine), how many text bytes per point, and what does the JVM wheel (primitive arrays through `TimeSeriesBatcher`) spend on the same chunk?

## What the probes print

`probe_json_list.py` (native only; one fixture of 10,000 `Person` vertices (id int, name str, age int, city str), 1,000 `Doc(id, score)`, and the paper's result shapes):

| shape | rows x columns | where the paper reads it |
|---|---|---|
| `point` | 1 x 2 (str, int) | l2 point read (`graph_common.OLTP_READS["point"]`, `l2_graph.py:401-404` `run_cypher`) |
| `agg1` | 1 x 2 (int, float) | hop1 and OLAP aggregates |
| `agg_n` | 1 x 1 (int) | hop2, hop3f, LSQB counts |
| `top10_2col`, `top10_3col` | 10 x 2 (int, int), 10 x 3 (str, float, int) | top_degree, friend_age_by_city |
| `hist100` | 100 x 2 (int, int) | degree_dist |
| `scan4_r1` .. `r10000` | 1, 10, 100, 1000, 10000 x 4 (int, str, int, str) | person_scan (untimed in the lane; sets width and row-count dependence) |
| `sparse10` | 10 x 2 (int, float) | l3_sparse search (`l3_sparse.py:98`, `:258-261`, K = 10 in `sparse_common.py:15`) |

The fixture reproduces result shapes, not the lane's traversals: the engine time of a real 2-hop or 3-hop query is larger than the engine time of the stand-in, so the shares are an upper bound for those reads. `point` is an index lookup like the lane's and is the honest lower bound of engine time.

| line | content |
|---|---|
| `PATH json_list_library` | `lib.NEXT_BIN`, binary-reply flag, `_FIRST_BATCH` (256) and `_NEXT_BATCH` (2048): a result up to 256 rows is one reply, larger ones continue through `arcadedb_n_next_bin` |
| `RESULT json_list` | per shape: rows, columns, `reply_bytes_per_row`, `tagged_replies=k/n` (replies with the escaped tag, from a wrapped `loads`, separate untimed pass), medians over rotated repetitions: `stmt_us` (the `db.query` call), `to_list_us`, `to_json_list_us`, `identity_us` (`to_json_list` with `database.json_native` replaced by identity: the comprehension and one call per row remain, so it is a lower bound of the walk), `drain_us` and `walk_us` (one more run split into `_drain_dicts()` and the `json_native` pass), `walk_ns_per_row`, `walk_share_of_to_json_list_pct`, `walk_share_of_statement_pct` (walk over statement + drain + walk), `json_over_list_pct_of_statement`, `identity_saves_pct_of_statement` |
| `PROFILE` / `PROFILE_TOP` | cProfile of `query(...).to_json_list()` on `point`, `top10_3col`, `scan4_r1000`: share of `json_native` (own time and cumulative) and the top 8 functions by own time. cProfile inflates Python-level calls against C calls: an upper bound |
| `PATH json_list_vectors` | a 1,000-row `Vec(id, emb4, emb96)` table read with `SELECT id, emb4, emb96 ... ORDER BY id`, binary replies on and off: tagged replies, replies with a float tail, `["B",` count, the Python type from `to_list` and from `to_json_list` |
| `PATH json_list_mixed` | one row with DATE, DATETIME, DECIMAL, FLOAT, STRING: tagged replies and the values `to_json_list` returns (DATE and DATETIME as epoch millis, DECIMAL as float) |
| `FINDING` | informational, never a CHECK: `json_native` unit cases with a RID (value, list, map key) and engine replies carrying links (LINK property, `out()`, edge ends): how many RID objects `to_json_list` returned and whether `json.dumps` refused them |
| `CHECK json_list.<shape>` | row count equals the expectation, `json.dumps` of the `to_json_list` rows works, and for an untagged shape `to_list`, `to_json_list`, the identity-patched and the split output are equal (as sorted canonical JSON) |
| `CHECK json_list.vec.bin_on` / `bin_off` | `json.dumps(rows)` of the vector columns works, every vector is a `list` of `float`, values equal the float32 source, and (bin_on) the float-tail path was exercised (bin_off: it was not) |
| `CHECK json_list.mixed` | `json.dumps` works, DATE and DATETIME are `int`, DECIMAL is `float`, the reply was tagged |

`probe_timeseries.py` (both wheels; shape from `l4_tsbs.py` main 4cdf7815dd: 100 hosts, instants 10 s apart from 2026-01-01Z, integer-valued float readings 0 to 100, 100,000-point chunks, `TS_NUMPY=1`, `TS_PRIMITIVE=1`, the lane's `CREATE TIMESERIES TYPE Point ...`; 1,000,000 points = 10 chunks by default, the lane's `ts100` is 2,592,000):

| line | content |
|---|---|
| `PATH ts` (native) | appends, `_enc` calls, crossings (one each per chunk expected), `text_bytes_per_point`, the binary equivalent (8 + 3 x 8 + host name bytes), `text_over_binary` |
| `PATH ts` (jvm) | `primitive_calls` (proves `TimeSeriesBatcher` was the route) |
| `CHUNK` | per chunk and load: `lane_prep_ms` (the harness's own column building, not bindings), `append_total_ms`, native `glue_ms` (append total minus encode minus crossing: the `.tolist()`s and the `int()` loop), `enc_ms` (`extras._enc`: `_prep` walk + `json.dumps`), `crossing_ms` (`extras._call`: Java parses the text and queues; blocks when the writers lag), `wait_ms` (pass B: `wait_completion` after every chunk = the engine wall the async executor hides in pass A) |
| `RESULT ts` | per load: wall, per-point microseconds of each part (medians over chunks), shares of wall (native: `glue_plus_enc_share_of_wall_pct`, `crossing_share_of_wall_pct`, `prep_share_of_wall_pct`, `final_wait_share_of_wall_pct`; JVM: `append_share_of_wall_pct`), pass B: `us_per_point_engine_wait` and `wait_share_of_wall_pct`, GC collections |
| `MICRO` | best-of-3 pieces on the first chunk's columns: native `tolist_4_numpy_cols`, `stamps_int_loop`, `host_list_copy`, `enc`, `json_dumps_only`, `prep_walk` (= enc minus dumps) us per point; JVM `JLong` array, three `JDouble` arrays, `JString` array |
| `CHECK ts.<wheel>.<variant>.<pass>` | `SELECT count(*), sum(uu), sum(us), sum(ui)` equal to the source (integer-valued: exact) and three windows of 10 instants x 100 hosts read back and compared as multisets of (ts ms, host, uu, us, ui) with the source; the detail ends with `src_sha=` of the expected samples. `run.sh` also fails when the two wheels print different `src_sha`: both read back the same stored samples |

Loads per wheel: `lane` pass A (numpy columns, one wait at the end, as the lane), `lists` pass A (Python list columns: the cost of numpy -> list), `lane` pass B (wait after every chunk).

Exit status of each probe: nonzero if a mandatory CHECK is missing or ok=0. `run.sh` adds: all three processes exit 0, a DONE line with `failed=0 missing=0`, 15 CHECK ok=1 lines for `probe_json_list` and 3 for each `probe_timeseries`, equal `src_sha`.

## What each outcome means

Predictions from reading the code (see "Reading notes"); the run confirms or breaks them.

### Rank 2

| observation | meaning |
|---|---|
| `tagged_replies=0/n` on the paper shapes, outputs equal | the walk changes nothing for these reads: the paper's untagged replies pay it for nothing |
| `walk_ns_per_row` about 0.3 to 1 us on 1 to 4 plain columns, `walk_share_of_statement_pct` under 1 on `point` and under 3 on the 10-row shapes | rank 2 stays a small effect (as the ranking said: "bounded at a few percent"); the paper's Cypher reads are engine-bound |
| `identity_saves_pct_of_statement` about equal to `walk_share_of_statement_pct` | the identity patch is a fair stand-in for "skip the walk" (the leftover is one call per row) |
| `scan4_r10000` walk of several ms | a large untimed read pays the walk in proportion to rows: relevant to users, not to the paper's timed reads |
| `tagged_replies>0` on `mixed` and `vec.bin_on` | the tag decoding is where non-JSON values could enter: see the next row |
| `CHECK json_list.vec.bin_on ok=1` | a vector column cannot make `to_json_list` return a numpy array: the `"B"` branch of `loads` returns `floats[a:b].tolist()` (`_native/codec.py:378-380`), a list of Python floats; the `"BL"` and `"F"` tags are written by Python for parameters only and are not in `_SIMPLE`, so a reply that carried one would stay a plain dict (still JSON-safe) |
| `FINDING ... rid_objects_in_to_json_list>0 json_dumps=TypeError` | `to_json_list` today returns a `RID` object for a link value and `json.dumps` refuses it: a bug in the method whose name promises JSON-native rows, independent of speed (`json_native` has no RID branch, `_native/codec.py:398-415`). Also a map with a non-string key keeps its key (`_restore_map`, :327) |

### Rank 6

| observation | meaning |
|---|---|
| `text_bytes_per_point` about 40 to 50 (ts as 13 digits, three integer-valued doubles printed as `37.0`, the host as `"host_42"`, plus separators) against about 40 binary-equivalent bytes | the text is not much bigger than the binary form for this corpus (unlike rank 1's normal-float vectors), so a side buffer would save formatting and parsing time, not bytes |
| `glue_plus_enc_share_of_wall_pct` high (above 20) and `MICRO` `stamps_int_loop` + `prep_walk` + `host_list_copy` a large part of it | Python-only savings exist inside `append_samples` (skip the redundant `int()` loop over values `tolist()` already made ints, skip the `_prep` walk for columns that are already plain, no `list(host)` copy) |
| `json_dumps_only` + `tolist` dominate `MICRO` | the cost is in the text itself; only a binary entry in the library (a Java entry taking a side buffer, an image rebuild, NEED_GB 13 per PAPER-PATHS) removes it |
| `crossing_share_of_wall_pct` large, pass B `engine_wait` per point small | the call into Java (parse of the text and queueing) is what the lane waits for: the engine's JSON parse is part of the native text cost |
| pass B `wait_share_of_wall_pct` large | the chunk is engine-bound (write path, compaction), the glue share is small whatever its size; rank 6 does not move the paper number |
| native `us_per_point_append` (+ prep) several times the JVM `us_per_point_append` | the paper's native TS ingest column carries glue the JVM column does not; record it in PAPER-PATHS rank 6 |
| `lists` faster than `lane` by the numpy -> list conversion | the harness's `TS_NUMPY=1` default is a conversion list -> array -> list on the native arm (harness-side observation, the arm's declared `ts_numpy` stays as stamped) |

## Decisions this feeds

The choice is between a PR before the 2026-11-10 wheel freeze, 26.11.1.post1, and nothing. Rules (set before the run):

1. Rank 2, speed. PR before the freeze (Python only, about ten lines in `_native/database.py` plus a test: remember per result whether any reply carried the tag and call `json_native` only then; no Java, no image rebuild) only if `identity_saves_pct_of_statement` is at least 3 on `point` or on `top10_2col` / `top10_3col` AND every shape CHECK is ok=1. Between 1 and 3: post1. Under 1: post1 at low priority or drop; the paper numbers do not move.
2. Rank 2, correctness (b). If a `FINDING` shows a `RID` object (or any other non-JSON value) in `to_json_list` output: file the bug in ArcadeData/arcadedb-python with the repro (the probe lines), fix for post1 unless the rank 2 PR is going before the freeze anyway, in which case it rides with it (a tagged reply keeps the walk, so adding a RID branch costs nothing for untagged ones). Before the fix, read what the JVM wheel's `to_json_list` returns for a link (the JSON text of the engine): the two wheels must agree, and that is an API decision. If `vec.bin_on` is ok=1 and no FINDING shows a refusal, state in the ranking that `to_json_list` cannot return a non-JSON value for the reply tags that exist.
3. Rank 6. PR before the freeze (Python only, in `_native/extras.py` `append_samples`) only if native `glue_plus_enc_share_of_wall_pct` is at least 15 AND `MICRO` shows `stamps_int_loop` + `prep_walk` + `host_list_copy` at least a quarter of (glue + enc): those are the removable parts. A binary entry in the library (Java side, image rebuild) goes to post1 at the earliest, and only if `json_dumps_only` + `tolist` are at least 30% of the chunk wall and pass B shows the engine is not the bound (`wait_share_of_wall_pct` under 40). If native `us_per_point_append` is within 1.5x of the JVM's: nothing, and PAPER-PATHS rank 6 records "glue is not a native/JVM gap".
4. Any outcome: write the numbers into `../bindings-discovery-20261103/PAPER-PATHS.md` (ranks 2 and 6) and the table in `../../BACKLOG-bindings.md` in the same checkpoint, generated from `out-<date>/SUMMARY.txt`, not typed.

## Reading notes (from the code, 2026-11-04, no run)

- `to_json_list` (`_native/database.py:293-296`) ignores `batch_size` beyond validating it and never looks at whether a reply was tagged; `iter_json_batches` (:298-303) is `to_json_list()` sliced. `_drain_dicts` (:274-284) concatenates the rows of every batch (first reply 256 rows, then 2048 per `arcadedb_n_next_bin`).
- Binary replies: `_exec` sets flag 4 when `_BINARY_REPLY` (`database.py:529-530`) and `_fill` calls `lib.call_bin("arcadedb_n_next_bin", ...)` when `lib.NEXT_BIN` (:220-223). The Java side writes a `float[]` of 8 or more entries as `{"\u0001": ["B", offset, count]}` into a float32 tail when a sink is installed, a shorter one as a JSON number list (`NativeCodec.java`, `value instanceof float[] a && a.length >= 8 && SINK.get() != null`). Python decodes a `"B"` tag with 3 elements to `floats[a:a+n].tolist()` (`codec.py:369-381`): a `list` of `float`. So the binary tail cannot put a numpy array into a row.
- Tags a reply can carry (`NativeCodec.java` header): `n` Decimal, `i` BigInteger, `D` date, `T` and `Z` datetime, `s` set, `f` non-finite float, `m` map with non-string keys, `R` RID, `B` float tail. `json_native` (`codec.py:398-415`) converts datetime, date, Decimal, set and recurses over lists and dict values; it does NOT convert `RID` (so a LINK value or a vertex list from `out()` stays a `RID` object, which `json.dumps` refuses) and does not walk dict KEYS (a map restored from the `m` tag with a RID, datetime or Decimal key survives as a non-JSON key). `i` becomes `int` and `f` becomes `float` (`nan`/`inf`, which `json.dumps` writes by default), both JSON-safe. So the answer to (b) from code is: not through the binary path, yes through the `R` tag and the `m` tag. The probe's `FINDING` lines test it; the CHECK on vectors proves the part that is NOT broken.
- Paper shapes: l2 reads return 1 to 100 rows of 1 to 3 plain columns (`graph_common.py:160-181` OLTP_READS, `:275-300` OLAP_QUERIES, `l2_graph.py:162-165` person_scan); the l3_sparse search returns K = 10 rows (`SELECT id, score ...`, `l3_sparse.py:98`); l4 reads `schema:types` with `to_json_list` (`l4_tsbs.py:586`, a nested type report for the row's compaction readback; not traced whether it sits inside a timer). All of these are untagged replies unless a value is a datetime, Decimal, link, set, non-finite float, or float array of 8 or more entries. The paper's timed reads therefore take the plain `json.loads` branch and then the walk.
- `append_samples` native (`extras.py:597-622`): `plain(values)` returns `values.tolist()` for anything with a `tolist` (numpy bool arrays become int64 first), `stamps = [int(t) for t in plain(timestamps)]` is a Python loop over 100,000 items that were already ints, and `primitive=True` only adds the length check (`"the rows cross as one JSON text either way"`). One `_op` per chunk: `_enc(args)` (`json.dumps(_prep(value), default=_default)`; `_prep` makes one `set(map(type, value))` pass over each long list, `codec.py:131-157`) into `arcadedb_n_async` through `extras._call`. The async queue is executed by the engine's writers after the call returns, so the engine wall appears in the crossing (back-pressure) or in `wait_completion`. The JVM `_append_samples_primitive` (`async_executor.py:525-623`) builds one `JArray` per numeric column from a contiguous numpy array, a `JArray(JString)` from `list(values)` for the host column (a per-string JNI conversion), and calls `TimeSeriesBatcher.setDoubleColumn` / `setLongColumn` / `setStringColumn`.
- The harness already converts the data list -> numpy -> (native) list per chunk: `ts_col = [p[1] * 1000 ...]` etc. (`l4_tsbs.py:607-621`), counted here as `lane_prep`.

## First run: what to distrust

- Written without running. If an assertion on a wrapped name fails (`extras._enc`, `extras._call`, `NativeAsyncExecutor`, `AsyncExecutor._append_samples_primitive`, `database.loads`, `database.json_native`, `database._BINARY_REPLY`), the library moved, not the probe: check "Encoder files" first.
- The SQL and Cypher statements of the fixture (`CREATE TIMESERIES TYPE`, `INSERT INTO Lnk SET ref = #..`, `SELECT out() ...`, `ts BETWEEN`, `sum(uu)` on a time-series type) were written from the lane and the docs, not tried. A failing statement prints a CHECK ok=0 or a `NOTE` with the exception: fix the statement, not the finding.
- `ts` read-back conversion (`to_ms`): a `datetime` is read as UTC wall clock, an `int` as epoch ms. If the JVM returns another type the check fails with `error ... cannot read ts of type X`.
- The wrapped native `_enc` and `_call` add about a microsecond per chunk (negligible); the wrapped `loads` of the census is separate from the timed loops; `identity_us` still pays a Python call per row; cProfile shares are upper bounds.
- Per-call walls at 1 to 10 rows are microseconds: look at `reps` and the spread between the variants before reading a 1 to 2% difference (medians of rotated repetitions, one process, no `ab.py`; this is orientation, not the claim of a speedup). A PR that cites a gain reruns the shape through `ab.py --noise` (memory: laptop-timing-via-ab-py).
- The native timeseries probe holds the 1,000,000-point `pts` list (about 100 MB) beside a 2 GB engine heap. `PROBE_TS_POINTS` below 200,000 breaks the three read-back windows.

## Encoder files against origin/main

Checked 2026-11-04 (after `git fetch`): `git -C ~/repos/humemai/arcadedb-python diff --stat 413f54ffe1 origin/main -- src/arcadedb` is empty (origin/main is 1b315c1, docs and release files only), and `_native/codec.py`, `_native/database.py`, `_native/extras.py` of the native CI wheel are byte-identical to origin/main (sha256 prefixes d2b614018006, 17def316f214, 16d56ea20227), `async_executor.py` of the JVM wheel equals origin/main (57da1e218ae4). Re-check before running with newer wheels.

## Run

Only through the queue (CORES.md, `quiet_build`). `run.sh NATIVE_WHEEL JVM_WHEEL` runs three processes: `probe_json_list.py` on native, `probe_timeseries.py` on native, `probe_timeseries.py` on the JVM wheel, each as `taskset -c 8-15 nice uv run --no-project --with <wheel> --with numpy==2.5.4 python -I probe_x.py`, heap 2g (`ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx2g`, `ARCADEDB_JVM_ARGS=-Xmx2g`), a disk `TMPDIR` under `~/build-scratch/tmp/paper-read-probes` removed at the end. Logs, `WHEELS.sha256` and `SUMMARY.txt` (every ENV, PATH, RESULT, CHUNK, MICRO, PROFILE, FINDING, NOTE, CHECK and DONE line, in order) go to `out-<UTC date>/`. `SMOKE=1` runs tiny sizes (plumbing only, into `out-smoke`).

Wheels: the CI wheels on disk for main 413f54ffe1, `~/build-scratch/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` and `.../jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` (main has not changed `src/arcadedb` since, above).

Estimated wall: `probe_json_list` a few minutes (about 3,000 statements of 0.1 to 20 ms per shape x 4 variants, plus a 10,000-vertex fixture), each `probe_timeseries` about a minute or two (three loads of 1,000,000 points plus 10,000-row read-backs), a guess; the first run measures it. `PROC_TIMEOUT` is 900 s per process.

MEASURE-QUEUE line (text only, not queued; fields: name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command | pins). MEASURE 0: it reports no timing that anyone may quote. NEED_GB 4 and JOB_MEM_GB 4: basis is one process at a time, a 2 GB engine heap (`-Xmx2g`) plus about 0.5 GB of runtime and native-library overhead (JIT, metaspace, the isolate), and under 0.6 GB of Python and numpy (the largest objects: the 1,000,000-point `pts` list of 5-tuples about 100 MB, its temporary list-of-lists about 100 MB while it is built, five 100,000-element columns and their JSON text under 30 MB); no containers, no server, no process in parallel. Same estimate as `paper-ingest-probes`.

```
paper-read-probes | 0 | 4 | 4 | 8-15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/paper-read-probes-20261104 && UVOFF= bash run.sh $BUILD_SCRATCH/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl $BUILD_SCRATCH/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl > run.log 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/paper-read-probes-20261104
```

Priority: P4 (bindings evidence), same band as `paper-ingest-probes`: its answers gate changes that must land before the 2026-11-10 freeze, so place it right after that line, and review the pending items in the same step (CORES.md "Queue review at every addition"). `UVOFF=` is for the first run on a machine with an empty uv cache; `numpy==2.5.4` and the wheels' dependencies are cached after `paper-ingest-probes` ran.
