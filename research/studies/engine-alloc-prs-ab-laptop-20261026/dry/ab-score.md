# ab.py score: engine allocation PRs #10682 (LSM lookups) and #10681 (scan RID)

Arms: A = upstream main 9b7cd9a5eb, B = PR #10682 f9a1848199, C = PR #10681 0cb8efb30b, D = B+C merged, Z = A again (the A/A control). ab.py --noise, ABBA arm order, round 0 dropped. Ratio = arm / A, < 1 means the arm is faster (time) or allocates less.

| family | arm | figure | gate | clean pairs | median ratio | 95% CI | width | verdict |
|---|---|---|---|---|---|---|---|---|
| g1 | B (#10682 (LSM lookups)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | B (#10682 (LSM lookups)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | C (#10681 (scan RID)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | D (B+C merged) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| g1 | Z (A again (A/A)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | B (#10682 (LSM lookups)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | C (#10681 (scan RID)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | D (B+C merged) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w1_insert_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w2_scan_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w3_lookup_ms | yes | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w2_count_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w2_proj_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w2_iter_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w3_present_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | w3_absent_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |
| ser | Z (A again (A/A)) | setup_load_ms |  | 0 | - | - | - | too few clean pairs (need >= 7) |

## Allocation per row / lookup (thread allocated bytes; median over the kept rounds, ratio = median of the per-round arm/A, [min, max] over rounds)

| family | figure | A (bytes per op) | B | C | D | Z | B/A | C/A | D/A | Z/A |
|---|---|---|---|---|---|---|---|---|---|---|
| g1 | w1_insert_alloc_per_row | 4955 | 4332 | 4904 | 4348 | 4943 | 0.874 [0.874, 0.874] | 0.990 [0.990, 0.990] | 0.877 [0.877, 0.877] | 0.998 [0.998, 0.998] |
| g1 | w2_scan_alloc_per_row | 143 | 193 | 189 | 165 | 197 | 1.350 [1.350, 1.350] | 1.321 [1.321, 1.321] | 1.158 [1.158, 1.158] | 1.379 [1.379, 1.379] |
| g1 | w2_count_alloc_per_row | 173 | 268 | 249 | 207 | 223 | 1.554 [1.554, 1.554] | 1.441 [1.441, 1.441] | 1.196 [1.196, 1.196] | 1.290 [1.290, 1.290] |
| g1 | w2_proj_alloc_per_row | 9 | 9 | 63 | 63 | 66 | 1.000 [1.000, 1.000] | 6.804 [6.804, 6.804] | 6.815 [6.815, 6.815] | 7.141 [7.141, 7.141] |
| g1 | w2_iter_alloc_per_row | 246 | 301 | 254 | 227 | 302 | 1.221 [1.221, 1.221] | 1.033 [1.033, 1.033] | 0.921 [0.921, 0.921] | 1.227 [1.227, 1.227] |
| g1 | w3_lookup_alloc_per_lookup | 3924 | 3089 | 3924 | 3089 | 3427 | 0.787 [0.787, 0.787] | 1.000 [1.000, 1.000] | 0.787 [0.787, 0.787] | 0.873 [0.873, 0.873] |
| g1 | w3_present_alloc_per_lookup | 4625 | 3872 | 4625 | 3872 | 4273 | 0.837 [0.837, 0.837] | 1.000 [1.000, 1.000] | 0.837 [0.837, 0.837] | 0.924 [0.924, 0.924] |
| g1 | w3_absent_alloc_per_lookup | 3222 | 2306 | 3222 | 2306 | 2582 | 0.716 [0.716, 0.716] | 1.000 [1.000, 1.000] | 0.716 [0.716, 0.716] | 0.801 [0.801, 0.801] |
| ser | w1_insert_alloc_per_row | 4942 | 4360 | 4930 | 4381 | 4914 | 0.882 [0.882, 0.882] | 0.998 [0.998, 0.998] | 0.887 [0.887, 0.887] | 0.994 [0.994, 0.994] |
| ser | w2_scan_alloc_per_row | 191 | 184 | 182 | 143 | 155 | 0.961 [0.961, 0.961] | 0.949 [0.949, 0.949] | 0.748 [0.748, 0.748] | 0.810 [0.810, 0.810] |
| ser | w2_count_alloc_per_row | 262 | 221 | 204 | 198 | 210 | 0.842 [0.842, 0.842] | 0.779 [0.779, 0.779] | 0.757 [0.757, 0.757] | 0.801 [0.801, 0.801] |
| ser | w2_proj_alloc_per_row | 66 | 66 | 62 | 9 | 9 | 1.000 [1.000, 1.000] | 0.954 [0.954, 0.954] | 0.137 [0.137, 0.137] | 0.137 [0.137, 0.137] |
| ser | w2_iter_alloc_per_row | 246 | 265 | 278 | 222 | 246 | 1.077 [1.077, 1.077] | 1.130 [1.130, 1.130] | 0.903 [0.903, 0.903] | 1.000 [1.000, 1.000] |
| ser | w3_lookup_alloc_per_lookup | 3948 | 3113 | 3402 | 3113 | 3923 | 0.788 [0.788, 0.788] | 0.862 [0.862, 0.862] | 0.788 [0.788, 0.788] | 0.994 [0.994, 0.994] |
| ser | w3_present_alloc_per_lookup | 4649 | 3896 | 4221 | 3896 | 4624 | 0.838 [0.838, 0.838] | 0.908 [0.908, 0.908] | 0.838 [0.838, 0.838] | 0.995 [0.995, 0.995] |
| ser | w3_absent_alloc_per_lookup | 3246 | 2330 | 2582 | 2330 | 3222 | 0.718 [0.718, 0.718] | 0.795 [0.795, 0.795] | 0.718 [0.718, 0.718] | 0.993 [0.993, 0.993] |

## Stop-the-world GC time of the gating phases (ms, median over the kept rounds; information, not a figure of the rule)

| family | figure | A | B | C | D | Z |
|---|---|---|---|---|---|---|
| g1 | w1_insert_gc_ms | 36 | 38 | 24 | 44 | 34 |
| g1 | w2_scan_gc_ms | 8 | 9 | 9 | 7 | 9 |
| g1 | w3_lookup_gc_ms | 2 | 1 | 7 | 3 | 1 |
| ser | w1_insert_gc_ms | 173 | 164 | 180 | 157 | 178 |
| ser | w2_scan_gc_ms | 14 | 15 | 14 | 13 | 14 |
| ser | w3_lookup_gc_ms | 2 | 1 | 2 | 1 | 2 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a PR claims 'faster' on a workload only if the upper CI bound of the median per-round wall ratio is < 1.00 (>= 10 clean pairs, CI width <= 0.10) in BOTH families ('measured: faster by [lo, hi]'), or in ONE family (then the wording names that family and says the other did not show it); a CI containing 1.00 in both is 'no measurable wall effect (allocation only)', quoting both intervals; a lower bound > 1.00 is 'slower'. Non-regression: the upper bound of the PR's other gating figures <= 1.02 in both families. The A/A controls must have >= 10 clean pairs and a CI containing 1.00.

| PR | workload | figure | g1 ratio [CI] | ser ratio [CI] | claim | non-regression of its other figures | result |
|---|---|---|---|---|---|---|---|
| B | W1 (claimed) | w1_insert_ms | - | - | none faster | FAIL g1:w2_scan_ms, ser:w2_scan_ms | no measurable wall effect, and the non-regression bound fails (g1:w2_scan_ms, ser:w2_scan_ms) |
| B | W2 (bound) | w2_scan_ms | - | - | - | upper <= 1.02: NO | - |
| B | W3 (claimed) | w3_lookup_ms | - | - | none faster | FAIL g1:w2_scan_ms, ser:w2_scan_ms | no measurable wall effect, and the non-regression bound fails (g1:w2_scan_ms, ser:w2_scan_ms) |
| C | W1 (bound) | w1_insert_ms | - | - | - | upper <= 1.02: NO | - |
| C | W2 (claimed) | w2_scan_ms | - | - | none faster | FAIL g1:w1_insert_ms, g1:w3_lookup_ms, ser:w1_insert_ms, ser:w3_lookup_ms | no measurable wall effect, and the non-regression bound fails (g1:w1_insert_ms, g1:w3_lookup_ms, ser:w1_insert_ms, ser:w3_lookup_ms) |
| C | W3 (bound) | w3_lookup_ms | - | - | - | upper <= 1.02: NO | - |
| D (B+C) | W1 (reported) | w1_insert_ms | - | - | - | - | reported only |
| D (B+C) | W2 (reported) | w2_scan_ms | - | - | - | - | reported only |
| D (B+C) | W3 (reported) | w3_lookup_ms | - | - | - | - | reported only |

**Result: WEAK, not reportable (g1 w1_insert_ms A/A control: 0 clean pairs (need 10); g1 w2_scan_ms A/A control: 0 clean pairs (need 10); g1 w3_lookup_ms A/A control: 0 clean pairs (need 10); ser w1_insert_ms A/A control: 0 clean pairs (need 10); ser w2_scan_ms A/A control: 0 clean pairs (need 10); ser w3_lookup_ms A/A control: 0 clean pairs (need 10); g1 B w1_insert_ms: 0 clean pairs (need 10); ser B w1_insert_ms: 0 clean pairs (need 10); g1 B w2_scan_ms: 0 clean pairs (need 10); ser B w2_scan_ms: 0 clean pairs (need 10); g1 B w3_lookup_ms: 0 clean pairs (need 10); ser B w3_lookup_ms: 0 clean pairs (need 10); g1 C w1_insert_ms: 0 clean pairs (need 10); ser C w1_insert_ms: 0 clean pairs (need 10); g1 C w2_scan_ms: 0 clean pairs (need 10); ser C w2_scan_ms: 0 clean pairs (need 10); g1 C w3_lookup_ms: 0 clean pairs (need 10); ser C w3_lookup_ms: 0 clean pairs (need 10); g1 D w1_insert_ms: 0 clean pairs (need 10); ser D w1_insert_ms: 0 clean pairs (need 10); g1 D w2_scan_ms: 0 clean pairs (need 10); ser D w2_scan_ms: 0 clean pairs (need 10); g1 D w3_lookup_ms: 0 clean pairs (need 10); ser D w3_lookup_ms: 0 clean pairs (need 10)).**
