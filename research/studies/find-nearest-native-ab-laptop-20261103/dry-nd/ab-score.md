# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR #203's files overlaid (B), sub-study nd

ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).

| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| 1536-fn_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_f64 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list32 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-fn_list64 | qps | 1 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 1536-sql_f32 | qps | 0 | - | - | too few clean pairs (need >= 7) |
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
| 256-sql_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 256-sql_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| 256-sql_f32 | qps | 0 | - | - | too few clean pairs (need >= 7) |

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
| 1536-fn_f32 | 1 | - | - |
| 1536-fn_f64 | 1 | - | - |
| 1536-fn_list32 | 1 | - | - |
| 1536-fn_list64 | 1 | - | - |
| 1536-sql_f32 | 1 | - | - |
| 256-fn_f32 | 1 | - | - |
| 256-fn_f64 | 1 | - | - |
| 256-fn_list32 | 1 | - | - |
| 256-fn_list64 | 1 | - | - |
| 256-sql_f32 | 1 | - | - |

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| 1536-fn_f32 | 3.771 | 3.926 | 7.073 | 6.956 |
| 1536-fn_f64 | 5.001 | 3.756 | 33.448 | 7.531 |
| 1536-fn_list32 | 3.817 | 3.779 | 6.890 | 7.004 |
| 1536-fn_list64 | 4.946 | 3.680 | 33.149 | 6.845 |
| 1536-sql_f32 | 2.886 | 3.001 | 5.679 | 5.376 |
| 256-fn_f32 | 1.319 | 1.352 | 2.109 | 2.030 |
| 256-fn_f64 | 1.493 | 1.404 | 2.099 | 2.149 |
| 256-fn_list32 | 1.283 | 1.230 | 1.886 | 1.768 |
| 256-fn_list64 | 1.693 | 1.242 | 2.383 | 1.864 |
| 256-sql_f32 | 1.137 | 1.224 | 1.761 | 1.688 |

Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: none.

**Result: WEAK, not reportable: rerun on mini or a later night (1536-fn_f32 p50_ms: 1 clean pairs (need 10); 1536-fn_f32 p95_ms: 1 clean pairs (need 10); 1536-fn_f32 qps: 1 clean pairs (need 10); 1536-fn_f64 p50_ms: 1 clean pairs (need 10); 1536-fn_f64 p95_ms: 1 clean pairs (need 10); 1536-fn_f64 qps: 1 clean pairs (need 10); and 24 more).**

WEAK: 1536-fn_f32 p50_ms: 1 clean pairs (need 10); 1536-fn_f32 p95_ms: 1 clean pairs (need 10); 1536-fn_f32 qps: 1 clean pairs (need 10); 1536-fn_f64 p50_ms: 1 clean pairs (need 10); 1536-fn_f64 p95_ms: 1 clean pairs (need 10); 1536-fn_f64 qps: 1 clean pairs (need 10); 1536-fn_list32 p50_ms: 1 clean pairs (need 10); 1536-fn_list32 p95_ms: 1 clean pairs (need 10); 1536-fn_list32 qps: 1 clean pairs (need 10); 1536-fn_list64 p50_ms: 1 clean pairs (need 10); 1536-fn_list64 p95_ms: 1 clean pairs (need 10); 1536-fn_list64 qps: 1 clean pairs (need 10); 1536-sql_f32 p50_ms: 0 clean pairs (need 10); 1536-sql_f32 p95_ms: 0 clean pairs (need 10); 1536-sql_f32 qps: 0 clean pairs (need 10); 256-fn_f32 p50_ms: 1 clean pairs (need 10); 256-fn_f32 p95_ms: 1 clean pairs (need 10); 256-fn_f32 qps: 1 clean pairs (need 10); 256-fn_f64 p50_ms: 1 clean pairs (need 10); 256-fn_f64 p95_ms: 1 clean pairs (need 10); 256-fn_f64 qps: 1 clean pairs (need 10); 256-fn_list32 p50_ms: 1 clean pairs (need 10); 256-fn_list32 p95_ms: 1 clean pairs (need 10); 256-fn_list32 qps: 1 clean pairs (need 10); 256-fn_list64 p50_ms: 1 clean pairs (need 10); 256-fn_list64 p95_ms: 1 clean pairs (need 10); 256-fn_list64 qps: 1 clean pairs (need 10); 256-sql_f32 p50_ms: 0 clean pairs (need 10); 256-sql_f32 p95_ms: 0 clean pairs (need 10); 256-sql_f32 qps: 0 clean pairs (need 10)
