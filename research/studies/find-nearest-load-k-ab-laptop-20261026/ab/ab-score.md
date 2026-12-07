# ab.py score: find_nearest, main at the merge-base vs #51 head

ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = merge-base, B = #51 head): < 1 means #51 is faster (latency) or smaller (RSS). Z rows are the A/A control (A again against A).

| cell | compared arm | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| sift128 | B (#51) | D1_fn_k10_p50_ms | 11 | 1.002 | [0.971, 1.022] | no detectable difference |
| sift128 | B (#51) | D1_fn_k10_p99_ms | 11 | 0.921 | [0.758, 1.128] | no detectable difference |
| sift128 | B (#51) | D1_fn_k100_p50_ms | 11 | 1.010 | [0.967, 1.040] | no detectable difference |
| sift128 | B (#51) | D1_fn_k100_p99_ms | 11 | 0.984 | [0.954, 1.069] | no detectable difference |
| sift128 | B (#51) | D1_sql_k10_p50_ms | 11 | 0.989 | [0.972, 1.028] | no detectable difference |
| sift128 | B (#51) | D4_fn_k10_p50_ms | 11 | 0.938 | [0.925, 0.974] | B better by 3 to 8 percent |
| sift128 | B (#51) | D4_fn_k10_p99_ms | 11 | 0.951 | [0.902, 0.993] | B better by 1 to 10 percent |
| sift128 | B (#51) | D4_fn_k100_p50_ms | 11 | 0.822 | [0.769, 0.851] | B better by 15 to 23 percent |
| sift128 | B (#51) | D4_fn_k100_p99_ms | 11 | 0.789 | [0.622, 0.869] | B better by 13 to 38 percent |
| sift128 | B (#51) | D4_sql_k10_p50_ms | 11 | 1.059 | [0.999, 1.083] | no detectable difference |
| sift128 | B (#51) | DD_fn_k10_p50_ms | 11 | 1.037 | [0.974, 1.056] | no detectable difference |
| sift128 | B (#51) | DD_fn_k10_p99_ms | 11 | 1.004 | [0.940, 1.047] | no detectable difference |
| sift128 | B (#51) | DD_fn_k100_p50_ms | 11 | 0.984 | [0.953, 1.027] | no detectable difference |
| sift128 | B (#51) | DD_fn_k100_p99_ms | 11 | 1.002 | [0.959, 1.045] | no detectable difference |
| sift128 | B (#51) | DD_sql_k10_p50_ms | 11 | 0.967 | [0.938, 1.042] | no detectable difference |
| sift128 | B (#51) | peak_rss_mib | 11 | 1.177 | [0.663, 1.300] | no detectable difference |
| sift128 | Z (A/A) | D1_fn_k10_p50_ms | 11 | 0.998 | [0.984, 1.016] | no detectable difference |
| sift128 | Z (A/A) | D1_fn_k10_p99_ms | 11 | 0.984 | [0.746, 1.429] | no detectable difference |
| sift128 | Z (A/A) | D1_fn_k100_p50_ms | 11 | 1.006 | [0.979, 1.038] | no detectable difference |
| sift128 | Z (A/A) | D1_fn_k100_p99_ms | 11 | 0.998 | [0.963, 1.029] | no detectable difference |
| sift128 | Z (A/A) | D1_sql_k10_p50_ms | 11 | 1.018 | [0.980, 1.042] | no detectable difference |
| sift128 | Z (A/A) | D4_fn_k10_p50_ms | 11 | 0.988 | [0.976, 1.006] | no detectable difference |
| sift128 | Z (A/A) | D4_fn_k10_p99_ms | 11 | 1.031 | [0.990, 1.050] | no detectable difference |
| sift128 | Z (A/A) | D4_fn_k100_p50_ms | 11 | 0.984 | [0.976, 1.004] | no detectable difference |
| sift128 | Z (A/A) | D4_fn_k100_p99_ms | 11 | 0.976 | [0.794, 1.159] | no detectable difference |
| sift128 | Z (A/A) | D4_sql_k10_p50_ms | 11 | 1.004 | [0.964, 1.050] | no detectable difference |
| sift128 | Z (A/A) | DD_fn_k10_p50_ms | 11 | 1.019 | [0.982, 1.066] | no detectable difference |
| sift128 | Z (A/A) | DD_fn_k10_p99_ms | 11 | 1.037 | [1.014, 1.093] | B worse by 1 to 9 percent |
| sift128 | Z (A/A) | DD_fn_k100_p50_ms | 11 | 1.013 | [0.956, 1.041] | no detectable difference |
| sift128 | Z (A/A) | DD_fn_k100_p99_ms | 11 | 1.028 | [0.968, 1.084] | no detectable difference |
| sift128 | Z (A/A) | DD_sql_k10_p50_ms | 11 | 0.999 | [0.959, 1.056] | no detectable difference |
| sift128 | Z (A/A) | peak_rss_mib | 11 | 0.948 | [0.830, 1.218] | no detectable difference |
| dbp1536 | B (#51) | DD_fn_k10_p50_ms | 11 | 1.017 | [0.976, 1.035] | no detectable difference |
| dbp1536 | B (#51) | DD_fn_k10_p99_ms | 11 | 1.033 | [0.916, 1.057] | no detectable difference |
| dbp1536 | B (#51) | DD_fn_k100_p50_ms | 11 | 1.015 | [0.994, 1.037] | no detectable difference |
| dbp1536 | B (#51) | DD_fn_k100_p99_ms | 11 | 1.016 | [0.989, 1.046] | no detectable difference |
| dbp1536 | B (#51) | DD_sql_k10_p50_ms | 11 | 1.010 | [0.973, 1.021] | no detectable difference |
| dbp1536 | B (#51) | peak_rss_mib | 11 | 1.073 | [0.962, 1.112] | no detectable difference |
| dbp1536 | Z (A/A) | DD_fn_k10_p50_ms | 10 | 1.001 | [0.975, 1.017] | no detectable difference |
| dbp1536 | Z (A/A) | DD_fn_k10_p99_ms | 10 | 1.040 | [1.008, 1.063] | B worse by 1 to 6 percent |
| dbp1536 | Z (A/A) | DD_fn_k100_p50_ms | 10 | 1.007 | [0.971, 1.021] | no detectable difference |
| dbp1536 | Z (A/A) | DD_fn_k100_p99_ms | 10 | 1.010 | [0.940, 1.037] | no detectable difference |
| dbp1536 | Z (A/A) | DD_sql_k10_p50_ms | 10 | 1.011 | [0.978, 1.022] | no detectable difference |
| dbp1536 | Z (A/A) | peak_rss_mib | 10 | 0.978 | [0.914, 1.084] | no detectable difference |

## Verdict by the rule (generated; README.md "Rule")

| cell | headline pairs | headline B/A CI | 2 B wins (upper < 1.00) | A/A pairs, CI | SQL control pairs, CI |
|---|---|---|---|---|---|
| sift128 | 11 | [0.974, 1.056] | FAIL | 11, [0.982, 1.066] | 11, [0.938, 1.042] |
| dbp1536 | 11 | [0.976, 1.035] | FAIL | 10, [0.975, 1.017] | 11, [0.973, 1.021] |

Correctness: 0 run(s) without CHECK ok (0 with a MISMATCH against the old algorithm, 0 with wrong wrap counts); cross-build comparison: 136 (round, type, k) answers where A and Z agree, 0 where B differs.

Absolute medians of the find_nearest p50 (ms) over kept rounds >= 1 (context, not a figure of the rule):

| cell | figure | A | Z | B |
|---|---|---|---|---|
| sift128 | D1_fn_k10_p50_ms | 0.724 | 0.727 | 0.728 |
| sift128 | D1_fn_k100_p50_ms | 1.226 | 1.264 | 1.248 |
| sift128 | D4_fn_k10_p50_ms | 2.121 | 2.117 | 1.982 |
| sift128 | D4_fn_k100_p50_ms | 4.310 | 4.320 | 3.522 |
| sift128 | DD_fn_k10_p50_ms | 0.635 | 0.645 | 0.640 |
| sift128 | DD_fn_k100_p50_ms | 1.295 | 1.320 | 1.292 |
| dbp1536 | DD_fn_k10_p50_ms | 2.098 | 2.091 | 2.113 |
| dbp1536 | DD_fn_k100_p50_ms | 3.801 | 3.818 | 3.853 |

**Result: DO NOT SHIP: regression guard (sift128 DD_fn_k10_p50_ms: upper CI end 1.056 > 1.05; sift128 peak_rss_mib: upper CI end 1.300 > 1.1; dbp1536 peak_rss_mib: upper CI end 1.112 > 1.1).**

ok
