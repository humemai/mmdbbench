# Tiervec native rung: rules T50 to T57 (pre-registered BEFORE the run)

Written 2026-11-08 22:36 KST (from `date`) as a section to append to `PREREGISTRATION.md` after the parent has read it; this file does not edit that file. No row tagged `own-vector-20261107-fix12` exists and nothing of the native rung has run or built when this is written. Files: `repros/own-vector-20261107/native-rung/` (`src/com/humemai/vec/NBench.java`, `build_native.sh`, `run_native_rung.sh`, `p0_smoke.sh`, `test_native_rung.sh`) and the scorer `research/own-vector-native-rung-20261108.py`. Derived from `research/tiervec-native-rung-DRAFT-20261108.md` with the parent's decisions applied; the differences from the draft are in the last block.

## The question

How does the tiervec native image compare with the JVM on the cells we already measure on the JVM (the T17 layout cells and the T13 p99 cells), and what does it cost or save for agent-memory use: process start to first query, and RSS idle and loaded at 10000 and 100000 vectors? Untimed lane (cores 8 to 11), descriptive (DECISIONS #240). A speed claim of 1.3x or more that is to be quoted outside the notes needs a timed A/B later; this rung decides what is worth timing.

## Decisions applied (the parent's, binding)

1. Library source: the tiervec repository at a pinned SHA, never the harness copies of `src/flat`, `src/graph`, `src/ivf`, `src/tier`. Proposed pin: `981b0b753374468b0f947a82baf9789e3456f795` (main at registration: "Filtered search: opt-in scan-first plan for a small allowed share (#57)", 2026-11-08 22:14 KST). `build_native.sh SHA` stages `src/main/java` and `src/main/resources` of that commit with `git archive` (a read of committed objects) and compiles NBench against them; the SHA and the sha256 of every compiled source are in `BUILD-RECORD.txt` and, as `tiervec@<sha>`, in the column `sources` of every row.
2. GraalVM: the local Community build `25.4.4.1.1` (`$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1`), its version in the column `graalvm` of every row and in the name of the build directory. The CI line `GraalVM Community 25.0.2` stays correctness evidence only.
3. sift128 first (stage 1). dbpedia768 (stage 2) only after the stage 1 report has been read and (a) T50 holds in every cell of sift128 and (b) P0 printed `simd=yes`. The gate is a file: `run_native_rung.sh dbpedia768` refuses unless `$BUILD_SCRATCH/own-vector-20261107/native-rung-stage2.go` exists, which the parent creates by hand after reading both.
4. The JVM arms use the same classes as the image arms: one `javac` of NBench and the pinned sources into `classes/` of the build directory; the images are built from those classes, the JVM arms run them.
5. Foreign CPU: the busy share of cores 8 to 11 over 3 s windows must be at most 0.05 before every process (wait up to 120 s, `waited` and `foreign` files per process); 5 fresh processes per arm and cell; REP-MAJOR order (outer loop the rep, the arm order rotated by one position per rep).
6. Untimed descriptive screen on cores 8 to 11 (see the question).
7. The figures for agent-memory use: process start to first query, idle and loaded RSS at 10000 and 100000 vectors, native against JVM (cell C3).

## State at registration: the JVM rows the native rows are read against (computed by script from the result files: `--reference`)

| dataset | layout | p50 us ef50 | p50 us ef100 |
|---|---|---|---|
| sift128 | T1-200 | 100.9 | 180.3 |
| sift128 | T2s-200 | 109.7 | 189.0 |
| sift128 | T1t-200 | 116.0 | 196.3 |
| dbpedia768 | T1-200 | 407.2 | 717.7 |
| dbpedia768 | T2s-200 | 482.9 | 800.0 |
| dbpedia768 | T1t-200 | 451.0 | 758.7 |

| dataset | arm | runs | loop q p99 us | quiet p99 us | ratio range | ins p99 us | build s |
|---|---|---|---|---|---|---|---|
| sift128 | c8t2000 | 5 | 1841 | 964 | 1.85 to 2.16 | 3.1 | 8.2 |
| sift128 | c2t500 | 5 | 2347 | 303 | 4.38 to 11.56 | 1.8 | 13.5 |
| dbpedia768 | c8t2000 | 5 | 5425 | 4350 | 1.23 to 1.25 | 7.1 | 47.7 |
| dbpedia768 | c2t500 | 5 | 4905 | 1397 | 3.28 to 3.73 | 7.7 | 64.9 |

`check-sources` output (the same tables recomputed and compared with the figures of the draft, and every bar below against its source): "check-sources: 12 T17 reference values and 4 T13 baselines equal the section's figures; ladder ratios [1.56, 1.5, 1.29, 1.31] (min 1.29, max 1.56 = the T51 acceptable bar); T17 bar 1.3x, T13 bar 2.0 with the 4-of-5 rule, NOT COMPARABLE bar 0.002 found in PREREGISTRATION.md; same-arm spread 1.052 and 1.053, T50 bar 0.10 = twice the larger rounded down; the BAR_HELD 0.05 and the 128 MB, 2.5 x persisted rule of J-Ssmall are registered choices without a source row"

## Arms (every row is one fresh process; the same NBench classes and arguments for every arm)

| arm | what | launch |
|---|---|---|
| `J-G1` | JVM, G1 (JDK 25 default), Vector API kernels: the JVM side | `jdk25/bin/java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx4g -cp classes com.humemai.vec.NBench` |
| `J-S` | as `J-G1` with `-XX:+UseSerialGC`: the collector of the image, to split collector from compilation | same, plus the flag |
| `J-Ssmall` | cold cells only: JVM, Serial GC, `-Xmx` = the larger of 128 MB and 2.5 times the persisted bytes of the cell | same, `-Xmx<small>m` |
| `N-V` | image with the Vector API kernels (the CI vector line) | `native-image -cp classes:<staged src/main/resources> --no-fallback --add-modules jdk.incubator.vector -H:+VectorAPISupport -J-Xmx5g -H:NumberOfThreads=2 -o nbench-vec com.humemai.vec.NBench`; run `nbench-vec -Xmx4g` |
| `N-S` | image with the scalar kernels (the CI scalar line, no module) | `native-image -cp classes --no-fallback -J-Xmx5g -H:NumberOfThreads=2 -o nbench-scalar com.humemai.vec.NBench`; run `nbench-scalar -Xmx4g` |
| `N-E` | image as the ENGINE builds today: the module added and the builder default for `-H:+VectorAPISupport`. `native/pom.xml` passes `--add-modules=jdk.incubator.vector` and no `VectorAPISupport` option; the draft's `N-S` (no module) is what the CI scalar job builds, not what the engine builds | as `N-V` without `-H:+VectorAPISupport` |
| `N-Vsmall` | cold cells only: `N-V` run with the same small `-Xmx` as `J-Ssmall` (the image takes `-Xmx` at run time) | `nbench-vec -Xmx<small>m` |

The resource flags `-J-Xmx5g -H:NumberOfThreads=2` are not code generation (as `native-image-smoke/build.sh`); `-O3` and `-march` are NOT passed (the CI lines pass neither; the default x86-64 level of this GraalVM already has AVX2 and FMA, and the laptop has no AVX-512, so the species is 256 bits in the JVM and in `NKernels`). The P0 toy of `native-image-smoke` (`-O3 -march=x86-64-v3`) therefore differs from the rung in those two flags; P0 here uses the CI lines. Builds run under `systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 timeout 900`; the build log must show no fallback image; `sha256` and size of every binary are in `BUILD-RECORD.txt`, and `run_native_rung.sh` recomputes them before the first process and passes the sha256 in every row.

## Cells

- C1 layout (the T17 decision cells): dataset in sift128 (stage 1) and dbpedia768 (stage 2), n = 100000, the layouts `T1-200` (`TD,sealEvery=100000`), `T2s-200` (`TD,sealEvery=98000,splitBeam=true`) and `T1t-200` (`TD,sealEvery=99500,noFinalSeal=true`) with `TD = tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0`; `NBench recall --sweep efSearch=20:50:100:200`, 1 warm-up pass and 3 measured passes of 1000 queries per ef. 5 processes per arm and layout, arms `J-G1 J-S N-V N-S N-E`.
- C2 p99: the T13 baselines `c8t2000` (default config) and `c2t500` (`maxSegments=2,mergeFan=2,tailLimit=500`); `NBench mixed-p99`: 300 turns x 20 inserts, 4 queries per turn, in-process quiet baseline of 3000 queries before the first insert and again after the settle, unpaced (as `Bench.mixed --p99 1`). Not in an image and therefore not run: trace files, GC logs, per-thread allocation (the T14 attribution); the figures are those of T13: quiet p99, loop p99, p99.9, max, fraction of loop queries above twice the quiet p99, insert p99. 5 processes per arm and cell, arms `J-G1 J-S N-V N-S N-E`.
- C3 cold start and footprint: n in 10000 and 100000, T1 layout, `TD`. One untimed JVM `NBench prep` per size builds the tier and `TieredIndex.checkpoint(dir)`s it (directory per SHA, reused). Then per rep, arm and size TWO fresh processes: `cold --exitAfterFirst 1` (open, first query, row, exit: the start times) and `cold --exitAfterFirst 0` (open, first query, 2 s idle, 3 passes of the queries: idle and loaded RSS). Arms `J-G1 J-S J-Ssmall N-V N-S N-E N-Vsmall`. The cold processes run under `taskset` and `timeout` only (no `systemd-run` scope: its setup time would sit inside the start time); no GC is induced, so RSS is the footprint of a process as it sits. Ground truth at n = 10000 is made by `NBench gt` on the JVM when the cache lacks it (scalar brute force, ties to the lower row, same file format as `Bench gt`).

## Figures

Same column names as the JVM rows where one exists: `recall10`, `p50_us`, `p99_us`, `mean_us`, `build_s`, `bytes_held_mb`, `rss_mb`, `rss_after_build_*`, `rss_after_sweep_*`, `rss_hwm_mb`, `q_p99_us`, `quiet_pre_p99_us`, `ins_p99_us`, `fresh_hit_rate`, `tier_*`, `cfg_*`; percentile = `sorted[ceil(p x n) - 1]`. New columns: `runtime` (`jvm` or `image`), `arm`, `rep`, `gc`, `heap_flags`, `heap_max_mb`, `graalvm`, `binary_mb`, `binary_sha256`, `sources`, `kernels_vector`, `kernels_native`, `kernels_jvm`, `kernels_lanes`, `nk_init`, `kernels_reason`, `gt_crc32`, `vmhwm_mb`, `ratio_p99`, `q_above2x_frac`, `loop_adds`; cold rows: `t_main_ms`, `t_open_ms`, `t_first_query_ms` (from the wrapper clock `date +%s%N` before the launch), `open_ms`, `first_query_us`, `rss_first_*`, `rss_idle_*`, `rss_loaded_*`, `persisted_bytes`; the wrapper writes `<label>.wrap.txt` (`t0_ns`, `t1_ns`, `rc`), from which the scorer computes `t_wrap_total_ms` of the exit-after-first process (shutdown included, `taskset` and `timeout` launch cost equal for every arm). The kernels line is a set of row columns, not only a log line.

## VOID rules (shown, left out of every verdict)

`cpus` not 4 (an image that does not honour the pin: `IMAGE_EXTRA_FLAGS=-XX:ActiveProcessorCount=4` goes into the run line and the test, and into `heap_flags`); the kernels line not the arm's (`N-V` and `N-Vsmall`: `kernels_vector` and `kernels_native` true, `kernels_lanes` 8, `nk_init` `buildtime`, runtime image; `N-S`: `kernels_vector` false; `N-E`: runtime image and a kernels line present, no expectation on its value; `J-*`: `kernels_jvm` true); a binary whose sha256 differs between the rows of one batch; ground truth `gt_crc32` differing from the `J-G1` rows of the dataset and size; `tier_failures` not 0; for C1 `tier_segmentSizes` and `tier_tailSize` not the layout (T17 rule); for C2 `loop_adds` not turns x inserts per turn (6000) or `fresh_hit_rate` below 1.000; for C3 `size` not n; a recall sweep without all four ef; foreign CPU on cores 8 to 11 (a non-empty `.foreign.txt`) or a missing sidecar; a process exit code other than 0; fewer than 5 valid processes in a decision cell is `incomplete`. A cell where the median recall of N-V and J-G1 differ by more than 0.002 at the same dataset, layout and ef is `NOT COMPARABLE` and left out of every ratio (the ladder rule).

## Thresholds and their sources (each asserted by `--check-sources`, which also recomputes the reference tables above)

| threshold | value | source |
|---|---|---|
| T50 regression bar | 10 percent | twice the 5 percent same-arm session spread (graph arm at ef 50: ladder table 125.4 and 452.7 us against T17 rows 119.2 and 429.8 us, ratios 1.052 and 1.053) |
| T51 parity bar | 1.30 | the T17 layout bar in `PREREGISTRATION.md` ("at most 1.3x") |
| T51 acceptable bar | 1.56 | the largest Java against hnswlib ratio of the ladder table (1.56, 1.50, 1.29, 1.31) |
| T52 bar and status rule | 2.0, 4 of 5 | T13 in `PREREGISTRATION.md` |
| NOT COMPARABLE | recall gap 0.002 | the ladder rule in `PREREGISTRATION.md` |
| bytes held equal | 5 percent | registered choice, no source row |
| J-Ssmall heap | larger of 128 MB and 2.5 x persisted bytes | registered choice, no source row; a JVM tuned for footprint also has `-Xss`, `-XX:TieredStopAtLevel=1` and CDS choices, left at defaults on purpose |
| P0 SIMD rule | R at least 2.0 and at least half the JVM control's R | registered choice, no source row: R = scalar twin time over `Kernels.dot` time at 768 dims in the `SPEED` line of the same job; 8 lanes bound R at about 8, below 1.5 the kernel is no faster than its scalar twin |

## P0 (prerequisite, its own queue line, `p0_smoke.sh`)

Builds the repo's own `NativeSmoke` from the pinned sources with the CI lines (vector image, scalar image, plus the engine-like image informationally) and runs `native-vector`, `native`, and the JVM controls `jvm-vector` and `jvm`, pinned to cores 8 to 11. It writes `P0-VERDICT.txt`: `simd=yes` when the vector image passed its own checks and R(native-vector) is at least 2.0 and at least half of R(jvm-vector); `simd=no` when it failed or R is below 1.5; else `simd=unclear`. It also records the builder default of `-H:+VectorAPISupport` (`native-image --expert-options-all`). Two decisions are read from it before the rung is queued: (1) if the engine-like image runs the Vector API as uncompiled lane loops (its R far below 1, "hundreds of times slower" in the toy's words), the `N-E` arm is removed from the arm tables of `run_native_rung.sh` and of the scorer together (`--check-wrapper` enforces that they agree) so that no process runs for hours; (2) the stage 2 gate above.

## Rules (descriptive, n = 5 processes per arm and cell; status words as T13: `above` = at least 4 of 5 valid runs above the threshold, `below` = at least 4 of 5 at or below, else `split`; ratios are ratios of medians of the valid processes, ranges are min to max)

- T50 (regression and validity). The VOID rules first. `J-G1` of NBench reproduces the T17 rows of the same layout within 10 percent in p50 at ef 50 and ef 100 (the reference rows above ran on the harness copies, so a miss points first at the source pin or at NBench); a cell outside is `DIFFERS FROM T17`, the pair is still read. T50 holds for a dataset when no cell DIFFERS and no decision cell is `incomplete`.
- T51 (query speed, C1; the claim). Per cell (layout, ef 50 or 100): q = median p50(`N-V`) over median p50(`J-G1`). `parity` when q is at most 1.30 in at least 4 of the 6 cells of the dataset; `acceptable` when q is at most 1.56 in all 6; else `slower`; fewer than 5 valid runs per arm in any cell is `incomplete`. A cell with overlapping min-to-max ranges of the two arms is printed as inconclusive and counted in the verdict line (the status word comes from the medians). The same arithmetic for `N-S` (what the CI scalar job builds), `N-E` (what the engine builds today) and `J-S` (the collector effect) over `J-G1` is reported with no bar. A claim of 1.3x or more needs the 5 processes (DECISIONS #240); a q between 0.77 and 1.30 that decides a statement gets 5 more processes per arm.
- T52 (p99 cells, C2). Per process the ratio loop p99 over quiet_pre p99 (T13); status against 2.0 per arm and cell. Native `above` while `J-S` is `below` means the behaviour of the image is not the collector alone. The absolute loop p99 of `N-V` over `J-G1` (paired by rep) is reported with its range. No pass or fail beyond the words: the ratio mixes maintenance and collector effects (T13 to T16).
- T53 (build). `build_s` of `N-V` over `J-G1` per C1 and C2 cell, medians and paired range, with `cfg_buildThreads` of both. No bar (no native build time was measured before; the image has no warm-up, the JVM has a JIT).
- T54 (memory). `bytes_held_mb` is index-reported and equal across arms; a difference over 5 percent is a finding in itself. RSS per arm and cell: C1 `rss_after_sweep_mb`, C2 `rss_after_loop_mb`, C3 `rss_idle_mb`, `rss_loaded_mb`, `vmhwm_mb`, with the ratios native over `J-G1` and over `J-Ssmall`. No bar: no native RSS exists yet.
- T55 (cold start). C3: `t_main_ms`, `t_open_ms`, `t_first_query_ms` and `t_wrap_total_ms` per arm and size, ratios native over `J-G1` and over `J-Ssmall`, with the range of the first-query times. No bar and no expectation is a source: the JVM boot and JIT time on this machine is in no existing row.
- T56 (collector control). For every C1 and C2 cell the report prints `J-S` next to `J-G1`; with x = ln(N-V / J-G1) and y = ln(J-S / J-G1) the difference of `N-V` is attributed to the collector when y has the sign of x and at least half its size, else to compilation or kernels. Arithmetic on medians, written in advance so it is not chosen after.
- T57 (verdict, computed by `own-vector-native-rung-20261108.py`, never typed). Per dataset: T50, T51 status of `N-V`, the T52 statuses, and the T53 to T56 tables; one line per cell, no overall pass.

## The reading in advance

1. `N-V` at parity: the native image runs the tiervec kernels as SIMD and the Vector API option is worth turning on in the engine's native build; the `N-E` row says whether the engine's flags already do it (if the builder default is on, `N-E` equals `N-V`) and the `N-S` row says what a build without the module loses. This holds only if P0 says `simd=yes`; if `N-V` is `slower` than 1.56 while the kernels line says native, the Vector API runs but is not compiled to vector instructions and the rung is read as "no" until the builder version changes.
2. `N-S` within 1.5x of `J-G1`: scalar is fine for agent memory and the build can stay without the module. More than 3x slower: the scalar penalty is the argument for the module and the option in the engine build. Between: a decision for the user (agent-memory query rates), not a rule.
3. The p99 ratio `above` 2.0 in both `J-G1` and `N-V` for `c2t500` (the JVM reference ratios above): maintenance, not the runtime, makes the tail, and the image does not change T16's conclusion. A native ratio far below the JVM's: the JIT or G1 contributed to the JVM tail (T56 splits the two).
4. Cold start: an image starts without class loading, JIT or CDS; a JVM pays them. The hypothesis (not a source) is a large ratio for the image at 10000 vectors and a smaller one at 100000, where the index load dominates. If the image does not win at 100000, the load path (`SegmentReader`, checksums) is the cost, and it is the same code on both.
5. RSS: the JVM idle RSS includes JIT, metaspace and a heap G1 does not return; the image has its image heap. If `N-V` loaded RSS is not below `J-Ssmall` loaded RSS, the advantage is a heap-sizing artefact and the sentence for agent memory becomes "equal when the JVM is sized like the image". `N-Vsmall` against `J-Ssmall` has the same `-Xmx`.

## What it does not claim

ARM (the image builds on arm64 in CI, not measured here), Windows, 1M vectors, concurrent queries, Oracle GraalVM (G1 and PGO exist there; not used), the ArcadeDB server image (the engine around the index; `N-E` copies only the engine's Vector API flags, not its image), a timed claim (this is the untimed lane), a JVM tuned for footprint beyond `-Xmx` and the collector, the T14 attribution (no trace, GC log or task log in an image), and any figure for dbpedia768 before stage 2 has run.

## Differences from the draft (so the parent can object)

- `NBench` is in the package `com.humemai.vec`, not `...harness`: the kernel switch (`Kernels.VECTOR`, `NATIVE_VECTOR`, `JVM_VECTOR`, `scalarReason`) is package-private, as for `NativeSmoke`. It has its own npy reader and ground-truth reader (the harness `Datasets` and `Vec` use the Vector API and regex; `Vec` has a species that an image would initialize at run time) and its own scalar normalization for cosine inserts, so the inserted vectors of dbpedia768 can differ from the harness's by float rounding of the norm; every arm uses the same code.
- Added arm `N-E` (the engine's flags) and `N-Vsmall`; C3 has two processes per rep and arm (start times and footprint); the arm order is rotated by rep (the draft fixed none).
- The cold cells run without a `systemd-run` scope. `-Xmx` in the images is passed at run time, and the images' Serial GC is the only collector of the Community edition.
- P0 uses the repo's `NativeSmoke` and the CI lines (the draft named the existing toy queue line, whose flags `-O3 -march=x86-64-v3` the rung does not use).
- Build and run are separate queue lines (the build makes the immutable directory of the SHA and GraalVM version; the test builds its own `-test-<time>` directory).
- Run-time estimate (ESTIMATE, not measured): the draft's rows for sift128 are C1 0.85 h, C2 0.51 h, C3 0.34 h, total 1.70 h (dbpedia768 6.22 h; 7.9 h in all). Two additions raise stage 1: `N-E` (as slow as `N-V` or as `N-S`, unknown until P0) and C3 with 7 arms and two processes per rep (about 140 processes of 10 to 15 s each), plus at least one 3 s quiet window before each of about 265 processes: about 2.5 h for sift128 stage 1, plus about 5 min for the build, 15 min for the test and 10 min for P0.
