# ab.py score: the Python cyclic GC during insert_many (500,000 dict rows, slices of 100,000)

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. The Z rows are the A/A control (the default again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| jvm | B (B: gc.disable() around the call) | docs_insert_s | yes | 13 | 0.854 | [0.797, 0.875] | B better by 12 to 20 percent |
| jvm | B (B: gc.disable() around the call) | docs_load_s | yes | 13 | 0.881 | [0.847, 0.895] | B better by 10 to 15 percent |
| jvm | B (B: gc.disable() around the call) | docs_peak_rss_mib | RSS gate | 13 | 0.940 | [0.895, 1.076] | no detectable difference |
| jvm | C (C: library-side pause) | docs_insert_s | yes | 12 | 0.860 | [0.819, 0.903] | B better by 10 to 18 percent |
| jvm | C (C: library-side pause) | docs_load_s | yes | 12 | 0.876 | [0.861, 0.923] | B better by 8 to 14 percent |
| jvm | C (C: library-side pause) | docs_peak_rss_mib | RSS gate | 12 | 0.976 | [0.924, 1.057] | no detectable difference |
| jvm | Z (Z: A/A control) | docs_insert_s | yes | 13 | 1.080 | [0.957, 1.105] | no detectable difference |
| jvm | Z (Z: A/A control) | docs_load_s | yes | 13 | 1.044 | [0.974, 1.084] | no detectable difference |
| jvm | Z (Z: A/A control) | docs_peak_rss_mib | RSS gate | 13 | 0.986 | [0.912, 1.085] | no detectable difference |

## Raw medians per arm (rounds >= 1; min-max in brackets; GC figures are informational)

| wheel | arm | runs | insert s | load s | peak RSS MiB | Python GC s (all) | GC s inside insert_many | GC s while building rows | GC share of insert wall % |
|---|---|---|---|---|---|---|---|---|---|
| jvm | A | 14 | 6.52 [5.61-8.20] | 8.16 [7.29-9.76] | 1171 [993-1326] | 2.702 [1.752-4.501] | 1.732 [0.738-3.512] | 0.947 [0.798-1.033] | 26.6 |
| jvm | B | 14 | 5.52 [5.24-5.69] | 7.09 [6.90-7.26] | 1118 [1028-1196] | 0.934 [0.823-1.000] | 0.000 [0.000-0.000] | 0.934 [0.823-1.000] | 0.0 |
| jvm | C | 14 | 5.58 [5.26-5.85] | 7.13 [6.73-7.47] | 1129 [1032-1182] | 0.908 [0.807-0.972] | 0.000 [0.000-0.000] | 0.908 [0.807-0.972] | 0.0 |
| jvm | Z | 14 | 6.82 [6.06-7.42] | 8.33 [7.73-9.07] | 1113 [979-1462] | 2.787 [1.912-3.796] | 1.896 [0.930-2.921] | 0.898 [0.821-1.056] | 27.8 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a candidate passes when (1) insert wall candidate/A: >= 10 clean pairs and the 95% CI upper bound <= 0.95; (2) load wall: >= 10 clean pairs and the CI upper bound <= 1.00; (3) peak RSS CI upper bound <= 1.10; (4) the A/A control on both wall figures has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. C passes -> ship C on that wheel; else B passes -> documentation tip only; else do not ship.

| wheel | candidate | insert pairs, CI | 1 insert | load CI | 2 load | RSS CI | 3 RSS | A/A (insert, load) | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | B | 13, [0.797, 0.875] | pass | [0.847, 0.895] | pass | [0.895, 1.076] | pass | 13 [0.957, 1.105]; 13 [0.974, 1.084] | clean | **PASS** |
| jvm | C | 12, [0.819, 0.903] | pass | [0.861, 0.923] | pass | [0.924, 1.057] | pass | 13 [0.957, 1.105]; 13 [0.974, 1.084] | clean | **PASS** |

- jvm wheel: ship C (library-side pause in insert_many; the README's semantic risk applies).

**Result: ok (every candidate insert-wall figure has >= 10 clean pairs and a CI width <= 0.10, the A/A controls are clean).**
