# ab.py score: native find_nearest, PR #203's code (A) vs the same tree with PR #204's new-head files (B): explicit opt-in include_vector=False

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-opt_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-opt_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-dft_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-opt_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-dft_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | qps | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Pre-registration")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | gate | verdict |
|---|---|---|---|---|---|---|
| 1536-opt_none | headline (opt-in, hits not read) | - | - | - | upper < 1.00: NO | no measurable win |
| 1536-opt_id | headline (opt-in, id read) | - | - | - | upper < 1.00: NO | no measurable win |
| 1536-opt_vec | info (opt-in, vector read) | - | - | - | - | - |
| 1536-dft_none | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 1536-dft_id | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 1536-dft_vec | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 1536-sql_id | control | - | - | - | - | - |
| 256-opt_none | headline (opt-in, hits not read) | - | - | - | upper < 1.00: NO | no measurable win |
| 256-opt_id | headline (opt-in, id read) | - | - | - | upper < 1.00: NO | no measurable win |
| 256-opt_vec | info (opt-in, vector read) | - | - | - | - | - |
| 256-dft_none | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 256-dft_id | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 256-dft_vec | default, non-inferior | - | - | - | lower <= 1.03: NO | SLOWER |
| 256-sql_id | control | - | - | - | - | - |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 56 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-opt_none | 1 | - | - |
| 1536-opt_id | 1 | - | - |
| 1536-opt_vec | 1 | - | - |
| 1536-dft_none | 1 | - | - |
| 1536-dft_id | 1 | - | - |
| 1536-dft_vec | 1 | - | - |
| 1536-sql_id | 1 | - | - |
| 256-opt_none | 1 | - | - |
| 256-opt_id | 1 | - | - |
| 256-opt_vec | 1 | - | - |
| 256-dft_none | 1 | - | - |
| 256-dft_id | 1 | - | - |
| 256-dft_vec | 1 | - | - |
| 256-sql_id | 1 | - | - |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-opt_none | 3.625 | 3.156 | 7.366 | 5.280 |
| 1536-opt_id | 3.612 | 2.941 | 7.351 | 5.468 |
| 1536-opt_vec | 3.651 | 3.591 | 6.751 | 6.873 |
| 1536-dft_none | 3.860 | 3.862 | 7.482 | 7.323 |
| 1536-dft_id | 3.856 | 3.697 | 7.187 | 7.375 |
| 1536-dft_vec | 3.820 | 3.855 | 6.791 | 7.453 |
| 1536-sql_id | 2.831 | 2.948 | 5.533 | 5.233 |
| 256-opt_none | 1.399 | 1.070 | 2.038 | 1.663 |
| 256-opt_id | 1.249 | 1.060 | 1.826 | 1.620 |
| 256-opt_vec | 1.239 | 1.633 | 1.845 | 2.341 |
| 256-dft_none | 1.243 | 1.224 | 2.124 | 2.005 |
| 256-dft_id | 1.414 | 1.271 | 1.877 | 1.844 |
| 256-dft_vec | 1.230 | 1.193 | 1.989 | 1.773 |
| 256-sql_id | 0.962 | 1.079 | 1.546 | 1.672 |

Non-inferiority line (default path, README point 3): default-call p50 intervals with lower end above 1.03: none.

Reported, not gating: opt_vec (the opt-in followed by reading every vector: one lookup per hit) and every p95 and qps figure above.

**Result: WEAK, not reportable: rerun on mini or a later night (1536-opt_none p50_ms: 1 clean pairs (need 10); 1536-opt_id p50_ms: 1 clean pairs (need 10); 1536-dft_none p50_ms: 1 clean pairs (need 10); 1536-dft_id p50_ms: 1 clean pairs (need 10); 1536-dft_vec p50_ms: 1 clean pairs (need 10); 1536-sql_id p50_ms: 1 clean pairs (need 10); and 6 more).**

WEAK: 1536-opt_none p50_ms: 1 clean pairs (need 10); 1536-opt_id p50_ms: 1 clean pairs (need 10); 1536-dft_none p50_ms: 1 clean pairs (need 10); 1536-dft_id p50_ms: 1 clean pairs (need 10); 1536-dft_vec p50_ms: 1 clean pairs (need 10); 1536-sql_id p50_ms: 1 clean pairs (need 10); 256-opt_none p50_ms: 1 clean pairs (need 10); 256-opt_id p50_ms: 1 clean pairs (need 10); 256-dft_none p50_ms: 1 clean pairs (need 10); 256-dft_id p50_ms: 1 clean pairs (need 10); 256-dft_vec p50_ms: 1 clean pairs (need 10); 256-sql_id p50_ms: 1 clean pairs (need 10)
