## Builds
- O: version = 26.11.1-SNAPSHOT buildNumber = 89100cb27993697ea722ed47034885939da79ca3
- N: version = 26.11.1-SNAPSHOT buildNumber = f06711687a5f6a9f17d4e303ea383b1f5c327662
- upstream commits between: 84 (upstream-commits.txt)

## Step 1: stdout of every correctness repro, N against O (compare_sweep.py, normalized)
- compare_sweep.py TOTAL {'SAME': 978, 'DIFFERS': 100, 'NEWMISSING': 0}; outputs in out/, full diff in compare-raw.txt
- N outputs written: 558 files (.txt) under out/

| class | files | reason |
|---|---|---|
| noise | 5 | 3 reruns per arm of the ef100 case: the SEVER line and recall 0.991 or 0.995 occur on both builds |
| noise | 7 | HNSW recall and a SEVER line from a graph build racing a close: nondeterministic, see out/rerun (3 runs per arm) |
| noise | 4 | log lines of interrupted parallel scans (counts differ per run) |
| noise | 2 | lookup rates (N ran on cores 14-15, O on 6-7) and exit 137 on O JDK 21 against exit 0 on N |
| noise | 6 | number of records / samples loaded by a time-bounded writer |
| noise | 2 | stack-trace line numbers of SelectExecutionPlanner moved by two lines |
| noise | 4 | the header line states that the setting exists on N and not on O; all ANS digests equal |
| noise | 16 | timestamps, file ids, temp paths, client ids, build timestamps |
| noise | 46 | timings, rates, core counts and counts of operations done in a fixed time |

Differences not covered by a noise rule (classified by hand in SUMMARY-head.md):

- fresh-hunt/Bg2Pow53.base-21.txt
- fresh-hunt/Bg2Pow53.base-25.txt
- fresh-hunt/CountDuringCompaction.base-21.txt
- fresh-hunt/CountDuringCompaction.base-25.txt
- fresh-hunt/TsFresh.big.base-25.txt
- fresh-hunt/TsFresh.conc.base-25.txt
- fresh-hunt/TsFresh.matrix.base-25.txt
- fresh-hunt/TsFresh.base-25.txt

## Step 3: targeted checks
| program | build | JDK | summary line |
|---|---|---|---|
| CypherAbsenceDiff | O | 21 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| CypherAbsenceDiff | O | 25 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| CypherAbsenceDiff | N | 21 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| CypherAbsenceDiff | N | 25 | SUMMARY checks 12600 mismatches 0 errors 0 nonzero-answers 11967 |
| LiteralShapeDiff.seed11 | O | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed11 | O | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed11 | N | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed11 | N | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 115 |
| LiteralShapeDiff.seed5 | O | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |
| LiteralShapeDiff.seed5 | O | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |
| LiteralShapeDiff.seed5 | N | 21 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |
| LiteralShapeDiff.seed5 | N | 25 | SUMMARY checks 3455 mismatches 0 errors-in-on 106 |

## Fresh-code hunt programs rerun on both builds (out/fresh-hunt)
| program | build | JDK | result line |
|---|---|---|---|
| Bg2Pow53 | O | 21 | 2 of 16 statements differ from the document twin |
| Bg2Pow53 | O | 25 | 2 of 16 statements differ from the document twin |
| Bg2Pow53 | N | 21 | 16 of 16 statements differ from the document twin |
| Bg2Pow53 | N | 25 | 16 of 16 statements differ from the document twin |
| CountDuringCompaction | O | 21 | queries 1185, below committed-before 0 (worst 0), above committed-after+400 29 (worst 800), went down 41, static-window count wrong 0 [count 30600 > committed-after+400 2 |
| CountDuringCompaction | O | 25 | queries 965, below committed-before 0 (worst 0), above committed-after+400 4 (worst 800), went down 60, static-window count wrong 0 [count 6600 > committed-after+400 5800 |
| CountDuringCompaction | N | 21 | queries 39881, below committed-before 0 (worst 0), above committed-after+400 44 (worst 800), went down 2340, static-window count wrong 0 [count 17400 > committed-after+40 |
| CountDuringCompaction | N | 25 | queries 42510, below committed-before 0 (worst 0), above committed-after+400 51 (worst 800), went down 2989, static-window count wrong 0 [count 21000 > committed-after+40 |
| GavFresh.3000 | N | 21 | SUMMARY BAD 18 of 268 checks |
| GavFresh.3000 | N | 25 | SUMMARY BAD 18 of 268 checks |
| GavFresh | N | 21 | SUMMARY BAD 19 of 267 checks |
| GavFresh | N | 25 | SUMMARY BAD 19 of 267 checks |
| GroupByCce | O | 21 | 0 ok lines, 0 bad |
| GroupByCce | O | 25 | 0 ok lines, 0 bad |
| GroupByCce | N | 21 | 0 ok lines, 0 bad |
| GroupByCce | N | 25 | 0 ok lines, 0 bad |
| ReopenDin.OFF | O | 21 | 6 ok lines, 0 bad |
| ReopenDin.OFF | O | 25 | 6 ok lines, 0 bad |
| ReopenDin.OFF | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.OFF | N | 25 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | O | 21 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | O | 25 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 21 | 6 ok lines, 0 bad |
| ReopenDin.SYNCHRONOUS | N | 25 | 6 ok lines, 0 bad |
| TsFresh | O | 25 | BAD 250 of 83457 |
| TsFresh.big | O | 25 | BAD 62 of 19419 |
| TsFresh.big | N | 25 | BAD 0 of 19419 |
| TsFresh.conc | O | 25 | BAD 2 of 4852 |
| TsFresh.conc | N | 25 | BAD 2 of 11160 |
| TsFresh.decimal | O | 25 | BAD 0 of 2 |
| TsFresh.decimal | N | 25 | BAD 0 of 2 |
| TsFresh.edge | O | 25 | BAD 0 of 45 |
| TsFresh.edge | N | 25 | BAD 0 of 45 |
| TsFresh.empty | O | 25 | BAD 0 of 64 |
| TsFresh.empty | N | 25 | BAD 0 of 64 |
| TsFresh.matrix | O | 25 | BAD 186 of 58257 |
| TsFresh.matrix | N | 25 | BAD 0 of 58257 |
| TsFresh | N | 25 | BAD 2 of 89543 |

kill -9 harnesses (out/crash-hunt; GavCrash write/kill/verify per update mode and edge flavor, TsCrash), JDK 25: verify stdout 'BAD n' counts
| run | O | N |
|---|---|---|
| gavcrash-v1-ASYNCHRONOUS-light | BAD 4 | BAD 4 |
| gavcrash-v1-ASYNCHRONOUS-regular | BAD 4 | BAD 4 |
| gavcrash-v1-OFF-light | OOM in verify | BAD 2 |
| gavcrash-v1-OFF-regular | OOM in verify | BAD 2 |
| gavcrash-v1-SYNCHRONOUS-light | BAD 4 | BAD 4 |
| gavcrash-v1-SYNCHRONOUS-regular | OOM in verify | BAD 4 |
| gavcrash-v2-ASYNCHRONOUS-light | OOM in verify | OOM in verify |
| gavcrash-v2-ASYNCHRONOUS-regular | OOM in verify | OOM in verify |
| gavcrash-v2-OFF-light | OOM in verify | OOM in verify |
| gavcrash-v2-OFF-regular | OOM in verify | OOM in verify |
| gavcrash-v2-SYNCHRONOUS-light | OOM in verify | OOM in verify |
| gavcrash-v2-SYNCHRONOUS-regular | OOM in verify | OOM in verify |
| tscrash-v1 | BAD 0 | BAD 0 |
| tscrash-v2 | BAD 0 | BAD 64 |
| tscrash-v3 | BAD 64 | BAD 64 |

## CrashLifecycle (kill -9, 4 rounds, JDK 25): N verify lines
- CrashLifecycle.r1.new-25.txt: RESULT open after kill -9: 618 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r2.new-25.txt: RESULT open after kill -9: 602 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r3.new-25.txt: RESULT open after kill -9: 672 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3
- CrashLifecycle.r4.new-25.txt: RESULT open after kill -9: 762 ms; RESULT after recovery vertices <N>, max pid <N>, missing 0, returned commits lost: none | vector self-miss 0/3

## Wrong-answer differential (wad/: Java oracle for graph and LSQB, DuckDB for documents and time series; N = main, O = prev/off)
| program | data (tag) | build | JDK | checks | mismatches against the Java oracle |
|---|---|---|---|---|---|
| GraphDiff3 | s3001-3060 | N f06711687a | 21 | 29160 | 0 |
| GraphDiff3 | s3001-3060 | N f06711687a | 25 | 29160 | 0 |
| GraphDiff3 | s3001-3060 | O 89100cb279 | 25 | 29160 | 0 |
| GraphDiff3 | s3061-3260 | N f06711687a | 25 | 97200 | 0 |
| GraphLaneDiff | s1001-1200 | N f06711687a | 21 | 433000 | 0 |
| GraphLaneDiff | s1001-1200 | N f06711687a | 25 | 433000 | 0 |
| GraphLaneDiff | s1001-1200 | O 89100cb279 | 25 | 433000 | 0 |
| LsqbDiff | s1001-1100 | N f06711687a | 21 | 16400 | 0 |
| LsqbDiff | s1001-1100 | N f06711687a | 25 | 16400 | 0 |
| LsqbDiff | s1001-1100 | O 89100cb279 | 25 | 16400 | 0 |
| LsqbScale | batch3000s17 | N f06711687a | 21 | 135 | 0 |
| LsqbScale | batch3000s17 | N f06711687a | 25 | 135 | 0 |
| LsqbScale | batch3000s17 | O 89100cb279 | 25 | 135 | 0 |
| LsqbScale | n3000s12 | N f06711687a | 21 | 135 | 0 |
| LsqbScale | n3000s12 | N f06711687a | 25 | 135 | 0 |
| LsqbScale | n3000s12 | O 89100cb279 | 25 | 135 | 0 |
| LsqbScale | n3000s13 | N f06711687a | 21 | 135 | 0 |
| LsqbScale | n3000s13 | N f06711687a | 25 | 135 | 0 |
| LsqbScale | n3000s13 | O 89100cb279 | 25 | 135 | 0 |
| LsqbScale | n3000s14 | N f06711687a | 21 | 135 | 0 |
| LsqbScale | n3000s14 | N f06711687a | 25 | 135 | 0 |
| LsqbScale | n3000s14 | O 89100cb279 | 25 | 135 | 0 |
| LsqbScale | n6000s15 | N f06711687a | 21 | 135 | 0 |
| LsqbScale | n6000s15 | N f06711687a | 25 | 135 | 0 |
| LsqbScale | n6000s15 | O 89100cb279 | 25 | 135 | 0 |
| ScaleGraphDiff | batch20000s14 | N f06711687a | 21 | 11349 | 0 |
| ScaleGraphDiff | batch20000s14 | N f06711687a | 25 | 11349 | 0 |
| ScaleGraphDiff | batch20000s14 | O 89100cb279 | 25 | 11349 | 0 |
| ScaleGraphDiff | batchstar3000s14 | N f06711687a | 21 | 1875 | 0 |
| ScaleGraphDiff | batchstar3000s14 | N f06711687a | 25 | 1875 | 0 |
| ScaleGraphDiff | batchstar3000s14 | O 89100cb279 | 25 | 1875 | 0 |
| ScaleGraphDiff | hubloops8000s15 | N f06711687a | 21 | 1872 | 0 |
| ScaleGraphDiff | hubloops8000s15 | N f06711687a | 25 | 1872 | 0 |
| ScaleGraphDiff | hubloops8000s15 | O 89100cb279 | 25 | 1872 | 0 |
| ScaleGraphDiff | n20000s12 | N f06711687a | 21 | 11349 | 0 |
| ScaleGraphDiff | n20000s12 | N f06711687a | 25 | 11349 | 0 |
| ScaleGraphDiff | n20000s12 | O 89100cb279 | 25 | 11349 | 0 |
| ScaleGraphDiff | n5000s13 | N f06711687a | 21 | 9474 | 0 |
| ScaleGraphDiff | n5000s13 | N f06711687a | 25 | 9474 | 0 |
| ScaleGraphDiff | n5000s13 | O 89100cb279 | 25 | 9474 | 0 |
| ScaleGraphDiff | star3000s12 | N f06711687a | 21 | 1875 | 0 |
| ScaleGraphDiff | star3000s12 | N f06711687a | 25 | 1875 | 0 |
| ScaleGraphDiff | star3000s12 | O 89100cb279 | 25 | 1875 | 0 |

Total main: 1131258 checks, 0 mismatches

Total prev: 517029 checks, 0 mismatches

Documents and time series (DuckDB oracle):
| family | build | JDK | runs | statements compared | agree | differences |
|---|---|---|---|---|---|---|
| churn | N f06711687a | 25 | 2 | 22415 | 22415 | 0 |
| churn | O 89100cb279 | 25 | 2 | 22415 | 22415 | 0 |
| dbl | N f06711687a | 25 | 1 | 711 | 711 | 0 |
| dbl | O 89100cb279 | 25 | 1 | 711 | 711 | 0 |
| dec | N f06711687a | 25 | 1 | 24 | 24 | 0 |
| dec | O 89100cb279 | 25 | 1 | 24 | 24 | 0 |
| docs | N f06711687a | 21 | 3 | 2271 | 2256 | 15 |
| docs | N f06711687a | 25 | 9 | 6813 | 6768 | 45 |
| docs | O 89100cb279 | 21 | 3 | 2271 | 2256 | 15 |
| docs | O 89100cb279 | 25 | 9 | 6813 | 6768 | 45 |
| idx | N f06711687a | 25 | 2 | 7630 | 7630 | 0 |
| idx | O 89100cb279 | 25 | 2 | 7630 | 7630 | 0 |
| merge | N f06711687a | 25 | 2 | 3178 | 3177 | 1 |
| merge | O 89100cb279 | 25 | 2 | 3178 | 3177 | 1 |
| oltp | N f06711687a | 21 | 1 | 12194 | 12194 | 0 |
| oltp | N f06711687a | 25 | 3 | 36582 | 36582 | 0 |
| oltp | O 89100cb279 | 21 | 1 | 12194 | 12194 | 0 |
| oltp | O 89100cb279 | 25 | 3 | 36582 | 36582 | 0 |
| ts | N f06711687a | 21 | 4 | 5152 | 5152 | 0 |
| ts | N f06711687a | 25 | 9 | 11322 | 11321 | 1 |
| ts | O 89100cb279 | 21 | 4 | 5152 | 5152 | 0 |
| ts | O 89100cb279 | 25 | 9 | 11322 | 11321 | 1 |
| tsdoc | N f06711687a | 25 | 1 | 473 | 473 | 0 |
| tsdoc | O 89100cb279 | 25 | 1 | 473 | 473 | 0 |

Differences that are not the HAVING parse error or the served 2^53-1 ms timestamp text (both known): 1
   ('merge-r8-n4000-h50-s3228-m1', 'F.before_merge.topn_win[DESC,1767225600000,1767229200000]', 'wrong-answer') 2

```
family, build, jdk: runs, queries compared, agree, differences
  ('churn', 'N', '25') [2, 22415, 22415, 0]
  ('churn', 'O', '25') [2, 22415, 22415, 0]
  ('dbl', 'N', '25') [1, 711, 711, 0]
  ('dbl', 'O', '25') [1, 711, 711, 0]
  ('dec', 'N', '25') [1, 24, 24, 0]
  ('dec', 'O', '25') [1, 24, 24, 0]
  ('docs', 'N', '21') [3, 2271, 2256, 15]
  ('docs', 'N', '25') [9, 6813, 6768, 45]
  ('docs', 'O', '21') [3, 2271, 2256, 15]
  ('docs', 'O', '25') [9, 6813, 6768, 45]
  ('idx', 'N', '25') [2, 7630, 7630, 0]
  ('idx', 'O', '25') [2, 7630, 7630, 0]
  ('merge', 'N', '25') [2, 3178, 3177, 1]
  ('merge', 'O', '25') [2, 3178, 3177, 1]
  ('oltp', 'N', '21') [1, 12194, 12194, 0]
  ('oltp', 'N', '25') [3, 36582, 36582, 0]
  ('oltp', 'O', '21') [1, 12194, 12194, 0]
  ('oltp', 'O', '25') [3, 36582, 36582, 0]
  ('ts', 'N', '21') [4, 5152, 5152, 0]
  ('ts', 'N', '25') [9, 11322, 11321, 1]
  ('ts', 'O', '21') [4, 5152, 5152, 0]
  ('ts', 'O', '25') [9, 11322, 11321, 1]
  ('tsdoc', 'N', '25') [1, 473, 473, 0]
  ('tsdoc', 'O', '25') [1, 473, 473, 0]
TOTAL runs, compared, agree, differences: [76, 217530, 217406, 124]

```

## Step 2: interleaved A/B timing (A = O, B = N; tools/ab.py, round 0 dropped, --noise ~/build-scratch/laptop_noise.jsonl)
| figure set | figures | clean pairs (min..max) | N worse | N better | no difference | too few pairs |
|---|---|---|---|---|---|---|
| bis-cold-2384a46e52-jdk25 | 20 | 17..17 | 8 | 0 | 12 | 0 |
| bis-cold-2b0a7a636f-jdk25 | 20 | 20..20 | 0 | 1 | 19 | 0 |
| bis-cold-3f2b05217d-jdk25 | 20 | 18..18 | 9 | 2 | 9 | 0 |
| bis-cold-77588b8dc6-jdk25 | 20 | 18..18 | 9 | 1 | 10 | 0 |
| bis-cold-dcc1e83f42-jdk25 | 20 | 18..18 | 12 | 0 | 8 | 0 |
| bis-gav-48b6b2e5cf-jdk25 | 22 | 9..9 | 0 | 0 | 22 | 0 |
| bis-gav-77588b8dc6-jdk25 | 22 | 12..12 | 5 | 1 | 16 | 0 |
| bis-gav-aad307770d-jdk25 | 22 | 8..8 | 0 | 2 | 20 | 0 |
| bis-sql-cic-11f2d4e5d1-jdk25 | 5 | 10..10 | 1 | 1 | 3 | 0 |
| bis-sql-cic-2384a46e52-jdk25 | 5 | 8..8 | 1 | 0 | 4 | 0 |
| bis-sql-cic-2b0a7a636f-jdk25 | 5 | 10..10 | 2 | 0 | 3 | 0 |
| bis-sql-cic-3f2b05217d-jdk25 | 5 | 12..12 | 1 | 3 | 1 | 0 |
| bis-sql-cic-77588b8dc6-jdk25 | 5 | 11..11 | 3 | 0 | 2 | 0 |
| bis-sql-cic-dcc1e83f42-jdk25 | 5 | 11..11 | 3 | 0 | 2 | 0 |
| coldcypher-jdk25 | 20 | 23..23 | 11 | 1 | 8 | 0 |
| cypherindexedcount-jdk21 | 5 | 13..13 | 1 | 2 | 2 | 0 |
| cypherindexedcount-jdk25 | 5 | 12..12 | 1 | 3 | 1 | 0 |
| cyphernestsoe-jdk21 | 10 | 11..11 | 2 | 1 | 7 | 0 |
| cyphernestsoe-jdk25 | 10 | 11..11 | 3 | 0 | 7 | 0 |
| cypherpointlookupparams-jdk25 | 8 | 10..10 | 1 | 4 | 3 | 0 |
| cypherwrites-createset-jdk25 | 4 | 11..11 | 0 | 0 | 4 | 0 |
| cypherwrites-mergeprops-jdk25 | 6 | 9..9 | 0 | 0 | 6 | 0 |
| expandcount-jdk25 | 6 | 11..11 | 0 | 0 | 6 | 0 |
| gavasyncreopen-jdk25 | 22 | 14..14 | 5 | 0 | 17 | 0 |
| gavlifecycle-jdk25 | 45 | 0..14 | 2 | 0 | 43 | 0 |
| gavlsqbshape-jdk25 | 12 | 10..10 | 0 | 1 | 11 | 0 |
| gavplancache-jdk25 | 21 | 12..12 | 2 | 1 | 18 | 0 |
| literalchurn-jdk25 | 12 | 10..10 | 0 | 11 | 1 | 0 |
| lsqbq4q7-jdk21 | 10 | 13..13 | 1 | 0 | 9 | 0 |
| lsqbq4q7-jdk25 | 10 | 12..12 | 0 | 0 | 10 | 0 |
| minmaxsql-jdk21 | 18 | 10..10 | 5 | 2 | 11 | 0 |
| minmaxsql-jdk25 | 18 | 9..9 | 4 | 3 | 11 | 0 |
| prefixandmin-jdk25 | 8 | 9..9 | 0 | 0 | 8 | 0 |
| sqlnestguard-jdk21 | 19 | 10..11 | 10 | 0 | 9 | 0 |
| sqlnestguard-jdk25 | 22 | 0..12 | 11 | 0 | 8 | 3 |
| traversecost-jdk25 | 9 | 8..8 | 7 | 0 | 2 | 0 |
| tsfieldpredicate-jdk25 | 9 | 12..12 | 0 | 6 | 3 | 0 |
| tslastpoint-jdk25 | 4 | 12..12 | 1 | 0 | 3 | 0 |

Figures with an interval excluding 1.0 (ratio N/O; > 1 means N is worse):
| figure set | figure | clean pairs | median ratio N/O | 95% interval | verdict |
|---|---|---|---|---|---|
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 17 | 1.360 | [1.195, 1.843] | B worse by 19 to 84 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 17 | 3.436 | [2.692, 3.892] | B worse by 169 to 289 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 17 | 5.026 | [1.382, 6.056] | B worse by 38 to 506 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 17 | 1.381 | [1.332, 1.473] | B worse by 33 to 47 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 17 | 6.566 | [3.659, 8.100] | B worse by 266 to 710 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 17 | 1.320 | [1.212, 1.450] | B worse by 21 to 45 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 17 | 13.406 | [10.449, 15.753] | B worse by 945 to 1475 percent |
| bis-cold-2384a46e52-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 17 | 3.173 | [2.622, 4.834] | B worse by 162 to 383 percent |
| bis-cold-2b0a7a636f-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 20 | 0.760 | [0.713, 0.889] | B better by 11 to 29 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 4.001 | [3.024, 4.681] | B worse by 202 to 368 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 1.162 | [1.033, 3.779] | B worse by 3 to 278 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher max(a) calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 0.942 | [0.912, 0.966] | B better by 3 to 9 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher max(a) calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 0.949 | [0.912, 0.988] | B better by 1 to 9 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.300 | [1.194, 1.398] | B worse by 19 to 40 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 6.376 | [4.872, 9.693] | B worse by 387 to 869 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 1.184 | [1.087, 1.381] | B worse by 9 to 38 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.234 | [1.186, 1.308] | B worse by 19 to 31 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 13.657 | [9.956, 21.424] | B worse by 896 to 2042 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.283 | [1.141, 1.614] | B worse by 14 to 61 percent |
| bis-cold-3f2b05217d-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 4.058 | [2.883, 4.670] | B worse by 188 to 367 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.577 | [1.302, 1.789] | B worse by 30 to 79 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 3.808 | [2.887, 4.679] | B worse by 189 to 368 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 4.613 | [1.857, 6.299] | B worse by 86 to 530 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.410 | [1.380, 1.494] | B worse by 38 to 49 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 1, 'us')` | 18 | 0.827 | [0.753, 0.993] | B better by 1 to 25 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 6.298 | [5.014, 7.796] | B worse by 401 to 680 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.346 | [1.277, 1.444] | B worse by 28 to 44 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 11.375 | [8.506, 15.423] | B worse by 751 to 1442 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 2.897 | [2.429, 4.556] | B worse by 143 to 356 percent |
| bis-cold-77588b8dc6-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 1.206 | [1.063, 2.210] | B worse by 6 to 121 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.436 | [1.251, 1.825] | B worse by 25 to 82 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 1, 'us')` | 18 | 1.041 | [1.004, 1.085] | B worse by 0 to 9 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 3.649 | [1.800, 5.689] | B worse by 80 to 469 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher max(a) calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 1, 'us')` | 18 | 1.257 | [1.016, 1.656] | B worse by 2 to 66 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.283 | [1.112, 1.428] | B worse by 11 to 43 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 1.938 | [1.329, 2.206] | B worse by 33 to 121 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 1.394 | [1.203, 2.184] | B worse by 20 to 118 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.252 | [1.220, 1.335] | B worse by 22 to 34 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 1, 'us')` | 18 | 1.315 | [1.283, 1.481] | B worse by 28 to 48 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 18 | 1.384 | [1.218, 3.100] | B worse by 22 to 210 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 18 | 1.136 | [1.033, 1.238] | B worse by 3 to 24 percent |
| bis-cold-dcc1e83f42-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 18 | 1.308 | [1.077, 2.090] | B worse by 8 to 109 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 12 | 0.907 | [0.830, 0.968] | B better by 3 to 17 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 12 | 1.243 | [1.089, 1.588] | B worse by 9 to 59 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms')` | 12 | 1.016 | [1.004, 1.057] | B worse by 0 to 6 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 1, 'ms')` | 12 | 1.050 | [1.008, 1.100] | B worse by 1 to 10 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms')` | 12 | 1.042 | [1.027, 1.096] | B worse by 3 to 10 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 12 | 1.037 | [1.006, 1.096] | B worse by 1 to 10 percent |
| bis-gav-aad307770d-jdk25 | `('RESULT dropped and rebuilt in the reopened session <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms')` | 8 | 0.869 | [0.694, 0.997] | B better by 0 to 31 percent |
| bis-gav-aad307770d-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 8 | 0.865 | [0.654, 0.973] | B better by 3 to 35 percent |
| bis-sql-cic-11f2d4e5d1-jdk25 | `('RESULT cypher rows a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 0.979 | [0.922, 0.999] | B better by 0 to 8 percent |
| bis-sql-cic-11f2d4e5d1-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.156 | [1.120, 1.238] | B worse by 12 to 24 percent |
| bis-sql-cic-2384a46e52-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 8 | 1.152 | [1.074, 1.228] | B worse by 7 to 23 percent |
| bis-sql-cic-2b0a7a636f-jdk25 | `('RESULT cypher count a < <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.012 | [1.002, 1.032] | B worse by 0 to 3 percent |
| bis-sql-cic-2b0a7a636f-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 10 | 1.062 | [1.043, 1.113] | B worse by 4 to 11 percent |
| bis-sql-cic-3f2b05217d-jdk25 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.919 | [0.874, 0.942] | B better by 6 to 13 percent |
| bis-sql-cic-3f2b05217d-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.852 | [0.801, 0.908] | B better by 9 to 20 percent |
| bis-sql-cic-3f2b05217d-jdk25 | `('RESULT cypher rows a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.966 | [0.910, 1.000] | B better by 0 to 9 percent |
| bis-sql-cic-3f2b05217d-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 1.169 | [1.130, 1.241] | B worse by 13 to 24 percent |
| bis-sql-cic-77588b8dc6-jdk25 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.049 | [1.009, 1.152] | B worse by 1 to 15 percent |
| bis-sql-cic-77588b8dc6-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.076 | [1.012, 1.087] | B worse by 1 to 9 percent |
| bis-sql-cic-77588b8dc6-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.180 | [1.099, 1.257] | B worse by 10 to 26 percent |
| bis-sql-cic-dcc1e83f42-jdk25 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.066 | [1.024, 1.177] | B worse by 2 to 18 percent |
| bis-sql-cic-dcc1e83f42-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.085 | [1.048, 1.117] | B worse by 5 to 12 percent |
| bis-sql-cic-dcc1e83f42-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 11 | 1.130 | [1.081, 1.185] | B worse by 8 to 18 percent |
| coldcypher-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 23 | 1.104 | [1.026, 1.150] | B worse by 3 to 15 percent |
| coldcypher-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 23 | 2.912 | [2.775, 4.094] | B worse by 177 to 309 percent |
| coldcypher-jdk25 | `('RESULT cypher count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 23 | 4.246 | [1.555, 5.451] | B worse by 55 to 445 percent |
| coldcypher-jdk25 | `('RESULT cypher max(a) calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 23 | 0.969 | [0.951, 0.987] | B better by 1 to 5 percent |
| coldcypher-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 23 | 1.345 | [1.308, 1.374] | B worse by 31 to 37 percent |
| coldcypher-jdk25 | `('RESULT cypher min(a) a > <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 23 | 5.444 | [3.755, 7.065] | B worse by 276 to 607 percent |
| coldcypher-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 0, 'us')` | 23 | 1.297 | [1.222, 1.321] | B worse by 22 to 32 percent |
| coldcypher-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 23 | 11.271 | [9.367, 14.626] | B worse by 837 to 1363 percent |
| coldcypher-jdk25 | `('RESULT cypher order by limit calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 23 | 1.177 | [1.094, 1.379] | B worse by 9 to 38 percent |
| coldcypher-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 1, 'us')` | 23 | 1.142 | [1.054, 1.211] | B worse by 5 to 21 percent |
| coldcypher-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 2, 'us')` | 23 | 3.080 | [2.725, 5.188] | B worse by 172 to 419 percent |
| coldcypher-jdk25 | `('RESULT sql count a = <N> calls <N>-<N> p<N> <N> us (call <N> <N> us, call <N> <N> us, call <N> <N> us) #0', 3, 'us')` | 23 | 1.137 | [1.041, 1.195] | B worse by 4 to 20 percent |
| cypherindexedcount-jdk21 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 13 | 0.872 | [0.855, 0.902] | B better by 10 to 15 percent |
| cypherindexedcount-jdk21 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 13 | 0.876 | [0.830, 0.904] | B better by 10 to 17 percent |
| cypherindexedcount-jdk21 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 13 | 1.142 | [1.091, 1.201] | B worse by 9 to 20 percent |
| cypherindexedcount-jdk25 | `('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.876 | [0.851, 0.929] | B better by 7 to 15 percent |
| cypherindexedcount-jdk25 | `('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.850 | [0.813, 0.886] | B better by 11 to 19 percent |
| cypherindexedcount-jdk25 | `('RESULT cypher rows a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 0.969 | [0.946, 0.999] | B better by 0 to 5 percent |
| cypherindexedcount-jdk25 | `('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us')` | 12 | 1.175 | [1.102, 1.258] | B worse by 10 to 26 percent |
| cyphernestsoe-jdk21 | `('EXISTS { ... EXISTS { x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map l` | 11 | 0.978 | [0.965, 0.996] | B better by 0 to 4 percent |
| cyphernestsoe-jdk21 | `('MATCH (n:Person {id: <N>}) ... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Query has too many clauses - exceeds the maximu` | 11 | 1.130 | [1.041, 1.221] | B worse by 4 to 22 percent |
| cyphernestsoe-jdk21 | `('pattern parentheses x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map lit` | 11 | 3.000 | [1.333, 5.000] | B worse by 33 to 400 percent |
| cyphernestsoe-jdk25 | `('MATCH (n:Person {id: <N>}) ... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Query has too many clauses - exceeds the maximu` | 11 | 1.090 | [1.016, 2.129] | B worse by 2 to 113 percent |
| cyphernestsoe-jdk25 | `('expression parentheses x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map ` | 11 | 1.143 | [1.075, 1.203] | B worse by 7 to 20 percent |
| cyphernestsoe-jdk25 | `('pattern parentheses x<N> chars=<N> <N> ms com.arcadedb.exception.CommandParsingException [Expression is too deeply nested (parentheses, list/map lit` | 11 | 3.667 | [2.600, 5.000] | B worse by 160 to 400 percent |
| cypherpointlookupparams-jdk25 | `('Cypher, $id parameter', 0, 'ms')` | 10 | 1.107 | [1.020, 1.176] | B worse by 2 to 18 percent |
| cypherpointlookupparams-jdk25 | `('Cypher, embedded literal', 0, 'ms')` | 10 | 0.208 | [0.204, 0.225] | B better by 77 to 80 percent |
| cypherpointlookupparams-jdk25 | `('Cypher, embedded literal', 1, 'ms')` | 10 | 0.789 | [0.596, 0.973] | B better by 3 to 40 percent |
| cypherpointlookupparams-jdk25 | `('SQL, embedded literal', 0, 'ms')` | 10 | 0.349 | [0.336, 0.364] | B better by 64 to 66 percent |
| cypherpointlookupparams-jdk25 | `('SQL, embedded literal', 1, 'ms')` | 10 | 0.569 | [0.058, 0.794] | B better by 21 to 94 percent |
| gavasyncreopen-jdk25 | `('RESULT dropped and rebuilt in the reopened session <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms')` | 14 | 1.294 | [1.115, 1.403] | B worse by 11 to 40 percent |
| gavasyncreopen-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 14 | 1.198 | [1.001, 1.407] | B worse by 0 to 41 percent |
| gavasyncreopen-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 14 | 1.032 | [1.002, 1.063] | B worse by 0 to 6 percent |
| gavasyncreopen-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 14 | 1.038 | [1.018, 1.056] | B worse by 2 to 6 percent |
| gavasyncreopen-jdk25 | `('RESULT restored from disk <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 14 | 1.127 | [1.042, 1.330] | B worse by 4 to 33 percent |
| gavlifecycle-jdk25 | `('RESULT ASYNCHRONOUS mutated status at check BUILDING READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: database.lck(<N>K) #0', 0,` | 14 | 1.117 | [1.019, 1.360] | B worse by 2 to 36 percent |
| gavlifecycle-jdk25 | `('RESULT SYNCHRONOUS built status at check BUILDING READY after <N> ms | answer ok | first <N> ms, second <N> ms | disk: database.lck(<N>K) #0', 1, 'm` | 14 | 1.221 | [1.033, 1.725] | B worse by 3 to 72 percent |
| gavlsqbshape-jdk25 | `('TIME gav tagcreator nogav <N> ms view <N> ms #0', 1, 'ms')` | 10 | 0.828 | [0.671, 0.970] | B better by 3 to 33 percent |
| gavplancache-jdk25 | `('RESULT query only after READY: view READY, <N> warm runs <N> ms <N> ms <N> ms #0', 0, 'ms')` | 12 | 0.807 | [0.701, 0.939] | B better by 6 to 30 percent |
| gavplancache-jdk25 | `('RESULT query only after READY: view READY, <N> warm runs <N> ms <N> ms <N> ms #0', 2, 'ms')` | 12 | 1.225 | [1.084, 1.457] | B worse by 8 to 46 percent |
| gavplancache-jdk25 | `('RESULT right after a write (status BUILDING): <N> ms <N> ms <N> ms #0', 1, 'ms')` | 12 | 1.185 | [1.064, 1.506] | B worse by 6 to 51 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #0', 0, 'ms')` | 10 | 0.852 | [0.846, 0.920] | B better by 8 to 15 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #0', 1, 'ms')` | 10 | 0.862 | [0.828, 0.925] | B better by 7 to 17 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #1', 0, 'ms')` | 10 | 0.535 | [0.515, 0.540] | B better by 46 to 49 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #1', 1, 'ms')` | 10 | 0.460 | [0.443, 0.483] | B better by 52 to 56 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #2', 0, 'ms')` | 10 | 0.450 | [0.437, 0.458] | B better by 54 to 56 percent |
| literalchurn-jdk25 | `('RESULT cypher parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #2', 1, 'ms')` | 10 | 0.388 | [0.367, 0.424] | B better by 58 to 63 percent |
| literalchurn-jdk25 | `('RESULT sql parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #0', 0, 'ms')` | 10 | 0.532 | [0.506, 0.542] | B better by 46 to 49 percent |
| literalchurn-jdk25 | `('RESULT sql parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #0', 1, 'ms')` | 10 | 0.463 | [0.449, 0.506] | B better by 49 to 55 percent |
| literalchurn-jdk25 | `('RESULT sql parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #1', 0, 'ms')` | 10 | 0.973 | [0.904, 0.987] | B better by 1 to 10 percent |
| literalchurn-jdk25 | `('RESULT sql parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #2', 0, 'ms')` | 10 | 0.401 | [0.369, 0.430] | B better by 57 to 63 percent |
| literalchurn-jdk25 | `('RESULT sql parameterized lookup, <N> embedded-value lookups between calls: p<N> <N> ms p<N> <N> ms #2', 1, 'ms')` | 10 | 0.388 | [0.309, 0.435] | B better by 56 to 69 percent |
| lsqbq4q7-jdk21 | `('q<N> n=<N> median <N> ms min <N> ms #0', 0, 'ms')` | 13 | 1.119 | [1.061, 1.504] | B worse by 6 to 50 percent |
| minmaxsql-jdk21 | `('RESULT Cypher ORDER BY LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.865 | [0.757, 0.941] | B better by 6 to 24 percent |
| minmaxsql-jdk21 | `('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 0.924 | [0.818, 0.984] | B better by 2 to 18 percent |
| minmaxsql-jdk21 | `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.279 | [1.173, 1.307] | B worse by 17 to 31 percent |
| minmaxsql-jdk21 | `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.203 | [1.160, 1.291] | B worse by 16 to 29 percent |
| minmaxsql-jdk21 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.219 | [1.123, 1.299] | B worse by 12 to 30 percent |
| minmaxsql-jdk21 | `('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.192 | [1.127, 1.278] | B worse by 13 to 28 percent |
| minmaxsql-jdk21 | `('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 10 | 1.217 | [1.154, 1.304] | B worse by 15 to 30 percent |
| minmaxsql-jdk25 | `('RESULT Cypher ORDER BY LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 0.912 | [0.837, 0.953] | B better by 5 to 16 percent |
| minmaxsql-jdk25 | `('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 0.817 | [0.796, 0.861] | B better by 14 to 20 percent |
| minmaxsql-jdk25 | `('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 0.922 | [0.833, 0.979] | B better by 2 to 17 percent |
| minmaxsql-jdk25 | `('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 1.245 | [1.150, 1.468] | B worse by 15 to 47 percent |
| minmaxsql-jdk25 | `('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 1.256 | [1.111, 1.989] | B worse by 11 to 99 percent |
| minmaxsql-jdk25 | `('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 1.212 | [1.148, 1.302] | B worse by 15 to 30 percent |
| minmaxsql-jdk25 | `('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms')` | 9 | 1.181 | [1.073, 1.238] | B worse by 7 to 24 percent |
| sqlnestguard-jdk21 | `('<N> + <N> + ... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be execute` | 11 | 1.739 | [1.429, 1.900] | B worse by 43 to 90 percent |
| sqlnestguard-jdk21 | `('CASE WHEN true THEN x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of` | 11 | 1.800 | [1.667, 2.250] | B worse by 67 to 125 percent |
| sqlnestguard-jdk21 | `('list [ x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of <N> ...] #0'` | 11 | 2.000 | [1.833, 2.200] | B worse by 83 to 120 percent |
| sqlnestguard-jdk21 | `('m.k.k.k... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 11 | 1.737 | [1.375, 2.286] | B worse by 38 to 129 percent |
| sqlnestguard-jdk21 | `('m.k.k.k... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be executed...]` | 11 | 1.684 | [1.320, 2.389] | B worse by 32 to 139 percent |
| sqlnestguard-jdk21 | `('map {"a": x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of <N> ...] ` | 11 | 7.000 | [6.000, 8.000] | B worse by 500 to 700 percent |
| sqlnestguard-jdk21 | `('name.toLowerCase()... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 11 | 1.286 | [1.214, 1.818] | B worse by 21 to 82 percent |
| sqlnestguard-jdk21 | `('parentheses x<N> (guarded) chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth ` | 11 | 1.333 | [1.200, 2.000] | B worse by 20 to 100 percent |
| sqlnestguard-jdk21 | `('tags[<N>][<N>]... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 11 | 1.655 | [1.116, 2.000] | B worse by 12 to 100 percent |
| sqlnestguard-jdk21 | `('tags[<N>][<N>]... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be execu` | 11 | 1.733 | [1.404, 3.000] | B worse by 40 to 200 percent |
| sqlnestguard-jdk25 | `('<N> + <N> + ... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be execute` | 12 | 1.530 | [1.373, 1.983] | B worse by 37 to 98 percent |
| sqlnestguard-jdk25 | `('CASE WHEN true THEN x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 12 | 1.339 | [1.183, 2.062] | B worse by 18 to 106 percent |
| sqlnestguard-jdk25 | `('CASE WHEN true THEN x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of` | 12 | 1.833 | [1.464, 2.583] | B worse by 46 to 158 percent |
| sqlnestguard-jdk25 | `('list [ x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of <N> ...] #0'` | 12 | 2.100 | [1.833, 2.450] | B worse by 83 to 145 percent |
| sqlnestguard-jdk25 | `('m.k.k.k... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 12 | 1.281 | [1.029, 2.012] | B worse by 3 to 101 percent |
| sqlnestguard-jdk25 | `('m.k.k.k... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be executed...]` | 12 | 1.625 | [1.536, 1.943] | B worse by 54 to 94 percent |
| sqlnestguard-jdk25 | `('map {"a": x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [Expression nesting exceeds the maximum allowed depth of <N> ...] ` | 12 | 6.500 | [4.000, 7.000] | B worse by 300 to 600 percent |
| sqlnestguard-jdk25 | `('name.toLowerCase()... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 12 | 1.348 | [1.205, 1.561] | B worse by 21 to 56 percent |
| sqlnestguard-jdk25 | `('name.toLowerCase()... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be e` | 11 | 1.571 | [1.357, 1.800] | B worse by 36 to 80 percent |
| sqlnestguard-jdk25 | `('tags[<N>][<N>]... x<N> chars=<N> <N> ms OK rows=<N> #0', 0, 'ms')` | 12 | 1.296 | [1.026, 1.355] | B worse by 3 to 36 percent |
| sqlnestguard-jdk25 | `('tags[<N>][<N>]... x<N> chars=<N> <N> ms com.arcadedb.exception.CommandSQLParsingException [The statement is nested or chained too deeply to be execu` | 9 | 1.647 | [1.389, 2.826] | B worse by 39 to 183 percent |
| traversecost-jdk25 | `('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 8 | 1.058 | [1.048, 1.075] | B worse by 5 to 8 percent |
| traversecost-jdk25 | `('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms')` | 8 | 1.083 | [1.039, 1.103] | B worse by 4 to 10 percent |
| traversecost-jdk25 | `('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms')` | 8 | 1.057 | [1.047, 1.061] | B worse by 5 to 6 percent |
| traversecost-jdk25 | `('RESULT SQL traverse BREADTH_FIRST p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 0, 'ms')` | 8 | 1.118 | [1.110, 1.146] | B worse by 11 to 15 percent |
| traversecost-jdk25 | `('RESULT SQL traverse BREADTH_FIRST p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 1, 'us')` | 8 | 1.117 | [1.096, 1.137] | B worse by 10 to 14 percent |
| traversecost-jdk25 | `('RESULT SQL traverse p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 0, 'ms')` | 8 | 1.075 | [1.046, 1.112] | B worse by 5 to 11 percent |
| traversecost-jdk25 | `('RESULT SQL traverse p<N> <N> ms answers ok (<N> us per vertex reached; API <N>) #0', 1, 'us')` | 8 | 1.077 | [1.044, 1.123] | B worse by 4 to 12 percent |
| tsfieldpredicate-jdk25 | `('RESULT count, window + uu><N> median <N> ms | <N> ns per candidate sample | <N> counted (expected <N>) #0', 0, 'ms')` | 12 | 0.044 | [0.039, 0.052] | B better by 95 to 96 percent |
| tsfieldpredicate-jdk25 | `('RESULT count, window + uu><N> median <N> ms | <N> ns per candidate sample | <N> counted (expected <N>) #0', 1, 'ns')` | 12 | 0.044 | [0.039, 0.052] | B better by 95 to 96 percent |
| tsfieldpredicate-jdk25 | `('RESULT count, window only median <N> ms | <N> ns per candidate sample | <N> counted (expected <N>) #0', 0, 'ms')` | 12 | 0.001 | [0.001, 0.001] | B better by 100 to 100 percent |
| tsfieldpredicate-jdk25 | `('RESULT count, window only median <N> ms | <N> ns per candidate sample | <N> counted (expected <N>) #0', 1, 'ns')` | 12 | 0.001 | [0.001, 0.001] | B better by 100 to 100 percent |
| tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 0, 'ms')` | 12 | 0.301 | [0.279, 0.308] | B better by 69 to 72 percent |
| tsfieldpredicate-jdk25 | `('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected <N>) #0', 1, 'ns')` | 12 | 0.301 | [0.279, 0.308] | B better by 69 to 72 percent |
| tslastpoint-jdk25 | `('TIMESERIES type, last point <N> ms #0', 0, 'ms')` | 12 | 1.225 | [1.096, 1.276] | B worse by 10 to 28 percent |


### Bisect steps (A = O 89100cb279, B = the build named; prebuilt CI jars, 2b0a7a636f and dcc1e83f42 built for this sweep)
| step | figure | clean pairs | median ratio B/A | 95% interval | verdict |
|---|---|---|---|---|---|
| O vs 2b0a7a636f (log line 27) | Cypher point count, cold: calls 6-20 p50 | 20 | 1.143 | [0.975, 1.217] | no detectable difference |
| O vs 2b0a7a636f (log line 27) | SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0) | 20 | 1.000 | [0.976, 1.068] | no detectable difference |
| O vs dcc1e83f42 (log line 28) | Cypher point count, cold: calls 6-20 p50 | 18 | 1.436 | [1.251, 1.825] | B worse by 25 to 82 percent |
| O vs dcc1e83f42 (log line 28) | SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0) | 18 | 1.136 | [1.033, 1.238] | B worse by 3 to 24 percent |
| O vs 77588b8dc6 (log line 40) | Cypher point count, cold: calls 6-20 p50 | 18 | 1.577 | [1.302, 1.789] | B worse by 30 to 79 percent |
| O vs 77588b8dc6 (log line 40) | SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0) | 18 | 1.053 | [0.995, 1.180] | no detectable difference |
| O vs 3f2b05217d (log line 65) | Cypher point count, cold: calls 6-20 p50 | 18 | 1.079 | [0.966, 1.328] | no detectable difference |
| O vs 3f2b05217d (log line 65) | SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0) | 18 | 1.283 | [1.141, 1.614] | B worse by 14 to 61 percent |
| O vs 2384a46e52 (log line 77) | Cypher point count, cold: calls 6-20 p50 | 17 | 1.360 | [1.195, 1.843] | B worse by 19 to 84 percent |
| O vs 2384a46e52 (log line 77) | SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0) | 17 | 1.103 | [0.815, 1.265] | no detectable difference |
| O vs 2b0a7a636f (log line 27) | Cypher point count, steady state | 10 | 1.062 | [1.043, 1.113] | B worse by 4 to 11 percent |
| O vs 2b0a7a636f (log line 27) | SQL point count, steady state (CypherIndexedCount) | 10 | 0.985 | [0.952, 1.030] | no detectable difference |
| O vs dcc1e83f42 (log line 28) | Cypher point count, steady state | 11 | 1.085 | [1.048, 1.117] | B worse by 5 to 12 percent |
| O vs dcc1e83f42 (log line 28) | SQL point count, steady state (CypherIndexedCount) | 11 | 1.130 | [1.081, 1.185] | B worse by 8 to 18 percent |
| O vs 77588b8dc6 (log line 40) | Cypher point count, steady state | 11 | 1.076 | [1.012, 1.087] | B worse by 1 to 9 percent |
| O vs 77588b8dc6 (log line 40) | SQL point count, steady state (CypherIndexedCount) | 11 | 1.180 | [1.099, 1.257] | B worse by 10 to 26 percent |
| O vs 3f2b05217d (log line 65) | Cypher point count, steady state | 12 | 0.852 | [0.801, 0.908] | B better by 9 to 20 percent |
| O vs 3f2b05217d (log line 65) | SQL point count, steady state (CypherIndexedCount) | 12 | 1.169 | [1.130, 1.241] | B worse by 13 to 24 percent |
| O vs 11f2d4e5d1 (log line 71) | Cypher point count, steady state | 10 | 1.056 | [0.951, 1.090] | no detectable difference |
| O vs 11f2d4e5d1 (log line 71) | SQL point count, steady state (CypherIndexedCount) | 10 | 1.156 | [1.120, 1.238] | B worse by 12 to 24 percent |
| O vs 2384a46e52 (log line 77) | Cypher point count, steady state | 8 | 1.039 | [0.985, 1.120] | no detectable difference |
| O vs 2384a46e52 (log line 77) | SQL point count, steady state (CypherIndexedCount) | 8 | 1.152 | [1.074, 1.228] | B worse by 7 to 23 percent |


### GAV rebuild figures (GavAsyncReopen) bisected over 77588b8dc6, 48b6b2e5cf, aad307770d: verdict counts per build
| bis-gav-48b6b2e5cf-jdk25 | 22 | 9..9 | 0 | 0 | 22 | 0 |
| bis-gav-77588b8dc6-jdk25 | 22 | 12..12 | 5 | 1 | 16 | 0 |
| bis-gav-aad307770d-jdk25 | 22 | 8..8 | 0 | 2 | 20 | 0 |
| gavasyncreopen-jdk25 | 22 | 14..14 | 5 | 0 | 17 | 0 |
| bis-gav-77588b8dc6-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 12 | 0.907 | [0.830, 0.968] | B better by 3 to 17 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 12 | 1.243 | [1.089, 1.588] | B worse by 9 to 59 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms')` | 12 | 1.016 | [1.004, 1.057] | B worse by 0 to 6 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 1, 'ms')` | 12 | 1.050 | [1.008, 1.100] | B worse by 1 to 10 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms')` | 12 | 1.042 | [1.027, 1.096] | B worse by 3 to 10 percent |
| bis-gav-77588b8dc6-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 12 | 1.037 | [1.006, 1.096] | B worse by 1 to 10 percent |
| bis-gav-aad307770d-jdk25 | `('RESULT dropped and rebuilt in the reopened session <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms')` | 8 | 0.869 | [0.694, 0.997] | B better by 0 to 31 percent |
| bis-gav-aad307770d-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 8 | 0.865 | [0.654, 0.973] | B better by 3 to 35 percent |
| gavasyncreopen-jdk25 | `('RESULT dropped and rebuilt in the reopened session <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms')` | 14 | 1.294 | [1.115, 1.403] | B worse by 11 to 40 percent |
| gavasyncreopen-jdk25 | `('RESULT fresh build <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 14 | 1.198 | [1.001, 1.407] | B worse by 0 to 41 percent |
| gavasyncreopen-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 14 | 1.032 | [1.002, 1.063] | B worse by 0 to 6 percent |
| gavasyncreopen-jdk25 | `('RESULT no view <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms')` | 14 | 1.038 | [1.018, 1.056] | B worse by 2 to 6 percent |
| gavasyncreopen-jdk25 | `('RESULT restored from disk <N>-hop ms x<N>: <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms')` | 14 | 1.127 | [1.042, 1.330] | B worse by 4 to 33 percent |


### Probes (out-extra): {'SAME': 19, 'DIFFERS': 1, 'NEWMISSING': 0}
