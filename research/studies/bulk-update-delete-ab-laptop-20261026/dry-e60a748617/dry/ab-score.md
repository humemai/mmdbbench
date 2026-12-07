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
| jvm | upd | 1% | 1000 | 0 | 0.331 | 331.48 | - | - | - |
| jvm | upd | 10% | 10000 | 0 | 0.710 | 71.00 | - | - | - |
| jvm | upd | 50% | 50000 | - | 1.421 | 28.42 | 1 (reference) | 1 (reference) | - |
| jvm | upd | 100% | 100000 | 0 | 2.022 | 20.22 | - | - | - |
| jvm | del | 1% | 1000 | 0 | 0.745 | 745.37 | - | - | - |
| jvm | del | 10% | 10000 | 0 | 1.298 | 129.79 | - | - | - |
| jvm | del | 50% | 50000 | - | 2.351 | 47.01 | 1 (reference) | 1 (reference) | - |
| jvm | del | 100% | 100000 | 0 | 4.112 | 41.12 | - | - | - |
| native | upd | 1% | 1000 | 0 | 0.035 | 35.11 | - | - | - |
| native | upd | 10% | 10000 | 0 | 0.120 | 11.98 | - | - | - |
| native | upd | 50% | 50000 | - | 0.675 | 13.51 | 1 (reference) | 1 (reference) | - |
| native | upd | 100% | 100000 | 0 | 1.331 | 13.31 | - | - | - |
| native | del | 1% | 1000 | 0 | 0.126 | 125.83 | - | - | - |
| native | del | 10% | 10000 | 0 | 0.706 | 70.56 | - | - | - |
| native | del | 50% | 50000 | - | 2.804 | 56.09 | 1 (reference) | 1 (reference) | - |
| native | del | 100% | 100000 | 0 | 5.841 | 58.41 | - | - | - |

## 4. Absolute figures (median of the kept runs of rounds >= 1; not a ratio, no CI)

| wheel | workload | arm | runs | rows touched | wall s | phase s | close s | us/row | peak RSS MiB | db bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | A one statement (50%) | 1 | 50000 | 1.421 | 1.376 | 0.044 | 28.42 | 332 | 13305674 |
| jvm | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.904 | 2.861 | 0.043 | 58.09 | 369 | 13305674 |
| jvm | upd | C record API loop, tx 10,000 | 1 | 50000 | 2.186 | 2.136 | 0.050 | 43.72 | 274 | 13305674 |
| jvm | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 3.274 | 3.232 | 0.042 | 65.48 | 357 | 13305674 |
| jvm | upd | E SQL loop by key, ONE tx | 1 | 50000 | 3.057 | 3.012 | 0.044 | 61.14 | 413 | 13305674 |
| jvm | upd | Z A/A (statement again) | 1 | 50000 | 1.532 | 1.486 | 0.046 | 30.63 | 358 | 13305674 |
| jvm | upd | F statement 1% | 1 | 1000 | 0.331 | 0.282 | 0.049 | 331.48 | 186 | 13305674 |
| jvm | upd | G statement 10% | 1 | 10000 | 0.710 | 0.655 | 0.055 | 71.00 | 228 | 13305674 |
| jvm | upd | H statement 100% | 1 | 100000 | 2.022 | 1.944 | 0.078 | 20.22 | 450 | 13305674 |
| jvm | del | A one statement (50%) | 1 | 50000 | 2.351 | 2.288 | 0.063 | 47.01 | 396 | 14618705 |
| jvm | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 3.600 | 3.528 | 0.072 | 72.01 | 416 | 14618705 |
| jvm | del | C record API loop, tx 10,000 | 1 | 50000 | 2.594 | 2.533 | 0.061 | 51.88 | 412 | 14618705 |
| jvm | del | E SQL loop by key, ONE tx | 1 | 50000 | 4.067 | 3.997 | 0.070 | 81.35 | 499 | 14618705 |
| jvm | del | Z A/A (statement again) | 1 | 50000 | 2.406 | 2.341 | 0.064 | 48.11 | 676 | 14618705 |
| jvm | del | F statement 1% | 1 | 1000 | 0.745 | 0.681 | 0.064 | 745.37 | 220 | 13305673 |
| jvm | del | G statement 10% | 1 | 10000 | 1.298 | 1.237 | 0.060 | 129.79 | 308 | 13568712 |
| jvm | del | H statement 100% | 1 | 100000 | 4.112 | 3.797 | 0.315 | 41.12 | 570 | 15798532 |
| native | upd | A one statement (50%) | 1 | 50000 | 0.675 | 0.666 | 0.010 | 13.51 | 250 | 13305656 |
| native | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 1.464 | 1.456 | 0.007 | 29.27 | 184 | 13305656 |
| native | upd | C record API loop, tx 10,000 | 1 | 50000 | 6.185 | 6.177 | 0.007 | 123.70 | 213 | 13305656 |
| native | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 1.505 | 1.498 | 0.007 | 30.09 | 180 | 13305656 |
| native | upd | E SQL loop by key, ONE tx | 1 | 50000 | 1.597 | 1.590 | 0.008 | 31.95 | 252 | 13305656 |
| native | upd | Z A/A (statement again) | 1 | 50000 | 0.642 | 0.629 | 0.013 | 12.83 | 250 | 13305656 |
| native | upd | F statement 1% | 1 | 1000 | 0.035 | 0.024 | 0.011 | 35.11 | 127 | 13305656 |
| native | upd | G statement 10% | 1 | 10000 | 0.120 | 0.109 | 0.011 | 11.98 | 166 | 13305656 |
| native | upd | H statement 100% | 1 | 100000 | 1.331 | 1.319 | 0.012 | 13.31 | 348 | 13305656 |
| native | del | A one statement (50%) | 1 | 50000 | 2.804 | 2.778 | 0.026 | 56.09 | 216 | 14618687 |
| native | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 2.469 | 2.431 | 0.038 | 49.38 | 182 | 14618687 |
| native | del | C record API loop, tx 10,000 | 1 | 50000 | 6.202 | 6.169 | 0.033 | 124.03 | 203 | 14618687 |
| native | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.553 | 3.510 | 0.043 | 71.06 | 212 | 14618687 |
| native | del | Z A/A (statement again) | 1 | 50000 | 2.799 | 2.772 | 0.026 | 55.98 | 216 | 14618687 |
| native | del | F statement 1% | 1 | 1000 | 0.126 | 0.110 | 0.016 | 125.83 | 170 | 13305655 |
| native | del | G statement 10% | 1 | 10000 | 0.706 | 0.642 | 0.064 | 70.56 | 197 | 13830838 |
| native | del | H statement 100% | 1 | 100000 | 5.841 | 5.623 | 0.218 | 58.41 | 261 | 16060682 |

## 5. Recommendation table (generated by the rule; per wheel and workload)

| wheel | workload | recommended pattern | median wall X/A [CI] | record API loop vs SQL loop (C/B) | transaction size (E/B): verdict, RSS E/B |
|---|---|---|---|---|---|
| jvm | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| jvm | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |

WEAK: jvm-upd A/A control: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); jvm-del A/A control: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-upd A/A control: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-del A/A control: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); jvm-upd sweep statement 1% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 10% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); jvm-upd sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 1% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 1% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 10% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 10% us_per_row: 0 clean pairs (need 10); jvm-del sweep statement 100% wall_s: 0 clean pairs (need 10); jvm-del sweep statement 100% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 1% wall_s: 0 clean pairs (need 10); native-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 10% wall_s: 0 clean pairs (need 10); native-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 100% wall_s: 0 clean pairs (need 10); native-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); native-del sweep statement 1% wall_s: 0 clean pairs (need 10); native-del sweep statement 1% us_per_row: 0 clean pairs (need 10); native-del sweep statement 10% wall_s: 0 clean pairs (need 10); native-del sweep statement 10% us_per_row: 0 clean pairs (need 10); native-del sweep statement 100% wall_s: 0 clean pairs (need 10); native-del sweep statement 100% us_per_row: 0 clean pairs (need 10)
