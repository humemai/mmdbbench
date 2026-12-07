## Builds
- O: version = 26.11.1-SNAPSHOT buildNumber = af98f365287d338db9c5db5f622fcf0fd382c344
- N: version = 26.11.1-SNAPSHOT buildNumber = a77e4fef377f96626b10b04c93657b1f5db7dd14
- 89100cb279 (second reference for the timing figures the previous sweep found slower than it): version = 26.11.1-SNAPSHOT buildNumber = 89100cb27993697ea722ed47034885939da79ca3
- upstream commits between O and N: 344 (upstream-commits.txt)

## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)
- compare_sweep.py TOTAL {'SAME': 996, 'DIFFERS': 164, 'NEWMISSING': 20}; outputs in out/, full diff in compare-raw.txt; O = the previous sweep's outputs of af98f36528 (same scripts, same settings, read in place)
- N outputs written: 595 files (.txt) under out/

| class | files | reason |
|---|---|---|
| better-unexplained | 8 | N has 10 BAD of 266 checks, O 19 of 267: the 9 'din differs after reopen' lines are gone, the other 10 BAD lines are the same on both builds; no commit text names it |
| intended | 2 | #9716/#9746 (7e0b9787ed): both layers counted in one compaction read-lock window; N shows 0 queries above, 0 went down |
| intended | 2 | #9721 (a2abc0eb0a): an absent integral sample is null, not 0 (the oracle's model holds 0); TsFresh9721 (null written as 0) has 0 BAD on N in matrix, big, conc, edge, empty (list-h) |
| intended-side-effect | 2 | e4b7c19981 (#9810): same Map recursion; nodes and relationships of a path inside a map render as RIDs, as they already did inside a list and at top level (targeted-i/JsonNested); the commit text does not mention this consequence |
| new-program | 9 | follow-up and list-h / chain-i programs, read by make_summary.py sections, not as output compares |
| new-program | 32 | list-g programs, O against N by targeted_summary.py, not a compare of outputs |
| noise | 4 | 3 reruns per arm of the ef100 case: the SEVER line and recall 0.991 or 0.995 occur on both builds |
| noise | 6 | HNSW recall and a SEVER line from a graph build racing a close: nondeterministic, see out/rerun (3 runs per arm) |
| noise | 4 | log lines of interrupted parallel scans (counts differ per run) |
| noise | 4 | lookup rates (N ran on cores 14-15, O on 6-7) and exit 137 on O JDK 21 against exit 0 on N |
| noise | 7 | number of records / samples loaded by a time-bounded writer |
| noise | 2 | number of records loaded by a time-bounded writer (and commits); own-vector misses 0 in every run |
| noise | 2 | stack-trace line number of DocumentValidator.throwValidationException moved (#9808 adds code above it) |
| noise | 2 | stack-trace line numbers of SelectExecutionPlanner moved by two lines |
| noise | 4 | the header line states that the setting exists on N and not on O; all ANS digests equal |
| noise | 16 | timestamps, file ids, temp paths, client ids, build timestamps |
| noise | 45 | timings, rates, core counts and counts of operations done in a fixed time |

Differences matching no rule (UNEXPLAINED unless SUMMARY-head.md says otherwise):

- cypher-writes/CypherWrites.api-grow.base-21.stderr
- hunt-gremlin-20261004/Repro7b.base-21.txt
- hunt-gremlin-20261004/Repro7b.base-25.txt
- verify-9158-20261004/CypherNestSoe.base-21.txt
- verify-9158-20261004/CypherNestSoe.base-25.txt
- verify-9219-9223-20261005/NullAdjacent.base-21.txt
- verify-9219-9223-20261005/NullAdjacent.base-25.txt
- verify-9219-9223-20261005/NullArgs.base-21.stderr
- verify-9219-9223-20261005/NullArgs.base-21.txt
- verify-9219-9223-20261005/NullArgs.base-25.stderr
- verify-9219-9223-20261005/NullArgs.base-25.txt
- verify-batch3-20261004/Extra9065.base-21.stderr
- verify-batch3-20261004/Extra9065.base-25.stderr

Files of the intended and side-effect classes:

- better-unexplained: fresh-hunt/GavFresh, fresh-hunt/GavFresh.3000
- intended: fresh-hunt/CountDuringCompaction
- intended: fresh-hunt/TsFresh, fresh-hunt/TsFresh.conc
- intended-side-effect: hunt-mongo2-20261004/AlgoAstarWeight
- new-program: rerun/IndexVsScanDiff.r3, rerun/IndexVsScanDiff.r4, rerun/IndexVsScanDiff.r5, rerun/RidLookupScaling.big, rerun/TsFresh, targeted-i/JsonNested, ts-fresh-9721/TsFresh9721, ts-fresh-9721/TsFresh9721.conc
- new-program: targeted-g/BucketInsertRace.r1, targeted-g/BucketInsertRace.r2, targeted-g/GroupedNeighborsChurn.r1, targeted-g/GroupedNeighborsChurn.r2, targeted-g/GroupedNeighborsChurn.r3, targeted-g/GroupedNeighborsChurn.u1, targeted-g/GroupedNeighborsChurn.u2, targeted-g/GroupedNeighborsChurn.u3, targeted-g/IndexVsScanDiff.r1, targeted-g/IndexVsScanDiff.r2

Files classified noise whose changed lines still differ after all numbers and hex ids are stripped (noisecheck.py), checked by hand in SUMMARY-head.md:

```
backup-diff/BackupDiff.base-21.txt 9 11
backup-diff/BackupDiff.base-25.txt 8 10
hunt-crash-20261003/VectorMissingAfterConcurrentLoad.compact.base-21.stderr 1 0
hunt-crash-20261003/VectorMissingAfterConcurrentLoad.compact.base-21.txt 3 7
limit-interrupt-close/LimitInterruptClose.b1.base-21.stderr 2923 2796
limit-interrupt-close/LimitInterruptClose.b1.base-25.stderr 2532 2499
limit-interrupt-close/LimitInterruptClose.b16.base-21.stderr 352 200
limit-interrupt-close/LimitInterruptClose.b16.base-25.stderr 265 216
rerun/VectorDiff.ef100.r1.base-25.stderr 0 2
rerun/VectorDiff.ef100.r1.base-25.txt 5 3
rerun/VectorDiff.ef100.r3.base-25.stderr 2 0
rerun/VectorDiff.ef100.r3.base-25.txt 2 4
rid-lookup-scaling/LockStress.base-21.txt 1 1
rid-lookup-scaling/RidLookupScaling.base-21.stderr 2 0
rid-lookup-scaling/RidLookupScaling.base-21.txt 1 8
rid-lookup-scaling/RidLookupScaling.base-25.stderr 0 1
rid-lookup-scaling/RidLookupScaling.base-25.txt 8 1
shipdate-index/ShipdateIndexScale.base-21.txt 7 5
vector-diff/VectorDiff.default.base-25.stderr 0 2
vector-diff/VectorDiff.default.base-25.txt 1 0
vector-diff/VectorDiff.ef100.base-21.txt 1 2
vector-diff/VectorDiff.ef100.base-25.stderr 5 0
```

## Step 1 follow-ups: reruns of items the main pass left open
| run | build | JDK | exit | result |
|---|---|---|---|---|
| GroupedNeighborsChurn.u2 | O | 21 | 0 |  |
| IndexVsScanDiff.r3 | O | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r3 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r4 | O | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r4 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r5 | O | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r5 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| RidLookupScaling.big | O | 21 | 0 | 2 lookupByRID lines |
| RidLookupScaling.big | N | 21 | 0 | 2 lookupByRID lines |
| TsFresh | N | 25 | 0 | BAD 17283 of 89029 |
| VectorDiff.ef100.r1 | O | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r1 | N | 25 | 0 | SEVER line; 0.991 |
| VectorDiff.ef100.r2 | O | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r2 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r3 | O | 25 | 0 | SEVER line; 0.991 |
| VectorDiff.ef100.r3 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorMissing.compact.big | N | 21 | 0 | records 53555, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.big | N | 25 | 0 | records 71369, own-vector misses ['0', '0', '0'] |

## Step 3: targeted checks
### Existing targeted programs of the previous sweep (CypherAbsenceDiff, LiteralShapeDiff), summary lines
| program | build | JDK | summary line |
|---|---|---|---|
| CypherAbsenceDiff | N | 21 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| CypherAbsenceDiff | N | 25 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| LiteralShapeDiff.seed11 | N | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed11 | N | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed5 | N | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |
| LiteralShapeDiff.seed5 | N | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |

### GroupedNeighborsChurn (#9790 with #9633): grouped vector.neighbors / vector.sparseNeighbors, k=5 groups x 3, concurrent writer; SHORT = fewer than 15 rows
hot = the writer deletes the 30 nearest records of a hot query per commit plus 30 random; uniform = random deletes only (-Dhotdel=0). Pooled over the runs of the variant.

| variant | JDK | build | runs | dense probes | dense short | dense short ppm | ungrouped control probes | control short | sparse probes | sparse short | sparse short ppm | quiet short (dense+sparse) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hot | 25 | O | 3 | 11967 | 45 | 3760 | 4032 | 0 | 9024 | 20 | 2216 | 0 |
| hot | 25 | N | 3 | 11876 | 0 | 0 | 3998 | 0 | 9402 | 0 | 0 | 0 |
| hot | 21 | O | 3 | 11730 | 46 | 3921 | 3947 | 0 | 8522 | 16 | 1877 | 0 |
| hot | 21 | N | 3 | 11940 | 0 | 0 | 4045 | 0 | 8939 | 0 | 0 | 0 |
| uniform | 25 | O | 3 | 20854 | 31 | 1486 | 6924 | 0 | 12107 | 39 | 3221 | 0 |
| uniform | 25 | N | 3 | 21670 | 0 | 0 | 7234 | 0 | 11202 | 0 | 0 | 0 |
| uniform | 21 | O | 3 | 21395 | 20 | 934 | 7121 | 0 | 10294 | 39 | 3788 | 0 |
| uniform | 21 | N | 3 | 21347 | 0 | 0 | 7109 | 0 | 11166 | 0 | 0 | 0 |

### IndexVsScanDiff (#9742 #9695 #9794 #9811): the same 3000 rows in an indexed type A (LSM_TREE), H (HASH) and B (no index), 86 SQL / Cypher queries; MISMATCH = an indexed type answers differently from the scan

| JDK | build | run | queries | mismatches | lookupByKey under DDL: lookups | empty answers without exception | threw | other RESULT lines that differ from the O run |
|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | 86 | 0 | 4476910 | 0 | 2385360 | - |
| 25 | O | r2 | 86 | 0 | 4944476 | 0 | 2793702 | - |
| 25 | N | r1 | 86 | 0 | 4665814 | 0 | 2729782 | 0 |
| 25 | N | r2 | 86 | 0 | 4577463 | 0 | 2664541 | 0 |
| 21 | O | r1 | 86 | 0 | 4506247 | 0 | 2576021 | - |
| 21 | O | r2 | 86 | 0 | 4601375 | 0 | 2513438 | - |
| 21 | N | r1 | 86 | 0 | 5658647 | 0 | 3355433 | 0 |
| 21 | N | r2 | 86 | 0 | 4678347 | 0 | 2428944 | 0 |

### BucketInsertRace (#9694): 8 threads x 300 transactions into one bucket (One), two buckets (Two), db.async() (AsyncOne); lost / corrupt / duplicate are against the committed set, also after close and reopen

| JDK | build | run | phase | committed | lost | corrupt | duplicate | commit conflicts | pages | payload bytes per page |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 25 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 25 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 533 | 52757 |
| 25 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 533 | 52757 |
| 25 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | O | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 531 | 52956 |
| 25 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 531 | 52956 |
| 25 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 25 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 25 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 25 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 25 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 25 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 25 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 25 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 25 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 25 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 25 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 527 | 53358 |
| 21 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 527 | 53358 |
| 21 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 21 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 21 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r2 | One live | 43610 | 0 | 0 | 0 | 1 | 528 | 53257 |
| 21 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 21 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 535 | 52560 |
| 21 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 535 | 52560 |
| 21 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 526 | 53459 |
| 21 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 526 | 53459 |
| 21 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 529 | 53156 |
| 21 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 529 | 53156 |
| 21 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 529 | 53156 |
| 21 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 529 | 53156 |
| 21 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 530 | 53056 |
| 21 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 530 | 53056 |
| 21 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |


### TsFresh9721 (list-h): the fresh-hunt oracle with the LONG nulls written as 0 (the oracle's own model), BAD n of m
| configuration | O | N |
|---|---|---|
| default | BAD 0 of 90245 | exit 137, no BAD line (container memory cap) |
| big | BAD 0 of 19419 | BAD 0 of 19419 |
| conc | BAD 0 of 11522 | BAD 0 of 11690 |
| edge | BAD 0 of 45 | BAD 0 of 45 |
| empty | BAD 0 of 64 | BAD 0 of 64 |
| matrix | BAD 0 of 58257 | BAD 0 of 58257 |

### Time series upgrade check (TsUpgrade): a database written by O, opened by O and by N
- JDK 25: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 0 of 13; after-new-batches-mutable 0 of 13; after-compact 0 of 13; after-reopen 0 of 13
- JDK 21: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 0 of 13; after-new-batches-mutable 0 of 13; after-compact 0 of 13; after-reopen 0 of 13

### JsonNested: Result.toJSON() of nodes, edges and paths in maps and lists (lines that differ O against N)
- JDK 25: 3 of 7 lines differ
  - O `{"p":"(#1:0)-[#4:0]->(#1:1)"}`  N `{"p":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`
  - O `{"path":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`  N `{"path":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`
  - O `{"v":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`  N `{"v":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`
- JDK 21: 3 of 7 lines differ
  - O `{"p":"(#1:0)-[#4:0]->(#1:1)"}`  N `{"p":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`
  - O `{"path":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`  N `{"path":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`
  - O `{"v":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`  N `{"v":{"_type":"path","nodes":["#1:0","#1:1"],"relationships":["#4:0"],"length":1}}`

## Fresh-code hunt programs rerun on N (out/fresh-hunt; O = the previous sweep's outputs of af98f36528)
| program | build | JDK | result line |
|---|---|---|---|
| Bg2Pow53 | N | 21 | 0 of 16 statements differ from the document twin |
| Bg2Pow53 | N | 25 | 0 of 16 statements differ from the document twin |
| CountDuringCompaction | N | 21 | queries 37420, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
| CountDuringCompaction | N | 25 | queries 42550, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
| GavFresh.3000 | N | 21 | SUMMARY BAD 10 of 266 checks |
| GavFresh.3000 | N | 25 | SUMMARY BAD 10 of 266 checks |
| GavFresh | N | 21 | SUMMARY BAD 10 of 266 checks |
| GavFresh | N | 25 | SUMMARY BAD 10 of 266 checks |
| GroupByCce | N | 21 | 0 ok lines, 0 bad |
| GroupByCce | N | 25 | 0 ok lines, 0 bad |
| ReopenDin.OFF | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.OFF | N | 25 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 25 | 6 ok lines, 0 bad |
| TsFresh.big | N | 25 | BAD 3192 of 19419 |
| TsFresh.conc | N | 25 | BAD 4257 of 10856 |
| TsFresh.decimal | N | 25 | BAD 0 of 2 |
| TsFresh.edge | N | 25 | BAD 0 of 45 |
| TsFresh.empty | N | 25 | BAD 0 of 64 |
| TsFresh.matrix | N | 25 | BAD 9681 of 58257 |
| TsFresh | N | 25 | BAD 17344 of 89185 |

kill -9 harnesses (out/crash-hunt; GavCrash write/kill/verify per update mode and edge flavor, TsCrash), JDK 25: verify stdout 'BAD n' counts
| run | O | N |
|---|---|---|
| gavcrash-v1-ASYNCHRONOUS-light | BAD 0 | BAD 0 |
| gavcrash-v1-ASYNCHRONOUS-regular | BAD 0 | BAD 0 |
| gavcrash-v1-OFF-light | BAD 0 | BAD 0 |
| gavcrash-v1-OFF-regular | BAD 0 | BAD 0 |
| gavcrash-v1-SYNCHRONOUS-light | BAD 0 | BAD 0 |
| gavcrash-v1-SYNCHRONOUS-regular | BAD 0 | BAD 0 |
| gavcrash-v2-ASYNCHRONOUS-light | BAD 0 | BAD 0 |
| gavcrash-v2-ASYNCHRONOUS-regular | BAD 0 | BAD 0 |
| gavcrash-v2-OFF-light | no BAD line | BAD 0 |
| gavcrash-v2-OFF-regular | no BAD line | BAD 0 |
| gavcrash-v2-SYNCHRONOUS-light | BAD 0 | BAD 0 |
| gavcrash-v2-SYNCHRONOUS-regular | BAD 0 | BAD 0 |
| tscrash-v1 | BAD 73 | BAD 76 |
| tscrash-v2 | BAD 73 | BAD 76 |
| tscrash-v3 | BAD 73 | BAD 76 |

## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines
- CrashLifecycle.r1.new-25.txt: RESULT open after kill -9: 589 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r2.new-25.txt: RESULT open after kill -9: 644 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r3.new-25.txt: RESULT open after kill -9: 645 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r4.new-25.txt: RESULT open after kill -9: 665 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3

## Step 2: interleaved A/B timing (A = O af98f36528, B = N a77e4fef37; names ending -v8910: A = 89100cb279; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)
| figure set | figures | clean pairs (min..max) | N worse | N better | no difference | too few pairs |
|---|---|---|---|---|---|---|

Figures with an interval excluding 1.0 (ratio N/O; > 1 means N is worse):
| figure set | figure | clean pairs | median ratio N/O | 95% interval | verdict |
|---|---|---|---|---|---|


### Probes (out-extra): {'SAME': 19, 'DIFFERS': 1, 'NEWMISSING': 0}
