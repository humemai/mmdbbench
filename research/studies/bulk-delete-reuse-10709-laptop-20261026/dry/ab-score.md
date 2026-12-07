# ab.py score: churn after bulk deletes (ArcadeData/arcadedb#10709), native and jvm wheels

native: maximum heap in every kept run [4096] MiB; 8 kept runs.
jvm: maximum heap in every kept run [4096] MiB; 8 kept runs.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 = the compared arm is faster (time) or smaller (RSS). gate = feeds the stop rule. Z rows = the A/A control (A again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| native | B (6 s pause) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (6 s pause) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (6 s pause) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (6 s pause) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (6 s pause) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (6 s pause) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (COMPACT INDEX) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (6 s pause) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (COMPACT INDEX) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | reload_c25_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | reload_all_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | reload_c1_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | reloadwall_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | delete_c25_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |

## File size per cycle (deterministic; median over the kept runs of each arm, round 0 included; MiB; cycle 0 = after the setup load)

### native

| arm | runs | c0 total | c1 total | c2 total | c3 total | c4 total | c5 total | c5 bucket | c5 bucket pages | c5 spread (max-min)/median | c5 total / A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2 | 54.6 | 63.0 | 88.4 | 91.3 | 94.0 | 96.7 | 79.0 | 1264 | 0.000 | 1.000 |
| B | 2 | 54.6 | 63.0 | 66.5 | 69.3 | 72.2 | 74.9 | 57.2 | 915 | 0.000 | 0.774 |
| C | 2 | 54.6 | 62.9 | 88.1 | 91.1 | 93.7 | 96.4 | 79.0 | 1264 | 0.000 | 0.997 |
| Z | 2 | 54.6 | 63.0 | 88.4 | 91.3 | 94.0 | 96.7 | 79.0 | 1264 | 0.000 | 1.000 |

### jvm

| arm | runs | c0 total | c1 total | c2 total | c3 total | c4 total | c5 total | c5 bucket | c5 bucket pages | c5 spread (max-min)/median | c5 total / A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2 | 54.3 | 62.7 | 88.0 | 91.0 | 93.7 | 96.3 | 78.6 | 1258 | 0.000 | 1.000 |
| B | 2 | 54.3 | 62.7 | 66.3 | 69.0 | 72.0 | 74.6 | 56.9 | 911 | 0.000 | 0.775 |
| C | 2 | 54.3 | 62.7 | 87.7 | 90.7 | 93.4 | 96.1 | 78.6 | 1258 | 0.000 | 0.997 |
| Z | 2 | 54.3 | 62.7 | 88.0 | 91.0 | 93.7 | 96.3 | 78.6 | 1258 | 0.000 | 1.000 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): per wheel, ESCALATE #10709 with numbers when median(A)/median(B) of the total size after cycle 5 >= 1.25, or arm B (6 s pause) has >= 10 clean pairs and the 95% CI upper bound of B/A on reload_c25_s < 0.95; otherwise 'measured, small'. The A/A control must be clean (>= 10 clean pairs, CI contains 1.00; size ratio Z/A within [0.97, 1.03]).

| wheel | size A/B (c5 total) | size cond (>= 1.25) | B/A reload c2-5: pairs, CI | time cond (upper < 0.95) | A/A reload: pairs, CI | A/A size Z/A | C/A reload: pairs, CI | size A/C | verdict |
|---|---|---|---|---|---|---|---|---|---|
| native | 1.291 | yes | 0, - | no | 0, - | 1.000 | 0, - | 1.003 | **ESCALATE #10709 with numbers** |
| jvm | 1.291 | yes | 0, - | no | 0, - | 1.000 | 0, - | 1.003 | **ESCALATE #10709 with numbers** |

- native: ESCALATE (file growth A/B 1.291 >= 1.25); docs: recommend a pause of more than 5 s after a bulk delete. COMPACT INDEX does not meet the same bar (C arm). REBUILD TYPE is not measured by this study.
- jvm: ESCALATE (file growth A/B 1.291 >= 1.25); docs: recommend a pause of more than 5 s after a bulk delete. COMPACT INDEX does not meet the same bar (C arm). REBUILD TYPE is not measured by this study.

WEAK, not reportable: native A: 2 kept run(s) for the size figure (need 3); native B: 2 kept run(s) for the size figure (need 3); jvm A: 2 kept run(s) for the size figure (need 3); jvm B: 2 kept run(s) for the size figure (need 3); native A/A control: 0 clean pairs on reload_c25_s (need 10); native B/A: 0 clean pairs on reload_c25_s (need 10); native C/A: 0 clean pairs on reload_c25_s (need 10); jvm A/A control: 0 clean pairs on reload_c25_s (need 10); jvm B/A: 0 clean pairs on reload_c25_s (need 10); jvm C/A: 0 clean pairs on reload_c25_s (need 10)
