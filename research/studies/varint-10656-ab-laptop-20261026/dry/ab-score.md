# ab.py score: #10656 varint reads, wall time

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 = the compared arm is faster. gate = the figure that decides the PR claim (iterate_all). Z rows = A/A control (the base jar again).

| family | compared | phase | gate | clean pairs | median ratio | 95% CI | width | verdict |
|---|---|---|---|---|---|---|---|---|
| g1 | B (fix) | sql_filter_scan |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (fix) | iterate_all | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (fix) | index_lookup |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (fix) | graph_walk |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (fix) | sql_2hop |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A/A) | sql_filter_scan |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A/A) | iterate_all | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A/A) | index_lookup |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A/A) | graph_walk |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A/A) | sql_2hop |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (fix) | sql_filter_scan |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (fix) | iterate_all | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (fix) | index_lookup |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (fix) | graph_walk |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (fix) | sql_2hop |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A/A) | sql_filter_scan |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A/A) | iterate_all | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A/A) | index_lookup |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A/A) | graph_walk |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A/A) | sql_2hop |  | 0 | - | - | - | too few clean pairs (need >= 7) |

## Allocation and GC (information; median over rounds 1.., per run)

| family | phase | alloc MB A | alloc MB B | B/A | wall ms A (median) | wall ms B (median) | gc ms A | gc ms B | gc n A | gc n B |
|---|---|---|---|---|---|---|---|---|---|---|
| g1 | sql_filter_scan | 150.3 | 132.0 | 0.878 | 474 | 271 | 3 | 2 | 2 | 2 |
| g1 | iterate_all | 304.2 | 285.9 | 0.940 | 636 | 862 | 4 | 4 | 3 | 3 |
| g1 | index_lookup | 317.3 | 313.6 | 0.988 | 1000 | 993 | 2 | 7 | 4 | 4 |
| g1 | graph_walk | 172.7 | 160.2 | 0.928 | 314 | 344 | 4 | 1 | 2 | 2 |
| g1 | sql_2hop | 78.9 | 77.2 | 0.979 | 387 | 414 | 5 | 2 | 1 | 1 |
| ser | sql_filter_scan | 173.2 | 154.9 | 0.894 | 508 | 321 | 7 | 2 | 4 | 4 |
| ser | iterate_all | 352.3 | 334.0 | 0.948 | 566 | 652 | 2 | 2 | 9 | 8 |
| ser | index_lookup | 381.8 | 382.4 | 1.002 | 1154 | 1158 | 3 | 3 | 9 | 9 |
| ser | graph_walk | 203.7 | 192.3 | 0.944 | 345 | 363 | 1 | 1 | 5 | 5 |
| ser | sql_2hop | 93.1 | 91.5 | 0.983 | 412 | 374 | 1 | 1 | 2 | 2 |

## Verdict by the rule (generated)

NOT REPORTABLE (weak): rerun with OUT=ab2; no claim.


**Result: WEAK, not reportable (g1 A/A control (iterate_all): 0 clean pairs (need 10); g1 sql_filter_scan: 0 clean pairs on B/A (need 10); g1 iterate_all: 0 clean pairs on B/A (need 10); g1 index_lookup: 0 clean pairs on B/A (need 10); g1 graph_walk: 0 clean pairs on B/A (need 10); g1 sql_2hop: 0 clean pairs on B/A (need 10); ser A/A control (iterate_all): 0 clean pairs (need 10); ser sql_filter_scan: 0 clean pairs on B/A (need 10); ser iterate_all: 0 clean pairs on B/A (need 10); ser index_lookup: 0 clean pairs on B/A (need 10); ser graph_walk: 0 clean pairs on B/A (need 10); ser sql_2hop: 0 clean pairs on B/A (need 10)).**
