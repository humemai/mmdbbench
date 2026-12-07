<!-- REMOVE WHEN: the mini run (OUT=mini-ab1) is scored and its verdict is posted on ArcadeData/arcadedb-python#400. PREPARED 2026-11-14 19:55 KST (laptop clock), NOT RUN: nothing here has run on the mini; static checks only. -->
# Mini variant of the native UPDATE bisect: the same unit on the machine of the paper cell (solo timed study, OUT=mini-ab1)

Why. The paper cell that issue #400 is about (`l1tpc`, native wheel, single-record UPDATE through `command()`) ran on the mini. The laptop runs did not show the slowdown: `ab/ab-score.md` (fresh database) and amendment 3 (`n_crudcell`, the cell's call sequence) name no arm as update-specific slower. Section 12 of the study README lists "laptop cores 6,7 are E-cores, the mini cell runs on P-core threads 0-11" as the first difference to test. This folder runs the unit `n_crudcell` of amendment 3 on the mini, on P-core threads, as one solo timed study. Amendment 4 of the study README points here.

Unchanged, byte for byte: the four wheels and their sha256 and tree pins, the arms (A B C D and Z = A again), `bisect_ab.py`, `score.py`, `run_ab.sh`, `run_one.sh`, `prep.sh`, `env.sh`, the unit and its figures (README section 2 and amendment 3), the verdict names, the onset rule, the repetitions and the stopping rule (sections 3 and 4: rounds 0 to 12, then plus 2 while a gating figure is WEAK, cap round 20), the claims (section 7). `run_ab.sh` still checks `SHA256SUMS` at every start. What this folder adds is the host wiring around them.

## 1. The two threads: 4 and 6

Two P threads of two different physical cores (cores 2 and 3), their SMT siblings 5 and 7 left idle (`MINI_CPUS=4,6`). Alternatives: a whole core pair (6,7), or two threads of different cores. The two-core choice isolates the study better: the JVM-side threads (GC, compiler, the async writer) and the main thread each get a private L1 and L2 instead of sharing one core's ports and caches as SMT siblings, so the arm-to-arm difference cannot come from how the sibling is shared; in the cell the 12 threads sit on 6 cores and the main thread usually has its core to itself. It is also the pre-registered geometry of the lane kit (lane 2 of `{0,2} {4,6} {8,10}`), and it avoids cpu 0 (boot CPU and housekeeping). Everything that is not a timed arm (the watcher, guard calls, prep, scoring) is confined to `4,6,18,19`, so no other P core and no sibling is ever touched; the arms are pinned to `4,6` by `run_one.sh`. The cell's cpuset was `0-11`, and its process saw 12 CPUs (11 async writers and 11 LineItem buckets); here the process sees 2 CPUs, as in the laptop run (`INFO cell_load` prints both). A cpuset of 0 to 11 is not possible without changing `run_ab.sh` (it takes a pair of threads, records `ncores: 2`); it would be a follow-up study.

## 2. What differs from the laptop run (`ab2`)

| item | laptop run | mini run | why it matters |
|---|---|---|---|
| core | E cores 6,7, turbo on, about 4.0 GHz | P threads 4,6, turbo OFF, 2.5 GHz max | the first difference of section 12 |
| governor | the laptop's | `powersave`, EPP `balance_performance` (the cell's), read back and enforced | frequency behaviour under a short job |
| C-state hold | none | `/dev/cpu_dma_latency` held at 10 us by `mini_watch.py` (the cell's `BENCH_CPU_DMA_LATENCY_US=10`, `qQN01.sh:13`); idle exit latencies there are 2, 170, 200, 230 us (C1E, C6, C8, C10) | an 84 us statement that waits on a thread wake-up is exposed to it |
| isolation | night lock, quiet gate, 65 C gate | lock plus the lane kit's guard (`guard: clean`) plus a solo lease (ADMIT), a 70 C start gate, cool-down to within 2 C of the first arm, STOP files, a dead-man deadline | nothing may run beside a solo job |
| noise log | `laptop_noise.py` (collision data) | the mini's own sampler `mini_noise.py`, sliced; its samples carry no `timed_trees`, so `ab.py` says "collision check: unknown", which is not "no collision" | the guard is the isolation here, not the log |
| memory | none | systemd scope `MemoryMax=16G`, swap 0 (the cell: `--memory 16g`), heap `-Xmx8g` as before | the cell's limit |
| disk | laptop NVMe | the mini's ext4 volume under `~/studies/...` (`/tmp` there is tmpfs); the cell wrote to a container layer | untested difference |
| tools | `unzip`, locale en_US | no `unzip` on the mini: `mini/bin/unzip` (zipfile, modes kept; prep.sh still checks the tree pin); `LC_ALL=en_US.UTF-8` (the tree pins were hashed under it: under `C` the hash differs, checked) | wiring only |
| uv and Python | the laptop's cache | study-local `UV_CACHE_DIR`; the managed cpython 3.12.13 of the mini; numpy 2.5.4 fetched ONCE from PyPI by `mini_dry.sh` (about 16 MB, the only network use), then `--offline` as before | the patch level of Python may differ from the laptop's |

Not changed and still different from the cell, all in section 12: Docker, the pandas and pyarrow frames, 300,000 synthetic LineItem rows against 6.0M real ones, the `PhaseBeat` and sampler processes beside the cell, `gc.collect()` between phases.

## 3. Turbo and governor read-back

At start `mini_run.sh` requires `intel_pstate/no_turbo` = 1 and the governor and EPP of both threads, then writes them with the package temperature, the frequency, the throttle total and MemAvailable to `OUT/mini/start.txt`; the same read-back goes to `OUT/mini/end.txt`. Before every arm `night_arm_gate` appends one line (turbo, package C, governor, EPP, `scaling_cur_freq` of both threads) to `OUT/mini/gate.log` (the end of one arm is the start line of the next), and every 15 s `mini_watch.py` appends to `OUT/mini/watch.tsv`: turbo, package C, the frequency of both threads under load, the throttle total, MemAvailable. Turbo on at any time stops the run (exit 4 before an arm, a kill by the watcher during one); the numbers of a turbo-on mini are not comparable.

## 4. Lock, guard, kill switch, deadline

`mini_run.sh` refuses (exit 4, a `STUDY RUN REFUSED` line in `~/STATUS.txt`) unless: no overriding variable is set (`NUB_UNITS`, `STUDY_UNITS`, `NIGHT_DRY`, `NROUNDS`, `MAXR`, `OUT`, `CPUS`, `SCORE_NOISE`, isolate arguments, smoke scale), `MINI_UNTIL` is valid and at most 14 h ahead, no STOP file, turbo is off, the threads are two P threads of two cores, `python3 -I lanes.py guard` prints `guard: clean` (the lane kit's guard, copied to `~/studies/.../kit/lanes.py` and checked by sha256), the dry run passed for these very scripts (`dry/MINI-DRY-OK` holds the sha256 of `SHA256SUMS.mini`), MemAvailable is at least 24 GiB (cap 16 plus headroom 8), 10 GiB of disk is free, the noise sampler wrote in the last 60 s, three sha256 lists match (study, mini scripts, deployed files), and `solo-admit` answers `ADMIT OK` (a lease that the guard shows to everyone else as `solo-running` while the study lives). The timed lock is `~/studies/.../timed.lock` (flock, taken per round by `run_ab.sh`, so a second copy of the study cannot time beside the first); `night_lib_mini.sh` replaces the laptop's gates at the path `run_ab.sh` sources. Between arms the guard runs again; a refusal drops the round and the study exits 75 (resumable). The watcher stops the run within 5 s of a STOP file (`~/studies/.../STOP`, `~/ab-lanes/STOP`, `OUT/STOP`), at turbo on, at MemAvailable below 4 GiB, after two guard refusals in a row, and at the dead-man deadline plus 45 minutes. Resuming: run `mini_run.sh` again; finished runs are skipped and a half round is dropped.

## 5. Memory

Cell parity: heap `-Xmx8g -Darcadedb.txWalFlush=0` (unit `n_crudcell`, from `env.sh`), cap 16 GiB with swap 0 through `systemd-run --user --scope` when that works (`mini_dry.sh` tests it; if not, the run goes on without the cap and `start.txt` says so). The mini had 53 GiB available at 19:40 KST today.

## 6. What is NOT comparable with the laptop rows

Absolute microseconds (another core, 2.5 GHz against 4 GHz, turbo off, another power state), anything pooled across `ab2` and `mini-ab1` (read side by side, never pooled), any mini figure against the paper rows (the paper rows ran in Docker, on 12 CPUs, on real TPC-H rows). Only the ratios X/A inside this run are read, and only by the study's own rule. If the mini run shows the onset and the laptop run did not, the host (core type, frequency, C-states, thread count) is the cause class, not the wheel alone; the follow-ups are listed in section 12 of the study README.

## 7. The figure rule is unchanged

Per operation, p50 of the per-operation latencies, the first `min(20, n // 10)` left out; the ratio is the median of the per-round ratios X/A (`ab.py`, ABBA, round 0 dropped, 10,000 bootstrap resamples), Z/A is the A/A; names, gate line, parity and INFO figures as in sections 2 and 3 and amendment 3. The claims of section 7 apply, with "this mini, threads 4 and 6" in place of "this laptop".

## 8. Hours (ESTIMATE; the mini's rates are unknown)

Generated by `uv run --no-project python -I estimate_mini.py` (it runs `../estimate.py`, arithmetic on the laptop's gate2 files, and scales it with an assumed factor):

```
MINI ESTIMATE, unit n_crudcell, 5 arms (A B C D Z), one process per arm and round, solo
P = 11.9 s (laptop model of estimate.py) x 1.5 = 17.9 s: the laptop's G was 16.8 s; the factor 1.5 is ASSUMED (the lane kit's guess), nothing here is measured on the mini
G = seconds between two runs (night gate, 70 C start wait, cool-down), UNKNOWN for the mini, three assumed values

| G (s, assumed) | hours planned (rounds 0..12, 65 runs) | hours at the cap (rounds 0..20, 105 runs) |
|---|---|---|
| 10 | 0.50 | 0.81 |
| 60 | 1.41 | 2.27 |
| 180 | 3.57 | 5.77 |

Not in these hours: the score runs between rounds (seconds each, after round 12 and after every top-up pair), the one-time prep (unzip of four wheels), the dry run (mini_dry.sh, about 10 minutes).
```

`mini_dry.sh` runs one full-scale untimed process on the mini and prints the estimate again with the real seconds per process (`--p-seconds`); only G stays assumed.

## 9. Commands

Everything below is run by the owner. The mini is idle only after the CrateDB OLTP rerun (last stage `qOC32`; about 21:15 KST today); `mini_deploy.sh` starts nothing and writes only under `~/studies/native-update-bisect-20261114`.

1. Deploy, on the laptop (about 264 MB of wheels, niced and at idle IO priority, resumable; `MINI_BWLIMIT=KB/s` caps it): `cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-update-bisect-20261114 && export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh && bash mini/mini_deploy.sh`
2. Dry run (refuses until the guard is clean): `ssh mini 'bash ~/studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini/mini_dry.sh'`
3. The waiter, which does 2 and the run by itself and then hands over to the candidate builds: `ssh mini 'touch ~/cand-builds/AFTER.cancel'`, wait 60 s (the candidate waiter logs CANCELLED), then `ssh mini 'cd ~/studies/native-update-bisect-20261114 && setsid nohup bash repros/native-update-bisect-20261114/mini/after_oltp_then_study.sh > waiter.start.out 2>&1 < /dev/null & echo $! > waiter.pid'`; read `grep 'STUDY ' ~/STATUS.txt | tail`.
4. By hand instead of the waiter: `ssh mini "cd ~/studies/native-update-bisect-20261114 && MINI_UNTIL='2026-11-15 06:00' setsid nohup bash repros/native-update-bisect-20261114/mini/mini_run.sh > run.out 2>&1 < /dev/null &"`; it prints one `VERDICT: <path> | rc | GATE | stopped` line at the end.
5. Stop: `ssh mini 'touch ~/studies/native-update-bisect-20261114/STOP'` (remove the file before resuming). Collect: `rsync -a --exclude work/ mini:studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini-ab1/ ./mini-ab1/`, then read `ab-score.md` (BISECT block, `weak.txt`) before any post.

## 10. Read on the mini, read-only, 2026-11-14 (these decided the design)

- The guard refuses right now with six reasons: the stale `post3_hold.sh watchdog 275935 ... 43200` (its stopped loop is gone; the watchdog lives until about 03:20 KST on 11-15), `run_crateoltp.sh`, the candidate waiter `after_crateoltp.sh` itself (its name matches the guard's `crateoltp` rule), stage `qOC32`, `runner.py`, and two CrateDB containers. Only the watchdog outlives the CrateDB run: unless it is released (`post3_hold.sh release`, or the owner or the post3 session ends it), the guard stays dirty until 03:20 and the candidate kit's own `fetch` would refuse for the same reason. This is the owner's or the post3 session's call; the waiter here waits for the guard (up to its 12 h limit) and logs every 2 h why.
- `~/cand-builds/kit/lanes.py` is another version than the lane kit's and has no solo-lease check, so a lease of this study would not hold the candidate kit back; the waiter chains the candidate steps after the study instead.
- No `unzip`; uv 0.12.3 in `~/.local/bin`; managed cpython 3.12.13; system python3 3.14.4 (the guard's interpreter); numpy 2.5.4 is not in the default uv cache; `/tmp` is tmpfs, `~` is ext4 with 1.6 TB free; `/dev/cpu_dma_latency` is `crw-rw---- root:tk`; package sensor hwmon `coretemp` (Package id 0); turbo off, `powersave`, `balance_performance`, 2.5 GHz maximum on P, 61 GB RAM; locale `en_US.utf8` exists.

## 11. Files and layout on the mini, static checks

`~/studies/native-update-bisect-20261114/` holds `repros/native-update-bisect-20261114/` (the study as in the notes repo plus `mini/` and `mini-ab1/`), `repros/laptop-night-queue-20261022/night_lib.sh` (this folder's `night_lib_mini.sh` installed at the path `run_ab.sh` sources), `tools/` (`ab.py`, `post1_identity_check.py`), `kit/lanes.py`, `base/src/...` (the four wheels at the paths `env.sh` expects), `DEPLOY.sha256`, `uv-cache/`, `work/`, `dry/`. Files here: `mini_env.sh`, `night_lib_mini.sh`, `mini_watch.py`, `mini_run.sh`, `mini_dry.sh`, `mini_deploy.sh` (laptop side), `after_oltp_then_study.sh`, `estimate_mini.py`, `bin/unzip`, `SHA256SUMS.mini` (all of these except this file). Do not run `dry.sh` on the mini (it pins cores 14,15 and writes the laptop's marker): `mini_dry.sh` is its variant. Static checks done on the laptop, nothing run on the mini: `bash -n` of every shell file, `compile(src, name, "exec")` and pyflakes of the three Python files, the shim against the real `unzip` (same tree hash as the pin, same modes), `night_lib_mini.sh` loaded with a fake sensor and a fake guard (own lease ignored, a foreign reason and a missing verdict refused), the watcher's noise slicer and session scan, `estimate_mini.py`, `sha256sum -c SHA256SUMS` (study files unchanged). What only the mini can settle is what `mini_dry.sh` is for: numpy through the study-local cache, `systemd-run --scope`, `/dev/cpu_dma_latency`, the unzip shim on the real wheels, the engine's answers on P threads, the real seconds per process.

## 12. Variant `rebuild` (study README amendment 5): MINI_VARIANT=rebuild, OUT=mini-ab2

What changes: only the wheel behind the arm letters B, C, D (`env-rebuild.sh`: A and Z = 26.11.1 published, B = post3 CI-BUILT from run 43520464492, C = post3 PUBLISHED, D = post2 published). `MINI_VARIANT=rebuild` makes `mini_env.sh` set `NUB_ENV_VARIANT=env-rebuild.sh`, OUT `mini-ab2` and the dry-run marker `dry/MINI-DRY-OK-rebuild`; the threads 4 and 6, the guard, the lease, the deadline, the noise slice, the C-state hold, the scope and the heap are exactly as in sections 1 to 8, and so are the hours (section 8: the same 65 runs and 105 at the cap; the dry run is needed again for the four new trees). The expected readings are registered in amendment 5 before any run: B about equal to C (both SLOWER than A) = not a build effect; B about equal to A with C SLOWER = a build effect (published post3 slower than a CI build of the same commit); anything else = mixed. `score.py` prints the first line that holds as `VARIANT READING 1|2|3` (or `NO READING` when the published wheels do not both read SLOWER, as in `mini-ab1`, or a cell is WEAK or INVALID).

Commands, run by the owner (2026-11-14 21:05 KST, the CI wheel is already downloaded and checked on the laptop):
1. Laptop, check (idempotent): `cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-update-bisect-20261114 && bash fetch-rebuild.sh`
2. Deploy only the new wheel (about 62 MB, about 16 minutes at the 3.8 MB/s of 11-04) and the changed files: `bash mini/mini_deploy.sh increment` (same `export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh`).
3. On the mini (the guard must print clean; the dry run takes about 10 minutes), dry run then study in one detached line, deadline 8 h (the mini's clock is UTC, the line takes it from the mini): `ssh mini 'cd ~/studies/native-update-bisect-20261114; MINI_VARIANT=rebuild MINI_UNTIL="$(date -d "+8 hours" "+%F %H:%M")" setsid nohup bash -c "bash repros/native-update-bisect-20261114/mini/mini_dry.sh && bash repros/native-update-bisect-20261114/mini/mini_run.sh" > run-ab2.out 2>&1 < /dev/null & echo started'`. Watch: `ssh mini 'grep "STUDY " ~/STATUS.txt | tail -n 5; tail -n 3 ~/studies/native-update-bisect-20261114/run-ab2.out'`. Dry run alone, in the foreground: `ssh mini 'MINI_VARIANT=rebuild bash ~/studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini/mini_dry.sh'`. Stop, resume and kill switch as in section 9 (the resume line needs `MINI_VARIANT=rebuild` too).
4. Read: the last line of `run-ab2.out` is `VERDICT: <path> | rc | GATE | stopped`. Collect `rsync -a --exclude work/ mini:studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini-ab2/ ./mini-ab2/`, then in `ab-score.md`: first `GATE: complete` and the A/A of `n_cmd_update_cell`; then `grep -a 'VARIANT READING' ab-score.md`; then the three adjacent lines (B vs A, C vs B, D vs C) with their intervals and the table of B, C, D against A. C and D must read SLOWER as in `mini-ab1` (the replication guard); the reading is B and C against each other. Quote only numbers copied by script.

## 13. Variant `spread` (study README amendment 6): MINI_VARIANT=spread, OUT=mini-ab3

What changes: the arm set and the round order only. Eight arms (A and Z = 26.11.1 published, P = 26.11.1.post3 published, B = the CI build of run 43520464492, E F G H = four more CI builds of the same commit), one registered order per round (A bookends each pair of rounds), `run_spread.sh`, `prep_spread.sh`, `run_one_spread.sh` and `env-spread.sh` instead of `run_ab.sh`, `prep.sh`, `run_one.sh` and `env.sh`' arms; the threads 4 and 6, the guard, the lease, the deadline, the noise slice, the C-state hold, the scope and the heap are exactly as in sections 1 to 8. `MINI_VARIANT=spread` makes `mini_env.sh` set `NUB_ENV_VARIANT=env-spread.sh`, OUT `mini-ab3`, the dry-run marker `dry/MINI-DRY-OK-spread`, and the runner, prep, one-run and estimate scripts of the variant. The readings, the rule and the cost are registered in study README amendment 6; `score.py` prints `SPREAD READING` (and the release-smoke rule block) for this OUT.

Commands, run by the owner (the mini is solo for this job: start it only after the lean rerun has finished and the guard prints clean):
1. Laptop, deploy only the four new wheels (264 MB, about 69 minutes at the documented 3.8 MB per minute; `MINI_BWLIMIT=KB/s` caps it) and the changed files; it checks the sha256 of every wheel against the pins and the tsv first (`fetch-spread.sh`) and on the mini afterwards: `cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-update-bisect-20261114 && export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh && bash mini/mini_deploy.sh increment`
2. Mini, dry run and study in one detached line (the dry run takes about 10 to 15 minutes; deadline 4 h: the cap at 4 x the measured per-run bound is the last row of the estimate in amendment 6; the mini's clock is UTC, the line takes it from the mini): `ssh mini 'cd ~/studies/native-update-bisect-20261114; MINI_VARIANT=spread MINI_UNTIL="$(date -d "+4 hours" "+%F %H:%M")" setsid nohup bash -c "bash repros/native-update-bisect-20261114/mini/mini_dry.sh && bash repros/native-update-bisect-20261114/mini/mini_run.sh" > run-ab3.out 2>&1 < /dev/null & echo started'`. Dry run alone, in the foreground: `ssh mini 'MINI_VARIANT=spread bash ~/studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini/mini_dry.sh'`. Watch: `ssh mini 'grep "STUDY " ~/STATUS.txt | tail -n 5; tail -n 3 ~/studies/native-update-bisect-20261114/run-ab3.out'`. Stop, resume and kill switch as in section 9 (the resume line needs `MINI_VARIANT=spread` too).
3. Read: the last line of `run-ab3.out` is `VERDICT: <path> | rc | GATE | stopped`. Collect `rsync -a --exclude work/ mini:studies/native-update-bisect-20261114/repros/native-update-bisect-20261114/mini-ab3/ ./mini-ab3/`, then in `ab-score.md`: first `GATE: complete` and the A/A of `n_cmd_update_cell`; then `grep -a 'SPREAD READING' ab-score.md` and the block `SPREAD READING` (table of the six builds, the spread statistic, the controls with their notes, the rule with the share rejected, the replication line); quote only numbers copied by script.
4. Laptop-only wiring test of everything above except the mini's own state: `bash dry_spread.sh` in the study folder (fake wheels, fake worker, fake host; about a minute).
