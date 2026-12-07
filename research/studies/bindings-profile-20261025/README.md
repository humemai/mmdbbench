# bindings-profile-20261025: where does the wall go in the Python bindings (UNTIMED)

REMOVE WHEN: the report of this study is folded into `../../BACKLOG-bindings.md` and every STUDY flag has a backlog row.

Purpose: find the performance gaps of the ArcadeDB Python bindings that nobody has guessed yet, on BOTH wheels, by profiling seven representative workloads and splitting each wall into crossing/transport, engine, GC and JIT. The desk inventory (`../../BACKLOG-bindings.md`, evidence in `desk/`) lists the gaps that reading the code and the old studies can find; this script finds the rest.

Nothing here is a speed claim. The shares are directions. Any claim that a change is faster goes through `tools/ab.py` (the timed pair, cores 6,7, night lock). This run only ever uses cores 8-15 through `tools/quiet_build.sh`.

## The hot-spot rule (written 2026-10-25, BEFORE any run at size small or full)

A finding in `REPORT.md` becomes a study (a backlog row "untried" with a cheap probe, then an `ab.py` study) only if ALL of these hold. `summarize.py` encodes the thresholds as constants `T_*`; change this text and the constants together or not at all.

1. Size. It was measured at `SIZE=small` or `SIZE=full`. A `tiny` run (the smoke) checks the plumbing only: JIT, warm-up and sampling noise dominate it.
2. Share. It reaches its threshold:
   - GC: pauses are 10% or more of the summed phase wall (from `-Xlog:gc` on the JVM wheel, `-XX:+PrintGC` on the native wheel).
   - Crossing/transport, JVM wheel (async-profiler): the categories `python-jpype` plus `java-glue` are 15% or more of the CPU samples of the Python-driven threads.
   - Crossing/transport, native wheel: `args + json parse + reply + python/ctypes residual` of the `arcadedb_n_diag` timers is 15% or more of the wall of the exec phases, or `org.humemai.nativelib.*` frames are 15% or more of the Java sampler's self frames.
   - Python-side glue (cProfile): `bindings-python + json + numpy + jpype-python` is 10% or more of the profiled `tottime`.
   - Warm-up: JIT compiler threads are 30% or more of all CPU samples (a startup lever; the AOT studies are the prior art).
   - Engine: one engine leaf frame is 5% or more of the Python-driven CPU samples, with the engine category at 50% or more. This is an upstream performance candidate, NOT a bindings row.
3. Agreement. Two different instruments flag the same (workload, wheel, kind) = STUDY. One instrument alone = WATCH: rerun that one workload (`WLS=<it>`) and require the flag again, or look at it with the other instrument at `SIZE=small`, before spending a study. A GC flag and a failed workload count as STUDY on their own (the GC log is exact; a failure is a robustness finding).
4. Ceiling. At 10% share the best case of removing the whole share is 1/(1-0.10), about 1.11x. Below 10% an `ab.py` study (estimated 0.75-1.5 h, `../jpype-glue-ab-laptop-20261023/README.md`) cannot pay for its laptop-hours. The share must also name code we control (bindings Python, Java glue, build flags, defaults).
5. Not answered. Look in the "answered" table of the backlog first. A finding that an old study already answered is listed there, not studied again.

What does NOT count: boundary rows of cProfile alone (`jpype-boundary`, `ctypes-boundary` include the time spent on the other side of the call); sampler frames from a `tiny` run; any engine-internal frame as a bindings finding.

## Amendment 2026-10-25 (after the first full run, before any study was decided from it)

The first full run showed three flags that the data cannot support, so the screen was changed (thresholds unchanged): (1) the cProfile `bindings-python` tottime includes the time of the Java or native call that the function makes (JPype and ctypes calls are not separate entries), so it was 70-97% everywhere and decided nothing: it is shown, not counted, and the Python-side flag counts `json + numpy + jpype-python`; (2) the native `reply` timer holds the engine work of lazy result sets (Cypher and `vectorNeighbors` run inside it: 60% and 93% of the phase), so the native transport flag counts `args + json parse + python/ctypes residual` only, and skips phases whose residual is negative (the counters race across threads, backlog N-14); (3) the engine-leaf flag divided samples of all threads by the samples of the Python-driven threads (it printed 825.9%) and counted a bare library path as a frame: it now counts the Python-driven threads on both sides and skips `.so` leaves. `findings_table.py` adds the finer split of the calling thread's CPU (JNI, lock/futex, Python cyclic GC, JPype C++).

## Instruments and their limits

| wheel | instrument | what it gives | limit |
|---|---|---|---|
| JVM | async-profiler 4.6, `-agentpath`, `event=ctimer` 10 ms, per thread, collapsed stacks (already downloaded at `~/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64`, nothing installed) | CPU by category: engine, java-glue (`com/arcadedb/python/*`), python-jpype (CPython and JPype C frames), jvm-lib, GC threads, JIT threads | CPU, not wall; the Python-driven threads are `main` and `Thread*` |
| JVM | `-Xlog:gc:file=` | GC pauses, counts, max pause | pauses only (concurrent G1 work is in the sample categories) |
| native | `arcadedb_n_diag` `exec_timers_ns` (args, json parse, engine, reply), snapshot before/after each phase | exact split of exec/cmd calls; the rest of the wall is the Python + ctypes residual | counts successful exec/cmd calls only: `next`, `tx`, `insert_rows`, `insert_cols`, `exec_many` are invisible (backlog N-14: plain longs, undercount with threads, so decompose single-threaded) |
| native | `ARCADEDB_NATIVE_SAMPLE=<ms>` Java sampler, dumped through `arcadedb_n_sample_dump` | top Java frames of the isolate (glue vs engine) | `Thread.getAllStackTraces`: safepoint-biased, perturbs the run: separate process, shares only |
| native | `-XX:+PrintGC -XX:+VerboseGC` | GC pauses, counts | |
| both | cProfile (separate process; the data-generation steps are excluded) | Python-side functions and the boundary calls | boundary rows include the other side's time; adds overhead, so wall is not read from this pass |
| native | `perf record -g` | not available: `perf` is installed but `kernel.perf_event_paranoid=4` forbids it for a user. The sysctl is NOT changed. The script switches the pass on by itself if the value is 1 or lower. | |
| JVM | JFR | not available: the bundled JRE has no `jdk.jfr` (trimmed in #452). The system JDK 25 has it but is not the wheel's runtime. | async-profiler replaces it |

## Workloads (`profile_workloads.py`)

`ingest_docs` (insert_many, 32-d vectors in rows, UNIQUE index), `ingest_graph` (GraphBatch), `ingest_vectors` (insert_many into an LSM_VECTOR cosine index, then the first search = lazy graph build), `lookups` (lookup_by_key, SELECT by id with `.first()`, index range scans of 1000 rows), `cypher_2hop` (count form and row form), `vector_search` (vectorNeighbors, `res` form and `expand()` form), `mixed` (3 readers + 1 writer thread), `coldstart` (a fresh process: import, open DB, first and second query, close). Sizes in the `SIZES` table of the driver. The read workloads open the databases that the ingest workloads of the same wheel built; the script runs the ingest workloads first in every pass.

Both wheels use the same engine version (26.10.2) by default: the JVM release wheel and the native dev1 image. The JVM default PREDATES #490 (AOT), #494 (signals) and #496 (float-vector bridge); for the current main run `JVM_WHEEL=<a current-main cp312 wheel>`. Heap is an explicit `-Xmx4g` on both wheels (so the result does not depend on the cgroup the job runs in).

## Launch

Smoke (tiny; it ran 19 processes in 28 s on 2026-10-25, nothing of it is evidence):

```
cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench && \
HEAVY_CPUS=8-15 NEED_GB=3 SMOKE=1 tools/quiet_build.sh repros/bindings-profile-20261025/run_profile.sh
```

Calibration run (recommended first; ESTIMATE, not measured: about a fifth of the data of `full`, about 10-15 min, NEED_GB 6):

```
HEAVY_CPUS=8-15 NEED_GB=6 SIZE=small tools/quiet_build.sh repros/bindings-profile-20261025/run_profile.sh
```

Full run (ESTIMATE, not measured: about 40 processes, 35-60 min; the 1M-row ingests, the 60 s mixed window and the three native passes dominate; NEED_GB 9 = 4g heap + runtime + the Python side holding one 100k-row slice of dict rows; JOB_MEM_GB defaults to 10):

```
cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench && \
HEAVY_CPUS=8-15 NEED_GB=9 tools/quiet_build.sh repros/bindings-profile-20261025/run_profile.sh
```

The runtime estimates come from reading the old studies (1M-row loads take tens of seconds, a 50k x 128-d graph build about a minute) and from the smoke's process count, not from a measurement at size. Replace them with the calibration run's wall times.

Output: `out-<size>/REPORT.md` (per workload and wheel: phase table, GC share, category shares from each instrument, top frames, and the hot-spot screen at the end), the raw `*.json`, `*.collapsed`, `*.prof`, `*.sample.json`, `*.gc.log`, `*.out`, and `WHEELS.sha256`. `summarize.py OUTDIR` regenerates the report. The script exits nonzero if any process produced no `RESULT_JSON`, and stops after two failures in a row.

On a CI runner (ARM or macOS sanity run, see backlog C-05): `UVOFF="" JVM_WHEEL=... NATIVE_WHEEL=... SMOKE=1 bash run_profile.sh`. async-profiler is skipped when its `.so` is missing; CI timings are noise and are never evidence, only crashes and shares are.

## After the run

1. Read the screen at the end of `REPORT.md`. For each STUDY, add a backlog row (status "untried") with the evidence line (report path + the numbers) and a cheap untimed probe.
2. For each WATCH, rerun that workload once, or run the other instrument at `small`.
3. Engine-leaf flags go to the upstream-candidate list of the backlog (drafts only; the parent files).
4. Fold the run into `../../DECISIONS.md` only when a backlog row is decided; remove this folder when the rows exist.

## Files

`run_profile.sh` (driver of processes), `profile_workloads.py` (one workload per process), `summarize.py` (report), `parity/` (insert_many into a vertex type on both wheels, finding P-01), `desk/` (the four desk audits that back the backlog rows).
