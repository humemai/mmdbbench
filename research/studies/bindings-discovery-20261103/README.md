# bindings-discovery-20261103: D-2 crossing census and D-3 path profiles (UNTIMED)

REMOVE WHEN: the D jobs have run twice (the dev pair of main and the 26.11.1 release wheels, "Discovery pass" in `../../BACKLOG-bindings.md`) and every STUDY flag is a backlog row.

Status: written 2026-11-03, NOT RUN (static checks only: compile, pyflakes, `bash -n`, shellcheck). The first run on the laptop is the plumbing proof; read the "First run" section before believing any number.

## Question

The desk audit found glue costs by reading code. The one cost it missed, the `#194` save fingerprint (79% of a medium `save()`), was found only by a profiler. Which public API paths of the Python bindings still spend their time outside the engine, and which of them cross the Python/engine boundary more often than they need to? Two jobs of the Discovery pass answer it:

- D-2 (crossing census): how many boundary crossings does each public method make, per call, on each wheel. Cheap, covers every method, finds the call patterns (a getter that costs a query, a loop of two crossings where one would do).
- D-3 (path profiles): for the paths the 2026-10-25 profile never ran (`lookup_by_rid`, `lookup_by_key`, `find_nearest` and `find_nearest_by_key` on both wheels, `save`, `modify`, `delete`, `new_vertex`, `new_edge`, the edge getters, transactions), where does one operation spend its time: Python glue, the boundary, or the engine.

Nothing here is a speed claim. Every candidate becomes a backlog row only under the hot-spot rule of `../bindings-profile-20261025/README.md` (STUDY = two instruments agree; thresholds unchanged), and a speed claim goes through `tools/ab.py` later.

## Method

Files: `counters.py` (the two counters), `fixture.py` (the small fixed database), `census.py` + `census_report.py` (D-2), `profile_paths.py` + `profile_report.py` (D-3), `run.sh` (both, both wheels).

Both wheels import as `arcadedb`; the wheel is `arcadedb.__backend__` (`native` for the `arcadedb` distribution, `jvm` for `arcadedb-jvm`). `run.sh` starts every process with `taskset -c 8-15 nice uv run --no-project --python 3.12 --with <wheel> --with numpy==2.5.4 [--with pyarrow polars pandas] python ...`, one fresh process per scenario group, and passes `CENSUS_EXPECT`/`PP_EXPECT` so a process that is the wrong arm exits 2.

### D-2 census (`census.py`)

About 150 scenarios (public methods of Database, ResultSet, Result, Document/Vertex/Edge, VectorIndex, GraphBatch, Schema, AsyncExecutor, the transaction `with`, the module functions, the bulk loaders, import/export) on a fixture of 200 documents, 60 vertices, 180 edges and 300 vectors of dimension 16. Each scenario runs once (`first`) and five times (`warm`, median/min/max of crossings). Prep (opening a transaction, building the input rows) and post (rollback, closing the cursor) are outside the counted window. Output per wheel: `census-<wheel>.tsv` (one row per wheel, method, scenario, phase: crossings, cross_min, cross_max, crossings_per_unit, memcpy_calls, wall_ms, pyblocks_net, status, entries), `coverage-<wheel>.tsv` (public methods of the live classes that no scenario covers: `NOT COVERED`, or skipped by design with the reason). `census_report.py` joins the two wheels and ranks by warm crossings per unit times a frequency weight (`FREQ`, a prior: hot per-row or per-request calls 1000, per-batch 10, setup 1; edit and rerun).

Counting (`counters.py`):

| wheel | door | how crossings are counted | limits |
|---|---|---|---|
| native | ctypes entry points of the library (`arcadedb_n_*`, `arcadedb_free`, `graal_*`), the CDLL object in `arcadedb/_native/lib.py` | every function object cached on the CDLL is replaced by a wrapper that increments a counter and calls the original; the CDLL's class is swapped for a subclass whose `__getattr__` wraps the entry points looked up later (`lib.call(name, ...)` does `getattr(lib, name)` per call). `ctypes.string_at` (the reply copy) is counted apart as `memcpy_calls`, not as a crossing | exact for calls made from Python. Java-to-Python upcalls (UDFs, record events, async callbacks) are not counted. The wrapper adds a Python call per crossing (wall_ms is for orientation only) |
| JVM | JPype | Python 3.12 `sys.monitoring`, event `CALL` (fires for any callable; `sys.setprofile` `c_call` fires only for builtin functions and a JPype method object is not one). Counted: a call of a `_jpype._JMethod`, a call of a Java class (constructor, `JArray`, `JString`), and `str/int/float/bool/len/list/tuple/bytes/bytearray/memoryview/iter/next/repr/hash/sorted` whose first argument is a Java object. Primitive wrappers (`JInt(5)`) are listed, not counted | a LOWER bound: crossings that Python does not issue as a CALL are invisible (Java field reads, `jarray[i]`, `for x in java_iterable`, `==` on Java objects, Java-to-Python proxies, calls made from C such as `map(jmethod, ...)`). While attached, every Python call in the process pays one callback: wall_ms is inflated and for orientation only. Needs Python 3.12 or newer |

Self-check before any row: the counter must see a known call (native: `lib.diag()` = `arcadedb_n_diag` + `arcadedb_free`; JVM: a static `System.currentTimeMillis()`, a `String` constructor and `str()` of it) or `census.py` exits 3 (counter blind). A scenario that raises is a row with `status ERROR: ...` (the run goes on, exit 5, `run.sh` exits 1 at the end): an ERROR row is a robustness finding or a wrong scenario call, read it. A method that exists only to hand out a Java object (`get_java_database`, `get_java_document`) is `expected-raise` on native.

`pyblocks_net` is `sys.getallocatedblocks()` after minus before (net Python blocks, not gross allocations). A gross allocation figure would need `tracemalloc`, which changes the run; it is left out on purpose (D-5 covers memory with asprof and tracemalloc).

### D-3 profiles (`profile_paths.py`, method of `profile_save.py`)

Path list (17): `lookup_by_rid`, `lookup_by_key` (+ two `get`), `find_nearest` (list of 10 hits), `find_nearest_hits_get` (+ `get("id")` on each hit), `find_nearest_by_key`, `save` (the `read_cost2.py` op: lookup, `modify`, `set`, `with db.transaction(): save()`), `modify_set`, `delete` (lookup, `with db.transaction(): delete()` on pre-created records), `new_vertex` (new_vertex, set, save in a transaction), `new_edge`, `out_edges`, `in_edges`, `edge_ends` (`get_in` + `get_out`), `txn_empty`, `txn_begin_commit`, `txn_insert`, `run_in_txn`. Fixture: 5,000 documents (`PP_DOCS`), 200 vertices with 600 edges, and for the three vector paths 5,000 vectors of dimension 128 with a cosine `LSM_VECTOR` index, quantization NONE (`PP_NVEC`, `PP_DIM`).

Two processes per (wheel, path):

- `main`: warm-up, then (1) an UNWRAPPED loop of 3,000 operations with per-iteration wall time (`iter.unwrapped`; native also the `arcadedb_n_diag` `exec_timers_ns` delta: args, json parse, engine, reply); (2) a COUNTED loop of 1,000 operations with `counters.py` attached (crossings per operation and the entries behind them; native timed: time inside the ctypes entry points and `string_at`, so `python.glue = iteration - inside - memcpy`; JVM counted only); (3) cProfile over 1,500 operations with the instruments removed, `.prof` plus the top rows by cumulative and by self time in the `.out`. Then a path check (the saves read back, the delete/insert/vertex/edge counts match, the vector paths return 10 hits, the edge getters return something).
- `sample`: warm-up, then 12,000 operations with nothing installed while the sampler runs. JVM wheel: the async-profiler agent (CPU `ctimer` 10 ms, per thread, collapsed stacks, the instrument of `bindings-profile-20261025`; JFR is not used because the bundled JRE has no `jdk.jfr`, README of that study). Native wheel: the glue's own Java sampler (`ARCADEDB_NATIVE_SAMPLE=10`, safepoint-biased, shares only).

`profile_report.py` writes `PROFILE-SUMMARY.md` and `profile-summary.tsv`: per (wheel, path) the operation time, crossings per operation, cProfile tottime by category (boundary, json, numpy, python-glue), the timers split (native), the asprof or sampler split (engine against java-glue plus python-jpype), the top self frames per category, and the hot-spot flags (cProfile python-side >= 10%, crossing/transport >= 15%; two instruments = STUDY candidate, one = WATCH).

### Limits that matter for reading it

- cProfile cannot see a foreign call: on native the ctypes call is booked to `_native/lib.py` (`exec_query`, `call`, `cmd`; category `boundary`, which therefore contains the engine time), on the JVM wheel a JPype call is booked to the calling Python function, so the JVM boundary share comes only from asprof. This is the same limit as 2026-10-25.
- JVM crossing counts are a lower bound (table above); native counts are exact for entry-point calls.
- The sampler passes run `PP_NS` operations after the process started, so JVM start-up, class loading and JIT warm-up are inside the asprof window (thread `main` is filtered, JIT and GC threads are reported apart). The loop is long enough that start-up is a small share, but check the `jit` and `gc` shares before reading the engine share.
- Fixture sizes are small on purpose (the paths are per-operation, not scale tests): a finding about an operation that depends on data size (a vector search on 5,000 vectors) is a direction.
- One process per measurement on cores 8-15 with the memory of a 2 GB heap: no peak-RSS claim.
- `wall_ms` of the census and the per-iteration times of D-3 are for orientation. Any speed claim goes through `tools/ab.py`.

## First run (the plumbing proof)

Nothing here was run when it was written. Before the full run, queue the smoke (one MEASURE line, a few minutes, plumbing only: three paths, `PP_N=200`, two census repetitions; nothing of it is evidence): `SMOKE=1 bash run.sh <native wheel> <jvm wheel>`. Things the smoke is there to settle, all known unknowns of a script written without running it:

1. The JPype counter sees the self-check calls (exit 3 otherwise: then `_jpype._JMethod` is not what a bound Java method is on that JPype version; fix `counters.py` first).
2. The scenario calls that were written from the signatures but never executed (`Database.on`, `import_documents`, `export_*`, the async scenarios, `set_*` settings, `Vertex.new_edge` on a transaction opened by `begin()`): an `ERROR` row names the call. Fix the scenario, not the library, unless the error is a real defect (then it is a finding).
3. `EXTRAS` are in the uv cache (`UVOFF=--offline`); if not, `UVOFF=""` for the first run.
4. The census coverage file lists the public methods nobody calls; each is added or put in `SKIP_BY_DESIGN` with a reason.

## Wheels (current main CI artifacts)

Both wheels from the same main commit, same engine (D-1 of the pass uses the same pair). Fetch (GitHub CLI, repository `ArcadeData/arcadedb-python`; native artifact is kept 30 days, JVM artifact 7 days):

```
cd ~/build-scratch && mkdir -p bindings-discovery-wheels/native bindings-discovery-wheels/jvm
SHA=<main commit>   # the commit both runs are for (git -C ~/repos/humemai/arcadedb-python rev-parse origin/main)
NRUN=$(gh run list -R ArcadeData/arcadedb-python --workflow "Test native (arcadedb)" --branch main --event push --json databaseId,headSha,conclusion | jq -r --arg s "$SHA" '.[] | select(.headSha==$s and .conclusion=="success") | .databaseId' | head -1)
JRUN=$(gh run list -R ArcadeData/arcadedb-python --workflow "Test JVM (arcadedb-jvm)" --branch main --event push --json databaseId,headSha,conclusion | jq -r --arg s "$SHA" '.[] | select(.headSha==$s and .conclusion=="success") | .databaseId' | head -1)
gh run download "$NRUN" -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D bindings-discovery-wheels/native
gh run download "$JRUN" -R ArcadeData/arcadedb-python -n wheel-linux-amd64 -D bindings-discovery-wheels/jvm
ls bindings-discovery-wheels/*/*.whl   # arcadedb-<v>-py3-none-manylinux_2_28_x86_64.whl and arcadedb_jvm-<v>-py3-none-manylinux_*.whl
```

Check that both runs are for `$SHA` and that both wheels carry the same engine version (`unzip -p <wheel> '*/_version.py'` or the `jar_fingerprint` the first process logs). Then run a second time on the 26.11.1 release wheels (the artifacts of the `release-native.yml` and `release-jvm.yml` runs, fetched with `gh run download` as above) and compare; the pass retires into DECISIONS.md after two runs.

Pins file for the MEASURE line (`pins=` field; kinds from CORES.md): two `path` lines (the wheels), `repo ArcadeData/arcadedb-python <SHA> src native`, `checked <date>`. Write it into this folder as `PINS` after the wheels are fetched.

## MEASURE line (text only; do not queue from here, QUEUE.md first)

```
bindings-discovery | 0 | 5 | 6 | 8-15 | mkdir -p $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bindings-discovery-20261103/out && bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bindings-discovery-20261103/run.sh $BUILD_SCRATCH/bindings-discovery-wheels/native/<arcadedb-native>.whl $BUILD_SCRATCH/bindings-discovery-wheels/jvm/<arcadedb_jvm>.whl > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bindings-discovery-20261103/run.log 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bindings-discovery-20261103
```

- MEASURE 0: the job reports counts and shares, no seconds or latency as results (wall times in the TSVs are orientation, said above). It still runs alone on the lane through `quiet_build`.
- NEED_GB 5, JOB_MEM_GB 6, estimated, not measured. Basis: one process at a time; each holds a 2 GB heap (`-Xmx2g`, explicit on both wheels; the native isolate and the JVM both honour it), plus about 0.7 to 1.2 GB of JVM or isolate overhead (metaspace/code cache, direct buffers, jvector), plus 0.5 GB of CPython with numpy, pyarrow, polars and pandas imported, plus page cache of a database of a few tens of MB; the delete path inserts about 26,000 small records. The prior comparable study (`bindings-profile-20261025`, 4 GB heap) declared NEED_GB 8 for the same shape, so 2 GB heap scales it to 5. JOB_MEM_GB 6 is the hard cap with one GB of margin. Replace both with the peak of the smoke (the scope's `memory.peak`) before the full run.
- JOB_MEM_GB < 8: the heavy-lane night gate (CORES.md, heavy window) does not apply, so it may start at any hour; cores 8-15 only.
- Cost, estimated: D-2 about 1 to 2 min per wheel (about 150 scenarios at 6 runs, a JVM or isolate start, the vector index build of 300 vectors); D-3 68 processes (17 paths, two wheels, two passes) at about 5 to 25 s each (start 2 to 4 s, the fixture, 1.2 to 3 s of loops, the vector paths add the 5,000-row insert and index build, about 10 s), so about 15 to 25 min; the whole job about 20 to 30 min. `PROC_TIMEOUT` 900 s per process, `quiet_build` caps the job.
- Exit nonzero on any empty output (a TSV with fewer than 20 lines, a missing `.prof`, `main.json`, collapsed or sampler file, no `CHECK ok pp`), on a census ERROR row, and when D-3 ran no process.
