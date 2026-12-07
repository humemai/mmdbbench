# ab.py score: native find_nearest, PR #203's code (A) vs the same tree with PR #204's new-head files (B): explicit opt-in include_vector=False

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-opt_none | p50_ms | 12 | 0.637 | [0.633, 0.641] | B better by 36 to 37 percent |
| 1536-opt_none | p95_ms | 12 | 0.795 | [0.79, 0.802] | B better by 20 to 21 percent |
| 1536-opt_none | qps | 12 | 0.736 | [0.734, 0.738] | B better by 26 to 27 percent |
| 1536-opt_id | p50_ms | 12 | 0.637 | [0.633, 0.638] | B better by 36 to 37 percent |
| 1536-opt_id | p95_ms | 12 | 0.801 | [0.794, 0.812] | B better by 19 to 21 percent |
| 1536-opt_id | qps | 12 | 0.736 | [0.734, 0.737] | B better by 26 to 27 percent |
| 1536-opt_vec | p50_ms | 12 | 1.0 | [0.999, 1.004] | no detectable difference |
| 1536-opt_vec | p95_ms | 12 | 0.979 | [0.971, 0.984] | B better by 2 to 3 percent |
| 1536-opt_vec | qps | 12 | 1.01 | [1.007, 1.012] | B worse by 1 to 1 percent |
| 1536-dft_none | p50_ms | 12 | 1.0 | [0.996, 1.002] | no detectable difference |
| 1536-dft_none | p95_ms | 12 | 1.003 | [0.998, 1.01] | no detectable difference |
| 1536-dft_none | qps | 12 | 1.001 | [0.996, 1.004] | no detectable difference |
| 1536-dft_id | p50_ms | 12 | 1.001 | [0.997, 1.005] | no detectable difference |
| 1536-dft_id | p95_ms | 12 | 0.995 | [0.988, 1.003] | no detectable difference |
| 1536-dft_id | qps | 12 | 1.002 | [0.998, 1.004] | no detectable difference |
| 1536-dft_vec | p50_ms | 12 | 0.997 | [0.995, 1.005] | no detectable difference |
| 1536-dft_vec | p95_ms | 12 | 1.004 | [0.997, 1.016] | no detectable difference |
| 1536-dft_vec | qps | 12 | 0.999 | [0.996, 1.003] | no detectable difference |
| 1536-sql_id | p50_ms | 12 | 1.0 | [0.992, 1.005] | no detectable difference |
| 1536-sql_id | p95_ms | 12 | 1.0 | [0.995, 1.007] | no detectable difference |
| 1536-sql_id | qps | 12 | 0.999 | [0.993, 1.004] | no detectable difference |
| 256-opt_none | p50_ms | 12 | 0.8 | [0.793, 0.818] | B better by 18 to 21 percent |
| 256-opt_none | p95_ms | 12 | 0.869 | [0.86, 0.879] | B better by 12 to 14 percent |
| 256-opt_none | qps | 12 | 0.797 | [0.794, 0.807] | B better by 19 to 21 percent |
| 256-opt_id | p50_ms | 12 | 0.797 | [0.793, 0.803] | B better by 20 to 21 percent |
| 256-opt_id | p95_ms | 12 | 0.86 | [0.85, 0.865] | B better by 14 to 15 percent |
| 256-opt_id | qps | 12 | 0.794 | [0.79, 0.798] | B better by 20 to 21 percent |
| 256-opt_vec | p50_ms | 12 | 1.348 | [1.34, 1.352] | B worse by 34 to 35 percent |
| 256-opt_vec | p95_ms | 12 | 1.215 | [1.201, 1.228] | B worse by 20 to 23 percent |
| 256-opt_vec | qps | 12 | 1.236 | [1.229, 1.24] | B worse by 23 to 24 percent |
| 256-dft_none | p50_ms | 12 | 1.005 | [0.996, 1.011] | no detectable difference |
| 256-dft_none | p95_ms | 12 | 1.004 | [0.988, 1.022] | no detectable difference |
| 256-dft_none | qps | 12 | 1.002 | [0.997, 1.005] | no detectable difference |
| 256-dft_id | p50_ms | 12 | 1.002 | [0.994, 1.005] | no detectable difference |
| 256-dft_id | p95_ms | 12 | 0.999 | [0.988, 1.014] | no detectable difference |
| 256-dft_id | qps | 12 | 1.002 | [0.998, 1.006] | no detectable difference |
| 256-dft_vec | p50_ms | 12 | 0.997 | [0.993, 1.007] | no detectable difference |
| 256-dft_vec | p95_ms | 12 | 0.995 | [0.989, 0.999] | B better by 0 to 1 percent |
| 256-dft_vec | qps | 12 | 0.997 | [0.996, 1.0] | no detectable difference |
| 256-sql_id | p50_ms | 12 | 1.002 | [0.993, 1.008] | no detectable difference |
| 256-sql_id | p95_ms | 12 | 1.0 | [0.992, 1.003] | no detectable difference |
| 256-sql_id | qps | 12 | 0.996 | [0.991, 1.006] | no detectable difference |

## Verdict by the rule (generated; README.md "Pre-registration")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | gate | verdict |
|---|---|---|---|---|---|---|
| 1536-opt_none | headline (opt-in, hits not read) | [0.633, 0.641] (12) | [0.790, 0.802] (12) | [0.734, 0.738] (12) | upper < 1.00: yes | faster |
| 1536-opt_id | headline (opt-in, id read) | [0.633, 0.638] (12) | [0.794, 0.812] (12) | [0.734, 0.737] (12) | upper < 1.00: yes | faster |
| 1536-opt_vec | info (opt-in, vector read) | [0.999, 1.004] (12) | [0.971, 0.984] (12) | [1.007, 1.012] (12) | - | - |
| 1536-dft_none | default, non-inferior | [0.996, 1.002] (12) | [0.998, 1.010] (12) | [0.996, 1.004] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 1536-dft_id | default, non-inferior | [0.997, 1.005] (12) | [0.988, 1.003] (12) | [0.998, 1.004] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 1536-dft_vec | default, non-inferior | [0.995, 1.005] (12) | [0.997, 1.016] (12) | [0.996, 1.003] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 1536-sql_id | control | [0.992, 1.005] (12) | [0.995, 1.007] (12) | [0.993, 1.004] (12) | in band: yes | unchanged |
| 256-opt_none | headline (opt-in, hits not read) | [0.793, 0.818] (12) | [0.860, 0.879] (12) | [0.794, 0.807] (12) | upper < 1.00: yes | faster |
| 256-opt_id | headline (opt-in, id read) | [0.793, 0.803] (12) | [0.850, 0.865] (12) | [0.790, 0.798] (12) | upper < 1.00: yes | faster |
| 256-opt_vec | info (opt-in, vector read) | [1.340, 1.352] (12) | [1.201, 1.228] (12) | [1.229, 1.240] (12) | - | - |
| 256-dft_none | default, non-inferior | [0.996, 1.011] (12) | [0.988, 1.022] (12) | [0.997, 1.005] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 256-dft_id | default, non-inferior | [0.994, 1.005] (12) | [0.988, 1.014] (12) | [0.998, 1.006] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 256-dft_vec | default, non-inferior | [0.993, 1.007] (12) | [0.989, 0.999] (12) | [0.996, 1.000] (12) | lower <= 1.03: yes | no difference (inside [0.97, 1.03]) |
| 256-sql_id | control | [0.993, 1.008] (12) | [0.992, 1.003] (12) | [0.991, 1.006] (12) | in band: yes | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 364 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-opt_none | 12 | 0.998 | [0.996, 1.006] |
| 1536-opt_id | 12 | 0.998 | [0.995, 1.003] |
| 1536-opt_vec | 12 | 1.0 | [0.993, 1.005] |
| 1536-dft_none | 12 | 1.001 | [0.993, 1.006] |
| 1536-dft_id | 12 | 0.997 | [0.992, 0.999] |
| 1536-dft_vec | 12 | 0.997 | [0.996, 1.006] |
| 1536-sql_id | 11 | 1.002 | [1.001, 1.011] |
| 256-opt_none | 12 | 1.001 | [0.993, 1.006] |
| 256-opt_id | 12 | 1.0 | [0.99, 1.005] |
| 256-opt_vec | 12 | 1.001 | [0.995, 1.01] |
| 256-dft_none | 11 | 0.997 | [0.994, 1.002] |
| 256-dft_id | 12 | 0.999 | [0.995, 1.004] |
| 256-dft_vec | 12 | 1.0 | [0.994, 1.013] |
| 256-sql_id | 12 | 1.001 | [0.995, 1.009] |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-opt_none | 1.695 | 1.080 | 3.643 | 2.908 |
| 1536-opt_id | 1.695 | 1.080 | 3.635 | 2.920 |
| 1536-opt_vec | 1.706 | 1.707 | 3.662 | 3.574 |
| 1536-dft_none | 1.693 | 1.693 | 3.633 | 3.641 |
| 1536-dft_id | 1.713 | 1.706 | 3.642 | 3.630 |
| 1536-dft_vec | 1.699 | 1.694 | 3.624 | 3.650 |
| 1536-sql_id | 1.041 | 1.036 | 2.870 | 2.865 |
| 256-opt_none | 0.655 | 0.523 | 1.096 | 0.952 |
| 256-opt_id | 0.657 | 0.524 | 1.100 | 0.948 |
| 256-opt_vec | 0.658 | 0.883 | 1.108 | 1.340 |
| 256-dft_none | 0.656 | 0.657 | 1.105 | 1.100 |
| 256-dft_id | 0.659 | 0.659 | 1.104 | 1.105 |
| 256-dft_vec | 0.660 | 0.658 | 1.103 | 1.097 |
| 256-sql_id | 0.475 | 0.474 | 0.896 | 0.895 |

Non-inferiority line (default path, README point 3): default-call p50 intervals with lower end above 1.03: none.

Reported, not gating: opt_vec (the opt-in followed by reading every vector: one lookup per hit) and every p95 and qps figure above.

**Result: SHIP as an explicit opt-in: identical answers, the default path non-inferior (no lower CI end above 1.03 on dft_none, dft_id, dft_vec, both dims), opt_none and opt_id faster on both dims (upper CI end < 1.00), control unchanged, A/A clean.**

ok
