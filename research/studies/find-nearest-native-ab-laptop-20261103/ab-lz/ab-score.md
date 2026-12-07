# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR #204's files overlaid (B), sub-study lz

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-hit_id | p50_ms | 12 | 0.663 | [0.659, 0.665] | B better by 33 to 34 percent |
| 1536-hit_id | p95_ms | 12 | 0.817 | [0.811, 0.822] | B better by 18 to 19 percent |
| 1536-hit_id | qps | 12 | 0.753 | [0.75, 0.756] | B better by 24 to 25 percent |
| 1536-hit_none | p50_ms | 12 | 0.66 | [0.657, 0.663] | B better by 34 to 34 percent |
| 1536-hit_none | p95_ms | 12 | 0.817 | [0.807, 0.821] | B better by 18 to 19 percent |
| 1536-hit_none | qps | 12 | 0.755 | [0.749, 0.758] | B better by 24 to 25 percent |
| 1536-hit_vec | p50_ms | 12 | 1.011 | [1.008, 1.016] | B worse by 1 to 2 percent |
| 1536-hit_vec | p95_ms | 12 | 1.008 | [1.003, 1.022] | B worse by 0 to 2 percent |
| 1536-hit_vec | qps | 12 | 1.004 | [1.0, 1.007] | B worse by 0 to 1 percent |
| 1536-sql_id | p50_ms | 12 | 1.001 | [0.994, 1.006] | no detectable difference |
| 1536-sql_id | p95_ms | 12 | 0.998 | [0.993, 1.004] | no detectable difference |
| 1536-sql_id | qps | 12 | 1.002 | [0.995, 1.007] | no detectable difference |
| 256-hit_id | p50_ms | 12 | 0.808 | [0.807, 0.812] | B better by 19 to 19 percent |
| 256-hit_id | p95_ms | 12 | 0.87 | [0.859, 0.88] | B better by 12 to 14 percent |
| 256-hit_id | qps | 12 | 0.802 | [0.794, 0.803] | B better by 20 to 21 percent |
| 256-hit_none | p50_ms | 12 | 0.805 | [0.803, 0.815] | B better by 18 to 20 percent |
| 256-hit_none | p95_ms | 12 | 0.879 | [0.871, 0.887] | B better by 11 to 13 percent |
| 256-hit_none | qps | 12 | 0.803 | [0.798, 0.806] | B better by 19 to 20 percent |
| 256-hit_vec | p50_ms | 12 | 1.336 | [1.333, 1.346] | B worse by 33 to 35 percent |
| 256-hit_vec | p95_ms | 12 | 1.225 | [1.211, 1.232] | B worse by 21 to 23 percent |
| 256-hit_vec | qps | 12 | 1.238 | [1.234, 1.243] | B worse by 23 to 24 percent |
| 256-sql_id | p50_ms | 12 | 1.007 | [0.994, 1.012] | no detectable difference |
| 256-sql_id | p95_ms | 12 | 0.998 | [0.984, 1.006] | no detectable difference |
| 256-sql_id | qps | 12 | 1.002 | [0.997, 1.005] | no detectable difference |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | speed (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|---|
| 1536-hit_id | headline | [0.659, 0.665] (12) | [0.811, 0.822] (12) | [0.750, 0.756] (12) | yes | faster |
| 1536-hit_none | headline | [0.657, 0.663] (12) | [0.807, 0.821] (12) | [0.749, 0.758] (12) | yes | faster |
| 1536-hit_vec | hit_vec (relaxed 1.10) | [1.008, 1.016] (12) | [1.003, 1.022] (12) | [1.000, 1.007] (12) | - | - |
| 1536-sql_id | control | [0.994, 1.006] (12) | [0.993, 1.004] (12) | [0.995, 1.007] (12) | - | unchanged |
| 256-hit_id | headline | [0.807, 0.812] (12) | [0.859, 0.880] (12) | [0.794, 0.803] (12) | yes | faster |
| 256-hit_none | headline | [0.803, 0.815] (12) | [0.871, 0.887] (12) | [0.798, 0.806] (12) | yes | faster |
| 256-hit_vec | hit_vec (relaxed 1.10) | [1.333, 1.346] (12) | [1.211, 1.232] (12) | [1.234, 1.243] (12) | - | - |
| 256-sql_id | control | [0.994, 1.012] (12) | [0.984, 1.006] (12) | [0.997, 1.005] (12) | - | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 208 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-hit_id | 12 | 0.999 | [0.99, 1.003] |
| 1536-hit_none | 12 | 0.998 | [0.997, 1.011] |
| 1536-hit_vec | 12 | 1.002 | [1.001, 1.006] |
| 1536-sql_id | 12 | 0.996 | [0.992, 1.003] |
| 256-hit_id | 12 | 0.998 | [0.986, 1.009] |
| 256-hit_none | 12 | 1.006 | [0.996, 1.013] |
| 256-hit_vec | 12 | 0.996 | [0.988, 1.005] |
| 256-sql_id | 12 | 1.002 | [0.993, 1.009] |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-hit_id | 1.806 | 1.193 | 3.783 | 3.091 |
| 1536-hit_none | 1.798 | 1.188 | 3.788 | 3.094 |
| 1536-hit_vec | 1.799 | 1.824 | 3.792 | 3.820 |
| 1536-sql_id | 1.043 | 1.047 | 2.873 | 2.877 |
| 256-hit_id | 0.691 | 0.556 | 1.140 | 0.991 |
| 256-hit_none | 0.687 | 0.557 | 1.127 | 0.991 |
| 256-hit_vec | 0.691 | 0.926 | 1.130 | 1.379 |
| 256-sql_id | 0.475 | 0.476 | 0.902 | 0.899 |

Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: none.

**Result: DROP, regression: 256-hit_vec p50_ms: upper CI end 1.346 > 1.10; 256-hit_vec p95_ms: upper CI end 1.232 > 1.10; 256-hit_vec qps: upper CI end 1.243 > 1.10 (hit_vec above 1.10: the PR does not ship as the default; design question for the user).**

ok
