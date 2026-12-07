# ab.py score: churn after bulk deletes (ArcadeData/arcadedb#10709), native and jvm wheels

native: maximum heap in every kept run [15539] MiB; 60 kept runs.
jvm: maximum heap in every kept run [15544] MiB; 60 kept runs.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 = the compared arm is faster (time) or smaller (RSS). gate = feeds the stop rule. Z rows = the A/A control (A again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| native | B (6 s pause) | reload_c25_s | yes | 12 | 0.967 | [0.960, 0.974] | B better by 3 to 4 percent |
| native | B (6 s pause) | reload_all_s |  | 12 | 0.969 | [0.965, 0.975] | B better by 2 to 4 percent |
| native | B (6 s pause) | reload_c1_s |  | 12 | 0.982 | [0.979, 0.988] | B better by 1 to 2 percent |
| native | B (6 s pause) | reloadwall_c25_s |  | 12 | 0.974 | [0.968, 0.981] | B better by 2 to 3 percent |
| native | B (6 s pause) | delete_c25_s |  | 12 | 1.060 | [1.035, 1.074] | B worse by 4 to 7 percent |
| native | B (6 s pause) | peak_rss_mib |  | 12 | 1.013 | [0.970, 1.047] | no detectable difference |
| native | C (COMPACT INDEX) | reload_c25_s | yes | 13 | 0.994 | [0.972, 1.008] | no detectable difference |
| native | C (COMPACT INDEX) | reload_all_s |  | 13 | 0.992 | [0.975, 1.005] | no detectable difference |
| native | C (COMPACT INDEX) | reload_c1_s |  | 13 | 0.999 | [0.993, 1.004] | no detectable difference |
| native | C (COMPACT INDEX) | reloadwall_c25_s |  | 13 | 0.995 | [0.976, 1.007] | no detectable difference |
| native | C (COMPACT INDEX) | delete_c25_s |  | 13 | 1.016 | [0.980, 1.038] | no detectable difference |
| native | C (COMPACT INDEX) | peak_rss_mib |  | 13 | 0.999 | [0.960, 1.083] | no detectable difference |
| native | Z (A/A) | reload_c25_s | yes | 13 | 0.996 | [0.991, 1.008] | no detectable difference |
| native | Z (A/A) | reload_all_s |  | 13 | 0.997 | [0.993, 1.004] | no detectable difference |
| native | Z (A/A) | reload_c1_s |  | 13 | 1.001 | [0.996, 1.008] | no detectable difference |
| native | Z (A/A) | reloadwall_c25_s |  | 13 | 0.998 | [0.993, 1.007] | no detectable difference |
| native | Z (A/A) | delete_c25_s |  | 13 | 1.006 | [0.986, 1.049] | no detectable difference |
| native | Z (A/A) | peak_rss_mib |  | 13 | 0.991 | [0.953, 1.039] | no detectable difference |
| jvm | B (6 s pause) | reload_c25_s | yes | 11 | 0.982 | [0.967, 0.991] | B better by 1 to 3 percent |
| jvm | B (6 s pause) | reload_all_s |  | 11 | 0.958 | [0.941, 0.966] | B better by 3 to 6 percent |
| jvm | B (6 s pause) | reload_c1_s |  | 11 | 0.852 | [0.838, 0.879] | B better by 12 to 16 percent |
| jvm | B (6 s pause) | reloadwall_c25_s |  | 11 | 0.991 | [0.982, 1.003] | no detectable difference |
| jvm | B (6 s pause) | delete_c25_s |  | 11 | 1.030 | [0.975, 1.066] | no detectable difference |
| jvm | B (6 s pause) | peak_rss_mib |  | 11 | 0.906 | [0.660, 1.005] | no detectable difference |
| jvm | C (COMPACT INDEX) | reload_c25_s | yes | 11 | 1.001 | [0.976, 1.012] | no detectable difference |
| jvm | C (COMPACT INDEX) | reload_all_s |  | 11 | 0.992 | [0.986, 1.009] | no detectable difference |
| jvm | C (COMPACT INDEX) | reload_c1_s |  | 11 | 0.977 | [0.935, 1.023] | no detectable difference |
| jvm | C (COMPACT INDEX) | reloadwall_c25_s |  | 11 | 0.995 | [0.981, 1.007] | no detectable difference |
| jvm | C (COMPACT INDEX) | delete_c25_s |  | 11 | 1.006 | [0.983, 1.051] | no detectable difference |
| jvm | C (COMPACT INDEX) | peak_rss_mib |  | 11 | 0.882 | [0.784, 1.110] | no detectable difference |
| jvm | Z (A/A) | reload_c25_s | yes | 11 | 1.022 | [0.994, 1.046] | no detectable difference |
| jvm | Z (A/A) | reload_all_s |  | 11 | 1.012 | [0.992, 1.049] | no detectable difference |
| jvm | Z (A/A) | reload_c1_s |  | 11 | 0.976 | [0.949, 1.034] | no detectable difference |
| jvm | Z (A/A) | reloadwall_c25_s |  | 11 | 1.009 | [0.989, 1.037] | no detectable difference |
| jvm | Z (A/A) | delete_c25_s |  | 11 | 1.014 | [0.960, 1.056] | no detectable difference |
| jvm | Z (A/A) | peak_rss_mib |  | 11 | 0.956 | [0.853, 1.153] | no detectable difference |

## File size per cycle (deterministic; median over the kept runs of each arm, round 0 included; MiB; cycle 0 = after the setup load)

### native

| arm | runs | c0 total | c1 total | c2 total | c3 total | c4 total | c5 total | c5 bucket | c5 bucket pages | c5 spread (max-min)/median | c5 total / A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 15 | 271.5 | 315.0 | 303.8 | 320.6 | 304.3 | 320.5 | 288.2 | 4611 | 0.000 | 1.000 |
| B | 15 | 271.5 | 315.0 | 303.8 | 320.6 | 304.3 | 320.5 | 288.2 | 4611 | 0.000 | 1.000 |
| C | 15 | 271.5 | 315.0 | 303.8 | 320.6 | 304.3 | 320.5 | 288.2 | 4611 | 0.000 | 1.000 |
| Z | 15 | 271.5 | 315.0 | 303.8 | 320.6 | 304.3 | 320.5 | 288.2 | 4611 | 0.000 | 1.000 |

### jvm

| arm | runs | c0 total | c1 total | c2 total | c3 total | c4 total | c5 total | c5 bucket | c5 bucket pages | c5 spread (max-min)/median | c5 total / A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 15 | 270.3 | 313.8 | 302.5 | 341.2 | 324.7 | 340.9 | 308.6 | 4937 | 0.011 | 1.000 |
| B | 15 | 270.3 | 313.8 | 302.5 | 319.3 | 303.1 | 319.4 | 287.0 | 4592 | 0.000 | 0.937 |
| C | 15 | 270.3 | 313.8 | 302.5 | 341.2 | 324.7 | 340.9 | 308.6 | 4937 | 0.015 | 1.000 |
| Z | 15 | 270.3 | 313.8 | 302.5 | 341.2 | 324.7 | 340.9 | 308.6 | 4937 | 0.008 | 1.000 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): per wheel, ESCALATE #10709 with numbers when median(A)/median(B) of the total size after cycle 5 >= 1.25, or arm B (6 s pause) has >= 10 clean pairs and the 95% CI upper bound of B/A on reload_c25_s < 0.95; otherwise 'measured, small'. The A/A control must be clean (>= 10 clean pairs, CI contains 1.00; size ratio Z/A within [0.97, 1.03]).

| wheel | size A/B (c5 total) | size cond (>= 1.25) | B/A reload c2-5: pairs, CI | time cond (upper < 0.95) | A/A reload: pairs, CI | A/A size Z/A | C/A reload: pairs, CI | size A/C | verdict |
|---|---|---|---|---|---|---|---|---|---|
| native | 1.000 | no | 12, [0.960, 0.974] | no | 13, [0.991, 1.008] | 1.000 | 13, [0.972, 1.008] | 1.000 | measured, small |
| jvm | 1.068 | no | 11, [0.967, 0.991] | no | 11, [0.994, 1.046] | 1.000 | 11, [0.976, 1.012] | 1.000 | measured, small |

- native: comment on #10709 'measured, small'; docs: no pause recommendation needed. COMPACT INDEX does not meet the same bar (C arm). REBUILD TYPE is not measured by this study.
- jvm: comment on #10709 'measured, small'; docs: no pause recommendation needed. COMPACT INDEX does not meet the same bar (C arm). REBUILD TYPE is not measured by this study.

ok
