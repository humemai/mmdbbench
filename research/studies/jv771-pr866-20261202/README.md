<!-- REMOVE WHEN: datastax/jvector#771 is closed and the figures of this study are posted there (or the reply is dropped). -->
# jv771-pr866: native bulk scoring (PR 866) against Panama on jvector, AVX2 laptop (2026-12-02)

Question: on [datastax/jvector#771](https://github.com/datastax/jvector/issues/771) the first study (`jv771-main-20261201`, comment 7311762729) found main's native provider 13 to 20 percent slower than Panama in search on this AVX2 laptop. The maintainer reproduced it and answered with [PR 866](https://github.com/datastax/jvector/pull/866) ("Score native bulk similarity two targets per downcall", head `e0caa8daa7`, one commit directly on main `1d3995ba1b`). This study asks whether native with the PR is level with Panama in build and search, and whether the first study's gap reproduces. Nothing is posted from here without a read of the result.

## Arms

| arm | jar | forced provider (`-Djvector.vectorization_provider`) | role |
|---|---|---|---|
| A | main `1d3995ba1b` (`4.1.0-rc.2-SNAPSHOT`) | `panama` | base |
| B | PR 866 head `e0caa8daa7` | `native` | the claim |
| C | main `1d3995ba1b` | `native` | the gap of the first study (reproduction) |
| Z | as A | `panama` | A/A control |

A, C and Z use the very jar of the first study (copied byte for byte, checked against that kit's sums), so C is the first study's arm B. B's jar is built here from the PR head by upstream's `build_native_lib.sh` (run by Maven) in the same container image (GCC 13, Ubuntu 24.04). The PR changes six files (a bulk JMH benchmark, `NativeVectorUtilSupport`, `NativeSimdOps`, the kernel list and kernels, a test); single-pair kernels and Panama are untouched, so B against C isolates the PR. Every JVM prints a `PROV` line (provider class, vector class, Highway tier, jar, every `libjvector*` library with code mapped, with the SHA-256 of the jar's library when the mapped code equals it); `study.py` stops the study (exit 4) unless the line matches the arm: Panama maps no library, native maps exactly one, with the sum of the library of its own jar, tier avx2. `BUILD-INFO.txt` has the toolchain and both sums.

## Workloads (the first study's, unchanged)

| workload | program | settings | figures |
|---|---|---|---|
| `b128` | `JvBench` = `JvRepro` of the issue body plus search | first 100,000 SIFT1M vectors, M 32, beamWidth 100, overflow 1.2, alpha 1.2, hierarchy, EUCLIDEAN, no PQ; `-Xmx2g -XX:+UseCompactObjectHeaders` | build s; search p50 us (1 thread); QPS (2 threads); recall@10 (guard) |
| `jmh` | `NativeDistanceBenchmark` | `-f 1 -wi 3 -w 2s -i 5 -r 2s`, `-Xmx1g`, default object headers | ns/call of dotProduct and squareL2 at 128, 768, 1536 |
| `b768` | `JvBench` | 30,000 seeded clustered 768-d vectors, same builder settings and JVM flags as `b128` | as `b128` |

Search: topK 10, efSearch 100, exact scores; one warm-up pass, then 2 timed passes of 10,000 queries (128-d) or 2,000 (768-d). Each arm searches the graph it built itself, so a search figure compares provider and graph together; the recall guard bounds the graph part. The JMH figures are single-pair calls: the PR is not expected to move them (a sanity check that the PR's library did not slow the single-pair kernels). Same JDK (Temurin 25.0.5+8, on the host), same two E-cores (6, 7) of the Core Ultra X9 388H, same data files as the first study.

## Rules (written before any timed run)

| # | rule |
|---|---|
| 1 | A unit is one round of one workload: four runs, back to back. Orders in turn: `ABCZ ZCBA BZAC CAZB CBAZ ZABC AZBC CBZA BACZ ZCAB`; each order is followed by its reverse. |
| 2 | Rounds 0..`JV_ROUNDS`; round 0 is dropped. While a workload has a comparison with fewer than `JV_WANT` (7, `ab.py`'s own minimum) clean pairs, two more rounds of it, up to `JV_MAXR`. No unit starts that is not expected to end within `JV_DEADLINE_H` (3.0 h) of the launch. |
| 3 | Gate before each run: a pause of 20 s, then wait until the package is at most 70 C, 120 s in all (then the run starts anyway). |
| 4 | Pairs are scored by `ab.py` (the lab's `tools/ab.py`, copied): ratio per round, median of the ratios, bootstrap 95% interval. A pair is dropped when its two runs start more than 5 C apart, differ by more than 1 point in the share of their wall time spent core-throttled, or either overlapped other benchmark load or a noisy sample of the laptop's noise log (noisy = camera or microphone open, a sleep, or more than half a core of foreign CPU on a core group other than the owner's cores 0-3; the sampler's own flag also counts cores 0-3, where the editor and browser are confined during timed runs, and is kept as `noisy_sampler`); any overlap with a second timed job makes the figure not read. Package throttle time is recorded per run, not a rule. |
| 5 | Every ratio is time-like (QPS inverted): above 1 means the first-named arm is slower. Comparisons: B/A (claim), B/C (change by the PR), C/A (reference: the first study's gap), Z/A (control). |
| 6 | A figure is read only if Z/A has at least 7 clean pairs and its interval holds 1.0 or lies within [0.97, 1.03]. A comparison is read only if it has at least 7 clean pairs, and, for a search figure, the median recall of its two arms differs by at most 0.005. Otherwise `NOT READ`. |
| 7 | Label of a read ratio with interval [lo, hi]: `ON PAR` if lo >= 0.95 and hi <= 1.05; `FASTER` if hi < 0.95; `SLOWER` if lo > 1.05; else `INCONCLUSIVE` (report the interval). |
| 8 | Outcome, over the six build and search figures of B/A: any `SLOWER` = `NOT ON PAR`; else any `NOT READ` = `INCOMPLETE`; else any `INCONCLUSIVE` = `OPEN`; else `ON PAR`. The six JMH figures are reported per call beside it and do not decide the outcome. |
| 9 | Reference check: the first study's gap counts as reproduced when the lower end of C/A is above 1.05 for search p50 128-d and search QPS 128-d (first study: 1.134 and 1.135). An `ON PAR` without it is written as weak. |
| 10 | No correction for the number of figures. One unchanged rerun (`OUT=main-r2`) is allowed when the outcome is `INCOMPLETE`; nothing is combined across runs, nor with the first study. Any change of a pin, size or rule is a new study. |

## Run

- The laptop's Worker starts it here as `bash ./run_ab.sh` with `OUT=main` (`smoke` and `main-r2` are the other labels), lane `compare1` (cores 6,7), no cell class, `memory_gb` 4, issue `datastax/jvector#771`. It takes `~/build-scratch/laptop-timed.lock` exclusively, refuses if another lane or job is busy (exit 6) or it is not confined to 2 cpus (exit 5), checks `SHA256SUMS` and `artifacts.sha256` (exit 2) and needs the noise sampler. The desktop must stay on cores 0-3 (`bench/confine_while_timed.sh`; `env.txt` records the unit's state; the study neither starts nor stops it). Core and package throttle counters go to `<out>/env.txt` at start and end. Resumable: finished units are kept.
- Results: `<out>/analysis.txt` (tables, labels, outcome), `<out>/runs/`, `<out>/ab/`, `<out>/noise-window.jsonl`.
- Build and pins: `flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash pin.sh` (never while a timed study runs). Everything lives in `~/build-scratch/jv771-pr866`; the first study's main jar, dependencies, data and JDK are copied from `~/build-scratch/jv771` and checked against its sums.
- Dry run: the same wrapper around `env JV_DRYRUN=1 JV_OUT_ROOT=<dir> OUT=smoke taskset -c 12,13 bash run_ab.sh` (smoke sizes, no lane, no gate, no result).
- Expected about 3 h of timed running (first study: 2.7 h), at most 3.0 h by the deadline rule.
