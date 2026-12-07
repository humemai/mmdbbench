## Builds
- O: version = 26.11.1-SNAPSHOT buildNumber = f06711687a5f6a9f17d4e303ea383b1f5c327662
- N: version = 26.11.1-SNAPSHOT buildNumber = af98f365287d338db9c5db5f622fcf0fd382c344
- 89100cb279 (second reference for the timing figures the previous sweep found slower than it): version = 26.11.1-SNAPSHOT buildNumber = 89100cb27993697ea722ed47034885939da79ca3
- upstream commits between O and N: 344 (upstream-commits.txt)

## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)
- compare_sweep.py TOTAL {'SAME': 994, 'DIFFERS': 176, 'NEWMISSING': 6}; outputs in out/, full diff in compare-raw.txt; O = the previous sweep's outputs of f06711687a (same scripts, same settings, read in place)
- N outputs written: 602 files (.txt) under out/

| class | files | reason |
|---|---|---|
| better-unexplained | 8 | N has 10 BAD of 266 checks, O 19 of 267: the 9 'din differs after reopen' lines are gone, the other 10 BAD lines are the same on both builds; no commit text names it |
| intended | 2 | #9710/#9719 (c42fd1098b, 9c82a9197e) and #9718/#9720 (a2abc0eb0a): min/max/sum of a LONG past 2^53 answer the stored longs; the previous sweep's draft (Double, rounded) is fixed in N |
| intended | 2 | #9716/#9746 (7e0b9787ed): both layers counted in one compaction read-lock window; N shows 0 queries above, 0 went down |
| intended | 4 | #9721 (a2abc0eb0a): an absent integral sample is null, not 0 (the oracle's model holds 0); TsFresh9721 (null written as 0) has 0 BAD on N in matrix, big, conc, edge, empty (list-h) |
| intended | 2 | #9738/#9761 (12914eb5aa): the fused chain plan now reads 'fused count(*) AS n' and has no AGGREGATION step |
| intended | 8 | Cypher string-versus-number equality now matches SQL (the SQL!=CYPHER lines are gone; #9794 and #9695 declared text form), also IssueCases lines |
| intended | 2 | e4b7c19981 (#9810): Result.valueToJSON recurses into a Map like the Iterable arm, so a byte[] in a map is base64 like at top level and in a list (targeted-i/JsonNested) |
| intended-side-effect | 2 | e4b7c19981 (#9810): same Map recursion; nodes and relationships of a path inside a map render as RIDs, as they already did inside a list and at top level (targeted-i/JsonNested); the commit text does not mention this consequence |
| new-program | 10 | follow-up and list-h / chain-i programs, read by make_summary.py sections, not as output compares |
| new-program | 36 | list-g programs, O against N by targeted_summary.py, not a compare of outputs |
| noise | 3 | 3 reruns per arm of the ef100 case: the SEVER line and recall 0.991 or 0.995 occur on both builds |
| noise | 6 | HNSW recall and a SEVER line from a graph build racing a close: nondeterministic, see out/rerun (3 runs per arm) |
| noise | 4 | log lines of interrupted parallel scans (counts differ per run) |
| noise | 3 | lookup rates (N ran on cores 14-15, O on 6-7) and exit 137 on O JDK 21 against exit 0 on N |
| noise | 7 | number of records / samples loaded by a time-bounded writer |
| noise | 8 | number of records loaded by a time-bounded writer (and commits); own-vector misses 0 in every run |
| noise | 2 | stack-trace line number of DocumentValidator.throwValidationException moved (#9808 adds code above it) |
| noise | 2 | stack-trace line numbers of SelectExecutionPlanner moved by two lines |
| noise | 4 | the header line states that the setting exists on N and not on O; all ANS digests equal |
| noise | 16 | timestamps, file ids, temp paths, client ids, build timestamps |
| noise | 45 | timings, rates, core counts and counts of operations done in a fixed time |

Differences matching no rule (UNEXPLAINED unless SUMMARY-head.md says otherwise):


Files of the intended and side-effect classes:

- better-unexplained: fresh-hunt/GavFresh, fresh-hunt/GavFresh.3000
- intended: fresh-hunt/Bg2Pow53
- intended: fresh-hunt/CountDuringCompaction
- intended: fresh-hunt/TsFresh, fresh-hunt/TsFresh.big, fresh-hunt/TsFresh.conc, fresh-hunt/TsFresh.matrix
- intended: gav-lifecycle/GavAsyncReopen
- intended: index-scan-matrix/IndexScanMatrix, index-scan-matrix/IndexScanMatrix.hash, index-scan-matrix/IssueCases.boolean, index-scan-matrix/IssueCases.cypher
- intended: hunt-bindings-engine-20261003/ByteArrayInListToJson
- intended-side-effect: hunt-mongo2-20261004/AlgoAstarWeight
- new-program: rerun/IndexVsScanDiff.r3, rerun/IndexVsScanDiff.r4, rerun/IndexVsScanDiff.r5, rerun/RidLookupScaling.big, targeted-i/JsonNested, ts-fresh-9721/TsFresh9721, ts-fresh-9721/TsFresh9721.conc, ts-upgrade/TsUpgrade.verify
- new-program: targeted-g/BucketInsertRace.r1, targeted-g/BucketInsertRace.r2, targeted-g/GroupedNeighborsChurn.r1, targeted-g/GroupedNeighborsChurn.r2, targeted-g/GroupedNeighborsChurn.r3, targeted-g/GroupedNeighborsChurn.u1, targeted-g/GroupedNeighborsChurn.u2, targeted-g/GroupedNeighborsChurn.u3, targeted-g/IndexVsScanDiff.r1, targeted-g/IndexVsScanDiff.r2

Files classified noise whose changed lines still differ after all numbers and hex ids are stripped (noisecheck.py), checked by hand in SUMMARY-head.md:

```
hunt-crash-20261003/VectorMissingAfterConcurrentLoad.compact.base-21.stderr 0 1
hunt-crash-20261003/VectorMissingAfterConcurrentLoad.compact.base-21.txt 7 3
limit-interrupt-close/LimitInterruptClose.b1.base-21.stderr 2845 2711
limit-interrupt-close/LimitInterruptClose.b1.base-25.stderr 2648 2783
limit-interrupt-close/LimitInterruptClose.b16.base-21.stderr 296 343
limit-interrupt-close/LimitInterruptClose.b16.base-25.stderr 251 276
rerun/VectorDiff.ef100.r1.base-25.stderr 4 0
rid-lookup-scaling/LockStress.base-21.txt 1 1
rid-lookup-scaling/RidLookupScaling.base-21.stderr 0 2
rid-lookup-scaling/RidLookupScaling.base-21.txt 8 1
vector-diff/VectorDiff.default.base-21.txt 2 1
vector-diff/VectorDiff.ef100.base-21.txt 2 1
vector-diff/VectorDiff.ef100.base-25.stderr 0 1
vector-diff/VectorDiff.ef100.base-25.txt 1 0
```

## Step 1 follow-ups: reruns of items the main pass left open
| run | build | JDK | exit | result |
|---|---|---|---|---|
| GroupedNeighborsChurn.u2 | O | 21 | 0 |  |
| IndexVsScanDiff.r3 | O | 21 | 0 | SUMMARY queries 86 mismatches 5 |
| IndexVsScanDiff.r3 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r4 | O | 21 | 0 | SUMMARY queries 86 mismatches 5 |
| IndexVsScanDiff.r4 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| IndexVsScanDiff.r5 | O | 21 | 0 | SUMMARY queries 86 mismatches 5 |
| IndexVsScanDiff.r5 | N | 21 | 0 | SUMMARY queries 86 mismatches 0 |
| RidLookupScaling.big | O | 21 | 0 | 2 lookupByRID lines |
| RidLookupScaling.big | N | 21 | 0 | 2 lookupByRID lines |
| TsFresh | N | 25 | 0 | BAD 17432 of 89415 |
| TsFresh9721 | N | 25 | 0 | BAD 0 of 88995 |
| VectorDiff.ef100.r1 | O | 25 | 0 | SEVER line; 0.991 |
| VectorDiff.ef100.r1 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r2 | O | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r2 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorDiff.ef100.r3 | O | 25 | 0 | no SEVER line; 0.991 |
| VectorDiff.ef100.r3 | N | 25 | 0 | no SEVER line; 0.995 |
| VectorMissing.compact.big | O | 21 | 0 | records 61839, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.big | O | 25 | 0 | records 65023, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.big | N | 21 | 0 | records 59820, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.big | N | 25 | 0 | records 66167, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r1 | O | 21 | 0 | records 57715, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r1 | O | 25 | 0 | records 59394, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r1 | N | 21 | 0 | records 57069, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r1 | N | 25 | 0 | records 43102, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r2 | O | 21 | 0 | records 59892, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r2 | O | 25 | 0 | records 48338, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r2 | N | 21 | 0 | records 47996, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r2 | N | 25 | 0 | records 50053, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r3 | O | 21 | 0 | records 58488, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r3 | O | 25 | 0 | records 55962, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r3 | N | 21 | 0 | records 50024, own-vector misses ['0', '0', '0'] |
| VectorMissing.compact.r3 | N | 25 | 0 | records 56086, own-vector misses ['0', '0', '0'] |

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
| hot | 25 | O | 3 | 8991 | 71 | 7896 | 3009 | 0 | 7883 | 53 | 6723 | 0 |
| hot | 25 | N | 3 | 8912 | 23 | 2580 | 2993 | 0 | 7377 | 24 | 3253 | 0 |
| hot | 21 | O | 3 | 8571 | 66 | 7700 | 2860 | 0 | 7147 | 47 | 6576 | 0 |
| hot | 21 | N | 3 | 8931 | 28 | 3135 | 2988 | 0 | 7467 | 24 | 3214 | 0 |
| uniform | 25 | O | 3 | 15702 | 33 | 2101 | 5332 | 0 | 9546 | 79 | 8275 | 0 |
| uniform | 25 | N | 3 | 16380 | 31 | 1892 | 5576 | 0 | 9921 | 40 | 4031 | 0 |
| uniform | 21 | O | 3 | 10568 | 26 | 2460 | 3588 | 0 | 6268 | 42 | 6700 | 0 |
| uniform | 21 | N | 3 | 18078 | 20 | 1106 | 6111 | 0 | 9992 | 29 | 2902 | 0 |

### IndexVsScanDiff (#9742 #9695 #9794 #9811): the same 3000 rows in an indexed type A (LSM_TREE), H (HASH) and B (no index), 86 SQL / Cypher queries; MISMATCH = an indexed type answers differently from the scan

| JDK | build | run | queries | mismatches | lookupByKey under DDL: lookups | empty answers without exception | threw | other RESULT lines that differ from the O run |
|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | 86 | 5 | 3191757 | 0 | 1744719 | - |
| 25 | O | r2 | 86 | 5 | 3359893 | 0 | 1653800 | - |
| 25 | N | r1 | 86 | 0 | 3929838 | 0 | 2189185 | 12 |
| 25 | N | r2 | 86 | 0 | 3882220 | 0 | 2102161 | 12 |
| 21 | O | r1 | 86 | 5 | 3964013 | 0 | 2192088 | - |
| 21 | O | r2 | 86 | 5 | 4345059 | 0 | 2425489 | - |
| 21 | N | r1 | None | None | None | None | None | 0 |
| 21 | N | r2 | 86 | 0 | None | None | None | 12 |

### BucketInsertRace (#9694): 8 threads x 300 transactions into one bucket (One), two buckets (Two), db.async() (AsyncOne); lost / corrupt / duplicate are against the committed set, also after close and reopen

| JDK | build | run | phase | committed | lost | corrupt | duplicate | commit conflicts | pages | payload bytes per page |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | O | r1 | One live | 43610 | 0 | 0 | 0 | 2 | 1778 | 15815 |
| 25 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 1778 | 15815 |
| 25 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 1 | 1641 | 17135 |
| 25 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 1641 | 17135 |
| 25 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | O | r2 | One live | 43610 | 0 | 0 | 0 | 3 | 2218 | 12677 |
| 25 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 2218 | 12677 |
| 25 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 1 | 1417 | 19844 |
| 25 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 1417 | 19844 |
| 25 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 527 | 53358 |
| 25 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 527 | 53358 |
| 25 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 532 | 52856 |
| 25 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 532 | 52856 |
| 25 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 25 | N | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 530 | 53056 |
| 25 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 530 | 53056 |
| 25 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 530 | 53056 |
| 25 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 530 | 53056 |
| 25 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r1 | One live | 43610 | 0 | 0 | 0 | 2 | 2039 | 13790 |
| 21 | O | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 2039 | 13790 |
| 21 | O | r1 | Two live | 43610 | 0 | 0 | 0 | 1 | 1532 | 18354 |
| 21 | O | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 1532 | 18354 |
| 21 | O | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | O | r2 | One live | 43610 | 0 | 0 | 0 | 0 | 1958 | 14361 |
| 21 | O | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 1958 | 14361 |
| 21 | O | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 1617 | 17390 |
| 21 | O | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 1617 | 17390 |
| 21 | O | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r1 | One live | 43610 | 0 | 0 | 0 | 0 | 527 | 53358 |
| 21 | N | r1 | One reopened | 43610 | 0 | 0 | 0 | - | 527 | 53358 |
| 21 | N | r1 | Two live | 43610 | 0 | 0 | 0 | 0 | 530 | 53056 |
| 21 | N | r1 | Two reopened | 43610 | 0 | 0 | 0 | - | 530 | 53056 |
| 21 | N | r1 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |
| 21 | N | r2 | One live | 43610 | 0 | 0 | 0 | 1 | 527 | 53358 |
| 21 | N | r2 | One reopened | 43610 | 0 | 0 | 0 | - | 527 | 53358 |
| 21 | N | r2 | Two live | 43610 | 0 | 0 | 0 | 0 | 538 | 52267 |
| 21 | N | r2 | Two reopened | 43610 | 0 | 0 | 0 | - | 538 | 52267 |
| 21 | N | r2 | async | 12000 of 12000 | 0 | 0 | 0 | errors 0 | 148 | - |


### TsFresh9721 (list-h): the fresh-hunt oracle with the LONG nulls written as 0 (the oracle's own model), BAD n of m
| configuration | O | N |
|---|---|---|
| default | BAD 2 of 89999 | BAD 0 of 88995 |
| big | BAD 0 of 19419 | BAD 0 of 19419 |
| conc | BAD 2 of 10952 | BAD 0 of 11700 |
| edge | BAD 0 of 45 | BAD 0 of 45 |
| empty | BAD 0 of 64 | BAD 0 of 64 |
| matrix | BAD 0 of 58257 | BAD 0 of 58257 |

### Time series upgrade check (TsUpgrade): a database written by O, opened by O and by N
- JDK 25: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 3 of 13; after-new-batches-mutable 3 of 13; after-compact 3 of 13; after-reopen 3 of 13
  - differing: `SELECT sum(bg) AS sb, min(bg) AS nb, max(bg) AS xb, avg(bg) AS ab FROM T`
  - differing: `SELECT host, count(*) AS c, sum(ll) AS sl, min(ll) AS nl, max(bg) AS xb FROM T GROUP BY ho`
  - differing: `SELECT count(*) AS c, max(bg) AS xb FROM T WHERE bg >= 9007199254740500`
- JDK 21: exit O 0, N 0; query lines that differ O against N per phase: reopened-as-found 3 of 13; after-new-batches-mutable 3 of 13; after-compact 3 of 13; after-reopen 3 of 13
  - differing: `SELECT sum(bg) AS sb, min(bg) AS nb, max(bg) AS xb, avg(bg) AS ab FROM T`
  - differing: `SELECT host, count(*) AS c, sum(ll) AS sl, min(ll) AS nl, max(bg) AS xb FROM T GROUP BY ho`
  - differing: `SELECT count(*) AS c, max(bg) AS xb FROM T WHERE bg >= 9007199254740500`

### JsonNested: Result.toJSON() of nodes, edges and paths in maps and lists (lines that differ O against N)
- JDK 25: 3 of 7 lines differ
  - O `{"m":{"x":{"name":"Paris"},"y":[{"name":"Paris"},{"name":"Lyon"}],"z":{"km":480}}}`  N `{"m":{"x":"#1:0","y":["#1:0","#1:1"],"z":"#4:0"}}`
  - O `{"path":{"relationships":[{"km":480}],"nodes":[{"name":"Paris"},{"name":"Lyon"}],"_type":"path","length":1}}`  N `{"path":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`
  - O `{"v":{"relationships":[{"km":480}],"nodes":[{"name":"Paris"},{"name":"Lyon"}],"_type":"path","length":1}}`  N `{"v":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`
- JDK 21: 3 of 7 lines differ
  - O `{"m":{"x":{"name":"Paris"},"y":[{"name":"Paris"},{"name":"Lyon"}],"z":{"km":480}}}`  N `{"m":{"x":"#1:0","y":["#1:0","#1:1"],"z":"#4:0"}}`
  - O `{"path":{"relationships":[{"km":480}],"nodes":[{"name":"Paris"},{"name":"Lyon"}],"_type":"path","length":1}}`  N `{"path":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`
  - O `{"v":{"relationships":[{"km":480}],"nodes":[{"name":"Paris"},{"name":"Lyon"}],"_type":"path","length":1}}`  N `{"v":{"relationships":["#4:0"],"nodes":["#1:0","#1:1"],"_type":"path","length":1}}`

## Fresh-code hunt programs rerun on N (out/fresh-hunt; O = the previous sweep's outputs of f06711687a)
| program | build | JDK | result line |
|---|---|---|---|
| Bg2Pow53 | O | 21 | 16 of 16 statements differ from the document twin |
| Bg2Pow53 | O | 25 | 16 of 16 statements differ from the document twin |
| CountDuringCompaction | O | 21 | queries 39881, below committed-before 0 (worst 0), above committed-after+400 44 (worst 800), went down 2340, static-window count wrong 0 [count 17400 > committed-after+40 |
| CountDuringCompaction | O | 25 | queries 42510, below committed-before 0 (worst 0), above committed-after+400 51 (worst 800), went down 2989, static-window count wrong 0 [count 21000 > committed-after+40 |
| GavFresh.3000 | O | 21 | SUMMARY BAD 18 of 268 checks |
| GavFresh.3000 | O | 25 | SUMMARY BAD 18 of 268 checks |
| GavFresh | O | 21 | SUMMARY BAD 19 of 267 checks |
| GavFresh | O | 25 | SUMMARY BAD 19 of 267 checks |
| GroupByCce | O | 21 | 0 ok lines, 0 bad |
| GroupByCce | O | 25 | 0 ok lines, 0 bad |
| ReopenDin.OFF | O | 21 | 6 ok lines, 0 bad |
| ReopenDin.OFF | O | 25 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | O | 21 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | O | 25 | 6 ok lines, 0 bad |
| TsFresh.big | O | 25 | BAD 0 of 19419 |
| TsFresh.conc | O | 25 | BAD 2 of 11160 |
| TsFresh.decimal | O | 25 | BAD 0 of 2 |
| TsFresh.edge | O | 25 | BAD 0 of 45 |
| TsFresh.empty | O | 25 | BAD 0 of 64 |
| TsFresh.matrix | O | 25 | BAD 0 of 58257 |
| TsFresh | O | 25 | BAD 2 of 89543 |
| Bg2Pow53 | N | 21 | 0 of 16 statements differ from the document twin |
| Bg2Pow53 | N | 25 | 0 of 16 statements differ from the document twin |
| CountDuringCompaction | N | 21 | queries 35775, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
| CountDuringCompaction | N | 25 | queries 44515, below committed-before 0 (worst 0), above committed-after+400 0 (worst 0), went down 0, static-window count wrong 0 |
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
| TsFresh.conc | N | 25 | BAD 4312 of 11000 |
| TsFresh.decimal | N | 25 | BAD 0 of 2 |
| TsFresh.edge | N | 25 | BAD 0 of 45 |
| TsFresh.empty | N | 25 | BAD 0 of 64 |
| TsFresh.matrix | N | 25 | BAD 9681 of 58257 |
| TsFresh | N | 25 | BAD 17469 of 89501 |

kill -9 harnesses (out/crash-hunt; GavCrash write/kill/verify per update mode and edge flavor, TsCrash), JDK 25: verify stdout 'BAD n' counts
| run | O | N |
|---|---|---|

## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines
- CrashLifecycle.r1.new-25.txt: RESULT open after kill -9: 556 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r2.new-25.txt: RESULT open after kill -9: 623 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r3.new-25.txt: RESULT open after kill -9: 621 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r4.new-25.txt: RESULT open after kill -9: 705 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3

## Step 2: interleaved A/B timing (A = O f06711687a, B = N af98f36528; names ending -v8910: A = 89100cb279; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)
| figure set | figures | clean pairs (min..max) | N worse | N better | no difference | too few pairs |
|---|---|---|---|---|---|---|
| cypherindexedcount-jdk25 | 5 | 10..10 | 0 | 1 | 4 | 0 |
| cypherindexedcount-v8910-jdk25 | 5 | 10..10 | 1 | 2 | 2 | 0 |
| gavlifecycle-jdk25 | 45 | 0..6 | 0 | 0 | 4 | 41 |
| gavlsqbshape-jdk25 | 12 | 8..8 | 0 | 4 | 8 | 0 |
| lsqbq4q7-jdk25 | 10 | 7..7 | 0 | 0 | 10 | 0 |
| minmaxsql-jdk25 | 18 | 10..10 | 3 | 5 | 10 | 0 |
| minmaxsql-v8910-jdk25 | 18 | 10..10 | 0 | 2 | 16 | 0 |
| traversecost-jdk25 | 9 | 10..10 | 0 | 6 | 3 | 0 |
| traversecost-v8910-jdk25 | 9 | 10..10 | 1 | 0 | 8 | 0 |
| tslastpoint-jdk25 | 4 | 11..11 | 0 | 1 | 3 | 0 |
| tslastpoint-v8910-jdk25 | 4 | 6..6 | 0 | 0 | 0 | 4 |

Figures with an interval excluding 1.0 (ratio N/O; > 1 means N is worse):
| figure set | figure | clean pairs | median ratio N/O | 95% interval | verdict |
|---|---|---|---|---|---|
| cypherindexedcount-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.907 | [0.849, 0.939] | B better by 6 to 15 percent |
| cypherindexedcount-v8910-jdk25 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.902 | [0.852, 0.994] | B better by 1 to 15 percent |
| cypherindexedcount-v8910-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.880 | [0.854, 0.910] | B better by 9 to 15 percent |
| cypherindexedcount-v8910-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.069 | [1.009, 1.239] | B worse by 1 to 24 percent |
| gavlsqbshape-jdk25 | `('TIME gav knows<N> nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 0.252 | [0.200, 0.426] | B better by 57 to 80 percent |
| gavlsqbshape-jdk25 | `('TIME gav tagcreator nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 0.838 | [0.488, 0.973] | B better by 3 to 51 percent |
| gavlsqbshape-jdk25 | `('TIME gav+msg knows<N> nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 0.326 | [0.279, 0.342] | B better by 66 to 72 percent |
| gavlsqbshape-jdk25 | `('TIME gav+msg tagcreator nogav <N> ms view <N> ms #0', 1, 'ms')` | 8 | 0.913 | [0.577, 0.960] | B better by 4 to 42 percent |
| minmaxsql-jdk25 | `('RESULT Cypher ORDER BY LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.025 | [1.012, 1.114] | B worse by 1 to 11 percent |
| minmaxsql-jdk25 | `('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.176 | [1.005, 1.299] | B worse by 0 to 30 percent |
| minmaxsql-jdk25 | `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.821 | [0.730, 0.878] | B better by 12 to 27 percent |
| minmaxsql-jdk25 | `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.875 | [0.820, 0.905] | B better by 9 to 18 percent |
| minmaxsql-jdk25 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.928 | [0.903, 0.955] | B better by 4 to 10 percent |
| minmaxsql-jdk25 | `('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms')` | 10 | 1.115 | [1.054, 1.446] | B worse by 5 to 45 percent |
| minmaxsql-jdk25 | `('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.846 | [0.809, 0.921] | B better by 8 to 19 percent |
| minmaxsql-jdk25 | `('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.877 | [0.859, 0.916] | B better by 8 to 14 percent |
| minmaxsql-v8910-jdk25 | `('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.831 | [0.786, 0.922] | B better by 8 to 21 percent |
| minmaxsql-v8910-jdk25 | `('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.914 | [0.885, 0.980] | B better by 2 to 12 percent |
| traversecost-jdk25 | `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 10 | 0.972 | [0.932, 0.991] | B better by 1 to 7 percent |
| traversecost-jdk25 | `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 10 | 0.959 | [0.921, 0.994] | B better by 1 to 8 percent |
| traversecost-jdk25 | `('RESULT SQL traverse BREADTH_FIRST p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 0, 'ms')` | 10 | 0.955 | [0.924, 0.981] | B better by 2 to 8 percent |
| traversecost-jdk25 | `('RESULT SQL traverse BREADTH_FIRST p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 1, 'us')` | 10 | 0.957 | [0.923, 0.982] | B better by 2 to 8 percent |
| traversecost-jdk25 | `('RESULT SQL traverse p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 0, 'ms')` | 10 | 0.965 | [0.944, 0.992] | B better by 1 to 6 percent |
| traversecost-jdk25 | `('RESULT SQL traverse p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 1, 'us')` | 10 | 0.957 | [0.943, 0.993] | B better by 1 to 6 percent |
| traversecost-v8910-jdk25 | `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 10 | 1.027 | [1.008, 1.053] | B worse by 1 to 5 percent |
| tslastpoint-jdk25 | `('TIMESERIES type, last point <N> ms #0', 0, 'ms')` | 11 | 0.809 | [0.787, 0.883] | B better by 12 to 21 percent |


### Probes (out-extra): {'SAME': 19, 'DIFFERS': 1, 'NEWMISSING': 0}
