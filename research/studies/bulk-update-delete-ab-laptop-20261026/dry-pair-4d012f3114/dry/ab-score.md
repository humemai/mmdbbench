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
| jvm | del | B SQL loop by key, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | Z A/A (statement again) | wall_s | 1 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | B SQL loop by key, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | Z A/A (statement again) | wall_s | 1 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | Z A/A (statement again) | wall_s | 1 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |

## 2. Loop against loop (ref B = SQL loop by key, tx 10,000)

| wheel | workload | compared | gate | clean pairs | wall_s X/B [95% CI] | us_per_row X/B [95% CI] | verdict (gate figure) | peak RSS X/B |
|---|---|---|---|---|---|---|---|---|
| jvm | upd | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| jvm | upd | D UPSERT loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| jvm | upd | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - |
| jvm | del | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| jvm | del | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - |
| native | upd | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| native | del | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |

## 3. Share sweep of the statement (ref A = 50%)

| wheel | workload | share | rows touched | clean pairs | median wall s | median us/row | wall X/A [95% CI] | us_per_row X/A [95% CI] | per-row cost vs 50% |
|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | 1% | 1000 | 0 | 0.321 | 321.23 | - | - | - |
| jvm | upd | 10% | 10000 | 0 | 0.848 | 84.83 | - | - | - |
| jvm | upd | 50% | 50000 | - | 1.638 | 32.76 | 1 (reference) | 1 (reference) | - |
| jvm | upd | 100% | 100000 | 0 | 2.359 | 23.59 | - | - | - |
| jvm | del | 1% | 1000 | 1 | 0.561 | 560.72 | - | - | - |
| jvm | del | 10% | 10000 | 1 | 1.143 | 114.34 | - | - | - |
| jvm | del | 50% | 50000 | - | 2.667 | 53.35 | 1 (reference) | 1 (reference) | - |
| jvm | del | 100% | 100000 | 0 | 4.105 | 41.05 | - | - | - |
| native | upd | 1% | 1000 | 1 | 0.043 | 42.86 | - | - | - |
| native | upd | 10% | 10000 | 1 | 0.148 | 14.79 | - | - | - |
| native | upd | 50% | 50000 | - | 0.707 | 14.15 | 1 (reference) | 1 (reference) | - |
| native | upd | 100% | 100000 | 1 | 1.727 | 17.27 | - | - | - |
| native | del | 1% | 1000 | 0 | 0.139 | 138.93 | - | - | - |
| native | del | 10% | 10000 | 0 | 0.684 | 68.39 | - | - | - |
| native | del | 50% | 50000 | - | 2.873 | 57.46 | 1 (reference) | 1 (reference) | - |
| native | del | 100% | 100000 | 1 | 5.793 | 57.93 | - | - | - |

## 4. Absolute figures (median of the kept runs of rounds >= 1; not a ratio, no CI)

| wheel | workload | arm | runs | rows touched | wall s | phase s | close s | us/row | peak RSS MiB | db bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | A one statement (50%) | 1 | 50000 | 1.638 | 1.537 | 0.101 | 32.76 | 356 | 13305674 |
| jvm | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.969 | 2.908 | 0.061 | 59.38 | 397 | 13305674 |
| jvm | upd | C record API loop, tx 10,000 | 1 | 50000 | 2.251 | 2.197 | 0.054 | 45.02 | 310 | 13305674 |
| jvm | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 2.956 | 2.898 | 0.058 | 59.13 | 361 | 13305674 |
| jvm | upd | E SQL loop by key, ONE tx | 1 | 50000 | 3.263 | 3.202 | 0.061 | 65.27 | 412 | 13305674 |
| jvm | upd | Z A/A (statement again) | 1 | 50000 | 1.486 | 1.426 | 0.060 | 29.72 | 347 | 13305674 |
| jvm | upd | F statement 1% | 1 | 1000 | 0.321 | 0.266 | 0.055 | 321.23 | 184 | 13305674 |
| jvm | upd | G statement 10% | 1 | 10000 | 0.848 | 0.788 | 0.061 | 84.83 | 225 | 13305674 |
| jvm | upd | H statement 100% | 1 | 100000 | 2.359 | 2.308 | 0.051 | 23.59 | 472 | 13305674 |
| jvm | del | A one statement (50%) | 1 | 50000 | 2.667 | 2.598 | 0.070 | 53.35 | 766 | 14618705 |
| jvm | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 3.515 | 3.440 | 0.075 | 70.30 | 407 | 14618705 |
| jvm | del | C record API loop, tx 10,000 | 1 | 50000 | 2.520 | 2.445 | 0.075 | 50.40 | 311 | 14618705 |
| jvm | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.748 | 3.678 | 0.070 | 74.97 | 380 | 14618705 |
| jvm | del | Z A/A (statement again) | 1 | 50000 | 2.626 | 2.557 | 0.069 | 52.52 | 419 | 14618705 |
| jvm | del | F statement 1% | 1 | 1000 | 0.561 | 0.499 | 0.062 | 560.72 | 231 | 13305673 |
| jvm | del | G statement 10% | 1 | 10000 | 1.143 | 1.074 | 0.069 | 114.34 | 347 | 13568712 |
| jvm | del | H statement 100% | 1 | 100000 | 4.105 | 3.798 | 0.307 | 41.05 | 699 | 15798532 |
| native | upd | A one statement (50%) | 1 | 50000 | 0.707 | 0.691 | 0.016 | 14.15 | 247 | 13305674 |
| native | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 1.560 | 1.544 | 0.016 | 31.20 | 186 | 13305674 |
| native | upd | C record API loop, tx 10,000 | 1 | 50000 | 4.488 | 4.472 | 0.016 | 89.76 | 185 | 13305674 |
| native | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 1.533 | 1.517 | 0.016 | 30.65 | 186 | 13305674 |
| native | upd | E SQL loop by key, ONE tx | 1 | 50000 | 1.714 | 1.697 | 0.017 | 34.29 | 257 | 13305674 |
| native | upd | Z A/A (statement again) | 1 | 50000 | 0.716 | 0.700 | 0.015 | 14.31 | 249 | 13305674 |
| native | upd | F statement 1% | 1 | 1000 | 0.043 | 0.026 | 0.016 | 42.86 | 127 | 13305674 |
| native | upd | G statement 10% | 1 | 10000 | 0.148 | 0.131 | 0.017 | 14.79 | 170 | 13305674 |
| native | upd | H statement 100% | 1 | 100000 | 1.727 | 1.711 | 0.016 | 17.27 | 341 | 13305674 |
| native | del | A one statement (50%) | 1 | 50000 | 2.873 | 2.843 | 0.030 | 57.46 | 217 | 14618705 |
| native | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.465 | 2.437 | 0.028 | 49.30 | 185 | 14618705 |
| native | del | C record API loop, tx 10,000 | 1 | 50000 | 4.492 | 4.465 | 0.026 | 89.83 | 189 | 14618705 |
| native | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.502 | 3.473 | 0.029 | 70.05 | 209 | 14618705 |
| native | del | Z A/A (statement again) | 1 | 50000 | 2.883 | 2.851 | 0.032 | 57.66 | 218 | 14618705 |
| native | del | F statement 1% | 1 | 1000 | 0.139 | 0.119 | 0.020 | 138.93 | 172 | 13305673 |
| native | del | G statement 10% | 1 | 10000 | 0.684 | 0.655 | 0.029 | 68.39 | 199 | 13830856 |
| native | del | H statement 100% | 1 | 100000 | 5.793 | 5.621 | 0.172 | 57.93 | 255 | 16060700 |

## 5. Recommendation table (generated by the rule; per wheel and workload)

| wheel | workload | recommended pattern | median wall X/A [CI] | record API loop vs SQL loop (C/B) | transaction size (E/B): verdict, RSS E/B |
|---|---|---|---|---|---|
| jvm | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| jvm | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |

WEAK: jvm-upd A/A control: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); jvm-del A/A control: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs A: 1 clean pairs on wall_s (need 10); native-upd A/A control: 1 clean pairs on wall_s (need 10); native-upd SQL loop by key, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-del A/A control: 1 clean pairs on wall_s (need 10); native-del SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs A: 1 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs B: 1 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs B: 1 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); jvm-upd sweep statement 1% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 10% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 1% wall_s: 1 clean pairs (need 10); jvm-del sweep statement 1% us_per_row: 1 clean pairs (need 10); jvm-del sweep statement 10% wall_s: 1 clean pairs (need 10); jvm-del sweep statement 10% us_per_row: 1 clean pairs (need 10); jvm-del sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 100% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 1% wall_s: 1 clean pairs (need 10); native-upd sweep statement 1% us_per_row: 1 clean pairs (need 10); native-upd sweep statement 10% wall_s: 1 clean pairs (need 10); native-upd sweep statement 10% us_per_row: 1 clean pairs (need 10); native-upd sweep statement 100% wall_s: 1 clean pairs (need 10); native-upd sweep statement 100% us_per_row: 1 clean pairs (need 10); native-del sweep statement 1% wall_s: 0 clean pairs (need 10); native-del sweep statement 1% us_per_row: 0 clean pairs (need 10); native-del sweep statement 10% wall_s: 0 clean pairs (need 10); native-del sweep statement 10% us_per_row: 0 clean pairs (need 10); native-del sweep statement 100% wall_s: 1 clean pairs (need 10); native-del sweep statement 100% us_per_row: 1 clean pairs (need 10)
