<!-- REMOVE WHEN: the native go/no-go is decided and recorded in DECISIONS; fold the numbers there. No number in this folder goes into public docs. -->
# Native preview vs JVM wheel at big heaps and many threads (2026-10-22)

Question: the native image (GraalVM CE 25.4.4.1.1, `-O2`, `-march=compatibility`, Serial GC, no PGO) was only ever measured small, in one process, on 2 cores (`../native-spike-20261021/REPORT-8.md`). Does it fall behind the JVM wheel (G1) at an 8 GB heap, 5-10M rows plus a 1M-vector index, and 1/4/8 client threads?

Both wheels are the 26.10.2 release: native `arcadedb_embedded_native-26.10.2.dev0` (`import arcadedb_native`), JVM `arcadedb_embedded-26.10.2` (JPype 1.7.1, bundled JRE, default G1).

## What GraalVM CE allows (from GraalVM's own docs, read 2026-10-22)
Source A: https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/MemoryManagement/ . Source B: https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/ .
- Serial GC is the default and, in CE, the only collector: A: "The Serial GC is the default GC in GraalVM Native Image." and "the Serial GC is a simple (non-parallel, non-concurrent) stop and copy GC." G1: "Oracle GraalVM also provides the Garbage-First (G1) garbage collector", listed as "(Not available in GraalVM Community Edition.)"; "G1 is a generational, incremental, parallel, mostly concurrent, stop-the-world, and evacuating GC", Linux AMD64/AArch64 only. The G1 options `-XX:ParallelGCThreads`, `-XX:ConcGCThreads`, `-XX:MaxGCPauseMillis`, `-XX:InitiatingHeapOccupancyPercent` therefore do nothing for us.
- No PGO in CE: B, section "Profile-Guided Optimization for Improved Throughput": "Not available in GraalVM Community Edition"; `-O3` is "Used automatically by Oracle GraalVM for PGO builds (`--pgo` option)". (RESEARCH-CE-LEVERS.md also records: "-O3 and -O2 are identical in GraalVM Community Edition".)
- Heap sizing at run time (A): default maximum heap with Serial GC "80% of the physical memory size"; `-Xmx` "maximum heap size in bytes"; `-Xms` minimum; `-Xmn` "the size of the young generation in bytes"; `-XX:MaximumYoungGenerationSizePercent` "the maximum size of the young generation as a percentage of the maximum Java heap size"; `-XX:MaxRAMPercentage`; `-XX:MaximumHeapSizePercent`; `-XX:CollectYoungGenerationSeparately` ("determines if a full GC collects the young generation separately or together with the old generation"); `-XX:MaxHeapFree`. Build-time equivalents `-R:MaxHeapSize`, `-R:MinHeapSize`, `-R:MaxNewSize`.
- GC logging (A): `-XX:+PrintGC` "print basic information for every garbage collection", `-XX:+VerboseGC` "can be added to print further garbage collection details". Collection policy: A names only `-H:InitialCollectionPolicy=BySpaceAndTime` (build time). CE 25.4's run-time default is `Adaptive2` (`native-image --expert-options-all`: "InitialCollectionPolicy ... Default: 'Adaptive2'. Former default: 'Adaptive' (deprecated)"), so `-XX:InitialCollectionPolicy=Adaptive` selects the old policy.
- Consequence: pause time on CE is the single-threaded copy time of the young generation (and a full stop-and-copy of the old generation when it fills). It scales with live data per collection, not with the cores; G1 uses parallel workers and concurrent marking. The only CE levers are generation sizing and the policy flag; there is no way to get parallel or concurrent collection.

## Method (laptop probe, UNTIMED: directions only, not ab.py)
`scale_probe.py` (one process = one backend x thread count, fresh database), run by `run_probe.sh` inside `quiet_build.sh` (`NEED_GB=12 JOB_MEM_GB=13`, cores 4-15, scoped memory cap), started by `start_probe.sh`; marker `native-scale-probe.done`. Heap `-Xmx8g` for both (no `-Xms`, default young sizing). Phases: `docs` 3M dict rows by `insert_many` (T threads, unique index on id), `graph` 1M vertices + 3M edges by one `GraphBatch` (the engine refuses concurrent batches: "Concurrent batches silently lose edges", so this phase is single-client whatever T is), `reads` 400k point/one-hop/count queries on T threads, `vec_load` 1M x 128-d float32 rows by `insert_many` (T threads), `vec_build` (one `CREATE INDEX ... LSM_VECTOR` statement), `vec_search` 10k `vectorNeighbors` on T threads. Total about 7M rows plus the 1M-vector index. Client threads are Python threads: the Python-side work (dict building, parameter encoding) holds the GIL, so thread scaling of the load phases is partly a client limit and equal for both arms.
GC: native `-XX:+PrintGC` (stdout, `[t s] GC(n) Pause Incremental GC (...) 196M->134M 15.2ms`), JVM `-Xlog:gc*:file=...`; `gc_summary.py` counts only stop-the-world "Pause" lines and assigns them to phases by time. Peak RSS is the process's `ru_maxrss`. `report.py` prints every table below from `out/*.json` and `out/*.gc.log`.
Smoke checks before the run (tiny scale): both backends complete all phases with equal counts; the release JVM wheel's `insert_columns` rejects a list of ndarrays (TypeError), so vectors go through `insert_many` on both.

## Results (laptop probe, UNTIMED: one run per cell, directions only, no CI; neighbouring runs differ by several percent)
Generated by `report.py` from `out/`. All 8 runs finished rc=0 with correct counts. Cores 4-15 (12 CPUs) for both arms, `-Xmx8g`, JVM G1 default, native Serial GC.

### Wall seconds per phase (rate per second in brackets)

| run | ok | docs | graph | reads | vec_load | vec_build | vec_search | total s | peak RSS MB |
|---|---|---|---|---|---|---|---|---|---|
| jvm-t1 | yes | 25.3 (118793) | 18.2 (220374) | 17.5 (22913) | 107.2 (9324) | 133.7 (7479) | 15.4 (650) | 317 | 5002 |
| native-t1 | yes | 57.6 (52050) | 50.8 (78706) | 26.5 (15106) | 128.5 (7785) | 250.3 (3995) | 38.9 (257) | 553 | 3256 |
| jvm-t4 | yes | 17.0 (176741) | 20.0 (200090) | 18.8 (21291) | 75.7 (13214) | 132.0 (7575) | 4.6 (2194) | 268 | 5382 |
| native-t4 | yes | 43.8 (68442) | 48.7 (82095) | 18.0 (22163) | 61.3 (16308) | 259.6 (3853) | 12.8 (779) | 444 | 3276 |
| jvm-t8 | yes | 16.7 (179469) | 19.1 (209096) | 29.6 (13492) | 85.4 (11705) | 132.4 (7553) | 2.9 (3424) | 286 | 5928 |
| native-t8 | yes | 43.1 (69674) | 41.9 (95566) | 25.8 (15532) | 61.1 (16355) | 229.0 (4367) | 7.9 (1266) | 409 | 3702 |
| native-t8-xmn2g | yes | 42.0 (71432) | 43.2 (92663) | 25.5 (15704) | 60.8 (16452) | 236.5 (4228) | 7.3 (1362) | 415 | 3668 |
| native-t8-adaptive | yes | 50.6 (59286) | 46.4 (86270) | 27.9 (14316) | 60.9 (16433) | 242.0 (4132) | 7.2 (1398) | 435 | 3595 |

### GC pauses, whole run (stop-the-world only)

| run | pauses | total s | share of run wall | p50 ms | p99 ms | max ms | full GCs | max full ms |
|---|---|---|---|---|---|---|---|---|
| jvm-t1 | 498 | 3.101 | 1.0% | 3.0 | 51.7 | 115.9 | 31 | 115.9 |
| native-t1 | 1604 | 76.49 | 13.8% | 25.3 | 584.6 | 1153.1 | 64 | 1153.1 |
| jvm-t4 | 532 | 4.34 | 1.6% | 3.5 | 45.6 | 146.6 | 57 | 48.3 |
| native-t4 | 1228 | 87.751 | 19.7% | 54.0 | 642.4 | 1300.9 | 43 | 1300.9 |
| jvm-t8 | 503 | 4.614 | 1.6% | 4.3 | 45.4 | 66.3 | 50 | 66.3 |
| native-t8 | 975 | 77.687 | 19.0% | 54.5 | 610.5 | 1898.6 | 29 | 1898.6 |
| native-t8-xmn2g | 967 | 79.456 | 19.1% | 60.1 | 664.8 | 1759.2 | 29 | 1759.2 |
| native-t8-adaptive | 2276 | 92.66 | 21.3% | 13.4 | 318.7 | 1078.2 | 173 | 1078.2 |

### Max pause ms per phase (count in brackets)

| run | docs | graph | reads | vec_load | vec_build | vec_search |
|---|---|---|---|---|---|---|
| jvm-t1 | 30.6 (146) | 78.2 (37) | 49.4 (116) | 37.1 (146) | 115.9 (46) | 0 (0) |
| native-t1 | 76.1 (687) | 1153.1 (122) | 312.7 (282) | 241.5 (210) | 919.0 (286) | 593.3 (21) |
| jvm-t4 | 48.3 (95) | 146.6 (26) | 38.1 (117) | 45.9 (245) | 57.1 (45) | 0 (0) |
| native-t4 | 209.7 (234) | 1300.9 (90) | 264.3 (299) | 300.2 (259) | 768.7 (325) | 589.4 (25) |
| jvm-t8 | 51.6 (68) | 58.3 (33) | 28.6 (97) | 66.3 (253) | 45.4 (40) | 32.0 (1) |
| native-t8 | 368.5 (109) | 1898.6 (44) | 148.8 (341) | 500.8 (217) | 734.0 (259) | 660.3 (18) |
| native-t8-xmn2g | 345.0 (118) | 1759.2 (48) | 108.7 (356) | 451.9 (230) | 753.2 (217) | 599.1 (12) |
| native-t8-adaptive | 258.3 (718) | 1078.2 (162) | 214.7 (775) | 320.6 (193) | 776.3 (425) | 689.8 (9) |

### native / JVM, same thread count (phase wall seconds; above 1 = native slower)

| threads | docs | graph | reads | vec_load | vec_build | vec_search | peak RSS |
|---|---|---|---|---|---|---|---|
| 1 | 2.28 | 2.80 | 1.52 | 1.20 | 1.87 | 2.53 | 0.65 |
| 4 | 2.58 | 2.44 | 0.96 | 0.81 | 1.97 | 2.82 | 0.61 |
| 8 | 2.58 | 2.19 | 0.87 | 0.72 | 1.73 | 2.70 | 0.62 |

### Thread scaling (rate at T / rate at 1)

| backend | phase | T=1 | T=4 | T=8 |
|---|---|---|---|---|
| jvm | docs | 1.00 | 1.49 | 1.51 |
| jvm | reads | 1.00 | 0.93 | 0.59 |
| jvm | vec_load | 1.00 | 1.42 | 1.26 |
| jvm | vec_search | 1.00 | 3.37 | 5.27 |
| native | docs | 1.00 | 1.31 | 1.34 |
| native | reads | 1.00 | 1.47 | 1.03 |
| native | vec_load | 1.00 | 2.09 | 2.10 |
| native | vec_search | 1.00 | 3.03 | 4.93 |

### Native minus JVM per phase, split into excess GC pause time and the rest (seconds)

Excess GC = native pause seconds inside the phase minus JVM pause seconds inside the same phase; rest = (native wall - JVM wall) - excess GC. Pauses are attributed to phases by time, so a pause at a boundary can land in the neighbour (within about 0.5 s).

T=1

| phase | JVM wall | native wall | gap | native GC | JVM GC | excess GC | rest (code speed etc.) | excess GC share of gap |
|---|---|---|---|---|---|---|---|---|
| docs | 25.3 | 57.6 | 32.4 | 14.8 | 0.7 | 14.1 | 18.3 | 43% |
| graph | 18.2 | 50.8 | 32.7 | 20.9 | 0.6 | 20.3 | 12.4 | 62% |
| reads | 17.5 | 26.5 | 9.0 | 4.7 | 0.2 | 4.4 | 4.6 | 49% |
| vec_load | 107.2 | 128.5 | 21.2 | 9.8 | 1.0 | 8.8 | 12.4 | 41% |
| vec_build | 133.7 | 250.3 | 116.6 | 24.9 | 0.6 | 24.3 | 92.3 | 21% |
| vec_search | 15.4 | 38.9 | 23.5 | 2.2 | 0.0 | 2.2 | 21.3 | 9% |
| all phases | | | 235.4 | | | 74.1 | 161.3 | 31% |

T=4

| phase | JVM wall | native wall | gap | native GC | JVM GC | excess GC | rest (code speed etc.) | excess GC share of gap |
|---|---|---|---|---|---|---|---|---|
| docs | 17.0 | 43.8 | 26.9 | 18.7 | 1.1 | 17.6 | 9.3 | 65% |
| graph | 20.0 | 48.7 | 28.7 | 18.8 | 0.5 | 18.3 | 10.5 | 64% |
| reads | 18.8 | 18.0 | -0.7 | 4.3 | 0.2 | 4.1 | -4.8 | n/a (gap under 0.5 s) |
| vec_load | 75.7 | 61.3 | -14.4 | 16.6 | 2.0 | 14.6 | -29.0 | n/a (gap under 0.5 s) |
| vec_build | 132.0 | 259.6 | 127.5 | 27.9 | 0.5 | 27.4 | 100.1 | 21% |
| vec_search | 4.6 | 12.8 | 8.3 | 2.2 | 0.0 | 2.2 | 6.1 | 26% |
| all phases | | | 176.3 | | | 84.1 | 92.2 | 48% |

T=8

| phase | JVM wall | native wall | gap | native GC | JVM GC | excess GC | rest (code speed etc.) | excess GC share of gap |
|---|---|---|---|---|---|---|---|---|
| docs | 16.7 | 43.1 | 26.3 | 19.1 | 1.3 | 17.8 | 8.5 | 68% |
| graph | 19.1 | 41.9 | 22.7 | 11.6 | 0.5 | 11.1 | 11.6 | 49% |
| reads | 29.6 | 25.8 | -3.9 | 1.6 | 0.3 | 1.3 | -5.2 | n/a (gap under 0.5 s) |
| vec_load | 85.4 | 61.1 | -24.3 | 22.7 | 2.0 | 20.7 | -45.0 | n/a (gap under 0.5 s) |
| vec_build | 132.4 | 229.0 | 96.6 | 21.3 | 0.4 | 20.9 | 75.7 | 22% |
| vec_search | 2.9 | 7.9 | 5.0 | 1.8 | 0.0 | 1.7 | 3.2 | 35% |
| all phases | | | 122.5 | | | 73.6 | 48.9 | 60% |


### Read (untimed)
- Throughput: single-client phases are slower on native at every T: docs 2.3-2.6x the JVM's time, graph (one batch) 2.2-2.8x, vector build 1.7-1.9x, vector search 2.5-2.8x. Multi-threaded phases that are mostly client or lookup work are about equal or better: reads 1.5x slower at T=1 but 0.96x and 0.87x at T=4 and 8 (the JVM's read rate drops at T=8, which looks like contention or noise in a single run), vec_load 1.2x at T=1 and 0.81x/0.72x (faster) at T=4/8.
- GC: the JVM spends 1.0-1.6% of the run in pauses (p99 45-52 ms, max 66-147 ms). Native spends 14-20% (p50 25-55 ms, p99 585-642 ms, max 1.15-1.90 s, total 76-88 s per run). Max native pauses sit in the graph phase (1.1-1.9 s, the large live batch) and vec_build (0.73-0.92 s); native also pauses during vec_search (18-21 pauses, max 0.6 s) where the JVM logs none.
- Peak RSS: native is 0.61-0.65x the JVM's (3.3-3.7 GB against 5.0-5.9 GB), because G1 lets the heap grow and Serial GC keeps it tight.
- Thread scaling is similar for both on docs (1.3-1.5x at T=8) and vector search (4.9x native, 5.3x JVM); the Python client's GIL limits the load phases for both.
- Tuning: `-Xmn2g` did not help (total GC 79.5 s against 77.7 s, max pause 1.76 s against 1.90 s, phases within noise). `-XX:InitialCollectionPolicy=Adaptive` is the OLD policy: CE 25.4's default is already `Adaptive2` (`native-image --expert-options-all`: "InitialCollectionPolicy ... Default: 'Adaptive2'. Former default: 'Adaptive' (deprecated)"), so that arm tested the deprecated policy, not a new one; it gave more but shorter pauses (2276, p99 319 ms, max 1.08 s) and a slower total (435 s against 409 s).
- Is Serial GC the problem? Corrected 2026-10-22 after the parent's check: my first sentence ("GC explains only part, most of the gap is code speed") was wrong as a net statement. Net over the whole run, excess GC pause time is 74 s of a 235 s gap at T=1 (31%), 84 s of 176 s at T=4 (48%) and 74 s of 123 s at T=8 (60%), so at T=4/8 the collector is the larger share of the net gap. The per-phase table shows why the net figure is high: native is faster than the JVM in `reads` and `vec_load` at T=4/8 (negative gaps, the JVM is the slower one there), and those phases carry 6-22 s of excess native GC that the net hides. In the phases where native is slower (docs, graph, vec_build, vec_search) excess GC is 34% of the gap at T=4 and T=8 (31% at T=1): GC is the larger part in the single-client write phases (docs 43-68%, graph 49-64%), and a minor part in the vector build (21-22%, 92-100 s of the gap is not GC) and search (9-35%). Pause quality is also clearly worse (p99 about 13x, max 15-30x). So: the collector costs native about 70-85 s per run (14-20%), concentrated in the load phases, and no CE setting we tried reduces it; code speed (no PGO or JIT, crossings) is the larger share only in the vector build and search. Each cell is one untimed run and pauses are attributed to phases by timestamp, so the shares are directions (a few points either way). The probe stops at 8 GB; larger heaps are what the mini big cell tests.

## Tuning if Serial GC pauses are bad
Documented levers: `-Xmn` / `-XX:MaximumYoungGenerationSizePercent` (young generation size), `-Xms` (avoid growth steps), `-XX:CollectYoungGenerationSeparately`, `-XX:MaxHeapFree`. The probe tested two settings at T=8: `-Xmn2g` (no gain, see Results) and `-XX:InitialCollectionPolicy=Adaptive`, which turned out to be the deprecated former default (the CE 25.4 default is `Adaptive2`, from `native-image --expert-options-all`), so it says nothing about a tuning gain. Not tested: `-Xms8g` (no growth steps), `-XX:MaximumYoungGenerationSizePercent` above the default, `-XX:CollectYoungGenerationSeparately`. REPORT-8 already varied `-Xmn256m`/`-Xmn1g` on a per-row insert loop (no effect, 19.5 vs 19.4 s).

## Mini ab.py study (QUEUED on mini 2026-10-22, waiting for the alone slot; nothing timed yet)
Folder `mini-study/`: `scale_ab.py` (driver, RESULT/CHECK lines), `run_study.sh` (ABBA rounds, round 0 dropped, at least 10 clean pairs after `ab.py --noise`, up to 20 rounds, quiet gate and thermal gate as `run_ab.sh`), `to_jsonl.py` + `gc_summary.py` (one ab.py input per figure: phase rates and seconds, `gc_total_s`, `gc_max_ms`, `gc_p99_ms`, `gc_pauses`, `peak_rss_mb`, `total_s`), `plan.sh` (cells by tier). A = JVM, B = native, so ab.py's ">1 = B worse" reads as native against JVM.
Differences from the laptop probe: all 20 threads (`taskset -c 0-19`, no 2-core lane: G1 gets its parallel workers, the comparison the lane tests could not show), heap 8 GB at medium scale (2M docs, 0.5M vertices + 1.5M edges, 100k vectors) and 24 GB at big scale (6M, 1.5M + 4.5M, 300k), T = 8/4/1, same `-Xmx` for both arms. Mini has 61 GiB, no other job may run (alone slot). Cells (`./plan.sh list`):
- tier 1: `mid-t8`, `mid-t4`, `mid-t1`; tier 2: `big-t8`, `big-t1`; tier 3 (optional, lowest priority): `native-xmn` (`-Xmn6g`) against the JVM at big/T=8. `-Xmn2g` did not help at 8 GB in the probe, so run it only to see whether a young generation scaled to a 24 GB heap behaves differently. The `Adaptive` arm is dropped: it is the deprecated former default.
- Estimate: a medium run is about 4-5 minutes (laptop probe walls scaled), a big run about 12-15 minutes; 26 runs per cell at the minimum (13 per arm) plus gates: tier 1 about 9-10 h, tier 2 about 11 h, tier 3 (one cell) about 5.5 h. Start with tier 1 `mid-t8` (about 3 h) alone if the slot is short; the cells are independent and resumable.
- Throttle: whole-machine load throttles on mini (about 43% on two cores in lane runs); `ab.py` compares each arm's throttled share of its own wall time and drops pairs that differ by more than a point. If tier 1 keeps fewer than 10 clean pairs, the figure to trust is the sign test over all pairs, and the cell needs a rerun at a lower `GATE_C`.
Command (on mini, in the alone slot, after the lane queues; `$AB=~/ab-2610`):
```
cd ~/ab-2610/repros/native-scale-20261022/mini-study   # copy this folder there (the folder needs ../../../tools/ab.py and quiet_gate.py: fixed from ../../tools on 2026-10-22, the folder sits one level deeper than the bindings study)
. ~/ab-2610/conf/env.sh
export WHEEL_JVM=<path>/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl WHEEL_NATIVE=<path>/arcadedb_embedded_native-26.10.2.dev0-py3-none-manylinux_2_34_x86_64.whl
OUT=$AB/out/native-scale ./plan.sh run 1      # then: run 2, run 3
```
Untested on mini: the smoke run of `scale_ab.py` (small scale, both backends, T=4) and of `to_jsonl.py` was done on the laptop; `run_study.sh` is syntax-checked and follows `run_ab.sh` line by line, but `uv run --with <native wheel>` has not been run (the wheel needs no dependency beyond numpy for the driver).

### Queued run on mini (2026-10-22, one waiting runner)
- Files on mini: `~/ab-2610/repros/native-scale-20261022/mini-study/` (this folder, plus `queue_alone.sh`), wheels in `~/ab-2610/wheels/native-scale/`, out dir `~/ab-2610/out/native-scale-20261022/` (markers `NOSTART` / `DONE`, `runner.pid`, `queue.log`, `wheels.sha256`, `wheel_native.path`; cells under `<cell>/`). Registered in `~/ab-2610/lanes/README.md` ("Alone-slot job: native-scale").
- Runner `queue_alone.sh` (sleep loop, no CPU, started from bash, PID 3162457 at 06:13 UTC): waits until no `lane_queue.sh` / `fallback_stage.sh` / `mini_driver*.sh` / `calib_aa.sh` / `qMA*.sh` / `*_job.sh` process is alive, the STATUS.txt line for the end of qMA06 exists, no docker container runs and the 1-min load is below 1.0 (3 polls of 60 s in a row); then it takes `lanes/fallback.lock` and runs tier 1 (`mid-t8`, `mid-t4`, `mid-t1`), then tier 2 (`big-t8`, `big-t1`) through `run_study.sh`. Tier 3 is not queued. It ignores `AB_DEADLINE` and owns the noise sampler while it runs. Cancel: `touch ~/ab-2610/conf/skip-native-scale` (NOSTART before the start, kills the running cell after it). STATUS lines `native-scale: ...` in ~/STATUS.txt.
- Wheels: JVM `arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl` sha256 `b6d8a3ab116a90a4335a965c176dfd1d0aef224f79fcc908310bae29fcbf8c5a`; native `arcadedb_embedded_native-26.10.2.dev0-py3-none-manylinux_2_34_x86_64.whl` (local preview build) sha256 `689c0ee95c4dcdbf3cfadb2617ae18d441fe1ab116857f87fa68c9b5a824f23a`. CI run 39731725870 (native-preview) FAILED at 2026-10-22 06:13 UTC, so the preview wheel stays; a newer wheel put into `wheels/native-scale/ci/` before the start would be preferred (and its sha256 recorded in `wheels.sha256`).
- Expected start (a model, not a measurement): qMA03 (3.5 h, held by the lanes calibration that ends about 06:30-07:00 UTC) + qMA04 (7 h) + qMA05 (bindings study, estimate 35 h, tier by tier until `AB_DEADLINE` 2026-10-26 09:00 UTC) + qMA06 (2 h) is the long pole: about 2026-10-24 06:00 UTC if qMA05 runs its estimate, at the latest about 2026-10-26 12:00 UTC if it runs to the deadline. The lane queues (L2 up to 9 h, L3 up to 4 h after the calibration) end well before that. Tier 1 then takes about 9-10 h, tier 2 about 11 h more.
- Tested: laptop dry run in a fake HOME (gate, start, cell loop, sampler, skip between cells, DONE); on mini `queue_alone.sh check` and `plan.sh list`, and an offline `uv run --with` resolve of both wheels. Not tested: a timed run, the kill of a running cell.

### Mini run 2026-10-24 on: TURBO OFF (2.5 GHz); the earlier partial run was TURBO ON
- First mini run (2026-10-24 06:53-09:54 UTC, **turbo ON**): cell `mid-t8` complete (80 lines in `mid-t8/ab.txt`), `mid-t4` cut after round 0 by `conf/skip-native-scale` (`END rc=130`, 1 cell complete). Its output is kept on mini as `~/ab-2610/out/native-scale-20261022-turbo-on/`. Mini throttled 20-28% of the timed cores' time with turbo on, so that run's pair filtering and any ratio from it are not comparable with the rerun.
- Rerun (**turbo OFF**: `/sys/devices/system/cpu/intel_pstate/no_turbo` = 1, max 2.5 GHz, set by the user 2026-10-24): same plan (tiers 1 and 2, `ROUNDS 12 MAX 20 MINC 10`), same `queue_alone.sh` start, alone, into a fresh `~/ab-2610/out/native-scale-20261022/`. A stress test at turbo off still throttled 13.8% at 20-thread matrixprod (90 C), so read each run's throttle share before any verdict: per run `<cell>/<label>.<k>.meta` holds `throttle_ms` (summed over the 6 counters of cores 0,2,4,6,8,10; share = throttle_ms / (6 x (t1 - t0) x 1000)) and `pkg_c`; `noise-slice.jsonl` (the noise sampler's samples from 60 s before the start; written at the end, new on 2026-10-24) sits in the out dir.
- Since 2026-10-24 `queue_alone.sh` refuses to start (STATUS `native-scale NOSTART: turbo is on (no_turbo=0)`, marker `NOSTART`) unless no_turbo is 1 (`lanes/turbo_gate.sh`).

### 2026-10-25: ab.py throttle rule fixed per timed core; rerun of big-t8 and big-t1 (NOT STARTED, needs the mini alone slot)
- Why the first run is void for these two cells: `tools/ab.py` compared the throttled share `throttle_ms / wall` against a 1-point threshold set for the laptop lane's 2 timed cores. Here `throttle_ms` sums SIX counters, so the same per-core throttling looked 3x larger and nearly every pair was dropped (big-t8: 0 clean pairs of 20, "void as written"; big-t1: 7, "weak as written"). The rule applied to the first run was the one in force when it ran; the first run stays unreportable (the cells were not judged by a rule fixed beforehand).
- Fix, committed BEFORE the rerun (`c87e8ba68`, `tools/ab.py`, `tools/test_ab.py`): a round may record `ncores`; the share is `throttle_ms / (wall_ms * ncores / 2)` (2-core results identical to the old rule, proof in the commit message and `tools/test_ab.py`, which also runs `AB_OLD=<old ab.py>`). A round without `ncores` counts as 2 and the THROTTLE reason says "ncores not recorded, counted as 2". `mini-study/run_study.sh` now writes `"ncores": 6` into every `.meta`, so the rerun's rounds carry it (the first run's do not). The rerun is therefore reportable under a rule fixed before it; the first run is not.
- Diagnostic on the first run's data, drop counts only, formula fixed beforehand and not tuned: with `ncores` 6 injected, big-t1 keeps 19 clean pairs on every figure (was 7), big-t8 still keeps 0: its summed share is 1.0-2.5% (JVM arm) against 5.6-8.4% (native arm), 0.3-0.8% against 1.9-2.8% per 2 cores, more than 1 point apart in all 20 pairs. The native arm is genuinely throttled more at 8 threads on this machine, so the normalisation alone will probably NOT rescue big-t8: expect a void again unless the machine runs cooler (`GATE_C` lower) or the throttle rule is changed by a recorded decision for many-core studies. Do not read the rerun's big-t8 as a result before `ab.py` prints its clean pairs.
- Rerun: not a laptop-night-queue line (those run `run_ab.sh` on cores 6,7 with `night_lib.sh`; this study needs all 20 threads, 24 GB heap and the two wheels on mini, about 6 h per big cell). `queue_alone.sh` takes `NS_SUFFIX=-r2 NS_CELLS="big-t1 big-t8"` (new, defaults unchanged): own out dir `~/ab-2610/out/native-scale-20261022-r2`, own skip file `conf/skip-native-scale-r2`, own markers; the old results stay. On mini, after copying `tools/ab.py` (mini's copy is the OLD rule: its `analyse` decides how many top-up rounds run), `run_study.sh` and `queue_alone.sh` from this folder, and with `no_turbo` = 1: `cd ~/ab-2610/repros/native-scale-20261022/mini-study && NS_SUFFIX=-r2 NS_CELLS="big-t1 big-t8" setsid nohup bash queue_alone.sh > ~/ab-2610/out/native-scale-20261022-r2.runner.out 2>&1 < /dev/null &` (start from bash). Untested on mini: `bash -n` only; the `.meta` line was run with stubbed counters.
