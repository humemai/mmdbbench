<!-- REMOVE WHEN: the result is folded into the upstream issue about buildVectorGraphNow() or the question is dropped. PREPARED 2026-11-02 by an agent. NOT RUN: written and syntax-checked (bash -n) only, never compiled. -->
# buildVectorGraphNow() blocks every search on the index while inserts continue (Java repro, 2026-11-02)

Engine API only, no Python. It reproduces the finding of the Python probes (`../build-graph-now-probes-20261102/probe.py`, `concurrent_query` and `concurrent_insert`, both packages, GIL released): a search started during `LSMVectorIndex.buildVectorGraphNow()` returned only when the build ended (19.0 s and 16.3 s builds at 10,000 x 768-d COSINE), inserts in another thread ran normally, and the automatic asynchronous rebuild did not block searches.

## What it does

One JVM, `ExplicitBuildBlocksSearch DBDIR [N=20000] [DIM=128]`. Document type `V` (`id` LONG, `vec` ARRAY_OF_FLOATS, one bucket), `CREATE INDEX ON V (vec) LSM_VECTOR METADATA {"dimensions": DIM, "similarity": "COSINE"}`, N random unit vectors, first graph build untimed.

1. Baseline: 200 searches (k = 10, efSearch = 100; 50 warm-up searches before them) alone in their own thread, then 200 inserts alone. p50, p99, max.
2. Explicit: thread A calls `buildVectorGraphNow()` on the bucket index (`TypeIndex.getIndexesOnBuckets()[0]`), timed. Thread B searches in a loop and thread C inserts (one transaction per row) in a loop, both started 0.5 s before the build and stopped when it returns. For each of B and C: operations completed inside the build window, the longest single operation that overlapped the window, latency of the completed ones, errors, short results.
3. Automatic: a settle build with nothing running, then enough inserts to pass `effectiveMutationsThreshold` (read from `getStats()`, threshold plus 100) with no search, then B and C start. B's first search is what starts the asynchronous rebuild (`rebuildGraphBeforeSearch` in `searchNeighbors`); a monitor thread polls `getStats().asyncRebuildInProgress` every 10 ms and marks the first window in which it is 1. Same numbers as phase 2 for that window. The run then waits until the index is idle (a rebuild can chain into another one) and checks that `countType("V")` equals the loaded plus inserted rows.

Source reading (engine at 195354fd74, `LSMVectorIndex.java`): `buildVectorGraphNow(callback)` (line 3182) sets `graphState = LOADING` and builds under `graphBuildLock`; `searchNeighbors` calls `ensureGraphAvailable`, which waits on that lock while `graphNotYetMaterialised()` (line 1978: `graphState == LOADING`) is true. The asynchronous path (`startAsyncGraphRebuild`, line ~5850) runs on its own daemon thread and keeps the old graph searchable. That is the expected mechanism, not something the program asserts.

## Output

Plain lines, extracted with `grep -aoE "(CHECK|OBS|RESULT) .*"`:

- `RESULT engine <version> <buildNumber> java <version>` first, `RESULT fails=N` last (exactly one of each).
- `OBS ...`: every number (build seconds, window seconds, completed counts, longest overlapping operation, p50/p99/max, stats snapshots).
- `CHECK ok|FAIL name: detail`. A FAIL is an observation, not a harness error: `search_progresses_during_explicit_build` fails when fewer than 20 searches completed in the window or one search overlapped more than half of it. The same two tests apply to inserts and to the asynchronous window. Other checks: baseline ran, build long enough to observe (at least 2 s), no exception, rebuild started by the search, index idle at the end, row count.

Expected on a build that has the defect (from the Python probes, not from this program): `CHECK FAIL search_progresses_during_explicit_build` with a handful of searches and a longest search close to the build time, `CHECK ok insert_progresses_during_explicit_build` with thousands of inserts, `CHECK ok search_progresses_during_async_rebuild`, so `RESULT fails=1`. `fails=0` would mean the block is gone (for example after an upstream fix).

## Run

```
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/vector-explicit-build-blocks-search-20261102 && ./run.sh > ~/build-scratch/vector-explicit-build-blocks-search-20261102.out 2>&1
```

Docker `eclipse-temurin:21-jdk` and `:25-jdk` in turn, `--cpuset-cpus 14,15 -m 4g`, `-Xmx2g`, `--user $(id -u):$(id -g)`, jars read-only from `~/build-scratch/jars-195354fd74/arcadedb-lib` (upstream main 195354fd74528a9bf874cda6d79bb015ab703a60, CI-built; `run.sh` refuses jars whose `BUILD-INFO.txt` does not name that commit). `N` and `DIM` override the size (`N=20000 DIM=128` by default). The graph build uses one thread on two cores (the engine takes cores minus one), so the build takes seconds on the low-power cores 14,15.

Output in `~/build-scratch/vector-explicit-build-blocks-search-20261102/`: `jdk21.txt`, `jdk25.txt` (the marker lines), `jdk21.log`, `jdk25.log` (raw), `jdk*-container.log`, `buildinfo`. `run.sh` exits 1 when a JDK has no single `RESULT fails=` line or javac fails; it exits 0 for any `fails=N`.

Expected run time: about 5 to 10 minutes per JDK (load and first build about 10 s, explicit build and its settle build about 10 s each, the inserts of the loaded phases add rows and so lengthen the later builds, the asynchronous rebuild and its possible chained rebuild up to a minute), 10 to 20 minutes for both. Memory: one JVM at a time, 2 GB heap, 4 GB container.

## Not decided here

- Single run per JDK, one process each: the figures are observations of the stall, not timings of record. The stall is a qualitative effect (a search that returns only at the end of the build), so repetition is not needed to see it; a latency claim would need `ab.py`.
- The program has not been compiled. If javac fails, `run.sh` prints the error and exits 1.
- If `graphState` is not MUTABLE when the trigger threads start (the fill inserts should promote it), the asynchronous rebuild may not start and `CHECK FAIL async_rebuild_started_by_search` says so with the stats in the `OBS stats=after_fill_before_trigger` line.
