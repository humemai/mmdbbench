# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 255 (rounds 0..16); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:4f5e5fb860b5

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | guard | GUARD | 9.274 | 8.760 | 9.254 | 0.940 [0.934, 0.952] | 14 | 0.996 [0.988, 1.007] | FASTER | guard: no claim |
| n_e2_float_arrays | guard | GUARD | 1.365 | 1.360 | 1.368 | 1.004 [0.963, 1.028] | 14 | 1.008 [0.993, 1.040] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 781.5 | 780.7 | 782.5 | 0.999 [0.995, 1.002] | 14 | 1.001 [0.997, 1.004] | SAME |  |
| n_e2_new_edges | control | GUARD | 1.629 | 1.631 | 1.631 | 1.000 [0.989, 1.010] | 14 | 0.997 [0.993, 1.005] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.102 | 1.221 | 1.098 | 1.110 [1.095, 1.129] | 14 | 0.999 [0.988, 1.018] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_nested | control | control of #390 | 4.074 | 9.447 | 4.115 | 2.290 [2.204, 2.426] | 14 | 1.037 [0.983, 1.141] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 13.008 | 13.515 | 13.292 | 1.047 [1.001, 1.103] | 14 | 1.013 [0.945, 1.093] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_100 | control | #390 does not touch new_edges | 1.451 | 1.495 | 1.461 | 1.017 [0.973, 1.050] | 14 | 0.984 [0.920, 1.067] | UNRESOLVED |  |
| n_gb_v_1 | target | #390 | 68.751 | 111.7 | 68.866 | 1.626 [1.601, 1.647] | 14 | 1.004 [0.993, 1.023] | REGRESSION |  |
| n_gb_v_100 | target | #390 | 4.353 | 3.969 | 4.351 | 0.910 [0.857, 0.941] | 14 | 0.999 [0.945, 1.012] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 3.847 | 2.964 | 3.850 | 0.768 [0.767, 0.772] | 14 | 1.000 [0.998, 1.001] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 4.753 | 4.134 | 4.789 | 0.874 [0.866, 0.953] | 14 | 1.009 [0.999, 1.093] | IMPROVED |  |
| n_gb_vec_100k | target | #390 | 3.837 | 3.803 | 3.840 | 1.001 [0.989, 1.011] | 14 | 1.002 [0.999, 1.023] | SAME |  |
| n_gb_veclist_100k | target | #390 | 35.504 | 4.805 | 35.530 | 0.135 [0.134, 0.136] | 14 | 1.000 [0.997, 1.002] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 138.5 | 139.2 | 138.5 | 1.004 [1.001, 1.008] | 15 | 0.999 [0.995, 1.002] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.757 | 67.313 | 66.419 | 1.006 [1.003, 1.012] | 15 | 0.999 [0.993, 1.003] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.843 | 22.645 | 21.933 | 1.034 [1.027, 1.040] | 15 | 1.002 [0.994, 1.012] | UNRESOLVED |  |
| n_l1_crud_update | guard | GUARD | 63.783 | 64.052 | 63.712 | 1.005 [0.998, 1.010] | 15 | 1.000 [0.994, 1.003] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.124 | 4.155 | 4.118 | 1.008 [1.004, 1.013] | 15 | 1.000 [0.997, 1.003] | SAME |  |
| n_l1_new_order | guard | GUARD | 166.8 | 167.5 | 166.8 | 1.005 [1.000, 1.009] | 15 | 0.998 [0.994, 1.003] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.255 | 7.306 | 7.282 | 0.998 [0.993, 1.019] | 15 | 1.004 [0.995, 1.011] | SAME |  |
| n_l1_payment | guard | GUARD | 136.2 | 137.8 | 135.6 | 1.012 [1.008, 1.018] | 15 | 1.000 [0.995, 1.003] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 6.119 | 5.160 | 6.126 | 0.843 [0.840, 0.849] | 16 | 0.998 [0.994, 1.003] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 590.2 | 586.7 | 589.9 | 0.998 [0.995, 1.001] | 16 | 1.003 [0.997, 1.010] | SAME |  |
| n_l2_load_total | guard | GUARD | 3.984 | 3.844 | 3.997 | 0.966 [0.960, 0.967] | 16 | 0.999 [0.996, 1.002] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 1.415 | 1.445 | 1.419 | 1.015 [1.011, 1.026] | 16 | 1.001 [0.995, 1.007] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 41.176 | 33.517 | 41.617 | 0.812 [0.800, 0.819] | 16 | 1.013 [0.991, 1.025] | FASTER | guard: no claim |
| n_l2_read_point | guard | GUARD | 19.985 | 25.299 | 20.081 | 1.264 [1.242, 1.318] | 16 | 1.009 [0.995, 1.017] | REGRESSION |  |
| n_l2_update | guard | GUARD | 73.793 | 75.076 | 74.089 | 1.013 [0.999, 1.025] | 16 | 0.999 [0.990, 1.009] | SAME |  |
| n_l2_write | guard | GUARD | 444.6 | 442.0 | 444.2 | 0.993 [0.988, 0.997] | 16 | 0.998 [0.995, 1.002] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 10.788 | 10.780 | 10.791 | 0.997 [0.992, 1.009] | 11 | 1.003 [0.996, 1.010] | SAME |  |
| n_l3_delete | guard | GUARD | 39.572 | 39.696 | 39.657 | 1.002 [0.998, 1.010] | 11 | 1.002 [0.997, 1.003] | SAME |  |
| n_l3_insert | guard | GUARD | 31.014 | 28.798 | 31.348 | 0.920 [0.912, 0.963] | 11 | 1.009 [1.000, 1.019] | FASTER | guard: no claim |
| n_l3_search | guard | GUARD | 778.2 | 783.5 | 775.6 | 1.004 [0.999, 1.012] | 11 | 0.997 [0.990, 1.005] | SAME |  |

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
| #390 | n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_veclist_100k | n_gb_v_1 (REGRESSION), n_gb_vec_100k (SAME) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (UNRESOLVED), n_l2_create_vertices (FASTER), n_l2_new_edges (SAME), n_l2_load_total (FASTER), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (REGRESSION), n_l2_read_hop1 (FASTER), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (FASTER), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (FASTER), n_l3_delete (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | 200.9 | 194.7 | 0.969 [0.968, 0.974] | 129.1 | 119.3 | 0.924 [0.922, 0.931] | 3506.2 | 2990.7 |
| n_e2_float_arrays | 116.2 | 115.8 | 0.997 [0.997, 0.997] | 49.6 | 49.6 | 1.000 [1.000, 1.000] | 74.1 | 75.0 |
| n_e2_hybrid_op | 283.5 | 273.6 | 0.967 [0.965, 0.971] | 192.5 | 176.7 | 0.919 [0.914, 0.923] | 17432.6 | -3960.8 |
| n_e2_new_edges | 217.3 | 212.2 | 0.976 [0.975, 0.977] | 144.3 | 139.0 | 0.963 [0.961, 0.964] | 201.2 | 266.8 |
| n_gb_ctl_count | 403.6 | 369.3 | 0.914 [0.907, 0.923] | 330.9 | 297.2 | 0.896 [0.888, 0.909] | 0.0 | 119.5 |
| n_gb_ctl_nested | 399.8 | 409.9 | 1.026 [1.020, 1.032] | 323.7 | 289.1 | 0.892 [0.883, 0.904] | -907.9 | -16756.7 |
| n_gb_e_1 | 410.3 | 377.2 | 0.919 [0.911, 0.929] | 337.3 | 304.8 | 0.902 [0.894, 0.914] | 0.0 | 172.0 |
| n_gb_e_100 | 390.6 | 391.3 | 1.010 [0.937, 1.036] | 317.3 | 318.2 | 1.013 [0.924, 1.046] | 0.0 | 0.4 |
| n_gb_v_1 | 182.6 | 182.2 | 0.998 [0.997, 0.998] | 114.5 | 114.4 | 0.999 [0.999, 1.000] | 32327.7 | 32176.1 |
| n_gb_v_100 | 191.9 | 191.5 | 0.998 [0.998, 0.998] | 122.0 | 122.0 | 1.000 [1.000, 1.000] | 38.9 | 46.7 |
| n_gb_v_100k | 251.6 | 248.7 | 0.990 [0.989, 0.992] | 181.3 | 178.1 | 0.985 [0.983, 0.987] | 478.1 | 452.7 |
| n_gb_vec_100 | 263.9 | 276.8 | 1.052 [1.044, 1.058] | 192.0 | 206.3 | 1.078 [1.068, 1.088] | -45.5 | 13.5 |
| n_gb_vec_100k | 326.5 | 333.1 | 1.022 [1.016, 1.026] | 252.4 | 259.7 | 1.031 [1.025, 1.036] | 546.4 | 550.3 |
| n_gb_veclist_100k | 575.0 | 575.0 | 1.000 [0.999, 1.001] | 502.4 | 502.9 | 1.001 [1.000, 1.002] | 2368.4 | 2251.1 |
| n_l1_crud_delete | 202.1 | 203.0 | 1.002 [1.000, 1.006] | 123.0 | 123.6 | 1.005 [0.999, 1.009] | -2385.9 | -2443.3 |
| n_l1_crud_insert | 202.9 | 203.9 | 1.005 [1.003, 1.006] | 128.5 | 129.2 | 1.006 [1.001, 1.009] | -203.8 | -219.1 |
| n_l1_crud_read | 203.0 | 203.9 | 1.003 [1.002, 1.006] | 128.5 | 129.5 | 1.004 [1.001, 1.012] | -21.5 | 19.5 |
| n_l1_crud_update | 202.4 | 203.5 | 1.004 [1.002, 1.007] | 127.5 | 128.5 | 1.006 [1.000, 1.012] | -526.3 | -584.7 |
| n_l1_li_load | 253.5 | 253.9 | 1.003 [0.998, 1.005] | 180.2 | 180.8 | 1.006 [0.998, 1.008] | 353.5 | 353.5 |
| n_l1_new_order | 244.3 | 244.5 | 1.004 [0.999, 1.005] | 156.9 | 157.0 | 1.005 [1.000, 1.006] | -6282.2 | -6230.0 |
| n_l1_part_load | 200.2 | 200.1 | 0.999 [0.997, 1.000] | 131.0 | 131.0 | 1.000 [0.999, 1.000] | 450.3 | 450.2 |
| n_l1_payment | 230.9 | 231.2 | 1.003 [1.000, 1.005] | 128.4 | 129.1 | 1.005 [1.000, 1.010] | -15017.0 | -14818.3 |
| n_l2_create_vertices | 181.2 | 179.1 | 0.988 [0.988, 0.989] | 111.4 | 109.5 | 0.983 [0.983, 0.984] | 400.4 | 325.6 |
| n_l2_delete | 234.6 | 229.1 | 0.976 [0.974, 0.980] | 138.3 | 123.9 | 0.895 [0.890, 0.902] | 1671.2 | -6012.9 |
| n_l2_load_total | 232.9 | 232.5 | 0.998 [0.998, 0.998] | 156.7 | 153.0 | 0.976 [0.976, 0.976] | 583.0 | 520.9 |
| n_l2_new_edges | 200.1 | 200.2 | 1.000 [1.000, 1.000] | 126.9 | 127.5 | 1.005 [1.005, 1.005] | 214.5 | 241.3 |
| n_l2_read_hop1 | 209.4 | 193.0 | 0.921 [0.917, 0.924] | 128.7 | 111.9 | 0.869 [0.865, 0.873] | 21475.3 | 0.0 |
| n_l2_read_point | 198.4 | 212.8 | 1.072 [1.070, 1.074] | 118.0 | 111.9 | 0.949 [0.946, 0.950] | 0.0 | -38469.6 |
| n_l2_update | 226.9 | 219.8 | 0.969 [0.968, 0.970] | 136.7 | 129.4 | 0.948 [0.945, 0.948] | 2879.5 | 3047.4 |
| n_l2_write | 239.6 | 231.0 | 0.964 [0.963, 0.965] | 133.9 | 126.3 | 0.944 [0.941, 0.950] | -8503.3 | -7245.8 |
| n_l3_create_vertices | 240.7 | 238.2 | 0.990 [0.990, 0.990] | 170.6 | 168.4 | 0.987 [0.987, 0.987] | 6006.6 | 5883.9 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 292.0 | 290.3 | 0.994 [0.994, 0.997] | 204.4 | 207.4 | 1.015 [0.991, 1.015] | 970.8 | 1877.5 |
| n_l3_search | 277.3 | 277.1 | 0.999 [0.999, 0.999] | 195.3 | 194.7 | 0.998 [0.997, 0.998] | -909.3 | -966.7 |

## Summary

IMPROVED 4, FASTER 5, SAME 17, UNRESOLVED 4, REGRESSION 2, SLOWER 2, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 0, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_gb_v_1, n_l2_read_point) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_gb_ctl_count, n_gb_ctl_nested, n_gb_e_1 (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating figure has a verdict that is not WEAK or INVALID).**
ok
