# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 39 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:e83947e64661

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_l2_create_vertices | guard | GUARD | 8.556 | 8.472 | 8.566 | 0.989 [0.988, 0.991] | 10 | 1.001 [1.000, 1.002] | PATH-FAIL | probe of arm B: expected n:arcadedb n gb colp, never called |
| n_l2_delete | guard | GUARD | 812.6 | 809.6 | 811.8 | 0.996 [0.993, 1.000] | 10 | 1.000 [0.999, 1.003] | SAME |  |
| n_l2_load_total | guard | GUARD | 5.836 | 5.870 | 5.837 | 1.004 [1.002, 1.007] | 10 | 1.001 [0.997, 1.001] | SAME |  |
| n_l2_new_edges | guard | GUARD | 2.183 | 2.164 | 2.185 | 0.990 [0.987, 0.996] | 10 | 0.998 [0.996, 1.003] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 48.937 | 48.578 | 48.872 | 0.995 [0.985, 0.998] | 10 | 1.001 [0.986, 1.011] | PATH-FAIL | probe of arm B: n:string at called 30 times, the row says never |
| n_l2_read_point | guard | GUARD | 24.184 | 23.695 | 24.070 | 0.983 [0.976, 0.991] | 10 | 1.003 [0.993, 1.010] | PATH-FAIL | probe of arm B: n:string at called 30 times, the row says never |
| n_l2_update | guard | GUARD | 86.375 | 87.297 | 86.538 | 1.012 [1.006, 1.016] | 10 | 1.003 [1.001, 1.012] | INVALID | A/A CI [1.001, 1.012] excludes 1.00 and the B/A interval does not lie outside it |
| n_l2_write | guard | GUARD | 612.5 | 595.2 | 611.0 | 0.972 [0.969, 0.977] | 10 | 0.999 [0.995, 1.002] | UNRESOLVED |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| n_l2_create_vertices | ok 8e6bb0cc25c1d1e2 | ok 8e6bb0cc25c1d1e2 |
| n_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| n_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| n_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| n_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| n_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| n_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| n_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| GUARD | - | n_l2_create_vertices (PATH-FAIL), n_l2_new_edges (SAME), n_l2_load_total (SAME), n_l2_write (UNRESOLVED), n_l2_update (INVALID), n_l2_delete (SAME), n_l2_read_point (PATH-FAIL), n_l2_read_hop1 (PATH-FAIL) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_l2_create_vertices | 211.2 | 213.1 | 1.009 [1.008, 1.009] | 110.9 | 111.4 | 1.004 [1.004, 1.004] | 398.3 | 412.5 |
| n_l2_delete | 261.8 | 266.2 | 1.017 [1.014, 1.019] | 138.5 | 138.8 | 1.007 [0.995, 1.010] | 2328.6 | 2541.6 |
| n_l2_load_total | 261.3 | 263.8 | 1.009 [1.007, 1.010] | 156.3 | 157.0 | 1.004 [1.001, 1.004] | 582.7 | 596.0 |
| n_l2_new_edges | 228.9 | 230.6 | 1.007 [1.005, 1.008] | 126.5 | 125.8 | 0.995 [0.991, 0.995] | 214.7 | 196.0 |
| n_l2_read_hop1 | 237.6 | 241.3 | 1.019 [1.013, 1.022] | 128.9 | 128.1 | 1.000 [0.990, 1.005] | 22454.3 | 21086.2 |
| n_l2_read_point | 226.4 | 230.7 | 1.018 [1.016, 1.020] | 118.1 | 118.0 | 1.000 [0.995, 1.002] | 0.0 | 0.0 |
| n_l2_update | 254.4 | 258.6 | 1.017 [1.014, 1.018] | 136.2 | 136.3 | 1.001 [0.997, 1.003] | 2971.6 | 3139.6 |
| n_l2_write | 267.0 | 270.4 | 1.012 [1.010, 1.013] | 133.6 | 133.3 | 1.000 [0.994, 1.004] | -8755.2 | -7919.6 |

## Summary

IMPROVED 0, FASTER 0, SAME 3, UNRESOLVED 1, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 3, BUILD-SUSPECT 0, WEAK 0, INVALID 1, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_l2_create_vertices, n_l2_read_hop1, n_l2_read_point, n_l2_update) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_l2_update: INVALID A/A CI [1.001, 1.012] excludes 1.00 and the B/A interval does not lie outside it), not reportable until rerun.**
WEAK 1
