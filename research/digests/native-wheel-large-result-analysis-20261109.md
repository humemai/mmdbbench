# Why the native wheel is slower than the JVM wheel on large query results (read-only analysis, 2026-11-09)

Scope: code reading only. No benchmark, no build, nothing on mini. Every statement is marked READ (seen in code or in a study file, with file:line) or HYPOTHESIS (inference, needs the experiment named). No new timing claim: the only numbers quoted are the study's own, copied with their source.

Paths: BP = `$REPOS/humemai/arcadedb-python` (ArcadeData/arcadedb-python clone). Study = `.notes/bench/repros/result-transport-ab-laptop-20261026/`. All BP line numbers are from the working tree; `git diff 2f28a328be..HEAD -- src native scripts` shows only docs and CI commits, so they hold for the measured source.

## 0. Which code was measured, and the release question

- READ: the study was re-pinned on 2026-11-06 to the release pair (bindings 2f28a328be, engine a3a5d12457): `Study/PINS` last lines, `Study/env.sh` header, `Study/ab2/ab-score.md:1`. The earlier dev pair named in the request (e60a748617) is no longer the measured one.
- READ: git tag `26.11.1` in BP is `2f28a328be` (`git rev-parse 26.11.1`), and `git diff --stat 2f28a328be 26.11.1 -- src native scripts setup.py pyproject.toml` is empty. So the released 26.11.1 read path IS the measured read path; there is no diff to check.
- READ: read-path commits between e60a748617 and 2f28a328be (all already in the measured wheels): #152 (skip the decode hook for untagged replies), #147 (shorter point-read path), #223 (to_json_list skips the walk for untagged results), #242 (iter_json_batches reads one batch at a time), #195 (nested row as a map), #160 (-O3 image). None adds a columnar native read.
- READ: ratios in `ab-score.md` are native / JVM (< 1 = native faster). The request's JVM / native figures are their inverses (0.298 = 1/3.356).

## 1. Data path of `to_arrow` for 1M rows, step by step

### 1a. Native wheel (`arcadedb`)

`NativeResultSet.to_arrow` is `database.py:427-436`: `to_arrow(self._drain_dicts(), columns)` from `_native/columns.py`. Nothing columnar crosses the library boundary.

| # | step | where | cost class |
|---|---|---|---|
| 1 | `db.query` runs the statement in the image; first 256 rows are encoded eagerly as JSON text (`_FIRST_BATCH = 256`, `database.py:40`; passed at `database.py:636-662`; the lazy `Prefetched` path is for commands only, `flags & 1`, `database.py:622-638`, `Prefetched.java:1-57`) | Java | per-row, per-value text encode |
| 2 | `_fill` calls `arcadedb_n_next_bin` for 2048 rows at a time (`_NEXT_BATCH = 2048`, `database.py:42`; `database.py:262-269`), about 489 crossings for 1M rows | ctypes | per-batch crossing |
| 3 | Java `batchOf` -> `NativeCodec.appendBatch` (`NativeCodec.java:54-94`): per row `row.getPropertyNames()`, per value `row.getProperty(name)`, `quote(sb, name)` for the column name again for every row (`NativeCodec.java:96-106`), boxed value via `append` (`NativeCodec.java:136-`), a per-row `meta` entry (`:108-120`); the 2048-row text is built in one `StringBuilder` (cap `MAX_BATCH_CHARS` 4M chars, `:45`) | Java, AOT, Serial GC | per-value encode plus per-row allocation |
| 4 | reply copies: `StringBuilder.toString`, `getBytes(UTF_8)`, `UnmanagedMemory.malloc` plus bulk put (`ArcadeNative.java:739-745`), then Python `ctypes.string_at` (bytes copy), `.decode("utf-8")` (str copy) (`lib.py:342-365`) | Java + Python | per-batch copies, 4 to 5 passes over the same text |
| 5 | `loads_tagged` -> `json.loads` (`codec.py:483-512`): for a narrow table with no tagged value the escaped tag is absent and the C decoder runs with no hook (`codec.py:486`); builds 2048 dicts plus the `meta` list | Python C, allocation heavy | per-row dict and per-value object creation (JSON round trip) |
| 6 | `self._buf = deque(zip(rows, meta))` / `.extend(zip(...))` (`database.py:211`, `:282`) | Python | per-row tuple |
| 7 | `_drain_dicts`: `out.extend(p for p, _ in self._buf)` (`database.py:333-343`) | Python generator | per-row Python-level step |
| 8 | `columns.to_arrow` (`columns.py:127-167`): `_names` walks every key of every row (`:7-14`); then per column `values = [row.get(name) for row in rows]` (`:132`, per-value Python loop), `_kind(values)` (`:17-42`, per-value Python loop with `type()` branches), then `pa.array(values, type=...)` (C, but converts Python objects one by one) | Python | per-value loops, three passes per column |
| 9 | `pa.table(arrays)` | pyarrow | zero-copy wrap |

Summary: the whole result exists first as 1M Python dicts (JSON round trip), then is transposed by per-value Python code. No step is a bulk buffer view. READ.

For a vector column the reply carries a float32 tail (#76): `call_bin` views it with `np.frombuffer` (`lib.py:353-364`, one view per reply), but `loads_tagged` hands each vector out with `floats[off:off+n].tolist()` inside the `object_hook` (`codec.py:501`): one Python call and one list of n Python floats per row. `columns._float_vectors` then re-checks every element with `type(x) is float` and `np.array_equal` per row (`columns.py:53-78`). So the tail is bulk on the wire but per-value again by the time it reaches Arrow. READ.

### 1b. JVM wheel (`arcadedb-jvm`), `results.py`

`ResultSet.to_arrow` is `results.py:956-1135`.

| # | step | where | cost class |
|---|---|---|---|
| 1 | `ColumnBatcher.nextColumnBatch(rs, 25000, spec, False)` (`results.py:1110`; `ColumnBatcher.java:91`) encodes up to 25,000 rows into ONE `byte[]`: JSON header plus per-column packed little-endian buffers and a null bitmap (header comment `ColumnBatcher.java:1-22`) | Java, JIT, G1 | per-value Java write into typed buffers, no text |
| 2 | `bytes(java_batch[0])` (`results.py:1115`): JPype `byte[]` to `bytes` | JPype | one bulk copy per batch (40 crossings for 1M rows) |
| 3 | `decode_batch` (`results.py:1010-1103`): `json.loads` of the small header, then per column `np.frombuffer(data, "<i8")` / `"<f8"` and `pa.array(np_view, mask=mask)` (`:1035-1038`); strings: `pa.StringArray.from_buffers` on int32 offsets plus UTF-8 blob (`:1092-1098`), which is Arrow's own layout | numpy / pyarrow | zero-copy view (numbers), per-batch copy (`bytes(...)` of the string part), no per-value Python |
| 4 | `pa.chunked_array(_unify_arrow_chunk_types(...))` and `pa.table` (`results.py:1124-1135`) | pyarrow | per-batch metadata only |
| 5 | vector columns (`f4v`): `np.frombuffer(...)`, `pa.FixedSizeListArray.from_arrays` (`:1066-1075`); a null in a vector column falls back to `to_pylist` (`:1076`) | numpy / pyarrow | zero-copy for the non-null case |

Only the `json` / `dec` / `dim == 0` column kinds take a per-value path on the JVM wheel (`results.py:1043-1052`, `:1053-1064`); the study tables (narrow, wide, vec) do not hit them (HYPOTHESIS for `dec`/`json`, because the generator makes only INTEGER, DOUBLE, STRING, ARRAY_OF_FLOATS: `Study/rt_gen.py:14-18`).

### 1c. What the study figures say about the split (derived from `ab-score.md`, not new measurements)

- READ: row paths are at parity at 1M narrow: `to_json_list` native/JVM 0.995 [0.987, 1.005] (`ab-score.md:17`), `iter_json_batches` 1.021 [1.013, 1.034] (`:18`). Both wheels use JSON text rows there (JVM: `RowBatcher.nextJsonBatch`, `RowBatcher.java:143`; native: `appendBatch`).
- READ: the columnar paths are where native loses: `to_arrow` 3.356, `to_columns` 2.519, `to_dataframe` 2.232, `to_polars` 3.300 (`:19-22`), and wide `to_arrow` 3.906. On vec128 the gap is 12.35 (`ab-score.md` figures list). The only structural difference READ in code is 1a step 8 versus 1b steps 1-4.
- READ: `to_dataframe` native is `pd.DataFrame(self._drain_dicts())` (`database.py:410-413`); `to_polars` is `pl.from_arrow(self.to_arrow(...))` (`database.py:438-452`).
- READ: the study's own absolute medians put native `to_arrow` above native `iter_json_batches` at 1M narrow (`ab-score.md` ms table), so the Python column assembly is a cost on top of the JSON drain. The JVM `to_arrow` median is below the JVM `iter_json_batches` median. HYPOTHESIS for the exact split: needs experiment E1 below.

## 2. Most likely causes, ranked, with confirmation and cheapest experiment

**C1. The native library has no columnar result frame, so every columnar API pays the JSON row round trip plus Python transposition. (READ that the path exists as described; HYPOTHESIS that it is the dominant share.)**
- Evidence that would confirm: `rs._drain_dicts()` alone is most of `to_arrow`'s wall; the share of `json.loads` plus `lib.call_bin` plus Java encode inside the drain is most of the remaining.
- Cheapest experiment E1: in one fresh process per cell, time (a) `rs._drain_dicts()` and (b) `columns.to_arrow(rows)` on the kept rows, separately, at 100k and 1M narrow. If (a) is about `iter_json_batches` and (b) is the extra, the transposition is C2 and the drain is C1.

**C2. Per-value Python loops in `columns.py` (names pass, `row.get`, `_kind`, `pa.array(list)`), and for vectors `.tolist()` plus `_float_vectors` per row. (READ for the loops; HYPOTHESIS for their share.)**
- Confirm: py-spy (or cProfile at 100k rows) shows `_kind`, `<listcomp>` at `columns.py:132`, `_names` and `codec.py:501` as top self-time frames.
- Cheapest experiment E2: monkeypatch `columns._kind` to a one-line lookup on the first non-null value and compare wall and the resulting table equality (bindings-only, no rebuild).

**C3. Row transport itself: Java text encode per value, 4 to 5 copies of the same text per batch, and one Python object per value on decode. (READ structure; HYPOTHESIS magnitude.)** The parity of the JSON row paths (1c) says the engine plus JSON path is not worse than JPype plus JSON, so this is why columnar JVM wins (it skips text on both sides), not why native is worse than JVM on rows.
- Confirm: a counter around `lib.call_bin("arcadedb_n_next_bin", ...)` versus `loads_tagged` per batch, summed over the drain: the split between Java encode plus copies and `json.loads`.
- Cheapest experiment E3: the same counters in the wrapper script (no repo edit), plus `perf record` of the process to see `libarcadedb.so` symbols versus `_json` and `libpython`.

**C4. Python cyclic GC during the build of 1M dicts (and the 1M-element `out` list). (HYPOTHESIS.)** Every dict is GC-tracked; generation-2 passes walk the growing heap. The JVM `insert_many` already pauses the cyclic GC for the same reason (commit 979bafa, #236, in the diff list of section 0).
- Confirm: `gc.callbacks` records the number and total duration of collections during `to_arrow` at 1M.
- Cheapest experiment E4: run the same call with `gc.disable()` around it in a second fresh process and compare wall and peak RSS. If collections are a small share, drop C4.

**C5. Java-side allocation under Serial GC with a small, non-adapting eden (oracle/graal#14758) and no PGO in the CE image. (HYPOTHESIS; READ only that the image is CE `-O3`, Serial, `-march=compatibility`.)**
- READ: `native/scripts/build-image.sh:2-17` (CE 25.4.4.1.1, `-O3`, `MARCH=compatibility` default); `lib.py:94-116` (heap `-XX:MaximumHeapSizePercent=50`, no `-Xms`); `Study/env.sh` HEAP lines (native: Serial, no `-Xms`; JVM: G1). DECISIONS #197 (`DECISIONS.md:2255`): CE only, so Oracle PGO is out. The report oracle/graal#14758 and its draft follow-up (`reports/gc-findings-posts-20261025/post1-oracle-graal-14758.md`) say `-Xmn` is ignored and `-Xms512m` raised eden; they are about write loads, not reads.
- Why a read could still be affected: each 2048-row batch allocates a `StringBuilder` (grown by doubling), a `toString`, a `getBytes` and per-row boxed values, all short lived. HYPOTHESIS that this makes a visible GC share; a read keeps almost nothing live, so young GCs should be cheap even with a small eden.
- Confirm: `ARCADEDB_NATIVE_ISOLATE_ARGS="-XX:+PrintGC -XX:+VerboseGC"` (the flags `repros/native-chunk-gc-20261025` used; parser `repros/jvm-flags-ab-laptop-20261025/gcsum.py`): count young GCs and total pause over a 1M-row `to_arrow`, and eden size from the `Eden:` lines.
- Cheapest experiment E5: the same read with `-Xms256m` (bigger eden) in a second process: if wall does not move, C5 is closed. The `-Xms` cost on RSS is already measured for writes (post1 draft, point 3: +5 to +24 percent peak RSS), so it is not a default candidate without a read A/B.

**Separate small item, `first()`: the constant native overhead is the eager 256-row first batch. (READ cause; HYPOTHESIS that it explains the ratio.)** `first()` on the native wheel only takes a row already in the buffer (`database.py:470-478`), and `query()` (flags 0) encodes `_FIRST_BATCH` = 256 rows before returning (`database.py:40`, `:625-662`), because `Prefetched` is only used when `flags & 1` (`ArcadeNative.java:506-517`). The JVM `RowAccess.firstAndClose` reads one row. Consistent with this, the study's absolute `first` medians are flat in the row count on both wheels and the native excess grows with row width (narrow 0.57 vs 0.44 ms; wide 6.89 vs 0.54 ms; vec768 5.38 vs 0.57 ms at 1M: `ab-score.md` ms tables). So the 1.3x at `first_1M` is a fixed encode of 256 rows, not a large-result scaling problem. Confirm by E6: set `database._FIRST_BATCH = 1` in a wrapper script and time `first()` narrow and wide.

## 3. Candidate fixes, ranked by expected gain and risk

Engine change needed: none of them. All live in the bindings repo (`native/src` glue, `src/arcadedb/_native`), which read the engine only through `ResultSet`/`Result`. Post1 means same engine commit a3a5d12457, wheels only: a change to `native/src/main/java` also needs a native image rebuild per platform (5 to 30 minutes each, `docs` note in commit 9d51a9f), a change to `src/arcadedb/_native/*.py` does not.

| rank | fix | file:line | gain | risk | engine? | post1? |
|---|---|---|---|---|---|---|
| F1 | Native columnar read frames: a Java encoder in the glue modelled on `ColumnBatcher.java:91` (typed per-column buffers, null bitmaps, `json` fallback column for nested/DECIMAL/mixed), a new `@CEntryPoint` beside `ArcadeNative.java:304` (`arcadedb_n_next_col`, reply as pointer plus length, no text), signature in `lib.py:224-260`, and `NativeResultSet.to_arrow/to_columns/to_dataframe/to_polars` at `database.py:415-452` decoding frames through ONE decoder shared with `results.py:835-960` and `:1010-1103` (extract `decode_batch` so JVM and native stop diverging). Reuse the unshipped prior art: branch `origin/native-columnar-results` of the humemai clone (commits 42dc385426, b5012e29b1: `colres.py`, `arcadedb_n_exec_col`/`arcadedb_n_next_col`, 14 tests, JVM encoder gate 0 mismatches on 18 queries); its timed A/B fed `to_list`, not Arrow, and read wide10k_proj 0.731 [0.729, 0.734], wide100k_proj 0.735 [0.733, 0.739] B/A with a clean A/A on those figures but the study was WEAK because two point-lookup A/A intervals excluded 1.00 (`repros/native-colres-ab-laptop-20261025/ab/ab-score.md:7-12`, `:48`); the `ab2` rerun is not in the folder | largest (removes steps 3-8 of 1a for columnar APIs; HYPOTHESIS for size) | medium to high: new C entry point, new encoder, digest parity with the JVM wheel for DATE/DATETIME/DECIMAL/NaN/vectors, three-platform image build | no | technically yes (wheels only), but I would not hold post1 for it; it is the 26.12 item unless the frames branch is rebased and its parity tests pass |
| F2 | Bindings-only Python assembly: (a) replace `_kind` plus `pa.array(values, type)` by `pa.array(values)` inference with a fallback to the current rules on `ArrowInvalid`/`ArrowTypeError` (`columns.py:127-167`); (b) stop walking every key of every row in `_names` (`columns.py:7-14`) by taking the union per reply batch; (c) for `to_columns`, compute `_kind` once (`columns.py:87` and `:93` call it twice per column); (d) in `_drain_dicts`, extend from `reply["rows"]` without the per-row generator and `zip` tuples when the buffer is empty (`database.py:333-343`, `:282`) | moderate, partial (still a JSON drain); HYPOTHESIS | low: output tables are compared against today's by the existing parity tests | no | yes (Python only, no image rebuild) |
| F3 | Pause the cyclic GC during the drain and restore it in `finally` (`database.py:333-343` and `:345-373`), as #236 did for `insert_many` on the JVM build | HYPOTHESIS, decided by E4 | low (must restore the prior state, thread-safety of a process-wide switch: use `gc.freeze` or a nesting counter) | no | yes |
| F4 | `first()` first-batch cap: either a lower `_FIRST_BATCH` (`database.py:40`) or, better, a character budget for the first reply in `appendBatch` (`NativeCodec.java:54-94`, stop after about 8 KB of text, at least one row) so point reads and small results still finish in one crossing | removes the width-proportional constant of `first()`; the fixed 0.13 ms narrow part is small in absolute terms | low for the constant (a result between 2 and 256 rows may need one more crossing), low for the char budget | no | constant: yes; char budget: needs an image rebuild, yes as wheels only |
| F5 | `_NEXT_BATCH` sweep (`database.py:42`, 2048): larger batches mean fewer crossings and less per-batch `StringBuilder` regrowth, at the cost of larger live Java strings; value chosen by a timed sweep, not by guess | HYPOTHESIS, probably small | low | no | yes |
| F6 | Vector columns: until F1 lands, build the `(count, dim)` float32 array straight from the tail in `loads_tagged` (keep a view and a row index instead of `.tolist()` at `codec.py:501`) and let `columns._float_vectors` use it; today each vector is a Python list of floats then re-validated (`columns.py:53-78`) | large for vec128/vec768 `to_arrow` (12.35x in the study), but the row APIs must still return float lists | medium: row APIs need lists, so the view must be materialised lazily | no | yes (Python only) |
| F7 | Isolate defaults: `-Xms` or a young-generation setting by default (`lib.py:94-116`) | only if E5 shows a GC share; costs RSS on every workload | high: changes memory for all users, and `-Xmn` is ignored (graal#14758) | no (CE keeps Serial, #197) | not in post1 without a read A/B and the DECISIONS #240 standard |

Order I would run: E1, E3, E4 first (all in one untimed script, section 4), then F2 and F6 (cheap, bindings-only) while F1 is rebased, then F4. F7 only if E5 is positive.

## 3b. Why the vec128 and vec768 `to_json_list` digests differ between the wheels (cosmetic or real)

Short answer: cosmetic for the stored value (the same float32 on both wheels), but the Python floats are different float64 numbers, so the digest, which hashes `json.dumps` of the decoded rows, differs. HYPOTHESIS on the exact rendering of the JVM side (it needs one Java-free check, below); READ on everything else.

- READ: the digest is `sha256(json.dumps(rows, sort_keys=True, default=str))` over rows `id < 20` for each path (`Study/rt_ab.py:75-80`). `json.dumps` writes each float64 with `repr`, so a float64 that differs in the last digits changes the hash. The digest findings are at `ab-score.md:235-238`; only the two widths with a vector column differ, and the narrow and wide tables (no vector) agree.
- READ: both wheels return the right float32 value. `rt_ab.py:74` compares row 7's `vec` with `np.asarray(r7[k], dtype=np.float32)` against the generator's float32 array and the run only prints `CHECK ok` when that holds (`rt_ab.py:101-104`); both arms passed.
- READ, native: a `float[]` of 8 or more elements goes to the float32 side buffer (`NativeCodec.java:243-245`, `ArcadeNative.java:300-304` and `withFloatTail` `:520-545`); Python restores it with `floats[off:off+n].tolist()` (`codec.py:501`), which widens each float32 to the float64 with the same value (the comment at `codec.py:477` says so). A shorter array is written element by element through `appendFloating(sb, double)` with `a[i]` widened to double first (`NativeCodec.java:246-254`, `:299-304`), then `sb.append(double)` (`Double.toString` of the widened value). So the native wheel returns the exact float64 widening of the float32, for every length.
- READ, JVM: `to_json_list` uses `RowBatcher.nextJsonBatch` (`RowBatcher.java:143`), which puts each property into the engine's `JSONObject` (`RowBatcher.java:165-185`, header `:11-13`); a `float[]` becomes a Gson array of `new JsonPrimitive(f)` with `f` a `float` (`engine/src/main/java/com/arcadedb/serializer/json/JSONObject.java:836-840`). So the element is a `Float` inside the JSON tree, not a widened `Double`.
- HYPOTHESIS: Gson writes a `Number` primitive with `Number.toString()`, which for a `Float` is the shortest decimal that identifies the float32 (for example `0.1`), where the native wheel produces the widened double (`0.10000000149011612`). Python then parses `0.1` as the float64 `0.1`, which is not equal to `0.10000000149011612`, although `np.float32` of either is the same value. That explains a different digest with equal float32 values. I did not read Gson's writer in this session; the check is a throwaway Python script that compares `np.float32(json.loads(a)) == np.float32(json.loads(b))` for the first 20 rows of each wheel's `to_json_list`, plus `a != b` as float64 (no engine, no Java, untimed).
- READ, consequence: the JVM wheel's own `to_list` takes vectors through `TypedRows`' side array and the buffer protocol (`TypedRows.java:21-27`), which widens exactly, so `to_list` should agree between the wheels while `to_json_list` does not. HYPOTHESIS: the study's `to_list` digest line has no finding for vec128, which is consistent (only `to_json_list` is listed at `ab-score.md:235-238`); the `to_columns`, `to_arrow`, `to_list` and `iter_dicts` digests agree across the wheels in this run.
- Verdict: not a value error in either wheel; it is a representation difference of the same float32 in one API (`to_json_list`, JSON-native by design). Whether to make the two wheels render alike (native narrowing to `Float.toString` text, or the JVM wheel widening) is a bindings decision, not an engine one, and it does not affect the read-speed analysis above. If the paper's cross-wheel digest check must be clean, compare vector columns through `np.float32` before hashing, or make the comparison use `to_list`.

## 4. Minimal profile plan for the untimed lane (cores 8-11, nothing on 6 and 7), night run

Outline only, not written into the repo. Wrapper script `profile_native_read.py`, run as `uv run --no-project python -I profile_native_read.py <cell>`, each cell in a fresh process started through the lane's pinning wrapper on cores 8-11 (the nightly untimed-lane launcher; check `CORES.md` and `QUEUE.md` first, announce GB and start time). Syntax check first: `compile(src, name, "exec")`, then pyflakes, then a 10k-row smoke.

Setup (all read from `Study/env.sh`, nothing new built): the pinned native wheel tree `$BASE/x/native`, the narrow and vec128 templates under `$TMPL/<width>/db` (fresh `cp -r` per run), `ARCADEDB_BACKEND` unset, `RT_ROWS` 100000 for profiles and 1000000 for the counters, no `-Xms`, `ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx<50% RAM>m` as in the study.

```
cell = argv[1]                 # E1 | E3 | E4 | E5 | E6 | PROF
import time, gc, json, os, sys
import arcadedb; from arcadedb._native import database as D, lib as L, codec as C, columns as K
pc = time.perf_counter
db = arcadedb.open_database(PATH)            # fresh copy of the template
def run_arrow():
    rs = db.query("sql", Q);  return rs.to_arrow()

# E1: split the drain from the transposition
rs = db.query("sql", Q); t=pc(); rows = rs._drain_dicts(); t_drain=pc()-t
t=pc(); tbl = K.to_arrow(rows); t_cols=pc()-t
print("E1", t_drain, t_cols)

# E3: counters around the two stages inside the drain (wrapper, no repo edit)
acc = {"call":0.0,"loads":0.0,"n":0}
orig_call, orig_loads = L.call_bin, D.loads_tagged
def call_bin(*a, **k): t=pc(); r=orig_call(*a, **k); acc["call"]+=pc()-t; acc["n"]+=1; return r
def loads_tagged(*a, **k): t=pc(); r=orig_loads(*a, **k); acc["loads"]+=pc()-t; return r
L.call_bin, D.loads_tagged = call_bin, loads_tagged
run_arrow(); print("E3", acc)

# E4: cyclic GC share
events=[];
def cb(phase, info):
    if phase=="start": events.append([info["generation"], pc(), None])
    else: events[-1][2]=pc()
gc.callbacks.append(cb); run_arrow(); gc.callbacks.remove(cb)
print("E4 collections", len(events), "total s", sum(e[2]-e[1] for e in events))
# second process: gc.disable() around run_arrow() for the wall comparison

# E5 (Java GC): process started with
#   ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx<..>m -XX:+PrintGC -XX:+VerboseGC"   (stdout to a per-cell file)
# parse with repros/jvm-flags-ab-laptop-20261025/gcsum.py: young GC count, total pause, Eden size
# repeat with  "-Xmx<..>m -Xms256m"  (second cell) to see whether eden growth moves the wall

# E6: first() cost vs the first batch
D._FIRST_BATCH = 1 ; time db.query(...).first() x 200, narrow and wide; compare with the default 256
```

Profilers (each its own cell, 100k rows, 3 repeats, never inside a counter cell because they perturb wall):

1. py-spy: `py-spy record --native -r 200 -o <cell>.svg -- <command>` for `to_arrow` on narrow and on vec128. Expect Python frames for C2 and the libpython/`_json` frames for C3. Not a timing result.
2. perf: `perf record -F 999 -g -- <command>` on the same run; `perf report --sort dso,symbol` to see `libarcadedb.so` (is it stripped? check once with `nm -D` / `file`; if stripped, only the dso share is usable), `_json.cpython-*.so`, `libpython`, `libarrow`. Needs `kernel.perf_event_paranoid` allowing user profiling; if it does not, skip perf and rely on E3.
3. cProfile of `rs.to_arrow()` at 100k for the Python-level split (`pstats` sorted by tottime).

Outputs per cell: one line per figure plus the raw logs in a dated folder under `.notes/bench/repros/` (a new study folder, one README line saying untimed, no claims). Wait on the job with a notify-once shell loop, not LLM polling; each agent gets a call cap and hands back after starting it.

Decision rule written before the run: F2/F3/F6 are worth a PR only if E1 shows the transposition (`t_cols`) is at least a fifth of the native `to_arrow` wall or E4 shows collections are at least a tenth; F1 is justified by E1 plus E3 if the drain (`t_drain`) stays above the `to_arrow` wall of the JVM wheel measured in the same lane by the same script.

## 5. One-paragraph answer

The native wheel has no columnar result path: `to_arrow`, `to_columns`, `to_dataframe` and `to_polars` all drain the result as JSON text rows into 1M Python dicts (`database.py:333-343`, `:410-452`) and then rebuild columns with per-value Python loops (`columns.py:7-167`), where the JVM wheel receives packed typed column buffers from `ColumnBatcher` and wraps them with `np.frombuffer` and `pa.array` (`results.py:1010-1103`). Where both wheels use JSON rows (`to_json_list`, `iter_json_batches`) the study shows parity. `first()` pays an eager 256-row encode in `query()` (`database.py:40`). No fix needs an engine change; the first one worth building is the native columnar frame (prior art on branch `origin/native-columnar-results`), with cheap Python-only wins (F2, F3, F6) available for a 26.11.1.post1.
