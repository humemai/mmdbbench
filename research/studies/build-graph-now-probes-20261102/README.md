<!-- REMOVE WHEN: the probes have run and their result is folded into the agent-memory-20261028 report (or the question is dropped). PREPARED 2026-11-02 by an agent. NOT RUN: written and syntax-checked only. Untimed, so it never goes on the timed queue. -->
# build_graph_now() probes on the native and the JVM package (untimed, 2026-11-02)

Question: in the agent-memory study the explicit arm (automatic rebuild off, `build_graph_now()` every 1,000 turns) moved insert p99 from 0.754 to 2.269 ms on the native wheel (OUT `ab-n10000-native-fixed`) but from 3.615 to 1.578 ms on the JVM wheel (OUT `ab-n10000`). Does an insert after an explicit build take a different path on native than on the JVM, and does `build_graph_now()` behave the same under concurrent reads and writes and when the process dies in the middle of it?

These probes do not measure for a verdict. They print numbers (OBS) and correctness checks (CHECK) so the next step can be chosen. Latency figures are one process each and are hypotheses, not results of record.

## What the source says (read, not run)

Bindings source of the native wheel's commit, `~/build-scratch/merged-wheels-pair-dd45b53947-e353330c5c/jvm-src/src/arcadedb/` (the working tree under `bindings/python/src/arcadedb_embedded/` is an older layout of the same method, `vector.py:819`).

| | JVM package (arcadedb-jvm) | native package (arcadedb) |
|---|---|---|
| Python method | `VectorIndex.build_graph_now`, `vector.py:903-926`, one class for both | the same method, inherited by `NativeVectorIndex(_BaseVectorIndex)`, `_native/schema_objects.py:166` |
| What the loop calls | `index.buildVectorGraphNow()` on each `LSMVectorIndex` of the type index (`_resolve_lsm_indexes`, `vector.py:~319-335`, via `getSubIndexes()`), through JPype | `_IndexShim.buildVectorGraphNow`, `_native/schema_objects.py:146-157`: one `arcadedb_n_vindex` call with op `build`, through ctypes |
| Engine entry | `LSMVectorIndex.buildVectorGraphNow()` directly | `NativeExtras.vindex`, `native/src/main/java/org/humemai/nativelib/NativeExtras.java:386-389`: loops over `typeIndex.getIndexesOnBuckets()` and calls the same `lsm.buildVectorGraphNow()` |
| Liveness check first | `_check_live()` (`vector.py:~294`): `isValid()` per call | none (`_native/schema_objects.py`, `_check_live` returns at once: it names the index in each statement) |
| Stats read (`get_stats`) | the Java `getStats()` map, `vector.py:730` | `SELECT FROM schema:index:<bucket>`, `_native/schema_objects.py:303` |
| Exceptions | everything wrapped as `ArcadeDBError("Failed to rebuild vector graph: ...")` | same wrapper, around a reply error from `_call` (`_native/database.py:61`) |
| Ctrl-C | JPype: see `jvm.py:656-673`, a Java call in progress is not interrupted with the default `interrupt` | a ctypes call into the image is not interrupted; `_native/interrupts.py` only covers callbacks |

So the Python code does the same thing on both packages: one full rebuild per bucket index by the engine's own method. The engine method (`engine/src/main/java/com/arcadedb/index/vector/LSMVectorIndex.java:2985`, repo tree, which may not be e353330c5c) always rebuilds, resets `mutationsSinceSerialize`, and throws `NeedRetryException` when the index status is not AVAILABLE (a second build, or an automatic rebuild running). Nothing in the Python source explains a different insert path after the build. What differs is the runtime that executes the engine (HotSpot with JIT and G1 or Serial versus the GraalVM image) and the call route, which is what the probes look at.

## Probes (one fresh process each, `run.sh` runs all on both packages)

All probes copy the study's prebuilt databases (`~/build-scratch/agent-memory-20261029/prep/db/n10000-inf` for the explicit arm, `n10000-def` for the default arm; read only, the copy goes under the output dir) and the study's insert stream and query set. Same insert statement (own transaction), same `vectorNeighbors` statement with `efSearch` 100, same `maxDeltaScanRatio` 0 set by `ALTER DATABASE` on the open database, heap 4g, `ARCADEDB_VECTOR_PROVIDER=native`, Python 3.12, `python -I`, cores 14,15 (`cpus_seen` 2, so the automatic graph build parallelism is the same 1 as in the study).

| Probe | What it does | Checks |
|---|---|---|
| `insert_after_build` | 500 single-insert transactions (a) in the explicit database before any build, (b) right after `build_graph_now()`, (c0) in the default database before its automatic rebuild, (c) after the automatic rebuild (inserts until the engine starts it, then waits until `asyncRebuildInProgress` is idle for 1 s). Prints p50, p99, max, mean and the first five latencies per phase, the stats the study logs (`graphNodeCount`, `graphState`, `graphRebuildCount`, `asyncRebuildInProgress`, `effectiveMutationsThreshold`, `mutationsSinceRebuild`, `deltaVectorsCount`, `totalVectors`) after every phase, the build time, and the p99 and p50 ratios b/a and c/c0 | the build rebuilt (`graphRebuildCount` +1, graph covers all rows, delta 0: the #162 symptom), no automatic rebuild in the explicit database, the automatic rebuild ran in the default one, count |
| `insert_after_build_q` | the same with the study's turn shape: 4 `vectorNeighbors` queries after each insert (the first asks for the vector just inserted). Tests whether the interleaved queries, not the insert alone, carry the difference. Also prints read-your-writes misses and short reads per phase | same as above |
| `concurrent_query` | 1,000 untimed inserts leave the graph stale, then `build_graph_now()` runs in one thread while the main thread queries with the stale rows' own vectors until it ends. A third thread does pure Python work (no database call) during the build: its rate before and during the build and `OBS gil_during_build=released|held` say whether the build call holds the GIL. Prints query latency before, during and after (p50, p99, max), `query_blocked_for_s` (the longest query during the build), the self-hit rate in each period, and when the first self-hit appears | no exception in either thread, at least 20 queries ran during the build, every query returned 10 rows, graph covers all rows after the build, self-hit after the build at least 0.95 |
| `concurrent_insert` | the same stale start, 200 timed baseline inserts, then inserts in the main thread while the build runs. Prints insert latency before and during, the longest insert relative to the build time (a value near 1 means inserts were blocked for the whole build), the stats right after (rows written during the build may be outside the new graph) | no exception, at least 20 inserts during the build, `count_type` equals the expected count, every inserted id found (one scan of `id >= 100000` compared as sets) and a sample of 300 point lookups `WHERE id = ?` each found once, a second build covers all rows (`totalVectors` equals the count), rows written during the build are found by their own vector afterwards |
| `kill9_during_build` | the parent adds 1,000 stale rows, closes the database and copies it. A child process (`probe.py _child`) opens the copy and prints `CHILD BUILD_START` just before `build_graph_now()`. The parent sends SIGKILL 2 s later and checks from the child log that `built successfully` had not appeared yet (`signal_landed_mid_build`). Then it reopens the copy | the build was still running at the signal, child died by SIGKILL, `CHECK DATABASE` has no errors and no corrupted records, `count_type` equals the count before, one `vectorNeighbors` query returns 10 rows, a new `build_graph_now()` on the reopened database covers all rows and own-vector self-hit is at least 0.95. Also prints whether the graph was current after the reopen |
| `sigint_during_build` | the same with SIGINT. The child installs a Python-level handler that records when it ran and then raises `KeyboardInterrupt` (same effect as the default handler). Prints whether the child saw `KeyboardInterrupt`, when (relative to the build), whether `build_graph_now()` returned, its exit code and the seconds from the signal to its exit; the parent waits up to 300 s, then SIGKILLs and fails the check. The child exits normally (no explicit `db.close()` on the interrupt path) | the same reopen checks as kill9 |

Every probe ends with `RESULT fails=N probe=NAME package=PKG`. `run.sh` collects them in `summary.txt` together with the `CHECK FAIL` lines.

## Wheels

Exactly the files of the timed runs, pinned by sha256 in `run.sh` (it refuses others unless `ALLOW_OTHER_WHEEL=1`).

- native: `~/build-scratch/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` (sha256 `47bea6e4...`), the wheel of OUT `ab-n10000-native-fixed` (bindings dd45b53947, engine e353330c5c, with #163).
- jvm: `~/build-scratch/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` (sha256 `a829d465...`), the wheel of OUT `ab-n10000` (bindings 4d012f3114, engine e353330c5c). The matched JVM wheel of the dd45b53947 pair (`merged-wheels-pair-dd45b53947-e353330c5c/jvm/...`, sha256 `2ea69133...`) differs only in bindings commits; run it with `JVM_WHEEL=<file> ALLOW_OTHER_WHEEL=1 PACKAGES=jvm bash run.sh` if the two JVM wheels should be compared.

## Run

```
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-graph-now-probes-20261102 && bash run.sh > ~/build-scratch/build-graph-now-probes-20261102/run.out 2>&1
```

`PROBES="concurrent_query"` and `PACKAGES=native` select a subset. Output under `~/build-scratch/build-graph-now-probes-20261102/`: `<probe>.<package>.log`, `summary.txt`, `pins.txt`, `work/` (database copies, deleted after each probe unless `KEEP=1`). Uses `uv run --no-project --offline`: the uv cache holds both wheels and their dependencies from the agent-memory runs; if `uv` complains, run once with `UVFLAGS=` online.

Expected run time: about 25 min on cores 14,15 (about 10 to 12 min per package: the explicit and default builds take 12 to 15 s each at 10,000 rows on one core, the query-interleaved probe about 3 min, the others 1 to 2 min), budget 45 min because the cores 12 to 15 are the low-power ones. Memory: one process at a time, two in the kill probes (the parent idles), heap 4g each.

## Not decided here

- The probes cannot explain the timed numbers by themselves. If `insert_after_build` shows no b/a effect on either package, the timed difference comes from the interleaved queries (probe `_q`) or from the run's GC and JIT state, and the next step is a JFR or allocation look at the insert path, not more build probes.
- `concurrent_*` use one database object from two Python threads. That is the common agent pattern, but it is not a documented guarantee of either package.
- The SIGINT child replaces the default handler by a Python function that raises `KeyboardInterrupt` after logging. If JPype or the native bindings install a C-level handler on a path I did not read, the child's behaviour could differ from a bare Ctrl-C in a shell.
- The CHECK thresholds (self-hit at least 0.95, 20 operations during the build) are mine, not from the engine's contract.
