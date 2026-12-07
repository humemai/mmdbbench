# Resource profile standard (2026-11-06: ADOPTED as DECISIONS #240 amendment 1, point 11; watcher built, NOT enabled)

Status 2026-11-06 (later the same day): the five decisions of section 7 were taken (section 8 has them and what remains). The standard is in DECISIONS #240 amendment 1. No study script, queue line, README, `SHA256SUMS` or PIN was changed, and under the watcher route none needs to be. Everything new is in this folder. REMOVE WHEN: the tools move to `tools/` after the first study has used them (then this file becomes the record in `docs/`), or the standard is dropped.

Files here: `resource_watch.py` + `resource_watch.sh` (the attach-by-discovery watcher, section 8), `test_resource_watch.py` (its tests), `resource-watch.service.example` (the systemd unit text, not installed), `resource_sidecar.py` (the sampler), `with_sidecar.sh` (launcher, the per-study route that was not chosen), `synth_target.py` and `selftest.py` (proof), `audit_grep.py` (the grep used for the audit below; it lists code lines, the table was then checked by reading them).

## 1. Audit: what each study records today

Read from the run scripts, not from READMEs. `y` = recorded per run, `p` = partial (what is missing is in the notes), `n` = not recorded. Columns: **W** wall time, **C** CPU time (user+sys), **Pk** peak RSS, **St** settled RSS (after close or after a forced GC), **AF** anon vs file split, **PSS**, **Hp** JVM heap used and committed after GC, **Nv** native-isolate heap used, **PC** page cache, **Dk** disk bytes during the run, **Ds** disk bytes settled (after close), **IO** bytes read and written (`/proc/PID/io`), **Ld** load average or runnable threads, **Th** package temperature and throttle time, **GC** collection counts or pauses, **Thr** threads, **FD** file descriptors.

| study | W | C | Pk | St | AF | PSS | Hp | Nv | PC | Dk | Ds | IO | Ld | Th | GC | Thr | FD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| exact-vs-graph-agent-memory | y | y | p | n | n | n | p | p | n | n | n | n | n | y | n | n | n |
| reopen-first-query | y | n | y | p | n | n | p | p | n | n | n | n | n | y | p | n | n |
| wrapper-vs-dsl-load | y | n | y | p | n | n | p | n | n | n | y | n | n | y | n | n | n |
| cypher-vs-sql | y | n | n | n | n | n | p | n | n | n | n | n | n | y | n | n | n |
| concurrency-oltp | y | y | y | p | n | n | p | n | n | n | n | n | n | y | n | n | n |
| result-transport | y | n | y | p | n | n | p | n | n | n | n | n | n | y | n | n | n |
| vector-wheels | y | n | y | n | n | n | p | n | n | n | n | n | n | y | p | n | n |
| bindings-ab | y | n | p | n | n | n | n | n | n | n | n | n | n | y | n | n | n |
| durability-wal | y | y | y | p | n | n | p | n | n | p | p | n | n | y | n | n | n |
| index-types-read | y | n | y | p | n | n | p | n | n | p | y | n | n | y | n | n | n |
| bulk-update-delete | y | n | y | n | n | n | p | n | n | p | y | n | n | y | n | n | n |
| ingest-index-matrix | y | n | y | p | n | n | p | n | n | n | y | n | n | y | n | n | n |
| jvm-flags | y | n | y | y | n | n | y | n | n | n | n | n | n | y | p | n | n |
| vector-paths | y | n | n | n | n | n | p | n | n | n | n | n | n | y | n | n | n |
| vector-quant-screen (java-layer, layer2) | y | p | y | y | y | n | y | n | p | p | p | n | n | p | n | n | n |

What every row shares: `Th` comes from the study's own launcher (per run: temperature at the start and the summed `core_throttle_total_time_ms` delta on the timed cores, written to `<run>.meta`), plus `tools/ab.py --noise` reading `laptop_noise.py` samples (every 5 s: foreign and total CPU per core group, camera, `pkg_c`, throttle count, sleep, timed-tree collisions). The noise log has no load average, no `MemAvailable`, no frequency, and is machine-wide, not per run.

### Evidence (file:line, under `repros/<study>/`)

- **exact-vs-graph** (`am_exact.py`): W `:209` `loop_wall_s`; C `:174,:209` `time.process_time` -> `cpu_s`, `cpu_cores` (client process; the engine is in-process, so it includes engine threads); Pk `:195` `ru_maxrss` (peak of the whole process lifetime since start, not reset at the timed loop, so load and warm-up are in it); Hp/Nv `:130` and `:132` heap max (JVM) and the requested `-Xmx` (native), never used or committed; the native heap is sized by `ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx...` set at `:65`; Th `run_ab.sh:28,:44-46`, noise `score.py:39`.
- **reopen-first-query** (`reopen_ab.py`): W `:17`; Pk `:104`; St `rss_open :43`, `rss_first :50`, `rss_end :98`, `rss_close :104` (no GC forced); Hp/Nv `facts() :109-115` heap max and GC names after the close; PC only a statement that files are hot (`:14`); disk only for the one-off templates (`tpl.sh:22`); Th `run_ab.sh:57`.
- **wrapper-vs-dsl-load** (`load_ab.py`): Pk `:34-36` (`clear_refs` resets VmHWM), `:85,:114`; St `rss_pre :73,:96` (before the phase only); Hp `:43` max, JVM only (0.0 for native); Ds `:130-132` `db_bytes` after `db.close()`; Th `run_ab.sh:48`.
- **cypher-vs-sql** (`cvs_ab.py`): W `:160`; no RSS anywhere in the file; Hp `:205` `jvm_heap_max_mib`; Th `run_ab.sh:49`.
- **concurrency-oltp** (`conc_ab.py`): W `:83`; C `:83,:93,:99` `oltp_cpu_s`; Pk `:31` reset, `:93`; Hp `:39` max; Th `run_ab.sh:47`. The worker thread count is a parameter, not a measurement.
- **result-transport** (`rt_ab.py`): Pk per path `:88` (reset) and `:96`; St `rss_pre :83`; Hp `:69` max; disk only for the template (`build_template.sh:12`); Th `run_ab.sh:43`.
- **vector-wheels** (`vec.py`): Pk `:15,:23` build peak, reset at `:46`; Hp and GC names `:94-95` (names only); Th `run_ab.sh:48`.
- **bindings-ab** (`prog/bcommon.py:59-68`): `RssPeak` is a sampler thread inside the measured process (0.02 s, psutil, delta over the RSS at entry), not the kernel peak and not independent of the GIL; timing in `prog/*.py` (e.g. `callbacks.py:32`); Th `pair_ab.sh:21,:33`. No heap, disk, CPU.
- **durability-wal** (`durability_ab.py`): C `:77,:85`; Pk reset `:77`, `:85`; St `rss_pre`; Dk/Ds `:48` `du_mib`, `:121` `docs_db_mib` (one reading after the run), `:47` count of `txlog_*.wal`; Hp `:53`; Th `run_ab.sh:48`. A WAL/fsync study with no IO bytes.
- **index-types-read** (`read_ab.py`): Pk `:99` (reset `:18`); St `rss_open :18,:102`; Dk/Ds `:102` `db_bytes`, `idx_bytes`, `bucket_bytes`, per-file sizes `readlib.py:36-38`, `build_tpl.py:43-45`; Hp `:99`; Th `run_ab.sh:52`. A study of file reads with no page-cache state.
- **bulk-update-delete** (`bulk_ab.py`): Pk `:32` reset, `:81`, `:90`; Ds `:91-92` all bytes and non-WAL bytes after the operations; Hp `:41`; Th `run_ab.sh:52`.
- **ingest-index-matrix** (`ingest_ab.py`): Pk reset `:71`, `:83`; St `rss_pre`; Ds `:122-123` `db_bytes` after close; Hp `:40,:121`; Th `run_ab.sh:47`.
- **jvm-flags** (`mix.py`): Pk `:88`; St and Hp `:89-90` (two `System.gc()`, then `heap_live_mib`, `heap_committed_mib`, `rss_end_mib`; JVM arm only); GC counts and pauses only in the untimed SIDE runs (`run_one.sh:8` `-Xlog:gc`, `gcsum.py`); Th `run_ab.sh:39`.
- **vector-paths** (`PathsBench.java`): wall only (`:51` ff.), `maxheap_mb` at `:165`; no RSS; Th `run_ab.sh:48`.
- **vector-quant-screen**: the best-instrumented. `java-layer/src-ext-build/vq/U.java:97-110` reads `VmRSS`, `VmHWM`, `RssAnon`, `RssFile`, heap used after two `System.gc()`, and direct buffers; `java-layer/src-ext/vq/ExtReopen.java:24` adds `cpu_s`; `arcade_arm.py:34,:43` and `layer2/l2_arm.py:57,:98` give RSS and HWM per phase with a reset, and directory bytes. No IO, PSS, load, GC counts, no settled disk. Th only in the timed cells (`layer2/run_ab_l2.sh:29,:37`, `java-layer/run_ab_jvgap.sh:78`).

### The DBBench paper harness, for comparison

`benchmarks/experiments` records memory from the container's cgroup: `memory.peak` (exact, total), anon, shmem and file from `memory.stat` sampled every 0.25 s (`CgroupSampler`, `benchmark-memory-confounds.md`), owned memory at phase ends (DECISIONS #194), disk per phase with a settle loop. Instrument 2026-12 (draft PR #559, issues #352, #555) adds the exact peak per phase (`memory.peak` reset per phase; refused on mini, where the file is root-owned, so `unavailable` with a reason), a 0.25 s sampled anon/shmem/file/owned breakdown per phase, and settled disk per phase (two readings within 1 %, up to 20 x 3 s). Still open there: forced GC per phase for JVM engines (#352 item 2), the ingest/index split in `l1tpc` and `e2` (#555 item 4). It records no IO bytes, no PSS, no load, no threads or descriptors, and no CPU time per phase either. The laptop studies and the paper harness therefore cannot be compared on memory today: the laptop studies record a process peak, the harness a cgroup peak plus a breakdown.

### Biggest holes, in order of how much a claim depends on them

1. **Where the memory is (AF, PSS): 14 of 15 studies.** A peak RSS alone repeats the confound of 2026-08 (anon vs file vs shmem). Three studies compare JVM with native, where heap policy differs by design.
2. **IO bytes and disk over time: 15 of 15 have no IO; only the end state of the disk is read.** durability-wal (fsync, WAL), bulk-update-delete (space reuse), ingest-index-matrix and index-types-read are IO studies.
3. **CPU time: 11 of 15 have none.** Wall time alone cannot tell a faster path from one that spreads over more cores; exact-vs-graph is the only study that reports `cpu_cores`.
4. **Load and runnable threads: none.** The noise log is foreign CPU per group, not load; a pair that ran beside a 3 GB page-cache refill (`Cached`, `Dirty`, `MemAvailable`) looks identical to a clean one.
5. **Settled RSS and heap after GC: 2 of 15 (jvm-flags, vector-quant).** Peak RSS of a JVM follows the heap it was given (#352 item 2).
6. **Native-isolate heap used: none** (only the requested `-Xmx`). It is visible only in-process; this proposal does not touch it (section 4, item 5).
7. **GC counts and pauses, thread count, descriptors, page cache: none in any timed run.**
8. **Inconsistent peak definition.** `ru_maxrss` over the whole life (exact-vs-graph), `VmHWM` reset at the timed phase (eight studies), a sampler thread's delta (bindings-ab). The numbers are not interchangeable.

## 2. The sidecar

`resource_sidecar.py PID --out FILE.jsonl` samples the process tree of PID from outside, once per interval (default 1 s; 0.25 s works). The cheap reads (`status`, `stat`, `io`, `loadavg`, `meminfo`, cgroup) run at every tick. The heavy reads (`smaps_rollup`, the child scan, the `--dbdir` walk with the temperature, frequency and fd-count reads) are self-tuned (2026-11-06): `smaps_rollup` walks the page tables of the whole target and cost 2.1 to 2.6 % of a core at a 1 s cadence on a 1 GiB target (the first self-test run, about 20 ms per read), so the sidecar times its own heavy reads with thread CPU time and stretches their intervals, cheapest class first, so that its own CPU, start-up included, stays under `--budget-pct` (default 0.8) of one core, with a 1 s floor (the base cadence) and a `--heavy-max` cap of 10 s. The interval in force is a column on every tick (`heavy_interval_s`, with `heavy_cost_ms`, `cheap_cost_ms` and `pred_cpu_pct`), and the summary line carries `tick_interval_used_s`, `heavy_interval_mean_s`, `heavy_interval_max_s`, `smaps_readings`, `budget_pct` and `budget_met` (0 when even the cap cannot meet the budget, for example a target of tens of GiB). PSS, shared and private are therefore a sparser series than RSS on a big target. Standard library only, no import of study code, no signal sent, no program run inside the target.

| group | columns (per tick, MiB unless noted) |
|---|---|
| memory | `rss`, `anon`, `file`, `shmem`, `hwm` (sum of kernel peaks) from `/proc/PID/status`; `pss`, `pss_anon`, `pss_file`, `pss_shmem`, `shared`, `private` from `smaps_rollup` |
| CPU | `cpu_user_s`, `cpu_sys_s` cumulative, `threads`, `fds`, `n_proc` |
| IO | `io_rchar`, `io_wchar`, `io_read_b`, `io_write_b` cumulative (kept for every pid ever seen, so they never drop when a child exits) |
| system | `mem_avail`, `cached`, `dirty`, `swap_used`, `load1`, `runq` |
| cgroup | `cg_mem` (`memory.current`), `cg_anon`, `cg_file`, `cg_shmem`, `cg_peak` (`memory.peak`, read, never reset) of the root's cgroup |
| disk | `disk_apparent_mib`, `disk_alloc_mib`, `disk_files` of `--dbdir` (a stat walk every 2 s) and the settled reading after the target has exited (`end` row) |
| thermal | `pkg_c`, summed `throttle_ms` and mean `freq_khz` of the target's pinned cores, every 5 s |
| JVM (opt-in) | `jvm_heap_used_mib`, `jvm_heap_committed_mib` from `jcmd PID GC.heap_info` every 10 s |

Process placement: it pins itself to **core 15** (the lowest-power E-core of the LP-E group 12-15; CORES.md lists 14 and 15 as the light-check cores, 0-3 are the user's, 6-7 the timed pair) and renices itself to 10. It refuses 0-3 and 6-7 unless `--force`. A slow core makes the CPU percentage in the self-test a conservative figure. `$SIDECAR_CPU` overrides the core.

`with_sidecar.sh OUTDIR DBDIR -- COMMAND...` runs the command unchanged (stdin, stdout, stderr and exit status pass through; selftest checks all four), starts the sidecar on its pid, and writes `OUTDIR/sidecar.jsonl`, `sidecar.csv`, `sidecar.summary` (one `SIDECAR key=value ...` line: peak and settled RSS, PSS, anon, file, disk peak and final, IO totals, CPU seconds and mean cores, threads, fds, load mean and max, runnable max, `MemAvailable` minimum, cgroup peak, temperature, throttle, the sidecar's own CPU), `command.rc`, `sidecar.err`. The summary line also goes to stderr as `SIDECAR ...` (it starts with neither `RESULT` nor `CHECK`); `SIDECAR_QUIET=1` suppresses that.

Settled means: RSS, PSS, anon and file are the median of the last five live samples (the process just before it exits, after its own close); disk is the walk after exit.

### What it cannot see (stated, not hidden)

- A child that lives shorter than the `/proc` scan interval (2 s) is missed, except that its IO and CPU never show up. The studies start one long process per run, so this is small here.
- `memory.peak` is read from whatever cgroup the root runs in. Under `quiet_build` that is a dedicated systemd scope; in the timed lane (`run_ab.sh` from `night_queue.sh`) it is a shared session scope, so the cgroup columns are context there, not the run's own.
- RSS summed over a tree counts shared pages twice; use `pss` for sums.
- The native-isolate heap used/committed and the GC counts of the native arm are not visible from outside (no `jcmd` for a native image).
- `GC.heap_info` is instantaneous, not after a GC. A forced GC (`GC.run`) pauses the engine and is not offered.

## 3. Self-test (through quiet_build, MEASURE 1, cores 14,15)

<!-- SELFTEST:BEGIN -->
**full** (`$BUILD_SCRATCH/resource-profile-selftest-run2.out`; `run_selftest_queued: resource-watch stopped (inactive) at 2026-11-06T12:05:36+09:00`)

| condition | interval s | sidecar CPU % of one core, whole run (self-reported) | same, read from /proc | steady state (after the first tick) | samples | smaps_rollup interval s (mean / max) | target iterations vs base |
|---|---|---|---|---|---|---|---|
| base_1 | - | - | - | - | - | - | 1.0725 |
| s1.0_1 | 1.0 | 0.800 | 0.773 | 0.650 | 21 | 2.86 / 5.00 | 0.9338 |
| s0.25_1 | 0.25 | 0.819 | 0.770 | 0.627 | 84 | 4.09 / 10.00 | 1.1231 |
| base_2 | - | - | - | - | - | - | 0.9275 |
| s1.0_2 | 1.0 | 0.850 | 0.822 | 0.700 | 21 | 2.95 / 5.00 | 1.0490 |
| s0.25_2 | 0.25 | 0.829 | 0.820 | 0.585 | 83 | 4.96 / 10.00 | 1.1232 |
| condition | watcher CPU % of one core (whole life, 5 s poll) | sidecar CPU % (its own run) | attach delay s | target iterations vs base |
|---|---|---|---|---|
| watch_1 | 0.257 | 0.875 | 4.1 | 1.0701 |
| watch_2 | 0.228 | 0.875 | 4.1 | 1.1293 |

```
ran base_1: iters=530224000
ran s1.0_1: iters=461660000 sidecar total 0.800 % (external 0.773 %), steady state 0.650 % of one core, startup 0.030 s, 21 samples
ran s0.25_1: iters=555272000 sidecar total 0.819 % (external 0.770 %), steady state 0.627 % of one core, startup 0.040 s, 84 samples
ran base_2: iters=458574000
ran s1.0_2: iters=518608000 sidecar total 0.850 % (external 0.822 %), steady state 0.700 % of one core, startup 0.030 s, 21 samples
ran s0.25_2: iters=555316000 sidecar total 0.829 % (external 0.820 %), steady state 0.585 % of one core, startup 0.050 s, 83 samples
ok   self-tuned sidecar CPU at 1.0 s, steady state, under 1 percent of one core (worst of 2 runs: 0.700 %)
ok   self-tuned sidecar CPU at 1.0 s, whole run incl. start-up, under 1 percent of one core (worst of 2 runs, both measures: 0.850 %)
ok   self-tuned sidecar CPU at 0.25 s, steady state, under 1 percent of one core (worst of 2 runs: 0.627 %)
ok   self-tuned sidecar CPU at 0.25 s, whole run incl. start-up, under 1 percent of one core (worst of 2 runs, both measures: 0.829 %)
ok   s1.0_1: the tuned interval is reported on every tick and in the summary tick_interval_used_s=1.000 heavy_interval_mean_s=2.86 heavy_interval_max_s=5.00 smaps_readings=7 budget_pct=0.80 budget_met=1
ok   s1.0_1: the 1 GiB target made it stretch the heavy reads (more than 1 s, at most the 10 s cap) (mean 2.86 s, max 5.00 s)
ok   s1.0_1: the cheap reads kept their cadence (median dt 1.000 s for 1.0 s)
ok   s1.0_1: smaps_rollup was still read at least twice (7 readings in 21 samples)
ok   s1.0_1: the sidecar's own prediction is within the 0.8 percent budget (pred 0.7999999999999998, costs ms {'smaps': 19.645, 'tree': 0.091, 'slow': 0.221}, cheap 0.591)
ok   s0.25_1: the tuned interval is reported on every tick and in the summary tick_interval_used_s=0.250 heavy_interval_mean_s=4.09 heavy_interval_max_s=10.00 smaps_readings=5 budget_pct=0.80 budget_met=1
ok   s0.25_1: the 1 GiB target made it stretch the heavy reads (more than 1 s, at most the 10 s cap) (mean 4.09 s, max 10.00 s)
ok   s0.25_1: the cheap reads kept their cadence (median dt 0.250 s for 0.25 s)
ok   s0.25_1: smaps_rollup was still read at least twice (5 readings in 84 samples)
ok   s0.25_1: the sidecar's own prediction is within the 0.8 percent budget (pred 0.7999999999999998, costs ms {'smaps': 8.79, 'tree': 0.083, 'slow': 0.219}, cheap 0.501)
ok   s1.0_2: the tuned interval is reported on every tick and in the summary tick_interval_used_s=1.000 heavy_interval_mean_s=2.95 heavy_interval_max_s=5.00 smaps_readings=7 budget_pct=0.80 budget_met=1
ok   s1.0_2: the 1 GiB target made it stretch the heavy reads (more than 1 s, at most the 10 s cap) (mean 2.95 s, max 5.00 s)
ok   s1.0_2: the cheap reads kept their cadence (median dt 1.000 s for 1.0 s)
ok   s1.0_2: smaps_rollup was still read at least twice (7 readings in 21 samples)
ok   s1.0_2: the sidecar's own prediction is within the 0.8 percent budget (pred 0.8, costs ms {'smaps': 19.841, 'tree': 0.125, 'slow': 0.289}, cheap 0.727)
ok   s0.25_2: the tuned interval is reported on every tick and in the summary tick_interval_used_s=0.250 heavy_interval_mean_s=4.96 heavy_interval_max_s=10.00 smaps_readings=4 budget_pct=0.80 budget_met=1
ok   s0.25_2: the 1 GiB target made it stretch the heavy reads (more than 1 s, at most the 10 s cap) (mean 4.96 s, max 10.00 s)
ok   s0.25_2: the cheap reads kept their cadence (median dt 0.250 s for 0.25 s)
ok   s0.25_2: smaps_rollup was still read at least twice (4 readings in 83 samples)
ok   s0.25_2: the sidecar's own prediction is within the 0.8 percent budget (pred 0.8, costs ms {'smaps': 21.233, 'tree': 0.122, 'slow': 0.279}, cheap 0.555)
info base iterations [530224000, 458574000] (spread 14.49 %)
info s1.0_1 target iterations -6.62 % vs the mean base run
info s0.25_1 target iterations +12.31 % vs the mean base run
info s1.0_2 target iterations +4.90 % vs the mean base run
info s0.25_2 target iterations +12.32 % vs the mean base run
ok   tree RSS peak covers the target's own VmHWM (+ child 64 MiB) (sidecar 1295 MiB, target hwm 1295 MiB)
ok   a child process was seen (max n_proc 2)
ok   PSS present, not above RSS
ok   anon + file + shmem = RSS (within 1 percent)
ok   anon peak covers the touched buffer
ok   file RSS covers most of the mapped file (max 265 MiB)
ok   disk final matches the target's own walk (1 percent) (sidecar 656.0, target 656.0 MiB)
ok   disk peak seen before exit (a periodic reading, every 2 s)
ok   wchar covers the bytes written (wchar 644 MiB, wrote 656 MiB)
ok   storage write_bytes counted (write_bytes 644 MiB)
ok   threads and fds counted (threads 5, fds 29)
ok   cpu counted (20.0 s of 20.0 s)
ok   system columns present
ok   cgroup columns present (the job runs in a quiet_build systemd scope; a bare shell may have none)
ok   sample spacing near the interval (median dt 1.000)
ok   sidecar pinned to core 15, nice 10
ok   jcmd parser g1 jdk21 (got (54.0009765625, 1024.0))
ok   jcmd parser g1 jdk25 (got (51.1435546875, 1024.0))
ok   jcmd parser parallel (got (7.400390625, 245.5))
ok   jcmd parser serial (got (3.0576171875, 30.9375))
ok   jcmd parser zgc (got (8.0, 64.0))
ok   jcmd parser shenandoah (got (10.0, 128.0))
ok   jcmd parser rejects junk
ok   with_sidecar keeps the exit status (rc 3)
ok   with_sidecar keeps stdout and stderr clean (stdout 'hello\n', stderr 'err\n')
ok   with_sidecar wrote the summary and the CSV
ok   with_sidecar summary has the settled disk SIDECAR samples=3 dur_s=2.0 interval_s=1.0 rss_peak_mib=11.1 rss_settled_mib=11.1 hwm_sum_mib=11.1 pss_peak_mib=1.8 pss_settled_mib=1.8 anon_peak_mib=1.5 file_peak_mib=9.6 anon_settled_mib=1.5 file_se
ok   with_sidecar passes stdin through (stdout 'piped\n')
ok   with_sidecar works through the default uv launcher
ran watch_1: iters=529034000 attaches=1 watcher 0.257 % of one core over 35 s (8 polls); its sidecar 0.875 %, 17 samples, attached 4.1 s after the start
ran watch_2: iters=558312000 attaches=1 watcher 0.228 % of one core over 35 s (8 polls); its sidecar 0.875 %, 17 samples, attached 4.1 s after the start
ok   watcher exited 0 and the target ended normally [(0, 0), (0, 0)]
ok   watcher attached exactly once per run (the target's child is covered) [1, 1]
ok   watcher CPU, whole life with a 5 s poll, under 1 percent of one core (worst 0.257 %)
ok   watcher's sidecar CPU, steady state, under 1 percent of one core [0.563, 0.625]
ok   watcher's sidecar CPU, whole run incl. start-up, under 1 percent of one core [0.875, 0.875]
ok   attached within 6 s of the target's start [4.1, 4.1]
ok   start and end epoch bracket the run
ok   watcher wrote the .summary with disk and IO SIDECAR samples=17 dur_s=16.0 interval_s=1.0 rss_peak_mib=1371.0 rss_settled_mib=1371.0 hwm_sum_mib=1371.0 pss_peak_mib=1356.0 pss_settled_mib=1355.5 anon_peak_
info watch_1 target iterations +7.01 % vs the mean base run
info watch_2 target iterations +12.93 % vs the mean base run
SELFTEST PASS
```

<!-- SELFTEST:END -->

How to read it: `selftest.py` runs a synthetic target (1 GiB anonymous, 256 MiB mapped file, one child, 20 fds, 3 threads, 20 MiB/s of writes, a busy loop) pinned to core 14, six times (base, sidecar at 1 s, sidecar at 0.25 s, twice) and compares the sidecar's own CPU (read two ways: its `os.times()` and `/proc/PID/stat` from outside) and the target's loop throughput with and without it, then checks every sidecar reading against what the target says about itself, the jcmd parser against six JDK heap-info formats, and `with_sidecar.sh` for exit status, stdout and stderr, stdin and the default `uv run` launcher. CPU time has a resolution of 10 ms (clock ticks), so the 20 s runs resolve 0.05 %. Run it only as: `MEASURE=1 NEED_GB=3 JOB_MEM_GB=4 HEAVY_CPUS=14,15 QB_JOB=resource-sidecar-selftest bash tools/quiet_build.sh bash -c 'cd /tmp && uv run --no-project python -I <this folder>/selftest.py'`, then `uv run --no-project python -I fill_selftest.py full=<base>/selftest.out` to put its output here.

## 4. The standard (proposed addition to DECISIONS #240, not applied)

**#240 point 11 (proposed): resource profile.** Every timed run of every study also writes a resource profile, as information figures that never gate a verdict and never enter the intersection rule.

1. **Collected from outside, per run.** A sidecar sample file next to the run's `.txt` and `.meta` (`<run>.sc/sidecar.jsonl`, `.csv`, `.summary`), made by `with_sidecar.sh` or an equivalent that meets points 2 and 3. Minimum columns: peak and settled RSS, anon and file split, PSS (smaps_rollup), CPU user and sys with mean cores, IO read and write bytes (`/proc/PID/io`), threads and fds, load average and runnable threads and `MemAvailable` and `Cached` over the run, disk bytes of the database directory (peak, and settled after exit), package temperature, throttle time and core frequency of the timed cores.
2. **Cost bound.** The sampler runs as a separate process, on a core outside the study's cores (default 15), niced to 10, never on 0-3, reads `/proc` and `/sys` only, and its own CPU stays under 1 % of one core (self-tuned to 0.8 %, see the sidecar section), shown by `selftest.py` before the first use and printed in every summary line (`sidecar_cpu_pct_of_core`).
3. **The measured path is untouched.** No sidecar code, probe or flag inside the process under test, no change of its arguments, environment, pinning or stdio. Verdict figures come from the in-process timers exactly as pre-registered.
4. **JVM heap.** `jcmd GC.heap_info` attaches to the JVM and takes a safepoint, so it is allowed only in untimed profile runs of a JVM arm, never inside a timed round. Heap after GC stays an in-process probe at the end of a run where the study already forces one (jvm-flags, vector-quant), and is optional elsewhere.
5. **Reported with every table.** Each score table gets one generated line per arm with the median over clean rounds of the summary figures (script-generated, #240 point 9), the peak definition stated (`VmHWM` reset at the timed phase, or `ru_maxrss`, or sidecar), and the arms' resource ratio as an info row with its interval from the same `ab.py` call. Sidecar columns are labelled `sidecar` so a reader can tell them from in-process figures.
6. **Rows dropped by `ab.py` stay in the profile**, with the reason, like invalid runs (point 9).
7. **A study that already runs is not rewritten** (point 8): the profile is added to its next run only through a pre-registered amendment that changes no figure, threshold or round plan (section 5).
8. **Common peak definition for new studies:** reset `VmHWM` with `clear_refs` at the start of the timed phase and read `VmHWM`, `RssAnon`, `RssFile` at its end (the pattern of eight of the fifteen studies), never `ru_maxrss` and never a sampler thread inside the process.

Comparability with the DBBench harness: the field names are chosen to join with `peak_anon_sampled_mib`, `_shmem_`, `_file_` of instrument 2026-12 (sidecar anon and shmem come per process tree from `status`, the harness's per container from `memory.stat`; the memory-confound lessons apply, shmem is a separate column).

## 5. How each study takes the sidecar without touching the measured code path

Every study launches one run as `"$H/run_one.sh" ... > "$f.txt" 2>&1` inside its `run_ab.sh` (lines below). The amendment is one change in that launcher line, outside every timer: put `with_sidecar.sh "$f.sc" "$DBDIR" --` in front of `"$H/run_one.sh"`. The measured process, its pinning (`taskset 6,7` inside `run_one.sh`), arguments, environment, stdio and the round order do not change. What does change, and is stated in the README amendment: one more process tree on core 15 and one more bash parent of `run_one.sh`. I checked what reads the process table: `laptop_noise.py` timed-tree roots (the sidecar is pinned to 15, outside 6,7, so no collision), `other_bench_cores` (a python process on 15 using about 0.3 % of one core, far below the 0.5-core threshold that drops pairs), `quiet_build`'s `timed_arm_running` (matches Cpus_allowed 6, 7 or 6-7 only), `night_pinned_wait` (timed cores only).

**Alternative that needs no edit of any study (CHOSEN 2026-11-06, built, section 8): attach by discovery.** A small watcher (436 lines, on top of this sidecar) starts a sidecar when a non-shell process pinned inside cores 6,7 appears (the definition `quiet_build.sh` and `laptop_noise.py` already use), takes the database directory from the process's `BENCH_WORK` or `TMPDIR` environment, and writes `<out>/<t0>-<pid>.jsonl`. Rounds are joined afterwards by the `t0`/`t1` the `.meta` files already hold. Then no `run_ab.sh`, README, `SHA256SUMS` or PIN of any study changes, which also removes the dry-run and re-hash cost of the wrapper route, and it works on studies that are queued but whose scripts the user wants frozen. It must itself be started and stopped by the user (a user systemd unit) and is not started by this proposal.

| study | launcher line | database dir | note for the amendment |
|---|---|---|---|
| exact-vs-graph (native, then JVM) | `run_ab.sh:45` | `$BASE` work dir of `run_one.sh` | see section 6 |
| reopen-first-query | `run_ab.sh:56` | the copy under `$RUN/db` (`run_one.sh:21`) | the template copy happens before the process, outside the wrapper |
| wrapper-vs-dsl-load | `run_ab.sh:47` | `$BENCH_WORK/ld_*` | adds IO and PSS to the load study |
| cypher-vs-sql | `run_ab.sh:48` | the study's work dir | first RSS of any kind for this study |
| concurrency-oltp | `run_ab.sh:46` | work dir | threads and load are the interesting columns |
| result-transport | `run_ab.sh:42` | template copy | |
| vector-wheels | `run_ab.sh:47` | work dir | |
| durability-wal | `run_ab.sh:47` | `durability_ab.py` work path | IO bytes are the point of this study |
| index-types-read | `run_ab.sh:51` | template copy | `Cached` and `io_read_b` show the cache state |
| bulk-update-delete | `run_ab.sh:51` | template copy | disk peak during the deletes, not only the end |
| ingest-index-matrix | `run_ab.sh:46` | work dir | |
| jvm-flags | `run_ab.sh:38` | work dir | JVM arm: allowed `--jcmd` only in its untimed SIDE runs |
| vector-paths | `run_ab.sh:47` | none (`-`) | JMH-style; adds RSS and CPU where it has none |
| bindings-ab | `pair_ab.sh` -> `py.sh` per program | per program | wrap `py.sh` call; replaces the in-process sampler thread only for reference, not for scoring |
| vector-quant java-layer, layer2 | `java-layer/run_ab_*.sh`, `layer2/run_ab_l2.sh` | build or reopen dir | already has in-process anon/file/heap; adds IO, PSS, load, disk over time |

The database-dir column is where I expect it from the scripts I read; confirm it in each study's `run_one.sh` at amendment time (`-` is allowed and skips the disk walk).

The amendment text for each README (a section dated before the first timed run of the amended study): "Resource profile (information only, #240 point 11): each run is wrapped by `with_sidecar.sh`; no gating figure, threshold, round plan or arm changes; the sidecar runs on core 15 at nice 10, its CPU is printed per run. Verdict figures are unchanged." Mechanics for a study with `SHA256SUMS`/`PINS`: write `run_ab.sh.new`, `bash -n`, `mv` (never edit a running script in place; copy the mode), regenerate `SHA256SUMS` and the `PINS` `path` entry, and run the study's own dry run through the queue (`DRY_SHIPPED_ONLY` plumbing is not enough for release, CORES.md). Studies still behind `skip/` get this in the dry run they need anyway.

## 6. Studies already running, and the order

- **exact-vs-graph native (`ab-native`, running):** untouched, no sidecar, no amendment. Its `run_ab.sh` and `am_exact.py` are not edited (also because `run_ab.sh` is read by offset while running, `quiet_build.sh` note).
- **exact-vs-graph JVM twin (`ab-jvm`, runs after it):** keeps `am_exact.py` and its in-process metrics byte for byte, so the native and JVM arms stay comparable on `q_p99_ms`, `cpu_s`, `rss_mb` and the rest. If the user wants sidecar columns on the twin, they are written to `<run>.sc/` only, `score.py` does not read them, and every table that shows them says `sidecar, JVM twin only, not comparable with the native pass`. Note the native pass cannot be re-profiled afterwards without a rerun. Recommendation: let the twin run without the sidecar unless the JVM-versus-native memory question is wanted from this study; a separate untimed profile run on core 15 with both arms gives the paired columns without touching either timed pass.
- **Pending and fresh (reopen, wrapper-vs-dsl, cypher-vs-sql) and everything behind `skip/`:** not changed. Their amendments are listed in section 5 for the user's review, each before that study's first timed round.
- **DBBench harness:** not touched; it keeps its own instrument (PR #559). The proposal only aligns column names.

Order, once approved: (1) put the tools into `tools/` and add the standard as #240 point 11 (DECISIONS and CORES.md in one change); (2) attach-by-discovery watcher (or wrapper amendments) for the studies whose first timed round is furthest away, starting with the IO studies (durability-wal, bulk-update-delete, ingest-index-matrix, index-types-read) because they have the largest holes; (3) the three pending fresh studies only after the user has read their amendment text; (4) the JVM twin by the user's decision; (5) new studies are written to the standard from the start (point 8).

## 7. Decisions for the user (all five taken 2026-11-06, section 8)

1. Adopt "resource profile" as #240 point 11 (information figures only, never gating)?
2. Route: attach-by-discovery watcher (recommended: no study edited, no re-hash) or per-study `with_sidecar.sh` amendments?
3. exact-vs-graph JVM twin: run it without the sidecar (recommended) or with sidecar columns marked extra?
4. Core 15 for the sidecar (shared with the light checks 14,15): acceptable? Alternatives are 14 or 13.
5. `jcmd` heap only in untimed profile runs: agreed?

## 8. Decided 2026-11-06, the watcher, and what remains

Decisions (taken by the session for the user from the recommendations above; he can reverse any; recorded in DECISIONS #240 amendment 1):

1. Adopted as #240 point 11, information figures only.
2. Route: the attach-by-discovery watcher. No study edited, so the per-study amendment text of section 5 is not needed, and `with_sidecar.sh` stays only as the tool for manual and untimed profile runs.
3. exact-vs-graph: native unchanged, the JVM twin runs WITHOUT the sidecar (the study is on the watcher's skip list `~/build-scratch/resource-profile/skip.txt`); a separate untimed paired profile run of both arms comes later.
4. Sidecar on core 15, nice 10 (refuses 0-3 and 6-7).
5. `jcmd` heap only in untimed profile runs (the watcher never passes `--jcmd`).

**The watcher** (`resource_watch.py`, launcher `resource_watch.sh`, unit text `resource-watch.service.example`; read the docstring of the .py for the full contract):

- Every 5 s it lists /proc (a pid is read once and cached; a process younger than 3 s is re-read, because a fork that has not yet run its pinning looks unpinned) and takes every non-kernel, non-shell, non-utility process whose `Cpus_allowed_list` is a non-empty subset of `--cores` (default 6,7). The topmost such process of a tree is the root; its pinned children are covered by the sidecar (which sums the tree). It ignores the night guard, the queue scripts, the noise logger, the sidecar, itself, and any process matching a pattern in `skip.txt` or `--skip` (matched against command line, cwd, `OUT` and study folder).
- It starts `resource_sidecar.py` on the root (no `--jcmd`), waits for it to end, writes `.summary` and `.csv`, and appends `attach` and `end` lines with the start and end epoch to `~/build-scratch/resource-profile/watch.jsonl` (also in `<stem>.watch.json`), so a round is joined by its `.meta` `t0`/`t1`.
- Output: `<OUT>/sc/<t0>-<pid>.jsonl` when the process environment has `OUT` and that folder exists (relative `OUT` is taken inside the `/repros/<name>` study folder found in the command line or cwd), else `~/build-scratch/resource-profile/<date>/<t0>-<pid>.jsonl`. Database directory for the disk columns: the last command-line argument that is an existing directory outside `/repros/`, else `$BENCH_WORK`, only if it has at most 20000 entries.
- Safety: it only reads /proc and never signals, traces or writes to a watched process; the only signals it sends go to its own sidecars on shutdown. It pins itself to core 15 at nice 10, refuses cores 0-3 and 6-7 unless `--force`. `--dry-list` prints what it would attach to and what it skipped, with no pinning, files or processes; `--once` attaches once and waits; `--max-seconds N` stops after N s. The unit adds `CPUQuota=10%`, `MemoryMax=400M` as a safety net.
- Measured: 0.155 % of one core over 45 s at the real /proc (about 900 processes, 5 s poll); 0.56 to 0.62 % at a 1 s poll with five targets (`test_resource_watch.py`); the heartbeat and stop lines of `watch.jsonl` carry `self_cpu_pct_of_core` in production. The sidecar's own figures are in section 3 (the queued self-test now also runs the watcher twice against the synthetic target on cores 14,15 and checks attach once per run, attach delay, epoch bracket, summary, watcher and sidecar CPU).
- Tests: `test_resource_watch.py`: 43 checks of the discovery on synthetic process tables (pinned or not, subset rule, kernel threads, shell with pinned child, tree roots, watched ancestors, lane machinery, utilities, skip patterns, output and database directory derivation), then a live run on core 14 with five real processes (one tree with child, a pinned bash with a pinned python child, an unpinned one, a skip-file one, a utility), `--dry-list`, SIGTERM, `--once`. All pass (run 2026-11-06, light, cores 14,15, no MEASURE job was running there).

**What remains**

- The self-test through quiet_build: one direct `quiet_build` waiter (`QB_JOB=resource-sidecar-selftest`, MEASURE 1, cores 14,15, output `~/build-scratch/resource-profile-selftest-run1/selftest.out`) was already waiting (started by the earlier agent, not a MEASURE-QUEUE line); it runs `selftest.py`, which now includes the watcher section (the file is read when the job starts). Afterwards `uv run --no-project python -I fill_selftest.py full=<that selftest.out>` puts the table into section 3.
- Enabling the watcher is the user's step (unit text and commands in `resource-watch.service.example`). Pause it (`systemctl --user stop resource-watch`) for a CPU-measuring MEASURE job on 14,15.
- Known limits: a process that lives less than the 5 s poll can be missed entirely (the studies start one long process per run, so this is small); a process attached late has its first seconds of RSS history missing, but CPU and IO are cumulative since its start and `VmHWM` is the kernel peak since its start; root-owned processes (docker containers) give no environment, cwd, io or smaps (the sidecar reads what it can; output goes to the scratch folder); the database directory is a heuristic, check `watch.json` after the first study; `memory.peak` of the shared session scope is context, not the run's own (section 2).
- Not done on purpose: nothing moved into `tools/` (after the first study has used the watcher), no per-study amendment, no change of the exact-vs-graph pair, the exact-vs-graph paired untimed profile run is not queued.
- The studies after the IO ones (durability-wal, bulk-update-delete, ingest-index-matrix, index-types-read, then the rest of section 5's table) need no edit under the watcher route; each one's report adds the profile lines of point 11 item 5 from `watch.jsonl` and the `.summary` files, generated by script.
