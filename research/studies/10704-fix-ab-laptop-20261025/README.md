<!-- REMOVE WHEN: the upstream PR for #10704 (https://github.com/ArcadeData/arcadedb/pull/10744) is merged or withdrawn and the numbers are in it. Then `git worktree remove ~/build-scratch/wt-uf-*` and delete ~/build-scratch/uf-lib. -->
# A/B for the #10704 fix: LSM_VECTOR default search beam (prepared 2026-10-25, nothing timed yet)

What: with no `efSearch` on the query or in the index metadata, `LSMVectorIndex.searchNeighbors` uses a beam of `max(k, 100)` below 10,000 vectors in the graph and `max(2k, 20)` from there (upstream main c5dc1111cc, 2026-10-25, two sites: the ungrouped search and the grouped one). Issue ArcadeData/arcadedb#10704: SIFT 100k recall@10 0.929 at the default against 0.998 at a beam of 100; e2 (64-d random, 50k) 0.36-0.38 and e2_500k 0.13. The change is a DEFAULT, a design call for the maintainers, so the PR asks and shows this table; it does not assert. Branch `up-fix-10704` in `~/build-scratch/wt-up-10704` (commit in `pairs.txt`): the floor 20 becomes 100 (`DEFAULT_SEARCH_BEAM_FLOOR`), the growth `2k` for a large `k` stays, so a query with `k >= 50` is unchanged.

## Arms and program
A = upstream main `c5dc1111cc`, B = main + the commit (`pairs.txt`, one pair `fix`). Libraries: `build.sh` (engine jar replaced in a copy of `jars-66e6cadca0/arcadedb-lib`, same lineage), built by `run_ab.sh` through `tools/quiet_build.sh` when missing. Program `VecDefaultBeam.java` (`100000 300`): first 100,000 rows of `sift_train` (128-d, EUCLIDEAN), default `CREATE INDEX ... LSM_VECTOR` metadata but `dimensions` and `similarity`, 300 `sift_test` queries, truth by exact L2 in the program. One warm-up pass (the first default query builds the graph), then one measured pass of 300 queries, for the plain `vectorNeighbors(idx, q, 10)` and for the same with a fourth argument 100. JDK 25 (compact object headers), container 3g / `-Xmx2g`, cores 6-7, `DATADIR` = `~/bench-data/dense1m`.

## Figures
| line | what | ab.py figure | expected (a model from the e2 sweep, not a promise) |
|---|---|---|---|
| `default beam (no efSearch) p50 X ms` | the headline: the plain query | yes | B/A about 1.5-2.5 (e2: 0.7 -> 1.3 ms at 50k, 0.9 -> 1.9 ms at 500k) |
| `beam of 100 (efSearch 100) p50 X ms` | control: both arms run an explicit beam of 100 | yes | B/A 0.95-1.05 |
| `recall@10` on both lines | recall against exact L2 | no (`summ.py` prints it) | A about 0.93 default / 0.998 beam 100 (the issue's table); B default = B beam 100 |

## Rule (written before any run)
- A round pair is clean per `tools/ab.py --noise` (thermal, collision, throttle checks as every laptop study). Run ABBA, round 0 dropped, rounds 0..12 then +2 until the headline has >= 10 clean pairs, at most 20. Fewer than 10 clean pairs or a CI wider than 0.10 on the headline: rerun (`OUT=ab2`), never report.
- Valid only if the control line has B/A inside [0.95, 1.05] (otherwise the arms differ by something other than the default) and `recall@10` of B default equals B beam 100 within 0.002 (the default IS the beam of 100 for k = 10).
- Then the PR quotes, for SIFT 100k: recall@10 A and B, p50 A and B, the headline ratio with its bootstrap CI. It states the trade-off as measured and asks whether the maintainers want the floor at 100, at another value, or the old default. No threshold decides whether to open the PR: the user decides after reading the numbers. Only if the headline ratio is above 3.0 does the PR text say so first and ask for a different floor.
- Not claimed: anything about other data, other `k`, filtered or grouped searches (the grouped site is changed the same way and covered by the engine tests only), or the server.

## How to run
Queue line: `10704-fix-ab-laptop-20261025 OUT=ab` (`run_ab.sh`, resumable, exit 75 = paused). By hand: `cd` here, `NIGHT_DEADLINE=$(( $(date +%s) + 8*3600 )) bash run_ab.sh > run.log 2>&1`. Untimed dry run (plumbing only, no timing claim): `NIGHT_DRY=1 CORES=14-15 NROUNDS=1 MAXR=1 NIGHT_LOCK=$HOME/build-scratch/uf-dry.lock OUT=$PWD/dry bash run_ab.sh`. Output: `ab/{old,new}.K.{txt,meta,raw}`, `ab/ab-verdicts.log` (ab.py per figure), `ab/summary.txt` (recall and the unit-less lines), `ab/ab.txt`, `ab/jars.sha`, `ab/arms.info`.

## Estimates (a model)
A run is the load of 100k vectors and the graph build (about 1-2 min), the truth (a few seconds), four passes of 300 queries; a round about 4-6 min, 14 rounds about 1-1.5 h, plus the two builds (about 10-20 min, once, if the libraries are not there yet).

## ab result (2026-10-26 00:33 KST, NOT reportable: rerun as ab2 by the rule)
12 clean pairs. Headline (default beam) B/A 2.453 [2.314, 2.524]: CI 0.21 wide > 0.10, so the rule says rerun (`OUT=ab2`, queued next), never report. Validity checks pass: control (efSearch 100) 0.976 [0.953, 1.009] inside [0.95, 1.05]; recall@10 of B default 0.9973 = B beam 100 0.9973. (Medians for the record of the rerun only: default p50 A 0.3085 ms, B 0.7575 ms; recall@10 A 0.9347, B 0.9973; control p50 0.698 / 0.686 ms. From `summ.py ab`.)
Note for after ab2: an absolute width of 0.10 is about 4% of a ratio near 2.45, much stricter than for the ratios near 1 the laptop rules were written for; if ab2 is again wider than 0.10 with the same ratio, the user decides what to do with the two replicates (the rule leaves the PR decision to the user anyway).

## ab2 result and the upstream PR (2026-10-26)
ab2 (rerun by the rule, 12 pairs, 10 clean): table below, generated from `ab2/summary.txt` and `ab2/ab-verdicts.log` by the PR-body script. In `summary.txt` the masked lines read `p<N> <N> ms recall@<N> <N>`: number 2 is the p50 latency in ms and number 4 is recall@10 (the figures 0.3165 and 0.7535 are milliseconds, not a recall@50). The headline CI is 0.17 wide (> 0.10), the same ratio as `ab` (2.453), so the user decided (2026-10-26) to open the PR anyway. PR https://github.com/ArcadeData/arcadedb/pull/10744 (head f8b2aba8ee on `tae898:fix-10704-default-search-beam`, rebased on upstream main 888b83c926, fix + `Issue10704DefaultSearchBeamTest`; the PR body carries this table, the machine and the trade-off, and offers the maintainers a smaller floor or the old default). No DBBench lane line: the result is not on a lane page.

| figure | A (main) | B (this PR) | B/A, median of per-round ratios [95% CI] |
|---|---:|---:|---|
| default beam (no `efSearch`): recall@10 | 0.9347 | 0.9973 | |
| default beam (no `efSearch`): p50 latency per query, ms | 0.3165 | 0.7535 | 2.432 [2.324, 2.498] |
| explicit `efSearch` 100: recall@10 | 0.9973 | 0.9973 | |
| explicit `efSearch` 100: p50 latency per query, ms | 0.7135 | 0.693 | 0.972 [0.912, 1.029] (no detectable difference) |
