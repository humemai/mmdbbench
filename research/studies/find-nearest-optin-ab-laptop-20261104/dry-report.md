# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)

**84 of 84 runs CHECK ok**

Every run also proves the path (the search statement drops the vector only on arm B in the opt_* forms; hits are lazy only there; lookups per call 0, and 10 only for opt_vec on B) and that the read-only open leaves the database files unchanged.

| tree W hash | tree A hash | tree B hash | libarcadedb.so sha256 (same in every tree) |
|---|---|---|---|
| 023207e5d0fbe89c2e710deed885af4876cdd580fa831d8f1fb551d935c0374f | 8ed66eb796e5b0f477fc61f1c1e73e9fa1393629e9b5d5bc33be63abd2bbde17 | 56a1dc91ac1079a35c4b2f5aaa5cf1d30a6643395c35f49d326091a1b513bdc5 | e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1 |

| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files touched | proof |
|---|---|---|---|---|---|---|---|---|
| 1536-dft_id | A | 0 | yes | 3 | 3.78875 | 7.33856 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_id | A | 1 | yes | 3 | 3.85617 | 7.18744 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_id | B | 0 | yes | 3 | 3.84813 | 7.60926 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_id | B | 1 | yes | 3 | 3.69682 | 7.37488 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_id | Z | 0 | yes | 3 | 3.63190 | 7.35958 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_id | Z | 1 | yes | 3 | 3.64523 | 6.79206 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | A | 0 | yes | 4 | 5.18840 | 8.38460 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | A | 1 | yes | 3 | 3.86035 | 7.48244 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | B | 0 | yes | 3 | 3.62505 | 6.95509 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | B | 1 | yes | 3 | 3.86159 | 7.32330 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | Z | 0 | yes | 3 | 3.63089 | 7.41424 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_none | Z | 1 | yes | 3 | 3.77103 | 6.80161 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | A | 0 | yes | 3 | 3.70712 | 6.98260 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | A | 1 | yes | 3 | 3.81979 | 6.79053 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | B | 0 | yes | 3 | 3.69551 | 7.20648 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | B | 1 | yes | 3 | 3.85463 | 7.45310 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | Z | 0 | yes | 3 | 3.72553 | 7.27200 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-dft_vec | Z | 1 | yes | 3 | 3.68075 | 7.03546 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_id | A | 0 | yes | 3 | 3.69982 | 6.65431 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_id | A | 1 | yes | 3 | 3.61218 | 7.35065 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_id | B | 0 | yes | 3 | 2.96765 | 5.34413 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-opt_id | B | 1 | yes | 3 | 2.94051 | 5.46825 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-opt_id | Z | 0 | yes | 3 | 3.85602 | 6.91852 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_id | Z | 1 | yes | 3 | 3.68618 | 6.83641 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_none | A | 0 | yes | 3 | 3.85842 | 7.38491 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_none | A | 1 | yes | 3 | 3.62492 | 7.36565 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_none | B | 0 | yes | 3 | 2.90369 | 5.23512 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-opt_none | B | 1 | yes | 3 | 3.15625 | 5.28033 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-opt_none | Z | 0 | yes | 3 | 3.70171 | 6.71664 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_none | Z | 1 | yes | 3 | 3.62884 | 7.35437 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_vec | A | 0 | yes | 3 | 3.56278 | 7.38399 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_vec | A | 1 | yes | 3 | 3.65120 | 6.75079 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_vec | B | 0 | yes | 3 | 3.70750 | 7.27946 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy None lookups_in_call 10 |
| 1536-opt_vec | B | 1 | yes | 3 | 3.59098 | 6.87336 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy None lookups_in_call 10 |
| 1536-opt_vec | Z | 0 | yes | 3 | 3.65537 | 7.36920 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-opt_vec | Z | 1 | yes | 3 | 3.77525 | 7.01005 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 1536-sql_id | A | 0 | yes | 3 | 2.93856 | 5.40281 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | A | 1 | yes | 3 | 2.83101 | 5.53326 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | B | 0 | yes | 3 | 2.82535 | 5.34709 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | B | 1 | yes | 3 | 2.94839 | 5.23336 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | Z | 0 | yes | 3 | 2.85555 | 5.30065 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | Z | 1 | yes | 3 | 2.85521 | 5.74756 | last-tx-id.bin,statistics.json | - |
| 256-dft_id | A | 0 | yes | 1 | 1.35363 | 2.21825 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_id | A | 1 | yes | 1 | 1.41366 | 1.87733 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_id | B | 0 | yes | 1 | 1.22674 | 1.80677 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_id | B | 1 | yes | 1 | 1.27087 | 1.84369 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_id | Z | 0 | yes | 1 | 1.31358 | 2.18385 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_id | Z | 1 | yes | 1 | 1.35003 | 1.92486 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | A | 0 | yes | 2 | 2.22147 | 3.58462 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | A | 1 | yes | 1 | 1.24275 | 2.12423 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | B | 0 | yes | 1 | 1.20014 | 1.87620 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | B | 1 | yes | 1 | 1.22387 | 2.00500 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | Z | 0 | yes | 1 | 1.20708 | 1.91520 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_none | Z | 1 | yes | 1 | 1.28378 | 2.10919 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | A | 0 | yes | 1 | 1.44132 | 2.04360 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | A | 1 | yes | 1 | 1.22950 | 1.98923 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | B | 0 | yes | 1 | 1.20256 | 1.98474 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | B | 1 | yes | 1 | 1.19313 | 1.77333 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | Z | 0 | yes | 1 | 1.32079 | 2.00649 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-dft_vec | Z | 1 | yes | 1 | 1.28186 | 2.13187 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_id | A | 0 | yes | 1 | 1.21411 | 2.05937 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_id | A | 1 | yes | 1 | 1.24920 | 1.82599 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_id | B | 0 | yes | 1 | 1.11843 | 1.69063 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-opt_id | B | 1 | yes | 1 | 1.06004 | 1.61956 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-opt_id | Z | 0 | yes | 1 | 1.24218 | 1.90411 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_id | Z | 1 | yes | 1 | 1.20638 | 1.88618 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_none | A | 0 | yes | 1 | 1.22962 | 1.77268 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_none | A | 1 | yes | 1 | 1.39945 | 2.03799 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_none | B | 0 | yes | 1 | 1.06409 | 1.79043 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-opt_none | B | 1 | yes | 1 | 1.07009 | 1.66327 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-opt_none | Z | 0 | yes | 1 | 1.32116 | 1.80946 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_none | Z | 1 | yes | 1 | 1.34029 | 1.84681 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_vec | A | 0 | yes | 1 | 1.44020 | 1.96428 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_vec | A | 1 | yes | 1 | 1.23871 | 1.84455 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_vec | B | 0 | yes | 1 | 1.52438 | 2.34773 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy None lookups_in_call 10 |
| 256-opt_vec | B | 1 | yes | 1 | 1.63328 | 2.34130 | last-tx-id.bin,statistics.json | statements 1 drops_vector True lazy None lookups_in_call 10 |
| 256-opt_vec | Z | 0 | yes | 1 | 1.27607 | 1.96349 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-opt_vec | Z | 1 | yes | 1 | 1.25339 | 1.78929 | last-tx-id.bin,statistics.json | statements 1 drops_vector False lazy None lookups_in_call 0 |
| 256-sql_id | A | 0 | yes | 1 | 1.14745 | 1.89471 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | A | 1 | yes | 1 | 0.96157 | 1.54634 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | B | 0 | yes | 1 | 1.11803 | 1.61765 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | B | 1 | yes | 1 | 1.07863 | 1.67163 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | Z | 0 | yes | 1 | 1.04844 | 1.72635 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | Z | 1 | yes | 1 | 1.11901 | 1.68881 | last-tx-id.bin,statistics.json | - |

| unit | round | arm vs A | same answers digest |
|---|---|---|---|
| 1536-dft_id | 0 | B | yes |
| 1536-dft_id | 0 | Z | yes |
| 1536-dft_id | 1 | B | yes |
| 1536-dft_id | 1 | Z | yes |
| 1536-dft_none | 0 | B | yes |
| 1536-dft_none | 0 | Z | yes |
| 1536-dft_none | 1 | B | yes |
| 1536-dft_none | 1 | Z | yes |
| 1536-dft_vec | 0 | B | yes |
| 1536-dft_vec | 0 | Z | yes |
| 1536-dft_vec | 1 | B | yes |
| 1536-dft_vec | 1 | Z | yes |
| 1536-opt_id | 0 | B | yes |
| 1536-opt_id | 0 | Z | yes |
| 1536-opt_id | 1 | B | yes |
| 1536-opt_id | 1 | Z | yes |
| 1536-opt_none | 0 | B | yes |
| 1536-opt_none | 0 | Z | yes |
| 1536-opt_none | 1 | B | yes |
| 1536-opt_none | 1 | Z | yes |
| 1536-opt_vec | 0 | B | yes |
| 1536-opt_vec | 0 | Z | yes |
| 1536-opt_vec | 1 | B | yes |
| 1536-opt_vec | 1 | Z | yes |
| 1536-sql_id | 0 | B | yes |
| 1536-sql_id | 0 | Z | yes |
| 1536-sql_id | 1 | B | yes |
| 1536-sql_id | 1 | Z | yes |
| 256-dft_id | 0 | B | yes |
| 256-dft_id | 0 | Z | yes |
| 256-dft_id | 1 | B | yes |
| 256-dft_id | 1 | Z | yes |
| 256-dft_none | 0 | B | yes |
| 256-dft_none | 0 | Z | yes |
| 256-dft_none | 1 | B | yes |
| 256-dft_none | 1 | Z | yes |
| 256-dft_vec | 0 | B | yes |
| 256-dft_vec | 0 | Z | yes |
| 256-dft_vec | 1 | B | yes |
| 256-dft_vec | 1 | Z | yes |
| 256-opt_id | 0 | B | yes |
| 256-opt_id | 0 | Z | yes |
| 256-opt_id | 1 | B | yes |
| 256-opt_id | 1 | Z | yes |
| 256-opt_none | 0 | B | yes |
| 256-opt_none | 0 | Z | yes |
| 256-opt_none | 1 | B | yes |
| 256-opt_none | 1 | Z | yes |
| 256-opt_vec | 0 | B | yes |
| 256-opt_vec | 0 | Z | yes |
| 256-opt_vec | 1 | B | yes |
| 256-opt_vec | 1 | Z | yes |
| 256-sql_id | 0 | B | yes |
| 256-sql_id | 0 | Z | yes |
| 256-sql_id | 1 | B | yes |
| 256-sql_id | 1 | Z | yes |

DRY OK
