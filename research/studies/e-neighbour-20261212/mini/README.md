REMOVE WHEN: the verdict of this kit is posted on humemai/mmdbbench#378 (or #618) and docs/decisions.md says what it decided. Private notes tree: never pushed.

# e-neighbour-mini-20261212: does untimed work on the E cores slow timed cells on the P cores of the mini?

Question (humemai/mmdbbench#378, #618, docs/decisions.md entry of PR #619): the rule says the E cores take untimed work (setup, loads, builds, correctness suites) beside a timed P-core pass. Whether that neighbour changes P-core timings (shared L3, memory bandwidth, package power) was never measured on this host. Written before any run. A constant changed after the first timed block makes it another study.

## 1. Design

ONE whole-host claim (cpu all: cpus 0-19, P cores 0-11 = 6 cores x 2 threads, E cores 12-19). Inside it `e_neighbour.py` starts everything itself.

- Timed copies: 6 at once, each `taskset -c` to one P-core pair, `0,1 2,3 4,5 6,7 8,9 10,11` (nothing else: no cgroup limit). Every copy is the same cell, `sqlite/key_value/ycsb_small/C.2clients` (key-value lane, SQLite, YCSB workload C read only, 1,000,000 records, 1,000,000 reads, 2 clients as processes), started through `key_value_cli.py run-one` at harness commit `694846374c1acd790f02484a08bd9e934bbdab77` (tag kit-par-small-26.12.1, the pin of the running par passes). The copies read one loaded store (read only). Run time of a copy = `exec_t1 - exec_t0` of its row. `--claim-cpus` is the whole claim (0-19), so the neighbour on the E cores is the claim's own work and is never the harness's foreign CPU.
- Arms, ABBA blocks (QUIET, LOADED, LOADED, QUIET, ...), n = 6 blocks per arm, 12 blocks. A block = start the arm's neighbour (LOADED only) and wait 10 s so the loads run at full speed, start the 6 copies at once, wait for all, stop the neighbour, then 20 s of rest before the next block (both arms alike).
  - QUIET: the E cores 12-19 idle.
  - LOADED: realistic untimed work on the E cores for the whole block, started before and stopped after it: four loops of the key-value lane's own `load` step (`key_value_cli.py load`, the harness's bulk load into a scratch store under this job's folder, `$WORK_ROOT/study/nb/`, removed after each block), each restarted as soon as it ends: slots 0 and 1 pinned to E cores 12-15 (SQLite, DuckDB), slots 2 and 3 pinned to 16-19 (SQLite, DuckDB). Each slot runs in its own `systemd-run --user --scope` with `MemoryMax=8192M`, `MemorySwapMax=0`, and CPU accounting (CPUWeight=100 turns the cpu controller on); the scope is stopped after the block and must be gone.
  - Choice made before the run: the task allowed "two concurrent load steps" and a JVM build loop as a top-up. `mvn` is not installed on the laptop, and one load step is single-threaded Python (about 1 of 8 E cores), which is too light for a neighbour, so the top-up is a second load loop per 4-core set (the four slots above) and no JVM build. Heavier is the conservative direction for this question. Expected E-core busy about half; it is measured per block and checked (section 4).
  - The neighbour's CPU seconds (cgroup CPUUsage of its scopes over the timed window) and the E-core busy share (`/proc/stat` cpus 12-19 over the same window) are recorded per block, plus the list of loads it finished and their exit codes.
- Settings fixed in `config.env` (constants): 6 copies, 6 blocks per arm, warm-up 10 s, rest 20 s, bootstrap 10,000 resamples with seed 20261212.

## 2. Readout

Per arm: the median over blocks of the block-median run time (block median = median of the 6 copies' run times); LOADED/QUIET ratio of those two medians; its 95% CI by bootstrap over blocks (each arm's blocks resampled with replacement, percentile interval); per-arm spread as in pool-aa: median over blocks of (max/min - 1) and of the CV (sample standard deviation over the mean of the 6 copies). Also per arm: median E-core busy share, E-core busy CPU seconds and neighbour CPU seconds. All of it in `verdict.md`, made by `e_neighbour.py analyze` from `blocks.jsonl`.

## 3. Validity (outside causes only)

A copy is invalid for a crash (no row, an error or wrong outcome), out of memory (killed, exit 137, or the cgroup's own kill), foreign CPU (the harness's `foreign_cores_mean` above 0.5 cores; on a whole-host claim only an unplaced process outside 0-19 could show), or package throttle above 1 percent of the copy's run time (`throttle_ms`). A block is also invalid for: a neighbour loop not running through the whole block, a load step of the neighbour that failed or was skipped (exit not 0), or foreign CPU on the E cores, meaning E-core busy CPU seconds minus the neighbour's CPU seconds above 0.5 cores over the window (QUIET: any process on the E cores). Slow, noisy or uneven is never a reason: that is what is measured. A copy on other cpus than its pair is invalid. Evidence per copy (cpuset, affinity, run time, cpu seconds, max rss, foreign CPU mean and max with top processes, throttle, temperatures, exit code, stderr tail) and per block is in `blocks.jsonl`. An invalid block is repeated at the end as an extra block of the same arm, at most 2 extras per arm; a third invalid block of one arm stops that arm, reported as short.

## 4. Rule (written before the run)

Untimed work on the E cores may run beside timed P-core cells if all of: the LOADED/QUIET ratio is within 0.98 to 1.02; the upper bound of its 95% CI is at most 1.03; both arms have 6 valid blocks; the neighbour check holds (median E-core busy share of LOADED at least 0.30 and of QUIET at most 0.05, so that LOADED was loaded and QUIET quiet). The last line of `verdict.md` is `Untimed work on the E cores may run beside timed P-core cells: True` or `False`. Otherwise the E cores stay idle during a timed pass, and docs/decisions.md says so. A False is a result, not a failure of the kit. A False caused by the neighbour check alone is stated as such in the post (the table shows the check column).

Known limits, stated now: one cell (SQLite read only, cache-friendly, mostly CPU and L3 bound) is the probe, so memory-bandwidth-heavy P-core cells could be hit harder than it shows; the neighbour is load steps of two engines, not builds or correctness suites; the mini's cooling is as it is (no access).

## 5. Run

Worker only, never by hand: `bash ./run_ab.sh` with OUT=en, HUMEM_HOST_CPU, HUMEM_HOST_MEMORY_GB and HUMEM_HOST_CPUS=0-19 (one whole-host claim, cpu all, memory 40 GB: 6 copies x 4 GB cap plus the four neighbour scopes). First `sha256sum -c SHA256SUMS` (the script does it). Last line of `en/run.log`: `FINAL PASS en` or `FINAL FAIL en rc=N`. Results in `en/`: `blocks.jsonl`, `blocks.json`, `verdict.json`, `verdict.md`, `params.json`, `nb-logs/`. Stores and run folders stay in `$HOME/build-scratch/e-neighbour-mini-20261212`. The harness is cloned at the pinned commit from GitHub, the traces are made by the harness (`make-inputs`, about two minutes) and SQLite is loaded by it, all untimed before the first block. Needs `uv`, network for the first run (duckdb==2.0.1 for the neighbour), and `systemd-run --user` with the cpu and memory controllers delegated (the same condition pool mode has).

Time: smoke on the laptop shows only the fixed parts (see smoke/run.log). Estimate for the mini: setup about 5 min, 12 blocks of (10 s warm-up on LOADED, the run time of the cell with 6 at once, about 3 s start, 20 s rest), an estimate of 1 min per block that the first run replaces: est_hours 0.6 to 0.75 in total (limit 1.5 h).

Smoke (laptop, never data): `systemd-run --user --scope -p MemoryMax=6G nice -n 19 env OUT=smoke bash ./run_ab.sh` (laptop has 16 cores of one thread each, so the smoke uses claim 0-7, copy on 0,1, neighbour on 4-7, tiny profile of 1000 records, no real mini cores).
