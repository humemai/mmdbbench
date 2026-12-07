<!-- REMOVE WHEN: the 26.12.1 pre-release regression triage is closed (all clusters filed, fixed or ruled out). -->
# Timed follow-up of the regression-watch full sweep 0f3bb2238c..1527488fb5 (2026-12-01)

Source: `../regression-sweep-1527488fb5-laptop-20261201-full` (A = 26.11.1 `0f3bb2238c`, B = main `1527488fb5`; 29 REGRESSION, 25 IMPROVED, 66 FLAT, 0 WEAK) and its `ROOT-CAUSE.md` (code reading). Earlier triage: `../regr-confirm-7b587f73bf-20261129`, `../cypher-min-range-20261129`, `../pr13762-range-once-20261129`.

## Not timed here (pinned)

- 1a, openCypher `count(*)` over an index range (1.39 to 1.44): `cbd7860f44` (#11880). Upstream #13761 (ours, open), fix PR #13762 (another contributor, head `99587e8213`, open, not in B); our timing is on the PR.
- 3, SQL MATCH `while:`/`maxDepth:`: `8964e4f3ce` (#11503) for 1.07 to 1.09, upstream #13766 (ours, open, no PR). Only the residual is timed (stage 4).
- 4b, `tsfieldpredicate` `floor: double[] loop` (1.12): times no engine code. Dropped.

## Experiments (`stages.tsv`, in this order)

| stage | ref | test | decides |
|---|---|---|---|
| `minmaxsql-warm` | A | B | 1c: `MinMaxSqlWarm.java` = `MinMaxSql.java` with 2,000 executions per statement, p50 of executions 1,000 to 1,999 (the BETWEEN walk and the index API: 200). 20 executions reproduce the sweep's figure. Near 1.0 = warm-up effect, not a regression |
| `cypherpointlookupparams-warm` | A | B | 2: the sweep's program with `-Drepro.iters=20000`. Near 1.0 = cold-code effect |
| `watch-vector-hier` | Bflat | B | 4a: one jar; `WatchProbeHier.java` = `WatchProbe.java` with `-Dwatch.addHierarchy=false` on the ref arm (unset = the sweep's DDL). About 1.077 = the cost of the new default (`4f2a4c8600`, #12616) |
| `traversecost-residual` | m11503 (`8964e4f3ce`) | B | 3 residual (lower priority): expect about 1.09, 1.03, 1.04 per ROOT-CAUSE.md |

## Method

- Arms (`arms.tsv`, pinned in `arms.lock`): existing `~/build-scratch/tb-lib` libraries of A, B and `8964e4f3ce`, all on the template `jars-964f2838e1`. Nothing to build (`build_arms.sh` builds only a missing library, under `flock heavy-N` + `flock -s -w 600 laptop-timed.lock` + `nice -n 19 taskset -c 12-15`, Maven in docker on 12-15; `RWB_PINS_ONLY=1` writes only the pins). The first build attempt for the dropped midpoint arms was refused by the timed lock at 13:34:57 (night4 holds it until about 15:10 KST); the reshaped kit needs none of them.
- `run_ab.sh` (`bash ./run_ab.sh`, `OUT=main`, compare1): the sweep's pairing (ABBA, round 0 dropped), rounds 0..12 then +2 until 10 clean pairs, cap 22; `run1.sh` containers, `-Xmx2g`, cap 3g, nice 0, JDK 25; `night_gate` before every run. Guard: a 2-cpu lane (exit 5), `laptop-timed.lock` exclusive on fd 9 for the whole study (exit 6 after 30 min), `lanes_idle.py` refusal (exit 6), `SHA256SUMS` and `arms.lock` (exit 2), throttle counters in `env.txt`, throttle_ms per run. Exit 75 at the deadline (6 h, resumable), 1 after 3 failed tries.
- `score_bisect.py`: per stage, the sweep's `ab_jsonl.py`, `tools/ab.py --noise` (laptop A/A noise file) and `score.py`'s classes; answers compared between the arms; `main/SUMMARY.md`.
- Dry run (14:06 to 14:11, `RWB_DRY=1 RWB_DRY_CORES=14-15 RWB_ROUNDS=3 OUT=dry`): exit 0, all 32 runs finished, answers identical between arms in every stage, the lane check answered busy (recorded; a real run refuses there), every pair dropped by `ab.py` as OTHER-BENCH (a dry run beside another job on non-timed cores cannot give clean pairs, as intended). Median run time on cores 14-15: 24.5 s, 5.7 s, 11.6 s, 25.8 s.
- Hours (model: dry-run run times plus 5 s of gates per run, 2 runs per stage per round, 175 s per round): 13 rounds about 0.65 h typical; 22 rounds 1.1 h; with gate waits up to about 1.5 h; deadline 6 h. Memory: one 3 GB container at a time: `memory_gb` 4.

## Repro drafts (`repro/`, not posted; only for clusters not filed)

`RangeAggWarmup.java` (1c: SQL and openCypher range aggregates, per-call time by call window, answers checked against the no-index query) and `SqlPointLookupCold.java` (2: point lookup from the first call of the JVM, windows 1-30, 31-300, 301-3000, rest; every row checked). Keep them only if the warm reruns show a real difference. `run_repro.sh` ran them functionally on A and B, JDK 25 and 21, cores 12-15, nice 19, real filesystem: all ok (`run_repro.log`, `out/`), no timing claim.

## Harness audit

`uv run --no-project python -I audit_sweep.py ../regression-sweep-1527488fb5-laptop-20261201-full/ab`: in all 17 sets every run header is identical between A and B except the engine stamp (probe sha256, image `83f4a7fc27df`, flags, arguments, cap, cpuset 6-7, nice 0), the stamps name the two commits, the probe files still hash as recorded, and answers agree on every answer-bearing line. `CypherPointLookupParams` prints no answer check.
