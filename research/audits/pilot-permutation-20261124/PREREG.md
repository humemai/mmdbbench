# Pilot of permuted neighbours on the mini's compare lanes: pre-registration (DRAFT of 2026-11-24, evening, for mmdbbench#164)

Status: DRAFT. Nothing has run on the mini, nothing is queued, nothing is posted. It becomes the pre-registration when I post it on #164 with the lock block of section 12 filled in by `build_prereg.py` (the hashes of the files). From then on every value below changes only by my word, and a change after the first run of a leg makes it a new pilot (the rule of the lane qualification plans of 2026-11-18 to 2026-11-22). This file lives in the notes of the benchmark repo, which has no remote. It replaces the draft of the morning of the same day.

Every number in this file is written by `build_prereg.py` from the output of the scripts named in section 12 (`select_cells.py`, `plan.py`, `cost_legs.py`, `smoke.py`, `smoke_runner.py`), or is a design constant of #164 (5 runs per target and level, 3 solo runs, 3 percent) or of the lane documentation, and the cited ones are checked against the file they come from.

## 0. What changed since the draft of the morning

- My decisions of 2026-11-24 on #164 (comment of 2026-11-23, read again): n=5 means 5 runs per target and neighbour level; the real cells cover the disk I/O and the cache and latency classes; for compute and memory bandwidth the calibration probes `cpu` and `membw` are the targets and the report says so; the non-compute classes get their qualification through a pre-registered plan written first (`QUALIFICATION-PLAN.md`), never by relabelling a job's class.
- When: not January. The mini is idle now and the 26.12.1 small pass starts after the engine release (about 2026-12-02), so the legs that the record admits today run this week, and the 26.12.1 pass can use three lanes if they pass.
- Heat: the mini throttled with three busy compare lanes (humem-ops#480: 91 C, 33 to 48 s of throttle per job on 2026-11-22, and two busy lanes also throttled later that night). So a block has at most two busy lanes, the third lane carries a light neighbour, a thermal gate and a throttle reading belong to every run, and a separate heat run (leg H) measures three busy lanes for 30 minutes before any pass uses three.
- The design follows the record: the order only puts a class on a lane that the mini's record admits (section 8). That is why the legs below are not the full square of the issue; the full square needs the qualification plan first.

## 1. Question

Can the absolute figure of a cell be recovered from runs on compare lanes beside permuted neighbours, within 3 percent of its solo figure, for each resource class (compute, memory bandwidth, disk I/O, cache and latency)? The lane documentation (humem-ops `docs/lanes.md`, "Absolute figures") says a compute-bound cell beside compute neighbours stays close to solo, and that memory-bound and disk-bound cells beside other jobs are biased. Averaging over random neighbours does not remove that bias, so the pilot estimates the neighbour effect and reports the idle-neighbour figure with its interval.

This is a pilot of the method on the small size, where a run takes minutes and a mistake is cheap. It is not a benchmark row, and no figure from it goes on the page or into a paper.

## 2. Targets

Two kinds, as decided on #164.

- Stand-ins for the classes that have no eligible real cell: the calibration probes `cpu` (class compute) and `membw` (class memory bandwidth) of the lane kit, time boxed (60 s each), one figure per run (operations per second, megabytes per second). The report calls their class verdicts PROBE-PASS or PROBE-FAIL and never PASS.
- Real cells for disk I/O and for cache and latency: the four cells of `picks.json`, chosen by `select_cells.py` before any run by the rule written in its docstring (one ArcadeDB arm of a small-size cell of the 26.11.1 landing; a median wall time of at least 60 s; at most 1.5 cores used on average; a memory cap of at most the 12 GiB of a compare lane; jvm before native, embedded before server, shortest first). They are two cells of one family (`l2` interactive graph OLTP at `sf1`) in two durability classes, so a verdict is about that family, not about the class. They are legs L5 and L6 and are not claimable yet (section 9).

The rule was fixed after I had seen the row totals of cpu time, I/O and peak memory per cell, and before any wall time, class or pick was computed. The thresholds were not changed after the pick was printed.

```
Funnel per class (candidates, then left after S1, S2, S3):
  compute             12   4   3   0
  memory bandwidth     8   8   4   0
  disk I/O            12   8   8   4
  cache and latency    8   8   4   4
```

```
PICK (rule P1 to P3 of the docstring):
  compute: NO ELIGIBLE CELL after S1 to S3
  memory bandwidth: NO ELIGIBLE CELL after S1 to S3
  disk I/O: l2_arcadedb_graph_embedded_oltp_sf1_dstrict  arm jvm-embedded  median wall 585 s [574, 607] over 4 runs  cores 1.06  cap 8g
  disk I/O: l2_arcadedb_graph_server_oltp_sf1_dstrict  arm jvm-server  median wall 594 s [582, 609] over 3 runs  cores 1.07  cap 8g
  cache and latency: l2_arcadedb_graph_embedded_oltp_sf1  arm jvm-embedded  median wall 575 s [565, 583] over 4 runs  cores 1.09  cap 8g
  cache and latency: l2_arcadedb_graph_server_oltp_sf1  arm jvm-server  median wall 565 s [545, 595] over 3 runs  cores 1.03  cap 8g
```

For compute and memory bandwidth no real cell passes the rule at the memory cap of a compare lane (the near-miss list is in section 14): the compute candidates that pass the time and thread screens are the `l1tpc` OLTP cells, whose landed cap is 16 GiB although their measured peak is far below 12 GiB; the bandwidth candidates are scans that use many cores or have a 32 GiB cap. That is why the probes stand in, and why the report says so for those two classes. I do not relax the rule.

## 3. Design

All of it is fixed before the first run of a leg; the seed of the orders is in the lock block and the order files are hashed there.

- **Block.** A permuted block has the target on one compare lane, one busy neighbour stream of the leg's level on a second lane (or none), and a light neighbour on the third lane. The light neighbour is a process of the study that is busy about 1 percent of the time on its lane's cores, so that three claims are in the lanes in every block, as they will be in a three-lane pass, without more heat. In the `idle` level both neighbours are light. At most two lanes are busy at once.
- **Levels.** `idle`; `compute` (the `cpu` probe, looped over the whole target run); `membw` (the `membw` probe); `io` (the `io` probe). A stream covers the whole target run: it starts with the target and stops when the target writes its end marker. A target run in which a neighbour covered less than 95 percent of it is invalid.
- **Runs per level.** 5 per target and level (reading B of the draft, my decision of 2026-11-24).
- **Order.** Seeded, balanced, written down (`plan.py`, docstring): the level order of a round is a cyclic Latin-square row of a seeded permutation (reversed in later cycles), the lane position of the target is equal within one among the lanes that the record admits for that level, the neighbour lane alternates, targets are interleaved, and a seeded search takes the first order whose correlation between the run order and every level and position dummy is at most 0.30. With 5 runs per level the three lane positions cannot be exactly equal (2, 2 and 1); the one run in excess goes to the position with the smallest total.
- **References.** For every target: a solo set on the `solo` lane at full width (cores 0 to 11) at the start and at the end, 3 runs each, and 1 run in the middle; and the same target alone on two cpus (a compare lane with nothing beside it, every admitted lane once per set) with the same counts. The two widths keep the lane-width effect (full width against two cpus alone) apart from the neighbour effect (two cpus alone against two cpus beside neighbours). The solo figure of the pass rule is the median of the 6 start and end runs at full width.
- **Stages and claims.** The solo lane and the compare lanes cannot run together, so a leg is five stages, each one claim per lane: s1 solo start set; s2 compare lanes (the alone start set, the first three rounds, the alone middle run); s3 solo middle run; s4 compare lanes (the last two rounds and the alone end set); s5 solo end set. Each compare stage is one claim per lane that runs its units in lock step with the other two (section 8).
- **Thermal gate and throttle evidence.** Before every unit the leader waits until the package is at most 70 C (the profile's gate; poll 10 s, cap 900 s) and writes the result into the row (`gate_ok`, `gate_wait_s`, `pkg_c_start`). Every row carries the package temperature at the start and its maximum, and the throttle time of the lane's cores read from the `thermal_throttle` counters before and after the run, as the Worker's sampler reads them (humem-ops `sampler.py`). A run is invalid when its throttle time is above 1 percent of its wall time, when the throttle could not be read, or when the gate was not held. Invalid runs are replaced in one top-up stage, never dropped (section 7).
- **Legs.** What can be claimed now is in the table; the hours come from `cost_legs.py` (section 12 has the output).

| Leg | What | Targets and levels | Units | Claims | Hours low / central / high | Claimable |
|---|---|---|---|---|---|---|
| L0 | smoke of the chain on the mini (shortened, never data) | cpu: idle, compute | 6 (1 alone2, 4 perm, 1 solo) | 4 | 0.2 / 0.2 / 0.3 | yes |
| L1 | compute: probe cpu beside idle and compute neighbours | cpu: idle, compute | 24 (7 alone2, 10 perm, 7 solo) | 9 | 1.0 / 1.0 / 1.3 | yes |
| L2 | bandwidth stand-in: probe membw (compare1 only) beside idle and compute neighbours | membw: idle, compute | 24 (7 alone2, 10 perm, 7 solo) | 9 | 1.0 / 1.0 / 1.3 | yes |
| L3 | probe cpu beside idle, compute and one membw stream (on compare1) | cpu: idle, compute, membw | 29 (7 alone2, 15 perm, 7 solo) | 9 | 1.1 / 1.1 / 1.5 | yes |
| L4 | probe cpu beside idle, compute and one io stream (on compare1) | cpu: idle, compute, io | 29 (7 alone2, 15 perm, 7 solo) | 9 | 1.1 / 1.1 / 1.5 | yes |
| H | heat run: compare1 membw, compare2 cpu, compare3 cpu at once for 30 minutes (decides whether three busy lanes may be used) | compare1 membw, compare2 and compare3 cpu, 1800 s | 1 (1 heat) | 3 | 0.6 / 0.6 / 0.6 | yes |
| L5 | disk I/O: the two strict cells of picks.json (compare1 only) beside idle and compute neighbours | l2_arcadedb_graph_embedded_oltp_sf1_dstrict jvm-embedded: idle, compute; l2_arcadedb_graph_server_oltp_sf1_dstrict jvm-server: idle, compute | 48 (14 alone2, 20 perm, 14 solo) | 9 | 8.5 / 10.0 / 12.3 | no: the cell command (one cell at its landed settings on the 26.11.1 pin) written and hashed in an amendment |
| L6 | cache and latency: the two relaxed cells of picks.json (compare1 only) beside idle and compute neighbours | l2_arcadedb_graph_embedded_oltp_sf1 jvm-embedded: idle, compute; l2_arcadedb_graph_server_oltp_sf1 jvm-server: idle, compute | 48 (14 alone2, 20 perm, 14 solo) | 9 | 8.2 / 9.7 / 12.0 | no: the cell command, as L5 |

- **Why more than one probe leg.** The record admits a class on a lane only as far as its `lanes_proven` goes: `compute` three lanes, every other class compare1 only. So a memory-bandwidth or disk stream, and a target of such a class, sit on compare1, and the compute stream and the light neighbour sit on the other lanes. L3 and L4 put one such stream beside the `cpu` target (the target on compare2 or compare3), L2 puts the `membw` target on compare1 beside idle and compute neighbours. The claim of compare1 carries the class of the stream it hosts in that leg, so no claim is mislabelled.

## 4. Analysis

`analyze.py` reads the order file and the rows files and nothing else; every number of the report is computed there. Per target, a linear model of the log of the figure of the valid permuted runs: one intercept, one effect for each non-idle level, one effect for each lane position (effect coded, so they sum to zero), and a linear drift term in the planned run order of that target (the change over the whole pilot). The idle-neighbour figure is the exponential of the intercept: the idle level, averaged over the lane positions, at the middle of the pilot. The interval is the 95 percent interval of the model with a robust (HC3) standard error and a t quantile, and of a residual bootstrap (leverage corrected, 10000 resamples, seed 1); the wider of the two is used, coefficient by coefficient. The neighbour effects are the exponentials of the level coefficients with their intervals: the interference matrix (target by level). A level or position with no valid run, or a singular design, makes the target UNDECIDED.

- **Cell PASS** when the idle-neighbour figure is within 3 percent of the solo figure and the half-width of its interval is within 3 percent of the figure.
- **Cell FAIL** when the whole interval lies outside plus or minus 3 percent of the solo figure.
- **Cell UNDECIDED** otherwise, and always when: a set of solo runs spreads by more than 3 percent from smallest to largest, or the start and the end median of the solo runs differ by more than 3 percent, or a set has fewer than 2 valid runs; more than 10 percent of the planned permuted runs are invalid or missing (one of 10, two of 20); the realised design has a level or position confounded with the run order (correlation above 0.60; the planned order is held to 0.30); or the model cannot be identified.
- **Class.** PASS needs at least 2 real cells, all PASS. A class whose only targets are probes gets PROBE-PASS or PROBE-FAIL. Any FAIL is FAIL. A class with no target has no verdict.
- **Interim read.** After stage s2 (three of five rounds) `analyze.py --interim` can say EARLY-FAIL: at least 3 idle runs and their median differs from the solo median by more than 10 percent. It stops nothing by itself; I read it before queueing stage s3.
- **Reported besides the verdict:** the figure against the two-cpu solo figure and the lane-width effect; the middle anchors against the reference (drift of the host); the drift term; the lane position effects; the invalid runs and why; the design as realised.

The comparison for the pass rule is against the full-width solo figure, because that is the figure the page holds. A cell that fails against the full-width figure and passes against the two-cpu figure fails because of the lane width, not because of the neighbours, and the report shows both.

## 5. What each outcome means

| Leg | PASS | FAIL or UNDECIDED |
|---|---|---|
| L1 compute (probe `cpu`) | PROBE-PASS: a compute-bound figure taken on a compare lane beside compute neighbours and one light neighbour is within 3 percent of its solo figure, with the interval of the method. The calibration of 2026-11-19 stands, for probe-shaped cells | the calibration is not reproduced by this method: no absolute figure of a compute cell from a compare lane until it is understood |
| L2 bandwidth stand-in (probe `membw`, compare1) | PROBE-PASS: a bandwidth-bound figure on compare1 beside idle and compute neighbours stays within 3 percent | bandwidth-bound figures stay solo |
| L3 and L4 (probe `cpu` beside one `membw` or `io` stream) | no verdict of their own: the neighbour effects are the result (the interference matrix of a compute target); they tell whether a bandwidth or disk stream on compare1 moves a compute figure on the other lanes | the same |
| H heat | HEAT-PASS: no lane throttled more than 1 percent of 1800 s and the package at most 88 C (the highest reading of a run without throttle in humem-ops#480). The 26.12.1 pass may then use three busy compare lanes for compute work of that heat | HEAT-FAIL: it keeps at most two busy lanes plus a light one |
| L5 and L6 (real cells, compare1 only) | the cell class PASS or not for that cell family at compare1 beside compute neighbours; whether it carries to compare2 and compare3 is the qualification plan's question | solo |

A PASS carries to the large size only for cells that fit a compare lane. A compare lane has 2 cpus and 12 GiB, so cells with larger caps cannot run on it at all. If no leg passes, nothing changes and the large pass is planned on solo lanes with caps and fewer cells, as #164 says.

## 6. What it may not claim

- Nothing about the new host (Ryzen 9 9955HX, February 2027). Its cores, cache layout and memory differ, so no figure, interval or verdict of this pilot carries over. A short version (one target per class) is repeated there as part of its qualification.
- Nothing about an engine. The probes have no engine, and the real cells are one engine in two arms and one cell family.
- Nothing about a class that has no target, about cells that depend on thread count, or about cells with a cap above a compare lane.
- A PROBE-PASS says that this method recovered the absolute figure of that probe within 3 percent. It does not say that a real cell of the class would pass.
- No row of the pilot enters the freeze (`runs_paper.csv`), the page, a release or a paper, and the pilot is not posted as a result outside the notes without my word.

## 7. Stop rules

- **Priority.** The 26.12.1 small pass has priority. A leg starts only while no timed study, pass stage or gate holds the mini, and I queue stage by stage, so between two stages the mini is free for a job of the pass.
- **Solo set unstable.** If the runs of a solo set spread by more than 3 percent, or the reference medians differ by more than 3 percent between the start and the end, the target is UNDECIDED (section 4).
- **Interim.** EARLY-FAIL (section 4) is read after stage s2; I decide then whether to run the rest, and I say why in the notes.
- **Invalid runs.** A run that a Worker halt, a missing lane, throttle, a gate that was not held, a neighbour that did not cover it, or a failed probe makes invalid writes a `failed` row or is flagged by `analyze.py`; it is never retried in place. `analyze.py` writes the list of units to replace, `plan.py topup` makes one more stage of replacement claims (stages `t1c` and `t1s`), and a run that is invalid again stays invalid. Replacement runs sit at the end of the order, so their place in the drift term is their real one. A target with more than 10 percent invalid is UNDECIDED.
- **A stage that cannot start.** If a lane of a compare stage never starts, the first rendezvous fails after 30 minutes and the claims exit 4; I queue the three claims again with `-r2` on every OUT. If a unit cannot gather its three lanes within 10 minutes it is aborted for all of them, two aborted units in a row end the stage, and the aborted units go to the top-up.
- **Heat.** A leg pauses between units while the package is above 70 C (cap 900 s, then the run is invalid). If more than 20 percent of the permuted runs of a leg are throttled, I stop the pilot, report it on humem-ops#480 and wait for its fix. Leg H is the measurement for three busy lanes. It is only about the `cpu` and `membw` probes; a JVM study heats more, so a HEAT-PASS says three lanes of that heat, not of every study.
- **Budget.** Each leg ends when its claims are done or when I stop it. The kill switch is the Worker's `STOP` file. The hours per leg are an estimate, not a limit.
- **No tuning.** No threshold, cell, level, count, order, constant or analysis step changes between runs of a leg. A rule changed after a run is a new pilot of that leg.

## 8. Where it runs

On the mini, through the Humem Tower's start queue (`queue_add`), which the mini's Worker drives since 2026-11-22 for the compare lanes and since 2026-11-23 for `solo`. Nothing is started by hand, nothing runs outside the Worker's admission, and no claim carries a class it does not have. The claims are in `RUN-RECIPE.md` (generated, private): study folder, `out`, lane and `cell_class` of each, and the copy lines. A study is a folder `~/humem-drill/repros/pilot164-<leg>/` with `run_ab.sh`, `pilot_run.py`, `probes.py` (a copy of humem-ops `probes.py`, hashed) and `order.json`.

- **Admission as it is.** The record `mini-2026-11-19-1b62305a8e21` has a `classes` block with `compute` only: a `compute` claim may use any of the three compare lanes, every other class and a claim with no class is admitted on compare1 only. A solo claim takes no class. The orders are built with `lanes_proven` compute 3, bw_heavy 1, io_heavy 1, none 1, so no claim of the legs below is refused by class. L0 shows the chain on the host before any data is taken (three compute claims at once, the pinning, the evidence). It does not show that a `bw_heavy` or `io_heavy` claim on compare1 is admitted beside compute claims on the other two lanes: the docs say so (check 8 reads the class of the claim for its own lane only), but nobody has run it. The first compare1 claim of L2 is that test, and if the Tower or the Worker refuses it, L2 to L4 and H wait for my decision and nothing is relabelled.
- **Lock step.** The three claims of a compare stage are started by the Worker one tick apart. The runner of each lane prepares its work, writes a marker, and the leader (compare1) starts all three together after the thermal gate. The markers are files in the study folder (`sync/`). The runner pins itself to the lane's cores, reads them back, and refuses to run if it may use other cores.
- **Evidence.** Per run, the row of the runner (section 3). Per claim, the Worker's own `lane-evidence.json` (co-runners, `host_lane_mode`, throttle, gate, `halted_by`), which I read next to the rows. A halted claim is restarted by the Worker; the runner skips units that have rows, and writes `failed: interrupted` for the unit that was cut.
- **Rate limit.** The write tools allow 10 calls per hour per area (humem-ops `write-tools.md`). The recipe has as many claims as the legs need; I queue them over several hours, stage by stage.

## 9. Real-cell legs and the qualification plan

L5 and L6 need two things that do not exist yet, and I do not write them under this registration.

- **The cell command.** One cell of `picks.json` at its landed settings on the 26.11.1 pin (the image and wheel digests of the landed rows), run inside a claim on two cpus and 12 GiB, with a figure (the cell's wall time). `pilot_run.py` refuses a `cell:` workload until it exists. It is written, hashed and posted as an amendment before the lock of L5 and L6, and the legs are then locked with their own order hashes. An amendment changes nothing registered here.
- **Qualification of the classes beyond compare1.** The strict cells need `io_heavy` on more than one lane and the cache and latency cells need a class that does not exist yet (open point 3 of the draft). `QUALIFICATION-PLAN.md` is the pre-registered plan: what rounds, what ratios decide, the thermal gate, how long. It is written first, as #164 says. After it has run, `plan.py build --lanes-proven io_heavy=N` makes the order for the full square of the issue (every lane position, a bandwidth or disk stream on every admitted lane), and that order is another amendment.

## 10. The twelve open points of the draft of the morning, closed

| # | Point | Closed as | By |
|---|---|---|---|
| 1 | Reading of n=5 | 5 runs per target and neighbour level | #164 decision 1 |
| 2 | Compute and bandwidth have no eligible cell | the probes `cpu` and `membw` are the targets, the report says so (PROBE-PASS, never PASS); no new rule for the `l1tpc` cells | #164 decision 2 |
| 3 | Cache and latency has no calibration class | no class: its claims are unclassed and admitted on compare1 only until a class and a probe exist in humem-ops (a change that is not mine, listed in section 13); no relabelling | #164 decision 3 |
| 4 | Admission | the pilot is designed to the record as it is; the other classes through `QUALIFICATION-PLAN.md`; no launcher outside the Worker, no relabel | #164 decision 3 and 4 |
| 5 | Reference width | the pass is against the full-width solo figure; the two-cpu figure and the width effect are reported beside it | mine, an implementation detail; reopen before the post |
| 6 | Heat | at most two busy lanes and a light third; a thermal gate and a throttle reading per run; invalid above 1 percent throttle; leg H for three busy lanes; humem-ops#480 stays open | my instruction of 2026-11-24 |
| 7 | Neighbours are probes | yes: `cpu`, `membw`, `io`, one busy stream per block; cache and latency is not a neighbour level | mine; #164 lists four levels |
| 8 | Memory of a compare lane | 12 GiB, read from the live `worker.toml` of the mini on 2026-11-24 (`memory_gb = 12` for the three lanes) | read, not assumed |
| 9 | Engine pin | the probe legs have no engine; L5 and L6 stay on the 26.11.1 pin and need its images and wheels on the mini when they run, so they are scheduled around the 26.12.1 pass | mine; open for me in section 13 |
| 10 | One cell family | stays, and the report says so (section 2) | mine |
| 11 | Place in the order | the probe legs this week on the idle mini, before the 26.12.1 pass; the real-cell legs later, never while a timed study holds the mini | my instruction of 2026-11-24 |
| 12 | Scripts | `plan.py`, `analyze.py`, the runner, `cost_legs.py`: written, smoke-tested, hashed (sections 11 and 12) | done |

## 11. Smoke results

Both smokes run on the laptop on synthetic data and on 2-second probes. They are results of the instrument, not of the pilot. `smoke.py` simulates pilots with a known truth (neighbour effects, lane positions, drift, noise), checks that the analysis recovers it, that the pass rule gives PASS and FAIL where it must, that an unbalanced order is refused, and how missing, throttled and uncovered runs are handled. `smoke_runner.py` starts the three claims of a stage of the smoke leg at once on three cores of the laptop and checks the lock step, the roles, the rows, the resume, the refusals and the rendezvous failure.

```
ok    plan L1: the same seed gives the same order (salt 1)
ok    plan L1: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L2: the same seed gives the same order (salt 0)
ok    plan L2: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L3: the same seed gives the same order (salt 0)
ok    plan L3: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L4: the same seed gives the same order (salt 0)
ok    plan L4: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L5: the same seed gives the same order (salt 0)
ok    plan L5: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L6: the same seed gives the same order (salt 0)
ok    plan L6: balanced as built (equal runs per level, positions within one, drift correlation at most 0.3)
ok    plan L1: lane positions over all runs [4, 3, 3] (within one)
ok    plan L3: the compare1 claims carry the class of the stream they host (bw_heavy), compare2 and compare3 only compute
ok    plan L3: a membw stream is on compare1 only, so its target is never on compare1
ok    t quantile 0.975 at 5, 13 and 30 degrees of freedom equals 2.5706, 2.1604 and 2.0423
ok    recovery over 100 simulated pilots: interval covers the truth for the idle figure, the compute effect and the membw effect in 99, 98 and 97 of 100
ok    recovery: mean error of the idle figure, compute and membw effects -0.00000, +0.00027, -0.00019 (log scale, noise sd 0.004)
ok    truth idle +1 percent over solo, noise sd 0.4 percent: verdict PASS (ratio 1.0073, half-width 0.34 percent)
ok    neighbour effect membw recovered: x0.9223 [0.9165, 0.9282] for a truth of x0.92
ok    lane position effect of compare1 recovered: x1.0020 for a truth of x1.0040
ok    truth idle +6 percent over solo: verdict FAIL (ratio 1.0572)
ok    noise sd 3 percent: verdict UNDECIDED, half-width 4.58 percent (never PASS with a half-width above 3 percent)
ok    design check: an order sorted by level (all idle runs first) is refused as confounded with drift: cpu: run order is confounded with level compute (correlation +0.87)
ok    design check: every run of one level on a single lane is refused: cpu/compute: lane positions not equal within one {'compare1': 0, 'compare2': 0, 'compare3': 5}
ok    design check: a run on a lane that the record does not admit for its class is refused
ok    analyze.py exits 2 with REFUSED for the unbalanced order (REFUSED: the order is not a balanced design:)
ok    analyze.py end to end on a balanced L1 order through files: exit 0, verdict PASS
ok    one missing run of 10 is tolerated: verdict PASS, invalid 1
ok    three missing runs of 10: UNDECIDED with the reason 3 of 10 planned permuted runs are invalid or missing (at most 1)
ok    two throttled runs (5 s of 60 s) are invalid and listed: throttled 5000 ms of 60000 ms
ok    a neighbour that covered 30 s of a 60 s run makes the run invalid (coverage rule)
ok    invalid.json lists the 3 units to replace: 3 ids
ok    plan.py topup: 3 replacement units in stages ['t1c'], claims ['pilot164-l1@t1c-c1', 'pilot164-l1@t1c-c2', 'pilot164-l1@t1c-c3']
ok    after the top-up stage the three runs are replaced: invalid 0, verdict PASS [] []
ok    a second top-up stage is refused (one per leg)
ok    a failed row and the later row of the same run in two files: read, exit 0
ok    two usable rows of one run: REFUSED, exit 2
ok    the start and the end set of solo runs 8 percent apart: UNDECIDED, reason: the start and the end median of the solo runs differ by 0.080
ok    interim read, truth idle +15 percent over solo: EARLY-FAIL
ok    interim read, truth +1 percent: NO-EARLY-FAIL
ok    heat leg: no throttle and 83 C at most is HEAT-PASS
ok    heat leg: 40 s of throttle on one lane in 1800 s (2.2 percent) is HEAT-FAIL

SMOKE OK: 43 checks
```

```
ok    three compare claims of stage s2 ran to the end, exit 0 (compare1 0, compare2 0, compare3 0)
ok    compare1: 5 rows, one per unit where the lane has a role
ok    compare2: 4 rows, one per unit where the lane has a role
ok    compare3: 5 rows, one per unit where the lane has a role
ok    L0.a.cpu.start0: target row has a figure (5.183e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.a.cpu.start0: the lanes started within 0.00 s of each other and the neighbours ran until the target ended
ok    L0.p.cpu.compute.r0: target row has a figure (5.629e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.p.cpu.compute.r0: the lanes started within 0.01 s of each other and the neighbours ran until the target ended
ok    L0.p.cpu.compute.r0: roles {'compare1': 'busy', 'compare2': 'target', 'compare3': 'light'}
ok    L0.p.cpu.idle.r0: target row has a figure (5.587e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.p.cpu.idle.r0: the lanes started within 0.01 s of each other and the neighbours ran until the target ended
ok    L0.p.cpu.idle.r0: roles {'compare1': 'light', 'compare2': 'target', 'compare3': 'light'}
ok    L0.p.cpu.idle.r1: target row has a figure (5.296e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.p.cpu.idle.r1: the lanes started within 0.00 s of each other and the neighbours ran until the target ended
ok    L0.p.cpu.idle.r1: roles {'compare1': 'target', 'compare2': 'light', 'compare3': 'light'}
ok    L0.p.cpu.compute.r1: target row has a figure (5.238e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.p.cpu.compute.r1: the lanes started within 0.01 s of each other and the neighbours ran until the target ended
ok    L0.p.cpu.compute.r1: roles {'compare1': 'busy', 'compare2': 'light', 'compare3': 'target'}
ok    L0.a.cpu.mid0: target row has a figure (5.213e+07 ops/s), the gate, throttle 0 and the pinned cores
ok    L0.a.cpu.mid0: the lanes started within 0.00 s of each other and the neighbours ran until the target ended
ok    a second start of the claim writes no new row (resume)
ok    a claim started on another lane than its order says is refused (exit 2)
ok    a claim started with another cell class than its order says is refused (exit 2)
ok    an OUT that is not in the order is refused (exit 2)
ok    stage s4 with compare3 missing: the rendezvous fails and both claims exit 4 (4, 4)
ok    stage s4 queued again with -r2 on every OUT runs to the end (exit 0, rows written)
ok    solo claim: exit 0, one row, figure 5.087e+07
ok    analyze.py reads the runner's rows (smoke leg, no verdict): exit 0

RUNNER SMOKE OK: 28 checks
```

## 12. Lock block (written by `build_prereg.py` from the files; the date of the lock is the day I post it)

| Item | Value |
|---|---|
| Prepared (UTC) | 2026-11-24 12:19 |
| Locked | when I post this file on #164 (the date of the post is the date of the lock) |
| Seed of the orders | 20261124 (the salt of each leg is in its order file and in the table above) |
| Admission assumed by the orders | `lanes_proven` compute 3, bw_heavy 1, io_heavy 1, none 1 (the record `mini-2026-11-19-1b62305a8e21`) |
| humem-ops commit of the probes and the docs | `34cff29febe73628610cd6ad939d37c6c26487a7` |
| sha256 of `orders/order-L0.json` | `1c13134ef342f85fdc605234e5a148a4f20b90782c158a5201a85686f927532a` |
| sha256 of `orders/order-L1.json` | `dff22b33e642d3f6f47e4a9b498469b940cd41564ce523f04b7c3b1352ca2a9f` |
| sha256 of `orders/order-L2.json` | `f72b1e841c182d9588d730666aa6e18e1950ce25ca7dd944e7662555e552074c` |
| sha256 of `orders/order-L3.json` | `24b027faca3626d09371267ca097c6993c5d7622096809116c8dca4595f332fd` |
| sha256 of `orders/order-L4.json` | `0838a88e9553eeda7fbb60ae78d8fdef578b72c320e9295852fbe060bc7a25e6` |
| sha256 of `orders/order-H.json` | `d0626ad24875e9aa2868c8d035f1c74013bf7b900437e1c5bf7658349cc0fd0c` |
| sha256 of `orders/order-L5.json` | `10284598a46cc71f67e177d3bfd6b93a1edce19be85bd05d678fde2247e9cdb9` |
| sha256 of `orders/order-L6.json` | `72040fd99f9ffd0e8b3ad2dddb4d1f33ac8f7115ec69e3ec117eb24930f9620e` |
| Admission path | claims through the Tower's start queue, one per lane and stage; no launcher outside the Worker (section 8) |
| Reading of n | B: 5 runs per target and neighbour level (section 3) |
| sha256 of `QUALIFICATION-PLAN.md` | `e8a23067b7d166df85c94b71d04830f9f937051592072d0639575c09f1d3339a` |

Sha256 of the files that this registration is built from (written by `build_prereg.py`; the inputs `runs_paper.csv`, the copy of the mini's `STATUS.txt` and `size_classes.py` are named and hashed at the top of `select_cells.out.txt`):

```
72aab883f3f0bef57aa6975f8bbf7af3b093206bc9ab97ba2c71b8da4ba2b993  PREREG.md.in
e64a726fd2fd66ed1f3c1ed9a1035a3ad834cd7e7373d090ba07e9f071b37e4b  QUALIFICATION-PLAN.md.in
e3c33dac5c9b059e84378b3081e758ba2834e2e0701bccb18d027fb8dbb2c1f1  plan.py
3121761447db58862853fbf4ed37c6c482f446c1839678937bdf5d2447f32253  analyze.py
66ff5a83aba93bac5710cf26e6a82637db83e14c075bc3a98870b30d3eb7a40b  study/pilot_run.py
542cc53e2c66d8c43e82eba748d69cccee8099caaeebcbdaf4c0c02182fbc03d  study/probes.py
ac837b25695acb145e72ff7362af262aa19aab7edba1894539d36c9c579a1aab  study/run_ab.sh
82ac20cd16dff84f1218f95df24debf91a4223004eb35803b16671afc3f1a4bc  picks.json
df9c28514fcb4ee6e0cec33d1457cfac7cbb648791417d3276fa28684b5c19a2  select_cells.py
3bb04b448ec559c3fd85fa8144464e28093bd6fd15cf90766b517642b4f45b07  select_cells.out.txt
49fc82496a75e0f110a4d367dbd593364d486942ceb4e07481db070d00a0ae98  build_orders.py
f07b3db93f34fbe789a6efbcf302371e124e528ee3b79a2ed071e571cfe5f9a4  cost_legs.py
f4efdf318f2d3244ab453da93c330fcce2d7ea039a5ae8b1f65c5f3ac262dac4  cost_legs.out.txt
057304ab7f6cfd5195be5d6adca694d6fba2f6b14451a3f2d274310c49aa40b3  smoke.py
0a39034a6f1ae439f674814f0282d02c17a580656ec4fbcca567d1aceb672995  smoke.out.txt
b0bcae2aeef9e27e77681e0499730549fd94e15ed33c496bfdfb408f5db55ab5  smoke_runner.py
328e3c33b1a9992633a57fe27c20120135d6c84e4c9149fddd11086a7e22d55a  smoke_runner.out.txt
d2f837c104ccbdfb1f897ed5e65d6ba6bd9982423dc57ecc8c89e7aa1e0012d2  build_recipe.py
a844ec4c4247691430c345fee7263609df25ac9d87437f092dfa772091adb1fb  RUN-RECIPE.md
e56b1e8829a9f1f30e99372b3f5e79501e5c87d7e61e70e15b07f16526ae5d7a  qual_throttle_check.py
aec2384d96b2f758150b100d2e8b55aba9cf332fa2e3e2042c9421a5ce7cd994  build_prereg.py
b11a47f9012c987aecd765036e2d68d2390fddbce08d36968b5def43f1cc3be8  qualify-plan-io.txt
eb61e185c3bcf19f7872e3f0f951708601f744e10de2f9bbc99b371f02dde823  qualify-plan-membw.txt
6509d8b973ff2679f030cfbad585b806ce6f2a9f307b9105ed4b95450d5fc173  mini-profile-from-lanes-md.toml
```

The hours of every leg (`cost_legs.py`; the overheads and the lane-width factors are ASSUMED and printed with it):

```
leg  units claims  low h central h  high h  title
L0       6      4    0.2       0.2     0.3  smoke of the chain on the mini (shortened, never data)
L1      24      9    1.0       1.0     1.3  compute: probe cpu beside idle and compute neighbours
L2      24      9    1.0       1.0     1.3  bandwidth stand-in: probe membw (compare1 only) beside idle and compute neighbours
L3      29      9    1.1       1.1     1.5  probe cpu beside idle, compute and one membw stream (on compare1)
L4      29      9    1.1       1.1     1.5  probe cpu beside idle, compute and one io stream (on compare1)
H        1      3    0.6       0.6     0.6  heat run: compare1 membw, compare2 cpu, compare3 cpu at once for 30 minutes (decides whether
L5      48      9    8.5      10.0    12.3  disk I/O: the two strict cells of picks.json (compare1 only) beside idle and compute neighbo
L6      48      9    8.2       9.7    12.0  cache and latency: the two relaxed cells of picks.json (compare1 only) beside idle and compu
qualify-plan-io.txt: probes io, assumed hours at rungs 3, 5 and 10: 1.6, 2.7, 5.4 (the plan_sha of this offline copy is not the one of the mini: its layout hash differs)
qualify-plan-membw.txt: probes membw, assumed hours at rungs 3, 5 and 10: 1.2, 2.1, 4.2 (the plan_sha of this offline copy is not the one of the mini: its layout hash differs)

ASSUMED: overhead 30 s per compare unit and 15 s per solo unit, 300 s per stage for the claims, f {'low': 1.0, 'central': 1.25, 'high': 1.5}, a thermal wait of 60 s per compare unit in the high case
claimable now (L0, L1, L2, L3, L4, H): 5.0 / 5.0 / 6.5 h (low / central / high)
```

## 13. Open points that still need me

1. Post the registration on #164 and say go. The claims may start only after that.
2. Check on the mini before L0: `status` shows no job and the four lanes in drive mode; I have read the Worker's file (read only) and it says so.
3. The class for cache and latency (`latency` and a probe such as a pointer chase) is a humem-ops change; I have not filed it. Until it exists the cache and latency cells run unclassed on compare1 only.
4. The cell command for L5 and L6, and whether they run before or after the 26.12.1 pass (the engine pin stays 26.11.1).
5. The qualification plan for `io_heavy` (5.4 hours assumed at 10 rounds): my word and a window with the mini idle.
6. The one admission that no run has shown: a `bw_heavy` claim on compare1 beside `compute` claims on compare2 and compare3 (L2, L3, H). Section 8 says what happens if it is refused.
7. The queue rate: 43 claims for the claimable legs at 10 calls an hour is at least five hours of calls.
8. Where the `io` stream of L4 writes: its 64 MiB scratch file goes below the claim's folder in `~/humem-drill/repros/` on the mini's system disk. The qualification plans used the data disk. I leave it unless you want it moved; the file is the same size and the stream is a neighbour, not a target.

## 14. Candidate table and near misses of the cell selection

```
rows: $REPOS/humemai/mmdbbench/experiments/results/runs_paper.csv
status: $BUILD_SCRATCH/pilot-permutation-20261124/STATUS-mini-20261123.txt
size classes: $BUILD_SCRATCH/pilot-permutation-20261124/size_classes.py
compare-lane memory_gb (docs/lanes.md, mini example profile): 12
candidates: 40 arms of small-size cells (26.11.1, headline arms)

cell id                                                    arm              class               wall s  cores io MiB/s  cap  verdict
------------------------------------------------------------------------------------------------------------------------------------
e2_arcadedb_e2_atomicity_e2                                native-embedded  compute                 17   3.67     3.09  12g  S1 wall under 60 s
e2_arcadedb_e2_atomicity_e2                                jvm-embedded     compute                 18   3.69     2.88  12g  S1 wall under 60 s
e2_arcadedb_e2_hybrid_e2                                   native-embedded  compute                 20   3.21     2.74  12g  S1 wall under 60 s
e2_arcadedb_e2_hybrid_e2                                   jvm-embedded     compute                 21   3.14     2.55  12g  S1 wall under 60 s
e2_arcadedb_e2_server_atomicity_e2                         jvm-server       compute                 28   3.05     1.73  12g  S1 wall under 60 s
e2_arcadedb_e2_server_hybrid_e2                            jvm-server       compute                 31   2.87     1.57  12g  S1 wall under 60 s
e2_arcadedb_e2_server_atomicity_e2                         native-server    compute                 49   1.71     0.96  12g  S1 wall under 60 s
e2_arcadedb_e2_server_hybrid_e2                            native-server    compute                 52   1.64     0.92  12g  S1 wall under 60 s
l1tpc_arcadedb_embedded_oltp_tpch1                         jvm-embedded     compute                 61   2.30    13.07  16g  S2 threads (cores over 1.5)
l1tpc_arcadedb_embedded_oltp_tpch1                         native-embedded  compute                141   0.95    11.32  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_server_oltp_tpch1                           jvm-server       compute                180   1.18     2.37  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_server_oltp_tpch1                           native-server    compute                265   0.86     1.58  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_embedded_olap_tpch1                         jvm-embedded     memory bandwidth       528   8.75     1.34  16g  S2 threads (cores over 1.5)
l1tpc_arcadedb_server_olap_tpch1                           jvm-server       memory bandwidth       817   6.77     0.45  16g  S2 threads (cores over 1.5)
l2_arcadedb_graph_embedded_olap_sf1full                    jvm-embedded     memory bandwidth      1170   1.10     0.79  32g  S3 memory (cap over 12 GiB)
l2_arcadedb_graph_server_olap_sf1full                      jvm-server       memory bandwidth      1214   1.13     0.75  32g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_embedded_olap_tpch1                         native-embedded  memory bandwidth      1255   6.67     0.56  16g  S2 threads (cores over 1.5)
l2_arcadedb_graph_embedded_olap_sf1full                    native-embedded  memory bandwidth      1353   1.03     0.70  32g  S3 memory (cap over 12 GiB)
l2_arcadedb_graph_server_olap_sf1full                      native-server    memory bandwidth      1514   1.07     0.61  32g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_server_olap_tpch1                           native-server    memory bandwidth      1646   6.85     0.23  16g  S2 threads (cores over 1.5)
l2_arcadedb_graph_embedded_oltp_sf1_dstrict                jvm-embedded     disk I/O               585   1.06     0.18   8g  ok
l2_arcadedb_graph_server_oltp_sf1_dstrict                  jvm-server       disk I/O               594   1.07     0.18   8g  ok
l2_arcadedb_graph_embedded_oltp_sf1_dstrict                native-embedded  disk I/O               732   0.97     0.15   8g  ok
l2_arcadedb_graph_server_oltp_sf1_dstrict                  native-server    disk I/O               781   0.93     0.14   8g  ok
e2_arcadedb_e2_hybrid_e2_dstrict                           native-embedded  disk I/O                23   2.78     2.39  12g  S1 wall under 60 s
e2_arcadedb_e2_hybrid_e2_dstrict                           jvm-embedded     disk I/O                24   2.94     2.26  12g  S1 wall under 60 s
e2_arcadedb_e2_server_hybrid_e2_dstrict                    jvm-server       disk I/O                33   2.46     1.45  12g  S1 wall under 60 s
e2_arcadedb_e2_server_hybrid_e2_dstrict                    native-server    disk I/O                55   1.55     0.88  12g  S1 wall under 60 s
l1tpc_arcadedb_embedded_oltp_tpch1_dstrict                 jvm-embedded     disk I/O               181   0.82     4.63  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_embedded_oltp_tpch1_dstrict                 native-embedded  disk I/O               260   0.79     3.23  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_server_oltp_tpch1_dstrict                   jvm-server       disk I/O               330   0.70     2.64  16g  S3 memory (cap over 12 GiB)
l1tpc_arcadedb_server_oltp_tpch1_dstrict                   native-server    disk I/O               435   0.57     2.00  16g  S3 memory (cap over 12 GiB)
l2_arcadedb_graph_server_oltp_sf1                          jvm-server       cache and latency      565   1.03     0.04   8g  ok
l2_arcadedb_graph_embedded_oltp_sf1                        jvm-embedded     cache and latency      575   1.09     0.17   8g  ok
l2_arcadedb_graph_embedded_oltp_sf1                        native-embedded  cache and latency      706   1.00     0.14   8g  ok
l2_arcadedb_graph_server_oltp_sf1                          native-server    cache and latency      754   0.95     0.03   8g  ok
l3d_arcadedb_dense_embedded_search_small                   jvm-embedded     cache and latency      162   7.76     2.77  16g  S2 threads (cores over 1.5)
l3d_arcadedb_dense_server_search_small                     jvm-server       cache and latency      230   6.06     2.18   8g  S2 threads (cores over 1.5)
l3d_arcadedb_dense_embedded_search_small                   native-embedded  cache and latency      291   6.98     3.27  16g  S2 threads (cores over 1.5)
l3d_arcadedb_dense_server_search_small                     native-server    cache and latency      547   5.13     0.96   8g  S2 threads (cores over 1.5)

Near misses (failed S3 only; informational, the rule is not relaxed): peak memory of the cell against the compare lane
  l1tpc_arcadedb_embedded_oltp_tpch1                         native-embedded  compute            cap 16g, peak 3235 MiB of 12288 MiB
  l1tpc_arcadedb_embedded_oltp_tpch1_dstrict                 jvm-embedded     disk I/O           cap 16g, peak 3942 MiB of 12288 MiB
  l1tpc_arcadedb_embedded_oltp_tpch1_dstrict                 native-embedded  disk I/O           cap 16g, peak 2643 MiB of 12288 MiB
  l1tpc_arcadedb_server_oltp_tpch1                           jvm-server       compute            cap 16g, peak 4288 MiB of 12288 MiB
  l1tpc_arcadedb_server_oltp_tpch1                           native-server    compute            cap 16g, peak 3729 MiB of 12288 MiB
  l1tpc_arcadedb_server_oltp_tpch1_dstrict                   jvm-server       disk I/O           cap 16g, peak 3994 MiB of 12288 MiB
  l1tpc_arcadedb_server_oltp_tpch1_dstrict                   native-server    disk I/O           cap 16g, peak 3726 MiB of 12288 MiB
  l2_arcadedb_graph_embedded_olap_sf1full                    jvm-embedded     memory bandwidth   cap 32g, peak 13689 MiB of 12288 MiB
  l2_arcadedb_graph_embedded_olap_sf1full                    native-embedded  memory bandwidth   cap 32g, peak 4296 MiB of 12288 MiB
  l2_arcadedb_graph_server_olap_sf1full                      jvm-server       memory bandwidth   cap 32g, peak 11800 MiB of 12288 MiB
  l2_arcadedb_graph_server_olap_sf1full                      native-server    memory bandwidth   cap 32g, peak 5428 MiB of 12288 MiB
```
