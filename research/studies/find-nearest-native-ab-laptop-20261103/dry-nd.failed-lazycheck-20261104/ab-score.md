# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR #203's files overlaid (B), sub-study nd

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-fn_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | qps | 0 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_f64 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-fn_list64 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 256-sql_f32 | qps | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | speed (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|---|
| 1536-fn_f32 | headline | - | - | - | NO | no measurable win |
| 1536-fn_f64 | headline | - | - | - | NO | no measurable win |
| 1536-fn_list32 | other (must not regress) | - | - | - | - | - |
| 1536-fn_list64 | other (must not regress) | - | - | - | - | - |
| 1536-sql_f32 | control | - | - | - | - | unchanged |
| 256-fn_f32 | headline | - | - | - | NO | no measurable win |
| 256-fn_f64 | headline | - | - | - | NO | no measurable win |
| 256-fn_list32 | other (must not regress) | - | - | - | - | - |
| 256-fn_list64 | other (must not regress) | - | - | - | - | - |
| 256-sql_f32 | control | - | - | - | - | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/hits/dbfiles failures); 40 (unit, round) arm pairs compared by DIGEST: 0 differ.

A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):

| unit | clean pairs | median ratio Z/A | 95% CI |
|---|---|---|---|
| 1536-fn_f32 | 0 | - | - |
| 1536-fn_f64 | 0 | - | - |
| 1536-fn_list32 | 1 | - | - |
| 1536-fn_list64 | 1 | - | - |
| 1536-sql_f32 | 0 | - | - |
| 256-fn_f32 | 1 | - | - |
| 256-fn_f64 | 1 | - | - |
| 256-fn_list32 | 1 | - | - |
| 256-fn_list64 | 1 | - | - |
| 256-sql_f32 | 1 | - | - |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-fn_f32 | 3.904 | 3.760 | 7.018 | 7.257 |
| 1536-fn_f64 | 4.965 | 3.798 | 33.801 | 7.466 |
| 1536-fn_list32 | 3.759 | 3.842 | 6.706 | 7.284 |
| 1536-fn_list64 | 4.839 | 3.784 | 28.957 | 7.424 |
| 1536-sql_f32 | 2.791 | 2.878 | 5.286 | 5.238 |
| 256-fn_f32 | 1.292 | 1.316 | 1.992 | 1.880 |
| 256-fn_f64 | 1.625 | 1.349 | 2.369 | 1.935 |
| 256-fn_list32 | 1.273 | 1.278 | 2.200 | 1.999 |
| 256-fn_list64 | 1.479 | 1.388 | 2.253 | 2.063 |
| 256-sql_f32 | 1.057 | 1.154 | 1.712 | 1.820 |

Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: none.

**Result: WEAK, not reportable: rerun on mini or a later night (1536-fn_f32 p50_ms: 1 clean pairs (need 10); 1536-fn_f32 p95_ms: 1 clean pairs (need 10); 1536-fn_f32 qps: 1 clean pairs (need 10); 1536-fn_f64 p50_ms: 0 clean pairs (need 10); 1536-fn_f64 p95_ms: 0 clean pairs (need 10); 1536-fn_f64 qps: 0 clean pairs (need 10); and 24 more).**

WEAK: 1536-fn_f32 p50_ms: 1 clean pairs (need 10); 1536-fn_f32 p95_ms: 1 clean pairs (need 10); 1536-fn_f32 qps: 1 clean pairs (need 10); 1536-fn_f64 p50_ms: 0 clean pairs (need 10); 1536-fn_f64 p95_ms: 0 clean pairs (need 10); 1536-fn_f64 qps: 0 clean pairs (need 10); 1536-fn_list32 p50_ms: 1 clean pairs (need 10); 1536-fn_list32 p95_ms: 1 clean pairs (need 10); 1536-fn_list32 qps: 1 clean pairs (need 10); 1536-fn_list64 p50_ms: 1 clean pairs (need 10); 1536-fn_list64 p95_ms: 1 clean pairs (need 10); 1536-fn_list64 qps: 1 clean pairs (need 10); 1536-sql_f32 p50_ms: 1 clean pairs (need 10); 1536-sql_f32 p95_ms: 1 clean pairs (need 10); 1536-sql_f32 qps: 1 clean pairs (need 10); 256-fn_f32 p50_ms: 1 clean pairs (need 10); 256-fn_f32 p95_ms: 1 clean pairs (need 10); 256-fn_f32 qps: 1 clean pairs (need 10); 256-fn_f64 p50_ms: 1 clean pairs (need 10); 256-fn_f64 p95_ms: 1 clean pairs (need 10); 256-fn_f64 qps: 1 clean pairs (need 10); 256-fn_list32 p50_ms: 1 clean pairs (need 10); 256-fn_list32 p95_ms: 1 clean pairs (need 10); 256-fn_list32 qps: 1 clean pairs (need 10); 256-fn_list64 p50_ms: 1 clean pairs (need 10); 256-fn_list64 p95_ms: 1 clean pairs (need 10); 256-fn_list64 qps: 1 clean pairs (need 10); 256-sql_f32 p50_ms: 1 clean pairs (need 10); 256-sql_f32 p95_ms: 1 clean pairs (need 10); 256-sql_f32 qps: 1 clean pairs (need 10)
