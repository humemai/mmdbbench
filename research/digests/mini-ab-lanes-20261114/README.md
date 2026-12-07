<!-- REMOVE WHEN: the lanes decision (pilot verdict, DECISIONS) is made and the nine PR studies are scored, or the campaign ends and the mini is no longer shared. PREPARED 2026-11-14 16:28 KST (`date` read), NOT RUN: nothing in this folder has run on the mini, no benchmark and no container ran on the laptop. -->
# Parallel timed A/B lanes on the mini (kit, pilot, estimates)

The owner's idea, 2026-11-14: "we can massively parallelize timed shits with multiple agents on mini ... if we make sure what we do (temperature, random runs, core usage)". This folder is the kit and a pilot that tests whether it is valid. The mini is read-only for me until the owner says go; the post3 rerun and then the CrateDB OLTP rerun (campaign cells, cpuset 0-11) hold it until about 21:00 KST today. The kit REFUSES to start while any campaign process is alive (section 4).

## 1. Decided versus assumed

| item | status | where |
|---|---|---|
| A/B metric: ratio B/A of per-operation time, ABBA, A/A control (Z) in every unit, `tools/ab.py --noise`, round 0 dropped | DECIDED (laptop rule, DECISIONS #240, #308, #321, #324), carried byte for byte: the pilot runs the laptop's own `score.py` and `ab.py` | section 3 |
| validity: at least 10 clean pairs, 95% interval no wider than 0.10 x median, clean A/A; WEAK at the cap is never reported | DECIDED (same) | `pilot/score.py` |
| nothing beside a campaign cell; one timed job at a time while the campaign runs; turbo off asserted | DECIDED (memory mini-idle-cores-stay-idle, CORES.md) | the guard, section 4 |
| one logical CPU per physical core per lane, no two lanes on SMT siblings, E cores 12-19 for the OS and the harness | DECIDED (the owner's brief) | section 2 |
| lane shape: 2 physical P cores per lane (same two-core shape as the laptop lane; `ab.py` normalises its throttle rule per 2 cores) and so N = 3 | MY PROPOSAL, derived from the topology | section 2 |
| 70 C package gate, poll 10 s, cap 900 s, then go on and record `gate_ok` (the campaign's `temp_gate`, read in `make_2611_stages.py`) | DECIDED for the pilot (the owner named 70 C and "as the campaign stages do") | `lanes.py` `temp_gate` |
| lane cap 12 GiB (`systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=0`), heap 50 percent of the cap | ASSUMED: the workloads peak below 700 MiB (gate2 resource profile), so the cap only protects the neighbours; scope support is read from cgroup.controllers (`cpu memory pids` delegated to user-1000), NOT tested (read-only) | `lanes.sh preflight` tests it |
| seeded randomisation: lane start offset 0..900 s, per unit round jitter 0..20 s, per round shuffle of the unit order, start tickets 5 s apart | MY DESIGN, new against the laptop (the laptop has one lane and a fixed unit order); unit order has no statistical role | section 2 |
| the mini runs the glue figures about 1.5x slower than the laptop's E-cores 6,7 | ASSUMED (P thread at 2.5 GHz, turbo off, against 4.0 GHz E cores); the pilot prints the real ratio | section 8 |
| replication thresholds R1 to R6 | MY DRAFT, written before any run; the owner may change them before the first run | section 6 |

## 2. Topology, lane layout, randomisation (read 2026-11-14 on the mini, read-only)

i9-12900HK: 20 CPUs, 14 cores. P cores = CPUs 0-11 as six physical cores with SMT siblings `0-1 2-3 4-5 6-7 8-9 10-11` (`thread_siblings_list`, `/sys/devices/cpu_core/cpus`), E cores = CPUs 12-19 (eight physical, no SMT, two L2 clusters 12-15 and 16-19, max 1.8 GHz). L2 11.5 MiB in 8 instances (private per P core), L3 24 MiB shared by everything. Turbo off (`intel_pstate/no_turbo` = 1), governor `powersave`, P max 2.5 GHz. Package sensor: hwmon `coretemp` `temp1_input`; per-CPU `thermal_throttle/core_throttle_total_time_ms` exists. IRQ counts are spread evenly (no hot CPU 0), so cpu 0 is not avoided. 61 GB RAM, 58 GB available when read, 7 GB swap, user systemd 259, `uv` 0.12.3, system `python3` 3.14.4, `~/.local/bin/python3.12`, no `java`.

| lane | timed CPUs (one logical CPU per physical core) | idle SMT siblings |
|---|---|---|
| 1 | 0, 2 | 1, 3 |
| 2 | 4, 6 | 5, 7 |
| 3 | 8, 10 | 9, 11 |
| harness (supervisor, sampler, orchestrators, scoring, prep) | E cores 18, 19 | E 12-17 stay idle |

N = floor(6 physical P cores / 2) = 3 at most; N = 3 is the proposal, N = 2 and N = 1 are pre-registered fallbacks (`lane_sets` in `pilot/study.json`). `lanes.py topology` derives all of this from `/sys` and asserts disjoint lanes, P threads only, no two lanes on SMT siblings, nothing on the harness cores.

What parallelism adds is noise, not bias, by construction: the three arms of one unit round run back to back in ONE lane on the same two CPUs (ABBA rotation as the laptop), so the other lanes are a covariate that changes between rounds, not an arm-specific effect; the start offset (seeded, 0..900 s), the jitter before every unit round (0..20 s), the per round unit order (seeded permutation) and the start ticket (no two arms of any lane start within 5 s: JVM start-up and imports are the heavy phases) keep one study's arms from aligning with another study's phases. Offsets, jitter and orders come from SHA-256 of `seed|lane|purpose|round`, so `lanes.sh plan SEED` prints them before a run and the lane records its offset in `arms.txt`. What stays uncontrolled: the shared L3, memory bandwidth, the package temperature and power budget, and the OS on the SMT siblings (recorded: the sampler logs foreign CPU on the siblings and marks the sample noisy above 0.25 core).

Before and after every arm the lane records package temperature (start and end), the lane CPUs' `scaling_cur_freq` (start and end), the throttle delta, `no_turbo`, the gate wait and `gate_ok` in the arm's `.meta` (the template's fields plus these); the sampler adds a 2 s series of temperature, lane frequency, throttle, foreign CPU, timed trees and other-benchmark CPU per lane. The lane re-checks turbo (must be off) before every arm and halts if it is on.

## 3. What the lane runner does (`lanes.py run`, one process per lane)

A generic runner for any study folder in the template format: `study.json` (units with arms, `lane_sets`, rounds 0..12, cap 20, top-up +2 while a gating figure is WEAK, `run_one`, `check_line`, `score` command, `files`), a `run_one.sh UNIT ARM` and the study's own `score.py`; `SHA256SUMS` of the study is checked at every start (a changed script is refused, #240 point 8). Per arm: kill switch, deadline, turbo, guard; the 70 C gate; the template's cool-down to within 2 C of the first arm; the start ticket; the arm in a fresh process group under `systemd-run --user --scope` with `MemoryMax`, `MemorySwapMax=0`, pinned by the study's `run_one.sh` with the lane's CPUs; `.txt`, `.err`, `.meta` in the template's format; three runs in a row without the check line halt the lane. An incomplete unit round is dropped whole at every start and when a halt hits it; finished runs are skipped (resumable). Scoring runs the study's `score.py` with `SCORE_NOISE` = that lane's own noise log, so `ab.py --noise` drops pairs overlapped by foreign CPU, a second pinned tree (COLLISION) or other benchmark CPU exactly as on the laptop; the other lanes are NOT foreign (they descend from the lane orchestrators), so they never drop a pair, they only add noise the A/A control and the interval measure.

## 4. Guards: refusal, kill switch, dead-man, memory (`lanes.sh`, `lanes.py guard`, `lanes.py watch`)

| guard | behaviour |
|---|---|
| refusal at start | `lanes.sh start`, `prep` and `remote.sh deploy` exit 4 while ANY of these is alive (interpreter processes only, stopped ones count, zombies do not): `bash q<letters><digits>.sh` stage; `runner.py`; `post3_rerun/after_idle/after_stage/hold/driver` and `run_post3.sh`; cratedb OLTP drivers (`crateoltp`, `cratedb*.py/sh`); the lane-chain scripts (`fallback_chain`, `fallback_stage`, `lane_queue`, `stage_mode`, `final_marker`); `mini_relaunch/reorder/rerun/seq/gate/restore/seed*.sh`; anything run from `/stages-2611c/`, the `*-wt` worktrees; any process whose command line names a `~/*.go` file (a waiter on a go file; the go files themselves persist after use, 0-byte `POST3.go` and `COMPRERUN.go` exist now, so file presence is NOT the signal); any running docker container (a cell runs in one; `~/ab-lanes/conf/docker_ok.txt` may list names that are fine); `docker ps` failing counts (fail closed). The held qC49 stage (SIGSTOP, #332) counts as alive. The kit's own worker `post3_ab.py` and `lanes.py` processes are excluded by name |
| refusal while running | the guard runs in every lane every 5 s and in the supervisor every 5 s: a campaign process that appears stops every lane (process trees and the lane's systemd scope killed), `STOPPED` and `watch.log` name the reason; unit rounds in flight are dropped |
| kill switch | `~/ab-lanes/STOP` (all runs, no start) or `runs/<id>/STOP`; `lanes.sh kill-switch on`; the campaign side may `touch` it too |
| dead-man deadline | `--until` is mandatory, at most 14 h ahead; no unit round starts after it; the supervisor kills everything at until + 30 min |
| memory | cap per lane in a scope; start refused below N x cap + 8 GiB available; the supervisor stops all lanes below 4 GiB available |
| scope of writes | the kit writes only under `~/ab-lanes` (`runs studies tools wheels work tmp conf uv-cache`); `UV_CACHE_DIR` is inside it. Exception, stated: the JVM's own `/tmp/hsperfdata_tk` files, removed at exit. Nothing in `~/.cache/uv`, `~/build-scratch`, `~/ab-2610` or the campaign folders is touched |

## 5. The pilot: reproduce the laptop gate2 figures on the mini, 3 lanes at once

**Study.** `pilot/` = `post3-glue-ab-laptop-20261114` OUT=`gate2` (the post3 release gate): A and Z = released `26.11.1.post2` wheels, B = the wheels CI built for `55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d` (`pilot/env.sh`). `post3_ab.py` and `score.py` are byte-identical copies (sha256 verified when copied); `run_one.sh`, `prep.sh`, `env.sh` are the mini variants (lane CPUs from the runner, native heap 50 percent of the lane cap instead of 50 percent of MemTotal, the lanes' uv cache, `LC_ALL=C` tree hash). Tree pins: the four unpacked trees of the laptop run, hashed in C order (the template's default-locale hash is not reproducible on another locale), so `prep.sh` proves the mini measures the same bytes as gate2.

**Which B: the CI-built wheels (what gate2 measured), not the published ones.** Read by script 2026-11-14: the published native wheel differs from the CI one in `arcadedb/_native/libarcadedb.so` (another binary) and `RECORD`; the published JVM wheel differs in `arcadedb-python-bridge.jar` only by timestamps (all 23 member CRCs equal) and the dist-info name; every Python file is identical in both pairs. So "same engine, same glue" holds for the JVM pair and for the Python files, but NOT for the native `.so` bytes. The pilot asks "does the host and the parallelism reproduce gate2", so B must be gate2's bytes. The published wheels are what the paper cells use; the CI-to-published `.so` question is a separate check (decision D3).

**Lane sets (pre-registered, `pilot/study.json`, by longest processing time from the laptop's logged per-process seconds; `n_ctl` runs in every lane).**

| N | lane 1 | lane 2 | lane 3 |
|---|---|---|---|
| 3 | j_ins_ts, n_vec, n_ctl | j_rd_tagged, n_upd, n_ctl | j_rd_plain, j_ctl, n_tx, n_ctl |
| 2 | j_ins_ts, j_ctl, n_upd, n_tx, n_vec, n_ctl | j_rd_tagged, j_rd_plain, n_ctl | |
| 1 | all eight units | | |
| solo | n_tx, j_ins_ts, n_ctl, alone on the machine, lane 1's CPUs | | |

The solo set is a CPU-bound native micro unit, the memory-bandwidth-heavy JVM bulk insert (the most likely victim of a noisy neighbour) and the shared control. The order of the solo and the parallel phase is the seed's (`lanes.sh plan SEED` prints `phase_order`); at least 20 minutes of idle between phases is not enforced, the 70 C gate does that.

## 6. The replication rule (written before any run; `pilot/replicate.py` is the rule as a script, `--selftest` checks it on synthetic inputs)

A figure REPLICATES when its mini B/A interval (from the 3-lane run) overlaps the laptop gate2 interval (read from `gate2/ab-score.md` by script) AND the figure is valid by the study's own rule (its verdict is not WEAK, INVALID, ERR, MISSING or PARITY-FAIL). Population F = the target and guard figures that are valid on the laptop (15 of 23 rows: the four weak small-result `to_list` rows, the numpy INFO row, both INFO and control rows are out). The pilot prints PARALLEL LANES VALID AT N=3 only if ALL hold:

| check | rule |
|---|---|
| R1 replication | at least 85% of F replicate (13 of 15) |
| R2 validity | at least 90% of F are valid in the parallel run (14 of 15) |
| R3 controls | `n_ctl_point` (run in every lane): the lanes' B/A medians within 0.03 of each other and each in [0.97, 1.03]; A/A clean in every lane |
| R4 widening | for the solo set (`n_tx_empty`, `n_tx_insert`, `j_ins_columns`, `j_ins_arrow`, `j_ins_dataframe`, `n_ctl_point`): parallel interval width at most max(2 x solo width, 0.02); a solo figure that is not valid makes this NOT DECIDED (rerun the solo) |
| R5 thermal | at least 90% of arm starts have the package at or below 70 C within the cap; gate waits at most 30% of the lane wall time |
| R6 isolation | no `ab.py` COLLISION round; COLLISION + OTHER-BENCH rounds per `ab.py` output at most 2 on average |

Otherwise it prints `parallel lanes not valid at N=3` and proposes N=2 (the same rule on `lane_sets['2']`, a new run id, then N=1). A non-replication that also fails in the solo run is a host difference (the mini is another CPU), not parallelism: it is listed, and the owner reads it; R4 and R3 are the parallelism tests, R1 and R2 are the reproduction tests. The script also prints the real mini/laptop slowdown (A medians). A rule change after a run is a new pilot.

## 7. Static checks run on the laptop (no benchmark, no container, no pinning; `bash -n`, `compile()`, pyflakes, the dry run)

| check | result |
|---|---|
| `bash -n` of `lanes.sh`, `remote.sh`, `pilot/env.sh`, `pilot/prep.sh`, `pilot/run_one.sh` | all ok |
| `compile(src, name, "exec")` of `lanes.py`, `dry_test.py`, `estimate_lanes.py`, `pilot/replicate.py`, `pilot/post3_ab.py`, `pilot/score.py` | all ok |
| `uv run --with pyflakes python -m pyflakes` on the same six files | no output, rc 0 |
| `pilot/score.py --selftest` in the staged layout (`studies/pilot/score.py` beside `tools/ab.py`; at the repo path `../../tools/ab.py` does not resolve, the mini layout does) | `score selftest ok`, rc 0 |
| `pilot/replicate.py --selftest` (identical inputs pass; control drift, widening, five shifted figures and a hot package each fail their own check and propose N=2) | all assertions held |
| four unpacked gate2 trees hashed in C order by `pilot/env.sh glue_tree_sha` against the four pins | all equal |
| `dry_test.py` (fake studies, fake processes, fake `/sys`, no pinning) | 70 passed, 0 failed, no fake process left |
| `estimate_lanes.py assign` | wrote `pilot/study.json` and `pilot/SHA256SUMS` (hashes in that file) |

The dry run (`dry_test.py`) uses fake studies (bash scripts that sleep), a fake `/sys` built from the real mini facts, and a fake process tree for the guard. It proves: the topology gives lanes [0,2] [4,6] [8,10], siblings idle, harness 18,19; offsets, jitter and orders reproduce from the seed and differ with it; the guard refuses a fake `bash qZ99.sh`, `runner.py`, a SIGSTOPped post3 waiter, a `/stages-2611c/` script, a cratedb driver, a go-file waiter and a docker container, and ignores the kit's own worker, a zombie and an `ssh ... runner.py` text (and sees a real `bash qZ98.sh`); a stage appearing mid-run stops every lane within 20 s; `lanes.sh stop`, the global kill switch and the dead-man deadline stop lanes and leave no process; a hot package makes every arm wait the cap and record `gate_ok` false, a cool one waits nothing; turbo on halts a lane before its first arm; a changed study script is refused; two-lane runs finish with the ABBA arm order, the seeded offsets and the meta fields; the noise sampler counts two pinned processes as two timed trees and an unpinned python as other-benchmark CPU. NOT tested here, by design: `systemd-run --scope` (laptop run is fake), `taskset`, the real uv cache, the JVM wheel's runtime, the mini's python 3.14 on `score.py` (`lanes.sh preflight` and `prep` do these on the mini).

## 8. Hour estimates (ESTIMATES, from the laptop's logged durations by `estimate_lanes.py`, not measured on the mini)

Generated by `uv run --no-project python -I estimate_lanes.py estimate` (output pasted by script):

INPUT laptop gate2 (logged): 504 runs, rounds 0..20, wall span 1.33 h = 3.8 min per round of all 8 units; median seconds per process j_rd_plain 9.3, j_rd_tagged 10.4, j_ins_ts 12.1, j_ctl 2.6, n_tx 2.0, n_upd 2.3, n_vec 1.8, n_ctl 1.0; median gap between arms 1.6 s (gate and cool-down on the laptop)
ASSUMPTIONS (labelled estimates): mini slowdown x1.5 (pilot measures it), temperature wait 10 s per arm run, start ticket 2.5 s, jitter 10.0 s per unit round, mean offset 450.0 s

### The pilot (the eight gate2 units, 3 arms each)

| run | what | planned (13 rounds) h | at the cap (21 rounds) h |
|---|---|---|---|
| 3 | 3 lanes in parallel | 1.12 | 1.74 |
| 2 | 2 lanes in parallel (the fallback) | 1.62 | 2.53 |
| 1 | 1 lane (all units serial, the mini as the laptop lane) | 2.31 | 3.66 |
| solo | solo control (alone on the machine) | 0.94 | 1.44 |
| laptop | the same eight units on the laptop lane, from its logged seconds (no mini factor) | 0.59 | 0.96 |
| laptop actual | gate2 as it ran (rounds 0..20) | - | 1.33 |

### Nine candidate PR studies (#389 to #398 without #394; ASSUMED shape: each study = 2 target units + the shared control unit n_ctl; ingest class 12.1 s per process like j_ins_ts, micro class 2.1 s like the median of j_ctl n_tx n_upd n_vec)

| study | class | one lane on the mini h (13 rounds) | at the cap h | one laptop lane h (13 rounds) |
|---|---|---|---|---|
| #389 native count() | micro | 0.65 | 1.06 | 0.11 |
| #390 native GraphBatch create_vertices as a frame | ingest | 0.98 | 1.58 | 0.33 |
| #391 JVM graph_batch typed columns | ingest | 0.98 | 1.58 | 0.33 |
| #392 JVM insert_many typed columns | ingest | 0.98 | 1.58 | 0.33 |
| #393 native async create_record batch | ingest | 0.98 | 1.58 | 0.33 |
| #395 JVM reader get_rid and element getters | micro | 0.65 | 1.06 | 0.11 |
| #396 JVM Vertex.new_edge | micro | 0.65 | 1.06 | 0.11 |
| #397 native reply tail peek | micro | 0.65 | 1.06 | 0.11 |
| #398 native approximate vector search | micro | 0.65 | 1.06 | 0.11 |

| schedule | planned (13 rounds) h | at the cap (21 rounds) h |
|---|---|---|
| one laptop lane, studies in a queue | 1.86 | 3.01 |
| 1 mini lane(s), longest first, plus 8 min start offset | 7.31 | 11.73 |
| 2 mini lane(s), longest first, plus 8 min start offset | 4.04 | 6.46 |
| 3 mini lane(s), longest first, plus 8 min start offset | 2.74 | 4.34 |

Sensitivity: with #394 (new frame kinds, ASSUMED ingest class) as a tenth study, 3 lanes: 3.07 h planned.

### Sensitivity of the three headline numbers to the two assumptions (mini slowdown x, temperature wait per arm run)

| slowdown | wait s | pilot 3 lanes planned h | pilot 3 lanes at the cap h | nine studies, 3 lanes, planned h | nine studies, 1 mini lane, planned h |
|---|---|---|---|---|---|
| x1 | 0 | 0.61 | 0.91 | 1.46 | 3.69 |
| x1.5 | 10 | 1.12 | 1.74 | 2.74 | 7.31 |
| x2 | 60 | 3.37 | 5.37 | 7.91 | 22.63 |

Not counted: building the candidate wheels, the dry runs, the staging of wheels to the mini, the per-study README, and any rerun of a WEAK unit.

The honest reading: with the laptop's logged seconds per process (1 to 12 s) a free laptop lane would run the nine studies in about the first row, because per arm run the lanes add a start ticket, a gate wait and the 1.5x slowdown. The mini lanes win against ONE MINI LANE (the right-most column of the sensitivity table), not against a free laptop lane; their case is that the laptop timed lane is shared (studies queue, the owner's cores) and that a second host shows whether the figures hold. N lanes help only while the gate waits stay small; the pilot's R5 measures that.

## 9. Commands the parent runs after the owner's word (all on the laptop; `export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh` first)

Preconditions: the post3 rerun and the CrateDB OLTP rerun have ended (the guard checks it), and the owner has said go for the mini. Each command refuses by itself if the campaign is alive.

1. `bash remote.sh guard` : must print `guard: clean`.
2. `bash remote.sh deploy` : stages the kit, `ab.py`, the pilot and the four wheels into `mini:~/ab-lanes`, checks every sha256 on both sides.
3. `bash remote.sh run preflight 3 12` : every line PASS (turbo off, layout, memory, scope with `MemoryMax`, uv, sensor, python).
4. `bash remote.sh run prep ab-lanes/studies/pilot` : unpacks and hashes the trees (must equal the pins), warms the lanes' own uv cache online once, proves `--offline`.
5. `bash remote.sh run plan 20261114 3` : read the offsets and the `phase_order`.
6. Start (example: parallel first; `--until` = now + about 4 h, the dead-man): `bash remote.sh run start --study ab-lanes/studies/pilot --run p3-n3 --seed 20261114 --until '2026-11-14 22:30' --lanes 3 --mem-gb 12`
7. Do not poll with a model turn. Wait with ONE background shell loop that notifies once: `until ssh mini 'test ! -e /proc/$(cat ab-lanes/runs/p3-n3/watch.pid)'; do sleep 120; done; bash remote.sh run status p3-n3` (started with `run_in_background`; no deadline-less waiter: the dead-man deadline ends the run).
8. The solo run after it (or before, per `phase_order`): `bash remote.sh run start --study ab-lanes/studies/pilot --run p3-solo --seed 20261114 --until '2026-11-14 23:59' --lanes 1 --set solo --mem-gb 12`.
9. `bash remote.sh collect p3-n3` and `bash remote.sh collect p3-solo`, then on the laptop: `uv run --no-project python -I pilot/replicate.py --laptop ../../repros/post3-glue-ab-laptop-20261114/gate2/ab-score.md --parallel results/p3-n3 --solo results/p3-solo --n 3 --out results/pilot-verdict.md`.
10. Stop at any time: `bash remote.sh run stop p3-n3`; emergency: `bash remote.sh run kill-switch on`. If the verdict says not valid at N=3: repeat 6 and 9 with `--lanes 2` (set `2`) and `--n 2`.
11. Quote numbers only from `results/pilot-verdict.md` and the lanes' `ab-score.md` (numcheck before any post).

## 10. Owner decisions (none taken; each default is what the kit does if nothing is said)

- D1. Go for the mini after the CrateDB rerun ends (about 21:00 KST), and for 3 lanes x 2 P cores (all six P cores; the OS keeps the E cores and the idle SMT siblings) or only 2 lanes.
- D2. Whether lanes may also run in gaps between campaign stages (the guard allows it only when nothing of the campaign is alive, a held SIGSTOP stage counts as alive).
- D3. The pilot B = CI wheels (recommended). The published native `.so` differs from the CI `.so`: a separate identity check, or accept that the paper cells run the published bytes.
- D4. Thresholds R1 to R6 (draft; change before the first run).
- D5. If R5 fails (the package never reaches 70 C with three busy lanes): a gate relative to the lane's own steady state, or fewer lanes. The campaign gate semantics are kept until then.
- D6. Network use on the mini to warm `~/ab-lanes/uv-cache` (numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, JPype1 1.7.1) and writing `~/ab-lanes` (about 1.5 GB with the wheels and the cache).
- D7. Whether the nine PR studies belong on the mini at all, given the estimates: the mini lanes do not beat a free laptop lane (section 8).
- D8. The per round shuffle of unit order and the start tickets are new against the laptop template; keep or drop.

## 11. Additions of 2026-11-14 evening (the owner's approval, DECISIONS #341): host profile, calibration mode, symmetric refusal, co-runner mode, orphan kill

WRITTEN and tested by fake-process dry runs (`dry_test.py` 70 checks, `dry_test_k.py` 65 checks, last run 2026-11-14), NEVER RUN on the mini. They close the kit gaps G4, G5, G7, G8, G11, G14 of `research/lane-qualification-20261114/README.md` section 10 (K1 to K4 of its section 12).

| gap | what changed | where | tested by |
|---|---|---|---|
| G7, K4 | the layout is read from a HOST PROFILE (TOML), not guessed from `/sys`. `LANE_PROFILE` or `profiles/<hostname>.toml` next to `lanes.py`; no profile means a refusal with a message. `profiles/mini.toml` and `profiles/laptop.toml` are data from DECISIONS #338 (compare lanes, bulk, sys, forbidden cpus, turbo and SMT expectations, resource locks, gate). `lanes.py profile-check` (and `lanes.sh preflight`) validate the profile against the host: every cpu exists, core types (P, E, LP-E: an atom core outside the L3) match, SMT twins of a compare lane are listed idle, idle cpus share a core or an L2 cluster with their lane, lanes overlap only as solo/compare alternatives or by a declared `shares`, no forbidden cpu, turbo and SMT as declared, CPU model contains the declared substring (skipped in a fake run). The new mini of February 2027 gets its own profile file and the same validator | `lanes.py`, `profiles/` | `dry_test_k.py` section 1: both profiles pass on the CAPTURED real topologies (`fixtures/*-topology.json`, made read-only by `capture_topology.py`; `ssh mini 'python3 -I - dump' < capture_topology.py`) and on this laptop's real `/sys`, each is refused on the other host, and twelve mutated profiles are each caught |
| G4, K1 | CALIBRATION MODE of the guard: `lanes.sh calibration open --run ID --pid N --ttl S --regex RX [--container NAME]` names the victim of a calibration (its command line, its container). While `conf/calibration.json` is valid (its pid is alive, its deadline has not passed) the guard does not count that victim as campaign work; every other campaign process is still refused; a stale file never switches the guard off | `lanes.py` `guard`, `calibration-open`, `calibration-close` | section 2: refused, allowed while open, other stage still refused, second calibration refused, dead pid and expired deadline fail closed, a container by name |
| G14 | the SOLO side is refused symmetrically: `lanes.sh solo-admit JOB [--pid N] [--ttl S] [--calibration RUN]` prints `ADMIT REFUSED job=J class=solo lane=solo reason=solo-needs-empty-host holder=...` (exit 4) while lane runs, registered co-runner processes or another solo lease are alive, else `ADMIT OK` and takes a lease; `solo-release JOB` frees it. An active lease is a guard reason (`solo-running`), so `lanes.sh start` refuses and running lanes stop. The calibration's own victim passes only when its calibration is open and every alive lane run is a co-runner run of the same calibration. The two stage lines that would call it from a campaign stage are NOT applied (the live stages are generated by `make_2611_stages.py`): `bash ~/ab-lanes/lanes.sh solo-admit "$ID" --pid $$ \|\| exit 0` at the start and `solo-release "$ID"` in the EXIT trap, the owner's call | `lanes.py` `solo_admit`, `lanes.sh` | section 3 |
| G5, K2 | the noise sampler no longer drops every pair because a python co-runner exists: a process whose name is in `conf/co_runners.txt` (and `bwhog`, always) is recorded as `co_runner_cores` and is not OTHER-BENCH; the processes of OTHER runs of the same root that are co-runner runs count as ours. An unregistered python outside the lane is still OTHER-BENCH (the strict rule stands) | `lanes.py` `cmd_noise` | section 4 |
| G8, K3 | lanes as steady CO-RUNNERS: `lanes.sh start ... --corunner [--only 2,3] [--lane-map 2=1,3=2] [--rounds R] [--calibration RUN]`: only the named lanes start, offsets 0, the unit set of lane map value runs on the cpus of the key lane (a small set can sit on any pair), rounds as given, no scoring, the dead-man deadline still applies | `lanes.py` `plan-write`, `run`; `lanes.sh` | section 5 |
| G11 | the supervisor REAPS ORPHANS: a lane whose orchestrator died without ALLDONE or HALTED (a crash, `kill -9`) gets `LANE DEAD: lane k ...` in `watch.log`, its arm process group is killed (`ORPHAN killed: lane k arm pid N`) and its scope too; the other lanes go on | `lanes.py` `reap_orphans` | section 6 |
| laptop | `laptop_lanes.sh`: the laptop wrapper for E3 and E4b (two lanes with the laptop profile, turbo on, no package gate) and the Stateloop coordination protocol: `message` prints the proposal (nothing is sent), `hold-on` writes `~/build-scratch/audit-hold` (until, cpus), `check-cores` waits up to 10 minutes for foreign processes pinned to 10,11 and exits 3 with `COORDINATION: cores 10,11 busy`, `e3-line` and `e4b-lines` print queue-line templates (nothing is queued), `fake CASE` is the fake job of an E4b case | `laptop_lanes.sh` | sections 7 and 8 |
| deploy | `remote.sh deploy` also stages `laptop_lanes.sh` and both profiles; `remote.sh deploy-qual` stages the qualification scripts into `~/ab-lanes/qual` (guard clean first, sha256 checked on both sides) | `remote.sh` | `bash -n` |

Behaviour changes to know: the topology needs a profile (`LANE_PROFILE` in `dry_test.py`); a start with turbo on is refused at plan time by the profile (the per-arm assertion during a run is unchanged); `lanes.sh start` starts the lanes named in the plan; the meta field `ncores` is the lane's cpu count; the package gate comes from the profile (`LANE_GATE_MAX_C` still wins; 0 = no gate). `remote.sh guard` still works through ssh stdin (no `__file__` is needed). NOT done here: the Worker's admission control, the stage-side `solo-admit` hook, and anything on a real host (`systemd-run --scope`, `taskset` and the real uv cache stay untested until E4a).

Round 3 (2026-11-14 night, the owner's priority: parallel runs): the noise record carries `lane_set` and `lane_set_hash` (a changed neighbour is a changed hash; `research/lane-qualification-20261114/laneset.py` cuts a study at a change); `remote.sh stage` copies the kit, the profiles, the wheels and the qualification files into a NEW dir (`LANE_REMOTE_DIR=ab-lanes-qual`) with no idle guard and no job; `laptop_lanes.sh stage`, `prep` and `night-plan DATE FROM TO RUN` prepare and print the laptop's night window; the mini chain is `research/lane-qualification-20261114/after_lean_then_lanes.sh` (README section 15 there).

## 12. Amendment 1 (pre-run, 2026-11-15; DECISIONS #352 and #353)

Applied before any run, together with the qualification folder (its README section 17 has the full list and the data rule). In this kit: (1) the lane classes are `solo`, `compare`, `bulk` (plus `sys`, the harness cores, which is not a class a job asks for); the class `light` is gone from `lanes.py` and from both host profiles, and a profile that still names it is refused (`class ... is not one of`). (2) A new subcommand `lanes.sh job-cpus --class bulk [--cores 14,15]` (`lanes.py job-cpus`) prints the cpus a job of that class gets; the optional core request must lie inside the class's lane, otherwise `ADMIT REFUSED class=... reason=cores-outside-lane` and exit 4 (also `cores-not-requestable` for solo, `class-not-requestable` for sys, `class-placed-by-the-lane-plan` for compare, `cores-empty`, `cores-unreadable`, `class-absent`). The laptop's old light lane (cores 14,15: dry runs and checks, CORES.md) is such a request; `laptop_lanes.sh e4b-lines` takes it from `E4B_CORES` (default 14,15) and stops when the lane refuses it. (3) The profile section `[tokens]` is `[locks]` (resource locks; not the Worker's lane lock or solo lease), the admission line prints `locks=`, and `remote.sh stage` copies `e2l_run.py` and `generated/e2l-plan.json`. `dry_test.py` is unchanged; `dry_test_k.py` has the new checks named `job-cpus:` and `profile: the removed class`.

## Files

`lanes.py` (engine), `lanes.sh` (start, status, stop, preflight, prep, plan, guard, kill-switch), `remote.sh` (laptop side: guard, deploy, run, collect), `dry_test.py` (the laptop dry run), `estimate_lanes.py` (assign and estimate), `pilot/` (`study.json`, `SHA256SUMS`, `env.sh`, `prep.sh`, `run_one.sh`, `post3_ab.py`, `score.py`, `replicate.py`).

## Amendment 2026-11-15 16:41 KST: the noise sampler stops by itself when its run is over

The cleanup of 2026-11-15 found 40 `lanes.py noise` samplers, 17 to 24 hours old, left by aborted dry runs (a hard-killed supervisor never wrote `STOPPED`); they had used about half a core between them. `cmd_noise` now also returns when the supervisor named in `watch.pid` was seen and is gone for 3 samples, or when the plan's deadline plus grace plus 10 minutes has passed. Planted faults (a run past its deadline, a supervisor that is gone, a live run that must keep sampling) behave as expected. Only `lanes.py` changed. The mini's chain (E1 running) uses the old file: it is replaced there between steps by a file.new and mv, never in place; the laptop is staged from this file. Check at every step start that no `lanes.py noise` process outlives its run (`ps`, by pid registry, not by pattern).
