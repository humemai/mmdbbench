# Graph-view triage of the 4 REGRESSION figures, 2026-11-29

Sweep `regression-sweep-7b587f73bf-laptop-20261128-full`, A `0f3bb2238c` (26.11.1) against B `7b587f73bf`, JDK 25, cores 6-7. Written from the triage agent's final report; the runs and logs are in this folder.

**Verdict: nothing to report upstream.** The three `gavplancache` hits are measurement artefacts. The `gavlifecycle` one is a small real slowdown with no commit to point at.

| Figure | Sweep A / B ms, ratio [95% CI] | Rerun A / B ms, ratio | Verdict | Other evidence |
|---|---|---|---|---|
| gavlifecycle, view STALE, 2nd query | 1439.5 / 1513.2, 1.059 [1.022, 1.098] (10 pairs) | 1397 / 1526, 1.077 [1.031, 1.101] (11); again 1405 / 1460, 1.034 [1.011, 1.048] (7) | Real but small, do not report | pooled over 20 pairs (no temperature filter) 1.050, B slower in 17; runs 6-20 1.041, slower in 18 |
| gavplancache, first db, run 1 after READY | 39 / 42, 1.079 [1.026, 1.270] | 39 / 40, 1.026 [0.690, 1.083] (11) | Artefact | 100-run probe: first run 1.034 [0.891, 1.362], last 50 runs 1.008 [0.980, 1.026] |
| gavplancache, second db, run 2 | 38 / 44, 1.054 [1.026, 1.250] | 44 / 39, 1.000 [0.394, 1.083] (11) | Artefact | probe runs 2-6: 1.010 [0.958, 1.063] |
| gavplancache, second db, run 5 | 38 / 44, 1.154 [1.026, 1.237] | 39 / 39, 1.056 [0.929, 1.205] (11) | Artefact | probe last 50 runs: 1.006 [0.992, 1.039] |

Plan cache: the rerun used the sweep's own `GavPlanCache.java`; none of its 12 figures differs detectably. The second database in a process sometimes runs at about 44 ms instead of 38 for its first queries, in both builds (rounds with a median of runs 2-6 at 42 ms or more: sweep 1 of 12 A and 6 of 12 B; rerun A rounds 1, 2, 3 and B rounds 4, 8). The program prints whole milliseconds (1 ms is 2.6%).

## The lifecycle figure

- Times the 2-hop openCypher count while the OFF-mode view is STALE. EXPLAIN on A shows the view is not used: NodeByLabelScan, ExpandAll, ExpandAll, count(*), 3,203,920 paths.
- The unscored "OFF mutated" 2nd query moved more in the sweep (1421.9 / 1531.7, 1.078, B slower 11 of 11). With no view at all the gap is smaller: 1st query 1.059 [1.027, 1.114], 2nd 1.016 [1.005, 1.042], runs 6-20 1.024 [0.979, 1.067] (11 pairs).
- `bb2b33a3cf` (ExpandedVertexCache, #13098) is ruled out: against its parent `888934239b`, runs 6-20 give 0.990 [0.968, 1.020] (8 pairs).
- The bisect is not monotonic (runs 6-20 against A, 7 clean pairs each, under the sweep's 10-pair rule):

| Build (commits after A) | ratio against A |
|---|---|
| `1669e93386` (320) | 1.073 [1.048, 1.083] |
| `888934239b` (642) | 0.988 [0.980, 1.024] |
| `bb2b33a3cf` (643) | 1.000 [0.964, 1.038] |
| `ee532268e4` (900) | 1.035 [1.015, 1.056] |
| `7b587f73bf` (1141) | 1.027 [1.003, 1.042] |

- Candidate cost, not proven: in one JFR recording per build, `DatabaseInternal.lookupThroughGraph` takes 4.74% of CPU samples as self time on B and does not exist in A. It comes from `d5583fdd11` (PR #11753, fixes #11713, #11728, #11729: edge walks survive concurrent deletes), a deliberate correctness change. Builds 642 and 643 already contain it and time like A, so it does not explain the gap by itself.

## Not established

- Which commits cause the lifecycle gap, or whether it is partly JIT or code-layout variation (the swing between builds is as large as the effect). Settling it needs `d5583fdd11` against its parent and more arms between 643 and 900.
- Why the gap is larger with a stale view present than with none.
- Whether the JFR self-time differences are real cost or only different inlining.
- What produces the 44 ms mode (JIT warm-up suspected, untested).
- Nothing ran on JDK 21 or on the mini.

## Files

- Runs: `ab-{late,early,stale,noview}-jdk25`, `bisect-stale-jdk25`, `rerun-gavplancache-jdk25`, `profile-stale-jdk25`, `stage1.log`, `stage2.log`. Unused: `run_ab.sh` copy, `sweep.env`, `score.py` symlink.
- Probe and scripts: `~/build-scratch/gavtriage-scripts/`. Builds: `~/build-scratch/gavtriage-lib/`, `gavtriage-wt-*` (4 detached worktrees of `~/repos/humemai/arcadedb`).
