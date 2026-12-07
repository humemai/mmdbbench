# ab.py score: the Python cyclic GC during insert_many (500,000 dict rows, slices of 100,000)

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. The Z rows are the A/A control (the default again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| jvm | B (B: gc.disable() around the call) | docs_insert_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | B (B: gc.disable() around the call) | docs_load_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | B (B: gc.disable() around the call) | docs_peak_rss_mib | RSS gate | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_insert_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_load_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | C (C: library-side pause) | docs_peak_rss_mib | RSS gate | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_insert_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_load_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (Z: A/A control) | docs_peak_rss_mib | RSS gate | 1 | - | - | too few clean pairs (need >= 7) |

## Raw medians per arm (rounds >= 1; min-max in brackets; GC figures are informational)

| wheel | arm | runs | insert s | load s | peak RSS MiB | Python GC s (all) | GC s inside insert_many | GC s while building rows | GC share of insert wall % |
|---|---|---|---|---|---|---|---|---|---|
| jvm | A | 1 | 1.80 [1.80-1.80] | 1.92 [1.92-1.92] | 307 [307-307] | 0.567 [0.567-0.567] | 0.501 [0.501-0.501] | 0.066 [0.066-0.066] | 27.8 |
| jvm | B | 1 | 1.50 [1.50-1.50] | 1.67 [1.67-1.67] | 261 [261-261] | 0.107 [0.107-0.107] | 0.000 [0.000-0.000] | 0.107 [0.107-0.107] | 0.0 |
| jvm | C | 1 | 1.36 [1.36-1.36] | 1.48 [1.48-1.48] | 287 [287-287] | 0.063 [0.063-0.063] | 0.000 [0.000-0.000] | 0.063 [0.063-0.063] | 0.0 |
| jvm | Z | 1 | 1.68 [1.68-1.68] | 1.79 [1.79-1.79] | 272 [272-272] | 0.451 [0.451-0.451] | 0.400 [0.400-0.400] | 0.051 [0.051-0.051] | 23.9 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a candidate passes when (1) insert wall candidate/A: >= 10 clean pairs and the 95% CI upper bound <= 0.95; (2) load wall: >= 10 clean pairs and the CI upper bound <= 1.00; (3) peak RSS CI upper bound <= 1.10; (4) the A/A control on both wall figures has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. C passes -> ship C on that wheel; else B passes -> documentation tip only; else do not ship.

| wheel | candidate | insert pairs, CI | 1 insert | load CI | 2 load | RSS CI | 3 RSS | A/A (insert, load) | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | B | 1, - | FAIL | - | FAIL | - | FAIL | 1 -; 1 - | NOT clean | fail |
| jvm | C | 1, - | FAIL | - | FAIL | - | FAIL | 1 -; 1 - | NOT clean | fail |

- jvm wheel: do not ship (neither candidate passed).

**Result: WEAK, not reportable: rerun (jvm A/A control (insert): 1 clean pairs (need 10); jvm A/A control (load): 1 clean pairs (need 10); jvm B: 1 clean pairs on the insert wall (need 10); jvm B: 1 clean pairs on the load wall (need 10); jvm B: 1 clean pairs on peak RSS (need 10); jvm C: 1 clean pairs on the insert wall (need 10); jvm C: 1 clean pairs on the load wall (need 10); jvm C: 1 clean pairs on peak RSS (need 10)).**
