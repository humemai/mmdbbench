# ab.py score: write patterns for changing or removing many records (statement, loops, record API), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared. Each run is a fresh process on a fresh copy of the wheel's template database (copy not timed).

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / reference, < 1 means the compared arm is faster (time) or smaller (RSS, bytes). wall_s = pattern (last commit included) + db.close(); us_per_row = wall per touched row. gate = the figure that feeds the stop rule.

## 1. Pattern against the one statement (ref A, 50% of the rows)

| wheel | workload | pattern | gate | clean pairs | wall_s X/A [95% CI] | us_per_row X/A [95% CI] | verdict (gate figure) | peak RSS X/A | db bytes X/A [min, max] |
|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | B SQL loop by key, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | D UPSERT loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | upd | Z A/A (statement again) | wall_s | 1 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | B SQL loop by key, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| jvm | del | Z A/A (statement again) | wall_s | 1 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | B SQL loop by key, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | upd | Z A/A (statement again) | wall_s | 0 | - | - | A/A: NOT clean | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
| native | del | B SQL loop by key, tx 10,000 | wall_s | 1 | - | - | no data | - (A/A RSS not within 0.90..1.10: not trusted) | 1.0000 [1.0000, 1.0000] |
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
| jvm | del | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| native | upd | C record API loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | upd | D UPSERT loop, tx 10,000 | wall_s | 0 | - | - | no data | - |
| native | upd | E SQL loop by key, ONE tx | wall_s | 0 | - | - | no data | - |
| native | del | C record API loop, tx 10,000 | wall_s | 1 | - | - | no data | - |
| native | del | E SQL loop by key, ONE tx | wall_s | 1 | - | - | no data | - |

## 3. Share sweep of the statement (ref A = 50%)

| wheel | workload | share | rows touched | clean pairs | median wall s | median us/row | wall X/A [95% CI] | us_per_row X/A [95% CI] | per-row cost vs 50% |
|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | 1% | 1000 | 1 | 0.315 | 314.84 | - | - | - |
| jvm | upd | 10% | 10000 | 1 | 0.712 | 71.15 | - | - | - |
| jvm | upd | 50% | 50000 | - | 1.560 | 31.20 | 1 (reference) | 1 (reference) | - |
| jvm | upd | 100% | 100000 | 1 | 2.005 | 20.05 | - | - | - |
| jvm | del | 1% | 1000 | 1 | 0.574 | 573.68 | - | - | - |
| jvm | del | 10% | 10000 | 1 | 1.066 | 106.59 | - | - | - |
| jvm | del | 50% | 50000 | - | 2.661 | 53.23 | 1 (reference) | 1 (reference) | - |
| jvm | del | 100% | 100000 | 1 | 4.138 | 41.38 | - | - | - |
| native | upd | 1% | 1000 | 0 | 0.042 | 42.49 | - | - | - |
| native | upd | 10% | 10000 | 0 | 0.139 | 13.92 | - | - | - |
| native | upd | 50% | 50000 | - | 0.626 | 12.51 | 1 (reference) | 1 (reference) | - |
| native | upd | 100% | 100000 | 0 | 1.180 | 11.80 | - | - | - |
| native | del | 1% | 1000 | 1 | 0.109 | 108.52 | - | - | - |
| native | del | 10% | 10000 | 1 | 0.489 | 48.91 | - | - | - |
| native | del | 50% | 50000 | - | 2.011 | 40.22 | 1 (reference) | 1 (reference) | - |
| native | del | 100% | 100000 | 0 | 4.003 | 40.03 | - | - | - |

## 4. Absolute figures (median of the kept runs of rounds >= 1; not a ratio, no CI)

| wheel | workload | arm | runs | rows touched | wall s | phase s | close s | us/row | peak RSS MiB | db bytes |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | upd | A one statement (50%) | 1 | 50000 | 1.560 | 1.507 | 0.052 | 31.20 | 324 | 13305674 |
| jvm | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 3.017 | 2.963 | 0.054 | 60.34 | 416 | 13305674 |
| jvm | upd | C record API loop, tx 10,000 | 1 | 50000 | 1.977 | 1.928 | 0.049 | 39.54 | 320 | 13305674 |
| jvm | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 2.911 | 2.857 | 0.053 | 58.22 | 408 | 13305674 |
| jvm | upd | E SQL loop by key, ONE tx | 1 | 50000 | 3.034 | 2.978 | 0.057 | 60.69 | 398 | 13305674 |
| jvm | upd | Z A/A (statement again) | 1 | 50000 | 1.435 | 1.384 | 0.051 | 28.71 | 357 | 13305674 |
| jvm | upd | F statement 1% | 1 | 1000 | 0.315 | 0.257 | 0.058 | 314.84 | 195 | 13305674 |
| jvm | upd | G statement 10% | 1 | 10000 | 0.712 | 0.647 | 0.065 | 71.15 | 236 | 13305674 |
| jvm | upd | H statement 100% | 1 | 100000 | 2.005 | 1.948 | 0.057 | 20.05 | 483 | 13305674 |
| jvm | del | A one statement (50%) | 1 | 50000 | 2.661 | 2.599 | 0.063 | 53.23 | 813 | 14618705 |
| jvm | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 3.493 | 3.432 | 0.061 | 69.86 | 447 | 14618705 |
| jvm | del | C record API loop, tx 10,000 | 1 | 50000 | 2.502 | 2.433 | 0.069 | 50.04 | 329 | 14618705 |
| jvm | del | E SQL loop by key, ONE tx | 1 | 50000 | 3.992 | 3.932 | 0.059 | 79.83 | 397 | 14618705 |
| jvm | del | Z A/A (statement again) | 1 | 50000 | 2.356 | 2.286 | 0.071 | 47.13 | 423 | 14618705 |
| jvm | del | F statement 1% | 1 | 1000 | 0.574 | 0.521 | 0.053 | 573.68 | 224 | 13305673 |
| jvm | del | G statement 10% | 1 | 10000 | 1.066 | 1.004 | 0.062 | 106.59 | 305 | 13568712 |
| jvm | del | H statement 100% | 1 | 100000 | 4.138 | 3.790 | 0.348 | 41.38 | 786 | 15798493 |
| native | upd | A one statement (50%) | 1 | 50000 | 0.626 | 0.609 | 0.017 | 12.51 | 265 | 13305674 |
| native | upd | B SQL loop by key, tx 10,000 | 1 | 50000 | 1.261 | 1.246 | 0.016 | 25.23 | 198 | 13305674 |
| native | upd | C record API loop, tx 10,000 | 1 | 50000 | 5.505 | 5.488 | 0.017 | 110.09 | 199 | 13305674 |
| native | upd | D UPSERT loop, tx 10,000 | 1 | 50000 | 1.270 | 1.253 | 0.016 | 25.40 | 199 | 13305674 |
| native | upd | E SQL loop by key, ONE tx | 1 | 50000 | 1.433 | 1.416 | 0.017 | 28.66 | 271 | 13305674 |
| native | upd | Z A/A (statement again) | 1 | 50000 | 0.591 | 0.575 | 0.016 | 11.81 | 262 | 13305674 |
| native | upd | F statement 1% | 1 | 1000 | 0.042 | 0.025 | 0.017 | 42.49 | 138 | 13305674 |
| native | upd | G statement 10% | 1 | 10000 | 0.139 | 0.121 | 0.018 | 13.92 | 182 | 13305674 |
| native | upd | H statement 100% | 1 | 100000 | 1.180 | 1.164 | 0.016 | 11.80 | 343 | 13305674 |
| native | del | A one statement (50%) | 1 | 50000 | 2.011 | 1.981 | 0.031 | 40.22 | 226 | 14618705 |
| native | del | B SQL loop by key, tx 10,000 | 1 | 50000 | 1.846 | 1.818 | 0.028 | 36.92 | 198 | 14618705 |
| native | del | C record API loop, tx 10,000 | 1 | 50000 | 2.857 | 2.827 | 0.030 | 57.13 | 198 | 14618705 |
| native | del | E SQL loop by key, ONE tx | 1 | 50000 | 2.559 | 2.524 | 0.035 | 51.18 | 222 | 14618705 |
| native | del | Z A/A (statement again) | 1 | 50000 | 1.988 | 1.960 | 0.029 | 39.77 | 226 | 14618705 |
| native | del | F statement 1% | 1 | 1000 | 0.109 | 0.088 | 0.020 | 108.52 | 184 | 13305673 |
| native | del | G statement 10% | 1 | 10000 | 0.489 | 0.458 | 0.031 | 48.91 | 211 | 13830856 |
| native | del | H statement 100% | 1 | 100000 | 4.003 | 3.860 | 0.143 | 40.03 | 272 | 16060615 |

## 5. Recommendation table (generated by the rule; per wheel and workload)

| wheel | workload | recommended pattern | median wall X/A [CI] | record API loop vs SQL loop (C/B) | transaction size (E/B): verdict, RSS E/B |
|---|---|---|---|---|---|
| jvm | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| jvm | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | upd | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |
| native | del | A one statement (no loop passed the rule as faster) | - | -: no data | no data; RSS - |

WEAK: jvm-upd A/A control: 1 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs A: 1 clean pairs on wall_s (need 10); jvm-del A/A control: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs A: 1 clean pairs on wall_s (need 10); native-upd A/A control: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs A: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs A: 0 clean pairs on wall_s (need 10); native-del A/A control: 1 clean pairs on wall_s (need 10); native-del SQL loop by key, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs A: 1 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs A: 1 clean pairs on wall_s (need 10); jvm-upd record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-upd UPSERT loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-upd SQL loop by key, ONE tx vs B: 1 clean pairs on wall_s (need 10); jvm-del record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); jvm-del SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-upd record API loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd UPSERT loop, tx 10,000 vs B: 0 clean pairs on wall_s (need 10); native-upd SQL loop by key, ONE tx vs B: 0 clean pairs on wall_s (need 10); native-del record API loop, tx 10,000 vs B: 1 clean pairs on wall_s (need 10); native-del SQL loop by key, ONE tx vs B: 1 clean pairs on wall_s (need 10); jvm-upd sweep statement 1% wall_s: 1 clean pairs (need 10); jvm-upd sweep statement 1% us_per_row: 1 clean pairs (need 10); jvm-upd sweep statement 10% wall_s: 1 clean pairs (need 10); jvm-upd sweep statement 10% us_per_row: 1 clean pairs (need 10); jvm-upd sweep statement 100% wall_s: 1 clean pairs (need 10); jvm-upd sweep statement 100% us_per_row: 1 clean pairs (need 10); jvm-del sweep statement 1% wall_s: 1 clean pairs (need 10); jvm-del sweep statement 1% us_per_row: 1 clean pairs (need 10); jvm-del sweep statement 10% wall_s: 1 clean pairs (need 10); jvm-del sweep statement 10% us_per_row: 1 clean pairs (need 10); jvm-del sweep statement 100% wall_s: 1 clean pairs (need 10); jvm-del sweep statement 100% us_per_row: 1 clean pairs (need 10); native-upd sweep statement 1% wall_s: 0 clean pairs (need 10); native-upd sweep statement 1% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 10% wall_s: 0 clean pairs (need 10); native-upd sweep statement 10% us_per_row: 0 clean pairs (need 10); native-upd sweep statement 100% wall_s: 0 clean pairs (need 10); native-upd sweep statement 100% us_per_row: 0 clean pairs (need 10); native-del sweep statement 1% wall_s: 1 clean pairs (need 10); native-del sweep statement 1% us_per_row: 1 clean pairs (need 10); native-del sweep statement 10% wall_s: 1 clean pairs (need 10); native-del sweep statement 10% us_per_row: 1 clean pairs (need 10); native-del sweep statement 100% wall_s: 0 clean pairs (need 10); native-del sweep statement 100% us_per_row: 0 clean pairs (need 10)
