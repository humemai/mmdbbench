# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 492 (rounds 0..40); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_create_vertices | guard | GUARD | 50.084 | 45.470 | 51.250 | 0.919 [0.872, 0.931] | 40 | 1.024 [0.999, 1.042] | FASTER | guard: no claim |
| j_e2_float_arrays | guard | GUARD | 3.083 | 3.077 | 3.090 | 0.996 [0.994, 1.003] | 40 | 1.002 [0.996, 1.013] | SAME |  |
| j_e2_hybrid_op | guard | GUARD | 2484.8 | 2609.0 | 2515.4 | 1.063 [1.026, 1.087] | 40 | 1.024 [1.003, 1.034] | INVALID | A/A CI [1.003, 1.034] excludes 1.00 and the B/A interval does not lie outside it |
| j_e2_new_edges | control | GUARD | 9.054 | 8.984 | 8.678 | 0.991 [0.923, 1.094] | 40 | 0.961 [0.888, 1.096] | WEAK | CI [0.923, 1.094] wider than 0.10 x median 0.991 |
| j_gb_ctl_count | control | control of #391 | 5.489 | 5.569 | 5.510 | 1.026 [0.990, 1.038] | 40 | 1.017 [0.979, 1.065] | UNRESOLVED |  |
| j_gb_ctl_nested | control | control of #391 | 18.467 | 26.204 | 20.417 | 1.336 [1.248, 1.542] | 40 | 1.042 [0.975, 1.096] | WEAK | CI [1.248, 1.542] wider than 0.10 x median 1.336 |
| j_gb_e_1 | target | #391 | 17.925 | 32.695 | 18.026 | 1.828 [1.729, 1.866] | 40 | 0.936 [0.856, 1.088] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 4.104 | 2.165 | 3.725 | 0.524 [0.507, 0.602] | 40 | 0.929 [0.865, 1.038] | WEAK | CI [0.507, 0.602] wider than 0.10 x median 0.524; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 485.8 | 533.3 | 469.9 | 1.111 [1.091, 1.138] | 40 | 0.977 [0.963, 0.999] | REGRESSION |  |
| j_gb_v_100 | target | #391 | 17.177 | 14.342 | 17.129 | 0.847 [0.814, 0.893] | 40 | 1.003 [0.952, 1.049] | IMPROVED |  |
| j_gb_v_100k | target | #391 | 10.318 | 6.652 | 10.367 | 0.655 [0.585, 0.691] | 40 | 0.977 [0.949, 1.094] | WEAK | CI [0.585, 0.691] wider than 0.10 x median 0.655; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 11.995 | 10.915 | 11.904 | 0.897 [0.848, 0.942] | 40 | 0.951 [0.899, 1.035] | WEAK | CI [0.848, 0.942] wider than 0.10 x median 0.897; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 7.695 | 6.085 | 7.577 | 0.802 [0.758, 0.849] | 40 | 1.007 [0.927, 1.067] | WEAK | CI [0.758, 0.849] wider than 0.10 x median 0.802; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 30.580 | 29.263 | 30.664 | 0.996 [0.903, 1.053] | 40 | 0.993 [0.928, 1.124] | WEAK | CI [0.903, 1.053] wider than 0.10 x median 0.996; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 986.7 | 941.8 | 923.0 | 0.985 [0.925, 1.011] | 40 | 0.974 [0.933, 1.001] | UNRESOLVED |  |
| j_l2_load_total | guard | GUARD | 9.561 | 8.694 | 10.028 | 0.890 [0.841, 0.965] | 40 | 1.062 [0.981, 1.104] | WEAK | CI [0.841, 0.965] wider than 0.10 x median 0.890; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 3.808 | 2.143 | 3.706 | 0.548 [0.513, 0.617] | 40 | 0.983 [0.928, 1.038] | WEAK | CI [0.513, 0.617] wider than 0.10 x median 0.548; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 246.0 | 242.6 | 240.8 | 0.973 [0.857, 1.055] | 40 | 0.976 [0.898, 1.051] | WEAK | CI [0.857, 1.055] wider than 0.10 x median 0.973; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 99.883 | 101.2 | 100.3 | 1.051 [0.945, 1.146] | 40 | 1.016 [0.950, 1.060] | WEAK | CI [0.945, 1.146] wider than 0.10 x median 1.051; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 227.1 | 237.9 | 228.3 | 1.013 [0.951, 1.151] | 40 | 0.936 [0.876, 1.064] | WEAK | CI [0.951, 1.151] wider than 0.10 x median 1.013; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 1004.8 | 1019.6 | 1008.6 | 1.029 [0.986, 1.068] | 40 | 1.026 [1.004, 1.052] | INVALID | A/A CI [1.004, 1.052] excludes 1.00 and the B/A interval does not lie outside it |
| j_l3_create_vertices | guard | GUARD | 47.477 | 43.320 | 47.330 | 0.920 [0.897, 0.942] | 40 | 0.994 [0.980, 1.014] | FASTER | guard: no claim |
| j_l3_delete | guard | GUARD | 77.295 | 74.461 | 72.931 | 0.986 [0.879, 1.067] | 40 | 0.952 [0.903, 0.993] | INVALID | A/A CI [0.903, 0.993] excludes 1.00 and the B/A interval does not lie outside it |
| j_l3_insert | guard | GUARD | 55.449 | 54.685 | 57.408 | 0.993 [0.936, 1.055] | 40 | 0.992 [0.948, 1.068] | WEAK | CI [0.936, 1.055] wider than 0.10 x median 0.993; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 1090.6 | 1136.6 | 1115.2 | 1.016 [0.966, 1.065] | 40 | 0.997 [0.939, 1.075] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_e2_create_vertices | ok 220f963099ad5b55 | ok 220f963099ad5b55 |
| j_e2_float_arrays | ok dbe8a2f707a1aa0b | ok dbe8a2f707a1aa0b |
| j_e2_hybrid_op | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| j_e2_new_edges | ok 2e359df5fb812e81 | ok 2e359df5fb812e81 |
| j_gb_ctl_count | ok 9fa3532444b0df60 | ok 9fa3532444b0df60 |
| j_gb_ctl_nested | ok c9b327d2132aba82 | ok c9b327d2132aba82 |
| j_gb_e_1 | ok 691239853ee5eb22 | ok 691239853ee5eb22 |
| j_gb_e_100 | ok 595edeaf664a1090 | ok 595edeaf664a1090 |
| j_gb_v_1 | ok 92718175e3402a88 | ok 92718175e3402a88 |
| j_gb_v_100 | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_gb_v_100k | ok 47c8bfa458075e3f | ok 47c8bfa458075e3f |
| j_gb_vec_100 | ok a813ec043a4a3b31 | ok a813ec043a4a3b31 |
| j_gb_vec_100k | ok 5720d42865149b0f | ok 5720d42865149b0f |
| j_l2_create_vertices | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| j_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| j_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| j_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| j_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |
| j_l3_create_vertices | ok 08bdfe94bfda8486 | ok 08bdfe94bfda8486 |
| j_l3_delete | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| j_l3_insert | ok 0b4be8a9564be144 | ok 0b4be8a9564be144 |
| j_l3_search | ok 7c0a907a6680819f | ok 7c0a907a6680819f |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #391 | j_gb_v_100 | j_gb_v_1 (REGRESSION), j_gb_v_100k (WEAK), j_gb_vec_100 (WEAK), j_gb_vec_100k (WEAK), j_gb_e_1 (WEAK), j_gb_e_100 (WEAK) |
| GUARD | - | j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (INVALID), j_l2_update (WEAK), j_l2_delete (UNRESOLVED), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (SAME), j_e2_create_vertices (FASTER), j_e2_hybrid_op (INVALID), j_l3_create_vertices (FASTER), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (INVALID) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_e2_create_vertices | 284.3 | 263.2 | 0.961 [0.891, 1.015] | 225.7 | 202.3 | 0.961 [0.860, 1.002] | 4744.0 | 3701.7 |
| j_e2_float_arrays | 189.8 | 198.7 | 1.027 [1.001, 1.064] | 131.5 | 140.5 | 1.039 [1.002, 1.093] | 352.9 | 353.3 |
| j_e2_hybrid_op | 444.9 | 428.9 | 0.981 [0.938, 1.033] | 385.2 | 369.2 | 0.977 [0.933, 1.024] | 90927.1 | 20471.8 |
| j_e2_new_edges | 340.7 | 339.2 | 1.016 [0.978, 1.055] | 274.7 | 280.6 | 1.026 [0.969, 1.070] | 628.0 | 791.9 |
| j_gb_ctl_count | 599.8 | 574.0 | 0.970 [0.950, 1.010] | 541.2 | 515.0 | 0.967 [0.944, 1.010] | 5.5 | 4.1 |
| j_gb_ctl_nested | 596.7 | 578.0 | 0.976 [0.963, 1.005] | 538.1 | 517.1 | 0.972 [0.953, 1.005] | 9.6 | 34.1 |
| j_gb_e_1 | 593.4 | 574.0 | 0.982 [0.931, 1.021] | 534.8 | 515.1 | 0.979 [0.923, 1.022] | 20.5 | 36.9 |
| j_gb_e_100 | 590.9 | 550.4 | 0.935 [0.877, 1.000] | 532.3 | 491.4 | 0.928 [0.863, 0.999] | 4.5 | 0.4 |
| j_gb_v_1 | 260.9 | 265.9 | 0.994 [0.966, 1.076] | 196.0 | 206.0 | 1.000 [0.964, 1.078] | 31428.6 | 54048.8 |
| j_gb_v_100 | 257.2 | 252.5 | 0.995 [0.976, 1.007] | 198.6 | 193.6 | 0.991 [0.966, 1.007] | 1773.2 | 2367.3 |
| j_gb_v_100k | 519.5 | 434.0 | 0.835 [0.817, 0.858] | 458.5 | 374.3 | 0.827 [0.809, 0.858] | 2538.8 | 1757.7 |
| j_gb_vec_100 | 414.7 | 416.8 | 0.958 [0.794, 1.030] | 356.1 | 357.8 | 0.950 [0.766, 1.034] | 111.4 | 847.7 |
| j_gb_vec_100k | 559.1 | 532.1 | 0.956 [0.897, 0.992] | 476.3 | 471.9 | 0.980 [0.937, 1.015] | 1224.2 | 1471.6 |
| j_l2_create_vertices | 276.4 | 265.9 | 0.951 [0.921, 0.990] | 218.3 | 207.8 | 0.956 [0.900, 0.988] | 4520.8 | 3553.5 |
| j_l2_delete | 749.2 | 726.7 | 0.950 [0.892, 1.028] | 662.4 | 596.6 | 0.922 [0.856, 1.016] | 228149.2 | 98965.5 |
| j_l2_load_total | 476.8 | 432.7 | 0.982 [0.918, 1.001] | 379.0 | 364.7 | 0.987 [0.847, 1.008] | 554.1 | 235.7 |
| j_l2_new_edges | 345.7 | 333.8 | 0.921 [0.868, 1.002] | 287.7 | 273.9 | 0.891 [0.840, 0.989] | 989.6 | 449.9 |
| j_l2_read_hop1 | 618.8 | 514.0 | 0.924 [0.867, 0.984] | 422.8 | 386.3 | 0.907 [0.757, 0.986] | 1962.0 | 1044.5 |
| j_l2_read_point | 726.1 | 655.2 | 0.927 [0.866, 1.014] | 668.2 | 590.7 | 0.913 [0.856, 1.015] | 397.3 | 376.8 |
| j_l2_update | 450.2 | 448.0 | 1.012 [0.987, 1.039] | 382.5 | 388.4 | 1.015 [0.984, 1.056] | 722.9 | 978.9 |
| j_l2_write | 587.5 | 525.6 | 0.895 [0.861, 1.062] | 373.4 | 386.6 | 0.999 [0.968, 1.041] | 1656.8 | 11786.2 |
| j_l3_create_vertices | 291.7 | 285.1 | 1.002 [0.951, 1.018] | 229.2 | 211.8 | 1.002 [0.939, 1.024] | 4870.7 | 3968.0 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 437.8 | 438.1 | 1.003 [0.939, 1.032] | 378.2 | 378.6 | 1.004 [0.930, 1.038] | 7249.4 | 4795.4 |
| j_l3_search | 397.2 | 394.8 | 1.006 [0.972, 1.030] | 335.9 | 335.2 | 1.011 [0.969, 1.037] | 13381.6 | 13312.0 |

## Summary

IMPROVED 1, FASTER 2, SAME 1, UNRESOLVED 2, REGRESSION 1, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 15, INVALID 3, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_l2_create_vertices, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_delete, j_l3_insert, j_l3_search) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (16 item(s); first: j_e2_hybrid_op: INVALID A/A CI [1.003, 1.034] excludes 1.00 and the B/A interval does not lie outside it; j_gb_e_1: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_e_100: WEAK CI [0.507, 0.602] wider than 0.10 x median 0.524; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_v_100k: WEAK CI [0.585, 0.691] wider than 0.10 x median 0.655; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_vec_100: WEAK CI [0.848, 0.942] wider than 0.10 x median 0.897; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 16
