# mini stage qMA04: regression sweep, main 2eed9d4a93 against 26.10.2 e5040d0339 (2026-10-22, collected 2026-10-23)

REMOVE WHEN: the 26.11.1 re-measure has superseded this sweep and anything real from it is filed. Nothing was posted anywhere.

## Method
- Stage qMA04 ran 2026-10-22 on mini (job sweep rc 0, 12:37 to 22:04 UTC). A = 26.10.2 (conf/oldsha e5040d03399113b4f12081692f556160a7a9f696), B = upstream main (conf/newsha 2eed9d4a933ec6d69f5b112d129d77f5b1e6db72, reports itself as 26.11.1-SNAPSHOT). 292 commits between them.
- Figure set of the 66e6cadca0 sweep (13 sets, JDK 25 with compact headers and JDK 21), heap 2g in 3g, cores 2,4, thermal gate 70 C, interleaved A B, round 0 dropped, adaptive rounds (N0 12, +2 until 10 clean pairs, max 22).
- Scored again on the laptop with tools/ab.py `--noise scratch/mini_noise.jsonl` (score.sh, same ab_jsonl.py/ab_stats.py as mini's ab_analyse.sh). Numbers match mini's own ab-verdicts.log except that today's ab.py prints an extra "collision check: unknown" line (the old noise samples carry no timed_trees) and the traceback line numbers differ.
- Classes by classify.py: REAL = >= 10 clean pairs, CI width <= 0.10, CI excludes 1. RERUN-sig = CI excludes 1 but wider than 0.10: indicated, not a finding. Everything else with < 10 pairs or a wide CI holding 1 is RERUN. No A/A ran in this stage (the mini A/A calibration is repros/mini-lanes-aa-20261022).
- Ratio = main / 26.10.2 (> 1: main slower). Files: verdicts/*.log (ab.py output), classes.md (every REAL / RERUN-sig figure), summary-tables.md (verdict counts per set), out/sweep (raw rounds), status-qMA04.txt.

## Figures per set (generated: classes.md)
| set | REAL slower | REAL faster | FLAT | RERUN-sig | RERUN | min clean pairs |
|---|---|---|---|---|---|---|
| cypherindexedcount jdk21 | 1 | 0 | 3 | 0 | 1 | 10 |
| cypherindexedcount jdk25 | 0 | 1 | 2 | 0 | 2 | 10 |
| cypherpointlookupparams jdk25 | 0 | 0 | 0 | 0 | 8 | 6 |
| gavlifecycle jdk25 | 0 | 2 | 4 | 5 | 55 | 0 (16 on the figures that exist; 2 figures: ab.py ZeroDivisionError on 0 ms values) |
| gavlsqbshape jdk25 | 0 | 0 | 0 | 0 | 12 | 8 |
| gavplancache jdk25 | 0 | 0 | 4 | 1 | 22 | 0 |
| lsqbq4q7 jdk21 (salvaged, see below) | 0 | 0 | 1 | 2 | 7 | 10 |
| lsqbq4q7 jdk25 | 0 | 0 | 0 | 1 | 9 | 10 |
| minmaxsql jdk21 | 1 | 0 | 2 | 1 | 14 | 10 |
| minmaxsql jdk25 | 2 | 0 | 2 | 2 | 12 | 10 |
| traversecost jdk25 | 3 | 0 | 5 | 0 | 1 | 11 |
| tsfieldpredicate jdk25 | 0 | 0 | 2 | 2 | 5 | 11 |
| tslastpoint jdk25 | 0 | 0 | 1 | 0 | 3 | 10 |

Lasting stage problem: the jdk21 lsqbq4q7 line in jobs/sweep_job.sh lacks `RUN1=$S/wrap.sh` (the jdk25 line has it), so the program printed `median_ms=` and ab.py found 0 figures on mini. canon.py (what wrap.sh runs) applied afterwards to a copy (out/sweep-salvage/) gives the 10-figure row above, verdicts/sw-lsqbq4q7-jdk21-canon.log; the sub-millisecond view figures there are wide, so none counts. Fix the line before any re-run.

## Correctness
Every run of every set ended `# exit 0` on both arms. The sets that record answers agree between arms: cypherindexedcount answers 1 / 777 / 993 identical in every round on both JDKs; gavlifecycle 255 of 255 `answer ok` lines and `SUMMARY all checks ok` on both arms; minmaxsql every `check ok` (240 and 304 lines both arms); traversecost `answers ok` on all 4 checked statements on both arms; tslastpoint timeseries and document answers equal; tsfieldpredicate row counts equal expected. TraverseCost's `SQL MATCH while, no where: differs 1530x (got 778 want 777)` is identical on both arms (not a change). Numbers in the answer lines were compared old against new after stripping timings.

## Regressions (REAL: main slower, >= 10 pairs, CI excludes 1, width <= 0.10)
| set | figure | pairs | ratio | CI | note |
|---|---|---|---|---|---|
| traversecost jdk25 | Cypher `[*1..4] count(DISTINCT b)` p50 | 11 | 1.351 | [1.330, 1.380] | 0.306 ms to 0.407 ms; one JDK only, no replicate set; the only large and tight one |
| traversecost jdk25 | SQL MATCH `while $depth < 4` p50 | 11 | 1.030 | [1.016, 1.041] | 0.943 to 0.973 ms (round 2) |
| traversecost jdk25 | SQL MATCH `maxDepth: 4` p50 | 11 | 1.033 | [1.012, 1.053] | same family; SQL traverse / BREADTH_FIRST and the API BFS are FLAT |
| minmaxsql jdk25 | count(*) WHERE a = x (SQL) | 10 | 1.041 | [1.007, 1.058] | jdk21: 1.078 [0.957, 1.197], so the direction repeats, size unclear |
| minmaxsql jdk25 | min(a) (SQL) | 10 | 1.033 | [1.007, 1.050] | jdk21: 1.010 [0.923, 1.066], not repeated |
| minmaxsql jdk21 | Cypher min(a) WHERE a > x | 10 | 1.098 | [1.071, 1.148] | jdk25: 1.006 [0.939, 1.108], does not repeat |
| cypherindexedcount jdk21 | cypher count a = $p | 10 | 1.100 | [1.040, 1.127] | jdk25: 0.976 [0.921, 1.018], does not repeat |

Only the traversecost Cypher variable-length figure is a firm finding for a re-measure; the 3 to 4 percent rows are small, and the three that fail to repeat on the other JDK need a replicate (rerun) before anyone calls them regressions.

Suspect commits (gh api compare e5040d0339...2eed9d4a93, filtered to the variable-length / MATCH code path):
- 107b1b2783 fix(#10147, #10149, #10159) (#10458): "ghost-aware variable-length hops"; GraphTraverser +146, BreadthFirstTraverser +63/-18, DepthFirstTraverser +14/-5 (the SQL MATCH while/maxDepth walkers). Prime suspect for both the Cypher and the SQL MATCH rows.
- 35e6b44ed2 fix(opencypher) (#10139, #10148, #10150, #10152): ghost-aware path component walk; VariableLengthDistinctEndpoints (the operator behind `count(DISTINCT b)` over `[*1..4]`) and AbstractPathProcedure.
- c835d683b9 (#10432): overlay and view-snapshot changes in MatchEdgeTraverser, MatchRelationshipStep, GAVExpandAll/Into; 890a7f4797 (#10457): MatchExecutionPlanner fused MATCH types and paths. Lower suspicion (traversecost has no view). Not bisected.
- No commit was bisected; the minmaxsql / cypherindexedcount rows (index seek paths) are not attributed.

## Improvements (REAL faster)
- cypherindexedcount jdk25 count a = x: 0.971 [0.946, 0.996] (3 percent; the $p twin on jdk25 is 0.976 [0.921, 1.018], the jdk21 twin is slower, so treat as noise-level).
- gavlifecycle jdk25 `OFF mutated after reopen` status figures: 0.946 [0.888, 0.973] and 0.927 [0.902, 0.975] (16 pairs; ms-scale lifecycle figures).
- RERUN-sig faster (CI wider than 0.10): gavlifecycle SYNCHRONOUS mutated READY figures 0.28 to 0.51 (16 pairs, CI 0.26 to 0.74; consistent with the intended #10212 commit-instead-of-rebuild change named in the earlier sweep), minmaxsql jdk25 Cypher min(a) 0.790 [0.667, 0.917], tsfieldpredicate jdk25 rows window+uu>90 0.616 [0.598, 0.840], lsqbq4q7 jdk25 q4_one_pattern 0.914 [0.880, 0.997].

## Rerun (never findings)
- Too few clean pairs: cypherpointlookupparams jdk25 (6, all 8 figures), gavlsqbshape jdk25 (8, all 12; two figures slower, 1.052 [1.001, 1.122] and 1.079 [1.020, 1.127], suggest a repeat of the earlier sweep's small slowdown), gavplancache jdk25 (9 of 27 figures 0 pairs: runs dropped by the thermal / throttle check), gavlifecycle jdk25 (36 of 66 figures 0 pairs, ms values too coarse).
- Wide CI and slower (RERUN-sig): gavplancache jdk25 query only after READY 1.167 [1.063, 1.781] (16 pairs; earlier sweep had 1.203 on the laptop), minmaxsql jdk25 SQL ORDER BY a LIMIT WHERE a > x 1.118 [1.052, 1.220], minmaxsql jdk21 SQL a ORDER BY a LIMIT 1.061 [1.002, 1.161], lsqbq4q7 jdk21 q7 (view) 1.582 [1.172, 2.056] (sub-ms).
- Stage defect: lsqbq4q7 jdk21 unparsed on mini (missing wrap.sh), salvaged above; rerun with the fixed line.
- Mini adds nothing on traversecost for JDK 21 (the sweep has it on JDK 25 only): a JDK 21 run of traversecost would be the replicate the one firm finding lacks.
- Sets with `clean pairs 0` in the stage log (gavlifecycle, gavplancache, lsqbq4q7 jdk21) are the log's minimum over figures, not the whole set; see the table.
