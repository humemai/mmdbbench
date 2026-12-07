# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 315 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:ae0623bef629

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | guard | GUARD | 9.383 | 8.813 | 9.318 | 0.939 [0.931, 0.948] | 17 | 0.993 [0.988, 1.011] | FASTER | guard: no claim |
| n_e2_float_arrays | guard | GUARD | 1.326 | 1.333 | 1.339 | 1.007 [0.979, 1.073] | 17 | 1.011 [0.982, 1.062] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 783.6 | 783.9 | 781.6 | 1.003 [0.999, 1.007] | 17 | 0.998 [0.996, 1.002] | SAME |  |
| n_e2_new_edges | control | GUARD | 1.639 | 1.632 | 1.631 | 0.999 [0.994, 1.008] | 17 | 0.999 [0.969, 1.011] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.106 | 1.152 | 1.102 | 1.041 [1.030, 1.058] | 16 | 1.004 [0.982, 1.026] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_nested | control | control of #390 | 4.112 | 9.477 | 4.086 | 2.278 [2.083, 2.323] | 16 | 0.973 [0.927, 1.027] | WEAK | CI [2.083, 2.323] wider than 0.10 x median 2.278 |
| n_gb_e_1 | control | #390 does not touch new_edges | 13.676 | 12.491 | 12.754 | 0.952 [0.837, 1.008] | 16 | 0.945 [0.867, 1.003] | WEAK | CI [0.837, 1.008] wider than 0.10 x median 0.952 |
| n_gb_e_100 | control | #390 does not touch new_edges | 1.489 | 1.485 | 1.414 | 0.988 [0.755, 1.021] | 16 | 0.997 [0.914, 1.065] | WEAK | CI [0.755, 1.021] wider than 0.10 x median 0.988 |
| n_gb_v_1 | target | #390 | 69.084 | 71.971 | 69.958 | 1.024 [0.995, 1.682] | 16 | 1.016 [0.986, 1.663] | WEAK | CI [0.995, 1.682] wider than 0.10 x median 1.024; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100 | target | #390 | 4.336 | 8.038 | 5.206 | 0.950 [0.921, 1.881] | 16 | 1.004 [0.968, 1.487] | WEAK | CI [0.921, 1.881] wider than 0.10 x median 0.950; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100k | target | #390 | 3.875 | 3.067 | 3.878 | 0.786 [0.765, 0.817] | 16 | 1.001 [0.990, 1.018] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 4.763 | 4.150 | 4.809 | 0.928 [0.858, 1.415] | 16 | 1.109 [1.002, 1.731] | WEAK | CI [0.858, 1.415] wider than 0.10 x median 0.928; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100k | target | #390 | 3.850 | 3.828 | 3.843 | 0.993 [0.986, 1.000] | 16 | 0.995 [0.982, 1.004] | SAME |  |
| n_gb_veclist_100k | target | #390 | 35.580 | 4.821 | 35.610 | 0.135 [0.135, 0.136] | 16 | 1.001 [0.999, 1.003] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 139.5 | 139.7 | 139.1 | 1.003 [1.000, 1.004] | 16 | 0.998 [0.994, 1.001] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.709 | 65.999 | 66.600 | 0.992 [0.986, 1.002] | 16 | 0.997 [0.992, 1.007] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.883 | 21.883 | 21.822 | 1.002 [0.996, 1.005] | 16 | 0.995 [0.989, 1.003] | SAME |  |
| n_l1_crud_update | guard | GUARD | 63.705 | 64.502 | 63.656 | 1.014 [1.007, 1.019] | 16 | 0.998 [0.995, 1.006] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.126 | 4.109 | 4.119 | 0.996 [0.993, 0.998] | 16 | 0.998 [0.997, 1.002] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.3 | 168.2 | 167.0 | 1.006 [1.003, 1.011] | 16 | 0.999 [0.997, 1.002] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.501 | 7.458 | 7.424 | 0.998 [0.989, 1.002] | 16 | 1.000 [0.976, 1.003] | SAME |  |
| n_l1_payment | guard | GUARD | 136.8 | 138.3 | 136.6 | 1.010 [1.007, 1.011] | 16 | 1.000 [0.996, 1.003] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 6.098 | 5.141 | 6.097 | 0.843 [0.840, 0.848] | 16 | 1.001 [0.999, 1.007] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 588.8 | 593.2 | 592.3 | 1.005 [0.991, 1.015] | 16 | 1.005 [0.998, 1.011] | SAME |  |
| n_l2_load_total | guard | GUARD | 3.988 | 3.838 | 3.992 | 0.962 [0.960, 0.965] | 16 | 1.001 [0.997, 1.004] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 1.415 | 1.450 | 1.419 | 1.024 [1.016, 1.033] | 16 | 1.002 [0.995, 1.005] | UNRESOLVED |  |
| n_l2_read_hop1 | guard | GUARD | 41.364 | 41.596 | 41.373 | 1.010 [0.997, 1.025] | 16 | 0.997 [0.988, 1.006] | SAME |  |
| n_l2_read_point | guard | GUARD | 20.019 | 20.689 | 20.052 | 1.033 [1.031, 1.047] | 16 | 0.999 [0.995, 1.005] | REGRESSION |  |
| n_l2_update | guard | GUARD | 74.243 | 76.155 | 74.576 | 1.021 [1.016, 1.033] | 16 | 1.001 [0.996, 1.009] | UNRESOLVED |  |
| n_l2_write | guard | GUARD | 447.6 | 446.4 | 448.0 | 1.000 [0.988, 1.007] | 16 | 1.001 [0.992, 1.008] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 10.819 | 10.890 | 10.850 | 1.008 [0.999, 1.015] | 16 | 1.004 [0.996, 1.015] | SAME |  |
| n_l3_delete | guard | GUARD | 39.633 | 39.564 | 39.654 | 1.000 [0.998, 1.004] | 16 | 1.002 [0.998, 1.009] | SAME |  |
| n_l3_insert | guard | GUARD | 31.118 | 28.457 | 31.125 | 0.916 [0.904, 0.926] | 16 | 1.003 [0.993, 1.012] | FASTER | guard: no claim |
| n_l3_search | guard | GUARD | 780.2 | 777.3 | 782.1 | 0.998 [0.995, 1.000] | 16 | 1.002 [0.994, 1.004] | SAME |  |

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
| #390 | n_gb_v_100k, n_gb_veclist_100k | n_gb_v_1 (WEAK), n_gb_v_100 (WEAK), n_gb_vec_100 (WEAK), n_gb_vec_100k (SAME) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (UNRESOLVED), n_l2_load_total (FASTER), n_l2_write (SAME), n_l2_update (UNRESOLVED), n_l2_delete (SAME), n_l2_read_point (REGRESSION), n_l2_read_hop1 (SAME), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (FASTER), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (FASTER), n_l3_delete (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_e2_create_vertices | 218.5 | 212.0 | 0.970 [0.969, 0.971] | 129.2 | 120.5 | 0.933 [0.932, 0.933] | 3506.0 | 3056.8 |
| n_e2_float_arrays | 134.4 | 131.8 | 0.981 [0.979, 0.982] | 49.6 | 49.6 | 1.000 [1.000, 1.000] | 74.1 | 75.8 |
| n_e2_hybrid_op | 299.4 | 289.1 | 0.965 [0.960, 0.970] | 192.3 | 182.1 | 0.947 [0.937, 0.952] | 17293.3 | 14778.4 |
| n_e2_new_edges | 233.9 | 227.0 | 0.971 [0.969, 0.973] | 144.4 | 139.2 | 0.965 [0.963, 0.967] | 200.6 | 248.0 |
| n_gb_ctl_count | 421.0 | 384.3 | 0.913 [0.908, 0.918] | 330.6 | 296.1 | 0.896 [0.890, 0.902] | 0.0 | 114.7 |
| n_gb_ctl_nested | 416.4 | 424.0 | 1.017 [1.012, 1.023] | 323.4 | 288.3 | 0.892 [0.885, 0.898] | -906.6 | -16620.9 |
| n_gb_e_1 | 428.0 | 391.5 | 0.914 [0.911, 0.922] | 337.5 | 303.2 | 0.897 [0.893, 0.908] | 0.0 | 167.9 |
| n_gb_e_100 | 430.6 | 404.8 | 0.937 [0.930, 0.960] | 340.1 | 316.6 | 0.927 [0.917, 0.956] | 0.0 | 0.4 |
| n_gb_v_1 | 201.3 | 199.2 | 0.989 [0.986, 0.990] | 114.5 | 114.5 | 1.000 [1.000, 1.000] | 32329.7 | 32327.7 |
| n_gb_v_100 | 210.1 | 207.8 | 0.989 [0.987, 0.990] | 122.0 | 122.0 | 1.000 [1.000, 1.000] | 38.9 | 40.1 |
| n_gb_v_100k | 269.7 | 264.7 | 0.981 [0.980, 0.983] | 181.4 | 178.6 | 0.984 [0.984, 0.986] | 479.5 | 449.2 |
| n_gb_vec_100 | 282.5 | 294.1 | 1.041 [1.037, 1.049] | 192.8 | 206.8 | 1.074 [1.069, 1.084] | -47.9 | 13.5 |
| n_gb_vec_100k | 343.9 | 351.4 | 1.022 [1.020, 1.026] | 252.5 | 261.9 | 1.040 [1.034, 1.042] | 539.7 | 567.4 |
| n_gb_veclist_100k | 592.6 | 591.1 | 0.998 [0.996, 0.999] | 502.4 | 503.2 | 1.002 [1.001, 1.003] | 2359.3 | 2256.4 |
| n_l1_crud_delete | 218.7 | 217.2 | 0.993 [0.991, 0.995] | 123.5 | 124.4 | 1.004 [0.999, 1.011] | -2606.1 | -2551.8 |
| n_l1_crud_insert | 219.7 | 218.2 | 0.992 [0.991, 0.994] | 129.3 | 130.0 | 1.005 [0.999, 1.008] | -184.3 | -183.3 |
| n_l1_crud_read | 219.7 | 218.2 | 0.992 [0.991, 0.994] | 129.5 | 130.0 | 1.003 [0.999, 1.007] | 164.9 | 43.0 |
| n_l1_crud_update | 219.4 | 217.8 | 0.993 [0.990, 0.994] | 128.7 | 129.0 | 1.003 [1.000, 1.006] | -586.8 | -548.9 |
| n_l1_li_load | 271.4 | 269.6 | 0.991 [0.991, 0.994] | 181.0 | 181.3 | 0.999 [0.997, 0.999] | 353.6 | 354.1 |
| n_l1_new_order | 261.1 | 259.2 | 0.991 [0.990, 0.994] | 157.6 | 158.0 | 0.998 [0.997, 1.003] | -6231.0 | -6155.3 |
| n_l1_part_load | 218.5 | 216.1 | 0.989 [0.988, 0.990] | 131.5 | 131.2 | 0.997 [0.997, 0.997] | 452.9 | 450.9 |
| n_l1_payment | 247.8 | 245.7 | 0.991 [0.989, 0.992] | 129.0 | 129.8 | 1.003 [1.000, 1.008] | -15073.3 | -14726.1 |
| n_l2_create_vertices | 198.8 | 195.6 | 0.983 [0.983, 0.985] | 111.4 | 109.7 | 0.985 [0.985, 0.985] | 399.6 | 325.6 |
| n_l2_delete | 251.9 | 243.6 | 0.966 [0.963, 0.970] | 138.4 | 130.8 | 0.947 [0.943, 0.952] | 1611.8 | 1267.7 |
| n_l2_load_total | 249.4 | 247.8 | 0.994 [0.993, 0.994] | 156.8 | 153.1 | 0.977 [0.977, 0.977] | 582.7 | 520.8 |
| n_l2_new_edges | 217.0 | 216.0 | 0.996 [0.994, 0.996] | 126.9 | 127.7 | 1.006 [1.006, 1.006] | 212.4 | 241.3 |
| n_l2_read_hop1 | 227.9 | 217.7 | 0.955 [0.951, 0.958] | 128.6 | 120.8 | 0.938 [0.934, 0.946] | 21712.9 | 20426.8 |
| n_l2_read_point | 217.0 | 207.4 | 0.957 [0.954, 0.958] | 118.1 | 111.0 | 0.940 [0.937, 0.943] | 0.0 | 0.0 |
| n_l2_update | 245.4 | 236.4 | 0.963 [0.961, 0.964] | 136.8 | 129.7 | 0.948 [0.948, 0.949] | 3342.3 | 2832.4 |
| n_l2_write | 257.6 | 247.2 | 0.959 [0.958, 0.960] | 133.5 | 127.0 | 0.948 [0.943, 0.951] | -9007.1 | -7168.0 |
| n_l3_create_vertices | 252.6 | 254.2 | 1.007 [1.006, 1.008] | 164.8 | 168.4 | 1.022 [1.022, 1.026] | 5699.1 | 5882.4 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 303.7 | 305.4 | 1.005 [1.003, 1.007] | 198.7 | 207.3 | 1.043 [1.032, 1.043] | 973.8 | 1905.2 |
| n_l3_search | 289.6 | 292.2 | 1.009 [1.007, 1.010] | 189.6 | 194.6 | 1.027 [1.024, 1.027] | -917.5 | -966.7 |

## Summary

IMPROVED 2, FASTER 4, SAME 17, UNRESOLVED 4, REGRESSION 1, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 6, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_gb_v_1, n_gb_v_100, n_gb_vec_100, n_l2_read_point) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_gb_ctl_count (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (3 item(s); first: n_gb_v_1: WEAK CI [0.995, 1.682] wider than 0.10 x median 1.024; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_gb_v_100: WEAK CI [0.921, 1.881] wider than 0.10 x median 0.950; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_gb_vec_100: WEAK CI [0.858, 1.415] wider than 0.10 x median 0.928; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 3
