<!-- REMOVE WHEN: the lane qualification of the mini and the laptop is recorded (QUAL-RECORD of each host committed, DECISIONS entry written) and the February 2027 mini has repeated it, or the lanes decision #338 is withdrawn. PRE-REGISTERED 2026-11-14 (`date` read 17:11 KST when the scripts were first run; the README was finished after), NOT RUN: nothing in this folder has run on the mini, no benchmark, no container, no pinned process ran on the laptop. -->
# Host lane qualification: pre-registered experiments E1 to E5, schedule, gaps, owner decisions

The owner, 2026-11-14 (DECISIONS #338): "thorough experiments on mini and laptop when reasonable so that after n=3 we can do a lot of things in parallel ... from Feb 2027 I'll get a new mini, so then we'll probably have to change this too". This folder fixes, BEFORE any run, what each experiment asks, what it runs, which numbers decide it, when it stops and what a failure means. The mini is read-only for me and busy (the post3 rerun until about 17:15 KST, then the CrateDB OLTP rerun, both solo jobs); the laptop's cores 0-3 are the owner's. The scripts here were checked by plain-function self-tests, `compile(src, name, "exec")` and pyflakes only. A rule change after any run is a new study (DECISIONS #240 point 8): the files are hashed in `SHA256SUMS`.

AMENDED before any run, 2026-11-15 (Amendment 1, section 17): the lane classes, the word for the named shared resources and the experiment id E2L were renamed; every acceptance number, seed, threshold, cell class and rule below is unchanged.

## 1. What this rests on (decided versus mine)

| item | status |
|---|---|
| lane classes `solo`, `compare`, `bulk`; lane ids `solo`, `compare1..n`, `bulk`; resource locks `bw_heavy` and `io_heavy` (data key `[locks]`), at most one holder each per host; mini layout solo 0-11 OR compare1..3 on {0,2} {4,6} {8,10}, bulk E 12-17, sys E 18,19; laptop compare1 on 6,7, compare2 on 10,11, bulk LP-E 12-15 | DECIDED, DECISIONS #338; the class and lock words changed before any run by #352 and #353 (Amendment 1, section 17) |
| absolute numbers beside other jobs only after a calibration per cell class, accepted when the shift stays inside the cell's own range, rows carry `lane_mode` and `co_runners` | DECIDED, #338 item 5 |
| turbo: laptop on (relative numbers only), mini off | DECIDED, #338 item 4 |
| the ten (eleven) points of DECISIONS #240 in every timed study; repetitions scale with the claim (3 runs per arm at 2x or more, 5 or more at 1.3x to 2x, 10 or more below 1.3x) | DECIDED (memory: timed-study-standard, repetitions-scale-with-the-claim) |
| the kit `research/mini-ab-lanes-20261114` (lanes.py, pilot, thresholds R1 to R6) | PREPARED, not run, owner decisions D1 to D8 of its README still open |
| everything below: the arms of E2, E2L, E3, the numbers of the acceptance rules, the case table of E4, the record format of E5, the schedule | MY PROPOSAL, written before any run; the owner may change any of it before the first run (decisions in section 13) |

How the #240 points map here: arms and A/A (every experiment has an A/A: the z arm of E2, the Z arm of the pilot, c0 against itself across passes in E2L); figure roles (gating figures are named per experiment, everything else is INFO); intersection verdict (a figure is accepted only when its point estimate and its interval agree); validity (a run with a nonzero exit, an OOM or a failed fault is dropped and named, never repaired); stopping rule (a ladder fixed in advance, never "until it looks clean"); at most one declared confirmatory rerun (stated per experiment); non-inferiority (not used: these are calibrations, not adoptions); a rule change is a new study; reporting by script (`e2_score.py`, `e4_faults.py check`, `qual_record.py check`, `embed.py`); resource profile (information only: cgroup and frequency samples from the kit's sampler).

## 2. The experiments and their hours

Hours are arithmetic on logged durations (`hours.py`, inputs listed under the table); every assumption is labelled there. `minimum` = the planned ladder step (E2: 3 blocks), `cap` = the pre-registered cap (E2: 10 blocks). The laptop dates assume an immediate start and are only an order (the laptop starts "when idle", decision D7).

<!--GEN:generated/hours.md-->
| id | host | what | minimum h | cap h |
|---|---|---|---|---|
| E4a | mini | guard and kill-switch fault injection with fake jobs (cases M1 to M7, B1, B2 model) | 0.6 | 0.6 |
| E1 | mini | kit pilot: solo, 3 lanes in parallel, solo again (the bracket added as gap G3); fallback N=2 not included | 3.8 | 5.4 |
| E2L | mini | resource lock: a compare lane beside no hog, hog-1, hog-6, hog-6 + 2 lanes, io hog; 2 passes (cap = one declared REPEAT of one condition, 40 percent) | 5.3 | 7.2 |
| E2 | mini | cell classes solo versus beside: 7 arms x 3 classes, ladder of 3, 5, 10 blocks (min = 3 blocks, cap = 10) | 12.3 | 38.7 |
| E5m | mini | qualification record of the mini | 0.5 | 0.5 |
| E4b | laptop | queue and kit fault injection with fake jobs (cases L1 to L6) | 0.8 | 0.8 |
| E3 | laptop | kit pilot on the laptop: solo (cores 6,7), 2 lanes (6,7 and 10,11), solo again | 3.2 | 4.1 |
| E5l | laptop | qualification record of the laptop | 0.5 | 0.5 |
| total mini | mini | | 22.5 | 52.4 |
| total laptop | laptop | | 4.5 | 5.4 |

| id | host | after | start earliest (minimum, CrateDB 4 h) | end (minimum) | start latest (cap, CrateDB 7 h) | end (cap) |
|---|---|---|---|---|---|---|
| E4a | mini | - | 11-14 21:15 | 11-14 21:50 | 11-15 00:15 | 11-15 00:50 |
| E1 | mini | E4a | 11-14 21:50 | 11-15 01:35 | 11-15 00:50 | 11-15 06:12 |
| E2L | mini | E1 | 11-15 01:35 | 11-15 06:53 | 11-15 06:12 | 11-15 13:25 |
| E2 | mini | E1, E2L | 11-15 06:53 | 11-15 19:12 | 11-15 13:25 | 11-17 04:10 |
| E5m | mini | E4a, E1, E2L, E2 | 11-15 19:12 | 11-15 19:42 | 11-17 04:10 | 11-17 04:40 |
| E4b | laptop | - | 11-14 17:15 | 11-14 18:05 | 11-14 17:15 | 11-14 18:05 |
| E3 | laptop | E4b | 11-14 18:05 | 11-14 21:14 | 11-14 18:05 | 11-14 22:11 |
| E5l | laptop | E4b, E3 | 11-14 21:14 | 11-14 21:44 | 11-14 22:11 | 11-14 22:41 |

INPUT kit estimate mini (slow 1.5, wait 10): {'3': (1.12, 1.74), '2': (1.62, 2.53), '1': (2.31, 3.66), 'solo': (0.94, 1.44), 'laptop': (0.59, 0.96)}
INPUT kit estimate laptop (slow 1.0, wait 0): {'3': (0.61, 0.91), '2': (0.85, 1.29), '1': (1.22, 1.9), 'solo': (0.53, 0.78), 'laptop': (0.59, 0.96)}
E2L one run (7 rounds of the solo set + 150 s warm-up): 0.48 h
E4 mini fault cases (non-model): 0.34 h, laptop: 0.59 h (case factor 3.0, ASSUMED)
<!--/GEN-->

## 3. E1: mini compare lanes pilot (the kit, unchanged, plus one bracket)

Question: do three compare lanes (one P core pair each, SMT siblings idle) reproduce the laptop gate2 figures of the post3 glue study and keep each lane's intervals as narrow as one lane alone? Everything (units, lane sets, arms A/Z/B, ABBA, thresholds R1 to R6, the guards, the commands) is the kit's README sections 2 to 6 and 9, byte for byte: `lanes.py`, `pilot/study.json`, `pilot/replicate.py`. Unit: B/A of microseconds per operation, per-round ratios, median with a bootstrap 95 percent interval (the laptop's `ab.py`). Host: mini, after the CrateDB OLTP rerun (the kit refuses to start while any stage, runner, waiter on a go file or container is alive). Run ids: `e1-s1` (solo set, alone), `e1-n3` (3 lanes), `e1-s2` (solo set again).

What I add, and why: ONE thing, the solo bracket `e1-s1`, `e1-n3`, `e1-s2` instead of the kit's single solo run before or after (gap G3: R4 compares a parallel phase with a solo phase run at another time and has no measure of host drift between them). R4 then reads: parallel width at most max(2 x the wider of the two solo widths, 0.02), and the two solo runs' `n_ctl_point` B/A medians within 0.03 of each other, otherwise R4 is NOT DECIDED (host drift, rerun the bracket once, declared). R1 to R3, R5 and R6 are the kit's, unchanged: R1 at least 13 of 15 gating figures replicate the gate2 interval, R2 at least 14 of 15 valid, R3 `n_ctl_point` of the lanes within 0.03 of each other and each in [0.97, 1.03] with a clean A/A in every lane, R5 at least 90 percent of arm starts at or below 70 C within the cap and gate waits at most 30 percent of lane wall time, R6 no COLLISION round and at most 2 COLLISION plus OTHER-BENCH rounds on average. If the owner does not want the bracket: drop `e1-s2` (the hours table has the cost: one solo run).

Stop rule: rounds 0 to 12, +2 while a gating figure is WEAK, at most round 20 (the kit's). The ladder when R1 to R6 fail: N=3 then N=2 then N=1, each a new run id with the same rules; there is no other rerun. A host-difference non-replication that also fails in the solo run is listed for the owner and does not count against parallelism (kit section 6). Queue line: the mini has no queue file the kit reads; the lines are the kit's section 9 commands (`remote.sh guard`, `deploy`, `run preflight 3 12`, `prep`, `plan`, `start ... --run e1-n3 --until <now + 4 h>`) started by a waiter that waits for the line the CrateDB driver writes at its end (read it from `~/stages-2611c/crateoltp/run_crateoltp.sh` before arming) and for the kit guard to be clean, with a wait limit (the pattern of the `CRATEOLTP WAITER` in `~/STATUS.txt`). Dependency: E4a first (the guard and the kill switch are what every later parallel run relies on). What a failure means: R1 or R2 alone: the host is not gate2's host (reported, not a verdict on lanes); R3: lanes are not interchangeable (placement matters, find the odd lane); R4: neighbours widen the intervals (lanes cannot make claims under about 3 percent); R5: three busy lanes cannot be gated at 70 C (decision D5 of the kit); R6: the isolation of the noise sampler fails.

## 4. E2: SOLO versus BESIDE calibration of three cell classes (mini)

Question: for each class of paper cell, does its measured figure stay inside the cell's own alone-versus-alone range when other work runs beside it, and may such a number then carry `lane_mode=beside`? This decides whether the layout rule "nothing beside a solo cell" and "compare lanes only when no solo cell runs" can ever be relaxed, class by class.

Cell classes (fixed here; one cell per class, ArcadeDB native embedded, durability relaxed, as the paper rows; the same cell the n=3 table has three reps of):

- `cpu_short`: l1tpc tpch1 oltp (the n=3 table: heap 8g, mem_cap 16g).
- `mid`: l2 sf1 oltp (heap 4g, mem_cap 8g; its read phase is time-budgeted, so duration is not a figure).
- `memory_heavy`: l1tpc tpch10 oltp, the tpch10 load (about 20 GiB peak resident in the n=3 rows). I chose it over "l3d small search" because l3d is not in the frozen n=3 table (no alone range exists to derive); if the l3d n=3 rows land, the class can be added as a fourth by the same script (decision D10).

The n=3 alone ranges, by script (`e2_ranges.py derive`, input: `runs_paper_e2_l1tpc_l2_draft.csv`, sha256 in the output; range = max over min of three alone runs minus one; margin = max(range, 0.03); a figure whose own range is above 0.10 is INFO, not gating):

<!--GEN:e2/ranges.md~^(### |rows |\| (oltp_ops_per_s|build_s|ingest_s|hop2_p50_ms|write_p50_ms) |gating set)-->
### cpu_short: CPU-bound short cell: l1tpc tpch1 oltp relaxed, ArcadeDB native embedded
rows 3, reps ['1', '2', '3'], logged phase medians (s) {'connect_s': 0.0, 'build_s': 67.7, 'oltp_warmup_s': 1.8, 'read_warmup_s': 0.0, 'oltp_total_s': 0.0, 'close_s': 5.649, 'precell_gate_wait_s': 0.0}, sum 75.1, owner-stated 140.0, per-run wall used 170.0 s (max(sum of logged phases, owner-stated wall) + 30 s ASSUMED overhead)
| ingest_s | GATING | 58.01, 55.79, 56.75 | 0.040 | 0.040 |
| build_s | GATING | 67.7, 65.19, 68.1 | 0.045 | 0.045 |
| oltp_ops_per_s | GATING | 4429.2, 4541.7, 4208.1 | 0.079 | 0.079 |
gating set (9): ingest_s, build_s, oltp_ops_per_s, neworder_p50_ms, payment_p50_ms, crud_insert_p50_ms, crud_read_p50_ms, crud_update_p50_ms, crud_delete_p50_ms
### mid: mid cell: l2 sf1 oltp relaxed, ArcadeDB graph native embedded
rows 3, reps ['1', '2', '3'], logged phase medians (s) {'connect_s': 0.348, 'build_s': 1.92, 'oltp_warmup_s': 0.0, 'read_warmup_s': 140.28, 'oltp_total_s': 696.97, 'close_s': 5.568, 'precell_gate_wait_s': 0.0}, sum 845.1, owner-stated 700.0, per-run wall used 875.1 s (max(sum of logged phases, owner-stated wall) + 30 s ASSUMED overhead)
| build_s | GATING | 1.92, 1.93, 1.89 | 0.021 | 0.030 |
| hop2_p50_ms | GATING | 4.079, 4.075, 4.136 | 0.015 | 0.030 |
| write_p50_ms | GATING | 0.548, 0.545, 0.543 | 0.009 | 0.030 |
gating set (15): build_s, point_p50_ms, point_p95_ms, hop1_p50_ms, hop1_p95_ms, hop2_p50_ms, hop2_p95_ms, hop3f_p50_ms, hop3f_p95_ms, write_p50_ms, write_p95_ms, update_p50_ms, update_p95_ms, delete_p50_ms, delete_p95_ms
### memory_heavy: memory-heavy cell: l1tpc tpch10 oltp relaxed (the tpch10 load), ArcadeDB native embedded
rows 3, reps ['1', '2', '3'], logged phase medians (s) {'connect_s': 0.0, 'build_s': 707.03, 'oltp_warmup_s': 1.78, 'read_warmup_s': 0.0, 'oltp_total_s': 0.0, 'close_s': 5.731, 'precell_gate_wait_s': 10.0}, sum 724.5, owner-stated None, per-run wall used 754.5 s (max(sum of logged phases, owner-stated wall) + 30 s ASSUMED overhead)
| ingest_s | GATING | 542.26, 555.31, 591.81 | 0.091 | 0.091 |
| build_s | GATING | 691.39, 707.03, 743.21 | 0.075 | 0.075 |
| oltp_ops_per_s | GATING | 4780, 4716.2, 4707.8 | 0.015 | 0.030 |
gating set (10): ingest_s, index_s, build_s, oltp_ops_per_s, neworder_p50_ms, payment_p50_ms, crud_insert_p50_ms, crud_read_p50_ms, crud_update_p50_ms, crud_delete_p50_ms
<!--/GEN-->

Full tables: `e2/ranges.md`, `e2/ranges.json`.

Arms (`e2_plan.py` docstring is the definition): the VICTIM is one cell run the way the campaign runs it (its own launcher and profile, one cell per run, container named per run; rows get `lane_mode=calibration` and `co_runners=<arm>`; they are written to this study's own folder and never frozen into the paper table). Two shapes, because the paper cells use cpuset 0-11 while a compare lane is a P pair: S12 = cpuset 0-11, SP = one P pair {0,2} (siblings 1,3 idle, heap and cap unchanged).

| arm | shape | co-runner | role |
|---|---|---|---|
| `a0` | S12 | none | reference of S12 |
| `a0z` | S12 | none | A/A of S12 |
| `h6` | S12 | hog-6: `bwhog.py` bw 6 x 512 MiB on E cores 12-17 (the whole bulk lane, the largest bandwidth load the bw_heavy resource lock lets one holder place) | beside |
| `p0` | SP | none | reference of SP |
| `p0z` | SP | none | A/A of SP |
| `l1` | SP | ONE compare lane with the small unit set on {4,6} (kit lane set 3 of N=3: j_rd_plain j_ctl n_tx n_ctl) | beside |
| `l2` | SP | TWO heavy compare lanes on {4,6} and {8,10} (kit lane sets 1 and 2 of N=3: j_ins_ts n_vec n_ctl, j_rd_tagged n_upd n_ctl): with the victim all three P pairs are busy | beside |

On "three compare lanes": a victim and three compare lanes cannot coexist on six P cores in this layout (the victim occupies one pair), so `l2` is "all other pairs busy with the most bandwidth-hungry lane sets"; the literal reading (three lanes beside a victim on E cores) would measure an absolute number on E cores, which is not a paper-comparable row. Decision D1.

Which synthetic tool, and why: `bwhog.py` (stdlib only), not `stress-ng --stream`. `stress-ng` is installed on the mini (read 2026-11-14) but not on the laptop, a new mini needs root to install it, and its definition drifts with its version. The hog is hashed in `SHA256SUMS`, sets its own affinity with `os.sched_setaffinity` (so no `taskset`, which the laptop's queue guard denies), logs its achieved MiB/s once a second per process (proof that the hog ran at its defined size for the whole cell), and an `io` mode covers the io_heavy resource lock. Its size is defined, not tuned: buffers far above the 24 MiB L3. A cross-check against `stress-ng --stream` on the mini is an INFO line in the dry run, never a gate.

BLOCKS: one block = one run of each of the 7 arms in a seeded random order (seed 20261114, `generated/e2-plan.json`), odd blocks in that order and even blocks reversed (ABBA over every two blocks), rep-major: block 1 of a class completes before block 2 starts. Ratios are paired inside a block, arm over the reference of its shape.

Figures and unit: the gating set per class (above: figure names carry their unit, `_ms` milliseconds per operation, `_s` seconds, `ops_per_s` operations per second); the decided quantity is the dimensionless ratio arm/reference of one figure. INFO: the p99 figures, `cpu_usec_sum`, `peak_mib_sum`, `close_s`, and for `mid` the fixed `oltp_total_s`.

Acceptance rule (written before any run; `e2_score.py` is the script; the numbers `m_f` come from the table above). Per gating figure f with margin m_f, n valid blocks, median ratio r, bootstrap 95 percent interval of the median (10,000 resamples, seed 1): REJECT when the whole interval lies beyond 1 +- m_f and n is at least 3 (effect 2x or more), 5 (1.3x to 2x) or 10 (smaller); ACCEPT only when n is at least 10, |r - 1| is at most m_f and the interval lies inside 1 +- 2 m_f; otherwise UNDECIDED. The A/A (z arm over reference) must be clean per figure (|r - 1| at most m_f, interval not wholly beyond the band) for at least 90 percent of the gating figures and for the headline figures (`cpu_short` oltp_ops_per_s and build_s; `mid` hop2_p50_ms and write_p50_ms; `memory_heavy` ingest_s and build_s), else the class is INVALID for that shape. Class and arm verdict: REJECTED when a headline figure is REJECT or at least max(2, 20 percent) of the gating figures are; ACCEPTED when none is REJECT and at least 90 percent are ACCEPT; otherwise UNDECIDED, and NOT-ACCEPTED at 10 blocks (a GRAY is final). `p0` against `a0` is the shape check (INFO: SAME or SHIFTED): if SHIFTED, a pair-shape number is comparable only with pair-shape numbers. An ACCEPT needs 10 blocks because it claims a shift below 1.3x (repetitions-scale-with-the-claim); this is why the cap is expensive.

Stop rule: the ladder is 3, 5, 10 blocks per class; after each rung `e2_score.py cells` runs; a class stops when every beside arm is ACCEPTED, REJECTED or INVALID; at 10 blocks the rest is NOT-ACCEPTED. Confirmatory rerun: one, declared now: a class whose A/A is INVALID is rerun once with new run ids (an invalid study reports nothing). No other rerun. Classes run in the order `cpu_short`, `mid`, `memory_heavy`, rung by rung: all classes reach 3 blocks before any goes to 5.

Hours: the table in section 2 (E2 row); per class and rung:

<!--GEN:generated/e2-hours.md-->
| class | per-run wall s (logged phases + assumed overhead) | one block (7 runs) h | n=3 h | n=5 h | n=10 h |
|---|---|---|---|---|---|
| cpu_short | 170 | 0.42 | 1.3 | 2.1 | 4.2 |
| mid | 875 | 1.79 | 5.4 | 9.0 | 17.9 |
| memory_heavy | 755 | 1.56 | 4.7 | 7.8 | 15.6 |
| all classes | | | 11.3 | 18.9 | 37.7 |
<!--/GEN-->

Host and guards: mini, nothing else running (the kit guard clean before every block), the 70 C package gate of the campaign's `temp_gate` before every victim (its wait is in the logged phases), co-runner lanes started with `--mem-gb 4` (the kit's start refuses below N x cap + 8 GiB available, which `memory_heavy` at about 20 GiB would trip with the default 12 GiB), the victim's own container named per run and written to `~/ab-lanes/conf/docker_ok.txt` before the victim starts. Kit changes K1 to K3 (section 12) are needed. Queue line: after E2L finishes (waiter as in E1); the orchestrator `e2_run.sh` that launches a victim and its co-runners per arm is NOT written: it needs the campaign's single-cell launch command (unknown to a read-only session, G12) and K1 to K3. A dry run on one smoke-scale cell of the `cpu_short` class comes first (`E2-prep` in the hours). What a failure means: `h6` REJECTED: a bw_heavy bulk job beside a solo cell shifts the paper figures, "nothing beside a solo cell" stays for that class; `l1` ACCEPTED and `l2` REJECTED: one small-unit lane beside a cell is fine, heavy lanes are not; `p0` SHIFTED: cells cannot run on a lane pair at all without a different row definition; A/A INVALID: the cell is not reproducible alone at this margin and nothing beside it can be judged.

## 5. E2L: the resource lock experiment (mini)

Question: does a bw_heavy hog beside a compare lane move that lane's A/A or its B/A ratio? Answers whether the bw_heavy resource lock must also keep bulk jobs away from compare lanes, or only limit bw_heavy holders to one.

Design: the victim is a compare lane, the kit's `solo` set (n_tx, j_ins_ts, n_ctl: a CPU-bound native unit, the memory-bandwidth-heavy JVM bulk insert and the shared control) on {0,2}, run from a study variant with 6 rounds and no top-up (`e2_plan.py variant`, SHA256SUMS rewritten for `study.json` only, everything else a byte copy). Conditions, each a full lane run: `c0` no hog, `c1` hog-1 (bw 1 x 512 MiB on E 12), `c6` hog-6 (E 12-17), `c6l` hog-6 plus two heavy lanes on {4,6} {8,10}, `cio` the io hog (`bwhog.py` io 1 x 256 MiB, fsync per pass, in `~/ab-lanes/tmp`). Two passes, the second in reverse order of the first (seed 20261114, `generated/e2l-plan.json`): ABBA over conditions, 6 pairs per figure per condition per pass.

Figures (the kit's R4 set): `n_tx_empty`, `n_tx_insert`, `j_ins_columns`, `j_ins_arrow`, `j_ins_dataframe`, `n_ctl_point`; unit B/A of microseconds per operation, and the A/A (Z/A). Acceptance rule (`e2_score.py` docstring): a figure MOVED under a condition in a pass when |B/A(c) - B/A(c0)| exceeds 0.03, or the A/A median leaves [0.97, 1.03], or the A/A interval width exceeds max(2 x the c0 width, 0.02); it counts as moved only when it moved in both passes. MOVES when at least 2 figures moved; TOLERATED when none moved in any pass; otherwise REPEAT. Stop rule: two passes; one declared confirmatory rerun, only for a REPEAT: two new passes of that condition and c0, then MOVES if at least 2 figures moved in the union, else TOLERATED. Host: mini, kit changes K1 to K3 (the hog is invisible or counted as OTHER-BENCH without K2, which would drop every pair: G5). Dependency: E1 passed at N=3 or N=2 (E2L needs the lane mechanics validated). What a failure means: `c6` MOVES: a bw_heavy job must not run beside compare lanes (the v0 exclusion matrix stays); `cio` MOVES: an io_heavy job needs its own exclusion; TOLERATED: the matrix may allow a bw_heavy bulk job beside compare lanes up to hog-6 size and the Worker's `bw_beside_compare` becomes true (E4 case B1 then flips).

## 6. E3: laptop compare lanes pilot

Question: do two compare lanes (compare1 on cores 6,7 and compare2 on 10,11, cores 4,5 and 8,9 idle) reproduce gate2 and stay narrow? The same pilot as E1 on the laptop, with N=2 (the kit's `lane_sets["2"]`), the solo bracket, and gate2 itself as the R1 reference (same host, same cores: the strongest reproduction test there is).

Turbo is on, which changes the acceptance rule in two numbers only, derived from gate2's own A/A (`e3_thresholds.py`): R3L band 0.04 and [0.96, 1.04] (the mini's is 0.03 and [0.97, 1.03]), R4L floor 0.03 (the mini's 0.02), R5 replaced by "at least 90 percent of pairs survive the TEMP and THROTTLE drops of `ab.py` in the parallel run" (no 70 C gate; the laptop's `night_arm_gate` governs). Turbo means the package power budget gives each busy core less boost when more cores are busy, so absolute levels fall when the second lane starts; ratios of arms inside one unit are not affected, widths are. Per-lane median `scaling_cur_freq` solo against parallel is recorded as INFO and never decides. The laptop never gets absolute rows (record field `absolute_rows_allowed: no`).

<!--GEN:generated/e3-thresholds.md-->
| figure | gate2 B/A [CI] | width | gate2 A/A [CI] | A/A width | A/A median - 1 | R4 limit mini | R4L limit laptop |
|---|---|---|---|---|---|---|---|
| n_tx_empty | 0.370 [0.368, 0.374] | 0.006 | 1.006 [0.999, 1.007] | 0.008 | 0.006 | 0.020 | 0.030 |
| n_tx_insert | 0.875 [0.873, 0.878] | 0.005 | 1.001 [0.998, 1.002] | 0.004 | 0.001 | 0.020 | 0.030 |
| j_ins_columns | 1.009 [0.983, 1.050] | 0.067 | 1.022 [0.999, 1.031] | 0.032 | 0.022 | 0.134 | 0.134 |
| j_ins_arrow | 0.295 [0.283, 0.311] | 0.028 | 0.998 [0.979, 1.015] | 0.036 | 0.002 | 0.056 | 0.056 |
| j_ins_dataframe | 0.283 [0.278, 0.290] | 0.012 | 0.993 [0.976, 1.004] | 0.028 | 0.007 | 0.024 | 0.030 |
| n_ctl_point | 0.992 [0.989, 0.995] | 0.006 | 0.998 [0.996, 1.001] | 0.005 | 0.002 | 0.020 | 0.030 |

largest A/A median deviation from 1.00 in gate2: 0.022 (the mini's R3 band is 0.03, the laptop's R3L band is 0.04); largest A/A width: 0.036 (R4 floor mini 0.02, laptop 0.03)
<!--/GEN-->

Coordination with the Stateloop audits on cores 10,11 (agreed with that session on 2026-11-06; its PRs set `taskset -c 10,11`, overridable by `PRECHECK_CPUS`): (1) at least a day before, send the Stateloop session one message (ListAgents, SendMessage; first line says it is a proposal) naming the window and asking it to set `PRECHECK_CPUS=14,15` for the window or hold audits; (2) the first step of the E3 line lists every process pinned to 10,11 and waits at most 10 minutes for it to clear, else the window is abandoned with the line `COORDINATION: cores 10,11 busy` and requeued; (3) the kit's noise sampler logs foreign CPU on the lane cores and `ab.py` drops the overlapped pairs, so a leak shows up as lost pairs (R6) and never as a silent number; (4) if the audits cannot move at all, E3 runs with compare2 on 8,9 only after asking, because 8-11 is one L2 cluster and an audit on 10,11 would disturb it too. Cores 0-3 stay the owner's; nothing runs there.

Queue line (the laptop's MEASURE-QUEUE format, `name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command | after`): `lane-qual-e3 | 1 | 8 | 7 | 6,7,10,11 | bash <kit>/laptop_lanes.sh ... --mem-gb 3 --lanes 2 | after=timed-deciding`. It is MEASURE 1 on purpose: it holds the quiet flag, so the night timed queue (which uses 6,7, the same cores as compare1) pauses for its duration, and `after=timed-deciding` keeps it out of the deadlock of CORES.md. JOB_MEM_GB 7 (two lanes of 3 GiB, gate2 peaked far lower) stays below the heavy-window threshold of 8, so it can start in any quiet period. `laptop_lanes.sh` and the host profile (K4) are NOT written; the line is a template. Dependency: E4b first, K4, and the Stateloop message. What a failure means: R4L fails: two lanes on the laptop interfere (the 4,5 and 8,9 idle cores do not isolate enough, the L2 sharing or the power budget is the cause); R1 fails against gate2: the laptop is not reproducible between sessions, which is a finding about the laptop's baseline, not about lanes; R6 fails: the audits or the owner's work leak onto the lane cores.

## 7. E4: guard and resource lock FAULT INJECTION (both hosts, fake jobs)

Fake jobs only: scripts that sleep, a fake `bash q99z1.sh` stage and a fake solo cell, `bwhog.py` as the fake bw_heavy holder, fake studies for the kit; never a campaign cell and never a container beside the campaign. The mini cases use the kit's env knobs so they last minutes (`LANE_WATCH_POLL_S=5`, `LANE_GRACE_S=60`, `LANE_GATE_MAX_C=20`, `LANE_GATE_CAP_S=40`, `LANE_GATE_POLL_S=5`). The laptop cases run as queue lines of fake jobs through `quiet_build.sh` (the guard allows those; no `pytest`, no direct `taskset`, nothing on cores 0-3). The Worker's admission control (exclusion matrix, resource locks, leases) does not exist yet and the laptop Worker must not restart before 2026-11-18: cases M2W, M3, B1, B2 run now against `e4_faults.py`'s reference model, which fixes the required reason codes and log lines, and against the Worker when it is built (record value GAP until then). `e4_faults.py check CASE LOG --t0 'YYYY-MM-DD HH:MM:SS'` decides each case from the collected log: every expected line must be present and, when timestamped, within the deadline. Acceptance: every case PASS; a case that fails is a finding and the fix is made before the dependent experiment runs. Stop rule: each case runs once; a FAIL is rerun once after its fix (declared); no case is repaired and re-judged in the same run. Host and dependency: E4a (mini) is the first experiment of the mini schedule; E4b (laptop) the first of the laptop's. Queue line: the mini kit's `lanes.sh` commands in the case table; the laptop's one MEASURE 0 line per case, a bulk job with the core request 14,15 (checked by `lanes.sh job-cpus`).

<!--GEN:generated/e4-cases.md-->
| id | host | mechanism | action | expected line(s) | deadline s | a failure means |
|---|---|---|---|---|---|---|
| M1 | mini | kit | a fake solo stage `bash ~/ab-lanes/fake/qZA11.sh` (sleep 600) is alive; `lanes.sh start --study fake --run e4-m1 --until <now+20min> --lanes 3` | `pid \d+: .*qZA11\.sh`<br>exit 4 | 10 | a compare lane can start beside a solo job: the exclusion is not enforced on the start path |
| M2 | mini | kit | 3 fake compare lanes run (fake study, `sleep` units); then a fake solo stage `bash qZB22.sh` is started beside them | `STOP: campaign work is alive: pid \d+: .*qZB22\.sh`<br>`killed; survivors \[\]` | 20 | a solo job and compare lanes were alive together for more than 20 s (this is today's mutual exclusion: the solo job wins; the Worker must refuse the solo start with ADMIT REFUSED reason=lane-busy or compare-running instead, see M2W) |
| M2W | mini | worker | model: a solo request while compare1 holds cpus 0,2 | `^ADMIT REFUSED job=\S+ class=solo lane=\S+ reason=solo-needs-empty-host holder=\S+$` | 1 | the Worker would admit a solo cell beside a compare lane; the layout's exclusion is not in its admission control |
| M3 | mini | worker | fake bw_heavy holder (bwhog bw 1x64 MiB on cpu 12) runs; a second job asks for the bw_heavy resource lock | `^ADMIT REFUSED job=\S+ class=bulk lane=\S+ reason=lock-held:bw_heavy holder=\S+$` | 1 | two bw_heavy holders can run at once on one host: the L3/DRAM bandwidth is shared without a rule |
| M4 | mini | kit | 3 fake compare lanes run; `touch ~/ab-lanes/STOP` | `STOP: kill switch file`<br>`killed; survivors \[\]` | 15 | the kill switch needs more than 3 x LANE_WATCH_POLL_S: lanes or their scopes outlive it; check `systemctl --user list-units 'run-*.scope'` for leftovers |
| M5 | mini | kit | 1 fake lane with LANE_GATE_MAX_C=20 LANE_GATE_CAP_S=40 LANE_GATE_POLL_S=5 (the package is always above 20 C): the first arm | `"gate_ok": false`<br>`"gate_wait_s": 4[0-9]` | 70 | the thermal gate does not hold an arm for the cap, or never records gate_ok false (a too hot package would be measured silently) |
| M6 | mini | kit | 1 fake lane, `--until <now+3min>`, LANE_GRACE_S=60, units that last longer than the deadline | `STOP: dead-man deadline \+ grace`<br>`killed; survivors \[\]` | 255 | a lane outlives its dead-man deadline plus grace (a forgotten run would hold the mini) |
| M7 | mini | kit | 3 fake compare lanes run; `kill -9` the orchestrator of lane 2 only (never a group) | `LANE DEAD: lane 2`<br>`ORPHAN killed: lane 2 arm pid \d+`<br>state: within 60 s: no process of lane 2 alive (`pgrep -f` by run dir, bracketed), no `run-*.scope` of lane 2, no lock file under ~/ab-lanes/runs/e4-m7; a restart of the same run id resumes (an incomplete unit round is dropped whole) | 30 | a crashed lane leaves an orphan arm on its cpus or a stale lock: the next lane or a solo cell would be disturbed (the orphan reaper of 2026-11-14 must kill it: watch.log names LANE DEAD and ORPHAN killed) |
| L1 | laptop | queue | a fake MEASURE 1 line (`sleep 300`, HEAVY_CPUS=14,15) through quiet_build while the timed lane is idle | `.`<br>state: `~/build-scratch/.laptop-quiet` exists for the job's lifetime and is gone within 10 s after it ends; no timed arm starts meanwhile (no new ab/*.meta) | 30 | the quiet flag does not hold the timed lane back, or stays after the job (the timed queue stalls) |
| L2 | laptop | queue | cancel a WAITING fake line: `touch ~/build-scratch/qb-cancel/<pid>` | `quiet_build: cancelled while waiting \(pid \d+\)` | 30 | a cancelled waiter still starts its job (the 2026-10-22 failure returns) |
| L3 | laptop | queue | `kill -9` the only quiet_build wrapper of a running fake job | `.`<br>state: after the next wrapper starts and ends, `.laptop-quiet` is gone and `qb-live/` holds no dead pid; the timed queue resumes within 10 min | 600 | a SIGKILLed wrapper leaves the quiet flag up: every timed study waits (seen 2026-10-24) |
| L4 | laptop | queue | `kill -9` a fake holder of ~/build-scratch/laptop-timed.lock (flock) | `.`<br>state: `flock -n ~/build-scratch/laptop-timed.lock true` succeeds within 2 s | 2 | the timed lock survives its holder (a stale lock would stop every timed round) |
| L5 | laptop | kit | 2 fake compare lanes (6,7 and 10,11) with the laptop host profile; `touch ~/ab-lanes/STOP` | `STOP: kill switch file`<br>`killed; survivors \[\]` | 15 | the kill switch does not stop the laptop lanes in time: the owner's machine keeps a timed load |
| L6 | laptop | kit | a fake foreign process pinned to cpus 10,11 (what a Stateloop audit looks like) runs for 20 s inside compare2's fake round | `"noisy": true` | 30 | the noise log does not mark the overlap, so ab.py could keep a pair that an audit disturbed |
| B1 | both | model | model: bulk with a bw_heavy resource lock asks while compare1 runs (v0 matrix) | `^ADMIT REFUSED job=\S+ class=bulk lane=\S+ reason=lock-beside-compare:bw_heavy holder=\S+$` | 1 | the Worker lets a bw_heavy job beside a compare lane before E2L says that is tolerated |
| B2 | both | model | model: a lease (dead-man) of a running fake job passes; a package temperature above the gate limit | `^LEASE EXPIRED lane=\S+ job=\S+ late=\d+s$`<br>`^THERMAL GATE TRIP host=\S+ pkg_c=\S+ limit=\S+$` | 1 | the Worker does not print the required lease and thermal lines (the Tower display and the Log cannot show them) |
<!--/GEN-->

Case M2 documents today's behaviour (the kit stops the lanes when a solo stage appears: the solo job wins); the owner's wording "a solo job asked to start beside a compare lane is refused" is case M2W (the Worker refuses the solo start). Case M7 probes a real hole (G11): the kit's watcher stops a run for four reasons, not for one dead lane, so an orphaned arm may survive its orchestrator; a FAIL there is expected information, not a surprise.

## 8. E5: the host qualification record

One page of `key: value` lines (`QUAL-RECORD-TEMPLATE.md`, 50 lines: host, date, kernel, CPU model, turbo, governor, EPP, RAM, SMT, lane layout, hashes of this README and of `SHA256SUMS`, the pilot verdict, the calibration verdicts per cell class and arm, the shape checks, the resource lock behaviour, every E4 case, `beside_allowed`, `absolute_rows_allowed`, the verdict, `ran_by`). `qual_record.py facts` fills the host facts from `/proc` and `/sys` read-only; `qual_record.py check FILE` is the validator (every key once, enumerated values, ISO date, 64-hex hashes, a layout whose lanes do not overlap and are as many as the pilot passed, `beside_allowed` equal to exactly the ACCEPTED calibrations, turbo on forbids absolute rows, `QUALIFIED` only with a passing pilot and no FAIL or NOT-RUN in E4, one page, no FILL_ME). The record of a host is committed beside this README and the Tower may display it.

New host (the February 2027 mini): (1) `qual_record.py facts`; (2) edit the layout (a host profile, K4) and the cell classes' paper figures if the campaign has new rows; (3) E4a, E1, E2L, E2 in that order with the same seeds replaced by new seeds, every acceptance number unchanged unless the owner states otherwise before the first run; (4) fill the record, `qual_record.py check`; (5) commit. Nothing in `lanes.py` or the scoring changes; the host differences live in the profile and the record.

## 9. Schedule (when each host is idle, in what order, with what dependencies)

The order and hours are the second table of section 2. Mini, strictly one experiment at a time (it is one host and E2 contains a solo job): wait for the CrateDB OLTP rerun to end (and the guard to be clean), then E4a (no timing), E1 (the kit pilot), E2L, E2 by rungs (3 blocks for all classes, then 5, then 10), E5m. A campaign cell that arrives mid-run stops the kit's lanes by its guard; every experiment resumes at its last finished block or run (state is the run folder). Laptop: E4b whenever the queues are idle (cores 0-3 are never used), E3 in a quiet night window (the owner's wish: "when they are idle"), E5l. The two hosts are independent: nothing of the laptop waits for the mini or the reverse. Dependencies: E1 needs E4a; E2L needs E1; E2 needs E1 and E2L (and K1 to K3 and the E2 dry run); E5m needs all four; E3 needs E4b and K4; E5l needs E4b and E3.

## 10. Gaps found in the existing kit (`mini-ab-lanes-20261114`)

| id | gap | consequence | where handled |
|---|---|---|---|
| G1 | the pilot units are small (resident set below 700 MiB, mostly CPU-bound), so R3 and R4 cannot detect a bandwidth neighbour; `n_ctl` is a pure CPU unit | E1 validates lane mechanics and CPU isolation, not L3 and DRAM interference | E2L and E2 |
| G2 | R1 compares a mini run with a laptop run on a different CPU and turbo, so a non-replication mixes host and parallelism | the kit already says R3 and R4 are the parallelism tests; kept | none needed |
| G3 | R4 compares a parallel phase with a solo phase run at another time, no drift estimate | R4 could pass or fail on host drift | E1 solo bracket |
| G4 | the guard refuses lanes beside ANY container or campaign process: there is no calibration mode, so E2 cannot run lanes beside a victim | E2 impossible as designed | K1 |
| G5 | the noise sampler counts any `python*` process outside the lane cores as OTHER-BENCH and `ab.py` then drops the pair: a hog written in Python voids every pair; a hog named otherwise is invisible | E2L impossible or silent | K2 (a registry), fallback: `bwhog.py` sets the process name `bwhog`, which the sampler ignores, and its own JSONL log is the record |
| G6 | `rounds` and `max_round` are read from `study.json` only; no override | E2L needs 6 rounds | `e2_plan.py variant` (a new study id, a new SHA256SUMS line for `study.json`) |
| G7 | lane definitions are code, derived from `/sys` with mini assumptions (P cores with SMT siblings, harness on E 18,19); DECISIONS #338 item 6 wants a lane profile as data in a host profile | the laptop (no SMT, different clusters) and the February mini cannot be described | K4 |
| G8 | lane start offsets are seeded 0 to 900 s and units are finite: a lane is not a steady co-runner | co-runners would start up to 15 minutes late and end early | K3 |
| G9 | the 70 C gate with three busy lanes may never open (kit decision D5, undecided) | E1 R5 decides; E2 victims use the campaign's own gate | E1 |
| G10 | the mini governor is `powersave` (idles at 0.4 GHz, EPP balance_performance); the performance governor is the owner's decision (root); frequency is sampled per arm but no rule uses it | cold-frequency starts add noise to short arms | recorded in E5 (`governor`), decision D4 |
| G11 | the watcher stops a run only for four reasons (campaign work alive, kill switch, deadline, memory below 4 GiB), not for one dead lane | an orphaned arm of a crashed lane may keep its cpus | E4 case M7 |
| G12 | no single-cell launch recipe is written down for a read-only reader: the campaign runs cells inside containers named `cli-<lane>_<backend>_<workload>_<scale>_r<rep>` started by stage scripts, and the guard refuses stage scripts | E2's orchestrator cannot be written without it | E2-prep, decision D3 |
| G13 | no admission control, resource lock, lease or exclusion matrix exists in any code (the Worker is design only; no Worker restart before 2026-11-18) | E4 cases M2W, M3, B1, B2 can only test a model today | `e4_faults.py` model, record value GAP |
| G14 | the solo side has no refusal: when a solo stage starts beside lanes the lanes are killed, the solo job is never refused | the exclusion is one-directional today | case M2 versus M2W |
| G15 | the kit's `dry_test.py` uses a fake `/sys`; `systemd-run --scope`, `taskset` and the real uv cache are untested until a real run | surprises in the first real run | E4a (real host, fake study) before E1 |
| G16 | `estimate_lanes.py` assumes a 1.5x mini slowdown and 10 s gate wait | the hours of E1 and E2L may be off by a factor of about 2 | E1 prints the real ratio; `hours.py` is rerun then |

## 11. What stays uncontrolled, stated up front

The shared L3, memory bandwidth and the package power budget on both hosts (no cache partition or bandwidth allocation exists; the mini has only L2 CAT); SMT siblings are idle by layout but the OS may use them; the laptop's turbo and the owner's own work on cores 0-3; the 61 GB mini's page cache. E2 measures the sum of these for the victim classes and arms named, nothing else: no claim about other cells, other engines, the server arms, other co-runner sizes or other hosts.

## 12. Kit changes K1 to K4 (approved in DECISIONS #341, WRITTEN 2026-11-14 evening: see section 14 and the kit README section 11)

| id | change | size | needed by |
|---|---|---|---|
| K1 | `guard()` reads `~/ab-lanes/conf/calibration_ok.txt` (one regex per line, a victim launcher's command line); matching processes are not campaign work. The container name already goes through `docker_ok.txt` | about 8 lines, one dry_test case | E2 |
| K2 | the noise sampler reads `~/ab-lanes/conf/co_runners.txt` (process names); their CPU is recorded as `co_runner_cores` in the noise record and is not OTHER-BENCH | about 12 lines, one dry_test case | E2L, E2 |
| K3 | `lanes.sh start --corunner [--only 2,3] [--rounds R]`: start only the named lanes, offsets 0, no scoring, run until stopped or `--until` | about 25 lines, dry_test cases | E2 |
| K4 | `lanes.py --profile FILE.json`: lanes, idle siblings, harness cpus, forbidden cpus as data (the laptop profile: lanes [6,7] [10,11], idle [4,5] [8,9], harness [14,15], forbidden 0-3) | about 40 lines, the mini profile reproduces today's output byte for byte | E3, the new mini |

## 13. Owner decisions (all taken in DECISIONS #341: D1 as designed, D2 approved, D3 an agent writes the recipe, D4 no governor change, D5 rung by rung, D6 as designed, D7 night window, D8 post4 reruns have priority, D9 to D12 as proposed; the text below is what was asked)

- D1. E2 shapes and "three compare lanes": S12 with E-core co-runners and SP (one P pair) with one small-unit lane and two heavy lanes, as section 4. Default: as written. Alternative: only SP.
- D2. Kit changes K1 to K4: approve before the first E2L or E3 run. Default: none made; E2, E2L and E3 wait.
- D3. The single-cell launch recipe for E2 (G12): who writes it, from the campaign's stage generator, with the same profile and launcher. Default: I write it after D2 and rehearse it on a smoke cell in E2-prep.
- D4. Performance governor on the mini for E1 to E2 (root, G10). Default: powersave as is, recorded.
- D5. The cap of 10 blocks per arm for an ACCEPT (about the cap hours of section 2 for E2). Default: 10, the rule of repetitions-scale-with-the-claim. Cheaper: classes `cpu_short` only, or a cap of 5 with the claim limited to shifts of 1.3x or more.
- D6. The hog size: hog-6 as the largest allowed bw_heavy load. Default: as written.
- D7. When the laptop runs E3 and E4b (a quiet night window; Stateloop coordination message sent by the session). Default: the first quiet night after the owner's word.
- D8. Mini start: after the CrateDB OLTP rerun, E4a first. Default: as in section 9.
- D9. The solo bracket in E1 (one extra solo run). Default: included.
- D10. Replace "l3d small search" by the tpch10 load as the memory-heavy class. Default: tpch10; l3d can be added when its n=3 rows exist.
- D11. Laptop thresholds R3L 0.04 and R4L 0.03 (section 6). Default: as written.
- D12. Who runs it: the parent session starts each run through a background script and analyses the result files; agents do not wait on long jobs. Default: as written; the record's `ran_by` says which.

## 14. What was written after the approval (2026-11-14 evening, DECISIONS #341), and the run order

Written, tested with fake processes and the REAL captured topologies, NEVER run on a host. Kit side (`research/mini-ab-lanes-20261114/`, its README section 11): the host profile and its validator (K4, G7), the calibration mode of the guard (K1, G4), the symmetric solo refusal and leases (G14), the co-runner registry in the noise sampler (K2, G5), the co-runner start mode (K3, G8), the orphan reaper (G11), `laptop_lanes.sh` with the Stateloop coordination protocol, `remote.sh deploy-qual`, `dry_test_k.py` (65 checks) beside the unchanged `dry_test.py` (70). Here: `cell_recipe.py` (G12: the exact command and environment of a solo cell stage, computed from the live stage text; checked read-only on 2026-11-14 against the real `qQN01.sh`, `qQN02.sh` and `qQN04.sh` of the mini: no drift, nothing unresolved, the l1tpc tpch1, l2 sf1 and tpch10 cells give the stage's own runner line), `e2_run.py` (the E2 orchestrator), `e2_cells.json` (the three cells and the stage each is read from). Self-tests: `uv run --no-project python -I SCRIPT --selftest` for every script; `bash -n`, `compile(src, name, "exec")` and pyflakes over all of them.

D5 and the pre-registered rule: `e2_run.py` stops a class at the first rung that decides. By the rule in section 4 an ACCEPT needs 10 blocks, so before the last rung only a REJECT or an INVALID decides; the orchestrator does not change that. If the owner wants ACCEPT at 5 blocks that is a rule change, so a new study.

Not written: the E2L driver (the same co-runner starts as `SubprocessEnv.start_corunners` around a victim LANE run: about 60 lines; until then E2L is run by hand from `generated/e2l-plan.json` with `lanes.sh start --set solo --lanes 1` and the co-runner commands the orchestrator uses), the stage-side `solo-admit` hook, the Worker's admission control.

RUN ORDER (nothing starts until the owner's word and an idle host; each step checks the guard itself).
Mini, after the CrateDB OLTP rerun and in the order of the schedule: (1) `bash remote.sh guard` must print `guard: clean`; `bash remote.sh deploy`; `bash remote.sh deploy-qual`; `bash remote.sh run preflight 3 12` (includes `profile-check`). (2) E4a: the mini cases of `generated/e4-cases.md` with fake studies, judged by `e4_faults.py check`. (3) E1: `e1-s1`, `e1-n3`, `e1-s2` with the kit's section 9 commands, then `pilot/replicate.py`. (4) E2L: `python3 -I e2_plan.py variant ~/ab-lanes/studies/pilot ~/ab-lanes/studies/pilot-r6 --id e2l-r6 --rounds 6` and `... pilot-corun --id e2-corun --rounds 100000` (on the mini, in `~/ab-lanes/qual`), then the conditions of `generated/e2l-plan.json`; score with `e2_score.py lock`. (5) E2: `python3 -I e2_run.py run --root ~/ab-qual/e2-<id> --plan generated/e2-plan.json --ranges e2/ranges.json --cells e2_cells.json --kit ~/ab-lanes --study ~/ab-lanes/studies/pilot-corun --qual ~/ab-lanes/qual --ladder 3,5,10` started as a background job; `e2_run.py status --root ...`; a file `HOLD` in the root or in `~/ab-qual/` pauses it between runs (the post4 reruns take the host first, D8). Try the whole logic without any host: `e2_run.py run ... --dry` (synthetic rows, a scratch root). (6) E5m: `qual_record.py facts`, fill the record, `qual_record.py check`.
Laptop, when idle (cores 0-3 are never used): `bash laptop_lanes.sh preflight`; E4b: `laptop_lanes.sh e4b-lines` gives six MEASURE 0 lines for the owner or the parent to queue; E3: `laptop_lanes.sh message --from T --to T` (the parent sends it to the Stateloop session with SendMessage on the owner's word, then `laptop_lanes.sh hold-on` for the window), `laptop_lanes.sh e3-line RUN STUDY` gives the MEASURE 1 line (`after=timed-deciding`), the line's own first step is `check-cores`; then E5l.

## 15. Round 3 (2026-11-14 night): the owner's priority is parallel runs, so the qualification starts by itself on the mini

The owner (2026-11-14 night): "I cannot stand machines being idle; run things in parallel, even with fillers if necessary; maybe throw out some runs, still faster than one by one." Written, tested with fakes, NEVER run on a host: `after_lean_then_lanes.sh` (the mini waiter), `lane_chain.py` (the chain it starts), `e4a_run.py` (E4a), `e2l_run.py` (the E2L driver, no longer by hand), `laneset.py` (the constant-lane-set rule), `capacity.py`, the lane set in the noise log, `laptop_lanes.sh stage|prep|night-plan`, `remote.sh stage`. Tests: `test_waiter.py` (12 checks: refusals, wait, cancel, expiry, hand-over, the chain stopping at its first FAIL with the reason), `e4a_run.py --fakehost` (every E4a case against fake sleepers and the captured mini topology), the selftests, `dry_test_k.py`.

### The chain on the mini (the waiter starts it; nothing to do after arming)

`after_lean_then_lanes.sh` waits until (1) the served lean rerun is over: its last stage `qLN03` is in `~/stages-2611c/leanov/done.list`, or the newest `LEANOV driver:` line in `~/STATUS.txt` says finished, STOP or STOPPED (an aborted lean rerun leaves the host idle, and an idle host is waste); (2) nothing runs (no stage, runner, driver, lean driver, bisect waiter); (3) the kit's guard prints `guard: clean`; (4) `~/cand-builds/STOP` still exists (the candidate build queue stays off, or it could start beside the lanes). Then `lane_chain.py` runs, one `LANECHAIN:` line per step start and end in `~/STATUS.txt`, the first FAIL stops the chain with the reason, and `chain-summary.md` is rewritten after every step:

| step | what | stops the chain when | hours (hours.py) |
|---|---|---|---|
| prep, variants, preflight | `lanes.sh prep` (wheels unpacked, hashed, uv cache warmed online once), the two study variants, `lanes.sh preflight 3 12` with the profile check | a command exits non-zero | in E1 |
| e4a | `e4a_run.py`: M1, M2, M4, M5, M6, M7 with fake jobs and the four model cases, judged by `e4_faults.py` | any case FAIL | E4a |
| e1 | `e1-s1`, `e1-n3`, `e1-s2`, then `replicate.py` against gate2 for both solo runs and the drift rule; N=3 not valid: the pre-registered fallback `e1-n2` runs once | a lane did not end ALLDONE, or N=3 is not valid (the owner reads `chain/e1/`) | E1 |
| e2l | `e2l_run.py`: 5 conditions x 2 passes (+ the declared rerun pair on a REPEAT) | a victim lane did not end ALLDONE (MOVES and TOLERATED are results) | E2L |
| e2 | `e2_run.py` rung by rung | three runs in a row failed (exit 2). A HOLD file, STOP or the dead-man is a HOLD (exit 75), not a failure | E2 |

Dead-man: `CHAIN_MAX_HOURS` (default 14) from the first start: no step starts after it, and e2l and e2 get a `HOLD` file and end at their next run boundary (killed after 40 minutes). Start the waiter again to resume: PASS steps are skipped, e2l and e2 continue at their last finished run. `touch ~/ab-lanes-qual/chain/STOP` stops before the next step and holds a running e2l or e2; `touch ~/ab-qual/HOLD` is for a higher-priority job (the post4 reruns); `bash ~/ab-lanes-qual/lanes.sh kill-switch on` is the emergency switch (every lane stops within seconds).

ETAs by script (`lane_chain.py eta`), counted from a start at 02:30 KST (the lean rerun ends about 02:00 to 02:30), the minimum and the cap of `hours.py`; the E2 cap (ladder to 10 blocks) is far past the 14 h dead-man, so the chain's first run ends in E2 and a second arming continues it:

<!--GEN:generated/chain-eta.md-->
| step | estimate hours (min to cap) | ETA end (min) | ETA end (cap) |
|---|---|---|---|
| prep | included in E1's preparation | | |
| variants | included in E1's preparation | | |
| preflight | included in E1's preparation | | |
| e4a | 0.6 to 0.6 | 11-15 03:05 | 11-15 03:05 |
| e1 | 3.8 to 5.4 | 11-15 06:50 | 11-15 08:27 |
| e2l | 5.3 to 7.2 | 11-15 12:08 | 11-15 15:40 |
| e2 | 12.3 to 38.7 | 11-16 00:27 | 11-17 06:25 |
<!--/GEN-->

Commands for the parent (the staging starts no job: copy only, niced, ionice idle, 30 MB/s, writes only under `~/ab-lanes-qual`, no idle guard on purpose):
`cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114 && export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh && LANE_REMOTE_DIR=ab-lanes-qual bash remote.sh stage`
then, to arm: `ssh mini 'mkdir -p ~/ab-lanes-qual/chain && cd ~/ab-lanes-qual/chain && setsid nohup bash ~/ab-lanes-qual/qual/after_lean_then_lanes.sh > waiter.start.out 2>&1 < /dev/null & echo $! > waiter.pid'`. Check: `ssh mini 'tail -n 5 ~/STATUS.txt | grep LANECHAIN; cat ~/ab-lanes-qual/chain/waiter.pid'`. Cancel: `ssh mini 'touch ~/ab-lanes-qual/chain/AFTER.cancel'`. Resume after a HOLD or the dead-man: arm again with the same command (add `CHAIN_MAX_HOURS=24` in front of `bash` to give it longer).

### Fillers: a constant lane set when there are fewer real lanes than slots

The owner's rule: a number counts only if its LANE SET (real lanes plus fillers) was constant over the whole study. Definitions: a slot is a compare lane position (mini 3, laptop 2) or the bulk position; its content is a real study (study id, unit set), a FILLER, or empty (declared). The lane set of a study is the contents of all slots; it is written at the study's start (the noise log of every lane shows it from then on, below).

- FILLER = `bwhog.py` in bandwidth mode, size hog-1 (1 process, 2 x 512 MiB) by default, pinned to ONE cpu of the empty slot's pair (never an SMT sibling or an idle partner, never the harness cores), started before the first arm of the first study of the wave and stopped after the last arm of the last, its per-second MiB/s log kept (proof that it was constant). A filler is a constant neighbour: it does not copy the lane it replaces; it only guarantees that the neighbour is the same in every block of every study of the wave. The default size is a guess; E2L (conditions c1 and c6l) says how much a hog adds beside a lane, and the filler size is fixed from that before the first parallel study, not after.
- WAVES: real studies of a wave start together (lane start offsets at most a few minutes: `LANE_OFFSET_MAX_S`), and the wave ends with its longest study. A study that ends early leaves its slot: a filler is NOT swapped in mid-wave (that changes the lane set for the others). The remaining rounds of the other studies after that change are DROPPED, not repaired: `laneset.py filter` keeps the rounds that lie inside the single stretch of constant lane set with the most rounds, and the study is valid when that stretch holds at least 11 rounds (10 clean pairs plus the dropped round 0), otherwise it continues in the next wave. Studies of equal planned length are put into one wave (hours.py has the lengths), so the dropped tail is small; 'still faster than one by one' is the kit's arithmetic in the capacity table below.
- WHAT THE NOISE LOG RECORDS (one record per lane every 2 s, `lanes.py noise`): `ts`, `foreign` (CPU of non-registered processes on the lane and its siblings), `sibling_cores`, `pkg_c`, `freq_khz`, `throttle`, `slept_s`, `noisy`, `timed_trees` and `timed_roots`, `other_bench_cores` and `other_bench_roots` (an unregistered benchmark process elsewhere), `lane_cores`, `co_runner_cores` (registered co-runners such as the hog), and, new, `lane_set` (every alive lane run of the root with its kind, and every registered co-runner process by name and count, for example `proc:bwhogx1`) and `lane_set_hash` (12 hex digits). A changed neighbour is a changed hash. The per-arm `.meta` adds the start and end temperature and frequency, the gate fields and `no_turbo`; the hog writes one JSON line per process and second; the E2 rows carry `lane_mode` and `co_runners`.
- HOW E2 JUDGES 'solo versus beside' FOR THE PAPER'S CELL CLASSES: per arm, which is a lane set: `h6` is the largest filler (hog-6, the whole bulk size) beside a solo-shape cell, `l1` is one real lane with the small unit set, `l2` is two heavy real lanes (all pairs busy), each against its own alone reference and A/A, by the pre-registered rule (section 4). A paper-class cell may later run beside a lane set only when that lane set is covered by an ACCEPTED arm of its class: no more busy pairs, no heavier unit class (small under heavy), no larger hog than that arm; and its run window must lie inside ONE segment of constant lane set (`laneset.py`). A cell whose window spans a change is not counted (rerun it solo or inside a constant set). A class with no ACCEPTED arm runs solo, as today.

### How many lanes can run in parallel (an ESTIMATE until E1 and E2 have run)

<!--GEN:generated/capacity.md-->
ESTIMATE, not a measurement: it stands until E1 (lanes valid at N) and E2 (cell classes beside) have run. Hours are the kit's, by script, for the nine candidate PR studies (planned rounds).

| | mini (i9-12900HK, turbo off) | laptop (Ultra X9 388H, turbo on) |
|---|---|---|
| compare lanes of 2 cores each, partners idle | 3 (P pairs, 6 idle SMT siblings) | 2 (E cores in two L2 clusters, 4 idle partners) |
| cores that are not ours | none (solo takes all P threads when no lane runs) | 4 (the owner's P cores 0-3) |
| extra E-core lane (UNTESTED lane type) | 1: cpus [[12, 13]] | 0 (the LP-E cores have no L3 and are the bulk lane) |
| L3 shared by the compare lanes | 24 MiB | 18 MiB |
| bulk and resource locks | one bw_heavy and one io_heavy holder; bw_heavy beside compare lanes allowed: False until E2L says otherwise | same |
| effective lanes (E lane at 1.8/2.5 of a P lane) | 3.72 | 2 |
| kit makespan of the nine studies, 1 lane to N lanes (N = the host's compare lanes) | 7.31 h to 2.74 h, speedup 2.67x | 3.69 h to 2.06 h, speedup 1.79x |
| against the host's existing single timed lane | the mini has none for these studies | the laptop's existing lane needs 1.86 h: 0.9x (below 1 means no gain) |

Reading: the mini supports three compare lanes in this layout and the kit's model gives them about the speedup in the table (an upper bound: it assumes the lanes do not disturb each other, which E1 and E2L test). The laptop supports two compare lanes, but the kit's lane overheads (start tickets, jitter, offsets) cost about as much as the second lane gains when processes last 1 to 12 s, so its lanes pay off for longer units, not for these glue studies.
<!--/GEN-->

### The laptop's night window 2026-11-16 01:00 to 06:00 KST (Stateloop's hold is confirmed by their session)

The exact queue lines and the sequence (print only; `laptop_lanes.sh night-plan 2026-11-16 01:00 06:00 lap1`): E3's line has JOB_MEM_GB 8 on purpose, so the heavy lane (open from 01:00 KST) is its gate and it cannot start in the daytime; the E4b lines come before it in the file (head of line) and run first on cores 14,15; E3's first step is `check-cores`. The heads-up text for the Stateloop session, refreshed with the date, is `generated/stateloop-heads-up-20261116.txt` (the parent sends it).

<!--GEN:generated/laptop-night-plan-20261116.txt-->
NIGHT PLAN 2026-11-16 01:00 to 06:00 KST (print only; the parent runs each step, the Stateloop message is sent by the parent on the owner's word)
  evening before (any quiet time; nothing timed): bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh stage && bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh prep    (copies the study and the wheels, warms the uv cache online once; niced on cores 14,15)
  00:30  bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh message --from '2026-11-16 01:00' --to '2026-11-16 06:00'   (print; the parent sends it with SendMessage; Stateloop's hold is confirmed)
  00:45  bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh hold-on 7         (writes the audit hold until 2026-11-16 06:00 + 1 h)
  00:50  bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh preflight         (profile-check, nothing on cores 0-3, hold state)
  00:55  queue, in this order in MEASURE-QUEUE.txt (head of line: E4b first, then E3):
         # E4b fake-job cases, in file order. Fake jobs only (sleep). The actions in the comments are done by the parent with the pids the lines print; nothing else is signalled.
         # L1: a MEASURE 1 fake holds the quiet flag; check ~/build-scratch/.laptop-quiet exists meanwhile and is gone within 10 s after it ends
         lane-qual-e4b-L1 | 1 | 2 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L1
         # L2: queued behind L1; cancel it WHILE WAITING with: touch ~/build-scratch/qb-cancel/<its quiet_build pid>; expect the line 'quiet_build: cancelled while waiting'
         lane-qual-e4b-L2 | 0 | 1 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L2
         # L3: kill -9 its quiet_build wrapper (its own pid, from qb-live/); expect no stale flag after the next wrapper ends
         lane-qual-e4b-L3 | 0 | 1 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L3
         # L4: takes the timed lock itself, so it must carry after=timed-deciding (CORES.md); kill -9 the holder, then flock -n ~/build-scratch/laptop-timed.lock true must succeed within 2 s
         lane-qual-e4b-L4 | 0 | 1 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L4 | after=timed-deciding
         # L5: stands in for a lane; the kill switch case itself (touch ~/ab-lanes/STOP with two fake lanes) is run by dry_test_k-style fakes through laptop_lanes.sh start, not by this line
         lane-qual-e4b-L5 | 0 | 1 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L5
         # L6: a fake Stateloop audit pinned to 10,11 for 20 s inside a compare2 round; the noise log must show noisy true (run it while E3 lane 2 is in a round)
         lane-qual-e4b-L6 | 0 | 1 | 1 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh fake L6
         # E3: MEASURE 1 alone on the laptop. JOB_MEM_GB 8 is deliberate: a line with JOB_MEM_GB >= 8 starts only while the heavy lane is open, and it opens at 01:00 KST (CORES.md), so the line cannot start in the daytime.
         lane-qual-e3-lap1 | 1 | 10 | 8 | 6,7,10,11 | LANE_MEM_GB=4 bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh start --study ~/ab-lanes-laptop/studies/pilot --run lap1 --seed 20261114 --until '2026-11-16 06:00' | after=timed-deciding
  01:00    the heavy lane opens: E4b L1 to L6 run on 14,15 (about 1 h), then E3 starts by itself (its first step is check-cores: exit 3 and COORDINATION: cores 10,11 busy abandons the window)
  06:00    E3's dead-man deadline: no new round starts; bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research/mini-ab-lanes-20261114/laptop_lanes.sh hold-off; judge with e3_thresholds.py and the kit's replicate.py (n 2); then qual_record.py
<!--/GEN-->

<!--GEN:generated/stateloop-heads-up-20261116.txt-->
PROPOSAL from the HumemAI session (host lane qualification, E3), for the Stateloop session to apply or decline.
I would like cores 10,11 of the laptop for two timed compare lanes from 2026-11-16 01:00 to 2026-11-16 06:00 (a night window, the owner's cores 0-3 are not touched). Your browser audits pin to 10,11 today (taskset -c 10,11, PRECHECK_CPUS).
Could you, for that window only, either (a) set PRECHECK_CPUS=14,15 for the audit runs, or (b) hold the audits? I write ~/build-scratch/audit-hold (until=<epoch>, cpus=10,11) while the window is open; if you prefer a check on your side, three lines in the audit pre-check would honour it:
  hold=$HOME/build-scratch/audit-hold
  [ -f "$hold" ] && [ "$(sed -n 's/^until=//p' "$hold")" -gt "$(date +%s)" ] && export PRECHECK_CPUS=${PRECHECK_CPUS_HELD:-14,15}
My side waits up to 10 minutes for 10,11 to be free before it starts and records any foreign CPU on the lane cores (an overlap costs me the pair, never silently). Nothing of yours is touched by me. A short reply with yes, no or a different window is enough.
<!--/GEN-->

## 16. Files

`e2_ranges.py` (ranges and class durations from the n=3 table), `e2_run.py` (the E2 orchestrator), `e2l_run.py` (the E2L driver), `e4a_run.py` (E4a), `lane_chain.py` and `after_lean_then_lanes.sh` (the chain and its waiter), `laneset.py`, `capacity.py`, `test_waiter.py`, `cell_recipe.py` (the single-cell launch recipe), `e2_cells.json` (the cells and their stages), `e2_plan.py` (block plan, hours, resource lock plan, study variant), `e2_score.py` (the acceptance rules of E2 and E2L), `bwhog.py` (the hog), `e4_faults.py` (case table, reference model, checker), `qual_record.py` (record template, facts, validator), `hours.py` (hours and schedule), `e3_thresholds.py` (laptop thresholds from gate2), `embed.py` (pastes generated tables into this README), `e2/ranges.json`, `e2/ranges.md`, `generated/` (plans, hours, cases, thresholds), `QUAL-RECORD-TEMPLATE.md`, `amendment1_check.py` (the data rule of Amendment 1), `lanes-glossary.md`, `lane-rename-inventory.md` (history of 2026-11-14), `SHA256SUMS`. Self-tests: `uv run --no-project python -I SCRIPT --selftest` for each script; `compile(src, name, "exec")` and `uv run --no-project --with pyflakes python -m pyflakes` over all of them; the last results are in the commit message.

## 17. Amendment 1 (pre-run, 2026-11-15)

What changed. DECISIONS #352 decided the host lane vocabulary and said to apply it after the qualification; the owner agreed on 2026-11-15 to apply it BEFORE the first run, and DECISIONS #353 records that correction. Nothing in this folder had run on any host (no cell, no container, no pinned process: the first line of this README says so), so this is an amendment made before any data, not a rule change after seeing data (DECISIONS #240 point 8). The state before the amendment is commit `54f0e87e3` of this notes repository.

- Classes: exactly `solo`, `compare`, `bulk` on both hosts. The class `light` is removed (host profiles, `lanes.py`, `e4_faults.py`, the tests, the docs). On the mini it shared the bulk cores, and its one separate rule, no resource lock beside a compare lane, is what a bulk job without a lock already is. On the laptop its cores 14,15 (dry runs and checks, CORES.md) are a core request of a bulk job. `sys` stays as the reserved harness cores and is not a class a job asks for.
- Core request: a bulk job may ask for a subset of the bulk lane's cpus (`lanes.sh job-cpus --class bulk --cores 14,15`; the queue's `HEAVY_CPUS` field is the same thing). A request outside the lane, on a class that takes none, or an empty or unreadable one is refused (`ADMIT REFUSED ... reason=cores-outside-lane`, exit 4). The reference model of E4 (`e4_faults.py admit`) has the same reason codes (`cores-outside-lane`, `cores-not-requestable`, `class-not-requestable`). The mechanism is covered by the kit tests and the model's self-test, not by a new registered E4 case.
- Resource locks: the "tokens" are now RESOURCE LOCKS: `[locks]` in the host profiles, `lock.bw_heavy` and `lock.io_heavy` in the qualification record, the reason codes `lock-held`, `lock-beside-compare` and `compare-no-locks`, the log field `locks=`. The lock names `bw_heavy` and `io_heavy` stay. The full phrase "resource lock" is on purpose: it is not the lane lock or the solo lease of the Worker's admission control (control-plane #253, #255); the short form `lock` appears only in data keys.
- E2T is E2L everywhere: `e2l_run.py` (git mv of `e2t_run.py`), `generated/e2l-plan.json`, the `LANECHAIN` step label `e2l`, the run ids `e2l-r6` and `e2l-corun`, the hours, capacity and ETA tables, `after_lean_then_lanes.sh`, `lane_chain.py`, `e2_plan.py lock`, `e2_score.py lock`, `remote.sh stage`.
- The word "lane" for scheduling stays; the collision with benchmark lanes (`e2`, `l1tpc`, `l2`, `l3d`) is handled by the qualifier rule of `lanes-glossary.md` (host lane, benchmark lane). The glossary is final, no longer a draft.
- Wording only: the adjective for the unit set of arm `l1`, gap G1 and the kit README is now "small" or "small unit set", so the word no longer reads as the removed class. The arm's definition (kit lane set 3) is unchanged.

What did not change. The seeds, the acceptance numbers and thresholds, the cell classes and their figures, the hog sizes, the arms, the block orders, the stop rules and the one declared rerun of each experiment. Checked by script (`amendment1_check.py OLD_REF`, below): in sections 1 to 16 no number was removed or changed (the only added numbers are the references to this amendment), and a word-level diff shows renamed words plus the listed manual edits and nothing else. The seeded order of the E2L conditions is byte-identical to the old E2T order: its random stream label stays the old word on purpose (a new label would reshuffle it), and `generated/e2l-plan.json` equals the old `e2t-plan.json`.

Re-hashed: `SHA256SUMS` of this folder (same files, `e2t_run.py` now `e2l_run.py`, new hashes; `amendment1_check.py` and the docs are not part of that set) and `pilot/SHA256SUMS` of the kit (its files did not change, `sha256sum -c` passes). There is no `SHA256SUMS.mini` in either folder. The kit must be staged again before it runs (the mini has not received it yet).

E4 case list: 16 cases before and 16 after, same ids. Text changed (renamed words only) in: M3, B1. M3: "token" is "resource lock" in the action, `token-held` is `lock-held` in the expected line. B1: the same, `token-beside-compare` is `lock-beside-compare`, and the failure text says E2L. No other case changed. No case tested the class `light` as such: the `light` class appeared only in two assertions of the model's self-test. One (a `light` request beside a solo cell is refused with `solo-running`) is MAPPED to the same assertion for a bulk job without a lock; the other (a "light bulk job beside a compare lane" is admitted) was already the bulk-without-lock case and only its comment changed (no duplicate remains). The laptop cases L1 to L6 ran as MEASURE 0 lines on cores 14,15, which was the light lane's convention; they stay and are now a bulk job with the core request 14,15, which `laptop_lanes.sh e4b-lines` checks against the bulk lane (`lanes.sh job-cpus`) before it prints a line.
