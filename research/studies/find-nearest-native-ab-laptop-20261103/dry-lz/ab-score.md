# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR #204's files overlaid (B), sub-study lz

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-hit_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-hit_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_id | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_id | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 256-hit_id | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 256-hit_id | qps | 0 | - | - | too few clean pairs (need >= 7) |
| 256-hit_none | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_none | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_none | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_vec | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_vec | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-hit_vec | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_id | qps | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | speed (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|---|
| 1536-hit_id | headline | - | - | - | NO | no measurable win |
| 1536-hit_none | headline | - | - | - | NO | no measurable win |
| 1536-hit_vec | hit_vec (relaxed 1.10) | - | - | - | - | - |
| 1536-sql_id | control | - | - | - | - | unchanged |
| 256-hit_id | headline | - | - | - | NO | no measurable win |
| 256-hit_none | headline | - | - | - | NO | no measurable win |
| 256-hit_vec | hit_vec (relaxed 1.10) | - | - | - | - | - |
| 256-sql_id | control | - | - | - | - | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 32 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-hit_id | 1 | - | - |
| 1536-hit_none | 1 | - | - |
| 1536-hit_vec | 1 | - | - |
| 1536-sql_id | 1 | - | - |
| 256-hit_id | 0 | - | - |
| 256-hit_none | 1 | - | - |
| 256-hit_vec | 1 | - | - |
| 256-sql_id | 1 | - | - |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-hit_id | 3.992 | 2.968 | 7.101 | 5.199 |
| 1536-hit_none | 3.726 | 3.065 | 7.247 | 5.607 |
| 1536-hit_vec | 3.752 | 3.724 | 7.058 | 6.773 |
| 1536-sql_id | 2.823 | 2.855 | 5.532 | 5.469 |
| 256-hit_id | 1.596 | 1.340 | 2.210 | 2.003 |
| 256-hit_none | 1.447 | 1.267 | 1.973 | 1.926 |
| 256-hit_vec | 1.495 | 1.750 | 2.119 | 2.406 |
| 256-sql_id | 1.111 | 1.071 | 1.738 | 1.688 |

Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: none.

**Result: WEAK, not reportable: rerun on mini or a later night (1536-hit_id p50_ms: 1 clean pairs (need 10); 1536-hit_id p95_ms: 1 clean pairs (need 10); 1536-hit_id qps: 1 clean pairs (need 10); 1536-hit_none p50_ms: 1 clean pairs (need 10); 1536-hit_none p95_ms: 1 clean pairs (need 10); 1536-hit_none qps: 1 clean pairs (need 10); and 18 more).**

WEAK: 1536-hit_id p50_ms: 1 clean pairs (need 10); 1536-hit_id p95_ms: 1 clean pairs (need 10); 1536-hit_id qps: 1 clean pairs (need 10); 1536-hit_none p50_ms: 1 clean pairs (need 10); 1536-hit_none p95_ms: 1 clean pairs (need 10); 1536-hit_none qps: 1 clean pairs (need 10); 1536-hit_vec p50_ms: 1 clean pairs (need 10); 1536-hit_vec p95_ms: 1 clean pairs (need 10); 1536-hit_vec qps: 1 clean pairs (need 10); 1536-sql_id p50_ms: 1 clean pairs (need 10); 1536-sql_id p95_ms: 1 clean pairs (need 10); 1536-sql_id qps: 1 clean pairs (need 10); 256-hit_id p50_ms: 0 clean pairs (need 10); 256-hit_id p95_ms: 0 clean pairs (need 10); 256-hit_id qps: 0 clean pairs (need 10); 256-hit_none p50_ms: 1 clean pairs (need 10); 256-hit_none p95_ms: 1 clean pairs (need 10); 256-hit_none qps: 1 clean pairs (need 10); 256-hit_vec p50_ms: 1 clean pairs (need 10); 256-hit_vec p95_ms: 1 clean pairs (need 10); 256-hit_vec qps: 1 clean pairs (need 10); 256-sql_id p50_ms: 1 clean pairs (need 10); 256-sql_id p95_ms: 1 clean pairs (need 10); 256-sql_id qps: 1 clean pairs (need 10)
