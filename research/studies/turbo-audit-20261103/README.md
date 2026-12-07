# Turbo audit of the mini 2026-11 paper pass (qC01..qC22), 2026-11-03

Read-only audit: did the mini run any stage with turbo on, besides the known qC14 (DECISIONS #228) and the 65 s of 2026-11-03 09:44 to 09:45 UTC (inside qC22)? Nothing on the mini was changed; every number below is filled in by `turbo_audit.py` from its own run (`README.template.md` is the prose, this file is generated, the script output follows verbatim after the line below the conclusion).

Files: `turbo_audit.py` (stdlib, `python3 -I turbo_audit.py > output.md` writes this README too), `output.md`, `throttle_clusters.tsv`, `README.template.md`. Inputs are copies under `~/build-scratch/tmp/turbo-audit-20261103/` (not in git).

## Inputs and snapshot

- Result rows: `runs_page_e85469273_2611.jsonl` (386 rows) and `mp_rows_e85469273_2611.jsonl` (17 multipass overlay rows) from the mini's `benchmarks/experiments/results/`, 376 cells after the `(key, rep)` dedupe (`rc = 0` only), 431 `manifest-*.json` files (one per invocation, the start time of each cell), `~/STATUS.txt` (stage START, NOSTART and RELAUNCH lines), the kernel journal lines for `powerclamp`, `temperature/speed normal` and `above threshold` (`journalctl -k`), and `journalctl -t no-turbo`.
- Snapshot: pulled 2026-11-03, laptop clock 2026-11-03T12:14:59Z; mini clock at the end of the pull 2026-11-03T12:18:31Z with `no_turbo=1`.
- The first journal pull used `powerclamp|temperature/speed` and missed the `above threshold` lines (the real throttle onsets); it was re-pulled with the full pattern. The first pull is kept beside it as `journal_kernel_first_pull_powerclamp_and_normal_only.txt`.

## Method

1. Stage and cell mapping. A stage is the window from its last `START` line in STATUS.txt to the next stage's `START`. A cell is one row; `ts_utc` is the START of the cell for every lane except `l3d` (dense), where it is the END, so intervals are: `l3d` = [manifest start + precell gate wait, `ts_utc`] (the multipass overlay row ends later and is its own cell), other lanes = [manifest start + gate wait, next manifest start] (includes teardown, so slightly long). Stage of a cell = stage of its manifest start.
2. Ratios (the qC14 precedent). For every cell with rep k > 1: its metric over the same cell's rep-1 metric. Build group: `build_s`, `ingest_s`, `index_s` (rep-1 value at least 10 s). p50 group: every `*_p50_ms` except cold (rep-1 value at least 0.2 ms). Per cell the median over the metrics of the group; per stage the median over cells, and the share of cells below 0.85.
3. Flag rule (set before looking): stage median below 0.85 on build or p50, at least 3 cells over at least 2 backends. Same rule per 6 h window.
4. Extra views, added because rep 1 is itself a stage that can be off: (a) for pass-1 stages the reverse (later reps over rep 1); (b) `peer` = each cell against the median of its other reps; (c) a step test (section 2b): per backend, medians grouped by when the rep ran relative to the 2026-11-01 05:24 manual turbo reset; (d) host throttle rate from the cumulative `host_throttle_total_ms_start` counters of consecutive rows (`thr ms/s`, per wall second); (e) `cpu_usec_sum`.
5. Evidence lines per flag: powerclamp episodes, throttle clusters (120 s gap), no-turbo resets, stage START/NOSTART/RELAUNCH lines. Cells containing each powerclamp stop, with the exposure window (injection start to the first no-turbo reset, or to the assumed manual reset 2026-11-01T05:24Z for the two episodes before the timer existed).

## Stage table

The full table with all columns is section 1 of the script output below. Rep-2 and rep-3 stages marked by the flag rule: qC13 (FLAG p50; build med 0.98, p50 med 0.81); qC14 (FLAG build p50; build med 0.53, p50 med 0.73); qC21 (FLAG p50; build med 1.75, p50 med 0.82); qC22 (FLAG build; build med 0.47, p50 med 0.98). Pass-1 stages marked by the reverse view: qC03 (HIGH build; build med 1.20, p50 med 0.94); qC05 (HIGH build; build med 1.35, p50 med 0.87); qC06 (LATER-FASTER (rep 1 slow, or later reps fast); build med 0.49, p50 med 0.89); qC07 (HIGH build p50; build med 1.23, p50 med 1.23); qC08 (HIGH build; build med 1.32, p50 med 1.10). The HIGH ones (qC03, qC05, qC07, qC08) are rep-1 stages whose later reps include post-reset stages, which are slower across the board (see the step test); they do not point at turbo in rep 1 on their own, because the rep-2 reps that ran before the reset (qC11, qC13) match rep 1.

## Flags and what they line up with

- qC14 (the known case): build median 0.53, p50 median 0.73. Cells in its own window are listed in section 5 and 6. Its first five engines finished by 10-31T22:31:58 UTC, before the first powerclamp stop (11-01T01:54:00), yet already ran at the same low ratios: so their speed cannot come from either stop. Only the ladybug cell contains the stops (section 4).
- qC22 (turbo guard in place, no stop before 09:44): build median 0.47, p50 median 0.98. It reproduces the qC14 signature with turbo guarded. Dense deep10m builds, rep 2 over rep 1 0.40 to 0.75 and rep 3 over rep 1 0.29 to 0.74 for the five engines other than sqlite_vec, rep 3 over rep 2 0.55 to 0.99 (section 3). Rep 3 is faster than or equal to rep 2 for those engines, the opposite of what a turbo-on rep 2 against a turbo-off rep 3 would give. The rep-1 stage qC06 is the odd one: its median later/rep-1 build ratio is 0.49, it had 75 ms/s median host throttle, and it holds the throttle clusters of 2026-10-29 (section 4).
- qC13: p50 median 0.81, build median 0.98. The p50 flag is mostly the OLAP queries (per-cell table in section 5). No powerclamp stop, no throttle cluster, no NOSTART in or near it, so nothing lines up with it.
- qC21: p50 median 0.82, build median 1.75 (rep 3 slower than rep 1 on build). No cooling evidence in it, so nothing lines up with it.
- Windows: 4 of the 6 h windows met the rule; they are in section 2 and, with their evidence, in section 5; they cover the stages above.
- Stage-start gates: every stage from qC01 to qC22 has a START line, which is only written after the gate saw `no_turbo=1`; the only NOSTART lines are qC15..qC26 on 2026-11-01 04:58 to 05:23 UTC, the known incident.

## The step in the data (not a turbo flag, but it matters more)

Before the 2026-11-01 reset, the rep-2 stages qC09..qC13 reproduce rep 1: build median 1.00 over 89 cells (per-backend medians 0.92 to 1.00 over 19 backends), p50 0.99. After it, every non-dense backend is slower than its rep 1: rep-2 stages qC15 and qC16 build median 1.27 (p50 1.21), rep-3 stages qC17, qC18, qC19, qC21 build median 1.31 over 81 cells (per-backend medians 1.02 to 1.61 over 19 backends), p50 1.06. This is a step in time between 10-31T22:30:57 UTC on 2026-10-31 (the sqlite_vec rep-2 cell of qC14, ratio 1.00 against rep 1) and 2026-11-01 05:26 UTC (qC15 start), the same interval in which turbo came on and was reset. It is not explained by thermal throttle: qC18 and qC19 had 0 and 0 ms/s median host throttle and still ran at build ratios 1.15 and 1.42. The direction is the opposite of "turbo hidden in the later stages": the later stages are the slow ones. The follow-up section below finds what changed.

The one single-thread, CPU-bound dense cell shows the same thing: sqlite_vec build 103.2 s (rep 1), 103.4 s (rep 2, qC14), 152.0 s (rep 3, qC22), multipass overlay 103.0, 102.3, 136.8 s; rep 3 over rep 1 1.47, rep 2 over rep 1 1.00.

## The cells that contain the three powerclamp stops

1. Stop 11-01T01:54:00 (injection from 11-01T01:53:58): qC14 l3d/deep10m/ladybug_dense/search r2 [11-01T00:55:22 .. 11-01T03:01:19]. Exposure upper bound to the manual reset: 4041 s of 7557 s wall (53.5 %).
2. Stop 11-01T02:27:40 (injection from 11-01T02:27:39): same cell. Exposure upper bound 2020 s (26.7 %).
3. Stop 11-03T09:44:49 (injection from 11-03T09:44:20, no-turbo reset 09:45:24): qC22 l3d/deep10m/ladybug_dense/search r3 [11-03T08:40:57 .. 11-03T10:48:02]. Exposure 64 s of 7625 s wall (0.8 %). If turbo had made that cell as much as 1.61 times faster (the largest per-backend step factor above, an upper bound), the saved time is at most 24 s (0.32 % of the wall).

All three stops sit in `l3d/deep10m/ladybug_dense/search` cells (rep 2 for the first two, rep 3 for the third). Ladybug dense deep10m: build 17471 s (rep 1), 6983 s (rep 2), 6092 s (rep 3), rep 3 over rep 2 0.87; query p50 129.5, 93.0, 156.7 ms, rep 3 over rep 2 1.68. Rep 2 has the fastest p50 of the three, in line with a turbo-on query phase, but rep 1 is itself the outlier on build for the multi-threaded engines (section 3), so rep 2 over rep 1 cannot separate turbo from rep-1 slowness; rep 3 over rep 2 is the cleaner pair.

## Cooling mechanism check

Throttle lines in the journal: 59 clusters from 10-29T10:24:39 to 11-03T12:19:49 UTC, in stages qC06 (6), qC14 (30), qC22 (23). Each of the three powerclamp episodes is preceded by a throttle cluster whose first line is 94, 115 and 121 s before the injection started. 54 of the 59 clusters had no powerclamp episode, so a throttle cluster alone does not trigger a stop. All clusters are in the three dense large-tier stages (qC06, qC14, qC22) and none is before 2026-10-29, which matches the three stops all being in the same cell type.

## Follow-up: what changed at the step (checks F1 to F4 in the script output)

STEP = 2026-11-01T05:26:21+00:00 (start of qC15, the first stage of the sequential relaunch). The checks, in the order asked:

| check | result |
|---|---|
| F1 CPU-seconds against wall (non-dense, 109 cell keys with reps on both sides) | cpu_usec_sum post/pre median 1.14 (109 cells), build 1.30 (89), wall interval 1.17 (99), p50 1.08 (89). Per cell, cpu ratio over build ratio median 0.96 over 89 cells; cpu rose in 94% of them and build in 99%. CPU-seconds rise, but less than the build wall: not flat (so not pure waiting) and not equal (so not a pure clock drop) |
| F2 configuration diff, manifests (18 named fields identical, plus every other field walked) | one field disjoint: `runner_env.BENCH_CPU_DMA_LATENCY_US`: 10 in 290 pre manifests, unset in 135 post manifests, first at 11-01T05:26:21 (the qC15 start). cpuset, mem, heap, engine commit and version, wheel, server image, pin, workers, seed all identical |
| F2 configuration diff, rows | one field disjoint: `cpu_dma_latency_us`: 10 in 237 non-dense rows and 26 dense rows before, 0 in 111 and 12 after; `cpu_dma_latency_held` is true on both sides (the hold works, at 0). The row sequence changes value once, at 11-01T05:26:21 |
| F2 STATUS.txt | TEMP GATE lines exist on both sides; no new line type besides the RELAUNCH lines and two ordinary cell-failure lines |
| F2 launchers | `launch.sh` exports `BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}`; the stage scripts do not set it (0 occurrences in qC01.sh and qC22.sh); `mini_seq_relaunch_2611c.sh` and `mini_relaunch_nostart.sh` start `bash "$id.sh"` directly, without `launch.sh`, so the variable is unset and the runner falls back to its tree default of 0 (`bench_common.CPU_DMA_LATENCY_DEFAULT_US`) |
| F3 harness commits | 0 commits touch `benchmarks/experiments` in the 36 h before the step up to 1 h after; 5 since the pass restart (list in F3); none changes the hold default or the timing path after 2026-10-26. The only phase or probe commit is the `l3d` close phase (#556, 2026-10-30, dense lane only, before the step); the one that touches `runner.py` or `bench_common.py` is the 2026-10-26 temperature gate |
| F4 mini, read-only | the running runner (pid in F4) holds `/dev/cpu_dma_latency`; its environment has no `BENCH_CPU_DMA_LATENCY_US`; the current system target reads 0. CPUs 0-11 are the P-core threads (six cores, two threads each, 2500 MHz max with turbo off), 12-19 the E-cores (1800 MHz); cells used cpuset 0-11 before and after (identical) |

Most likely cause: the sequential relaunch of 2026-11-01 05:26Z started the stages without the `BENCH_CPU_DMA_LATENCY_US=10` that `launch.sh` exports, so every stage since ran with the hold at 0 us (idle CPUs stay in POLL). It is the only configuration field that differs (F2), it flips at the first row of the relaunch to the second, it affects every backend at once, and the 2026-10-26 A/B already measured this toggle on one cell: LadybugDB l2 OLTP CPU time 343.0 s at hold 10 us against 492.6 s at hold 0 (x1.44), end temperature 76 / 80 / 89 C for no hold, hold 10, hold 0. DECISIONS recorded that same trap on 2026-10-26 for qC01 ("unset == 0", qC01's first 22 rows set aside); the relaunch brought it back.

Evidence that singles it out, and what does not: the step size in the pass (build median 1.31, cpu 1.14) has the same direction and order of size as the A/B (CPU x1.44 on one cell; here CPU 1.14 and build 1.30 over 109 cell keys); thermal throttle does not explain it (qC18, qC19 have 0 and 0 ms/s); thermal clusters and the dense stages do not matter for the non-dense step; the CPU-bound single-thread dense cell sqlite_vec shows the same step (build 103.2, 103.4, 152.0 s over reps 1 to 3, where rep 3 is the only one under hold 0). What stays unexplained: dense large-tier rep 3 (qC22) is faster than rep 2 for the other five engines although it ran under hold 0, so the dense rep-1/rep-2 differences have a cause this audit did not find (qC06 throttle clusters and IO are candidates).

This is an association with one differing switch plus an earlier measurement of that switch, not a measurement of this step with the switch toggled; the toggle test below is what confirms it.

What would confirm it, cheaply and without a new campaign: relaunch the next stage with `BENCH_CPU_DMA_LATENCY_US=10` exported (through `launch.sh` or in the seq relaunch script). qC23 is rep 3 of the qC15 cells: with the hold back at 10 us its build and cpu ratios against rep 1 should return to about 1.0 (qC15 itself, rep 2 under hold 0, is the contrast at 1.23); with the hold still 0 they stay at the post-step level. A stand-alone variant is the 2026-10-26 A/B repeated on one non-dense cell for three runs each at 10 and 0, which also separates the two mechanisms: record `scaling_cur_freq` or `turbostat` Bzy_MHz and IPC (a poll-state sibling takes core resources at an unchanged clock, a lower clock shows in Bzy_MHz).

## Conclusion and limits

- This data does not show a hidden turbo-on period in any rep-2 or rep-3 stage other than qC14. The three other low flags (qC13 p50, qC21 p50, qC22 build) each have a non-turbo explanation in the table: OLAP queries, a slow reference, or the same dense-tier signature in a guarded stage.
- It does not independently show that qC14 was turbo-on either. The qC14 signature (low ratios against rep 1) is reproduced by qC22 with turbo guarded, and it is already present in qC14 cells that finished before the first stop. What the data does show is that the dense large-tier rep 1 (qC06) is a poor reference. The only cell that can carry a turbo effect from the known mechanism is the ladybug cell, and there the evidence is a faster p50 in rep 2, not a faster build.
- The 2026-11-03 09:44 to 09:45 window cannot have moved qC22 ladybug by more than the bound above; no other cell overlaps it.
- Not covered: cells that failed (27 rows have `rc != 0` and carry no timing, so a failed rep 1 or rep 2 leaves no ratio), cells with only one successful rep (0 of 376), and cells with only two reps so far (11 of 129 cell keys, for example the qC07/qC08 cells whose rep 2 is qC15/qC16, which ran after the reset); 365 cells have a usable peer ratio and 239 a usable ratio against rep 1 above the floors (section 7 has the per-stage counts); any state that was constant through rep 1 (a ratio against rep 1 is blind to it); a flip shorter than a cell's resolution (the medians average a minute-long flip away; the exposure table is the only handle); reps 4 and 5 (not run yet); the exact no_turbo value over time (STATUS.txt has no sampled `nt=` line, only the stage-start gate, the 60 s timer log from 2026-11-01, and my one read at the end).
- The step test is the larger finding. Pass-2 and pass-3 builds are not interchangeable (about 1.31 times on builds for the non-dense engines after 2026-11-01). The follow-up section names the one configuration change that lines up with it to the second: the idle-state hold target went from 10 us to 0 us at the relaunch.
- Observed during the audit, not done by it: `journalctl -u thermald` shows the service started 2026-11-03T12:20:39Z (after the first pull, during the audit). The audit did not touch the mini beyond read-only reads.


---

# Script output (verbatim, `output.md`)


Inputs snapshot (laptop clock, UTC): 2026-11-03T12:14:59Z. Mini clock at the end of the pull and its no_turbo: 2026-11-03T12:18:31Z, no_turbo=1.
Rows: 386 runs-page rows, 17 multipass overlay rows; 376 cells after the (key, rep) dedupe (rc=0 only); 431 manifests; rows span 10-26T04:53:13 to 11-03T10:48:02 UTC. Stages parsed from STATUS.txt: 22 (qC01..qC22).
Thresholds: flag = median ratio < 0.85 (build or p50, at least 3 cells over at least 2 backends); watch = median < 0.92 or at least half the cells < 0.85. Floors: build/ingest/index rep-1 >= 10 s, p50 rep-1 >= 0.2 ms.

## 1. Stages: rep-k / rep-1 ratios (stages of rep pass 2 and 3) and rep-1 reference check (pass 1)

For a cell with rep k > 1 the ratio is its metric over the same cell's rep-1 metric; per cell the median over its metrics (build group: build_s, ingest_s, index_s; p50 group: every `*_p50_ms` except cold). `lowB`/`lowP` = share of cells with a ratio below 0.85. For pass-1 stages (they are rep 1, so no ratio exists) the table shows the reverse: median of (later reps / rep 1) over the stage's cells; `highB`/`highP` = share above 1/0.85. `peer` columns: each cell against the median of its other reps (all passes).

| stage | pass | start (UTC) | what | cells | rows | build med (n) | lowB | p50 med (n) | lowP | peer build | peer p50 | thr ms/s | flag |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qC01 | 1 | 10-26T04:47:32 | graph INTERACTIVE at both sizes, b | 20 | 20 | 1.12 (12) | 0%^ | 1.04 (20) | 15%^ | 0.89 | 0.96 | 74 | (ref, later/rep1) |
| qC02 | 1 | 10-27T03:58:05 | cross-model at both sizes, both du | 44 | 48 | 1.07 (36) | 25%^ | 1.04 (32) | 12%^ | 0.93 | 0.96 | 0 | (ref, later/rep1) |
| qC03 | 1 | 10-27T12:57:35 | documents, both tables, at both si | 18 | 18 | 1.20 (18) | 67%^ | 0.94 (15) | 0%^ | 0.83 | 1.06 | 0 | HIGH build |
| qC04 | 1 | 10-27T17:02:38 | dense vector at both sizes, with t | 6 | 6 | 1.01 (6) | 17%^ | 1.00 (6) | 0%^ | 0.99 | 0.99 | 71 | (ref, later/rep1) |
| qC05 | 1 | 10-27T20:52:36 | documents, both tables, at both si | 17 | 17 | 1.35 (17) | 65%^ | 0.87 (15) | 0%^ | 0.74 | 1.13 | 109 | HIGH build |
| qC06 | 1 | 10-28T20:02:43 | dense vector at both sizes, with t | 12 | 12 | 0.49 (12) | 8%^ | 0.89 (6) | 0%^ | 2.06 | 1.13 | 75 | LATER-FASTER (rep 1 slow, or later reps fast) |
| qC07 | 1 | 10-29T20:23:00 | graph ANALYTICS on the full SF1 ne | 4 | 4 | 1.23 (4) | 75%^ | 1.23 (4) | 50%^ | 0.82 | 0.82 | 133 | HIGH build p50 |
| qC08 | 1 | 10-30T03:52:58 | documents, both tables, at both si | 4 | 4 | 1.32 (4) | 100%^ | 1.10 (4) | 50%^ | 0.76 | 0.92 | 32 | HIGH build |
| qC09 | 2 | 10-30T09:18:02 | graph INTERACTIVE at both sizes, b | 20 | 20 | 1.00 (12) | 0% | 0.99 (20) | 5% | 0.90 | 0.92 | 16 |  |
| qC10 | 2 | 10-31T00:13:09 | cross-model at both sizes, both du | 44 | 48 | 1.00 (36) | 3% | 1.00 (32) | 9% | 0.93 | 0.94 | 0 |  |
| qC11 | 2 | 10-31T03:33:03 | documents, both tables, at both si | 18 | 18 | 1.00 (18) | 0% | 0.96 (15) | 27% | 0.84 | 0.93 | 0 |  |
| qC12 | 2 | 10-31T06:28:05 | dense vector at both sizes, with t | 6 | 6 | 0.99 (6) | 0% | 0.99 (6) | 17% | 0.97 | 0.96 | 8 |  |
| qC13 | 2 | 10-31T08:18:02 | documents, both tables, at both si | 17 | 17 | 0.98 (17) | 18% | 0.81 (15) | 53% | 0.70 | 0.88 | 29 | FLAG p50 |
| qC14 | 2 | 10-31T16:33:06 | dense vector at both sizes, with t | 12 | 12 | 0.53 (12) | 83% | 0.73 (6) | 67% | 0.74 | 0.77 | 245 | FLAG build p50 |
| qC15 | 2 | 11-01T05:26:21 | graph ANALYTICS on the full SF1 ne | 4 | 4 | 1.23 (4) | 0% | 1.23 (4) | 0% | 1.23 | 1.23 | 314 |  |
| qC16 | 2 | 11-01T07:47:54 | documents, both tables, at both si | 4 | 4 | 1.32 (4) | 0% | 1.10 (4) | 0% | 1.32 | 1.10 | 102 |  |
| qC17 | 3 | 11-01T09:22:23 | graph INTERACTIVE at both sizes, b | 18 | 18 | 1.24 (10) | 0% | 1.12 (18) | 0% | 1.24 | 1.13 | 228 |  |
| qC18 | 3 | 11-02T02:19:46 | cross-model at both sizes, both du | 44 | 48 | 1.15 (36) | 0% | 1.08 (32) | 0% | 1.15 | 1.11 | 0 |  |
| qC19 | 3 | 11-02T06:16:29 | documents, both tables, at both si | 18 | 18 | 1.42 (18) | 0% | 0.97 (15) | 0% | 1.41 | 1.03 | 0 |  |
| qC20 | 3 | 11-02T10:33:28 | dense vector at both sizes, with t | 6 | 6 | 1.03 (6) | 0% | 1.08 (6) | 0% | 1.05 | 1.09 | 55 |  |
| qC21 | 3 | 11-02T12:42:32 | documents, both tables, at both si | 17 | 17 | 1.75 (17) | 0% | 0.82 (15) | 60% | 1.78 | 0.89 | 199 | FLAG p50 |
| qC22 | 3 | 11-02T23:51:26 | dense vector at both sizes, with t | 11 | 11 | 0.47 (11) | 73% | 0.98 (6) | 33% | 0.61 | 1.07 | 252 | FLAG build |

`^` = share above 1/0.85 (pass-1 reverse view). A pass-1 row cannot show turbo directly; a high reverse ratio means rep 1 ran slower than its later reps (or the later reps ran faster).

## 2. Time windows (6 h bins by cell end time, cells with rep > 1, ratio vs rep 1)

| window start (UTC) | stages in window | cells | build med (n) | lowB | p50 med (n) | lowP | flag |
|---|---|---|---|---|---|---|---|
| 10-30T06:00:00 | qC09 | 4 | 1.00 (4) | 0% | 0.99 (4) | 0% |  |
| 10-30T12:00:00 | qC09 | 8 | 1.00 (2) | 0% | 1.00 (8) | 0% |  |
| 10-30T18:00:00 | qC09 | 6 | 1.00 (6) | 0% | 0.96 (6) | 0% |  |
| 10-31T00:00:00 | qC09,qC10,qC11 | 63 | 1.00 (53) | 2% | 0.99 (48) | 17% |  |
| 10-31T06:00:00 | qC11,qC12,qC13 | 12 | 0.97 (12) | 25% | 0.89 (11) | 36% | watch |
| 10-31T12:00:00 | qC13,qC14 | 14 | 0.98 (14) | 14% | 0.86 (12) | 50% | watch |
| 10-31T18:00:00 | qC14 | 8 | 0.53 (8) | 75% | 0.76 (4) | 50% | FLAG build p50 |
| 11-01T00:00:00 | qC14 | 2 | 0.38 (2) | 100% | 0.70 (1) | 100% |  |
| 11-01T06:00:00 | qC15,qC16,qC17 | 12 | 1.24 (12) | 0% | 1.13 (12) | 0% |  |
| 11-01T12:00:00 | qC17 | 5 | - (0) | - | 1.14 (5) | 0% |  |
| 11-01T18:00:00 | qC17 | 4 | 1.24 (3) | 0% | 1.16 (4) | 0% |  |
| 11-02T00:00:00 | qC17,qC18 | 47 | 1.15 (37) | 0% | 1.08 (36) | 0% |  |
| 11-02T06:00:00 | qC18,qC19,qC20 | 25 | 1.36 (25) | 0% | 1.01 (21) | 0% |  |
| 11-02T12:00:00 | qC20,qC21 | 6 | 1.35 (6) | 0% | 0.82 (5) | 60% | FLAG p50 |
| 11-02T18:00:00 | qC21 | 12 | 1.85 (12) | 0% | 0.83 (11) | 55% | FLAG p50 |
| 11-03T00:00:00 | qC22 | 10 | 0.50 (10) | 70% | 0.95 (5) | 40% | FLAG build |
| 11-03T06:00:00 | qC22 | 1 | 0.35 (1) | 100% | 1.14 (1) | 0% |  |

## 2b. Step test: median build ratio vs rep 1 per backend, grouped by when the rep ran relative to the 2026-11-01 05:24 manual turbo reset

Groups: A = rep-2 stages before the reset (qC09..qC13), B = rep-2 stages after it (qC15, qC16), C = rep-3 non-dense stages (qC17, qC18, qC19, qC21), D = dense large tier rep 2 (qC14, rep 2, excluded) and E = dense large tier rep 3 (qC22). Cell value = median of the per-cell build ratios (n cells). A hardware-level switch would move every backend the same way.

| backend | A build | B build | C build | D build | E build | A p50 | B p50 | C p50 | D p50 | E p50 |
|---|---|---|---|---|---|---|---|---|---|---|
| arangodb_dense | 0.95 (1) | - | - | 0.75 (1) | 0.74 (1) | 0.87 (1) | - | - | 0.77 (1) | 0.95 (1) |
| arangodb_e2 | 1.00 (6) | - | 1.23 (6) | - | - | 0.99 (4) | - | 1.17 (4) | - | - |
| arangodb_graph | 1.00 (2) | 1.26 (1) | 1.28 (2) | - | - | 0.99 (4) | 1.30 (1) | 1.13 (4) | - | - |
| arangodb_tpc | 0.92 (6) | - | 1.32 (6) | - | - | 0.75 (6) | - | 0.90 (6) | - | - |
| composed_embedded_sqlite_lance_ladybug | 0.99 (3) | - | 1.04 (3) | - | - | 1.00 (4) | - | 1.06 (4) | - | - |
| composed_qdrant_neo4j | 0.99 (3) | - | 1.15 (3) | - | - | 0.99 (4) | - | 1.07 (4) | - | - |
| duckdb | 1.00 (6) | - | 1.31 (6) | - | - | 0.98 (6) | - | 0.92 (6) | - | - |
| duckdb_e2 | 1.00 (3) | - | 1.02 (3) | - | - | 1.00 (4) | - | 1.10 (4) | - | - |
| duckdb_vss_dense | 1.00 (1) | - | - | 0.48 (1) | 0.33 (1) | 1.01 (1) | - | - | 0.62 (1) | 0.66 (1) |
| duckpgq_graph | - | 1.11 (1) | - | - | - | - | 1.16 (1) | - | - | - |
| ladybug_dense | 1.38 (1) | - | - | 0.40 (1) | 0.35 (1) | 0.82 (1) | - | - | 0.70 (1) | 1.14 (1) |
| ladybug_e2 | 1.00 (6) | - | 1.14 (6) | - | - | 0.93 (4) | - | 1.09 (4) | - | - |
| ladybug_graph | - | 1.19 (1) | - | - | - | 0.95 (4) | 1.05 (1) | 1.07 (4) | - | - |
| mongodb | 1.00 (5) | - | 1.36 (5) | - | - | 0.97 (5) | - | 1.09 (5) | - | - |
| mongodb_dense | 1.00 (1) | - | - | 0.49 (1) | 0.32 (1) | 0.99 (1) | - | - | 0.57 (1) | 0.45 (1) |
| mongodb_e2 | 1.00 (6) | - | 1.04 (6) | - | - | 0.93 (4) | - | 0.95 (4) | - | - |
| mongodb_graph | 1.00 (2) | 3.39 (1) | 1.29 (2) | - | - | 1.00 (4) | 1.39 (1) | 1.48 (4) | - | - |
| pg_age_e2 | 1.00 (3) | - | 1.14 (3) | - | - | 1.00 (4) | - | 1.15 (4) | - | - |
| pgvector_dense | 0.91 (1) | - | - | 0.54 (1) | 0.29 (1) | 0.99 (1) | - | - | 0.92 (1) | 1.02 (1) |
| postgres | 0.98 (6) | - | 1.61 (6) | - | - | 0.89 (4) | - | 0.84 (4) | - | - |
| postgres_tuned | 1.00 (6) | - | 1.44 (6) | - | - | 0.84 (5) | - | 0.83 (5) | - | - |
| sqlite | 1.00 (6) | - | 1.44 (6) | - | - | 0.94 (4) | - | 0.97 (4) | - | - |
| sqlite_vec_dense | 0.98 (1) | - | - | 1.00 (1) | 1.47 (1) | 1.04 (1) | - | - | 0.90 (1) | 1.05 (1) |
| surrealdb_e2 | 0.99 (3) | - | 1.18 (3) | - | - | 0.94 (2) | - | 1.09 (2) | - | - |
| surrealdb_e2_server | 0.95 (3) | - | 1.16 (3) | - | - | 0.98 (2) | - | 2.26 (2) | - | - |
| surrealdb_graph | 1.00 (4) | - | 1.24 (2) | - | - | 0.98 (4) | - | 1.09 (2) | - | - |
| surrealdb_graph_server | 1.00 (4) | - | 1.21 (4) | - | - | 0.98 (4) | - | 1.11 (4) | - | - |
| surrealdb_tpc | - | 1.32 (2) | - | - | - | - | 1.08 (2) | - | - | - |
| surrealdb_tpc_server | - | 1.47 (2) | - | - | - | - | 1.89 (2) | - | - | - |

- group A: build median 1.00 over 89 cells, p50 median 0.99 over 88 cells
- group B: build median 1.27 over 8 cells, p50 median 1.21 over 8 cells
- group C: build median 1.31 over 81 cells, p50 median 1.06 over 80 cells
- group D: build median 0.51 over 6 cells, p50 median 0.73 over 6 cells
- group E: build median 0.34 over 6 cells, p50 median 0.98 over 6 cells

## 3. Dense deep10m cells: the same cell across the three rep passes

This is the qC14 evidence set (rep 2 = qC14, excluded) next to rep 3 (qC22, turbo guard in place). Values: build_s (runs row), build_s (multipass overlay row `mp`), query p50 ms (runs row), `cpu ks` = cpu_usec_sum of the cell in thousand CPU-seconds, and `thr ms/s` = host thermal-throttle milliseconds per wall second during the cell (from the cumulative `host_throttle_total_ms_start` counters of consecutive rows).

| backend | build r1 | r2 | r3 | r2/r1 | r3/r1 | r3/r2 | mp build r1 | r2 | r3 | mp r2/r1 | mp r3/r1 | mp r3/r2 | p50 r1 | r2 | r3 | p50 r2/r1 | r3/r1 | r3/r2 | thr ms/s r1 | r2 | r3 | cpu ks r1 | r2 | r3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arangodb_dense | 3325 | 2481 | 2449 | 0.75 | 0.74 | 0.99 | 3973 | 3013 | 3896 | 0.76 | 0.98 | 1.29 | 12.8 | 9.8 | 12.1 | 0.77 | 0.95 | 1.23 | 254 | 156 | 233 | 26.9 | 17.0 | 10.5 |
| duckdb_vss_dense | 2995 | 1451 | 994.2 | 0.48 | 0.33 | 0.69 | 3026 | 1555 | 1630 | 0.51 | 0.54 | 1.05 | 5.4 | 3.6 | 3.8 | 0.67 | 0.70 | 1.06 | 75 | 291 | 276 | 35.6 | 17.0 | 11.3 |
| ladybug_dense | 17471 | 6983 | 6092 | 0.40 | 0.35 | 0.87 | 17198 | 6157 | - | 0.36 | - | - | 129.5 | 93.0 | 156.7 | 0.72 | 1.21 | 1.68 | - | 310 | - | 206.2 | 80.3 | 69.8 |
| mongodb_dense | 3311 | 1623 | 1049 | 0.49 | 0.32 | 0.65 | 3507 | 1893 | 1652 | 0.54 | 0.47 | 0.87 | 36.8 | 32.5 | 13.9 | 0.88 | 0.38 | 0.43 | 62 | 426 | 250 | 39.4 | 18.2 | 10.3 |
| pgvector_dense | 3690 | 1986 | 1084 | 0.54 | 0.29 | 0.55 | 3888 | 1871 | 1759 | 0.48 | 0.45 | 0.94 | 5.4 | 3.5 | 3.6 | 0.64 | 0.66 | 1.04 | 124 | 199 | 288 | 43.3 | 23.1 | 12.1 |
| sqlite_vec_dense | 103.2 | 103.4 | 152.0 | 1.00 | 1.47 | 1.47 | 103.0 | 102.3 | 136.8 | 0.99 | 1.33 | 1.34 | 1767 | 1584 | 1862 | 0.90 | 1.05 | 1.18 | 70 | 42 | 252 | 2.0 | 1.7 | 2.3 |

## 4. Cooling episodes and turbo-related journal lines

intel_powerclamp episodes (kernel journal, UTC):

| start | stop | seconds | stage at start | cells whose interval [start, end] contains the stop |
|---|---|---|---|---|
| 11-01T01:53:58 | 11-01T01:54:00 | 2 | qC14 | qC14 l3d/deep10m/ladybug_dense/search r2 [11-01T00:55:22 .. 11-01T03:01:19]; qC14 l3d/deep10m/ladybug_dense (mp)/search r2 [11-01T00:55:22 .. 11-01T03:04:42] |
| 11-01T02:27:39 | 11-01T02:27:40 | 1 | qC14 | qC14 l3d/deep10m/ladybug_dense/search r2 [11-01T00:55:22 .. 11-01T03:01:19]; qC14 l3d/deep10m/ladybug_dense (mp)/search r2 [11-01T00:55:22 .. 11-01T03:04:42] |
| 11-03T09:44:20 | 11-03T09:44:49 | 29 | qC22 | qC22 l3d/deep10m/ladybug_dense/search r3 [11-03T08:40:57 .. 11-03T10:48:02] |

Exposure windows: from the episode's `Start idle injection` to the first no-turbo reset within 10 min after it; the two 11-01 episodes predate the timer, so their window ends at the user's manual reset (assumed 2026-11-01T05:24:00Z, DECISIONS #228: found on 04:58Z, reset by 05:24Z). Upper bound on how long turbo could have been on after that episode:

| episode | window end | window s | cell | stage | cell wall s | overlap s | overlap share of cell wall | build vs rep 1 | p50 vs rep 1 |
|---|---|---|---|---|---|---|---|---|---|
| 11-01T01:53:58..11-01T01:54:00 | 11-01T05:24:00 | 12602 | l3d/deep10m/ladybug_dense/search r2 | qC14 | 7557 | 4041 | 53.5% | 0.40 | 0.70 |
| 11-01T01:53:58..11-01T01:54:00 | 11-01T05:24:00 | 12602 | l3d/deep10m/ladybug_dense (mp)/search r2 | qC14 | 7760 | 4244 | 54.7% | 0.36 | - |
| 11-01T02:27:39..11-01T02:27:40 | 11-01T05:24:00 | 10581 | l3d/deep10m/ladybug_dense/search r2 | qC14 | 7557 | 2020 | 26.7% | 0.40 | 0.70 |
| 11-01T02:27:39..11-01T02:27:40 | 11-01T05:24:00 | 10581 | l3d/deep10m/ladybug_dense (mp)/search r2 | qC14 | 7760 | 2223 | 28.6% | 0.36 | - |
| 11-03T09:44:20..11-03T09:44:49 | 11-03T09:45:24 | 64 | l3d/deep10m/ladybug_dense/search r3 | qC22 | 7625 | 64 | 0.8% | 0.35 | 1.14 |

no-turbo.timer journal lines (`-t no-turbo`):

- 11-03T09:45:24: re-set no_turbo=1 (was 1)

Kernel thermal-throttle lines (`... temperature is above threshold, cpu clock is throttled` and `... temperature/speed normal`), clustered with a 120 s gap: 3744 lines, 59 clusters; the journal holds such lines on these UTC dates: 2026-10-29, 2026-10-31, 2026-11-01, 2026-11-03. Full cluster list: `throttle_clusters.tsv`.

| stage | clusters | lines | above-threshold lines | seconds in clusters | first | last |
|---|---|---|---|---|---|---|
| qC01 | 0 | 0 | 0 | 0 | - | - |
| qC02 | 0 | 0 | 0 | 0 | - | - |
| qC03 | 0 | 0 | 0 | 0 | - | - |
| qC04 | 0 | 0 | 0 | 0 | - | - |
| qC05 | 0 | 0 | 0 | 0 | - | - |
| qC06 | 6 | 1028 | 514 | 5086 | 10-29T10:24:39 | 10-29T12:03:45 |
| qC07 | 0 | 0 | 0 | 0 | - | - |
| qC08 | 0 | 0 | 0 | 0 | - | - |
| qC09 | 0 | 0 | 0 | 0 | - | - |
| qC10 | 0 | 0 | 0 | 0 | - | - |
| qC11 | 0 | 0 | 0 | 0 | - | - |
| qC12 | 0 | 0 | 0 | 0 | - | - |
| qC13 | 0 | 0 | 0 | 0 | - | - |
| qC14 | 30 | 1804 | 902 | 4707 | 10-31T17:10:53 | 11-01T04:25:52 |
| qC15 | 0 | 0 | 0 | 0 | - | - |
| qC16 | 0 | 0 | 0 | 0 | - | - |
| qC17 | 0 | 0 | 0 | 0 | - | - |
| qC18 | 0 | 0 | 0 | 0 | - | - |
| qC19 | 0 | 0 | 0 | 0 | - | - |
| qC20 | 0 | 0 | 0 | 0 | - | - |
| qC21 | 0 | 0 | 0 | 0 | - | - |
| qC22 | 23 | 912 | 456 | 3168 | 11-03T02:28:48 | 11-03T12:19:49 |

The 10 longest clusters:

| start | end | seconds | lines | above-threshold lines | stage |
|---|---|---|---|---|---|
| 10-29T10:46:46 | 10-29T11:39:08 | 3142 | 664 | 332 | qC06 |
| 10-29T11:46:57 | 10-29T12:03:45 | 1008 | 228 | 114 | qC06 |
| 11-03T09:05:37 | 11-03T09:19:01 | 804 | 84 | 42 | qC22 |
| 11-01T01:52:24 | 11-01T02:04:15 | 711 | 192 | 96 | qC14 |
| 10-29T10:24:39 | 10-29T10:33:07 | 508 | 74 | 37 | qC06 |
| 11-03T02:39:21 | 11-03T02:45:23 | 362 | 38 | 18 | qC22 |
| 11-01T02:29:47 | 11-01T02:35:48 | 361 | 134 | 67 | qC14 |
| 11-01T04:16:14 | 11-01T04:21:50 | 336 | 128 | 64 | qC14 |
| 11-01T03:13:49 | 11-01T03:19:05 | 316 | 78 | 39 | qC14 |
| 10-29T10:35:24 | 10-29T10:39:33 | 249 | 28 | 14 | qC06 |

Throttle cluster in front of each powerclamp episode (cluster containing the episode start, else the latest one ending before it):

- episode 11-01T01:53:58: cluster 11-01T01:52:24..11-01T02:04:15 (192 lines, 96 above-threshold); lead-in from first line to episode start 94 s
- episode 11-01T02:27:39: cluster 11-01T02:25:44..11-01T02:27:46 (70 lines, 35 above-threshold); lead-in from first line to episode start 115 s
- episode 11-03T09:44:20: cluster 11-03T09:42:19..11-03T09:44:46 (62 lines, 31 above-threshold); lead-in from first line to episode start 121 s

Stage-start turbo gate lines (STATUS.txt; a `START` line is only written after the gate saw no_turbo=1):

- 10-25T03:58:29 qC01 START (turbo gate passed)
- 10-26T03:01:36 qC01 START (turbo gate passed)
- 10-26T04:47:32 qC01 START (turbo gate passed)
- 10-27T03:58:05 qC02 START (turbo gate passed)
- 10-27T12:57:35 qC03 START (turbo gate passed)
- 10-27T17:02:38 qC04 START (turbo gate passed)
- 10-27T20:52:36 qC05 START (turbo gate passed)
- 10-28T20:02:43 qC06 START (turbo gate passed)
- 10-29T20:23:00 qC07 START (turbo gate passed)
- 10-30T03:52:58 qC08 START (turbo gate passed)
- 10-30T09:18:02 qC09 START (turbo gate passed)
- 10-31T00:13:09 qC10 START (turbo gate passed)
- 10-31T03:33:03 qC11 START (turbo gate passed)
- 10-31T06:28:05 qC12 START (turbo gate passed)
- 10-31T08:18:02 qC13 START (turbo gate passed)
- 10-31T16:33:06 qC14 START (turbo gate passed)
- 11-01T04:58:04 qC15 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:03:03 qC16 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:08:01 qC17 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:08:02 qC18 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:08:04 qC19 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:13:02 qC20 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:13:03 qC21 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:13:04 qC22 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:18:02 qC23 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:18:03 qC24 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:23:02 qC25 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:23:03 qC26 NOSTART: turbo is on (no_turbo=0)
- 11-01T05:26:12 qC15 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-01T05:26:21 qC15 START (turbo gate passed)
- 11-01T07:47:48 qC16 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-01T07:47:54 qC16 START (turbo gate passed)
- 11-01T09:22:14 qC17 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-01T09:22:23 qC17 START (turbo gate passed)
- 11-02T02:19:31 qC18 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-02T02:19:46 qC18 START (turbo gate passed)
- 11-02T06:16:20 qC19 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-02T06:16:29 qC19 START (turbo gate passed)
- 11-02T10:33:19 qC20 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-02T10:33:28 qC20 START (turbo gate passed)
- 11-02T12:42:25 qC21 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-02T12:42:32 qC21 START (turbo gate passed)
- 11-02T23:51:15 qC22 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102)
- 11-02T23:51:26 qC22 START (turbo gate passed)

## 5. Flags and the evidence that overlaps them

### stage qC03: HIGH build; build med 1.20, p50 med 0.94

Interval 10-27T13:06:57 .. 10-27T18:28:30 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 10-27T12:57:35 qC03 START (turbo gate passed)
### cells of qC03

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|


### stage qC05: HIGH build; build med 1.35, p50 med 0.87

Interval 10-28T07:38:21 .. 10-28T20:06:44 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: none
### cells of qC05

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|


### stage qC06: LATER-FASTER (rep 1 slow, or later reps fast); build med 0.49, p50 med 0.89

Interval 10-28T20:10:45 .. 10-29T15:16:15 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 6 clusters, 1028 lines; first 10-29T10:24:39, last 10-29T12:03:45 (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 10-28T20:02:43 qC06 START (turbo gate passed)
### cells of qC06

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|


### stage qC07: HIGH build p50; build med 1.23, p50 med 1.23

Interval 10-29T23:40:54 .. 10-30T03:57:59 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: none
### cells of qC07

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|


### stage qC08: HIGH build; build med 1.32, p50 med 1.10

Interval 10-30T04:03:00 .. 10-30T09:25:54 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 10-30T03:52:58 qC08 START (turbo gate passed)
### cells of qC08

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|


### stage qC13: FLAG p50; build med 0.98, p50 med 0.81

Interval 10-31T08:18:23 .. 10-31T16:33:06 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 10-31T08:18:02 qC13 START (turbo gate passed)
### cells of qC13

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|
| l1tpc/tpch10/arangodb_tpc/oltp r2 | 10-31T08:18:23 | 10-31T08:44:14 | 0.82 | 0.79 | 0.70 | 0.88 |
| l1tpc/tpch10/arangodb_tpc/oltp r2 | 10-31T08:44:54 | 10-31T09:16:06 | 0.83 | 0.63 | 0.75 | 0.60 |
| l1tpc/tpch10/arangodb_tpc/olap r2 | 10-31T09:20:57 | 10-31T10:54:00 | 0.81 | 0.64 | 0.73 | 0.64 |
| l1tpc/tpch10/postgres/oltp r2 | 10-31T10:55:00 | 10-31T11:05:02 | 0.96 | - | 0.70 | 1.14 |
| l1tpc/tpch10/postgres/oltp r2 | 10-31T11:06:33 | 10-31T11:18:34 | 0.98 | 1.00 | 0.63 | 1.10 |
| l1tpc/tpch10/postgres/olap r2 | 10-31T11:21:55 | 10-31T12:16:19 | 0.98 | 0.47 | 0.60 | 0.60 |
| l1tpc/tpch10/postgres_tuned/oltp r2 | 10-31T12:18:09 | 10-31T12:32:27 | 0.97 | 0.72 | 0.63 | 0.83 |
| l1tpc/tpch10/postgres_tuned/oltp r2 | 10-31T12:39:08 | 10-31T12:43:39 | 0.96 | 0.93 | 0.68 | 1.02 |
| l1tpc/tpch10/postgres_tuned/olap r2 | 10-31T12:44:50 | 10-31T13:32:32 | 1.11 | 0.44 | 0.93 | 0.61 |
| l1tpc/tpch10/mongodb/oltp r2 | 10-31T13:34:12 | 10-31T13:53:21 | 0.95 | 0.91 | 0.66 | 0.87 |
| l1tpc/tpch10/mongodb/oltp r2 | 10-31T13:53:51 | 10-31T14:17:34 | 0.94 | 0.97 | 0.85 | 1.11 |
| l1tpc/tpch10/duckdb/oltp r2 | 10-31T14:20:54 | 10-31T14:24:04 | 1.00 | 0.95 | 0.68 | 0.93 |
| l1tpc/tpch10/duckdb/oltp r2 | 10-31T14:24:14 | 10-31T14:32:48 | 1.00 | 1.00 | 0.87 | 1.06 |
| l1tpc/tpch10/duckdb/olap r2 | 10-31T14:35:09 | 10-31T14:45:45 | 1.00 | 0.64 | 0.87 | 0.80 |
| l1tpc/tpch10/sqlite/oltp r2 | 10-31T14:51:16 | 10-31T14:58:52 | 1.00 | - | 0.82 | - |
| l1tpc/tpch10/sqlite/oltp r2 | 10-31T15:03:13 | 10-31T15:08:26 | 0.98 | 0.98 | 0.66 | 0.96 |
| l1tpc/tpch10/sqlite/olap r2 | 10-31T15:08:46 | 10-31T16:33:06 | 1.06 | 0.81 | 0.70 | 0.81 |


### stage qC14: FLAG build p50; build med 0.53, p50 med 0.73

Interval 10-31T16:33:06 .. 11-01T03:04:42 UTC.
- powerclamp episodes overlapping: 11-01T01:53:58..11-01T01:54:00; 11-01T02:27:39..11-01T02:27:40
- throttle clusters overlapping: 25 clusters, 1418 lines; first 10-31T17:10:53, last 11-01T02:35:48 (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 10-31T16:33:06 qC14 START (turbo gate passed)
### cells of qC14

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|
| l3d/deep10m/arangodb_dense/search r2 | 10-31T16:33:06 | 10-31T17:23:30 | 0.75 | 0.77 | 0.86 | 0.79 |
| l3d/deep10m/arangodb_dense (mp)/search r2 | 10-31T16:33:06 | 10-31T17:28:36 | 0.76 | - | 0.77 | - |
| l3d/deep10m/pgvector_dense/search r2 | 10-31T18:35:17 | 10-31T19:01:16 | 0.54 | 0.92 | 0.83 | 0.91 |
| l3d/deep10m/pgvector_dense (mp)/search r2 | 10-31T18:35:17 | 10-31T19:10:35 | 0.48 | - | 0.66 | - |
| l3d/deep10m/mongodb_dense/search r2 | 10-31T20:04:40 | 10-31T20:22:24 | 0.49 | 0.57 | 0.74 | 0.76 |
| l3d/deep10m/mongodb_dense (mp)/search r2 | 10-31T20:04:40 | 10-31T20:26:43 | 0.54 | - | 0.73 | - |
| l3d/deep10m/duckdb_vss_dense/search r2 | 10-31T21:02:46 | 10-31T21:25:48 | 0.48 | 0.62 | 0.73 | 0.75 |
| l3d/deep10m/duckdb_vss_dense (mp)/search r2 | 10-31T21:02:46 | 10-31T21:30:10 | 0.51 | - | 0.67 | - |
| l3d/deep10m/sqlite_vec_dense/search r2 | 10-31T22:06:33 | 10-31T22:30:57 | 1.00 | 0.90 | 0.81 | 0.87 |
| l3d/deep10m/sqlite_vec_dense (mp)/search r2 | 10-31T22:06:33 | 10-31T22:31:58 | 0.99 | - | 0.85 | - |
| l3d/deep10m/ladybug_dense/search r2 | 11-01T00:55:22 | 11-01T03:01:19 | 0.40 | 0.70 | 0.59 | 0.64 |
| l3d/deep10m/ladybug_dense (mp)/search r2 | 11-01T00:55:22 | 11-01T03:04:42 | 0.36 | - | 0.36 | - |


### stage qC21: FLAG p50; build med 1.75, p50 med 0.82

Interval 11-02T12:42:32 .. 11-02T23:54:17 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage: 11-02T12:42:25 qC21 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102); 11-02T12:42:32 qC21 START (turbo gate passed)
### cells of qC21

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|
| l1tpc/tpch10/arangodb_tpc/oltp r3 | 11-02T12:42:32 | 11-02T13:26:46 | 1.34 | 0.79 | 1.48 | 0.89 |
| l1tpc/tpch10/arangodb_tpc/oltp r3 | 11-02T13:29:37 | 11-02T14:11:42 | 1.22 | 0.80 | 1.34 | 1.09 |
| l1tpc/tpch10/arangodb_tpc/olap r3 | 11-02T14:15:52 | 11-02T16:02:26 | 1.23 | 0.90 | 1.35 | 1.10 |
| l1tpc/tpch10/postgres/oltp r3 | 11-02T16:02:36 | 11-02T16:22:42 | 1.75 | - | 1.78 | 1.04 |
| l1tpc/tpch10/postgres/oltp r3 | 11-02T16:25:52 | 11-02T16:44:21 | 2.11 | 0.82 | 2.13 | 0.81 |
| l1tpc/tpch10/postgres/olap r3 | 11-02T16:45:01 | 11-02T18:07:00 | 2.28 | 0.57 | 2.30 | 0.78 |
| l1tpc/tpch10/postgres_tuned/oltp r3 | 11-02T18:09:20 | 11-02T18:27:46 | 2.07 | 0.75 | 2.11 | 0.88 |
| l1tpc/tpch10/postgres_tuned/oltp r3 | 11-02T18:28:37 | 11-02T18:46:09 | 1.80 | 0.83 | 1.84 | 0.85 |
| l1tpc/tpch10/postgres_tuned/olap r3 | 11-02T18:46:19 | 11-02T19:48:55 | 1.37 | 0.45 | 1.30 | 0.63 |
| l1tpc/tpch10/mongodb/oltp r3 | 11-02T19:50:05 | 11-02T20:32:48 | 1.90 | 1.09 | 1.94 | 1.19 |
| l1tpc/tpch10/mongodb/oltp r3 | 11-02T20:36:39 | 11-02T21:06:12 | 1.21 | 0.78 | 1.25 | 0.78 |
| l1tpc/tpch10/duckdb/oltp r3 | 11-02T21:13:03 | 11-02T21:22:24 | 1.95 | 1.05 | 1.95 | 1.07 |
| l1tpc/tpch10/duckdb/oltp r3 | 11-02T21:27:45 | 11-02T21:30:20 | 1.31 | 0.89 | 1.31 | 0.89 |
| l1tpc/tpch10/duckdb/olap r3 | 11-02T21:30:30 | 11-02T21:44:51 | 1.31 | 0.59 | 1.31 | 0.72 |
| l1tpc/tpch10/sqlite/oltp r3 | 11-02T21:50:43 | 11-02T21:57:56 | 1.45 | - | 1.44 | - |
| l1tpc/tpch10/sqlite/oltp r3 | 11-02T21:58:26 | 11-02T22:19:04 | 1.97 | 0.97 | 1.99 | 1.02 |
| l1tpc/tpch10/sqlite/olap r3 | 11-02T22:21:54 | 11-02T23:54:17 | 2.01 | 0.96 | 1.96 | 1.07 |


### stage qC22: FLAG build; build med 0.47, p50 med 0.98

Interval 11-02T23:57:08 .. 11-03T10:48:02 UTC.
- powerclamp episodes overlapping: 11-03T09:44:20..11-03T09:44:49
- throttle clusters overlapping: 17 clusters, 556 lines; first 11-03T02:28:48, last 11-03T10:21:12 (full list in section 4)
- no-turbo resets overlapping: 11-03T09:45:24
- stage-start gate lines of the stage: 11-02T23:51:15 qC22 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102); 11-02T23:51:26 qC22 START (turbo gate passed)
### cells of qC22

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|
| l3d/deep10m/arangodb_dense/search r3 | 11-02T23:57:08 | 11-03T00:46:59 | 0.74 | 0.95 | 0.84 | 1.07 |
| l3d/deep10m/arangodb_dense (mp)/search r3 | 11-02T23:57:08 | 11-03T00:47:05 | 0.98 | - | 1.12 | - |
| l3d/deep10m/pgvector_dense/search r3 | 11-03T02:03:12 | 11-03T02:17:35 | 0.29 | 1.02 | 0.38 | 1.06 |
| l3d/deep10m/pgvector_dense (mp)/search r3 | 11-03T02:03:12 | 11-03T02:18:22 | 0.45 | - | 0.61 | - |
| l3d/deep10m/mongodb_dense/search r3 | 11-03T02:52:15 | 11-03T03:09:01 | 0.32 | 0.45 | 0.43 | 0.58 |
| l3d/deep10m/mongodb_dense (mp)/search r3 | 11-03T02:52:15 | 11-03T03:09:59 | 0.47 | - | 0.61 | - |
| l3d/deep10m/duckdb_vss_dense/search r3 | 11-03T03:45:27 | 11-03T03:59:45 | 0.33 | 0.66 | 0.45 | 0.81 |
| l3d/deep10m/duckdb_vss_dense (mp)/search r3 | 11-03T03:45:27 | 11-03T04:00:07 | 0.54 | - | 0.71 | - |
| l3d/deep10m/sqlite_vec_dense/search r3 | 11-03T04:34:55 | 11-03T05:10:01 | 1.47 | 1.05 | 1.47 | 1.11 |
| l3d/deep10m/sqlite_vec_dense (mp)/search r3 | 11-03T04:34:55 | 11-03T05:10:02 | 1.33 | - | 1.33 | - |
| l3d/deep10m/ladybug_dense/search r3 | 11-03T08:40:57 | 11-03T10:48:02 | 0.35 | 1.14 | 0.50 | 1.36 |


### window 6h window 10-31T18:00:00: FLAG build p50; build med 0.53, p50 med 0.76; stages qC14

Interval 10-31T18:00:00 .. 11-01T00:00:00 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 14 clusters, 724 lines; first 10-31T18:37:44, last 10-31T21:55:23 (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage (window: all in the window): none

### window 6h window 11-02T12:00:00: FLAG p50; build med 1.35, p50 med 0.82; stages qC20,qC21

Interval 11-02T12:00:00 .. 11-02T18:00:00 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage (window: all in the window): 11-02T12:42:25 qC21 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102); 11-02T12:42:32 qC21 START (turbo gate passed)

### window 6h window 11-02T18:00:00: FLAG p50; build med 1.85, p50 med 0.83; stages qC21

Interval 11-02T18:00:00 .. 11-03T00:00:00 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 0 clusters, 0 lines (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage (window: all in the window): 11-02T23:51:15 qC22 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102); 11-02T23:51:26 qC22 START (turbo gate passed)

### window 6h window 11-03T00:00:00: FLAG build; build med 0.50, p50 med 0.95; stages qC22

Interval 11-03T00:00:00 .. 11-03T06:00:00 UTC.
- powerclamp episodes overlapping: none
- throttle clusters overlapping: 10 clusters, 244 lines; first 11-03T02:28:48, last 11-03T04:26:38 (full list in section 4)
- no-turbo resets overlapping: none
- stage-start gate lines of the stage (window: all in the window): 11-02T23:51:15 qC22 RELAUNCH (sequential, after the turbo NOSTARTs; OPEN-ITEMS 102); 11-02T23:51:26 qC22 START (turbo gate passed)

## 6. Positive control qC14 and the cells around the powerclamp stops

qC14 is excluded by `excluded_windows.json`; the table is its per-cell ratios, with the two powerclamp stops inside the window marked in section 4.

### qC14 cells

| cell (backend, scale, rep) | start | end | build ratio vs rep 1 | p50 ratio vs rep 1 | build ratio vs peers | p50 ratio vs peers |
|---|---|---|---|---|---|---|
| l3d/deep10m/arangodb_dense/search r2 | 10-31T16:33:06 | 10-31T17:23:30 | 0.75 | 0.77 | 0.86 | 0.79 |
| l3d/deep10m/arangodb_dense (mp)/search r2 | 10-31T16:33:06 | 10-31T17:28:36 | 0.76 | - | 0.77 | - |
| l3d/deep10m/pgvector_dense/search r2 | 10-31T18:35:17 | 10-31T19:01:16 | 0.54 | 0.92 | 0.83 | 0.91 |
| l3d/deep10m/pgvector_dense (mp)/search r2 | 10-31T18:35:17 | 10-31T19:10:35 | 0.48 | - | 0.66 | - |
| l3d/deep10m/mongodb_dense/search r2 | 10-31T20:04:40 | 10-31T20:22:24 | 0.49 | 0.57 | 0.74 | 0.76 |
| l3d/deep10m/mongodb_dense (mp)/search r2 | 10-31T20:04:40 | 10-31T20:26:43 | 0.54 | - | 0.73 | - |
| l3d/deep10m/duckdb_vss_dense/search r2 | 10-31T21:02:46 | 10-31T21:25:48 | 0.48 | 0.62 | 0.73 | 0.75 |
| l3d/deep10m/duckdb_vss_dense (mp)/search r2 | 10-31T21:02:46 | 10-31T21:30:10 | 0.51 | - | 0.67 | - |
| l3d/deep10m/sqlite_vec_dense/search r2 | 10-31T22:06:33 | 10-31T22:30:57 | 1.00 | 0.90 | 0.81 | 0.87 |
| l3d/deep10m/sqlite_vec_dense (mp)/search r2 | 10-31T22:06:33 | 10-31T22:31:58 | 0.99 | - | 0.85 | - |
| l3d/deep10m/ladybug_dense/search r2 | 11-01T00:55:22 | 11-01T03:01:19 | 0.40 | 0.70 | 0.59 | 0.64 |
| l3d/deep10m/ladybug_dense (mp)/search r2 | 11-01T00:55:22 | 11-01T03:04:42 | 0.36 | - | 0.36 | - |

### Cells within 3 h of the stop at 11-01T01:54:00

| cell | stage | start | end | contains stop | build vs rep 1 | p50 vs rep 1 | build vs peers | p50 vs peers |
|---|---|---|---|---|---|---|---|---|
| l3d/deep10m/ladybug_dense/search r2 | qC14 | 11-01T00:55:22 | 11-01T03:01:19 | yes | 0.40 | 0.70 | 0.59 | 0.64 |
| l3d/deep10m/ladybug_dense (mp)/search r2 | qC14 | 11-01T00:55:22 | 11-01T03:04:42 | yes | 0.36 | - | 0.36 | - |

### Cells within 3 h of the stop at 11-01T02:27:40

| cell | stage | start | end | contains stop | build vs rep 1 | p50 vs rep 1 | build vs peers | p50 vs peers |
|---|---|---|---|---|---|---|---|---|
| l3d/deep10m/ladybug_dense/search r2 | qC14 | 11-01T00:55:22 | 11-01T03:01:19 | yes | 0.40 | 0.70 | 0.59 | 0.64 |
| l3d/deep10m/ladybug_dense (mp)/search r2 | qC14 | 11-01T00:55:22 | 11-01T03:04:42 | yes | 0.36 | - | 0.36 | - |
| l2/sf1full/arangodb_graph/olap r2 | qC15 | 11-01T05:26:21 | 11-01T06:15:11 |  | 1.26 | 1.30 | 1.26 | 1.30 |

### Cells within 3 h of the stop at 11-03T09:44:49

| cell | stage | start | end | contains stop | build vs rep 1 | p50 vs rep 1 | build vs peers | p50 vs peers |
|---|---|---|---|---|---|---|---|---|
| l3d/deep10m/ladybug_dense/search r3 | qC22 | 11-03T08:40:57 | 11-03T10:48:02 | yes | 0.35 | 1.14 | 0.50 | 1.36 |

## 7. Coverage: what this method can check

Of 376 cells, 239 have a usable ratio against rep 1 (above the floors), 365 a usable ratio against peer reps, 0 are the only rep of their cell (single-rep cells: cannot be checked).

| stage | cells | cells with a usable peer ratio |
|---|---|---|
| qC01 | 20 | 20 |
| qC02 | 48 | 44 |
| qC03 | 18 | 18 |
| qC04 | 6 | 6 |
| qC05 | 17 | 17 |
| qC06 | 12 | 12 |
| qC07 | 4 | 4 |
| qC08 | 4 | 4 |
| qC09 | 20 | 20 |
| qC10 | 48 | 45 |
| qC11 | 18 | 18 |
| qC12 | 6 | 6 |
| qC13 | 17 | 17 |
| qC14 | 12 | 12 |
| qC15 | 4 | 4 |
| qC16 | 4 | 4 |
| qC17 | 18 | 18 |
| qC18 | 48 | 44 |
| qC19 | 18 | 18 |
| qC20 | 6 | 6 |
| qC21 | 17 | 17 |
| qC22 | 11 | 11 |

# Follow-up: what changed across the step (STEP = start of qC15, first stage after the manual turbo reset)

STEP = 2026-11-01T05:26:21+00:00. Pre = cells whose manifest start is before STEP, post = at or after it.

## F1. CPU-seconds against wall, non-dense cells with reps on both sides of the step

Per cell key (lane, backend, workload, scale, durability class, topology): median of the pre reps and of the post reps. `cpu` = `cpu_usec_sum` (whole cell, all phases); `build` = median over build_s/ingest_s/index_s (>= 10 s); `p50` = median over the `*_p50_ms` group; `wall` = cell interval [start + gate wait, next manifest start] (includes teardown). Ratio = post / pre.

| backend | cells | cpu med (n) | build med (n) | p50 med (n) | wall med (n) |
|---|---|---|---|---|---|
| arangodb_e2 | 6 | 1.17 (6) | 1.23 (6) | 1.25 (4) | 1.40 (5) |
| arangodb_graph | 5 | 1.10 (5) | 1.26 (3) | 1.16 (5) | 0.98 (5) |
| arangodb_tpc | 6 | 1.25 (6) | 1.33 (6) | 1.06 (6) | 1.22 (6) |
| composed_embedded_sqlite_lance_ladybug | 6 | 1.00 (6) | 1.04 (3) | 1.05 (4) | 1.06 (5) |
| composed_qdrant_neo4j | 6 | 1.10 (6) | 1.15 (3) | 1.07 (4) | 1.39 (5) |
| duckdb | 6 | 0.97 (6) | 1.31 (6) | 0.93 (6) | 1.08 (5) |
| duckdb_e2 | 6 | 1.05 (6) | 1.02 (3) | 1.10 (4) | 0.78 (6) |
| duckpgq_graph | 1 | 1.26 (1) | 1.11 (1) | 1.16 (1) | 2.09 (1) |
| ladybug_e2 | 6 | 1.04 (6) | 1.14 (6) | 1.13 (4) | 1.19 (6) |
| ladybug_graph | 5 | 1.82 (5) | 1.19 (1) | 1.06 (5) | 1.93 (5) |
| mongodb | 5 | 1.32 (5) | 1.36 (5) | 1.18 (5) | 1.56 (3) |
| mongodb_e2 | 6 | 1.09 (6) | 1.04 (6) | 0.99 (4) | 0.81 (6) |
| mongodb_graph | 5 | 1.07 (5) | 1.33 (3) | 1.27 (5) | 0.99 (5) |
| pg_age_e2 | 6 | 1.05 (6) | 1.15 (3) | 1.15 (4) | 1.80 (4) |
| postgres | 6 | 1.37 (6) | 1.62 (6) | 0.86 (5) | 1.82 (6) |
| postgres_tuned | 6 | 1.34 (6) | 1.44 (6) | 0.88 (5) | 1.61 (5) |
| sqlite | 6 | 1.40 (6) | 1.44 (6) | 1.05 (4) | 1.22 (6) |
| surrealdb_e2 | 3 | 1.22 (3) | 1.18 (3) | 1.12 (2) | 1.34 (3) |
| surrealdb_e2_server | 3 | 1.33 (3) | 1.24 (3) | 2.27 (2) | 1.24 (2) |
| surrealdb_graph | 2 | 1.16 (2) | 1.23 (2) | 1.11 (2) | 1.17 (2) |
| surrealdb_graph_server | 4 | 1.32 (4) | 1.21 (4) | 1.10 (4) | 1.34 (4) |
| surrealdb_tpc | 2 | 1.31 (2) | 1.32 (2) | 1.08 (2) | 0.99 (2) |
| surrealdb_tpc_server | 2 | 1.46 (2) | 1.47 (2) | 1.89 (2) | 0.48 (2) |
| ALL | 109 | 1.14 (109) | 1.30 (89) | 1.08 (89) | 1.17 (99) |

Cells with both a cpu and a build ratio: 89. Median of (cpu ratio / build ratio) per cell: 0.96; share of those cells with cpu ratio above 1.0: 94%; share with build ratio above 1.0: 99%.

Expected for a lower clock: cpu ratio about equal to the build and wall ratios. Expected for waiting (cores, I/O, sleep states with idle CPUs): cpu ratio near 1.0 while wall rises. For comparison, the DECISIONS A/B of 2026-10-26 (LadybugDB l2 OLTP sf1, 3 runs per setting, parsed from DECISIONS.md at run time): median CPU time 353.5 s with no hold, 343.0 s with hold 10 us, 492.6 s with hold 0 (x1.44 of hold 10); write p50 9.4 / 7.7 / 7.3 ms; end temperature 76 / 80 / 89 C (same three settings).

Dense deep10m (l3d) is excluded here: its cells have one rep per period and their build is IO and throttle bound; they are in section 3.

## F2. Configuration diff across the step

### F2a. Manifest fields (walked as nested JSON), 287 pre manifests, 135 post manifests (from 2026-10-26T04:47Z, the restart of the pass)

Fields whose pre and post value sets are disjoint or that exist on one side only:

| field | pre values (top 3, count) | post values (top 3, count) | first post manifest with a value not seen pre |
|---|---|---|---|
| runner_env.BENCH_CPU_DMA_LATENCY_US | 10 x287 | None x135 | 11-01T05:26:21 |

No `images.*` field is disjoint between pre and post (the pre side alone holds several `dbbench:*` digests per image, and some are shared with the post side), so there was no single image switch at the step.

Fields checked and identical in value sets before and after (manifest):

- `runner_env.ARCADEDB_ENGINE_COMMIT`: pre ['e85469273'], post ['e85469273']
- `runner_env.ARCADEDB_WHEEL`: pre ['$REPOS/humemai/arcadedb-embedded-python/bindings/python/dist/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl'], post ['$REPOS/humemai/arcadedb-embedded-python/bindings/python/dist/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl']
- `runner_env.ARCADEDB_SERVER_IMAGE`: pre ['arcadedb-c25:e85469273'], post ['arcadedb-c25:e85469273']
- `runner_env.BENCH_CPUSET`: pre ['0-11'], post ['0-11']
- `runner_env.BENCH_HOST`: pre ['mini'], post ['mini']
- `runner_env.BENCH_INSTRUMENT`: pre ['2026-11'], post ['2026-11']
- `runner_env.BENCH_GRAPH_SOURCE`: pre ['ldbc'], post ['ldbc']
- `cpuset`: pre ['0-11'], post ['0-11']
- `workers`: pre ['1'], post ['1']
- `shards`: pre ['["0-11"]'], post ['["0-11"]']
- `reps`: pre ['5'], post ['5']
- `seed`: pre ['42'], post ['42']
- `ncpu`: pre ['12'], post ['12']
- `client_mem`: pre ['8g'], post ['8g']
- `jpype_version`: pre [''], post ['']
- `engine_pin.pin`: pre ['26.10.2'], post ['26.10.2']
- `arcadedb_http_client`: pre ['official'], post ['official']
- `tier`: pre ['paper'], post ['paper']
- `engine_config.<backend>` (server env, server cmd, durability, overrides): 29 backends on both sides, 1 with a different config: duckpgq_graph

### F2b. Row fields (non-`res_`), pre against post

Rows whose pre and post value sets are disjoint, at most 3 distinct values per side and at least 20 rows per side (non-dense rows; `ts_utc` is the cell start for these lanes). Checked fields that are identical are listed after the table.

| field | pre (value x rows) | post (value x rows) | first post row |
|---|---|---|---|
| cpu_dma_latency_us | 10 x237 | 0 x111 | 11-01T05:26:21 |

- `cpuset`: pre 1 value(s) ['"0-11"'], post 1 value(s) ['"0-11"']
- `server_cpuset`: pre 2 value(s) ['"0-11"', '"<absent>"'], post 2 value(s) ['"0-11"', '"<absent>"']
- `mem_cap`: pre 5 value(s) ['"12g"', '"16g"', '"24g"'], post 5 value(s) ['"12g"', '"16g"', '"24g"']
- `client_mem_cap`: pre 2 value(s) ['"8g"', '"<absent>"'], post 2 value(s) ['"8g"', '"<absent>"']
- `server_mem_cap`: pre 6 value(s) ['"12g"', '"16g"', '"24g"'], post 6 value(s) ['"12g"', '"16g"', '"24g"']
- `engine_commit`: pre 1 value(s) ['"e85469273"'], post 1 value(s) ['"e85469273"']
- `engine_version`: pre 15 value(s) ['"1.5.6"', '"<absent>"', '"PostgreSQL 18.6 + pgvector:0.8.7 + age:'], post 15 value(s) ['"1.5.6"', '"<absent>"', '"PostgreSQL 18.6 + pgvector:0.8.7 + age:']
- `instrument`: pre 1 value(s) ['"2026-11"'], post 1 value(s) ['"2026-11"']
- `tier`: pre 1 value(s) ['"paper"'], post 1 value(s) ['"paper"']
- `bench_host`: pre 1 value(s) ['"mini"'], post 1 value(s) ['"mini"']
- `cpu_dma_latency_held`: pre 1 value(s) ['true'], post 1 value(s) ['true']
- `cpu_dma_latency_error`: pre 1 value(s) ['"<absent>"'], post 1 value(s) ['"<absent>"']
- `topology`: pre 2 value(s) ['"client_server"', '"embedded"'], post 2 value(s) ['"client_server"', '"embedded"']
- `durability_class`: pre 2 value(s) ['"relaxed"', '"strict"'], post 2 value(s) ['"relaxed"', '"strict"']

Idle-state hold target per row, all lanes including dense (sorted by `ts_utc`; for `l3d` that is the cell end): value changes in the sequence: 11-01T03:01:19 (10, held=True) -> 11-01T05:26:21 (0, held=True).

| rows | pre/post | cpu_dma_latency_us | n |
|---|---|---|---|
| non-dense | post | 0 | 111 |
| non-dense | pre | 10 | 237 |
| dense l3d | post | 0 | 12 |
| dense l3d | pre | 10 | 26 |

Manifests by `runner_env.BENCH_CPU_DMA_LATENCY_US` (all manifests in the results folder): 2000000000: 3 (first 10-26T01:43:48, last 10-26T02:26:13); 10: 290 (first 10-26T01:49:17, last 11-01T03:04:42); 0: 3 (first 10-26T01:55:21, last 10-26T02:36:45); None: 135 (first 11-01T05:26:21, last 11-03T10:51:14).

### F2c. STATUS.txt line types before and after the step

Line types after normalisation (digits, cell names and stage ids masked, first 7 words): 48 before the step, 37 after. TEMP GATE lines: 566 before, 265 after; first 10-26T04:47:32, last 11-03T10:51:14 (the gate exists on both sides).

Types that exist only after the step (excluding types that mask only a cell or number difference are not filtered; the list is complete):

- qC#: CELL rep # failed (x1, first 11-01T15:29:08)
- qC#: CELL strict rep # failed (x1, first 11-01T18:05:54)

RELAUNCH lines: 8, first 11-01T05:26:12 (11 s before STEP, so the normalisation above files the first one under 'before'), last 11-02T23:51:15.

The types that exist only before the step are per-cell lines of cells that failed or were censored then (`TEMP GATE`, `rep N failed`, `not run: censored`, `cell cost not scored`); they are not configuration lines.

### F2d. Launchers (read, not run)

- `.notes/bench/tools/mini_seq_relaunch_2611c.sh`: mentions BENCH_CPU_DMA_LATENCY_US: no; starts each stage with `bash "$id.sh"` directly: yes; mentions launch.sh: yes.
- `.notes/bench/tools/mini_relaunch_nostart.sh`: mentions BENCH_CPU_DMA_LATENCY_US: no; starts each stage with `bash "$id.sh"` directly: yes; mentions launch.sh: no.
- Mini, read-only (`mini_dma_lscpu_readonly.txt`): `~/stages-2611c-pausable/launch.sh` line `export BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}`; occurrences of BENCH_CPU_DMA_LATENCY_US in `~/stages-2611c/qC01.sh` and `qC22.sh`: 0, 0.

## F3. Harness commits in the window

Rows and manifests record `engine_commit` (identical on both sides) but no harness commit; the stages pull main at their start, so the harness state is read from the repository history. Commits touching `benchmarks/experiments` since the pass restart (2026-10-26T04:00Z):

```
4cdf7815dd 2026-11-01T15:30:26+09:00 land_stage: never land rows timed inside a known-bad window (#557) (#558)
4c4d1ac70b 2026-10-30T17:01:28+09:00 l3d: emit the close phase so dense rows record queries, idle and the JVM working set after GC (#556)
2a79300b82 2026-10-26T21:16:29+09:00 Benchmarks docs: the 2026-11 pass runs with turbo off, the protocol page names the 10 us hold, PAGE-SPEC requires the host-condition sentence
7a12a64a3c 2026-10-26T21:04:14+09:00 Benchmarks: the method docs describe the 10 us idle-state hold, the 70 C pre-cell gate and the host condition
f5db0f6646 2026-10-26T13:42:01+09:00 Benchmarks: pre-cell temperature gate in the 2611 stages (package <= 70 C, 15 min cap), recorded per row
```

Commits touching `benchmarks/experiments` in the 36 h before the step up to 1 h after it: 0.
Commits since the restart touching `runner.py`, `bench_common.py` or `campaign_env.sh` (timing, probes, phases, pinning, the hold default): f5db0f6646 2026-10-26T13:42:01+09:00 Benchmarks: pre-cell temperature gate in the 2611 stages (package <= 70 C, 15 min cap), recorded per row.

## F4. Idle-state hold holder and core layout (mini, read-only reads)

```
--- holders
pid 4184866 ppid 3164774 cmd: python3 runner.py --lanes l3d --scale deep10m --backends ladybug_dense --workloads search --tier paper --workers 1 --timeout 28800 --only-re
env: BENCH_INSTRUMENT=2026-11 BENCH_CPUSET=0-11
/dev/cpu_dma_latency
--- current target (read-only open)
           0
crw-rw---- 1 root tk 10, 260 Oct  8 06:12 /dev/cpu_dma_latency
--- launchers
4:export BENCH_CPU_DMA_LATENCY_US=${BENCH_CPU_DMA_LATENCY_US:-10}
~/stages-2611c/qC22.sh:0
~/stages-2611c/qC01.sh:0
-rwxr-xr-x 1 tk tk   627 2026-10-26_04:47:19 ~/stages-2611c-pausable/launch.sh
-rwxr-xr-x 1 tk tk 22995 2026-10-26_04:47:04 ~/stages-2611c/qC01.sh
-rwxr-xr-x 1 tk tk 23385 2026-10-26_04:47:04 ~/stages-2611c/qC22.sh
--- lscpu
CPU CORE    MAXMHZ   MINMHZ
  0    0 2500.0000 400.0000
  1    0 2500.0000 400.0000
  2    1 2500.0000 400.0000
  3    1 2500.0000 400.0000
  4    2 2500.0000 400.0000
  5    2 2500.0000 400.0000
  6    3 2500.0000 400.0000
  7    3 2500.0000 400.0000
  8    4 2500.0000 400.0000
  9    4 2500.0000 400.0000
 10    5 2500.0000 400.0000
 11    5 2500.0000 400.0000
 12    6 1800.0000 400.0000
 13    7 1800.0000 400.0000
 14    8 1800.0000 400.0000
 15    9 1800.0000 400.0000
 16   10 1800.0000 400.0000
 17   11 1800.0000 400.0000
 18   12 1800.0000 400.0000
 19   13 1800.0000 400.0000
model name	: 12th Gen Intel(R) Core(TM) i9-12900HK
0-11
12-19
```

Cpuset used by the cells: see the identical-fields list in F2b (`cpuset`, `server_cpuset`, manifest `BENCH_CPUSET`). CPUs 0-11 are the six P-cores with two threads each (core n = CPUs 2n and 2n+1), 12-19 the E-cores (cores 6-13, one thread each, max 1800 MHz).
