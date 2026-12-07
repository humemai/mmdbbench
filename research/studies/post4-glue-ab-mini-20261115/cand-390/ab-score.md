# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 195 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:4f5e5fb860b5

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | guard | GUARD | 12.057 | 11.379 | 12.044 | 0.944 [0.942, 0.945] | 12 | 0.999 [0.998, 1.001] | FASTER | guard: no claim |
| n_e2_float_arrays | guard | GUARD | 1.849 | 1.838 | 1.846 | 0.997 [0.987, 1.005] | 12 | 1.004 [0.997, 1.010] | SAME |  |
| n_e2_hybrid_op | guard | GUARD | 1076.9 | 1078.5 | 1078.4 | 1.002 [0.997, 1.010] | 12 | 1.003 [1.000, 1.008] | SAME |  |
| n_e2_new_edges | control | GUARD | 2.351 | 2.332 | 2.359 | 0.993 [0.989, 0.994] | 12 | 1.003 [0.999, 1.006] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_count | control | control of #390 | 1.815 | 1.862 | 1.828 | 1.026 [1.021, 1.039] | 12 | 1.005 [0.999, 1.012] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_nested | control | control of #390 | 5.762 | 13.292 | 5.857 | 2.304 [2.267, 2.325] | 12 | 1.015 [1.008, 1.027] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 16.613 | 16.381 | 16.514 | 0.987 [0.979, 1.003] | 12 | 0.995 [0.991, 1.000] | SAME |  |
| n_gb_e_100 | control | #390 does not touch new_edges | 2.076 | 2.078 | 2.071 | 1.000 [0.999, 1.006] | 12 | 0.998 [0.993, 1.005] | SAME |  |
| n_gb_v_1 | target | #390 | 96.982 | 149.0 | 96.910 | 1.532 [1.520, 1.559] | 12 | 1.000 [0.975, 1.009] | REGRESSION |  |
| n_gb_v_100 | target | #390 | 6.229 | 5.548 | 6.213 | 0.891 [0.886, 0.894] | 12 | 0.998 [0.993, 1.002] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 5.572 | 4.103 | 5.576 | 0.736 [0.732, 0.737] | 12 | 0.999 [0.994, 1.005] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 6.822 | 5.765 | 6.842 | 0.843 [0.841, 0.850] | 12 | 1.005 [0.989, 1.014] | IMPROVED |  |
| n_gb_vec_100k | target | #390 | 5.457 | 5.217 | 5.459 | 0.956 [0.952, 0.961] | 12 | 1.001 [0.994, 1.005] | IMPROVED |  |
| n_gb_veclist_100k | target | #390 | 54.787 | 6.455 | 54.800 | 0.118 [0.117, 0.118] | 12 | 1.000 [0.999, 1.002] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 187.0 | 185.9 | 185.0 | 0.999 [0.972, 1.009] | 12 | 0.996 [0.983, 1.000] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 94.063 | 80.373 | 95.968 | 0.860 [0.842, 0.876] | 12 | 1.007 [0.986, 1.042] | FASTER | guard: no claim |
| n_l1_crud_read | guard | GUARD | 25.669 | 25.964 | 25.777 | 1.013 [1.008, 1.020] | 12 | 1.006 [0.998, 1.016] | SAME |  |
| n_l1_crud_update | guard | GUARD | 74.206 | 71.909 | 74.288 | 0.970 [0.963, 0.972] | 12 | 0.999 [0.993, 1.029] | UNRESOLVED |  |
| n_l1_li_load | guard | GUARD | 6.099 | 5.949 | 6.099 | 0.975 [0.956, 0.995] | 12 | 1.002 [0.989, 1.026] | UNRESOLVED |  |
| n_l1_new_order | guard | GUARD | 214.2 | 214.8 | 213.8 | 1.006 [0.998, 1.011] | 12 | 0.998 [0.991, 1.007] | SAME |  |
| n_l1_part_load | guard | GUARD | 9.316 | 9.277 | 9.311 | 0.996 [0.995, 0.997] | 12 | 1.000 [0.999, 1.002] | SAME |  |
| n_l1_payment | guard | GUARD | 170.9 | 172.3 | 171.2 | 1.012 [0.997, 1.014] | 12 | 1.000 [0.994, 1.010] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 8.576 | 7.192 | 8.578 | 0.838 [0.835, 0.841] | 12 | 0.999 [0.995, 1.002] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 816.4 | 816.5 | 815.8 | 1.000 [0.997, 1.001] | 12 | 1.001 [0.998, 1.002] | SAME |  |
| n_l2_load_total | guard | GUARD | 5.849 | 5.634 | 5.845 | 0.965 [0.962, 0.967] | 12 | 0.999 [0.999, 1.001] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 2.183 | 2.230 | 2.183 | 1.025 [1.016, 1.031] | 12 | 1.000 [0.997, 1.003] | UNRESOLVED |  |
| n_l2_read_hop1 | guard | GUARD | 48.825 | 38.681 | 48.735 | 0.798 [0.779, 0.803] | 12 | 0.998 [0.985, 1.012] | FASTER | guard: no claim |
| n_l2_read_point | guard | GUARD | 24.017 | 30.530 | 23.950 | 1.268 [1.250, 1.296] | 12 | 1.000 [0.993, 1.004] | REGRESSION |  |
| n_l2_update | guard | GUARD | 87.296 | 87.509 | 86.808 | 1.005 [0.992, 1.008] | 12 | 0.997 [0.992, 1.003] | SAME |  |
| n_l2_write | guard | GUARD | 617.0 | 613.5 | 613.3 | 0.996 [0.994, 0.997] | 12 | 0.994 [0.992, 1.000] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 13.849 | 13.718 | 13.833 | 0.989 [0.983, 0.993] | 12 | 0.999 [0.995, 1.003] | SAME |  |
| n_l3_delete | guard | GUARD | 62.601 | 57.839 | 62.620 | 0.923 [0.917, 0.924] | 12 | 1.001 [0.993, 1.003] | FASTER | guard: no claim |
| n_l3_insert | guard | GUARD | 37.863 | 35.921 | 37.709 | 0.957 [0.939, 0.981] | 12 | 1.001 [0.988, 1.013] | UNRESOLVED |  |
| n_l3_search | guard | GUARD | 906.9 | 910.6 | 906.9 | 1.003 [0.981, 1.015] | 12 | 0.999 [0.975, 1.011] | SAME |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| n_e2_create_vertices | ok 220f963099ad5b55 | ok 220f963099ad5b55 |
| n_e2_float_arrays | ok dbe8a2f707a1aa0b | ok dbe8a2f707a1aa0b |
| n_e2_hybrid_op | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| n_e2_new_edges | ok 2e359df5fb812e81 | ok 2e359df5fb812e81 |
| n_gb_ctl_count | ok 9fa3532444b0df60 | ok 9fa3532444b0df60 |
| n_gb_ctl_nested | ok c9b327d2132aba82 | ok c9b327d2132aba82 |
| n_gb_e_1 | ok 691239853ee5eb22 | ok 691239853ee5eb22 |
| n_gb_e_100 | ok 595edeaf664a1090 | ok 595edeaf664a1090 |
| n_gb_v_1 | ok 9ac0739408b8c35e | ok 9ac0739408b8c35e |
| n_gb_v_100 | ok 8e6bb0cc25c1d1e2 | ok 8e6bb0cc25c1d1e2 |
| n_gb_v_100k | ok 197693201b64f816 | ok 197693201b64f816 |
| n_gb_vec_100 | ok a813ec043a4a3b31 | ok a813ec043a4a3b31 |
| n_gb_vec_100k | ok 5720d42865149b0f | ok 5720d42865149b0f |
| n_gb_veclist_100k | ok e73d2048fe1998e8 | ok e73d2048fe1998e8 |
| n_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| n_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| n_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| n_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| n_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| n_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| n_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| n_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |
| n_l2_create_vertices | ok 8e6bb0cc25c1d1e2 | ok 8e6bb0cc25c1d1e2 |
| n_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| n_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| n_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| n_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| n_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| n_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| n_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |
| n_l3_create_vertices | ok 08bdfe94bfda8486 | ok 08bdfe94bfda8486 |
| n_l3_delete | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| n_l3_insert | ok 0b4be8a9564be144 | ok 0b4be8a9564be144 |
| n_l3_search | ok 7c0a907a6680819f | ok 7c0a907a6680819f |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #390 | n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_vec_100k, n_gb_veclist_100k | n_gb_v_1 (REGRESSION) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (UNRESOLVED), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (FASTER), n_l1_crud_update (UNRESOLVED), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (UNRESOLVED), n_l2_load_total (FASTER), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (REGRESSION), n_l2_read_hop1 (FASTER), n_e2_float_arrays (SAME), n_e2_create_vertices (FASTER), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (UNRESOLVED), n_l3_delete (FASTER) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | 230.2 | 220.7 | 0.958 [0.953, 0.959] | 127.1 | 119.2 | 0.937 [0.924, 0.938] | 3409.5 | 2998.4 |
| n_e2_float_arrays | 147.2 | 142.2 | 0.965 [0.964, 0.966] | 48.9 | 48.9 | 1.000 [1.000, 1.000] | 78.2 | 79.1 |
| n_e2_hybrid_op | 302.4 | 299.5 | 0.990 [0.988, 0.994] | 184.1 | 181.5 | 0.978 [0.960, 0.992] | 19984.4 | 12931.1 |
| n_e2_new_edges | 246.7 | 237.0 | 0.961 [0.959, 0.962] | 143.5 | 138.9 | 0.969 [0.966, 0.971] | 216.3 | 267.3 |
| n_gb_ctl_count | 433.6 | 390.3 | 0.901 [0.895, 0.906] | 329.7 | 292.7 | 0.888 [0.882, 0.894] | 0.0 | 115.4 |
| n_gb_ctl_nested | 429.6 | 430.6 | 1.004 [0.998, 1.011] | 322.5 | 284.7 | 0.884 [0.877, 0.889] | -906.6 | -16767.0 |
| n_gb_e_1 | 440.8 | 397.9 | 0.904 [0.899, 0.908] | 336.9 | 300.3 | 0.892 [0.887, 0.898] | 0.0 | 172.0 |
| n_gb_e_100 | 442.4 | 413.7 | 0.935 [0.929, 1.003] | 338.5 | 316.1 | 0.934 [0.926, 1.023] | 0.0 | 0.2 |
| n_gb_v_1 | 214.3 | 208.5 | 0.973 [0.971, 0.976] | 114.1 | 114.0 | 0.999 [0.999, 0.999] | 32333.8 | 32182.3 |
| n_gb_v_100 | 223.0 | 217.8 | 0.976 [0.975, 0.978] | 121.7 | 121.7 | 1.000 [1.000, 1.000] | 40.1 | 47.1 |
| n_gb_v_100k | 283.2 | 275.0 | 0.971 [0.970, 0.972] | 181.1 | 178.2 | 0.984 [0.984, 0.986] | 479.4 | 448.9 |
| n_gb_vec_100 | 295.3 | 307.1 | 1.041 [1.026, 1.049] | 191.8 | 209.7 | 1.095 [1.075, 1.109] | -66.4 | 13.5 |
| n_gb_vec_100k | 357.0 | 362.9 | 1.019 [1.008, 1.025] | 251.5 | 263.4 | 1.051 [1.037, 1.060] | 541.4 | 552.3 |
| n_gb_veclist_100k | 605.0 | 600.8 | 0.992 [0.991, 0.995] | 501.1 | 503.2 | 1.003 [1.002, 1.005] | 2364.9 | 2276.7 |
| n_l1_crud_delete | 229.4 | 224.7 | 0.979 [0.975, 0.979] | 122.0 | 120.4 | 0.990 [0.979, 0.995] | -2185.2 | -2889.7 |
| n_l1_crud_insert | 230.4 | 225.7 | 0.978 [0.976, 0.981] | 126.9 | 127.3 | 1.000 [0.997, 1.005] | -280.6 | -301.1 |
| n_l1_crud_read | 230.5 | 225.9 | 0.978 [0.977, 0.980] | 127.0 | 127.4 | 1.001 [0.997, 1.005] | 1.0 | 20.5 |
| n_l1_crud_update | 230.0 | 225.3 | 0.978 [0.976, 0.980] | 126.1 | 126.4 | 1.002 [0.997, 1.004] | -437.2 | -499.7 |
| n_l1_li_load | 284.0 | 278.4 | 0.981 [0.974, 0.984] | 180.3 | 180.0 | 0.998 [0.988, 1.003] | 354.9 | 355.1 |
| n_l1_new_order | 272.1 | 266.9 | 0.980 [0.977, 0.982] | 155.5 | 155.4 | 0.997 [0.992, 1.001] | -6174.7 | -6144.0 |
| n_l1_part_load | 231.2 | 226.1 | 0.977 [0.973, 0.979] | 131.1 | 130.8 | 0.998 [0.990, 1.000] | 452.5 | 451.2 |
| n_l1_payment | 258.7 | 253.5 | 0.979 [0.976, 0.981] | 126.9 | 127.2 | 1.001 [0.996, 1.003] | -15081.5 | -14933.0 |
| n_l2_create_vertices | 211.8 | 205.0 | 0.968 [0.967, 0.972] | 110.9 | 109.4 | 0.986 [0.986, 0.986] | 397.3 | 324.8 |
| n_l2_delete | 264.7 | 254.9 | 0.963 [0.960, 0.966] | 137.8 | 125.0 | 0.908 [0.898, 0.915] | 2158.6 | -4921.3 |
| n_l2_load_total | 262.8 | 257.5 | 0.980 [0.977, 0.981] | 156.3 | 152.8 | 0.977 [0.973, 0.977] | 591.8 | 520.3 |
| n_l2_new_edges | 230.1 | 225.6 | 0.980 [0.977, 0.983] | 126.4 | 127.3 | 1.007 [1.003, 1.007] | 214.4 | 243.0 |
| n_l2_read_hop1 | 241.6 | 219.4 | 0.908 [0.906, 0.915] | 128.5 | 112.2 | 0.874 [0.870, 0.882] | 21897.2 | 0.0 |
| n_l2_read_point | 230.3 | 238.9 | 1.038 [1.036, 1.043] | 117.9 | 112.1 | 0.953 [0.950, 0.956] | 0.0 | -38371.3 |
| n_l2_update | 257.9 | 245.9 | 0.952 [0.951, 0.957] | 135.6 | 129.4 | 0.954 [0.953, 0.955] | 3080.2 | 3450.9 |
| n_l2_write | 269.9 | 256.9 | 0.952 [0.949, 0.955] | 132.8 | 126.1 | 0.951 [0.946, 0.958] | -8661.0 | -7485.4 |
| n_l3_create_vertices | 271.1 | 264.0 | 0.974 [0.973, 0.974] | 169.8 | 167.9 | 0.989 [0.989, 0.989] | 5975.3 | 5868.3 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 321.5 | 316.4 | 0.985 [0.983, 0.986] | 204.2 | 208.0 | 1.018 [1.005, 1.019] | 963.6 | 1809.4 |
| n_l3_search | 307.5 | 303.7 | 0.988 [0.986, 0.988] | 195.2 | 195.3 | 1.001 [0.996, 1.001] | -962.6 | -966.7 |

## Summary

IMPROVED 5, FASTER 6, SAME 15, UNRESOLVED 5, REGRESSION 2, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 0, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_gb_v_1, n_l2_read_point) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_e2_new_edges, n_gb_ctl_count, n_gb_ctl_nested (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating figure has a verdict that is not WEAK or INVALID).**
ok
