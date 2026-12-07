# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 315 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:3a75de4aa96d

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_l1_crud_delete | guard | GUARD | 139.7 | 140.6 | 139.5 | 1.007 [0.997, 1.009] | 12 | 1.000 [0.995, 1.003] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.829 | 68.079 | 66.806 | 1.018 [1.007, 1.023] | 12 | 0.999 [0.995, 1.004] | SAME |  |
| n_l1_crud_read | guard | GUARD | 22.005 | 21.852 | 21.972 | 0.995 [0.984, 1.001] | 12 | 0.996 [0.992, 1.011] | SAME |  |
| n_l1_crud_update | guard | GUARD | 63.844 | 64.690 | 63.879 | 1.011 [1.004, 1.018] | 12 | 1.001 [0.998, 1.003] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.152 | 4.148 | 4.134 | 0.996 [0.994, 1.003] | 12 | 0.997 [0.992, 1.002] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.8 | 168.9 | 167.9 | 1.007 [1.001, 1.016] | 12 | 1.002 [0.998, 1.006] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.426 | 7.468 | 7.565 | 0.993 [0.972, 1.015] | 12 | 1.000 [0.994, 1.010] | SAME |  |
| n_l1_payment | guard | GUARD | 137.1 | 138.1 | 137.9 | 1.006 [0.999, 1.012] | 12 | 1.006 [0.999, 1.009] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 6.113 | 6.131 | 6.141 | 1.004 [0.999, 1.009] | 16 | 1.009 [1.001, 1.013] | INVALID | A/A CI [1.001, 1.013] excludes 1.00 and the B/A interval does not lie outside it |
| n_l2_delete | guard | GUARD | 596.3 | 597.2 | 597.2 | 1.002 [0.989, 1.008] | 16 | 1.008 [0.992, 1.016] | SAME |  |
| n_l2_load_total | guard | GUARD | 4.020 | 4.101 | 4.021 | 1.019 [1.010, 1.024] | 16 | 1.000 [0.993, 1.017] | SAME |  |
| n_l2_new_edges | guard | GUARD | 1.431 | 1.429 | 1.430 | 0.995 [0.988, 1.008] | 16 | 1.006 [0.985, 1.014] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 41.988 | 41.850 | 41.889 | 0.988 [0.983, 1.003] | 16 | 0.996 [0.987, 1.007] | SAME |  |
| n_l2_read_point | guard | GUARD | 20.090 | 20.060 | 20.100 | 0.997 [0.992, 1.000] | 16 | 1.001 [0.991, 1.010] | SAME |  |
| n_l2_update | guard | GUARD | 75.023 | 75.978 | 74.894 | 1.012 [1.003, 1.016] | 16 | 0.994 [0.989, 1.025] | SAME |  |
| n_l2_write | guard | GUARD | 450.7 | 450.1 | 452.2 | 1.000 [0.997, 1.006] | 16 | 1.004 [0.999, 1.010] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 10.935 | 11.077 | 10.990 | 1.016 [1.005, 1.023] | 12 | 1.003 [0.997, 1.016] | SAME |  |
| n_l3_delete | guard | GUARD | 39.784 | 39.814 | 39.836 | 1.001 [0.997, 1.002] | 12 | 0.999 [0.991, 1.008] | SAME |  |
| n_l3_insert | guard | GUARD | 31.158 | 30.778 | 31.281 | 0.985 [0.975, 0.996] | 12 | 1.002 [0.992, 1.006] | SAME |  |
| n_l3_search | guard | GUARD | 798.3 | 777.0 | 788.8 | 0.984 [0.971, 0.985] | 12 | 0.995 [0.988, 0.998] | SAME |  |
| n_rep_ctl_cmd | control | control of #397 | 50.685 | 50.702 | 50.668 | 1.000 [0.996, 1.002] | 13 | 1.001 [0.998, 1.004] | SAME |  |
| n_rep_ctl_tx | control | control of #397 and of #384 | 2.896 | 2.835 | 2.892 | 0.973 [0.960, 0.990] | 13 | 0.987 [0.969, 1.000] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_rep_point | target | #397 | 17.454 | 17.531 | 17.448 | 1.004 [0.993, 1.010] | 13 | 1.004 [0.998, 1.006] | SAME |  |
| n_rep_sc_1 | target | #397 | 0.653 | 0.625 | 0.663 | 0.954 [0.951, 0.992] | 13 | 1.018 [1.003, 1.034] | UNRESOLVED |  |
| n_rep_sc_100 | target | #397 | 0.043 | 0.043 | 0.043 | 0.992 [0.986, 0.999] | 13 | 0.996 [0.982, 1.002] | SAME |  |
| n_rep_sc_100k | target | #397 | 1.978 | 1.934 | 1.979 | 0.977 [0.976, 0.981] | 13 | 1.003 [0.999, 1.008] | SAME |  |
| n_rep_vec_1 | target | #397 | 0.746 | 0.738 | 0.753 | 0.990 [0.967, 1.009] | 13 | 1.009 [0.986, 1.030] | UNRESOLVED |  |
| n_rep_vec_100 | target | #397 | 0.132 | 0.131 | 0.131 | 0.989 [0.986, 0.997] | 13 | 1.000 [0.996, 1.005] | SAME |  |
| n_rep_vec_100k | target | #397 | 4.527 | 4.505 | 4.550 | 0.997 [0.994, 1.000] | 13 | 1.006 [0.999, 1.011] | SAME |  |
| n_sv_off | guard | GUARD | 52.363 | 52.799 | 52.309 | 1.012 [1.004, 1.018] | 16 | 1.002 [0.995, 1.004] | SAME |  |
| n_sv_on | guard | GUARD | 93.287 | 92.921 | 92.926 | 0.999 [0.993, 1.004] | 16 | 0.997 [0.990, 1.007] | SAME |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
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
| n_rep_ctl_cmd | ok 0b4be8a9564be144 | ok 0b4be8a9564be144 |
| n_rep_ctl_tx | ok efbdf118b531c0e6 | ok efbdf118b531c0e6 |
| n_rep_point | ok bf0eeb116b672fdf | ok bf0eeb116b672fdf |
| n_rep_sc_1 | ok 5617b3cae930f057 | ok 5617b3cae930f057 |
| n_rep_sc_100 | ok 1c764ecb3dde54f5 | ok 1c764ecb3dde54f5 |
| n_rep_sc_100k | ok ff6764da2b672e60 | ok ff6764da2b672e60 |
| n_rep_vec_1 | ok ba0f66abb5c36241 | ok ba0f66abb5c36241 |
| n_rep_vec_100 | ok a6ef9e91f324c6f8 | ok a6ef9e91f324c6f8 |
| n_rep_vec_100k | ok e731d7c809a6710b | ok e731d7c809a6710b |
| n_sv_off | ok 016b3068a8697882 | ok 016b3068a8697882 |
| n_sv_on | ok 11292e54363547a4 | ok 11292e54363547a4 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #397 | - | n_rep_point (SAME), n_rep_sc_1 (UNRESOLVED), n_rep_sc_100 (SAME), n_rep_sc_100k (SAME), n_rep_vec_1 (UNRESOLVED), n_rep_vec_100 (SAME), n_rep_vec_100k (SAME) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (INVALID), n_l2_new_edges (SAME), n_l2_load_total (SAME), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (SAME), n_l2_read_hop1 (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME), n_sv_off (SAME), n_sv_on (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_l1_crud_delete | 202.0 | 202.1 | 1.008 [0.999, 1.028] | 122.6 | 123.3 | 1.007 [0.995, 1.012] | -2783.2 | -2607.1 |
| n_l1_crud_insert | 203.1 | 203.0 | 1.007 [1.000, 1.028] | 129.4 | 129.1 | 0.997 [0.995, 1.002] | -155.6 | -176.1 |
| n_l1_crud_read | 203.2 | 203.2 | 1.008 [0.999, 1.028] | 129.4 | 129.3 | 0.998 [0.995, 1.003] | -3.1 | 20.5 |
| n_l1_crud_update | 202.7 | 202.7 | 1.008 [0.999, 1.027] | 128.4 | 128.3 | 0.998 [0.992, 1.002] | -565.2 | -582.7 |
| n_l1_li_load | 253.2 | 253.5 | 1.009 [1.000, 1.023] | 180.7 | 180.5 | 0.999 [0.996, 1.002] | 354.7 | 353.6 |
| n_l1_new_order | 243.8 | 244.0 | 1.006 [1.001, 1.023] | 157.2 | 156.9 | 0.998 [0.997, 1.002] | -6180.9 | -6204.4 |
| n_l1_part_load | 199.9 | 200.2 | 1.002 [1.001, 1.026] | 131.2 | 131.0 | 0.999 [0.998, 0.999] | 451.0 | 450.2 |
| n_l1_payment | 230.4 | 230.6 | 1.008 [1.001, 1.026] | 129.1 | 128.9 | 0.998 [0.995, 1.004] | -14825.5 | -14871.6 |
| n_l2_create_vertices | 180.7 | 181.2 | 1.003 [1.003, 1.004] | 111.4 | 111.7 | 1.003 [1.003, 1.003] | 399.8 | 416.6 |
| n_l2_delete | 233.0 | 233.8 | 1.004 [1.001, 1.020] | 138.0 | 138.0 | 1.001 [0.996, 1.004] | 1556.5 | 1359.9 |
| n_l2_load_total | 232.5 | 233.0 | 1.002 [1.002, 1.003] | 156.7 | 157.2 | 1.003 [1.003, 1.003] | 582.7 | 593.8 |
| n_l2_new_edges | 199.6 | 199.2 | 0.999 [0.998, 1.000] | 126.9 | 126.1 | 0.994 [0.994, 0.994] | 214.3 | 197.4 |
| n_l2_read_hop1 | 209.0 | 209.2 | 1.001 [0.999, 1.032] | 128.9 | 128.8 | 1.001 [0.995, 1.004] | 23298.0 | 22360.1 |
| n_l2_read_point | 197.7 | 198.1 | 1.003 [1.001, 1.021] | 117.9 | 118.0 | 1.002 [1.000, 1.003] | 0.0 | 0.0 |
| n_l2_update | 226.3 | 226.7 | 1.002 [1.001, 1.018] | 136.7 | 136.7 | 1.001 [0.998, 1.003] | 3229.7 | 3074.0 |
| n_l2_write | 239.1 | 238.3 | 0.996 [0.995, 1.011] | 133.4 | 133.9 | 1.000 [0.998, 1.006] | -8564.7 | -7774.2 |
| n_l3_create_vertices | 239.6 | 234.1 | 0.977 [0.977, 1.014] | 170.1 | 164.7 | 0.965 [0.963, 1.003] | 5976.9 | 5697.1 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 291.3 | 285.3 | 0.980 [0.979, 1.014] | 204.0 | 197.6 | 0.969 [0.967, 0.995] | 898.0 | 745.5 |
| n_l3_search | 276.7 | 270.8 | 0.978 [0.977, 1.015] | 195.3 | 189.4 | 0.970 [0.970, 0.999] | -909.3 | 0.0 |
| n_rep_ctl_cmd | 267.6 | 256.3 | 0.994 [0.897, 1.040] | 195.1 | 183.5 | 0.981 [0.855, 1.058] | 302.8 | 304.1 |
| n_rep_ctl_tx | 267.8 | 255.6 | 0.994 [0.893, 1.040] | 195.5 | 183.8 | 0.979 [0.853, 1.057] | 0.0 | 0.0 |
| n_rep_point | 191.1 | 191.2 | 1.015 [1.000, 1.026] | 113.7 | 115.5 | 0.998 [0.998, 1.016] | -296.2 | -287.8 |
| n_rep_sc_1 | 185.2 | 185.2 | 1.008 [1.000, 1.027] | 111.8 | 113.4 | 0.998 [0.998, 1.014] | -476.2 | -545.8 |
| n_rep_sc_100 | 182.7 | 182.6 | 1.008 [0.999, 1.026] | 111.3 | 112.7 | 0.998 [0.998, 1.014] | -4.2 | -4.8 |
| n_rep_sc_100k | 226.7 | 226.6 | 1.006 [1.000, 1.020] | 126.9 | 127.7 | 1.001 [0.998, 1.012] | 31.1 | 31.1 |
| n_rep_vec_1 | 172.5 | 172.8 | 1.008 [0.999, 1.025] | 101.5 | 102.0 | 0.997 [0.993, 1.010] | 1.0 | -131.1 |
| n_rep_vec_100 | 172.4 | 172.6 | 1.007 [0.997, 1.022] | 95.4 | 96.7 | 1.002 [0.995, 1.016] | -42.3 | -38.9 |
| n_rep_vec_100k | 331.6 | 331.5 | 1.005 [1.000, 1.014] | 213.1 | 208.2 | 0.970 [0.943, 1.053] | 201.3 | 209.9 |
| n_sv_off | 163.1 | 162.6 | 0.997 [0.996, 1.025] | 96.2 | 95.9 | 0.996 [0.996, 0.996] | 32.8 | 13.1 |
| n_sv_on | 153.5 | 153.7 | 1.002 [0.996, 1.022] | 82.0 | 82.0 | 1.000 [1.000, 1.002] | -725.4 | -655.0 |

## Summary

IMPROVED 0, FASTER 0, SAME 27, UNRESOLVED 3, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 0, INVALID 1, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_l2_create_vertices) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_rep_ctl_tx (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_l2_create_vertices: INVALID A/A CI [1.001, 1.013] excludes 1.00 and the B/A interval does not lie outside it), not reportable until rerun.**
WEAK 1
