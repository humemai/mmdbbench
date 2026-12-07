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
| jvm | A | 1 | 3.15 [3.15-3.15] | 3.31 [3.31-3.31] | 295 [295-295] | 0.942 [0.942-0.942] | 0.884 [0.884-0.884] | 0.058 [0.058-0.058] | 28.1 |
| jvm | B | 1 | 2.63 [2.63-2.63] | 2.85 [2.85-2.85] | 322 [322-322] | 0.110 [0.110-0.110] | 0.000 [0.000-0.000] | 0.110 [0.110-0.110] | 0.0 |
| jvm | C | 1 | 2.51 [2.51-2.51] | 2.71 [2.71-2.71] | 339 [339-339] | 0.106 [0.106-0.106] | 0.000 [0.000-0.000] | 0.106 [0.106-0.106] | 0.0 |
| jvm | Z | 1 | 2.63 [2.63-2.63] | 2.80 [2.80-2.80] | 291 [291-291] | 0.618 [0.618-0.618] | 0.530 [0.530-0.530] | 0.088 [0.088-0.088] | 20.2 |
| native | A | 1 | 1.82 [1.82-1.82] | 1.91 [1.91-1.91] | 278 [278-278] | 0.032 [0.032-0.032] | 0.000 [0.000-0.000] | 0.032 [0.032-0.032] | 0.0 |
| native | B | 1 | 1.78 [1.78-1.78] | 1.88 [1.88-1.88] | 264 [264-264] | 0.032 [0.032-0.032] | 0.000 [0.000-0.000] | 0.032 [0.032-0.032] | 0.0 |
| native | C | 1 | 1.77 [1.77-1.77] | 1.86 [1.86-1.86] | 264 [264-264] | 0.031 [0.031-0.031] | 0.000 [0.000-0.000] | 0.031 [0.031-0.031] | 0.0 |
| native | Z | 1 | 1.80 [1.80-1.80] | 1.89 [1.89-1.89] | 264 [264-264] | 0.032 [0.032-0.032] | 0.000 [0.000-0.000] | 0.032 [0.032-0.032] | 0.0 |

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
