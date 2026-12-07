## Builds
- O: version = 26.11.1-SNAPSHOT buildNumber = 6d7e4400a3772d57ea472d2fed7f6d8560108759
- N: version = 26.11.1-SNAPSHOT buildNumber = 66e6cadca02c7ee723871d8c5fc7e714d8150567
- 89100cb279 (second reference for the timing figures the previous sweep found slower than it): (jars-89100cb279 is not on disk; the stamp is in the outputs' headers)
- upstream commits between O and N: 344 (upstream-commits.txt)

## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)
- compare_sweep.py TOTAL {'SAME': 1008, 'DIFFERS': 152, 'NEWMISSING': 6}; outputs in out/, full diff in compare-raw.txt; O = the previous sweep's outputs of 6d7e4400a3 (same scripts, same settings, read in place)
- N outputs written: 595 files (.txt) under out/

| class | files | reason |
|---|---|---|
| better-unexplained | 8 | N has 10 BAD of 266 checks, O 19 of 267: the 9 'din differs after reopen' lines are gone, the other 10 BAD lines are the same on both builds; no commit text names it |
| intended | 3 | #10212 (4fc3a75d65, fixes our #10189): ASYNCHRONOUS merges commits instead of rebuilding, so the status after a write reads STALE, the CSR is not rewritten after a reopen and the CSRBuilder sampling warnings of the rebuild are gone; every answer ok on both builds |
| intended | 2 | #9716/#9746 (7e0b9787ed): both layers counted in one compaction read-lock window; N shows 0 queries above, 0 went down |
| intended | 2 | #9721 (a2abc0eb0a): an absent integral sample is null, not 0 (the oracle's model holds 0); TsFresh9721 (null written as 0) has 0 BAD on N in matrix, big, conc, edge, empty (list-h) |
| log-only | 2 | the MongoDB wire library no longer logs a SEVER stack for count on a missing collection; the client still gets error 26 and every answer is equal |
| new-program | 7 | follow-up and list-h / chain-i programs, read by make_summary.py sections, not as output compares |
| new-program | 32 | list-g programs, O against N by targeted_summary.py, not a compare of outputs |
| noise | 4 | 3 reruns per arm of the ef100 case: the SEVER line and recall 0.991 or 0.995 occur on both builds |
| noise | 7 | HNSW recall and a SEVER line from a graph build racing a close: nondeterministic, see out/rerun (3 runs per arm) |
| noise | 4 | log lines of interrupted parallel scans (counts differ per run) |
| noise | 2 | lookup rates (N ran on cores 14-15, O on 6-7) and exit 137 on O JDK 21 against exit 0 on N |
| noise | 6 | number of records / samples loaded by a time-bounded writer |
| noise | 2 | number of records loaded by a time-bounded writer (and commits); own-vector misses 0 in every run |
| noise | 2 | stack-trace line numbers of SelectExecutionPlanner moved by two lines |
| noise | 2 | the header line states that the setting exists on N and not on O; all ANS digests equal |
| noise | 16 | timestamps, file ids, temp paths, client ids, build timestamps |
| noise | 45 | timings, rates, core counts and counts of operations done in a fixed time |

Differences matching no rule (UNEXPLAINED unless SUMMARY-head.md says otherwise):

- vector-lifecycle/VectorReopenCost.cosine-none.base-21.txt
- vector-lifecycle/VectorReopenCost.cosine-none.base-25.txt
- vector-lifecycle/VectorReopenCost.euclidean-int8.base-21.txt
- vector-lifecycle/VectorReopenCost.euclidean-int8.base-25.txt
- vector-lifecycle/VectorReopenCost.euclidean-none.base-21.txt
- vector-lifecycle/VectorReopenCost.euclidean-none.base-25.txt

Files of the intended and side-effect classes:

- better-unexplained: fresh-hunt/GavFresh, fresh-hunt/GavFresh.3000
- intended: gav-lifecycle/GavLifecycle, gav-lifecycle/GavPlanCache
- intended: fresh-hunt/CountDuringCompaction
- intended: fresh-hunt/TsFresh, fresh-hunt/TsFresh.conc
- new-program: rerun/IndexVsScanDiff.r3, rerun/IndexVsScanDiff.r4, rerun/IndexVsScanDiff.r5, rerun/RidLookupScaling.big, rerun/TsFresh, ts-fresh-9721/TsFresh9721, ts-fresh-9721/TsFresh9721.conc
- new-program: targeted-g/BucketInsertRace.r1, targeted-g/BucketInsertRace.r2, targeted-g/GroupedNeighborsChurn.r1, targeted-g/GroupedNeighborsChurn.r2, targeted-g/GroupedNeighborsChurn.r3, targeted-g/GroupedNeighborsChurn.u1, targeted-g/GroupedNeighborsChurn.u2, targeted-g/GroupedNeighborsChurn.u3, targeted-g/IndexVsScanDiff.r1, targeted-g/IndexVsScanDiff.r2

Files classified noise whose changed lines still differ after all numbers and hex ids are stripped (noisecheck.py), checked by hand in SUMMARY-head.md:

```
limit-interrupt-close/LimitInterruptClose.b1.base-21.stderr 3084 2886
limit-interrupt-close/LimitInterruptClose.b1.base-25.stderr 3003 2854
limit-interrupt-close/LimitInterruptClose.b16.base-21.stderr 314 199
limit-interrupt-close/LimitInterruptClose.b16.base-25.stderr 229 214
rerun/VectorDiff.ef100.r1.base-25.stderr 2 0
rerun/VectorDiff.ef100.r1.base-25.txt 1 2
rerun/VectorDiff.ef100.r2.base-25.txt 0 1
rid-lookup-scaling/RidLookupScaling.base-21.stderr 1 0
rid-lookup-scaling/RidLookupScaling.base-21.txt 1 8
shipdate-index/ShipdateIndexScale.base-25.txt 7 5
targeted/LiteralShapeDiff.seed11.base-21.txt 5 5
targeted/LiteralShapeDiff.seed5.base-21.txt 1 1
vector-diff/VectorDiff.default.base-21.stderr 1 2
vector-diff/VectorDiff.default.base-25.txt 2 3
vector-diff/VectorDiff.ef100.base-21.stderr 2 0
vector-diff/VectorDiff.ef100.base-25.stderr 0 2
vector-diff/VectorDiff.ef100.base-25.txt 1 2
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
| TsFresh | N | 25 | 0 | BAD 17466 of 89503 |
| VectorDiff.ef100.r1 | O | 25 | 0 | SEVER line; 0.991 |
| VectorDiff.ef100.r1 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r2 | O | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r2 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r3 | O | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r3 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorMissing.compact.big | N | 21 | 0 | records 54439, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.big | N | 25 | 0 | records 60344, own-vector misses ['0', '0', '0'] |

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
| hot | 25 | O | 3 | 11242 | 0 | 0 | 3791 | 0 | 9044 | 0 | 0 | 0 |
| hot | 25 | N | 3 | 11495 | 0 | 0 | 3869 | 0 | 8660 | 0 | 0 | 0 |
| hot | 21 | O | 3 | 12459 | 0 | 0 | 4227 | 0 | 8641 | 0 | 0 | 0 |
| hot | 21 | N | 3 | 12561 | 0 | 0 | 4291 | 0 | 8719 | 0 | 0 | 0 |
| uniform | 25 | O | 3 | 21299 | 0 | 0 | 7074 | 0 | 11485 | 0 | 0 | 0 |
| uniform | 25 | N | 3 | 21140 | 0 | 0 | 7019 | 0 | 10764 | 0 | 0 | 0 |
| uniform | 21 | O | 3 | 21165 | 0 | 0 | 7034 | 0 | 10801 | 0 | 0 | 0 |
| uniform | 21 | N | 3 | 19817 | 0 | 0 | 6628 | 0 | 10275 | 0 | 0 | 0 |

### IndexVsScanDiff (#9742 #9695 #9794 #9811): the same 3000 rows in an indexed type A (LSM_TREE), H (HASH) and B (no index), 86 SQL / Cypher queries; MISMATCH = an indexed type answers differently from the scan

| JDK | build | run | queries | mismatches | lookupByKey under DDL: lookups | empty answers without exception | threw | other RESULT lines that differ from the O run |
|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | 86 | 0 | 5545389 | 0 | 3228715 | - |
| 25 | O | r2 | 86 | 0 | 3191836 | 0 | 1721135 | - |
| 25 | N | r1 | 86 | 0 | 4414651 | 0 | 2555976 | 0 |
| 25 | N | r2 | 86 | 0 | 5109753 | 0 | 2703401 | 0 |
| 21 | O | r1 | 86 | 0 | 5019850 | 0 | 2856374 | - |
| 21 | O | r2 | 86 | 0 | 4842477 | 0 | 2458643 | - |
| 21 | N | r1 | 86 | 0 | 5223052 | 0 | 3023459 | 0 |
| 21 | N | r2 | 86 | 0 | 4750769 | 0 | 2569056 | 0 |

### BucketInsertRace (#9694): 8 threads x 300 transactions into one bucket (One), two buckets (Two), db.async() (AsyncOne); lost / corrupt / duplicate are against the committed set, also after close and reopen

| JDK | build | run | phase | committed | lost | corrupt | duplicate | commit conflicts | pages | payload bytes per page |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 527 | 53358 |
| 25 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 527 | 53358 |
| 25 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 535 | 52560 |
| 25 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 535 | 52560 |
| 25 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | O | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 25 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 25 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 533 | 52757 |
| 25 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 533 | 52757 |
| 25 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 530 | 53056 |
| 25 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 530 | 53056 |
| 25 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 529 | 53156 |
| 25 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 529 | 53156 |
| 25 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 25 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 25 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 539 | 52170 |
| 25 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 539 | 52170 |
| 25 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 21 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 21 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 531 | 52956 |
| 21 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 531 | 52956 |
| 21 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 528 | 53257 |
| 21 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 528 | 53257 |
| 21 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 531 | 52956 |
| 21 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 531 | 52956 |
| 21 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 526 | 53459 |
| 21 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 526 | 53459 |
| 21 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 21 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 21 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 526 | 53459 |
| 21 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 526 | 53459 |
| 21 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 531 | 52956 |
| 21 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 531 | 52956 |
| 21 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |


### TsFresh9721 (list-h): the fresh-hunt oracle with the LONG nulls written as 0 (the oracle's own model), BAD n of m
| configuration | O | N |
|---|---|---|
| default | BAD 0 of 89659 | BAD 0 of 90121 |
| big | BAD 0 of 19419 | BAD 0 of 19419 |
| conc | BAD 0 of 11980 | BAD 0 of 12464 |
| edge | BAD 0 of 45 | BAD 0 of 45 |
| empty | BAD 0 of 64 | BAD 0 of 64 |
| matrix | BAD 0 of 58257 | BAD 0 of 58257 |

### Time series upgrade check (TsUpgrade): a database written by O, opened by O and by N
- JDK 25: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 0 of 13; after-new-batches-mutable 0 of 13; after-compact 0 of 13; after-reopen 0 of 13
- JDK 21: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 0 of 13; after-new-batches-mutable 0 of 13; after-compact 0 of 13; after-reopen 0 of 13

### JsonNested: Result.toJSON() of nodes, edges and paths in maps and lists (lines that differ O against N)
- JDK 25: 0 of 7 lines differ
- JDK 21: 0 of 7 lines differ

## Fresh-code hunt programs rerun on N (out/fresh-hunt; O = the previous sweep's outputs of 6d7e4400a3)
| program | build | JDK | result line |
|---|---|---|---|
| Bg2Pow53 | N | 21 | 0 of 16 statements differ from the document twin |
| Bg2Pow53 | N | 25 | 0 of 16 statements differ from the document twin |
| CountDuringCompaction | N | 21 | queries 33160, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
| CountDuringCompaction | N | 25 | queries 39750, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
| GavFresh.3000 | N | 21 | SUMMARY BAD 8 of 264 checks |
| GavFresh.3000 | N | 25 | SUMMARY BAD 8 of 264 checks |
| GavFresh | N | 21 | SUMMARY BAD 8 of 264 checks |
| GavFresh | N | 25 | SUMMARY BAD 8 of 264 checks |
| GroupByCce | N | 21 | 0 ok lines, 0 bad |
| GroupByCce | N | 25 | 0 ok lines, 0 bad |
| ReopenDin.OFF | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.OFF | N | 25 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 25 | 6 ok lines, 0 bad |
| TsFresh.big | N | 25 | BAD 3192 of 19419 |
| TsFresh.conc | N | 25 | BAD 4970 of 12674 |
| TsFresh.decimal | N | 25 | BAD 0 of 2 |
| TsFresh.edge | N | 25 | BAD 0 of 45 |
| TsFresh.empty | N | 25 | BAD 0 of 64 |
| TsFresh.matrix | N | 25 | BAD 9681 of 58257 |
| TsFresh | N | 25 | BAD 18229 of 91445 |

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
| gavcrash-v2-OFF-light | BAD 0 | BAD 0 |
| gavcrash-v2-OFF-regular | no BAD line | no BAD line |
| gavcrash-v2-SYNCHRONOUS-light | BAD 0 | BAD 0 |
| gavcrash-v2-SYNCHRONOUS-regular | BAD 0 | BAD 0 |
| tscrash-v1 | BAD 18 | BAD 21 |
| tscrash-v2 | BAD 74 | BAD 18 |
| tscrash-v3 | BAD 75 | BAD 76 |

## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines
- CrashLifecycle.r1.new-25.txt: RESULT open after kill -9: 557 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r2.new-25.txt: RESULT open after kill -9: 627 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r3.new-25.txt: RESULT open after kill -9: 704 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r4.new-25.txt: RESULT open after kill -9: 732 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3

## Step 2: interleaved A/B timing (A = O 6d7e4400a3, B = N 66e6cadca0; names ending -v8910: A = 89100cb279; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)
| figure set | figures | clean pairs (min..max) | N worse | N better | no difference | too few pairs |
|---|---|---|---|---|---|---|
| cypherindexedcount-jdk21 | 5 | 10..10 | 0 | 0 | 5 | 0 |
| cypherindexedcount-jdk25 | 5 | 10..10 | 0 | 0 | 5 | 0 |
| cypherindexedcount-v8910-jdk25 | 5 | 0..0 | 0 | 0 | 0 | 5 |
| cypherpointlookupparams-jdk25 | 8 | 10..10 | 0 | 0 | 8 | 0 |
| gavlifecycle-jdk25 | 54 | 0..3 | 0 | 0 | 2 | 52 |
| gavlifecycle-v8910-jdk25 | 51 | 0..0 | 0 | 0 | 0 | 51 |
| gavlsqbshape-jdk25 | 12 | 7..7 | 4 | 1 | 7 | 0 |
| gavplancache-jdk25 | 24 | 0..16 | 1 | 8 | 12 | 3 |
| lsqbq4q7-jdk21 | 10 | 10..10 | 1 | 0 | 9 | 0 |
| lsqbq4q7-jdk25 | 10 | 8..8 | 0 | 1 | 9 | 0 |
| minmaxsql-jdk21 | 18 | 10..10 | 1 | 1 | 16 | 0 |
| minmaxsql-jdk25 | 18 | 11..11 | 1 | 0 | 17 | 0 |
| minmaxsql-v8910-jdk25 | 18 | 0..0 | 0 | 0 | 0 | 18 |
| traversecost-jdk25 | 9 | 11..11 | 0 | 0 | 9 | 0 |
| traversecost-v8910-jdk25 | 9 | 0..0 | 0 | 0 | 0 | 9 |
| tsfieldpredicate-jdk25 | 9 | 10..10 | 2 | 2 | 5 | 0 |
| tslastpoint-jdk25 | 4 | 11..11 | 0 | 1 | 3 | 0 |
| tslastpoint-v8910-jdk25 | 4 | 0..0 | 0 | 0 | 0 | 4 |

Figures with an interval excluding 1.0 (ratio N/O; > 1 means N is worse):
| figure set | figure | clean pairs | median ratio N/O | 95% interval | verdict |
|---|---|---|---|---|---|
| gavlsqbshape-jdk25 | `('TIME gav knows<N> nogav <N> ms view <N> ms #0', 0, 'ms')` | 7 | 1.048 | [1.004, 1.193] | B worse by 0 to 19 percent |
| gavlsqbshape-jdk25 | `('TIME gav replyknows nogav <N> ms view <N> ms #0', 0, 'ms')` | 7 | 1.054 | [1.030, 1.219] | B worse by 3 to 22 percent |
| gavlsqbshape-jdk25 | `('TIME gav+msg knows<N> nogav <N> ms view <N> ms #0', 0, 'ms')` | 7 | 1.048 | [1.004, 1.193] | B worse by 0 to 19 percent |
| gavlsqbshape-jdk25 | `('TIME gav+msg knows<N> nogav <N> ms view <N> ms #0', 1, 'ms')` | 7 | 0.940 | [0.919, 0.966] | B better by 3 to 8 percent |
| gavlsqbshape-jdk25 | `('TIME gav+msg replyknows nogav <N> ms view <N> ms #0', 0, 'ms')` | 7 | 1.054 | [1.030, 1.219] | B worse by 3 to 22 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 16 | 0.789 | [0.766, 0.844] | B better by 16 to 23 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms')` | 16 | 0.789 | [0.755, 0.813] | B better by 19 to 24 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 16 | 0.765 | [0.717, 0.796] | B better by 20 to 28 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 5, 'ms')` | 16 | 0.796 | [0.745, 0.809] | B better by 19 to 25 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 0, 'ms')` | 16 | 0.665 | [0.632, 0.815] | B better by 19 to 37 percent |
| gavplancache-jdk25 | `('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 1, 'ms')` | 16 | 0.758 | [0.653, 0.854] | B better by 15 to 35 percent |
| gavplancache-jdk25 | `('RESULT query during rebuild: view READY, <N> warm runs <N> ms <N> ms <N> ms #0', 2, 'ms')` | 16 | 1.203 | [1.068, 1.449] | B worse by 7 to 45 percent |
| gavplancache-jdk25 | `('RESULT right after a write (status STALE): <N> ms <N> ms <N> ms #0', 1, 'ms')` | 15 | 0.530 | [0.471, 0.561] | B better by 44 to 53 percent |
| gavplancache-jdk25 | `('RESULT right after a write (status STALE): <N> ms <N> ms <N> ms #0', 2, 'ms')` | 15 | 0.709 | [0.598, 0.908] | B better by 9 to 40 percent |
| lsqbq4q7-jdk21 | `('q<N> n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 10 | 1.136 | [1.059, 1.227] | B worse by 6 to 23 percent |
| lsqbq4q7-jdk25 | `('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 8 | 0.803 | [0.544, 0.932] | B better by 7 to 46 percent |
| minmaxsql-jdk21 | `('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.048 | [1.006, 1.091] | B worse by 1 to 9 percent |
| minmaxsql-jdk21 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.924 | [0.917, 0.976] | B better by 2 to 8 percent |
| minmaxsql-jdk25 | `('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 11 | 1.022 | [1.010, 1.050] | B worse by 1 to 5 percent |
| tsfieldpredicate-jdk25 | `('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 0, 'ms')` | 10 | 2.278 | [1.048, 2.333] | B worse by 5 to 133 percent |
| tsfieldpredicate-jdk25 | `('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 1, 'ns')` | 10 | 2.286 | [1.062, 2.286] | B worse by 6 to 129 percent |
| tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 0, 'ms')` | 10 | 0.606 | [0.563, 0.651] | B better by 35 to 44 percent |
| tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 1, 'ns')` | 10 | 0.606 | [0.563, 0.651] | B better by 35 to 44 percent |
| tslastpoint-jdk25 | `('TIMESERIES type, last point <N> ms #0', 0, 'ms')` | 11 | 0.945 | [0.905, 0.965] | B better by 3 to 10 percent |


### Probes (out-extra): {'SAME': 20, 'DIFFERS': 0, 'NEWMISSING': 0}
