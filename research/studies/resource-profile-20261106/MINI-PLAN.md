# Resource profile on the mini: cgroup variant (prepared 2026-11-06, NOT deployed, nothing was run on the mini)

REMOVE WHEN: the variant is deployed and moved into `tools/` (this file then becomes the record), or the standard (DECISIONS #240 point 11) is dropped. Companion of `PROPOSAL.md` (laptop, process-tree sampler). The laptop files `resource_sidecar.py` and `resource_watch.py` are unchanged; the new files import small helpers from `resource_sidecar.py`.

## 1. Hard rules kept

Only read-only ssh was used on the mini (`ls`, `cat` of `/sys/fs/cgroup` and `/proc` files, `docker ps --format`, `docker inspect --format`, `lscpu`, `ps -eo`, `systemctl --user list-timers`/`list-units`). Nothing was installed, copied, started, killed or reniced there. The mini is mid paper pass (qC22 running at the time) and its instrument and idle cores stay as they are until the user says otherwise (memory: mini-idle-cores-stay-idle, mini-reorders-without-asking).

## 2. Files (all in this folder, none on the mini)

| file | role |
|---|---|
| `resource_cgroup_sidecar.py` | samples ONE cgroup v2 (a container scope, a cgroup dir, a docker id or a pid's cgroup) at a self-tuned cadence (own CPU under 0.8 % of one core, start-up included, same contract as the laptop sidecar); same column names as `resource_sidecar.py` where the meaning is the same; ends by itself when the cgroup empties or vanishes |
| `resource_watch_docker.py` | discovery: lists `/sys/fs/cgroup/system.slice/docker-*.scope` every 5 s, takes scopes whose cpuset is a non-empty subset of `--cores` (default 0-11), identifies a NEW one once (`docker inspect --format`, labels `dbbench=1` and `dbbench.runner=<pid>`), and starts a cgroup sidecar per container |
| `mini-resource-watch.service.example` | systemd user unit text (CPUAffinity=19, Nice=10, CPUQuota=5 %, MemoryMax=200M), not installed |
| `test_cgroup_tools.py` | part A: pure tests on REAL mini files and a real `docker inspect` (fixtures in `fixtures/mini-20261106/`), 44 checks, passed on the laptop (no process started); part B (`--live`): fake cgroup dir, real transient systemd user scopes, the watcher over them; NOT RUN yet (section 8) |
| `run_cgroup_selftest_queued.sh` | part B as a MEASURE-QUEUE line on cores 12,13 |
| `fixtures/mini-20261106/` | the cgroup files and the `docker inspect` of container `cli-l3d_sqlite_vec_dense_search_deep10m_r3` read on 2026-11-06 |

To deploy later, copy three files into `~/resource-profile/bin/` on the mini (outside the git tree): `resource_sidecar.py`, `resource_cgroup_sidecar.py`, `resource_watch_docker.py`; nothing else is imported at run time (the tests, fixtures and unit file stay on the laptop).

## 3. What the mini is, read-only (commands in the last column)

| fact | value | command |
|---|---|---|
| CPU | i9-12900HK, 20 CPUs, P-threads 0-11 (cores in pairs: 4-5 are siblings), E-cores 12-19 (one thread each), `no_turbo=1`, hot: `x86_pkg_temp` 79 C while one cell ran | `ssh mini lscpu`; `cat /sys/devices/system/cpu/cpu4/topology/thread_siblings_list /sys/devices/system/cpu/cpu12/topology/thread_siblings_list /sys/devices/system/cpu/intel_pstate/no_turbo`; `cat /sys/class/thermal/thermal_zone*/{type,temp}` |
| cgroup | v2 (`cgroup2fs`), systemd driver, controllers `cpuset cpu io memory hugetlb pids rdma misc dmem`, user manager has `cpu memory pids` | `stat -fc %T /sys/fs/cgroup`; `docker info --format '{{.CgroupDriver}} {{.CgroupVersion}}'`; `cat .../user@1000.service/cgroup.controllers` |
| user | `tk` uid 1000, groups include `docker` (983), so `docker inspect` works; the user systemd instance runs (`Linger=yes`); no `uv`, system `python3` is 3.14.4 | `id`; `loginctl show-user tk -p Linger`; `/usr/bin/python3 --version` |
| the paper cell | container `cli-<run_id>` with labels `dbbench=1`, `dbbench.runner=<runner pid>`; `--cpuset-cpus 0-11`; memory cap 38654705664 (36 GiB); no CPU quota (`cpu.max` = `max 100000`); `pids.max` 75228; bind mounts `/data` (ro), `/work` (the whole `benchmarks/experiments` tree, rw), `/memprobe` | `docker ps --format '{{.ID}} {{.Names}} {{.Image}} {{.Status}}'`; `docker inspect <name> --format '{{json .Config.Labels}}\|{{.HostConfig.CpusetCpus}}\|{{.HostConfig.Memory}}\|{{json .Mounts}}'` |
| scope path | `/sys/fs/cgroup/system.slice/docker-<64 hex id>.scope`, the same path `runner.cgroup_dir()` uses | `ls -ld` of it |
| cgroup files `tk` can read | `memory.current memory.peak memory.stat memory.swap.current memory.events memory.pressure cpu.stat cpu.pressure io.stat io.pressure pids.current pids.peak pids.events cpuset.cpus(.effective) cgroup.events cgroup.procs memory.max memory.high cpu.max pids.max` | `cat` of each (all returned content); `memory.peak` is `-rw-r--r-- root`: readable, not resettable by `tk` |
| what `tk` cannot read | `/proc/<container pid>/{io,smaps_rollup,environ,cwd,exe,root}`: Permission denied (the process is root). `/proc/<pid>/{status,stat,cmdline}` are readable. `/var/lib/docker/{overlay2,volumes}` are root-only | `cat`/`ls` of each as `tk` |
| consequence | the laptop watcher/sidecar (process tree, `/proc/PID/io`, `smaps_rollup`, environ for `OUT`) cannot work on the mini; the cgroup variant gets memory, CPU, IO, pids and pressure from cgroup files instead. No PSS, no per-process split, no database directory walk (the data lives in the container, `docker inspect` has no `GraphDriver` entry here and the volumes are root-only; the harness measures disk itself with `container_disk()`) | |
| how the pass runs | `~/stages-2611c/qCnn.sh` (141 files), started by `launch.sh` (`setsid nohup`), each waits for its predecessor; the live ancestry is `python3 runner.py --lanes l3d --scale deep10m --backends sqlite_vec_dense ...` <- `bash qC22.sh` <- `bash reorder_2611.sh` (pid 271711, parent 1). The runner is NOT pinned (`Cpus_allowed_list` 0-19, nice 5); only the containers carry the cpuset 0-11. `~/STATUS.txt` has the `TEMP GATE` line the user's mini-wear tracker parses | `ps -eo pid,ppid,user,psr,ni,args`; `cat /proc/1124299/status`; walk of `/proc/<pid>/stat` ppids; `tail ~/STATUS.txt` |
| helpers already on the mini | `mini_noise.py` (pid 647616, pinned 16-19, nice 19, for 13 days); `mini-wear-sample.timer` every 5 min (`Nice=19`, `IOSchedulingClass=idle`, unpinned); `backup-repos.timer`; btop sessions of the user | `ps -eo pid,psr,ni,args`; `systemctl --user list-timers`; `cat ~/.config/systemd/user/mini-wear-sample.*` |
| what the harness already records | per container: a 0.25 s `CgroupSampler` thread in the runner (memory.current, memory.peak, memory.stat anon/file/shmem, io.stat, cpu.stat), phase-end readings by `memory_probe.py` (anon + shmem owned memory per phase, peak reset refused on the mini), disk per phase (`container_disk`), thermal start/end | `runner.py` lines 2350-2480, 3620; `memory_probe.py` docstring |

Finding to verify (not claimed as settled): `io.stat` of the live container lists the SAME bytes on two stacked devices (`259:0` the nvme disk and `252:0` the LVM device on it: wbytes 8691597312 on both, 2026-11-06 ~02:35 UTC). `runner.read_io_stat()` sums over devices, so `io_*_write_mib` in rows (the last row I read has `io_load_write_mib` 16577.7 against 3899 MiB of data) may count each byte twice. The sidecar writes both the sum (harness definition) and the busiest single device (`io_write_b_max`), so the first profiled cell settles it. Check it against the current harness before anyone cites `io_*_mib` as write amplification.

## 4. Design

**Sampling (cgroup mode).** `resource_cgroup_sidecar.py` reads the files above at a 1 s tick (the fast class costs about 0.3 ms per tick), and the thermal, frequency, system pressure files (and `--dbdir`, normally absent) every 2 s, stretched by the same credit gate and cap as the laptop sidecar so that its own CPU, start-up included, stays under 0.8 % of one core. Columns: see the docstring; the join-compatible ones keep the laptop names (`cg_mem_mib`, `cg_peak_mib`, `cg_anon_mib`, `cg_file_mib`, `cg_shmem_mib`, `cpu_user_s`, `cpu_sys_s`, `io_read_b`, `io_write_b`, `mem_avail_mib`, `cached_mib`, `dirty_mib`, `load1`, `runq`, `pkg_c`, `throttle_ms`, `freq_khz`). New ones: kernel memory, mapped/dirty/writeback file pages, swap, page faults, `cpu_usage_s`, CFS throttling (`nr_throttled`, `throttled_s`; 0 here since there is no quota), pids and `pids_peak`, memory events (`high max oom oom_kill`), cgroup and system PSI totals. `cpu.stat` and `io.stat` are cumulative since the container started, so a late attach loses nothing; `memory.peak` is read, never reset.

**Discovery.** One `os.listdir`-class glob per 5 s poll; a docker scope is looked at once (a new name), its `cpuset.cpus.effective` read (not a subset of 0-11 means the helper containers, `docker run --rm alpine` cleanups and anything unpinned are left alone), then one `docker inspect --format` (about 20 ms, a go binary running on core 19 because the child inherits the affinity). It never runs `docker ps`. A container without `dbbench=1` is skipped. A scope whose cpuset read is empty is retried (it may still be filling); a short-lived container (under one poll) is missed.

**Identity.** `cli-<run_id>` and `srv-<run_id>` give role, run id and rep (`_r<N>`); other names are side containers (`sc`). The label `dbbench.runner` is the runner pid: its `/proc/<pid>/cmdline` (readable) gives lanes, scale, backends, workloads, reps, results file; its ancestors give the stage (`bash qC22.sh` gives `qC22`). Tested on the real qC22 inspect and a real command line.

**Where it writes.** Only under `--outroot` (default `~/resource-profile/out`): `<stage>/<run_id>/<role>-<cid12>.{jsonl,csv,summary,err,watch.json}` plus `watch.jsonl`, the registry (attach, end, heartbeat every 10 min with the watcher's own CPU, stop). An outroot inside a `benchmarks/experiments` tree is refused. Nothing goes into `results/`, `STATUS.txt` or the git tree (a dirty tree aborts queue scripts; the `TEMP GATE` line stays untouched). Rows join to the harness by `run_id` (the row field) and by the attach/end epochs.

**Placement.** Core 19 (an E-core outside the paper cpuset 0-11, single thread, the same group 16-19 where `mini_noise.py` already runs), nice 10, user `tk`; the unit sets `CPUAffinity=19` so even interpreter start-up stays off 0-11. Both programs refuse a core inside `--cores`. Unit safety net: `CPUQuota=5%`, `MemoryMax=200M`, `TasksMax=64`. It is a user unit (no root, Linger already on), started by hand, not enabled.

## 5. Risks

1. **The user's rule that idle E-cores stay idle.** This adds a process on core 19 while a timed cell runs. It is a reader (tens of hundredths of a percent of one E-core; `mini_noise.py` and `mini-wear-sample` already do comparable work), but it is the user's decision, not a technicality (section 10).
2. **Thermal.** The mini sits at 79 C with one cell and the pass is gated at 70 C at cell start. A sampler on core 19 adds heat that is hard to separate from noise; section 6 B checks package temperature and throttle time with and without it, not by argument.
3. **Docker daemon side of `docker inspect`.** The CLI runs on core 19, but `dockerd` and `containerd` are unpinned (0-19) and the call lands at container start, inside the cell's first seconds. One read-only call per container; measured in section 6 A (dockerd CPU ticks around one call).
4. **The harness's own sampler already reads the same files at 4 Hz** on the runner (unpinned, nice 5), so ours adds a second reader of cgroup counters. Counter reads take no lock on the container; still counted in 6 A.
5. **Double counted `io.stat`** (section 3): our `io_write_b` repeats the harness definition on purpose; the `_max` column is the alternative. No decision about the harness is taken here.
6. **Late attach**: up to 5 s after the container starts; cumulative counters are exact, the first seconds of the memory series are missing. `memory.peak` covers the whole life.
7. **Not seen**: processes inside the container, PSS, heap, anything per phase. The harness (`memory_probe.py`) owns phase-end memory; this profile is a time series and a set of pressure/CPU/IO totals around it, information only.
8. **Python 3.14 on the mini** versus the laptop's uv Python: the scripts are standard library only; part A passes on the laptop's interpreter; run part A again on the mini (`python3 -I test_cgroup_tools.py --no-live`, pure, no process started, read-only) as the first step after deployment is allowed, before the first live attach.
9. **The live tests (part B) have not run** (section 8).

## 6. The checks that prove it adds no measurable noise (plan for AFTER the paper pass; none may run on the mini now)

Pre-register it like a timed study (DECISIONS #240: A/A, figure roles, intersection rule, stopping rule, non-inferiority), in a README beside the run, before any cell starts.

A. **Cost on an idle mini, no cell running (30 min).** Start the unit, wait; read `watch.jsonl` heartbeats (`self_cpu_pct_of_core`, expected well under 0.5 %), `ps -o psr,ni` and `taskset -cp` of the watcher (19, nice 10), `/proc/<dockerd pid>/stat` utime+stime before and after one `docker inspect` of a pinned throwaway container, and the cgroup `cpu.stat` of the unit (`usage_usec` over 30 min).

B. **Interleaved A/B on one cheap cell** (the smallest real stage cell, wall at most about 5 minutes, same image, same cpuset 0-11, run through `runner.py` with its own `--results-file`, never into the paper rows): arms `watch-off` and `watch-on`, rounds alternate (`off on on off ...`, at least 10 per arm because the claim is non-inferiority within 1 %, repetitions-scale-with-the-claim), a preceding A/A (`off` against `off`, 10 per arm) to learn the noise floor. Figures: cell wall, load, index-build and query times and p50/p99 from the row, plus `throttle_ms` and `pkg_c` per round (each round's start gate as the stages do). Verdict by `ab.py` on mini (`~/ab-2610/tools/ab.py`, with `mini_noise.py` samples): non-inferior when the interval of the on/off median ratio lies inside 1.00 +- 0.01 on the pre-registered gating figures, and the throttle and temperature figures show no shift in the A/A-aware sense. A shift, or an interval wider than the margin, means: widen the claim rule (more rounds) or do not run the watcher during timed cells (it may still run between stages).

C. **Direct evidence in every profiled round**: the sidecar's own summary (`sidecar_cpu_pct_of_core`, `budget_met=1`), `mini_noise.py` foreign-CPU groups for 0-11 (the sidecar sits in its E group), the watcher registry showing which cell it attached to and when.

D. **Containment**: a cell run with the unit stopped must be byte-for-byte the same procedure (the unit is independent of the stage scripts: no stage script, `launch.sh`, runner, pin or STATUS format changes).

## 7. Files and tools the mini does not get

No `uv`, no repo clone changes, no stage or runner edit, no `reorder` or queue change. The harness rows are never rewritten; the profile is a separate folder joined afterwards by script (numbers copied by script, never typed).

## 8. Test results (2026-11-06, laptop)

| test | where | result |
|---|---|---|
| compile (`compile(src, name, "exec")`) and pyflakes of the three new .py files and the test | laptop | clean |
| part A of `test_cgroup_tools.py` (44 checks: real `io.stat`, `memory.stat`, `cpu.stat`, pressure and events files from the mini, a real `docker inspect` of the qC22 container, a fake cgroup dir, name/role/rep parsing, runner arguments of the real qC22 command line, stage from the real ancestry, output path derivation and the refusal of an outroot inside the harness tree, the discovery rules on synthetic scope tables incl. unpinned, empty, seen and other-core cases) | laptop, pure, no process started | TESTS PASS |
| `bash -n` of `run_cgroup_selftest_queued.sh` | laptop | ok |
| part B (live; fake cgroup dir with the sidecar from start to "cgroup empty" and the self-tuning CPU figure, a real transient systemd scope with `MemoryMax=1G`, a 200 MiB anon touch, a busy loop and a child, the watcher over two scopes (one pinned to 12, one unpinned) with a stub qC99 stage and runner) | 2026-11-06 12:20 through the queue (cores 12,13): all checks pass. Two B3 failures on the first runs were test errors: the test units carried a `cgtest-` prefix so the harness-name parser saw a side container, then a re-run found the previous run output in the same base (the test now removes its outroot first). No code change. |

Queue line (add above the first gated line, then run the queue review the rule asks for):
`cgroup-sidecar-selftest | 0 | 1 | 2 | 12,13 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/resource-profile-20261106/run_cgroup_selftest_queued.sh $BUILD_SCRATCH/cgroup-sidecar-selftest-1`
Results land in `$BUILD_SCRATCH/cgroup-sidecar-selftest-1/test.out`; the user's laptop `resource-watch` service is not touched (the test pins its target to 12 and its tools to 13; the service watches 6,7 and sits on 15). Known risks of the untested part: the transient scope path glob (`user@UID.service/*/cgtest-*.scope`), `systemd-run --scope` placing the process before `taskset` pins it (the watcher starts 2 s later), and a busy laptop core 12 lowering the busy loop's CPU share (the check is `> 3 s`).

## 9. Deployment steps for AFTER the paper pass (about Nov 17 or later; each step needs the user's go on the mini)

1. Wait for the last `qCnn ALL-DONE` of the paper passes (and the four-arm pass) in `~/STATUS.txt`, and for the user's decision (section 10). Nothing below runs while a timed stage runs.
2. Laptop: run part B through the queue (section 8) and fix what it finds; run `pyflakes` and part A again; commit `.notes` with explicit paths.
3. Mini, read-only first: re-check section 3 (`docker inspect` still has the label and the cpuset; `io.stat`, `memory.peak` readable; `no_turbo=1`; no stage running; `git status` of the repo clean).
4. Copy the three scripts to `~/resource-profile/bin/` (`scp` from the laptop, explicit names, not the repo tree), `chmod 644`, run part A there (`python3 -I test_cgroup_tools.py --no-live` needs the fixtures: copy `fixtures/` too, then remove them).
5. `resource_watch_docker.py --dry-list` while a pinned throwaway container runs (`docker run --rm -d --cpuset-cpus 0-11 --label dbbench=1 --label dbbench.runner=1 alpine sleep 120`, after the pass): it must list it with the stage `nostage`, and leave an unpinned one alone. Stop the container.
6. Install the unit text (`mini-resource-watch.service.example` to `~/.config/systemd/user/resource-watch-docker.service`), `systemctl --user daemon-reload`, start it (no `enable`). Run checks 6 A, then 6 B (pre-registered README first), keeping the harness rows apart.
7. Only if 6 B passes: allow it during timed cells of later studies; add the profile lines to each report by script from `watch.jsonl` and the `.summary` files; write the verdict into DECISIONS #240 (amendment) and CORES-style notes for the mini; move the tools to `tools/`.
8. If it fails or the user says no: `systemctl --user stop resource-watch-docker`, delete `~/resource-profile`, record the result here.

## 10. Decisions for the user

1. May a reader process run on E-core 19 while timed cells run (the "idle E-cores stay idle" rule of 2026-10-03)? Recommendation: yes only after 6 A and 6 B pass; until then, run it only between stages or on untimed profile cells.
2. Core 19, or 18 (the group 16-19 already holds `mini_noise.py`)?
3. Is the 1 % non-inferiority margin on cell wall and query latency the right bar, or should the profile also be held to "no change in `throttle_ms`"?
4. Should the harness's possibly double-counted `io_*_mib` (section 3) be checked now by the harness owner (this session, upstream PR #559 area), before the profile reuses the definition?
5. Part B: add the queue line (section 8) now, at the position the queue review picks, or wait until the lane is quiet?

## 11. Decisions of the user, 2026-11-06 12:01 KST

- Deploy to the mini only after the paper pass (about 2026-11-17 or later), after the interleaved on/off check of section 6. Not during the four-arm pass, and not before the live test (queue line `cgroup-sidecar-selftest`) has passed on the laptop.
- Reader on E-core 19 (the mini's noise logger already sits on 16-19); margin 1% non-inferiority on cell wall time and query latency, `throttle_ms` unchanged.
- The harness double count of `io.stat` (section 3) is reported on #555 and fixed with #559, not before the paper pass.
