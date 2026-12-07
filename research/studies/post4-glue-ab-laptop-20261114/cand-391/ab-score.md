# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 252 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_create_vertices | guard | GUARD | 38.863 | 34.593 | 38.307 | 0.891 [0.852, 0.913] | 17 | 0.978 [0.949, 1.048] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_float_arrays | guard | GUARD | 2.410 | 2.388 | 2.393 | 0.992 [0.974, 1.004] | 17 | 0.984 [0.962, 1.001] | SAME |  |
| j_e2_hybrid_op | guard | GUARD | 1829.2 | 1795.7 | 1841.7 | 0.956 [0.929, 1.089] | 17 | 1.022 [0.956, 1.071] | WEAK | CI [0.929, 1.089] wider than 0.10 x median 0.956; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_new_edges | control | GUARD | 6.318 | 6.764 | 6.339 | 1.049 [0.930, 1.200] | 17 | 0.994 [0.980, 1.101] | WEAK | CI [0.930, 1.200] wider than 0.10 x median 1.049 |
| j_gb_ctl_count | control | control of #391 | 3.858 | 3.994 | 3.865 | 1.056 [0.941, 1.092] | 15 | 0.977 [0.728, 1.141] | WEAK | CI [0.941, 1.092] wider than 0.10 x median 1.056 |
| j_gb_ctl_nested | control | control of #391 | 14.123 | 18.600 | 13.744 | 1.396 [1.184, 1.548] | 15 | 1.028 [0.862, 1.052] | WEAK | CI [1.184, 1.548] wider than 0.10 x median 1.396 |
| j_gb_e_1 | target | #391 | 14.987 | 26.526 | 13.494 | 1.828 [1.506, 1.939] | 15 | 0.852 [0.708, 0.996] | WEAK | CI [1.506, 1.939] wider than 0.10 x median 1.828; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 2.820 | 1.428 | 2.513 | 0.531 [0.426, 0.719] | 15 | 0.957 [0.733, 1.117] | WEAK | CI [0.426, 0.719] wider than 0.10 x median 0.531; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 329.4 | 351.5 | 335.2 | 1.093 [1.003, 1.169] | 15 | 1.014 [0.962, 1.029] | WEAK | CI [1.003, 1.169] wider than 0.10 x median 1.093 |
| j_gb_v_100 | target | #391 | 11.939 | 10.493 | 11.502 | 0.886 [0.825, 0.916] | 15 | 0.951 [0.884, 1.015] | WEAK | CI [0.825, 0.916] wider than 0.10 x median 0.886; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100k | target | #391 | 7.978 | 5.225 | 7.428 | 0.691 [0.647, 0.734] | 15 | 0.922 [0.866, 1.028] | WEAK | CI [0.647, 0.734] wider than 0.10 x median 0.691; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 8.390 | 7.556 | 8.360 | 0.922 [0.835, 1.003] | 15 | 1.006 [0.888, 1.245] | WEAK | CI [0.835, 1.003] wider than 0.10 x median 0.922; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 5.160 | 4.330 | 5.307 | 0.874 [0.768, 0.929] | 15 | 0.946 [0.853, 1.170] | WEAK | CI [0.768, 0.929] wider than 0.10 x median 0.874; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 22.102 | 22.473 | 22.586 | 1.011 [0.991, 1.123] | 15 | 1.006 [0.928, 1.119] | WEAK | CI [0.991, 1.123] wider than 0.10 x median 1.011; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 633.7 | 615.0 | 619.2 | 0.954 [0.892, 1.154] | 15 | 0.941 [0.901, 1.082] | WEAK | CI [0.892, 1.154] wider than 0.10 x median 0.954; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 6.918 | 5.860 | 7.036 | 0.899 [0.780, 0.914] | 15 | 1.006 [0.974, 1.080] | WEAK | CI [0.780, 0.914] wider than 0.10 x median 0.899; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 2.528 | 1.482 | 2.596 | 0.597 [0.561, 0.665] | 15 | 1.111 [0.973, 1.160] | WEAK | CI [0.561, 0.665] wider than 0.10 x median 0.597; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 135.1 | 148.5 | 153.4 | 1.056 [0.867, 1.607] | 15 | 0.940 [0.810, 1.485] | WEAK | CI [0.867, 1.607] wider than 0.10 x median 1.056; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 56.375 | 59.489 | 60.502 | 1.039 [0.745, 1.381] | 15 | 1.168 [0.941, 1.343] | WEAK | CI [0.745, 1.381] wider than 0.10 x median 1.039; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 159.8 | 161.1 | 160.1 | 0.890 [0.777, 1.161] | 15 | 0.974 [0.840, 1.353] | WEAK | CI [0.777, 1.161] wider than 0.10 x median 0.890; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 706.7 | 684.0 | 653.9 | 0.976 [0.968, 1.016] | 15 | 0.961 [0.909, 1.023] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 35.581 | 33.611 | 35.946 | 0.935 [0.900, 0.975] | 15 | 1.008 [0.987, 1.028] | UNRESOLVED |  |
| j_l3_delete | guard | GUARD | 55.333 | 58.308 | 54.090 | 1.179 [1.047, 1.238] | 15 | 1.024 [0.867, 1.109] | WEAK | CI [1.047, 1.238] wider than 0.10 x median 1.179; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 45.497 | 46.297 | 46.674 | 0.999 [0.962, 1.045] | 15 | 1.006 [0.962, 1.100] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 887.8 | 866.0 | 862.8 | 0.981 [0.879, 1.012] | 15 | 0.943 [0.892, 1.066] | WEAK | CI [0.879, 1.012] wider than 0.10 x median 0.981; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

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
| #391 | - | j_gb_v_1 (WEAK), j_gb_v_100 (WEAK), j_gb_v_100k (WEAK), j_gb_vec_100 (WEAK), j_gb_vec_100k (WEAK), j_gb_e_1 (WEAK), j_gb_e_100 (WEAK) |
| GUARD | - | j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (SAME), j_e2_create_vertices (WEAK), j_e2_hybrid_op (WEAK), j_l3_create_vertices (UNRESOLVED), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_e2_create_vertices | 283.1 | 255.7 | 0.960 [0.890, 1.003] | 236.5 | 206.1 | 0.951 [0.849, 1.000] | 5416.4 | 3739.8 |
| j_e2_float_arrays | 176.9 | 175.9 | 1.000 [0.958, 1.042] | 129.8 | 128.1 | 1.000 [0.942, 1.057] | 360.0 | 359.6 |
| j_e2_hybrid_op | 511.5 | 448.7 | 0.925 [0.722, 1.069] | 410.8 | 389.9 | 0.945 [0.742, 1.067] | 29896.7 | 15953.9 |
| j_e2_new_edges | 333.4 | 346.4 | 1.041 [0.933, 1.095] | 285.0 | 298.0 | 1.047 [0.922, 1.133] | 1011.6 | 1473.4 |
| j_gb_ctl_count | 585.2 | 554.5 | 1.001 [0.934, 1.016] | 536.7 | 507.9 | 1.000 [0.929, 1.018] | 4.1 | 10.2 |
| j_gb_ctl_nested | 578.0 | 554.8 | 0.989 [0.934, 1.015] | 529.5 | 507.8 | 0.987 [0.929, 1.016] | 8.9 | 40.3 |
| j_gb_e_1 | 573.6 | 559.2 | 0.988 [0.887, 1.011] | 514.8 | 508.1 | 0.987 [0.906, 1.011] | 16.4 | 22.5 |
| j_gb_e_100 | 573.1 | 548.5 | 1.008 [0.867, 1.035] | 526.6 | 494.2 | 1.009 [0.855, 1.038] | 4.1 | 0.4 |
| j_gb_v_1 | 243.3 | 242.7 | 1.001 [0.950, 1.186] | 192.7 | 191.1 | 0.987 [0.937, 1.298] | 37742.6 | 32102.4 |
| j_gb_v_100 | 251.6 | 246.5 | 0.990 [0.939, 1.016] | 203.9 | 199.0 | 0.988 [0.924, 1.020] | 2403.9 | 2481.8 |
| j_gb_v_100k | 490.9 | 442.9 | 0.941 [0.808, 1.007] | 443.4 | 394.0 | 0.944 [0.787, 1.007] | 2277.3 | 1714.5 |
| j_gb_vec_100 | 379.9 | 378.1 | 1.026 [0.930, 1.039] | 332.0 | 329.8 | 1.028 [0.920, 1.044] | 6.1 | 7.0 |
| j_gb_vec_100k | 525.8 | 496.0 | 0.991 [0.898, 1.020] | 465.1 | 443.5 | 0.990 [0.889, 1.035] | 1412.1 | 1299.6 |
| j_l2_create_vertices | 269.6 | 259.8 | 0.991 [0.914, 1.016] | 221.9 | 213.3 | 0.992 [0.899, 1.020] | 4107.7 | 3549.6 |
| j_l2_delete | 695.9 | 771.1 | 1.121 [0.890, 1.261] | 634.1 | 724.3 | 1.153 [0.883, 1.289] | 200175.6 | 131088.4 |
| j_l2_load_total | 444.2 | 431.7 | 1.015 [0.934, 1.064] | 392.0 | 376.7 | 1.017 [0.908, 1.098] | 643.3 | 227.7 |
| j_l2_new_edges | 341.1 | 297.7 | 0.935 [0.814, 1.032] | 292.2 | 251.2 | 0.923 [0.786, 1.071] | 579.2 | 437.5 |
| j_l2_read_hop1 | 682.9 | 595.6 | 1.093 [0.799, 1.209] | 635.3 | 547.8 | 1.081 [0.784, 1.225] | 921.6 | 884.7 |
| j_l2_read_point | 682.2 | 705.7 | 1.121 [0.890, 1.232] | 634.6 | 621.3 | 1.129 [0.884, 1.250] | 294.9 | 315.4 |
| j_l2_update | 469.1 | 433.1 | 0.951 [0.805, 1.187] | 396.8 | 380.8 | 0.953 [0.794, 1.206] | 1343.5 | 997.4 |
| j_l2_write | 626.1 | 587.2 | 0.984 [0.727, 1.226] | 382.2 | 385.9 | 0.952 [0.787, 1.211] | 20344.8 | 39745.5 |
| j_l3_create_vertices | 271.9 | 258.2 | 0.993 [0.893, 1.020] | 222.3 | 211.8 | 0.991 [0.874, 1.025] | 4445.1 | 3705.4 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 449.2 | 420.6 | 0.957 [0.911, 1.102] | 398.9 | 371.6 | 0.933 [0.899, 1.013] | 1489.4 | 636.9 |
| j_l3_search | 403.5 | 394.4 | 0.981 [0.907, 1.079] | 353.7 | 345.5 | 0.990 [0.925, 1.091] | 15286.3 | 2760.7 |

## Summary

IMPROVED 0, FASTER 0, SAME 1, UNRESOLVED 1, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 23, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_e2_create_vertices, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_delete, j_l3_insert, j_l3_search) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (20 item(s); first: j_e2_create_vertices: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_e2_hybrid_op: WEAK CI [0.929, 1.089] wider than 0.10 x median 0.956; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_e_1: WEAK CI [1.506, 1.939] wider than 0.10 x median 1.828; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_e_100: WEAK CI [0.426, 0.719] wider than 0.10 x median 0.531; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_gb_v_1: WEAK CI [1.003, 1.169] wider than 0.10 x median 1.093), not reportable until rerun.**
WEAK 20
