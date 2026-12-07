<!-- REMOVE WHEN: datastax/jvector#771 is closed and the figures of this study are posted there (or the reply is dropped). -->
# jv771-main: native against Panama on jvector main, AVX2 laptop (2026-12-01)

Question: on [datastax/jvector#771](https://github.com/datastax/jvector/issues/771) (comment 7304860302, 2026-12-01) a maintainer says current main's native provider is on par with Panama for index construction and search latency/QPS (measured on AVX-512) and asks for a confirmation. This study asks the same on AVX2 (Core Ultra X9 388H, two E-cores). Nothing is posted from here without a read of the result.

## Arms

| arm | jar | forced provider (`-Djvector.vectorization_provider`) | role |
|---|---|---|---|
| A | main `1d3995ba1b` (`4.1.0-rc.2-SNAPSHOT`) | `panama` | base |
| B | main `1d3995ba1b` | `native` | the claim |
| C | 4.0.2 from Maven Central | `native` | the known-bad reference |
| Z | as A | `panama` | A/A control |

Every JVM prints a `PROV` line: provider class, vector class, Highway tier, jar, and every `libjvector*` library with code mapped (`/proc/self/maps`), with the SHA-256 of the jar's library when the mapped code equals it byte for byte (`/proc/self/mem`; 4.0.2 deletes the extracted file right after loading, so the file itself cannot be hashed). `study.py` stops the study (exit 4) unless the line matches the arm: Panama maps no library; native maps exactly one, with the sum of the library of its own jar, tier avx2. Main's library is built from the pinned commit by upstream's `build_native_lib.sh` (run by Maven) in a container (GCC 13, Ubuntu 24.04, the release compiler of 4.0.2); `BUILD-INFO.txt` has the toolchain and both sums.

Main changes since 4.0.2 that these figures cover: `7c68a24077` (#836, native call overhead on small vectors) and `7e7d02b7fb` (#819, bulk neighbour scoring in builds and exact search; the Panama provider scores four per pass, the native provider loops over single-pair calls, so #819 can move the two arms differently).

## Workloads

| workload | program | settings | figures |
|---|---|---|---|
| `b128` | `JvBench` = `JvRepro` of the issue body plus search | first 100,000 SIFT1M vectors, M 32, beamWidth 100, overflow 1.2, alpha 1.2, hierarchy, EUCLIDEAN, no PQ; `-Xmx2g -XX:+UseCompactObjectHeaders` | build s; search p50 us (1 thread); QPS (2 threads); recall@10 (guard) |
| `jmh` | `NativeDistanceBenchmark` of the 10-22 and 11-03 runs | `-f 1 -wi 3 -w 2s -i 5 -r 2s`, `-Xmx1g`, default object headers (as then) | ns/call of dotProduct and squareL2 at 128, 768, 1536 |
| `b768` | `JvBench` | 30,000 seeded clustered 768-d vectors (`prepare.py`), same builder settings and JVM flags as `b128` | as `b128` |

The build timer is the one of `JvRepro` and stops before any search code runs. Search: topK 10, efSearch 100, exact scores; one warm-up pass, then 2 timed passes of 10,000 queries (128-d) or 2,000 (768-d). Each arm searches the graph it built itself, so a search figure compares provider and graph together; the recall guard bounds the graph part.

Differences from the earlier runs: JDK 25.0.5+8 (then 25.0.4+7), run on the host (then in a container); both workloads on two E-cores (6, 7) of this laptop (the JMH table was measured there, the `JvRepro` table of the issue body on a P-core pair of an i9-12900HK, so its 1.245 is not a baseline here); the provider is forced by property in every arm; 768-d is jvector alone on synthetic data (the issue's 768-d row was ArcadeDB); the noise rule ignores foreign CPU on the owner's cores 0-3 (rule 4).

## Rules (written before any timed run)

| # | rule |
|---|---|
| 1 | A unit is one round of one workload: four runs, back to back. Orders in turn: `ABCZ ZCBA BZAC CAZB CBAZ ZABC AZBC CBZA BACZ ZCAB`; each order is followed by its reverse. |
| 2 | Rounds 0..`JV_ROUNDS`; round 0 is dropped. While a workload has a comparison with fewer than `JV_WANT` (7, `ab.py`'s own minimum) clean pairs, two more rounds of it, up to `JV_MAXR`. No unit starts that is not expected to end within `JV_DEADLINE_H` (3.0 h) of the launch. |
| 3 | Gate before each run: a pause of 20 s, then wait until the package is at most 70 C, 120 s in all (then the run starts anyway). |
| 4 | Pairs are scored by `ab.py` (the lab's `tools/ab.py`, copied): ratio per round, median of the ratios, bootstrap 95% interval. A pair is dropped when its two runs start more than 5 C apart, differ by more than 1 point in the share of their wall time spent core-throttled, or either overlapped other benchmark load or a noisy sample of the laptop's noise log (noisy = camera or microphone open, a sleep, or more than half a core of foreign CPU on a core group other than the owner's cores 0-3; the sampler's own flag also counts cores 0-3, where the editor and browser are confined during timed runs, and is kept as `noisy_sampler`); any overlap with a second timed job makes the figure not read. Package throttle time is recorded per run, not a rule. |
| 5 | Every ratio is time-like (QPS inverted): above 1 means the first-named arm is slower. Comparisons: B/A (claim), B/C (change since 4.0.2), C/A (reference), Z/A (control). |
| 6 | A figure is read only if Z/A has at least 7 clean pairs and its interval holds 1.0 or lies within [0.97, 1.03]. A comparison is read only if it has at least 7 clean pairs, and, for a search figure, the median recall of its two arms differs by at most 0.005. Otherwise `NOT READ`. |
| 7 | Label of a read ratio with interval [lo, hi]: `ON PAR` if lo >= 0.95 and hi <= 1.05; `FASTER` if hi < 0.95; `SLOWER` if lo > 1.05; else `INCONCLUSIVE` (report the interval). |
| 8 | Outcome, over the six build and search figures of B/A: any `SLOWER` = `NOT CONFIRMED`; else any `NOT READ` = `INCOMPLETE`; else any `INCONCLUSIVE` = `OPEN`; else `CONFIRMED`. The six JMH figures are reported per call beside it and do not decide the outcome: the maintainer's claim is about construction and latency/QPS. |
| 9 | Reference check: the 4.0.2 gap counts as reproduced when the lower end of C/A is above 1.05 (build 128-d; squareL2 128 beside it). A `CONFIRMED` without it on the build is written as weak. C/A mixes native 4.0.2 with every Panama change on main: it is not a rerun of the 4.0.2-against-4.0.2 ratio. |
| 10 | No correction for the number of figures. One unchanged rerun (`OUT=main-r2`) is allowed when the outcome is `INCOMPLETE`; nothing is combined across runs. Any change of a pin, size or rule is a new study. |

## Run

- The laptop's Worker starts it here as `bash ./run_ab.sh` with `OUT=main` (`smoke` and `main-r2` are the other labels), lane `compare1` (cores 6,7), no cell class, `memory_gb` 4, issue `datastax/jvector#771`. It takes `~/build-scratch/laptop-timed.lock` exclusively, refuses if another lane or job is busy (exit 6) or it is not confined to 2 cpus (exit 5), checks `SHA256SUMS` and `artifacts.sha256` (exit 2) and needs the noise sampler. Start `bench/confine_while_timed.sh start` before queueing, so that the desktop stays on cores 0-3 (`env.txt` records the unit's state; the study neither starts nor stops it). Core and package throttle counters go to `<out>/env.txt` at start and end. Resumable: finished units are kept.
- Results: `<out>/analysis.txt` (tables, labels, outcome), `<out>/runs/`, `<out>/ab/` (the rows and `ab.py` output of every figure), `<out>/noise-window.jsonl`.
- Build and pins: `flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash pin.sh` (never while a timed study runs). Everything lives in `~/build-scratch/jv771`.
- Dry run: the same wrapper around `env JV_DRYRUN=1 JV_OUT_ROOT=<dir> OUT=smoke taskset -c 12,13 bash run_ab.sh` (smoke sizes, no lane, no gate, no result).

## Set-up checks before queueing (2026-12-01, nothing here is a result)

- Dry run through the build wrapper on cores 12,13 (`run_ab.sh`, smoke sizes, 12 runs): passed. Every JVM's `PROV` line matched its arm, the 4.0.2 and main libraries included, Highway tier avx2.
- One full-size run of arm B per build workload on the same cores, for time and memory only (not kept).
- The round loop, `ab.py` pair rules and rule table were driven end to end with made-up runs (no JVM): an injected 1.2 ratio read as `SLOWER`, a noisy sample on cores 4-7 and a 14 C start difference dropped their pairs, noise on cores 0-3 did not.
- Not exercised: a start by the Worker in the lane (lane confinement, lane check, timed lock, temperature gate).

## Time and memory

- Expected about 3 h of timed running; at most 3.0 h by the deadline rule (no unit starts that is not expected to end in time), plus the final scoring (about a minute) and, at the start, up to 30 minutes of waiting for the timed lock.
- Model (estimates, not a measurement of the study): per round about 17 min (build 128-d about 4 min, JMH about 7 min, build 768-d about 1.5 min, 12 gate pauses about 5 min), so the deadline probably ends the study around round 9 or 10 (9 or 10 measured rounds; 7 clean pairs needed). A slower gate (a busy desktop) means fewer rounds. Extension rounds fit only if the runs are faster than modelled.
- Memory: one JVM at a time, `-Xmx2g`; the largest max RSS of a full-size 128-d run was about 0.5 GB in the set-up run, so `memory_gb` 4 (the lane's cap) is ample.
