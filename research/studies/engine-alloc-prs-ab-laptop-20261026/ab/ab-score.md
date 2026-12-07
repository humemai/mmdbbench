# ab.py score: engine allocation PRs #10682 (LSM lookups) and #10681 (scan RID)

Arms: A = upstream main 9b7cd9a5eb, B = PR #10682 f9a1848199, C = PR #10681 0cb8efb30b, D = B+C merged, Z = A again (the A/A control). ab.py --noise, ABBA arm order, round 0 dropped. Ratio = arm / A, < 1 means the arm is faster (time) or allocates less.

| family | arm | figure | gate | clean pairs | median ratio | 95% CI | width | verdict |
|---|---|---|---|---|---|---|---|---|
| g1 | B (#10682 (LSM lookups)) | w1_insert_ms | yes | 30 | 0.986 | [0.978, 0.999] | 0.021 | B better by 0 to 2 percent |
| g1 | B (#10682 (LSM lookups)) | w2_scan_ms | yes | 30 | 0.998 | [0.974, 1.033] | 0.059 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w3_lookup_ms | yes | 30 | 0.987 | [0.973, 1.007] | 0.034 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w2_count_ms |  | 30 | 1.004 | [0.940, 1.092] | 0.152 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w2_proj_ms |  | 30 | 0.992 | [0.959, 1.031] | 0.072 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w2_iter_ms |  | 30 | 0.977 | [0.970, 1.007] | 0.037 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w3_present_ms |  | 30 | 1.001 | [0.972, 1.018] | 0.046 | no detectable difference |
| g1 | B (#10682 (LSM lookups)) | w3_absent_ms |  | 30 | 0.983 | [0.964, 0.999] | 0.035 | B better by 0 to 4 percent |
| g1 | B (#10682 (LSM lookups)) | setup_load_ms |  | 30 | 0.987 | [0.980, 0.991] | 0.011 | B better by 1 to 2 percent |
| g1 | C (#10681 (scan RID)) | w1_insert_ms | yes | 30 | 1.004 | [0.991, 1.011] | 0.020 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w2_scan_ms | yes | 30 | 1.007 | [0.970, 1.042] | 0.072 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w3_lookup_ms | yes | 30 | 0.995 | [0.979, 1.021] | 0.042 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w2_count_ms |  | 30 | 1.053 | [0.973, 1.176] | 0.203 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w2_proj_ms |  | 30 | 0.977 | [0.956, 1.008] | 0.052 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w2_iter_ms |  | 30 | 0.957 | [0.945, 0.967] | 0.022 | B better by 3 to 6 percent |
| g1 | C (#10681 (scan RID)) | w3_present_ms |  | 30 | 0.996 | [0.978, 1.033] | 0.055 | no detectable difference |
| g1 | C (#10681 (scan RID)) | w3_absent_ms |  | 30 | 0.994 | [0.985, 1.016] | 0.031 | no detectable difference |
| g1 | C (#10681 (scan RID)) | setup_load_ms |  | 30 | 0.997 | [0.992, 1.002] | 0.010 | no detectable difference |
| g1 | D (B+C merged) | w1_insert_ms | yes | 30 | 0.991 | [0.981, 1.001] | 0.020 | no detectable difference |
| g1 | D (B+C merged) | w2_scan_ms | yes | 30 | 1.012 | [0.975, 1.031] | 0.056 | no detectable difference |
| g1 | D (B+C merged) | w3_lookup_ms | yes | 30 | 1.012 | [0.995, 1.028] | 0.033 | no detectable difference |
| g1 | D (B+C merged) | w2_count_ms |  | 30 | 1.039 | [1.005, 1.087] | 0.082 | B worse by 1 to 9 percent |
| g1 | D (B+C merged) | w2_proj_ms |  | 30 | 0.991 | [0.966, 1.024] | 0.058 | no detectable difference |
| g1 | D (B+C merged) | w2_iter_ms |  | 30 | 0.966 | [0.945, 0.976] | 0.031 | B better by 2 to 6 percent |
| g1 | D (B+C merged) | w3_present_ms |  | 30 | 1.030 | [0.996, 1.041] | 0.045 | no detectable difference |
| g1 | D (B+C merged) | w3_absent_ms |  | 30 | 0.980 | [0.964, 0.997] | 0.033 | B better by 0 to 4 percent |
| g1 | D (B+C merged) | setup_load_ms |  | 30 | 0.983 | [0.973, 0.993] | 0.020 | B better by 1 to 3 percent |
| g1 | Z (A again (A/A)) | w1_insert_ms | yes | 30 | 1.003 | [0.995, 1.018] | 0.023 | no detectable difference |
| g1 | Z (A again (A/A)) | w2_scan_ms | yes | 30 | 1.004 | [0.981, 1.049] | 0.068 | no detectable difference |
| g1 | Z (A again (A/A)) | w3_lookup_ms | yes | 30 | 1.010 | [0.990, 1.028] | 0.038 | no detectable difference |
| g1 | Z (A again (A/A)) | w2_count_ms |  | 30 | 1.016 | [0.955, 1.103] | 0.148 | no detectable difference |
| g1 | Z (A again (A/A)) | w2_proj_ms |  | 30 | 0.994 | [0.964, 1.020] | 0.056 | no detectable difference |
| g1 | Z (A again (A/A)) | w2_iter_ms |  | 30 | 0.996 | [0.982, 1.017] | 0.035 | no detectable difference |
| g1 | Z (A again (A/A)) | w3_present_ms |  | 30 | 1.014 | [0.990, 1.023] | 0.033 | no detectable difference |
| g1 | Z (A again (A/A)) | w3_absent_ms |  | 30 | 1.019 | [1.004, 1.033] | 0.029 | B worse by 0 to 3 percent |
| g1 | Z (A again (A/A)) | setup_load_ms |  | 30 | 1.001 | [0.991, 1.015] | 0.024 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w1_insert_ms | yes | 30 | 0.976 | [0.964, 0.996] | 0.032 | B better by 0 to 4 percent |
| ser | B (#10682 (LSM lookups)) | w2_scan_ms | yes | 30 | 1.010 | [0.974, 1.034] | 0.060 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w3_lookup_ms | yes | 30 | 1.000 | [0.975, 1.011] | 0.036 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w2_count_ms |  | 30 | 1.004 | [0.955, 1.056] | 0.101 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w2_proj_ms |  | 30 | 1.010 | [0.963, 1.047] | 0.084 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w2_iter_ms |  | 30 | 0.991 | [0.984, 1.007] | 0.023 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w3_present_ms |  | 30 | 1.006 | [0.977, 1.019] | 0.042 | no detectable difference |
| ser | B (#10682 (LSM lookups)) | w3_absent_ms |  | 30 | 0.979 | [0.965, 0.994] | 0.029 | B better by 1 to 3 percent |
| ser | B (#10682 (LSM lookups)) | setup_load_ms |  | 30 | 0.989 | [0.982, 0.995] | 0.013 | B better by 1 to 2 percent |
| ser | C (#10681 (scan RID)) | w1_insert_ms | yes | 30 | 0.995 | [0.986, 1.003] | 0.017 | no detectable difference |
| ser | C (#10681 (scan RID)) | w2_scan_ms | yes | 30 | 0.967 | [0.953, 0.985] | 0.032 | B better by 1 to 5 percent |
| ser | C (#10681 (scan RID)) | w3_lookup_ms | yes | 30 | 1.001 | [0.995, 1.023] | 0.028 | no detectable difference |
| ser | C (#10681 (scan RID)) | w2_count_ms |  | 30 | 0.947 | [0.921, 1.009] | 0.088 | no detectable difference |
| ser | C (#10681 (scan RID)) | w2_proj_ms |  | 30 | 0.988 | [0.975, 1.025] | 0.050 | no detectable difference |
| ser | C (#10681 (scan RID)) | w2_iter_ms |  | 30 | 0.954 | [0.942, 0.967] | 0.025 | B better by 3 to 6 percent |
| ser | C (#10681 (scan RID)) | w3_present_ms |  | 30 | 1.006 | [0.982, 1.025] | 0.043 | no detectable difference |
| ser | C (#10681 (scan RID)) | w3_absent_ms |  | 30 | 1.002 | [0.986, 1.019] | 0.033 | no detectable difference |
| ser | C (#10681 (scan RID)) | setup_load_ms |  | 30 | 0.999 | [0.992, 1.005] | 0.013 | no detectable difference |
| ser | D (B+C merged) | w1_insert_ms | yes | 30 | 0.984 | [0.976, 0.990] | 0.014 | B better by 1 to 2 percent |
| ser | D (B+C merged) | w2_scan_ms | yes | 30 | 0.965 | [0.928, 0.981] | 0.053 | B better by 2 to 7 percent |
| ser | D (B+C merged) | w3_lookup_ms | yes | 30 | 0.989 | [0.979, 1.006] | 0.027 | no detectable difference |
| ser | D (B+C merged) | w2_count_ms |  | 30 | 0.939 | [0.870, 1.011] | 0.141 | no detectable difference |
| ser | D (B+C merged) | w2_proj_ms |  | 30 | 0.968 | [0.953, 1.002] | 0.049 | no detectable difference |
| ser | D (B+C merged) | w2_iter_ms |  | 30 | 0.946 | [0.938, 0.960] | 0.022 | B better by 4 to 6 percent |
| ser | D (B+C merged) | w3_present_ms |  | 30 | 0.995 | [0.979, 1.008] | 0.029 | no detectable difference |
| ser | D (B+C merged) | w3_absent_ms |  | 30 | 0.982 | [0.967, 1.007] | 0.040 | no detectable difference |
| ser | D (B+C merged) | setup_load_ms |  | 30 | 0.988 | [0.982, 0.992] | 0.010 | B better by 1 to 2 percent |
| ser | Z (A again (A/A)) | w1_insert_ms | yes | 30 | 1.007 | [1.002, 1.017] | 0.015 | B worse by 0 to 2 percent |
| ser | Z (A again (A/A)) | w2_scan_ms | yes | 30 | 0.978 | [0.965, 1.002] | 0.037 | no detectable difference |
| ser | Z (A again (A/A)) | w3_lookup_ms | yes | 30 | 1.000 | [0.982, 1.005] | 0.023 | no detectable difference |
| ser | Z (A again (A/A)) | w2_count_ms |  | 30 | 0.967 | [0.903, 1.016] | 0.113 | no detectable difference |
| ser | Z (A again (A/A)) | w2_proj_ms |  | 30 | 1.003 | [0.980, 1.016] | 0.036 | no detectable difference |
| ser | Z (A again (A/A)) | w2_iter_ms |  | 30 | 1.002 | [0.991, 1.013] | 0.022 | no detectable difference |
| ser | Z (A again (A/A)) | w3_present_ms |  | 30 | 0.999 | [0.970, 1.011] | 0.041 | no detectable difference |
| ser | Z (A again (A/A)) | w3_absent_ms |  | 30 | 0.994 | [0.984, 1.019] | 0.035 | no detectable difference |
| ser | Z (A again (A/A)) | setup_load_ms |  | 30 | 1.003 | [0.999, 1.007] | 0.008 | no detectable difference |

## Allocation per row / lookup (thread allocated bytes; median over the kept rounds, ratio = median of the per-round arm/A, [min, max] over rounds)

| family | figure | A (bytes per op) | B | C | D | Z | B/A | C/A | D/A | Z/A |
|---|---|---|---|---|---|---|---|---|---|---|
| g1 | w1_insert_alloc_per_row | 5554 | 4995 | 5561 | 4998 | 5569 | 0.898 [0.855, 0.935] | 1.000 [0.951, 1.073] | 0.899 [0.855, 0.934] | 1.001 [0.957, 1.043] |
| g1 | w2_scan_alloc_per_row | 152 | 148 | 134 | 136 | 152 | 0.987 [0.864, 1.201] | 0.900 [0.734, 1.076] | 0.907 [0.699, 1.112] | 1.005 [0.811, 1.364] |
| g1 | w2_count_alloc_per_row | 155 | 155 | 143 | 143 | 155 | 0.998 [0.761, 1.178] | 0.886 [0.706, 1.072] | 0.924 [0.611, 1.157] | 1.002 [0.788, 1.380] |
| g1 | w2_proj_alloc_per_row | 39 | 39 | 37 | 37 | 55 | 1.000 [0.407, 2.460] | 0.948 [0.109, 1.638] | 0.946 [0.155, 1.638] | 1.000 [0.577, 2.777] |
| g1 | w2_iter_alloc_per_row | 246 | 246 | 222 | 222 | 246 | 1.000 [0.815, 1.227] | 0.903 [0.735, 1.130] | 0.903 [0.735, 1.130] | 1.000 [0.815, 1.227] |
| g1 | w3_lookup_alloc_per_lookup | 3701 | 2979 | 3706 | 2981 | 3714 | 0.803 [0.765, 0.919] | 1.002 [0.869, 1.197] | 0.807 [0.750, 0.929] | 1.003 [0.885, 1.142] |
| g1 | w3_present_alloc_per_lookup | 4530 | 3880 | 4537 | 3892 | 4549 | 0.857 [0.806, 0.941] | 1.000 [0.903, 1.163] | 0.859 [0.799, 0.953] | 1.003 [0.921, 1.096] |
| g1 | w3_absent_alloc_per_lookup | 2869 | 2069 | 2869 | 2069 | 2887 | 0.721 [0.698, 0.888] | 1.000 [0.806, 1.256] | 0.724 [0.672, 0.890] | 1.003 [0.828, 1.231] |
| ser | w1_insert_alloc_per_row | 5550 | 4995 | 5548 | 4996 | 5564 | 0.898 [0.879, 0.938] | 1.002 [0.958, 1.085] | 0.901 [0.879, 0.941] | 1.000 [0.957, 1.058] |
| ser | w2_scan_alloc_per_row | 151 | 150 | 138 | 138 | 151 | 0.990 [0.806, 1.096] | 0.913 [0.783, 1.082] | 0.912 [0.763, 0.967] | 0.998 [0.804, 1.195] |
| ser | w2_count_alloc_per_row | 155 | 155 | 143 | 142 | 154 | 0.998 [0.775, 1.227] | 0.919 [0.780, 1.095] | 0.918 [0.783, 1.088] | 0.997 [0.849, 1.171] |
| ser | w2_proj_alloc_per_row | 55 | 55 | 52 | 52 | 55 | 1.000 [0.407, 1.424] | 0.944 [0.155, 1.344] | 0.944 [0.387, 1.344] | 1.000 [0.579, 1.424] |
| ser | w2_iter_alloc_per_row | 246 | 246 | 222 | 222 | 246 | 1.000 [0.815, 1.000] | 0.903 [0.735, 1.130] | 0.903 [0.735, 0.903] | 1.000 [0.815, 1.227] |
| ser | w3_lookup_alloc_per_lookup | 3685 | 2977 | 3713 | 2981 | 3685 | 0.808 [0.784, 0.930] | 1.009 [0.874, 1.176] | 0.810 [0.790, 0.938] | 1.001 [0.875, 1.138] |
| ser | w3_present_alloc_per_lookup | 4517 | 3880 | 4547 | 3882 | 4518 | 0.858 [0.836, 0.946] | 1.006 [0.912, 1.132] | 0.859 [0.842, 0.955] | 1.000 [0.910, 1.094] |
| ser | w3_absent_alloc_per_lookup | 2853 | 2069 | 2878 | 2077 | 2853 | 0.727 [0.700, 0.901] | 1.008 [0.815, 1.253] | 0.730 [0.702, 0.908] | 1.002 [0.813, 1.219] |

## Stop-the-world GC time of the gating phases (ms, median over the kept rounds; information, not a figure of the rule)

| family | figure | A | B | C | D | Z |
|---|---|---|---|---|---|---|
| g1 | w1_insert_gc_ms | 32 | 22 | 34 | 22 | 34 |
| g1 | w2_scan_gc_ms | 22 | 23 | 23 | 24 | 23 |
| g1 | w3_lookup_gc_ms | 4 | 3 | 4 | 4 | 4 |
| ser | w1_insert_gc_ms | 748 | 705 | 742 | 694 | 748 |
| ser | w2_scan_gc_ms | 101 | 102 | 99 | 100 | 101 |
| ser | w3_lookup_gc_ms | 24 | 20 | 25 | 20 | 24 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a PR claims 'faster' on a workload only if the upper CI bound of the median per-round wall ratio is < 1.00 (>= 10 clean pairs, CI width <= 0.10) in BOTH families ('measured: faster by [lo, hi]'), or in ONE family (then the wording names that family and says the other did not show it); a CI containing 1.00 in both is 'no measurable wall effect (allocation only)', quoting both intervals; a lower bound > 1.00 is 'slower'. Non-regression: the upper bound of the PR's other gating figures <= 1.02 in both families. The A/A controls must have >= 10 clean pairs and a CI containing 1.00.

| PR | workload | figure | g1 ratio [CI] | ser ratio [CI] | claim | non-regression of its other figures | result |
|---|---|---|---|---|---|---|---|
| B | W1 (claimed) | w1_insert_ms | 0.986 [0.978, 0.999] (30 pairs) | 0.976 [0.964, 0.996] (30 pairs) | g1/ser faster | FAIL g1:w2_scan_ms, ser:w2_scan_ms | faster, but the non-regression bound fails (g1:w2_scan_ms, ser:w2_scan_ms): do not claim |
| B | W2 (bound) | w2_scan_ms | 0.998 [0.974, 1.033] (30 pairs) | 1.010 [0.974, 1.034] (30 pairs) | - | upper <= 1.02: NO | - |
| B | W3 (claimed) | w3_lookup_ms | 0.987 [0.973, 1.007] (30 pairs) | 1.000 [0.975, 1.011] (30 pairs) | none faster | FAIL g1:w2_scan_ms, ser:w2_scan_ms | no measurable wall effect, and the non-regression bound fails (g1:w2_scan_ms, ser:w2_scan_ms) |
| C | W1 (bound) | w1_insert_ms | 1.004 [0.991, 1.011] (30 pairs) | 0.995 [0.986, 1.003] (30 pairs) | - | upper <= 1.02: yes | - |
| C | W2 (claimed) | w2_scan_ms | 1.007 [0.970, 1.042] (30 pairs) | 0.967 [0.953, 0.985] (30 pairs) | ser faster | FAIL g1:w3_lookup_ms, ser:w3_lookup_ms | faster in ser only, but the non-regression bound fails (g1:w3_lookup_ms, ser:w3_lookup_ms): do not claim |
| C | W3 (bound) | w3_lookup_ms | 0.995 [0.979, 1.021] (30 pairs) | 1.001 [0.995, 1.023] (30 pairs) | - | upper <= 1.02: NO | - |
| D (B+C) | W1 (reported) | w1_insert_ms | 0.991 [0.981, 1.001] (30 pairs) | 0.984 [0.976, 0.990] (30 pairs) | - | - | reported only |
| D (B+C) | W2 (reported) | w2_scan_ms | 1.012 [0.975, 1.031] (30 pairs) | 0.965 [0.928, 0.981] (30 pairs) | - | - | reported only |
| D (B+C) | W3 (reported) | w3_lookup_ms | 1.012 [0.995, 1.028] (30 pairs) | 0.989 [0.979, 1.006] (30 pairs) | - | - | reported only |

**Result: WEAK, not reportable (g1 w1_insert_alloc_per_row B/A allocation ratio not deterministic: [0.855, 0.935] over the rounds; g1 w1_insert_alloc_per_row C/A allocation ratio not deterministic: [0.951, 1.073] over the rounds; g1 w1_insert_alloc_per_row D/A allocation ratio not deterministic: [0.855, 0.934] over the rounds; g1 w1_insert_alloc_per_row Z/A allocation ratio not deterministic: [0.957, 1.043] over the rounds; g1 w2_scan_alloc_per_row B/A allocation ratio not deterministic: [0.864, 1.201] over the rounds; g1 w2_scan_alloc_per_row C/A allocation ratio not deterministic: [0.734, 1.076] over the rounds; g1 w2_scan_alloc_per_row D/A allocation ratio not deterministic: [0.699, 1.112] over the rounds; g1 w2_scan_alloc_per_row Z/A allocation ratio not deterministic: [0.811, 1.364] over the rounds; g1 w3_lookup_alloc_per_lookup B/A allocation ratio not deterministic: [0.765, 0.919] over the rounds; g1 w3_lookup_alloc_per_lookup C/A allocation ratio not deterministic: [0.869, 1.197] over the rounds; g1 w3_lookup_alloc_per_lookup D/A allocation ratio not deterministic: [0.750, 0.929] over the rounds; g1 w3_lookup_alloc_per_lookup Z/A allocation ratio not deterministic: [0.885, 1.142] over the rounds; ser w1_insert_alloc_per_row B/A allocation ratio not deterministic: [0.879, 0.938] over the rounds; ser w1_insert_alloc_per_row C/A allocation ratio not deterministic: [0.958, 1.085] over the rounds; ser w1_insert_alloc_per_row D/A allocation ratio not deterministic: [0.879, 0.941] over the rounds; ser w1_insert_alloc_per_row Z/A allocation ratio not deterministic: [0.957, 1.058] over the rounds; ser w2_scan_alloc_per_row B/A allocation ratio not deterministic: [0.806, 1.096] over the rounds; ser w2_scan_alloc_per_row C/A allocation ratio not deterministic: [0.783, 1.082] over the rounds; ser w2_scan_alloc_per_row D/A allocation ratio not deterministic: [0.763, 0.967] over the rounds; ser w2_scan_alloc_per_row Z/A allocation ratio not deterministic: [0.804, 1.195] over the rounds; ser w3_lookup_alloc_per_lookup B/A allocation ratio not deterministic: [0.784, 0.930] over the rounds; ser w3_lookup_alloc_per_lookup C/A allocation ratio not deterministic: [0.874, 1.176] over the rounds; ser w3_lookup_alloc_per_lookup D/A allocation ratio not deterministic: [0.790, 0.938] over the rounds; ser w3_lookup_alloc_per_lookup Z/A allocation ratio not deterministic: [0.875, 1.138] over the rounds; ser w1_insert_ms A/A control not clean: CI [1.002, 1.017] excludes 1.00 (arm position or the machine biases the ratio)).**
