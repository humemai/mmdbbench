# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR #203's files overlaid (B), sub-study nd

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-fn_f32 | p50_ms | 12 | 0.951 | [0.945, 0.954] | B better by 5 to 6 percent |
| 1536-fn_f32 | p95_ms | 12 | 0.963 | [0.955, 0.968] | B better by 3 to 4 percent |
| 1536-fn_f32 | qps | 12 | 0.964 | [0.956, 0.975] | B better by 2 to 4 percent |
| 1536-fn_f64 | p50_ms | 11 | 0.616 | [0.614, 0.621] | B better by 38 to 39 percent |
| 1536-fn_f64 | p95_ms | 11 | 0.762 | [0.75, 0.768] | B better by 23 to 25 percent |
| 1536-fn_f64 | qps | 11 | 0.705 | [0.702, 0.707] | B better by 29 to 30 percent |
| 1536-fn_list32 | p50_ms | 12 | 0.975 | [0.964, 0.982] | B better by 2 to 4 percent |
| 1536-fn_list32 | p95_ms | 12 | 0.969 | [0.964, 0.976] | B better by 2 to 4 percent |
| 1536-fn_list32 | qps | 12 | 0.974 | [0.97, 0.986] | B better by 1 to 3 percent |
| 1536-fn_list64 | p50_ms | 12 | 0.631 | [0.627, 0.635] | B better by 37 to 37 percent |
| 1536-fn_list64 | p95_ms | 12 | 0.761 | [0.755, 0.771] | B better by 23 to 24 percent |
| 1536-fn_list64 | qps | 12 | 0.712 | [0.709, 0.716] | B better by 28 to 29 percent |
| 1536-sql_f32 | p50_ms | 11 | 1.003 | [0.995, 1.014] | no detectable difference |
| 1536-sql_f32 | p95_ms | 11 | 0.996 | [0.986, 1.0] | B better by 0 to 1 percent |
| 1536-sql_f32 | qps | 11 | 1.001 | [0.994, 1.004] | no detectable difference |
| 256-fn_f32 | p50_ms | 12 | 0.952 | [0.942, 0.96] | B better by 4 to 6 percent |
| 256-fn_f32 | p95_ms | 12 | 0.978 | [0.971, 0.987] | B better by 1 to 3 percent |
| 256-fn_f32 | qps | 12 | 0.967 | [0.96, 0.971] | B better by 3 to 4 percent |
| 256-fn_f64 | p50_ms | 12 | 0.777 | [0.774, 0.781] | B better by 22 to 23 percent |
| 256-fn_f64 | p95_ms | 12 | 0.847 | [0.84, 0.86] | B better by 14 to 16 percent |
| 256-fn_f64 | qps | 12 | 0.842 | [0.839, 0.845] | B better by 15 to 16 percent |
| 256-fn_list32 | p50_ms | 12 | 0.969 | [0.966, 0.977] | B better by 2 to 3 percent |
| 256-fn_list32 | p95_ms | 12 | 0.976 | [0.963, 0.991] | B better by 1 to 4 percent |
| 256-fn_list32 | qps | 12 | 0.977 | [0.971, 0.983] | B better by 2 to 3 percent |
| 256-fn_list64 | p50_ms | 12 | 0.792 | [0.787, 0.798] | B better by 20 to 21 percent |
| 256-fn_list64 | p95_ms | 12 | 0.861 | [0.849, 0.88] | B better by 12 to 15 percent |
| 256-fn_list64 | qps | 12 | 0.854 | [0.844, 0.859] | B better by 14 to 16 percent |
| 256-sql_f32 | p50_ms | 12 | 1.004 | [0.991, 1.006] | no detectable difference |
| 256-sql_f32 | p95_ms | 12 | 0.996 | [0.981, 1.006] | no detectable difference |
| 256-sql_f32 | qps | 12 | 0.999 | [0.99, 1.006] | no detectable difference |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | speed (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|---|
| 1536-fn_f32 | headline | [0.945, 0.954] (12) | [0.955, 0.968] (12) | [0.956, 0.975] (12) | yes | faster |
| 1536-fn_f64 | headline | [0.614, 0.621] (11) | [0.750, 0.768] (11) | [0.702, 0.707] (11) | yes | faster |
| 1536-fn_list32 | other (must not regress) | [0.964, 0.982] (12) | [0.964, 0.976] (12) | [0.970, 0.986] (12) | - | - |
| 1536-fn_list64 | other (must not regress) | [0.627, 0.635] (12) | [0.755, 0.771] (12) | [0.709, 0.716] (12) | - | - |
| 1536-sql_f32 | control | [0.995, 1.014] (11) | [0.986, 1.000] (11) | [0.994, 1.004] (11) | - | unchanged |
| 256-fn_f32 | headline | [0.942, 0.960] (12) | [0.971, 0.987] (12) | [0.960, 0.971] (12) | yes | faster |
| 256-fn_f64 | headline | [0.774, 0.781] (12) | [0.840, 0.860] (12) | [0.839, 0.845] (12) | yes | faster |
| 256-fn_list32 | other (must not regress) | [0.966, 0.977] (12) | [0.963, 0.991] (12) | [0.971, 0.983] (12) | - | - |
| 256-fn_list64 | other (must not regress) | [0.787, 0.798] (12) | [0.849, 0.880] (12) | [0.844, 0.859] (12) | - | - |
| 256-sql_f32 | control | [0.991, 1.006] (12) | [0.981, 1.006] (12) | [0.990, 1.006] (12) | - | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 260 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-fn_f32 | 11 | 0.999 | [0.989, 1.008] |
| 1536-fn_f64 | 10 | 1.001 | [0.993, 1.005] |
| 1536-fn_list32 | 12 | 0.994 | [0.992, 1.007] |
| 1536-fn_list64 | 12 | 1.005 | [0.997, 1.006] |
| 1536-sql_f32 | 11 | 1.0 | [0.997, 1.01] |
| 256-fn_f32 | 12 | 1.0 | [0.995, 1.015] |
| 256-fn_f64 | 12 | 1.0 | [0.992, 1.004] |
| 256-fn_list32 | 12 | 1.0 | [0.987, 1.002] |
| 256-fn_list64 | 12 | 0.999 | [0.992, 1.01] |
| 256-sql_f32 | 12 | 1.003 | [0.982, 1.014] |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-fn_f32 | 1.817 | 1.719 | 3.794 | 3.656 |
| 1536-fn_f64 | 2.796 | 1.723 | 4.850 | 3.659 |
| 1536-fn_list32 | 1.823 | 1.765 | 3.816 | 3.711 |
| 1536-fn_list64 | 2.785 | 1.759 | 4.847 | 3.692 |
| 1536-sql_f32 | 1.049 | 1.050 | 2.890 | 2.870 |
| 256-fn_f32 | 0.690 | 0.658 | 1.143 | 1.112 |
| 256-fn_f64 | 0.851 | 0.661 | 1.307 | 1.118 |
| 256-fn_list32 | 0.694 | 0.670 | 1.150 | 1.117 |
| 256-fn_list64 | 0.840 | 0.667 | 1.297 | 1.129 |
| 256-sql_f32 | 0.477 | 0.478 | 0.910 | 0.908 |

Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: none.

**Result: SHIP #203 as a speed change: identical answers, every headline form faster on both dims (upper CI end < 1.00), no regression, control unchanged.**

ok
