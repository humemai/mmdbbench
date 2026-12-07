<!-- REMOVE WHEN: the 26.12.1 pre-release regression triage is closed (the range query slowdown filed or dropped). -->
# Timed bisect of the indexed range query slowdown, 0f3bb2238c..1527488fb5 (2026-12-01)

Confirmed in `../rwbisect-1527488fb5-20261201` (A = 26.11.1 `0f3bb2238c`, B = main `1527488fb5`, `main/SUMMARY.md`): SQL `min(a) WHERE a > N` 1.821, `max(a) WHERE a < N` 1.282, `ORDER BY a LIMIT N WHERE a > N` 1.324 and 1.339, Cypher `max(a) WHERE a < N` 1.222. Code reading: `../regression-sweep-1527488fb5-laptop-20261201-full/ROOT-CAUSE.md` section 1c. Cypher `count(*)` over a range is upstream #13761 (`cbd7860f44`) and is not bisected here.

## Run order: the long-warm stage first, the bisect only if it holds

| queue with `out` | stages | when |
|---|---|---|
| `warm` | `w0-longwarm` | first |
| `bisect` | the ten pairs below | only if the verdict says the gap survives |
| `main` (any other label) | all eleven, `w0-longwarm` first | one job, no decision point |

`run_ab.sh` picks the stages by the OUT label (`RWB_STAGES` overrides).

### w0-longwarm: does the gap survive warm-up?

A `0f3bb2238c` against B `1527488fb5`, `LongWarmRange.java 1000000 20000 2000`: the five confirmed range statements, Cypher `min(a) WHERE a > N`, and SQL and Cypher `min(a)`, `max(a)` without a predicate, in `MinMaxSqlWarm.java`'s order, schema, and data. Each statement runs 22,000 times in turn; two p50 per statement: `early` (executions 1,000 to 1,999) and `warm` (20,000 to 21,999). Rounds 0..12, then +2 until 10 clean pairs, cap 16. The statements without a predicate for ORDER BY LIMIT do not exist in the original program and were not added.

Read `warm/SUMMARY.md`, "Long warm-up". The rule, fixed in `score_bisect.py` before any run, over the `warm` column of the five confirmed statements:

| verdict printed | condition | then |
|---|---|---|
| does NOT survive | all five below 1.05 with 10 or more clean pairs | do not queue the bisect; rewrite or drop the issue draft |
| SURVIVES (names the statements) | at least one REGRESSION (10 or more clean pairs, CI above 1, ratio 1.05 or more) | queue `bisect` |
| NOT DECIDED | neither | read the intervals; rerun `warm` under a new label with `RWB_STAGES=w0-longwarm`, or decide by hand |

- The `early` column is a second reading: this program runs fewer statements before each one than the confirmed study. If `early` is already near 1.0, the confirmed gap depends on what ran before in the JVM, and the bisect stages (which keep the full program) measure that.
- If the gap survives but is much smaller warm than early, the bisect still times the early window (executions 1,000 to 1,999 of `MinMaxSqlWarm.java`): confirm the step it finds with `w0`'s program on that pair before naming a commit.

## Bisect: what each stage decides

Positions are first-parent commits after A (1166 up to B). The ten pairs chain A to B with no gap, so a step that none of the candidates holds shows in a segment stage.

| order | stage | ref -> test | positions | holds |
|---|---|---|---|---|
| 1 | `c1-8b2d` | `d45de052ab` -> `6f3b03ac0f` | 854 -> 859 | `8b2d3fcc1c` (#13060), aggregate plans kept in the plan cache |
| 2 | `c2-e360-e108` | `d4d87aa564` -> `e1084c0cb4` | 800 -> 810 | `e3604f2c0b` (#12700) and `e1084c0cb4` (#12814), 8 commits between |
| 3 | `c3-680b` | `84001eb123` -> `680b97b665` | 965 -> 967 | `680b97b665` (#12948); 966 touches nothing under `engine/` |
| 4 | `c4-dbcc` | `85b0ce0368` -> `dbcc4532fe` | 604 -> 605 | `dbcc4532fe` (#12306) alone |
| 5 | `g1-A-e82` | `0f3bb2238c` -> `0e82385d13` | 0 -> 304 | includes `242b032c55` (#11936) |
| 6 | `g2-e82-p604` | `0e82385d13` -> `85b0ce0368` | 304 -> 604 | includes `7d8f124cb4` (#13187) and `cbd7860f44` (#11880) |
| 7 | `g3-605-p800` | `dbcc4532fe` -> `d4d87aa564` | 605 -> 800 | segment |
| 8 | `g4-810-854` | `e1084c0cb4` -> `d45de052ab` | 810 -> 854 | segment |
| 9 | `g5-859-965` | `6f3b03ac0f` -> `84001eb123` | 859 -> 965 | segment |
| 10 | `g6-967-B` | `680b97b665` -> `1527488fb5` | 967 -> 1166 | segment |

Why `c1-8b2d` spans five commits: upstream main did not compile from `ab2d78e876` (855, #13445) until `6f3b03ac0f` (859, #13483), so `8b2d3fcc1c` and its parent cannot be built as they are (CI run 46589882436, `ArcadePageVectorValues.java:367`). The other four in the pair are #13445 (vector search; its `TransactionContext` change only adds a method), #13153 (vector), a CI change, and the compile fix (vector).

## Controls

- `g2-e82-p604` holds `cbd7860f44`, so "Cypher count WHERE a < N" should show about the filed step (1.51 over A..B) there.
- SQL `min(a)` without a predicate (0.55 over A..B) is expected to improve in `c1-8b2d` (inferred from #13060, not timed before).

If these do not show where expected, read the study with suspicion.

## Arms and jars

`arms.tsv` (commit, library), `arms.lock` (engine jar sha256 of every arm). Every library is `~/build-scratch/jars-964f2838e1/arcadedb-lib` with only the engine jar replaced. Four are the sweeps' laptop builds in `~/build-scratch/tb-lib` (A, `0e82385d13`, `84001eb123`, B); seven are in `~/build-scratch/rwrange/lib`, built on CI and downloaded to `~/build-scratch/rwrange/ci/engine-<commit>/` (jar, `SHA256`, `COMMIT`, `JAVA`).

- CI: `ci/rwrange-jars.yml` on the throwaway branch `tmp/rwrange-jars-20261201` of `humemai/arcadedb` (deleted). Runs 46589882436 (six jars used; the two jobs at 855 and 856 failed to compile) and 46590559431 (854 and 859). Same Maven image digest as the laptop's `maven:3.9-eclipse-temurin-21` (Temurin 21.0.12.1), same Maven arguments as the sweep's `build.sh`.
- Comparability, checked: the CI jar of `84001eb123` and the laptop library's jar of the same commit have 4544 entries each (4536 classes) and no entry differs by CRC.
- `build_arms.sh` assembles the libraries from the downloaded artifacts and rewrites `arms.lock`.

## Method

The bisect stages are `../rwbisect-1527488fb5-20261201`'s stage `minmaxsql-warm`: its `MinMaxSqlWarm.java` (`1000000 2000`), `run1.sh`, JDK 25, `-Xmx2g`, cap 3g, ABBA, rounds 0..12 (round 0 dropped), then +2 until 10 clean pairs, cap 22; ab.py with the laptop noise file and score.py's classes. `w0-longwarm` differs only in the program, its arguments, and its cap of 16 rounds. `lanes_idle.py` is that kit's; `run_ab.sh` is that kit's plus the choice of stages by OUT label (and a `stages` line in `env.txt`). `score_bisect.py` differs in nothing of the scoring: unchanged stages are not re-scored (ten stages would otherwise re-read the noise file about 55 stage-times), and `SUMMARY.md` starts with the long-warm table and verdict and the table "Where the steps are".

Guard: lane of 2 cpus (exit 5), `laptop-timed.lock` exclusive (exit 6 after 30 min), `lanes_idle.py` (exit 6), `SHA256SUMS` and `arms.lock` (exit 2), throttle counters. Exit 75 at the 6 h deadline (resumable), 1 after 3 failed tries of one run (earlier stages stay scored).

Hours (models; the base is the confirmed study's minmaxsql stage, 12.9 min from its first line to the next stage's): `warm` typical about 15 min, about 20 min at 16 rounds (its run time is estimated, not measured); `bisect` (ten stages) typical about 2.3 h, about 3.8 h with every stage at 22 rounds; deadline 6 h each. Memory: one 3 GB container at a time, `memory_gb` 4. `SUMMARY.md` is rewritten after every stage, so the four candidate stages can be read about 55 min into `bisect`.

## Checks run, and not run

- NOT run: a dry run with the JVM. `laptop-timed.lock` was held by a timed study when the kit was prepared. None of the seven new jars has been executed, and `LongWarmRange.java` has been neither compiled nor run (a compile error would end `warm` with exit 1 after three tries of the first run, a few minutes in).
- Ran, no JVM: `RWB_DRY=1 RWB_DRY_CORES=14-15 RWB_ROUNDS=-1 OUT=<scratch>/{warm,bisect,main} bash ./run_ab.sh` (zero rounds): exit 0 each, `SHA256SUMS` and the pins of the arms used pass, and the labels picked 1, 10, and 11 stages. `check/` holds the first such check, from before `w0` existed.
- Scorer: on the confirmed study's A and B runs linked as one stage (with the noise lines of that run's window only) it prints the confirmed ratios (1.821, 1.282, 1.324, 1.339, 1.222, count 1.514, min(a) 0.550). The long-warm table was tried on made-up `w0` lines built from the same runs; only its SURVIVES branch was exercised.
- `bash -n` on both scripts, compile and pyflakes on the scorer.
- Optional, while no study holds the lock: `flock -s -w 600 ~/build-scratch/laptop-timed.lock env RWB_DRY=1 RWB_DRY_CORES=14-15 RWB_ROUNDS=0 OUT=dry bash ./run_ab.sh` runs both arms of every stage once (about 10 min). `RWB_DRY=1` skips the lock inside the script, so the outer `flock -s` is what keeps it away from a timed study.

## Limits and round 2

- A pair shows a step of 1.05 or more only; several smaller steps can add up to the total without any stage classed REGRESSION. Read the product column and the point ratios.
- The figures are executions 1,000 to 1,999 of each statement, in program order in one JVM, so a step can come from what warmed the JVM earlier in the run (#13060 changes that for the aggregate statements). An earlier run warmed with 20,000 calls (`../regr-confirm-7b587f73bf-20261129/steady-sql-jdk25.score.txt`: 200,000 vertices, 5 pairs, too few for a verdict, ratios of medians against 26.11.1 on SQL min, max, and ORDER BY LIMIT) showed 1.06, 1.05, 0.90 at `7b587f73bf` and 1.08, 1.08, 0.89 at `185333f068`.
- Round 2: put the midpoints of the segment (or the commits inside `c1-8b2d` / `c2-e360-e108`) into `ci/rwrange-jars.yml` on a new temporary branch, download, add arms and stages, run `build_arms.sh`, rewrite `SHA256SUMS`, commit.

## Upstream draft

`ISSUE-DRAFT.md` (not posted), written by `make_issue.py` from the confirmed study's files, with `repro/RangeQueryRepro.java` (not compiled or run; read the comment at the top of the draft).

## Closed 2026-12-01

The long warm-up run says the gap does not survive (rule in this file). No bisect, nothing filed upstream, issue draft dropped. Result: https://github.com/humemai/mmdbbench/issues/114#issuecomment-7304373050 . Parked: Cypher min(a) WHERE a > N still 1.073 warm; revisit on a release comparison or a user report.
