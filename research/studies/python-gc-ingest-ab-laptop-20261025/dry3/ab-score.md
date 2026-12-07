# ab.py score: the Python cyclic GC during insert_many (500,000 dict rows, slices of 100,000)

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. The Z rows are the A/A control (the default again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| jvm | B (B: gc.disable() around the call) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (B: gc.disable() around the call) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (B: gc.disable() around the call) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (B: gc.disable() around the call) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (B: gc.disable() around the call) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (B: gc.disable() around the call) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (C: library-side pause) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (C: library-side pause) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | C (C: library-side pause) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (Z: A/A control) | docs_insert_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (Z: A/A control) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (Z: A/A control) | docs_peak_rss_mib | RSS gate | 0 | - | - | too few clean pairs (need >= 7) |

## Raw medians per arm (rounds >= 1; min-max in brackets; GC figures are informational)

| wheel | arm | runs | insert s | load s | peak RSS MiB | Python GC s (all) | GC s inside insert_many | GC s while building rows | GC share of insert wall % |
|---|---|---|---|---|---|---|---|---|---|
| jvm | A | 1 | 2.29 [2.29-2.29] | 2.47 [2.47-2.47] | 323 [323-323] | 0.289 [0.289-0.289] | 0.193 [0.193-0.193] | 0.096 [0.096-0.096] | 8.4 |
| jvm | B | 1 | 2.24 [2.24-2.24] | 2.42 [2.42-2.42] | 299 [299-299] | 0.099 [0.099-0.099] | 0.000 [0.000-0.000] | 0.099 [0.099-0.099] | 0.0 |
| jvm | C | 1 | 2.13 [2.13-2.13] | 2.35 [2.35-2.35] | 295 [295-295] | 0.157 [0.157-0.157] | 0.024 [0.024-0.024] | 0.133 [0.133-0.133] | 1.1 |
| jvm | Z | 1 | 2.69 [2.69-2.69] | 2.88 [2.88-2.88] | 258 [258-258] | 0.939 [0.939-0.939] | 0.834 [0.834-0.834] | 0.105 [0.105-0.105] | 31.0 |
| native | A | 1 | 0.64 [0.64-0.64] | 0.77 [0.77-0.77] | 186 [186-186] | 0.042 [0.042-0.042] | 0.000 [0.000-0.000] | 0.042 [0.042-0.042] | 0.0 |
| native | B | 1 | 0.56 [0.56-0.56] | 0.66 [0.66-0.66] | 186 [186-186] | 0.040 [0.040-0.040] | 0.000 [0.000-0.000] | 0.040 [0.040-0.040] | 0.0 |
| native | C | 1 | 0.54 [0.54-0.54] | 0.66 [0.66-0.66] | 186 [186-186] | 0.049 [0.049-0.049] | 0.000 [0.000-0.000] | 0.049 [0.049-0.049] | 0.0 |
| native | Z | 1 | 0.44 [0.44-0.44] | 0.55 [0.55-0.55] | 186 [186-186] | 0.039 [0.039-0.039] | 0.000 [0.000-0.000] | 0.039 [0.039-0.039] | 0.0 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a candidate passes when (1) insert wall candidate/A: >= 10 clean pairs and the 95% CI upper bound <= 0.95; (2) load wall: >= 10 clean pairs and the CI upper bound <= 1.00; (3) peak RSS CI upper bound <= 1.10; (4) the A/A control on both wall figures has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. C passes -> ship C on that wheel; else B passes -> documentation tip only; else do not ship.

| wheel | candidate | insert pairs, CI | 1 insert | load CI | 2 load | RSS CI | 3 RSS | A/A (insert, load) | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | B | 0, - | FAIL | - | FAIL | - | FAIL | 0 -; 0 - | NOT clean | fail |
| jvm | C | 0, - | FAIL | - | FAIL | - | FAIL | 0 -; 0 - | NOT clean | fail |
| native | B | 0, - | FAIL | - | FAIL | - | FAIL | 0 -; 0 - | NOT clean | fail |
| native | C | 0, - | FAIL | - | FAIL | - | FAIL | 0 -; 0 - | NOT clean | fail |

- jvm wheel: do not ship (neither candidate passed).
- native wheel: do not ship (neither candidate passed).

**Result: WEAK, not reportable: rerun (jvm A/A control (insert): 0 clean pairs (need 10); jvm A/A control (load): 0 clean pairs (need 10); jvm B: 0 clean pairs on the insert wall (need 10); jvm B: 0 clean pairs on the load wall (need 10); jvm B: 0 clean pairs on peak RSS (need 10); jvm C: 0 clean pairs on the insert wall (need 10); jvm C: 0 clean pairs on the load wall (need 10); jvm C: 0 clean pairs on peak RSS (need 10); native A/A control (insert): 0 clean pairs (need 10); native A/A control (load): 0 clean pairs (need 10); native B: 0 clean pairs on the insert wall (need 10); native B: 0 clean pairs on the load wall (need 10); native B: 0 clean pairs on peak RSS (need 10); native C: 0 clean pairs on the insert wall (need 10); native C: 0 clean pairs on the load wall (need 10); native C: 0 clean pairs on peak RSS (need 10)).**
