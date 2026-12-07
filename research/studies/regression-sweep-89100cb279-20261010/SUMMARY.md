# Regression sweep 2026-10-10: upstream main 89100cb279 against main fd407f1bc0

REMOVE WHEN: the fix for ArcadeData/arcadedb#9652 is verified and the 26.11.1 re-measure has used a build after it; keep the logs until then, delete the directory with the scratch builds (jars-89100cb279 and the bisect jar dirs under ~/build-scratch).

Result: one small regression, found by timing and not by an answer change: Cypher queries answered from an index cost about 6 to 14 percent more per call (5 to 12 microseconds). It bisects to fe9fbc3f63, the first commit of #9601. Filed as ArcadeData/arcadedb#9652 (body: ISSUE-9652-body.md, numbers checked with tools/numcheck.py against ab/*/ab-verdicts.log and the raw files). Every answer change is an intended upstream fix, and the new repros (GavLifecycle, VectorReopenCost, CrashLifecycle) found no wrong answer and no lost commit.

Builds: base fd407f1bc0 (CI run 37842207157), new 89100cb279 (CI run 38010581569, jars ~/build-scratch/jars-89100cb279), 140 upstream commits between (upstream-commits.txt). JDK 25 (compact object headers) and JDK 21. Method: tools/ab.py with the noise file, GATE_C=65, cores 6-7, arms interleaved.

## Answer changes (all intended)
- Gremlin map shape (#9585), IndexScanMatrix BigDecimal bound (#9570), BackupDiff hash index file v2 to v3 (#9538, an on-disk format bump: release-note line when 26.11.1 is written up).
- GavLsqbShape served no to yes (#9534), GavAsyncReopen restored view used (#9570), GavPlanCache (#9594), SelfLoopStar undirected self loop counted once (#9571), LsqbQ4Q7 about 3x faster (#9541).

## Closed watch item
"MinMaxSql indexed Cypher count slower, suspect #9502": not reproduced on its original pair; #9502 is not a cause. The signal seen now has a different origin (#9601, #9652).

## Open watch items (details in the ab logs)
- GavLsqbShape gav+msg view-on times bimodal on the new build only.
- GavAsyncReopen no-view 2-hop looked slower on the new build, but the isolated ExpandCount probe shows no difference.
- LsqbQ4Q7 view-on q4 median worse on JDK 25 with a wide interval.
- Hop3Filtered on JDK 21 was not A/B'd (profile jitter).

Files: ab/ (per-repro raw files and verdict logs), compare-raw.txt, timing-screen.txt, ab-verdicts-summary.txt, scripts (chain*.sh, ab-*.sh, ab_run.sh, ab_stats.py, canon.py, compare_sweep.py, timing_screen.py), src/ (probes).
