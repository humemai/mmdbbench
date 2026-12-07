# Quiet window 2026-10-04: progress (one line per step)

- 2026-10-04T15:04Z step 1 (#149) timings done: 72 of 72 cells clean (81 attempts), engine b22b5e9954, P cores 0-3 at 2.2-2.7 GHz mean, package 98-99 C; parallel/sequential 1.11-1.14x at 1, 3, 4, 8 buckets; partitioned keyed load 1.25x; docs text written next, commit after step 2 (pre-commit kept out of the timed runs).
- 2026-10-04T15:04:52Z step 2 (#9174 / PR #9204 re-check) starting: DeleteCost 98a1 100000 2000, stock vs PATCH=nolog, 10 rounds, JDK 25 + 21, CPUS=2-3, -m 4g, -Xmx2g, out/quiet-9174/
- 2026-10-04T15:23:03Z step 2 done: JDK 25 first-out 1.15x [1.13, 1.18] p=0.00018, JDK 21 1.18x [1.16, 1.19] p=0.00018, last-out 0.99x both (n=10/10); JDK 25 interval excludes the filed 1.12x; #149 commit 4b7cd26b59 in ~/wt-149. Step 3 (dense build draft, ROUNDS=10 drafts-quiet.sh, P 2-3) starting.
- 2026-10-04T15:46:56Z step 3 done: 60 of 60 runs ok, CACHE/LIST 1.25x [1.25, 1.26] JDK 25, 1.26x [1.25, 1.27] JDK 21 (n=10/10, p=1.8e-04); draft regenerated with the quiet numbers. Step 4 (#9173 re-check, SqlIndexStats 98a1 200000 200000, stock vs PATCH=nostats, 10 rounds, both JDKs, CPUS=2-3, out/quiet-9173/) starting.
- 2026-10-04T15:56:00Z step 4 done: point lookup JDK 25 1.27x [1.22, 1.30], JDK 21 1.19x [1.16, 1.23], p=0.00018, range 1.01x/0.99x (n=10/10); JDK 25 interval excludes the filed 1.17x, correction draft written. Step 5 (refresh re-run pass, start_reruns.sh, 35 flagged pairs, containers on 0-3 at -m 8g) starting; side_sampler.py and clock_sampler.py restarted on 12-15.
- 2026-10-04T16:17:00Z coordinator note: a page landing ran on cores 12-15 from about 16:00Z to 16:12Z (busy P cores 2.6 GHz, package 92 C). Steps 1-4 ended by 15:54Z and are not affected. Step 5 re-run pairs overlapping 16:00-16:12Z are disturbed: they will be re-run after the pass with tag rerun2 (same cell, same rep, both arms); the disturbed rows stay in rows.jsonl under tag rerun and their raw files under the _rerun suffix.
- 2026-10-04T17:07:12Z step 5 pass ALL-DONE at 17:06:57Z (70 runs); disturbed docs_olap_tpch1 pairs r1-r3 re-running as tag rerun2.
- 2026-10-04T17:24:03Z step 5 rerun2 ALL-DONE; analysis in rerun_verdicts.md (rerun_verdicts.py) and the refresh's tables.md (analyze.py, "Re-runs of flagged pairs" section). All timed work done 17:24Z; watcher and samplers stopped.

## Report (2026-10-04, written 17:30Z)

Conditions for every step: balanced profile throughout, on AC, no suspend (CLOCK_BOOTTIME - CLOCK_MONOTONIC constant at 217727.461 s from 14:51Z to 17:24Z, watch.log), no foreign container during any timed run (watch.log: only this window's own containers), memory gates met. The package still reached 96-99 C in every step even with one job: P-core busy clocks were 2.2-2.7 GHz mean with four cores busy (step 1), 3.2-3.6 GHz on cores 2-3 for the two-thread A/Bs (steps 2 and 4), and about 4.3 GHz for the single-thread dense build (step 3).

### Step 1, #149 (p-slot-20261004/part1)
- Engine b22b5e9954 (.venv wheel), P cores 0-3, parallel level 3, 6 interleaved reps x 12 arms, 72 of 72 cells clean (81 attempts; 9 re-run on the harness's material-stall rule). out/summary.txt, out/stats.txt (p1_stats.py: Mann-Whitney U two-sided, bootstrap 10,000).
- sequential/parallel load: 1 bucket 1.14x [1.05, 1.19] p=0.026; 3 buckets 1.11x [1.07, 1.15] p=0.0022; 4 buckets 1.13x [1.08, 1.19] p=0.0022; 8 buckets 1.14x [1.10, 1.17] p=0.0022; par-b8 / par-b1 1.02x [0.99, 1.06] p=0.13 (n=6/6 each).
- keyed 400,000 rows, 4 buckets: kpar default/partitioned load 3.15 vs 2.53 s, 1.25x [1.20, 1.37] p=0.0022; keyed lookup p50 16.2 vs 14.6 us, 1.11x [1.07, 1.17] p=0.0049.
- Old claims refuted: "no faster on one bucket" (it is 1.14x faster), "2.5x at 8 buckets" (1.14x, same as 1 bucket), 7.8 vs 3.4 s (now 3.15 vs 2.53 s), 62 vs 53 us (now 16.2 vs 14.6 us).
- Docs commit 4b7cd26b59d65fdac004ad6eb89738ccab4dd062 on bindings-parallel-insert-retake in ~/wt-149 (core.py docstring, docs/guide/import.md:47-48, docs/api/database.md, docs/index.md:113, examples/22 lines 59-64); pre-commit passed; not pushed. The branch is based on fea27c5f1a, behind origin/main.

### Step 2, #9174 / PR #9204 (perf-profile-scaling-20261004/out/quiet-9174, stats.md)
- DeleteCost 98a1 100000 2000, -m 4g -Xmx2g, CPUS=2-3, stock vs PATCH=nolog, 10 rounds, arms and JDK order alternating; 40 kept runs, 6 dirty attempts (host pswpin over 1,000 pages, all JDK 21) kept as -dirtyN and re-run. Patched class loaded from /patch in every nolog run.
- JDK 25 first-out stock/guarded 1.151x [1.127, 1.179] p=0.00018; last-out 0.993x [0.966, 1.021] p=0.54.
- JDK 21 first-out 1.178x [1.157, 1.188] p=0.00018; last-out 0.994x [0.965, 1.035] p=1.0.
- Verdict: the effect is real and slightly larger than filed. JDK 25's filed 1.12x lies outside the interval (disagrees, low); JDK 21's filed 1.16x lies inside (agrees). first-out/last-out stock 1.64x (JDK 25) and 1.67x (JDK 21) vs the filed 1.57x (no interval computed).
- Drafts (not posted): perf-profile-scaling-20261004/draft-correction-9174.md (long form with table); perf-commit-20261004/draft-4-combined-9174.md (the ONE comment: quiet re-measure paragraph first, then draft 4's comment text unchanged).

### Step 3, dense build draft (perf-dense-build-20261004/out/drafts-quiet, out/stats-quiet.md)
- ROUNDS=10 drafts-quiet.sh, P cores 2-3, 60 of 60 runs ok (no dirty or void).
- JDK 25: CACHE/LIST 1.255 [1.249, 1.262]; NOCOUNT/LIST 1.218 [1.209, 1.223]; CACHE/NOCOUNT 1.030 [1.027, 1.038]; all p=0.00018, n=10/10.
- JDK 21: CACHE/LIST 1.260 [1.247, 1.271]; NOCOUNT/LIST 1.223 [1.210, 1.230]; CACHE/NOCOUNT 1.031 [1.028, 1.039]; all p=0.00018.
- Versus the draft's E-core numbers (1.23x [1.11, 1.43] JDK 25, 1.36x [1.14, 1.59] JDK 21): JDK 25 agrees, JDK 21 drops to 1.26x; the counters now show a small but significant 3% (intervals exclude 1; before they included 1).
- draft-1-vector-cache-build-path.md regenerated by build_draft.py (now reads out/drafts-quiet by default via DRAFTS, writes no stats file unless DRAFTS=drafts, so out/stats.md is untouched); templates: Environment is now generated (quiet repro on P 2-3; engine-level rows still from E 10-11 under load), table caption, the #5577 near-miss sentence (no longer "intervals that include 1"), and "not where most of the cost is". Code block byte-identical to drafts-src/VectorCacheBuildCost.java (md5 1f90272996ee6683d793dcd052e2e286). stats.py takes DRAFTS=drafts-quiet. Stats use stats.py's 20,000 resamples. Not filed.

### Step 4, #9173 (perf-profile-scaling-20261004/out/quiet-9173, stats.md)
- SqlIndexStats 98a1 200000 200000, same driver and rules; 40 kept runs, no dirty attempt. Stock printed false/0 entries every run; nostats printed true (shared instance) and loaded the patched class every run.
- JDK 25 point lookup stock/removed 1.273x [1.224, 1.305] p=0.00018; 100-key range 1.010x [0.966, 1.048] p=0.79.
- JDK 21 point lookup 1.192x [1.165, 1.232] p=0.00018; range 0.988x [0.960, 1.024] p=0.38.
- Verdict: JDK 25 filed 1.17x is outside the interval (disagrees, low: the quiet effect is 1.27x, 21% of the lookup instead of "about 15%"); JDK 21 filed 1.18x agrees. Draft (not posted): perf-profile-scaling-20261004/draft-correction-9173.md. PR #9218 (open) names #9173.

### Step 5, refresh re-run pass (refresh-pin-vs-main-20261004)
- start_reruns.sh at 15:56Z, 35 flagged pairs (70 runs) ALL-DONE 17:06:57Z, every run rc=0; then the three docs_olap_tpch1 pairs that overlapped the coordinator's 16:00-16:12Z page landing re-run as tag rerun2 (17:07-17:24Z). Disturbed rows kept in rows.jsonl under tag rerun (raw files *_rerun); analyze.py's re-run report and rerun_verdicts.py use the last row per (cell, arm, rep), i.e. rerun2 for tpch1. Per-run conditions: rerun_conditions.py.
- Held (same verdict as the original 3-rep balanced pass): documents analytics tpch1 every metric (Q1 0.14-0.15, Q6 0.27, ship mode 0.14, cold first query 0.19, ingest 2.38x, peak anon 1.16); documents OLTP sf0.1; graph interactive sf1 headline columns; dense int8; sparse int8; the gav graph analytics p50s.
- Moved (verdict word changed), published columns: e2_hybrid_50k peak anon 1.22 WORSE -> 0.78 same (the "cross-model +22%" did not reproduce: pairs 1.50, 0.77, 0.76); e2_hybrid_50k graph-filtered search p50 1.16 same -> 1.35 WORSE (pairs 1.38, 1.33, 1.10); e2_hybrid ingest+index 1.03 same -> 1.31 better; sparse_fp32_tiny search cold/warm p50 and p99 same -> better (0.62-0.88); graph_olap_sf1_nogav most friends p50/p99 and average friend age p99 same -> better; graph_olap_sf1_gav average friend age p99 same -> better; graph_oltp_micro 2-hop p50/p99 better -> same; graph_oltp_sf1 2-hop p99 same -> better; docs_oltp_sf0.01 peak anon same -> better; ts_native_ts100 12h aggregate p50 1.05 -> 1.41 and p99 0.62 -> 2.07 WORSE, but n=1 (one flagged pair only), not evidence; dense_fp32 lane p99 n=1. Sub-ms rows also moved (unreliable by the page's own rule). Full list: rerun_verdicts.md.
- Disturbed vs rerun2 tpch1 pairs agree within a few percent (rerun_verdicts.md bottom), so the landing did not move those ratios materially.

### Deviations
- #149 docs commit was made in the gap after step 2, not before it: pre-commit was kept out of every timed run. The doc text was written during step 2 (file edits only).
- #149 used the brief's 6 reps per arm, under the 10-per-arm bar for effects under 1.3x; every seq/par interval excludes 1 nonetheless.
- run.sh (perf-profile-scaling) reads throttle counters of cores 10-11 only and records no clock or suspend offset; steps 2 and 4 ran it through quiet-run.sh (QSLEEP, QFREQ, QTHERMAL of cores 2-3, QFOREIGN), driven by quiet-ab.sh with classify.py's dirty rule (the p-slot harness's material rule: own container stall over 1 ms, host stall over max(1 ms, 0.01% of wall), host pswpin over 1,000 pages, a foreign container, a profile other than balanced).
- For step 5 the refresh's side_sampler.py was restarted (it had stopped at 12:18Z) and clock_sampler.py added (cpuinfo_avg_freq of 0-3, package temperature, suspend offset, MemAvailable); both stopped at the end.
- .notes changes are not committed by this agent: the coordinator's commits are running in the same tree (985a41f already swept the dense head template edit).
