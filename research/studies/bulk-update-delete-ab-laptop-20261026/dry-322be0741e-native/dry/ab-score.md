# ab.py score: write patterns for changing or removing many records (statement, loops, record API), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared. Each run is a fresh process on a fresh copy of the wheel's template database (copy not timed).

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / reference, < 1 means the compared arm is faster (time) or smaller (RSS, bytes). wall_s = pattern (last commit included) + db.close(); us_per_row = wall per touched row. gate = the figure that feeds the stop rule.

## 1. Pattern against the one statement (ref A, 50% of the rows)

| wheel | workload | pattern | gate | clean pairs | wall_s X/A [95% CI] | us_per_row X/A [95% CI] | verdict (gate figure) | peak RSS X/A | db bytes X/A [min, max] |
|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | Z A/A (statement again) | wall_s | 0 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | Z A/A (statement again) | wall_s | 0 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | Z A/A (statement again) | wall_s | 0 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | Z A/A (statement again) | wall_s | 0 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |

## 2. Loop against loop (ref B = SQL loop by key, tx 10,000)

| wheel | workload | compared | gate | clean pairs | wall_s X/B [95% CI] | us_per_row X/B [95% CI] | verdict (gate figure) | peak RSS X/B |
|---|---|---|---|---|---|---|---|---|
| jvm | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| jvm | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| jvm | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| jvm | del | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| jvm | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| native | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| native | del | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |

## 3. Share sweep of the statement (ref A = 50%)

| wheel | workload | share | rows touched | clean pairs | median wall s | median us/row | wall X/A [95% CI] | us_per_row X/A [95% CI] | per-row cost vs 50% |
|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | 1% | 1000 | 0 | 0.329 | 328.71 | - | - | - |
| jvm | upd | 10% | 10000 | 0 | 0.637 | 63.66 | - | - | - |
| jvm | upd | 50% | 50000 | - | 1.248 | 24.96 | 1 (reference) | 1 (reference) | - |
| jvm | upd | 100% | 100000 | 0 | 1.956 | 19.56 | - | - | - |
| jvm | del | 1% | 1000 | 0 | 0.472 | 472.13 | - | - | - |
| jvm | del | 10% | 10000 | 0 | 0.905 | 90.50 | - | - | - |
| jvm | del | 50% | 50000 | - | 2.116 | 42.32 | 1 (reference) | 1 (reference) | - |
| jvm | del | 100% | 100000 | 0 | 3.521 | 35.21 | - | - | - |
| native | upd | 1% | 1000 | 0 | 0.040 | 39.69 | - | - | - |
| native | upd | 10% | 10000 | 0 | 0.120 | 12.05 | - | - | - |
| native | upd | 50% | 50000 | - | 0.574 | 11.48 | 1 (reference) | 1 (reference) | - |
| native | upd | 100% | 100000 | 0 | 1.214 | 12.14 | - | - | - |
| native | del | 1% | 1000 | 0 | 0.125 | 125.47 | - | - | - |
| native | del | 10% | 10000 | 0 | 0.616 | 61.57 | - | - | - |
| native | del | 50% | 50000 | - | 2.554 | 51.07 | 1 (reference) | 1 (reference) | - |
| native | del | 100% | 100000 | 0 | 5.073 | 50.73 | - | - | - |

## 4. Absolute figures (median of the kept runs of rounds >= 1; not a ratio, no CI)

| wheel | workload | arm | runs | rows touched | wall s | phase s | close s | us/row | peak RSS MiB | db bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | A one statement (50%) | 1 | 50000 | 1.248 | 1.206 | 0.042 | 24.96 | 388 | 13305674 |
| jvm | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.512 | 2.466 | 0.046 | 50.25 | 336 | 13305674 |
| jvm | upd | C record API loop, tx 10,000 | 1 | 50000 | 1.874 | 1.829 | 0.045 | 37.47 | 287 | 13305674 |
| jvm | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 2.505 | 2.458 | 0.047 | 50.10 | 379 | 13305674 |
| jvm | upd | E SQL loop by key, ONE tx | 1 | 50000 | 2.541 | 2.493 | 0.048 | 50.81 | 504 | 13305674 |
| jvm | upd | Z A/A (statement again) | 1 | 50000 | 1.217 | 1.139 | 0.078 | 24.34 | 353 | 13305674 |
| jvm | upd | F statement 1% | 1 | 1000 | 0.329 | 0.280 | 0.049 | 328.71 | 189 | 13305674 |
| jvm | upd | G statement 10% | 1 | 10000 | 0.637 | 0.586 | 0.051 | 63.66 | 228 | 13305674 |
| jvm | upd | H statement 100% | 1 | 100000 | 1.956 | 1.875 | 0.081 | 19.56 | 452 | 13305674 |
| jvm | del | A one statement (50%) | 1 | 50000 | 2.116 | 2.061 | 0.055 | 42.32 | 692 | 14618705 |
| jvm | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.659 | 2.595 | 0.064 | 53.18 | 385 | 14618705 |
| jvm | del | C record API loop, tx 10,000 | 1 | 50000 | 2.129 | 2.071 | 0.058 | 42.58 | 394 | 14618705 |
| jvm | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.175 | 3.120 | 0.055 | 63.50 | 391 | 14618705 |
| jvm | del | Z A/A (statement again) | 1 | 50000 | 2.146 | 2.090 | 0.056 | 42.91 | 407 | 14618705 |
| jvm | del | F statement 1% | 1 | 1000 | 0.472 | 0.427 | 0.045 | 472.13 | 236 | 13305673 |
| jvm | del | G statement 10% | 1 | 10000 | 0.905 | 0.849 | 0.056 | 90.50 | 327 | 13568712 |
| jvm | del | H statement 100% | 1 | 100000 | 3.521 | 3.263 | 0.258 | 35.21 | 554 | 15798532 |
| native | upd | A one statement (50%) | 1 | 50000 | 0.574 | 0.558 | 0.016 | 11.48 | 265 | 13305656 |
| native | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 1.317 | 1.302 | 0.015 | 26.33 | 196 | 13305656 |
| native | upd | C record API loop, tx 10,000 | 1 | 50000 | 3.918 | 3.903 | 0.015 | 78.37 | 197 | 13305656 |
| native | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 1.335 | 1.321 | 0.014 | 26.71 | 195 | 13305656 |
| native | upd | E SQL loop by key, ONE tx | 1 | 50000 | 1.478 | 1.462 | 0.015 | 29.55 | 265 | 13305656 |
| native | upd | Z A/A (statement again) | 1 | 50000 | 0.573 | 0.558 | 0.015 | 11.46 | 265 | 13305656 |
| native | upd | F statement 1% | 1 | 1000 | 0.040 | 0.024 | 0.016 | 39.69 | 137 | 13305656 |
| native | upd | G statement 10% | 1 | 10000 | 0.120 | 0.104 | 0.016 | 12.05 | 181 | 13305656 |
| native | upd | H statement 100% | 1 | 100000 | 1.214 | 1.199 | 0.015 | 12.14 | 362 | 13305656 |
| native | del | A one statement (50%) | 1 | 50000 | 2.554 | 2.524 | 0.030 | 51.07 | 230 | 14618687 |
| native | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.231 | 2.204 | 0.027 | 44.62 | 195 | 14618687 |
| native | del | C record API loop, tx 10,000 | 1 | 50000 | 4.000 | 3.973 | 0.027 | 80.00 | 202 | 14618687 |
| native | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.233 | 3.205 | 0.028 | 64.67 | 224 | 14618687 |
| native | del | Z A/A (statement again) | 1 | 50000 | 2.551 | 2.522 | 0.029 | 51.03 | 230 | 14618687 |
| native | del | F statement 1% | 1 | 1000 | 0.125 | 0.107 | 0.019 | 125.47 | 184 | 13305655 |
| native | del | G statement 10% | 1 | 10000 | 0.616 | 0.581 | 0.035 | 61.57 | 210 | 13830838 |
| native | del | H statement 100% | 1 | 100000 | 5.073 | 4.920 | 0.153 | 50.73 | 272 | 16060682 |

## 5. Recommendation table (generated by the rule; per wheel and workload)

| wheel | workload | recommended pattern | median wall X/A [CI] | record API loop vs SQL loop (C/B) | transaction size (E/B): verdict, RSS E/B |
|---|---|---|---|---|---|
| jvm | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| jvm | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |

WEAK: jvm-upd A/A control: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); jvm-del A/A control: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-upd A/A control: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-del A/A control: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); jvm-upd sweep statement 1% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 10% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 1% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 1% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 10% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 10% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 100% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 1% wall_s: 0 clean pairs (need 10); native-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 10% wall_s: 0 clean pairs (need 10); native-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 100% wall_s: 0 clean pairs (need 10); native-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); native-del sweep statement 1% wall_s: 0 clean pairs (need 10); native-del sweep statement 1% us_per_row: 0 clean pairs (need 10); native-del sweep statement 10% wall_s: 0 clean pairs (need 10); native-del sweep statement 10% us_per_row: 0 clean pairs (need 10); native-del sweep statement 100% wall_s: 0 clean pairs (need 10); native-del sweep statement 100% us_per_row: 0 clean pairs (need 10)
