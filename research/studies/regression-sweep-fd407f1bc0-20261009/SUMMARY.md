# Regression sweep 2026-10-09: upstream main fd407f1bc0 against main d0b8c6e0d0

Result: no regression found. Every answer change is an intended upstream fix; every timing change is noise or an improvement. One small timing signal (Cypher index-answered count, about +4 to +17 percent on a 0.1 ms query) is recorded as a watch item: it did not hold up as a consistent effect in the steady-state minimal repro. Nothing was filed or posted, no draft issue was written.

## Builds and environment

- Base: main d0b8c6e0d0 (26.11.1-SNAPSHOT), CI jars in ~/build-scratch/sweep-d0b8c6e0d0/lib, image arcadedb-snap:sweep-d0b8c6e0d0-ci. Base outputs are the 2026-10-07 sweep's arm `main`, copied as out/**/*.base-<jdk>.* (out-extra probes too). The 5 client-jar repros that sweep skipped (BoltNodeId, Extra9010, Extra9010.bits20, PgMixedList, PgSchemalessPrepared) were re-run on the base here, because ~/build-scratch/hunt-proto/clientdeps/lib now exists.
- New: main fd407f1bc01cc6a555f406d616b813579f97f3dc, CI jars from run 37842207157 in ~/build-scratch/ci-37842207157/arcadedb-lib (85 jars, no ha-raft shaded jar), image arcadedb-snap:sweep-fd407f1bc0-ci (built from Dockerfile.image; kept as the next sweep's base). 226 upstream commits in between.
- JDKs: Temurin 25.0.4 with -XX:+UseCompactObjectHeaders, Temurin 21.0.12.
- Method: the 2026-10-07 scripts unchanged except: arms base/new, container and work-dir prefix sweep-fd40, helper scripts on cores 10-11 (containers still cores 6-7, one at a time, same memory gate), compare_sweep.py also normalizes LSMTreeIndex `threadId=N` log ids and takes SWEEP_OUT=out-extra, timing A/B now goes through tools/ab.py (ab_run.sh writes a .meta sidecar per run with t0/t1, pkg_c and the core 6-7 throttle delta; ab_jsonl.py + ab_analyse.sh feed ab.py with --noise ~/build-scratch/laptop_noise.jsonl). No run was skipped by the memory gate. Mini was not touched.

## Counts

| | JDK 25 | JDK 21 |
|---|---|---|
| repro runs compared | 253 | 253 |
| identical after normalization | 210 | 210 |
| differing (stdout or stderr) | 43 | 43 |

44 distinct repros differ (43 per JDK; VectorDiff.default differs in stderr only on 21). Classified: 4 intended fixes, 40 noise, 0 regressions. Exit codes are identical between arms for every run (503 exit 0, 12 exit 1 on both arms, RidLookupScaling JDK 21 exit 137 on both arms, killed by the 4g cgroup as before).

Probes (out-extra, compare-extra-raw.txt): 20 files, 19 identical; AggMatrix JDK 21 differs in the last digit of a parallel float mean (noise). NullEqMatrix plain/reopen/tx: 8694/8694/8316 questions, 0 mismatches, 0 exceptions on both JDKs. GraphBatchDiff digests identical to base (still exits 1 in the batchlight mode because the probe lacks a LIGHTWEIGHT edge type; harness, as in the last sweep).

## Answer changes: intended fixes

| repro | change | upstream |
|---|---|---|
| verify-8992-8995/Extra8992 (both JDKs) | `MATCH (a {id: 1})-[:!R*1..2]->(b)` threw "label expression ':!R' is not supported on a variable-length relationship yet"; now returns [3], which is correct for the graph (a-S->c, c-R->e excluded) | 77e39e0f2f, #9477 (#9117) |
| hunt-tx/DeleteRaceNotRetried (both JDKs) | READ_COMMITTED Cypher DELETE racing a concurrent delete: base failed on attempt 1 with CommandExecutionException; new retries and commits on attempt 2 | a1dff2af38 "retryable conflicts keep their type", PR #9502 |
| hunt-bindings-engine/DatetimeMicrosBefore1970 (both JDKs) | DateUtils.dateTime(..., ZonedDateTime) prints `...Z` instead of `...Z[UTC]`: same instant, zone is now ZoneOffset.UTC instead of ZoneId.of("UTC") | 436e2957de (`UTC_ZONE_ID = ZoneOffset.UTC`, stored datetime zone, #9321 group) |
| shipdate-index/ShipdateIndexScale (both JDKs) | same answers and plans; Q1 (GROUP BY) median about 1.7x faster with index and 2x without on JDK 21 (in-line timings, not normalized) | #9527 GROUP BY rewrite |

## Noise

| repro | what differs |
|---|---|
| AggParallel (3), DdlRace (4), CloseCost (3), MultiSelectorScaling, LockStress, RidLookupScaling, Sparse* (4), DmlPlan, SqlIndexStats, TraverseCost, Hop3Filtered, CypherPointLookupParams, GavPerEdgeAggregation, DollarParamIndex, WalFlushScope | timing, throughput, core-count columns, round lists, build stamp of a CI jar; all in range or faster |
| TpchFilter, AggMatrix | last digit of a float sum or mean |
| TsDiff, TsFirstPoint, VectorMissingAfterConcurrentLoad.compact | sample/record counts of time-bounded loads (0 missing) |
| VectorDiff.default/.ef100 | recall@10 trace moves by a few hundredths; graph-build close race message appears in a different form (same as every sweep) |
| BackupDiff, TsLastPointVsDocument, MongoBsonTypesDropped, DtNullRepro, PlannerRaw, CreatePropertyTypeCheck | backup timestamps, temp dir names, client ids, clock-relative durations, stack-trace line numbers |
| CypherWrites.api (stderr) | thread ids in sub-index log lines; JDK 21 base had the known 'Cannot flush page' close-race line, new does not |
| LimitInterruptClose b1, b16 (stderr) | number of interrupted-scan and "closed on read, reopen" log lines; answers "100 of 100 rounds clean" on all runs. b16 looked doubled (6 to 12-13); 3 more runs per arm (ab/limitinterrupt-b16-jdk25) give 2-14 on new and 4-14 on base, so noise |

## Timing

First-pass screen (timing-screen.txt, one run per arm, 1.3x on a figure above 5 ms): 68 flagged pairs. Faster on new and consistent with the merged perf work: TpchFilter (0.53 to 0.72 on every bucket/filter row, both JDKs), AggParallel SQL GROUP BY (0.56 on JDK 25), DdlCost SQL DDL (0.56 to 0.75 on JDK 25), HalloweenSmall.b (0.69, 0.76), ShipdateIndexScale Q1. Slower-looking candidates, each A/B'd interleaved on cores 6-7 with tools/ab.py (A = d0b8c6e0d0, B = fd407f1bc0, round 0 warm-up, noisy and temperature-mismatched rounds dropped):

| candidate | screen | A/B result |
|---|---|---|
| ParallelScanLimitStall, JDK 21 | median 1.26, 10 pages flagged | 21 pages no detectable difference, 2 too few clean pairs |
| CypherNestSoe, both JDKs | "pattern parentheses x100" 1.48 / 1.90 | no figure worse on either JDK (one figure B better on 21) |
| SqlNestGuard, JDK 21 | median 1.35 (0.92 on JDK 25) | N=16: no figure worse; one B better |
| MinMaxSql, JDK 21 | count BETWEEN index 1.58 | BETWEEN: no detectable difference |

Watch item, not a regression: the MinMaxSql A/B showed "Cypher count WHERE a = 777" (index-answered, p50 of calls 6-20 in a fresh JVM, about 0.10 ms) slower in all three runs: JDK 21 1.169 [1.042, 1.489], JDK 21 again 1.070 [1.010, 1.080], JDK 25 1.124 [1.010, 1.683]. In the second JDK 21 run "Cypher count WHERE a < 1000" was also 1.139 [1.008, 1.324] and the SQL count a = 777 1.090 [1.072, 1.379], while in the first run SQL max(a) was 0.611 (better). The steady-state minimal repro (src/CypherIndexedCount.java: 1M rows, 2000 calls per batch, median of 15 batches, about 16 us per call, N=16 rounds) did not reproduce a consistent effect: JDK 21 literal 1.042 [0.934, 1.120] but $p parameter 1.043 [1.024, 1.152]; JDK 25 literal 1.038 [1.001, 1.103] but parameter 0.994 [0.910, 1.067]; the SQL control 1.069 [0.966, 1.184] and 0.973 [0.945, 1.106]. The effect is at most a few microseconds, alternates between the literal and the parameter form, and touches the SQL control too, so it is not confirmed as an engine regression and was not bisected (PR #9502 changed Cypher count push-downs and would be the first suspect). Re-check it in the next sweep with the minimal repro.

## Files

chain.sh (sweep), ab-chain.sh, ab-chain2.sh, ab-chain3.sh (A/B rounds), ab_run.sh, ab_jsonl.py, ab_analyse.sh, compare_sweep.py, compare-raw.txt (with --list-same), compare-extra-raw.txt, timing_screen.py, timing-screen.txt, src/CypherIndexedCount.java, ab/*/ab-verdicts.log (tools/ab.py output per figure), out/, out-extra/, the logs. Scratch DBs (~/hunt-work/sweep-fd40) removed; no sweep containers left.
