<!-- REMOVE WHEN: the commit is named on ArcadeData/arcadedb#13766 or the question is dropped. -->
# Timed bisect of the second SQL MATCH while:/maxDepth: slowdown, 8964e4f3ce..1527488fb5 (2026-12-01)

Promised on ArcadeData/arcadedb#13766 (comment 7302725363): name the commit behind a further 5 to 7 percent between `8964e4f3ce` (the #11503 merge, position 0) and `1527488fb5` (main 2026-11-30, position 1056). Measured before in `../rwbisect-1527488fb5-20261201` (`main/SUMMARY.md`, stage `traversecost-residual`): 1.066 [1.055, 1.117] `while:` with `where:`, 1.053 [1.038, 1.087] `maxDepth`, 1.057 [1.042, 1.072] `while:` without `where:`, JDK 25, 10 clean pairs. Tracked in humemai/mmdbbench#114. Nothing is posted upstream from this kit.

## Run

| order | queue | what |
|---|---|---|
| 1 | `OUT=smoke` | every arm's jar once on a small graph (loads, answers, same answers as position 0), one small A/A pair through `score.py` and `plan.py`; writes `smoke/PASS` |
| 2 | `OUT=main` | refuses (exit 2) unless `smoke/PASS` is a real (not dry) pass of this kit; then the stages `plan.py` asks for |

## Rules, fixed before any timed run (implemented in `plan.py`)

Primary figure: per run, the geometric mean of the three SQL MATCH p50. Ratio = test / ref per round (ABBA, round 0 dropped), median with `ab.py`'s bootstrap 95% interval, after its noise, throttle, and temperature drops. Every other figure (the three MATCH ones, both TRAVERSE orders, API BFS, Cypher) is reported and decides nothing.

| class | condition |
|---|---|
| WEAK | under 10 clean pairs, or a collision |
| STEP | ratio at least 1.025 and interval above 1 |
| SMALL | interval above 1, ratio under 1.025 |
| UNCLEAR | ratio at least 1.025, interval reaches 1 |
| FASTER / FLAT | ratio at most 1/1.025 with interval below 1 / everything else |

Why 1.025 and a combined figure: in the earlier study the combined per-round ratio had a standard deviation of its logarithm of 0.020 (0.017 to 0.028 for the single figures), so 10 to 13 pairs give about plus or minus 1.5 percent. The sweep's 1.05 would miss a total of 1.06 split in two. A true step near 1.03 can still read below 1.025.

Each stage: rounds 0..12, then +2 until the primary figure has 10 clean pairs, cap 22.

1. `aa` (A/A control): position 0 against the same library under a second label. Passes with 10 or more clean pairs and a ratio in 0.98 to 1.02. Otherwise STOP, INVALID.
2. `total`: position 0 against 1056. Must be STEP. Otherwise STOP, not reproduced.
3. Phase 1, `stages.tsv` in order: candidates `c1`..`c5` first, then segments `g1`..`g5`; together they chain 0..1056 without a gap. Phase 1 ends early once the STEP pairs' product leaves less than 1.025 of the total unexplained. No STEP and no UNCLEAR pair: STOP, spread in small steps, name no commit.
4. Phase 2: each STEP pair (largest ratio first), then each UNCLEAR pair, is split at the pre-built position nearest its middle (`s-LO-HI`). The left half is timed; if it is a STEP it is split further, and the right half is timed only if the parent ratio divided by the left ratio is still 1.025 or more, or the left half is no STEP. Neither half a STEP: SPREAD over that span. No pre-built position inside: NARROWED to that span (round 2).
5. A one-commit STEP pair is run again with fresh JVMs (`confirm-LO-HI`). A commit is named only if the confirmation is also a STEP.
6. STOP when the confirmed commits leave less than 1.025 of the total unexplained, when `plan.py` has nothing left to ask, or when the budget of 4 h of timed running (`BUDGET_S=14400`, kept in `main/budget.used` across restarts) is spent. No stage starts with under 720 s left.

Answers that differ between the arms of a stage are flagged in `SUMMARY.md`; read them before believing that stage's timing.

Before anything is posted: the sentence names a commit only from a `COMMIT confirmed` line, quotes both runs' ratios (generated from `result.json`, not typed), and says "JDK 25, one laptop". If the confirmed commits give clearly less than the total, say that the rest is not pinned.

## Candidates

From `../regression-sweep-1527488fb5-laptop-20261201-full/ROOT-CAUSE.md` section 3 and `git log` of the path files (nothing here is timed yet):

- SQL condition path (`BinaryCondition`; every one of the three statements evaluates `$depth` comparisons): `07176037a6` #12721, `003d99bf50` #13530, `bc6bad6824` #12935.
- `OrBlock` lambda: `6fdbd3fb20` #11624, `c8e0bf9311` #12204.
- `1747c4d010` #12577 (`HeapEstimator`, TRAVERSE frontier). The upstream issue traced TRAVERSE breadth first to it; about 4 percent of MATCH may be shared with TRAVERSE depth first.
- MATCH hop code: `84001eb123` #12944, `31472c3a73` #12953, and `cd22988192` #12976 (OR planning).
- `705437d4fd` (heap estimate) and `fa358ab0f3` #13951 (`RidSet` pages; `DistinctExecutionStep` uses it). The upstream issue's table at `185333f068` (position 946, before both) already showed main above #11503 on the large graph, so these are less likely.

## Workload and method

`TraverseCost.java 200000 5 100` (the same bytes as `../adb13766-fix-20261201/` and the earlier residual stage), JDK 25 (`image25.lock`), `-Xmx2g`, compact object headers, container cap 3g, one fresh JVM per run, `run1.sh`, nice 0 on the lane's two cpus. `night_gate` (quiet and 65 C start gate) before every run. Guard as in `../rwrange-bisect-20261201/run_ab.sh`: lane of 2 cpus, `laptop-timed.lock` exclusive, `lanes_idle.py`, `SHA256SUMS`, `arms.lock`. `score.py` passes `ab.py` the tail of the laptop noise log that covers the stage. The loop counter fault found today in `../adb13766-fix-20261201/` (a helper overwriting `k`) does not apply: the helpers here declare their variables local and `score` is a separate process.

## Arms and jars

`arms.tsv`: 37 positions (and `p0000z`, the A/A label). 12 libraries are earlier laptop builds in `~/build-scratch/tb-lib`; 25 are CI builds in `~/build-scratch/rwmatch/lib`. `ci/rwmatch-jars.yml` ran on the throwaway branch `tmp/rwmatch-jars-20261201` of `humemai/arcadedb` (deleted after the download); it also rebuilds position 0 as a comparability check against the laptop jar (`jar-compare.txt`). `build_arms.sh` assembles the libraries (the sweep's template with only the engine jar replaced) and writes `arms.lock`.

Upstream main does not compile at positions 745 to 748; no arm is there.

## Round 2

After a NARROWED line: add the positions inside the span (commits that touch `engine/src/main`) to a new CI matrix and `arms.tsv`, run `build_arms.sh`, rewrite `SHA256SUMS`, commit, copy `main/` to `main-r2/`, delete `main-r2/budget.used`, queue `smoke` and then `main-r2`. Finished stages are reused.

## Hours (models)

Per run about 24 s with gates (earlier residual stage: 13 rounds in 10.4 min). `smoke`: about 0.15 h. `main`: a stage is about 0.18 h at 13 rounds and 0.3 h at 22; a clear single commit found by the first candidate takes about 8 stages (1.5 h), a step in a segment about 13 stages (2.3 h); cap 4 h. Memory: one 3 GB container at a time (`memory_gb` 4).

## Limits

- One JDK (25), one machine, one graph.
- Figures are timed after 10 warm-up passes inside one JVM that runs TRAVERSE first, so a step can come from what warmed the JVM.
- Several steps under 1.025 each end as SPREAD, with no commit.

## Checks run, and not run

- `build_arms.sh`: 25 libraries assembled, `arms.lock` written for 38 arms. The CI jar and the laptop jar of position 0 differ in no entry by CRC (`jar-compare.txt`). CI run 46653423993: 26 of 26 jobs passed.
- `test_plan.py STUDY_DIR TMP_DIR` (made-up results, `checks/plan-rules.txt`): one exact commit, a step inside a segment, two steps, a spread total, no total, a bad A/A each end as the rules say.
- Dry smoke with the JVM on cores 14-15, three arms (positions 0, 0 again, 1056): passed, answers equal. Its small A/A pair has 0 clean pairs, every drop being OTHER-BENCH, as expected off the timed cores (`checks/local-checks.txt`).
- Whole main loop and the budget stop with a stub in place of `run1.sh` (no JVM): a made-up step at position 767 ends as `COMMIT confirmed`. The `cd .../tools` message in that log comes from the stub copy, which has no `tools/` folder.
- `bash -n` on both scripts, compile and pyflakes on `plan.py` and `score.py`.
- NOT run locally: the other 35 arms (the queued `smoke` runs every one), and nothing was timed.
