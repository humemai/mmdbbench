<!-- REMOVE WHEN: the study is scored (results/score.txt) and its verdict is folded into DECISIONS #300 and the native-wheel analysis it feeds. PREPARED 2026-11-09 18:54 KST, NOT RUN: no cell has run, nothing was timed, nothing was built. -->
# Vector math provider of the dense index build, native wheel against JVM wheel (untimed screen, prepared 2026-11-09)

Question: the l3d dense cells of the paper campaign build their LSM_VECTOR index (the `index_s` part of `build_s`) 2.9 to 4.1 times slower on the native wheel than on the JVM wheel (DECISIONS #300; `research/native-vs-jvm-ingest-index-split-20261109.txt`: `index_s` 5190 s against 1768 s at `deep10m` with 96 dimensions, 511 s against 125 s at `small`; ingest is at parity or better on native). Is that a provider choice made by the wheel's glue, or does the gap sit in the engine's runtime (native image against HotSpot)?

THIS IS A SCREEN, NOT A BENCHMARK. It runs untimed on cores 8-11, one fresh process per cell, at sizes where one build takes minutes. Its seconds are inputs of the decision rule below. No figure from it is a speed claim, goes on a benchmark page, or is quoted as a result outside the decision it feeds.

## Which provider each wheel picks (read from source, not measured)

| piece | what it does |
|---|---|
| jvector `VectorizationProvider.lookup` | the system property `jvector.vectorization_provider` accepts `default` (scalar), `panama` and `native` (case-insensitive); any other value throws `IllegalArgumentException: Unknown vectorization provider`. Unset: on Java 22 or later it tries the native (Highway, FFM) provider unless `jvector.enable_native_vectorization` is false, else Panama when `jdk.incubator.vector` is readable, else scalar. |
| engine `VectorApiSupport.configureJVectorProvider` | in a native image it forces `default` (scalar) unless the property is already set (ArcadeData/arcadedb#10072: Panama in a native image runs the incubator's pure-Java fallback, 178 s against 6.5 s for 20k x 384). It sets `jvector.enable_native_vectorization` to the setting `arcadedb.vectorIndex.nativeVectorization`, which is off by default, so on a JVM jvector lands on Panama. |
| native wheel glue, `_default_vector_provider` (`src/arcadedb/_native/lib.py`) | sets `ARCADEDB_VECTOR_PROVIDER=native` when `libjvector-<arch>.so` sits next to the engine library and the user set nothing; `ArcadeNative` copies the variable into the property before the engine runs. Measured in issue #153 at 768 and 1536 dimensions (faster) and 128 (same build, slower queries). 96 dimensions was not measured. |
| JVM wheel | `jvm.py` adds `--add-modules=jdk.incubator.vector`; the shipped jvector jar has no native provider, so jvector picks Panama. A user can force another one with `-Djvector.vectorization_provider=` in `ARCADEDB_JVM_ARGS`. |

So the two wheels run different distance kernels by default: Highway (native) against Panama (JVM). The screen separates that from everything else.

## Arms

A cell is one fresh process. The provider each process actually used is read back after the build from the engine's own holder (`VectorApiSupport.jvectorProvider()`, through `lib.diag()` on the native wheel and JPype on the JVM wheel), and an arm whose provider class is not the one its name says is `WRONG_PROVIDER` (excluded).

| arm | wheel | setting | provider class it must report |
|---|---|---|---|
| `N-dflt` | native | `ARCADEDB_VECTOR_PROVIDER` unset (the wheel's own default) | `NativeVectorizationProvider` (Highway) |
| `N-scalar` | native | `ARCADEDB_VECTOR_PROVIDER=default` | `DefaultVectorizationProvider` |
| `N-panama` | native | `ARCADEDB_VECTOR_PROVIDER=panama`, only when `diag()` reports `vector_module` true before the database is created; a refusal by jvector is recorded as `PROVIDER_REFUSED`, a missing module as `SKIPPED_NO_MODULE` | `PanamaVectorizationProvider` |
| `J-dflt` | JVM | nothing (jvector's own lookup) | `PanamaVectorizationProvider` |
| `J-scalar` | JVM | `ARCADEDB_JVM_ARGS` with `-Djvector.vectorization_provider=default` (control) | `DefaultVectorizationProvider` |

`N-panama` is expected to be very slow in a native image (#10072), so it has its own cell limit (600 s); a cell the limit kills is `CENSORED`, and the arm's remaining repetitions at that dimension are skipped (recorded in `<label>.skipped.txt`) and the arm counts as not faster. Every other cell has a 1800 s limit.

## Sizes (the lane's shape, smaller)

The lane's `small` tier is 1,000,000 vectors of 128 dimensions (`SCALE_DOCS`), `deep10m` is 9,990,000 of 96. Neither is run here. Two dimensions as ordered, at a size where one build takes minutes:

| dimension | vectors n | corpus (float32) | why this size |
|---|---|---|---|
| 96 (the `deep10m` width, where the gap is 2.9 times) | 300,000 | 115 MB | 30 percent of the lane's `small` tier |
| 768 (where #153 measured Highway as faster than scalar) | 100,000 | 307 MB | the lane's `tiny` tier |

COST ESTIMATE (not measured, scaled linearly in n times dimension from the `small` row of DECISIONS #300: JVM `index_s` 125 s, native 511 s at 1,000,000 x 128): at 96 x 300,000 JVM about 30 s and native about 120 s of `index_s`; at 768 x 100,000 JVM about 75 s and native about 300 s (or less where Highway helps). Per repetition: dimension 96 about 8 minutes without `N-panama`, dimension 768 about 18 minutes without it, plus at most 600 s per `N-panama` cell for the two cells that run before the arm is skipped. Whole study: ESTIMATE 1.5 to 2 hours, cap about 3 hours if cores 8-11 never get quiet (120 s wait per cell, 30 cells). Memory: heap `-Xmx4g` in both wheels, resident set under 6 GB: NEED_GB 4, JOB_MEM_GB 6, below the 8 GB heavy line, so the untimed lane on cores 8-11.

## What each cell does

The shape and the calls of `benchmarks/experiments/l3d_dense.py` `ArcadeEmbedded.build()` and `search()`, on data that are pure functions of the row number (`profile.py`: 256 cluster centres, blocks of 10,000 rows, one RNG stream per block, `float32`):

1. `CREATE VERTEX TYPE Article`, properties `vid INTEGER`, `embedding ARRAY_OF_FLOATS`, `CREATE INDEX ON Article (vid) UNIQUE_HASH`, then one `graph_batch(batch_size=10000, commit_every=10000, use_wal=True)` with 10,000 rows per `create_vertices`, each vector from `a.to_java_float_array`. Timer `ingest_s` spans the id index and the load, as the lane's.
2. `CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {dimensions, "similarity": "EUCLIDEAN", "maxConnections": 32, "beamWidth": 100, "storeVectorsInGraph": false, "addHierarchy": true}`, no quantization key, no `graphBuildCacheSize` (the engine's own default, auto). Timer `index_s`.
3. The lane's search statement, 200 queries, k 10, ef 100, on the same cell. The ids are compared with the exact answer, which `run.sh` computes once per (dimension, n) in float64 by brute force over all rows (`profile.py --make-gt`) and every cell checks against the stored queries.

Record per cell (`results/cells/<label>.json`): `ingest_s`, `index_s`, `query_s` (an input of nothing), `recall`, the provider the process used (`provider_class`, `util_support`, `isa`), the setting that was requested and the value in the process environment after the glue ran, `vector_module`, `dim`, `n`, `cpus` (CPUs the process may run on) and `runtime_cpus` (what the engine runtime sees), the heap and the graph build cache settings (the engine does not report the cache value it chose: the record states the engine default, the corpus size and the 25 percent of heap, which is the engine's documented auto policy), `VmHWM` after the build and at the end, the wheel version and the Java version.

Repetitions: 3, REP-MAJOR (outer loop is the repetition, then dimension, then the arms rotated by the repetition so no arm sits in a fixed slot). Cores 8-11 only, `nproc` asserted to be 4 by the script and the record (`cpus` and `runtime_cpus` must both be 4, else the cell is `VOID`), and before every cell `run.sh` waits for quiet (busy share of cores 8-11 over 3 s windows at most 0.05, up to 120 s; the pattern of `repros/bindings-readpath-profile-20261109/run.sh`); a nonempty `.foreign.txt` makes the cell `VOID`.

## Pinned inputs

Read from the released-pair result-transport study, not modified by it. `run.sh` checks both tree hashes at every start and stops on a mismatch.

| input | pin |
|---|---|
| native wheel tree | `~/build-scratch/result-transport-ab-pair-release-26.11.1/x/native`, `arcadedb-26.11.1`, tree hash `501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9` (ships `libjvector-x86_64.so`) |
| JVM wheel tree | `.../x/jvm`, `arcadedb-jvm-26.11.1`, tree hash `1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74` (bundled JRE 25.0.5 with `jdk.incubator.vector`) |
| tools | Python 3.12 through `uv run --no-project --offline --python 3.12 --with numpy==2.5.4` (and `--with JPype1==1.7.1` for the JVM wheel); one wheel tree first on `sys.path` (inserted by `profile.py`, which runs under `python -I`) |
| heap | `-Xmx4g` in both wheels: `ARCADEDB_NATIVE_ISOLATE_ARGS` (native, Serial GC) and `ARCADEDB_JVM_ARGS` (JVM, G1, the wheel's own GC choice) |
| cores | 8-11 only, `taskset -c 8-11` |

## Decision rule (written before any cell, 2026-11-09 18:54 KST)

Per (dimension, arm): the cells that are valid, their median `index_s`, and the repetition spread (minimum to maximum). A cell is excluded as `VOID` (cpus not 4, foreign load, a result file without a provider read-back), `FAILED`, or `WRONG_PROVIDER`; a cell the limit killed is `CENSORED` (its `index_s` is only known to be above the limit). An arm is `INVALID` at a dimension when its median `recall` differs from the median `recall` of `J-dflt` at that dimension by more than 0.01 (a faster provider that changes results is not a win), or when it has no valid cell; `INVALID` arms are excluded from both rules. When the reference `J-dflt` is itself invalid or missing at a dimension, every rule that needs it is `UNDECIDED`. An arm needs at least 2 valid cells to count. Both rules need `N-dflt`, `N-scalar` and `J-dflt` valid at 96 dimensions; `N-panama` is optional (absent, refused, censored or invalid, it simply cannot satisfy the first rule and is not within 1.5 times in the second). With any of the three missing the verdict is `UNDECIDED`.

- `PROVIDER-IS-THE-GAP` holds when, at 96 dimensions, a valid native provider arm X in {`N-scalar`, `N-panama`} has a median `index_s` at most 0.75 times that of `N-dflt` (at least 25 percent faster) and is beyond the repetition spread: the largest `index_s` of X is below the smallest `index_s` of `N-dflt`. A `CENSORED` arm cannot satisfy it.
- `GAP-IS-ENGINE-RUNTIME` holds when, at 96 dimensions, no valid native provider arm (`N-dflt`, `N-scalar`, `N-panama`) has a median `index_s` within 1.5 times that of `J-dflt` (median of the native arm at most 1.5 times the median of `J-dflt`).
- The verdict is `PROVIDER-IS-THE-GAP` when only the first holds, `GAP-IS-ENGINE-RUNTIME` when only the second holds, and `UNDECIDED` otherwise. When both hold (a provider helps by 25 percent but every native arm stays more than 1.5 times the JVM default) the verdict is `UNDECIDED` and `score.py` prints `BOTH HOLD` with the best native arm's ratio; when neither holds (no 25 percent gain, but some native arm within 1.5 times) it is `UNDECIDED`.

768 dimensions and the control `J-scalar` are reported with the same table and the same two rule statements as descriptive lines (`dimension decides?`), never as part of the verdict. If the verdict is `PROVIDER-IS-THE-GAP`, the next step is a timed A/B of the setting the winning arm names (a separate study, repetitions by `repetitions-scale-with-the-claim`); if `GAP-IS-ENGINE-RUNTIME`, an issue for the image build (profile of the graph build in the image against HotSpot), not a provider change.

## What this does not decide

The size of any gap in a timed sense (the screen is untimed; its medians feed the rule only), the queries' speed (`query_s` is recorded, nothing reads it), `deep10m` itself (96 dimensions at 300,000 vectors, not 9,990,000), the lane's 128 dimensions, the graph build cache against the heap at the lane's sizes (here the whole corpus fits 25 percent of the 4 GB heap in every cell, so cache eviction is not a variable), the server topology, and the JVM wheel with the native provider (not on its classpath).

## How to run

Queue lines `vector-provider-screen-test` and `vector-provider-screen` in `MEASURE-QUEUE.txt`. By hand: `bash test.sh` (static checks, `score.py --selftest`, `profile.py --selfcheck`, then `run.sh` in smoke mode), then `bash run.sh` (writes `results/`, refuses to start when `results/cells` is not empty). `score.py --results results` re-reads a finished run.
