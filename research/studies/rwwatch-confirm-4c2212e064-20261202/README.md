<!-- REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. -->
# Warm confirmation of the new figures of the 4c2212e064 sweep (2026-12-02)

From `../regression-sweep-4c2212e064-laptop-20261201-full/SUMMARY.md` (A = 26.11.1 `0f3bb2238c`, B = main `4c2212e064`). Queued as one job, any OUT label (`main`). Under 1 h of timed running: it stops 3600 s after it takes the lock and never runs past 2026-12-02 08:05 KST (the laptop owner needs the machine from about 08:10), scores what it has, and exits 0 (`STOPPED.txt`).

## What is new against the previous sweep (read before the run)

Between the previous sweep's B (`1527488fb5`) and `4c2212e064` there are 24 commits and 27 files under `engine/src/main`.

| figure (ratio B / A) | previous sweep | what the 24 commits touch on its path | here |
|---|---|---|---|
| vector search top-10 p50, 1.088 | 1.036 | nothing for a Euclidean search (`VectorUtils` changes cosine only; `LSMVectorIndex`, `SQLFunctionVectorNeighbors` unchanged; jvector 4.0.2 in every arm). The hierarchy default (#12616, in A..B since before the previous sweep) changes the graph being searched | `v-*` |
| SQL filter count (scan), 1.065 | 0.948 | nothing (`CreateEdgesStep`, `ContainsCondition` are the only SQL executor changes) | `s-*` |
| lsqbq4q7 jdk21 q7 view, min, 1.141 | flat | `CypherOptimizer` path-variable check (planning only) | `l-total` |
| index API, first key past a bound, jdk25 1.167 | 1.100 (flat) | nothing under the LSM index | not run: dropped by reading (the same figure is 0.897 on jdk21, and 0.934 improved on jdk21 in the previous sweep; a p50 of 15 cold calls of about 60 us) |

## Stages, in priority order

| stage | ref, test | program | runs when |
|---|---|---|---|
| `v-total` | A, B | `WarmVectorProbe 20000 10000 2000`, JDK 25 | always |
| `v-aa` | A, A2 (same library) | the same | `v-total` is a REGRESSION |
| `v-flat` | A, B | the same with `flat` (`addHierarchy` false on both) | `v-total` is a REGRESSION |
| `v-range` | P `1527488fb5`, B | as `v-total` | `v-total` is a REGRESSION |
| `s-total` | A, B | `WarmScanProbe 500000 200 100`, JDK 25 | always |
| `s-aa` | A, A2 | the same | `s-total` is a REGRESSION |
| `l-total` | A, B | `LsqbQ4Q7 30000 200`, JDK 21 | always |

Each stage: ABBA, rounds 0..11 (round 0 dropped), then +2 until 10 clean pairs, cap 17. `-Xmx2g`, cap 3g, one fresh JVM per run.

## Rules, fixed before any timed run (`score_confirm.py`)

Classes as the sweep's: REGRESSION = 10 or more clean pairs, interval above 1, ratio 1.05 or more. Primary figure: `warm p50` (`v-*`, `s-*`); the `early` figure repeats the sweep's window and decides nothing.

| verdict | condition |
|---|---|
| DROPPED | the total stage's warm ratio is under 1.05 with 10 or more clean pairs |
| INVALID | the total is a REGRESSION and the A/A ratio is outside 0.97 to 1.03 |
| vector: NOT A FINDING (default change) | total REGRESSION, A/A good, `v-flat` under 1.05 |
| vector: CONFIRMED | total REGRESSION, A/A good, `v-flat` REGRESSION; `v-range` REGRESSION places part of it in the 24 commits |
| scan: CONFIRMED | total REGRESSION and A/A good |
| lsqb: DROPPED | q7 view median under 1.05 over 200 iterations (a minimum moving alone does not count) |
| NOT DECIDED | anything else, a stage cut by the stop time included |

## Arms and method

`arms.tsv`, `arms.lock`: the sweeps' own libraries (no new build; the CI and laptop builds were compared entry by entry in `../rwrange-bisect-20261201`). `run_ab.sh` and `score_confirm.py` are that kit's, changed as their headers say. `lanes_idle.py` unchanged.

## Result of `main` (2026-12-02 05:43 to 06:44 KST) and the follow-up `l2`

`main/SUMMARY.md`: vector search and the scan figure DROPPED (the sweep's early window reproduces, 1.085 for the vector search, and is gone after the warm-up, 1.016 and 0.980). The vector index build stays 1.092 (the hierarchy default). The LSQB q7 view median is 1.104 [1.028, 1.258], 10 pairs, JDK 21 (about 0.70 ms against 0.77 ms): REGRESSION by the class rule, NOT DECIDED by the rules above (no A/A).

Follow-up, added after that result (`OUT=l2`, 2700 s, stages `l-aa`, `l-rep`, `l-j25`, `l-range`; the rules are in `score_confirm.py`, written before the run): CONFIRMED needs `l-rep` (a second run of the same pair) and `l-total` both REGRESSION on the q7 view median and `l-aa` inside 0.97 to 1.03. `l-j25` (JDK 25) and `l-range` (1527488fb5 against 4c2212e064) only place it.
