# Own-vector T21 warm control: scored against the pre-registered rule (2026-11-08 08:26 KST)

Every table and every figure below is the output of `own-vector-t21-warm-control-20261108.py` (run: `uv run --no-project python -I own-vector-t21-warm-control-20261108.py`; it reads results/mixed.jsonl, the traces and the GC logs of `repros/own-vector-20261107/`, and writes nothing). The hand-written text is this header and the last section.

### Rule T21 as written (PREREGISTRATION.md, quoted by this script; the cap-8 bullet and the rerun bullet are applied below)
> A run is VOID (shown, left out of every verdict) on the checks of T13 (`tier_failures` 0, trace line counts 3000, 1200 and 3000, `cpus` 4, GC log with a consistent clock calibration, `loop_adds` 6000, `fresh_hit_rate` 1.000, the Config knobs in force) except the start-segment check, and on `warm_turns` not 150, `warm_inserts` not 3000, `warm_queries` not 600, or `final_size` minus `loop_start_size` not 6000.
> - Claim: "the heavy-phase p99 inflation is a warm-up effect". It holds when, in each of the arms `c2t2000-warm` and `c2t500-warm` (the cap-2 arms with the 10.12 and 7.84 medians), (1) the loop p99 over the quiet p99 of the same JVM is at or below 2.0 in at least 4 of 5 valid runs (the T13 status `below`; the median of five is then at or below 2.0 as well), and (2) the share of slow queries (a query above 2x its run's quiet p99) that sit in the first 10 percent of the turns of the timed loop (turns 0 to 29), as the median over the valid runs of the per-run share, is below 40 percent (it is 65 and 76 percent in the unwarmed c2t2000 and c2t500). A run without a slow query has no share; an arm in which no run has a slow query meets (2). Fewer than 5 valid runs in either deciding arm: no verdict. T21 applies to a dataset only where the unwarmed `c2t2000` and `c2t500` are `above` (4 of 5) in that dataset's p99 report; otherwise the report prints `na`.
> - Otherwise the claim is refuted, whatever the reason (a refutation with a `split` arm is called weak, and that arm is rerun). Then HD, the tail grown between seals, is the lead, and the next reading is: the arm `c2t2000-warm`, the report column "clean-query median / quiet p50 by third of the loop" (rising from the first to the third third means the cost grows with the tail), the column "slow in the first 10% of turns" (still at or above 40 percent means the cost recurs at the start of each heavy phase, for instance with every seal) and "post-quiet p99 / quiet p99".

### Provenance (queue markers, rows of mixed.jsonl)
| queue line | marker | rows | distinct (arm, rep) | arms with 5 reps | first and last row |
|---|---|---|---|---|---|
| ownvec-sift128-tier-p99 | .fail rc=2 2026-11-07T23:33:24+09:00 | 65 (fix6) | 65 | 13 of 13 | 2026-11-07 23:11 to 2026-11-07 23:33 |
| ownvec-dbpedia768-tier-p99 | .done rc=0 2026-11-08T01:29:02+09:00 | 65 (fix6) | 65 | 13 of 13 | 2026-11-07 23:34 to 2026-11-08 01:29 |
| ownvec-tier-p99-warm-test | .done rc=0 2026-11-08T07:44:14+09:00 | n/a | n/a | n/a | n/a |
| ownvec-sift128-tier-p99-warm | .done rc=0 2026-11-08T07:50:23+09:00 | 20 (fix6w) | 20 | 4 of 4 | 2026-11-08 07:44 to 2026-11-08 07:50 |
| ownvec-dbpedia768-tier-p99-warm | .done rc=0 2026-11-08T08:20:33+09:00 | 20 (fix6w) | 20 | 4 of 4 | 2026-11-08 07:51 to 2026-11-08 08:20 |

- columns of the analysed rows containing `recall`: none

### Validity (a run is VOID and left out of every verdict when a check of the rule fails)
- sift128: valid runs 20 of 20 cold (4 arms), 20 of 20 warm (4 arms); void runs: none; trace-derived p99s equal the row columns in 40 of 40 runs
- dbpedia768: valid runs 20 of 20 cold (4 arms), 20 of 20 warm (4 arms); void runs: none; trace-derived p99s equal the row columns in 40 of 40 runs

### sift128: ratio = loop p99 over the quiet p99 of the same JVM; medians are over valid runs; times in us
| arm | valid | ratio per run | median ratio | runs above 2.0x | status | quiet p50 | loop p50 | quiet p99 | loop p99 | loop p99.9 | loop max | slow queries | slow in first 10% of turns |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c2t2000 | 5 of 5 | 4.04 10.21 10.12 6.69 10.33 | 10.12 | 5 | above | 267.9 | 397.1 | 339.7 | 3467.6 | 4980.3 | 16763.0 | 342 | 65% (5 runs) |
| c2t2000-warm | 5 of 5 | 1.64 1.63 8.98 1.65 1.72 | 1.65 | 1 | below | 303.3 | 458.2 | 386.5 | 632.7 | 1037.7 | 3625.3 | 37 | 0% (5 runs) |
| c2t500 | 5 of 5 | 7.84 4.38 4.98 11.56 8.46 | 7.84 | 5 | above | 238.2 | 384.5 | 303.0 | 2347.4 | 3531.3 | 16248.5 | 270 | 76% (5 runs) |
| c2t500-warm | 5 of 5 | 1.89 2.59 1.75 5.26 5.58 | 2.59 | 3 | split | 237.0 | 364.9 | 301.5 | 785.4 | 3530.3 | 3978.5 | 72 | 0% (5 runs) |
| c8t2000 | 5 of 5 | 1.85 1.90 1.91 2.16 2.09 | 1.91 | 2 | split | 751.9 | 891.0 | 963.7 | 1841.0 | 3253.8 | 16540.9 | 66 | 92% (5 runs) |
| c8t2000-warm | 5 of 5 | 1.43 1.44 4.37 1.40 1.53 | 1.44 | 1 | below | 750.3 | 1024.8 | 957.8 | 1387.9 | 3997.3 | 4237.2 | 34 | 0% (5 runs) |
| c8t500 | 5 of 5 | 2.48 4.40 4.41 4.54 2.53 | 4.40 | 5 | above | 697.9 | 889.4 | 913.8 | 4000.3 | 4262.7 | 17764.7 | 252 | 55% (5 runs) |
| c8t500-warm | 5 of 5 | 1.21 4.34 1.21 4.31 1.21 | 1.21 | 2 | split | 701.5 | 816.8 | 925.4 | 1116.4 | 3208.5 | 4279.0 | 58 | 0% (5 runs) |

### dbpedia768: ratio = loop p99 over the quiet p99 of the same JVM; medians are over valid runs; times in us
| arm | valid | ratio per run | median ratio | runs above 2.0x | status | quiet p50 | loop p50 | quiet p99 | loop p99 | loop p99.9 | loop max | slow queries | slow in first 10% of turns |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c2t2000 | 5 of 5 | 1.90 1.81 1.87 1.94 3.33 | 1.90 | 1 | below | 1303.8 | 1977.3 | 1587.8 | 3037.6 | 3251.5 | 4229.2 | 78 | 0% (5 runs) |
| c2t2000-warm | 5 of 5 | 2.06 2.09 2.13 3.03 2.19 | 2.13 | 5 | above | 1279.5 | 2242.0 | 1553.8 | 3310.1 | 5889.6 | 6582.0 | 213 | 0% (5 runs) |
| c2t500 | 5 of 5 | 3.44 3.47 3.57 3.73 3.28 | 3.47 | 5 | above | 1144.1 | 1883.5 | 1397.2 | 4905.4 | 5519.7 | 6950.5 | 209 | 2% (5 runs) |
| c2t500-warm | 5 of 5 | 2.08 1.93 1.94 3.28 1.87 | 1.94 | 2 | split | 1128.9 | 2011.6 | 1364.9 | 2672.9 | 5354.3 | 5647.5 | 45 | 0% (5 runs) |
| c8t2000 | 5 of 5 | 1.24 1.25 1.23 1.25 1.24 | 1.24 | 0 | below | 3651.4 | 4254.9 | 4350.0 | 5425.1 | 5710.4 | 5831.8 | 2 | 0% (1 run) |
| c8t2000-warm | 5 of 5 | 1.62 1.62 1.59 1.61 1.62 | 1.62 | 0 | below | 3648.4 | 5082.2 | 4359.4 | 7055.9 | 7420.7 | 7492.3 | 0 | none (no slow query) |
| c8t500 | 5 of 5 | 1.31 1.26 1.28 1.29 1.28 | 1.28 | 0 | below | 4208.1 | 4974.1 | 4959.4 | 6336.1 | 6605.6 | 6689.5 | 3 | 0% (1 run) |
| c8t500-warm | 5 of 5 | 1.18 1.13 1.12 1.13 1.15 | 1.13 | 0 | below | 4213.2 | 4413.1 | 4979.3 | 5644.8 | 6095.5 | 6376.9 | 7 | 0% (2 runs) |

### T21 applied mechanically

**sift128**
- applies (unwarmed c2t2000 and c2t500 both `above` with 5 valid runs): yes; c2t2000 above (5 of 5 valid runs, 5 above 2.0x); c2t500 above (5 of 5 valid runs, 5 above 2.0x)
- c2t2000-warm: 5 valid of 5; ratios 1.64 1.63 8.98 1.65 1.72; 1 of 5 above 2.0x, status below, condition (1) met; slow in first 10% of turns 0% (5 runs), condition (2) met
- c2t500-warm: 5 valid of 5; ratios 1.89 2.59 1.75 5.26 5.58; 3 of 5 above 2.0x, status split, condition (1) NOT met; slow in first 10% of turns 0% (5 runs), condition (2) met
- verdict by the rule: refuted; the refutation is weak (the rule's word): c2t500-warm is split, rerun it with 10 or more runs
- pre-registered conclusion: T21 is refuted: T10 is a real failure at heavy insert rates (the p99 stays above 2.0x after 150 warm turns), the tail growth (HD) is the lead, and the layout study decides what to change; a change of the exact tail or of the seal trigger is then the next experiment.
- reruns with 10 or more runs by the rule's triggers: c2t2000-warm (median ratio 1.65 is in 1.5 to 2.5; 4 of 5 at or under 2.0x (within one run)); c2t500-warm (status split); c8t2000-warm (always); c8t500-warm (status split)

**dbpedia768**
- applies (unwarmed c2t2000 and c2t500 both `above` with 5 valid runs): NO; c2t2000 below (5 of 5 valid runs, 1 above 2.0x); c2t500 above (5 of 5 valid runs, 5 above 2.0x)
- c2t2000-warm: 5 valid of 5; ratios 2.06 2.09 2.13 3.03 2.19; 5 of 5 above 2.0x, status above, condition (1) NOT met; slow in first 10% of turns 0% (5 runs), condition (2) met
- c2t500-warm: 5 valid of 5; ratios 2.08 1.93 1.94 3.28 1.87; 2 of 5 above 2.0x, status split, condition (1) NOT met; slow in first 10% of turns 0% (5 runs), condition (2) met
- verdict by the rule: na (T21 does not apply to this dataset; the rule gives no verdict and no pre-registered conclusion)
- reruns with 10 or more runs by the rule's triggers: c2t2000-warm (median ratio 2.13 is in 1.5 to 2.5); c2t500-warm (status split; median ratio 1.94 is in 1.5 to 2.5; 3 of 5 at or under 2.0x (within one run)); c8t2000-warm (median ratio 1.62 is in 1.5 to 2.5; always)

### Cross-check against the generated reports (same arms, same ratios, same statuses)
| dataset | 8 arms equal to tier-p99-warm report | 4 cold arms equal to tier-p99 report | T21 verdict here | T21 verdict in report |
|---|---|---|---|---|
| sift128 | 8 of 8 | 4 of 4 | refuted | refuted |
| dbpedia768 | 8 of 8 | 4 of 4 | na | na |

### What the result does not show
- sift128: the rule gives `refuted`, and the rule itself calls it weak because c2t500-warm is `split`. Condition (2) is met in both deciding arms; condition (1) is met in c2t2000-warm and not in c2t500-warm. The pre-registered next step is the rerun of c2t500-warm with 10 or more runs. No rerun has been run.
- dbpedia768: no verdict, no pre-registered conclusion, because the unwarmed c2t2000 is `below` there. The warmed rows are shown for description only, and the rule gives them no reading (the warmed c2t2000 is `above` where the unwarmed one is `below`).
- n: the task text said n=1 per cell; the rule records n=5 fresh JVMs per arm and labels it descriptive. The study cites DECISIONS #240 as 5 or more runs per arm before any claim of 1.3x or more, so the floor is met, but T21 stays descriptive and every rerun trigger above is open.
- Why: no table here tests HD (tail grown between seals), which is the rule's lead, not a finding. The generated warm report has the column "clean-query median / quiet p50 by third of the loop"; this digest does not recompute it.
- Warm and cold arms differ in more than the warm-up: the timed loop starts from 3000 more vectors (`loop_start_size`), after a settle, from whatever segment layout the warm-up left (the start-segment check is dropped by the rule). The cold and warm groups ran hours apart, not interleaved.
- Whether 150 warm turns warm every path of the first tail fill, seal and merge is not known (CHANGELOG, "Not verified"). The rule fixes 150.
- Recall: the rows have no recall column and T21 has no recall condition. Only `fresh_hit_rate` enters, as a validity check.
- The sift128 cold group ended with rc 2 and a `.fail` marker. The marker is false: the `.out` ends with a `suite.sh` syntax error (line 225) after the last row, the 65 rows are complete, and the last row time equals the marker time. I found no note about it in CHANGELOG.md.
- One sift128 c2t2000-warm run is far above the other four. The 4-of-5 rule tolerates it; its cause is not examined.
- Shared code: the GC-log parse and clock calibration come from `tier_p99_report.py`, so the cross-check against the generated reports is not independent for that one validity check. Ratios, shares, statuses and the verdict are recomputed here from the traces.
- The verdict concerns the T10 bar at heavy insert rates in this harness. The tier policy stays decided by T9 and T17 to T20.
