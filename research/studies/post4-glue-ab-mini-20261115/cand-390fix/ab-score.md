# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 315 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:ae0623bef629

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | guard | GUARD | 12.076 | 11.411 | 12.069 | 0.946 [0.943, 0.948] | 15 | 1.000 [0.996, 1.003] | FASTER | guard: no claim |
| n_e2_float_arrays | guard | GUARD | 1.831 | 1.822 | 1.820 | 0.993 [0.981, 1.002] | 15 | 0.994 [0.986, 1.005] | SAME |  |
| n_e2_hybrid_op | guard | GUARD | 1074.2 | 1094.1 | 1074.2 | 1.020 [1.017, 1.021] | 15 | 1.001 [0.999, 1.003] | SAME |  |
| n_e2_new_edges | control | GUARD | 2.343 | 2.334 | 2.346 | 0.996 [0.996, 1.001] | 15 | 1.003 [1.000, 1.005] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.821 | 1.850 | 1.820 | 1.014 [1.012, 1.022] | 17 | 0.999 [0.993, 1.003] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_nested | control | control of #390 | 5.801 | 13.075 | 5.824 | 2.272 [2.216, 2.285] | 17 | 1.005 [0.992, 1.018] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 16.629 | 16.401 | 16.595 | 0.982 [0.980, 0.989] | 17 | 0.995 [0.986, 1.008] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_100 | control | #390 does not touch new_edges | 2.069 | 2.069 | 2.067 | 0.999 [0.992, 1.005] | 17 | 0.998 [0.995, 1.005] | SAME |  |
| n_gb_v_1 | target | #390 | 95.101 | 93.134 | 95.375 | 0.985 [0.966, 0.999] | 17 | 0.999 [0.983, 1.030] | UNRESOLVED |  |
| n_gb_v_100 | target | #390 | 6.216 | 5.587 | 6.208 | 0.898 [0.895, 0.904] | 17 | 0.998 [0.994, 1.003] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 5.572 | 4.123 | 5.570 | 0.740 [0.739, 0.741] | 17 | 0.999 [0.999, 1.001] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 6.840 | 5.847 | 6.843 | 0.855 [0.852, 0.859] | 17 | 0.999 [0.996, 1.008] | IMPROVED |  |
| n_gb_vec_100k | target | #390 | 5.458 | 5.306 | 5.456 | 0.971 [0.970, 0.973] | 17 | 1.000 [0.998, 1.003] | SAME |  |
| n_gb_veclist_100k | target | #390 | 54.777 | 6.518 | 54.820 | 0.119 [0.119, 0.119] | 17 | 1.000 [0.998, 1.001] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 183.3 | 196.0 | 186.9 | 1.065 [1.054, 1.075] | 19 | 1.005 [1.000, 1.024] | REGRESSION |  |
| n_l1_crud_insert | guard | GUARD | 92.511 | 82.453 | 92.491 | 0.903 [0.869, 0.946] | 19 | 1.020 [0.977, 1.040] | FASTER | guard: no claim |
| n_l1_crud_read | guard | GUARD | 25.924 | 25.697 | 25.818 | 0.997 [0.986, 1.003] | 19 | 0.993 [0.985, 1.000] | SAME |  |
| n_l1_crud_update | guard | GUARD | 73.791 | 94.926 | 73.839 | 1.284 [1.260, 1.327] | 19 | 0.998 [0.994, 1.007] | REGRESSION |  |
| n_l1_li_load | guard | GUARD | 6.056 | 6.174 | 6.120 | 1.019 [1.007, 1.035] | 19 | 1.008 [1.002, 1.015] | INVALID | A/A CI [1.002, 1.015] excludes 1.00 and the B/A interval does not lie outside it |
| n_l1_new_order | guard | GUARD | 213.7 | 226.3 | 214.4 | 1.057 [1.041, 1.064] | 19 | 1.000 [0.998, 1.004] | REGRESSION |  |
| n_l1_part_load | guard | GUARD | 9.314 | 9.246 | 9.307 | 0.993 [0.991, 0.994] | 19 | 0.999 [0.999, 1.001] | SAME |  |
| n_l1_payment | guard | GUARD | 170.6 | 185.8 | 170.9 | 1.091 [1.079, 1.092] | 19 | 1.001 [0.994, 1.005] | REGRESSION |  |
| n_l2_create_vertices | guard | GUARD | 8.573 | 7.190 | 8.581 | 0.838 [0.836, 0.840] | 18 | 1.001 [0.997, 1.003] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 813.3 | 871.4 | 813.4 | 1.069 [1.061, 1.074] | 18 | 1.002 [0.997, 1.004] | REGRESSION |  |
| n_l2_load_total | guard | GUARD | 5.845 | 5.612 | 5.840 | 0.960 [0.959, 0.964] | 18 | 1.000 [0.997, 1.003] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 2.186 | 2.222 | 2.184 | 1.017 [1.013, 1.021] | 18 | 1.000 [0.997, 1.001] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 49.523 | 38.693 | 48.736 | 0.783 [0.772, 0.794] | 18 | 0.982 [0.975, 0.995] | FASTER | guard: no claim |
| n_l2_read_point | guard | GUARD | 24.094 | 30.502 | 24.142 | 1.261 [1.230, 1.289] | 18 | 1.008 [0.991, 1.017] | REGRESSION |  |
| n_l2_update | guard | GUARD | 87.087 | 88.878 | 86.827 | 1.022 [1.017, 1.039] | 18 | 1.000 [0.998, 1.006] | UNRESOLVED |  |
| n_l2_write | guard | GUARD | 613.9 | 624.2 | 612.6 | 1.018 [1.013, 1.020] | 18 | 0.997 [0.994, 1.000] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 13.711 | 13.784 | 13.724 | 1.005 [1.003, 1.007] | 20 | 1.000 [0.996, 1.004] | SAME |  |
| n_l3_delete | guard | GUARD | 62.529 | 62.970 | 62.588 | 1.007 [1.006, 1.008] | 20 | 1.001 [0.999, 1.002] | SAME |  |
| n_l3_insert | guard | GUARD | 37.698 | 37.776 | 37.580 | 1.001 [0.994, 1.007] | 20 | 1.000 [0.993, 1.001] | SAME |  |
| n_l3_search | guard | GUARD | 903.9 | 906.7 | 905.4 | 1.005 [1.003, 1.012] | 20 | 1.003 [1.000, 1.011] | SAME |  |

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
| #390 | n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_veclist_100k | n_gb_v_1 (UNRESOLVED), n_gb_vec_100k (SAME) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (INVALID), n_l1_new_order (REGRESSION), n_l1_payment (REGRESSION), n_l1_crud_insert (FASTER), n_l1_crud_update (REGRESSION), n_l1_crud_delete (REGRESSION), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (SAME), n_l2_load_total (FASTER), n_l2_write (SAME), n_l2_update (UNRESOLVED), n_l2_delete (REGRESSION), n_l2_read_point (REGRESSION), n_l2_read_hop1 (FASTER), n_e2_float_arrays (SAME), n_e2_create_vertices (FASTER), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | 231.8 | 221.8 | 0.957 [0.956, 0.961] | 129.3 | 119.1 | 0.921 [0.921, 0.921] | 3525.2 | 2990.7 |
| n_e2_float_arrays | 147.7 | 143.4 | 0.971 [0.970, 0.973] | 49.3 | 49.3 | 1.000 [1.000, 1.000] | 78.2 | 79.1 |
| n_e2_hybrid_op | 301.6 | 301.4 | 0.999 [0.996, 1.004] | 184.9 | 182.9 | 0.990 [0.979, 0.995] | 20721.7 | 15028.2 |
| n_e2_new_edges | 246.1 | 238.1 | 0.968 [0.966, 0.970] | 144.2 | 138.8 | 0.963 [0.963, 0.964] | 197.0 | 257.9 |
| n_gb_ctl_count | 430.7 | 392.5 | 0.915 [0.907, 0.919] | 328.6 | 292.8 | 0.895 [0.886, 0.900] | 0.0 | 107.9 |
| n_gb_ctl_nested | 425.9 | 432.3 | 1.020 [1.009, 1.024] | 321.4 | 284.9 | 0.891 [0.882, 0.896] | -906.6 | -16572.4 |
| n_gb_e_1 | 437.2 | 400.2 | 0.919 [0.910, 0.924] | 335.0 | 300.9 | 0.902 [0.891, 0.906] | 0.0 | 172.0 |
| n_gb_e_100 | 441.4 | 413.8 | 0.946 [0.935, 0.948] | 339.2 | 314.0 | 0.937 [0.924, 0.940] | 0.0 | 0.4 |
| n_gb_v_1 | 213.7 | 210.7 | 0.985 [0.979, 0.986] | 114.1 | 114.1 | 1.000 [1.000, 1.000] | 32333.8 | 32337.9 |
| n_gb_v_100 | 221.9 | 219.4 | 0.988 [0.983, 0.989] | 121.7 | 121.7 | 1.000 [1.000, 1.000] | 40.1 | 40.1 |
| n_gb_v_100k | 282.2 | 276.5 | 0.980 [0.976, 0.980] | 181.1 | 178.2 | 0.984 [0.984, 0.984] | 480.1 | 449.5 |
| n_gb_vec_100 | 293.8 | 305.4 | 1.040 [1.037, 1.047] | 191.9 | 207.5 | 1.078 [1.074, 1.091] | -41.0 | 13.5 |
| n_gb_vec_100k | 354.1 | 363.9 | 1.028 [1.021, 1.031] | 250.8 | 262.8 | 1.048 [1.039, 1.050] | 538.7 | 570.3 |
| n_gb_veclist_100k | 603.1 | 602.2 | 0.998 [0.996, 1.000] | 501.1 | 502.7 | 1.002 [1.002, 1.003] | 2368.9 | 2277.8 |
| n_l1_crud_delete | 228.1 | 225.2 | 0.988 [0.986, 0.990] | 121.9 | 121.4 | 0.995 [0.988, 1.011] | -2661.4 | -2375.7 |
| n_l1_crud_insert | 229.1 | 226.2 | 0.988 [0.986, 0.990] | 127.5 | 126.9 | 0.996 [0.993, 0.999] | -215.0 | -205.8 |
| n_l1_crud_read | 229.1 | 226.2 | 0.988 [0.986, 0.990] | 127.5 | 127.1 | 0.995 [0.993, 1.003] | -1.0 | 22.5 |
| n_l1_crud_update | 228.6 | 225.6 | 0.988 [0.986, 0.989] | 126.6 | 126.0 | 0.996 [0.992, 1.002] | -505.9 | -563.2 |
| n_l1_li_load | 282.8 | 279.4 | 0.988 [0.987, 0.991] | 180.7 | 179.9 | 0.995 [0.994, 1.002] | 357.0 | 356.7 |
| n_l1_new_order | 270.7 | 267.4 | 0.988 [0.986, 0.991] | 155.9 | 154.8 | 0.993 [0.992, 1.000] | -6219.8 | -6192.1 |
| n_l1_part_load | 230.3 | 227.4 | 0.987 [0.986, 0.988] | 130.8 | 130.8 | 1.000 [1.000, 1.000] | 451.2 | 451.3 |
| n_l1_payment | 257.4 | 253.8 | 0.987 [0.986, 0.992] | 127.4 | 126.7 | 0.994 [0.993, 1.000] | -14944.3 | -14884.9 |
| n_l2_create_vertices | 211.2 | 206.2 | 0.976 [0.975, 0.977] | 110.9 | 109.3 | 0.986 [0.985, 0.986] | 398.1 | 324.4 |
| n_l2_delete | 261.5 | 256.1 | 0.979 [0.977, 0.982] | 138.1 | 124.1 | 0.897 [0.891, 0.904] | 1919.0 | -5003.3 |
| n_l2_load_total | 261.4 | 258.4 | 0.989 [0.986, 0.990] | 156.3 | 152.7 | 0.977 [0.973, 0.977] | 582.8 | 520.5 |
| n_l2_new_edges | 229.0 | 227.0 | 0.991 [0.989, 0.992] | 126.5 | 127.2 | 1.006 [1.002, 1.006] | 212.4 | 241.7 |
| n_l2_read_hop1 | 237.6 | 220.3 | 0.928 [0.925, 0.930] | 129.0 | 111.8 | 0.867 [0.861, 0.871] | 22622.2 | 0.0 |
| n_l2_read_point | 226.4 | 240.2 | 1.061 [1.058, 1.065] | 118.1 | 111.8 | 0.946 [0.942, 0.953] | 0.0 | -37949.4 |
| n_l2_update | 254.3 | 247.1 | 0.971 [0.970, 0.973] | 136.3 | 129.0 | 0.946 [0.945, 0.948] | 2996.2 | 3186.7 |
| n_l2_write | 267.1 | 257.8 | 0.965 [0.964, 0.966] | 133.5 | 125.9 | 0.944 [0.940, 0.946] | -8464.4 | -7335.9 |
| n_l3_create_vertices | 264.5 | 265.2 | 1.002 [1.002, 1.006] | 163.7 | 167.9 | 1.026 [1.026, 1.026] | 5654.9 | 5868.4 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 313.4 | 318.4 | 1.016 [1.015, 1.017] | 198.1 | 203.5 | 1.027 [1.025, 1.027] | 963.1 | 721.4 |
| n_l3_search | 299.5 | 304.6 | 1.017 [1.015, 1.017] | 189.1 | 195.1 | 1.029 [1.028, 1.031] | -917.5 | -966.7 |

## Summary

IMPROVED 4, FASTER 5, SAME 15, UNRESOLVED 2, REGRESSION 6, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 0, INVALID 1, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_l1_crud_delete, n_l1_crud_update, n_l1_li_load, n_l1_new_order, n_l1_payment, n_l2_delete, n_l2_read_point) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_gb_ctl_count, n_gb_ctl_nested, n_gb_e_1 (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_l1_li_load: INVALID A/A CI [1.002, 1.015] excludes 1.00 and the B/A interval does not lie outside it), not reportable until rerun.**
WEAK 1
