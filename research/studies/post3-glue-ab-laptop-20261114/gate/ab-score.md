# ab.py score: the released 26.11.1.post2 wheels (A, Z) against the post3 candidate (B), the glue figures

Kept runs: 984 (rounds 0..40); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post2:unknown, jvm:B:26.11.1.post3.dev0:unknown, native:A:26.11.1.post2:145480900454, native:B:26.11.1.post3.dev0:efe13a20f91d

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_ctl_point | control | control | 31.974 | 31.581 | 31.439 | 0.988 [0.961, 1.036] | 40 | 0.986 [0.951, 1.007] | UNRESOLVED |  |
| j_ins_arrow | target | #383 | 5.525 | 1.661 | 5.488 | 0.300 [0.290, 0.306] | 40 | 0.997 [0.989, 1.008] | IMPROVED |  |
| j_ins_columns | target | #383 | 6.088 | 6.085 | 6.094 | 0.990 [0.978, 1.008] | 40 | 1.003 [0.984, 1.015] | SAME |  |
| j_ins_dataframe | target | #383 | 5.528 | 1.558 | 5.477 | 0.283 [0.278, 0.288] | 40 | 0.994 [0.984, 1.002] | IMPROVED |  |
| j_ins_np64 | info | #383 | - | - | - | - | - | - | ERR | A: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many; B: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many |
| j_iter_1 | target | #382 | 16.440 | 12.292 | 16.485 | 0.749 [0.737, 0.768] | 40 | 0.994 [0.979, 1.023] | IMPROVED |  |
| j_iter_100 | target | #382 | 8.613 | 6.457 | 8.663 | 0.755 [0.735, 0.763] | 40 | 1.011 [0.987, 1.018] | IMPROVED |  |
| j_iter_100k | target | #382 | 8.606 | 6.405 | 8.643 | 0.755 [0.742, 0.763] | 40 | 1.007 [0.993, 1.019] | IMPROVED |  |
| j_list_1 | target | #382 | 30.769 | 29.418 | 30.855 | 0.930 [0.820, 1.001] | 40 | 0.998 [0.920, 1.077] | WEAK | CI [0.820, 1.001] wider than 0.10 x median 0.930; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100 | target | #382 | 4.141 | 4.054 | 4.111 | 0.981 [0.929, 1.035] | 40 | 0.980 [0.963, 1.006] | WEAK | CI [0.929, 1.035] wider than 0.10 x median 0.981 |
| j_list_100k | target | #382 | 2.006 | 2.069 | 2.045 | 1.001 [0.975, 1.078] | 40 | 1.010 [0.981, 1.046] | WEAK | CI [0.975, 1.078] wider than 0.10 x median 1.001 |
| j_titer_1 | guard | #382 | 19.456 | 17.731 | 19.322 | 0.910 [0.903, 0.923] | 40 | 0.990 [0.985, 0.999] | FASTER | guard: no claim |
| j_titer_100 | guard | #382 | 9.575 | 9.792 | 9.627 | 1.016 [1.007, 1.029] | 40 | 1.010 [0.998, 1.022] | SAME |  |
| j_titer_100k | guard | #382 | 9.612 | 9.829 | 9.710 | 1.021 [1.017, 1.033] | 40 | 1.009 [0.993, 1.016] | UNRESOLVED |  |
| j_tlist_1 | guard | #382 | 35.203 | 34.344 | 34.196 | 0.977 [0.938, 1.020] | 40 | 0.943 [0.901, 0.988] | INVALID | A/A CI [0.901, 0.988] excludes 1.00 and the B/A interval does not lie outside it |
| j_tlist_100 | guard | #382 | 4.468 | 4.352 | 4.461 | 0.971 [0.946, 1.008] | 40 | 0.989 [0.969, 1.003] | UNRESOLVED |  |
| j_tlist_100k | guard | #382 | 2.442 | 2.461 | 2.457 | 1.009 [0.987, 1.024] | 40 | 1.017 [0.981, 1.027] | SAME |  |
| n_ctl_point | control | control | 17.744 | 18.045 | 17.770 | 1.017 [1.015, 1.020] | 40 | 1.003 [0.999, 1.005] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_tx_empty | target | native-tx | 8.510 | 3.193 | 8.458 | 0.375 [0.374, 0.379] | 40 | 0.994 [0.988, 1.002] | IMPROVED |  |
| n_tx_insert | target | native-tx | 57.721 | 50.576 | 57.729 | 0.876 [0.875, 0.878] | 40 | 0.999 [0.998, 1.001] | IMPROVED |  |
| n_update_one | target | native-update | 55.921 | 53.329 | 55.908 | 0.954 [0.951, 0.956] | 40 | 1.001 [0.997, 1.004] | IMPROVED |  |
| n_vec_chunks | target | native-vec | 3.462 | 3.451 | 3.450 | 0.997 [0.994, 1.002] | 40 | 1.000 [0.992, 1.011] | SAME |  |
| n_vec_onecall | info | native-vec | 4.196 | 4.183 | 4.201 | 1.000 [0.993, 1.002] | 40 | 1.001 [0.997, 1.005] | INFO |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_ctl_point | ok bf0eeb116b672fdf | ok bf0eeb116b672fdf |
| j_ins_arrow | ok a8fe54dcb25bcc85 | ok a8fe54dcb25bcc85 |
| j_ins_columns | ok a8fe54dcb25bcc85 | ok a8fe54dcb25bcc85 |
| j_ins_dataframe | ok a8fe54dcb25bcc85 | ok a8fe54dcb25bcc85 |
| j_iter_1 | ok 2ce06b0ed90c7cc8 | ok 2ce06b0ed90c7cc8 |
| j_iter_100 | ok f2e5a4aa7da5e686 | ok f2e5a4aa7da5e686 |
| j_iter_100k | ok 55f627d38118b5bb | ok 55f627d38118b5bb |
| j_list_1 | ok 2ce06b0ed90c7cc8 | ok 2ce06b0ed90c7cc8 |
| j_list_100 | ok f2e5a4aa7da5e686 | ok f2e5a4aa7da5e686 |
| j_list_100k | ok 55f627d38118b5bb | ok 55f627d38118b5bb |
| j_titer_1 | ok def5f9175a382144 | ok def5f9175a382144 |
| j_titer_100 | ok f799c25d1a06a5b4 | ok f799c25d1a06a5b4 |
| j_titer_100k | ok 84fbafee1752b443 | ok 84fbafee1752b443 |
| j_tlist_1 | ok def5f9175a382144 | ok def5f9175a382144 |
| j_tlist_100 | ok f799c25d1a06a5b4 | ok f799c25d1a06a5b4 |
| j_tlist_100k | ok 84fbafee1752b443 | ok 84fbafee1752b443 |
| n_ctl_point | ok bf0eeb116b672fdf | ok bf0eeb116b672fdf |
| n_tx_empty | ok efbdf118b531c0e6 | ok efbdf118b531c0e6 |
| n_tx_insert | ok cd20a493a00ebccd | ok cd20a493a00ebccd |
| n_update_one | ok 016b3068a8697882 | ok 016b3068a8697882 |
| n_vec_chunks | ok 1128f627b058f64b | ok 1128f627b058f64b |
| n_vec_onecall | ok 1128f627b058f64b | ok 1128f627b058f64b |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #382 | j_iter_1, j_iter_100, j_iter_100k | j_list_1 (WEAK), j_tlist_1 (INVALID), j_titer_1 (FASTER), j_list_100 (WEAK), j_tlist_100 (UNRESOLVED), j_titer_100 (SAME), j_list_100k (WEAK), j_tlist_100k (SAME), j_titer_100k (UNRESOLVED) |
| #383 | j_ins_arrow, j_ins_dataframe | j_ins_columns (SAME) |
| native-tx | n_tx_empty, n_tx_insert | - |
| native-update | n_update_one | - |
| native-vec | - | n_vec_chunks (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_ctl_point | 276.4 | 224.9 | 0.918 [0.789, 0.986] | 225.7 | 176.8 | 0.914 [0.750, 1.009] | 4206.1 | 1179.4 |
| j_ins_arrow | 543.9 | 591.4 | 1.086 [1.044, 1.134] | 460.4 | 505.2 | 1.103 [1.051, 1.161] | 229.1 | 287.0 |
| j_ins_columns | 490.9 | 482.2 | 0.981 [0.939, 1.015] | 410.8 | 400.8 | 0.977 [0.926, 1.019] | 470.5 | 396.0 |
| j_ins_dataframe | 588.8 | 656.5 | 1.120 [1.037, 1.181] | 504.1 | 572.1 | 1.142 [1.043, 1.216] | 61.6 | 60.9 |
| j_ins_np64 | - | - | - | - | - | - | - | - |
| j_iter_1 | 428.8 | 403.1 | 0.932 [0.924, 0.947] | 380.7 | 354.9 | 0.923 [0.914, 0.941] | 17.4 | 14.3 |
| j_iter_100 | 428.9 | 404.5 | 0.932 [0.926, 0.947] | 380.8 | 356.3 | 0.923 [0.917, 0.941] | 2.4 | 2.3 |
| j_iter_100k | 428.9 | 404.5 | 0.933 [0.926, 0.948] | 380.8 | 356.3 | 0.925 [0.917, 0.942] | 0.0 | 0.0 |
| j_list_1 | 330.7 | 319.9 | 0.996 [0.938, 1.020] | 194.7 | 206.5 | 1.001 [0.888, 1.115] | -6175.2 | 333.8 |
| j_list_100 | 362.9 | 371.2 | 0.997 [0.928, 1.125] | 287.0 | 320.1 | 0.996 [0.914, 1.160] | 318.8 | 353.6 |
| j_list_100k | 431.0 | 430.2 | 1.000 [0.987, 1.017] | 379.6 | 357.4 | 0.935 [0.925, 0.947] | 200.2 | 52.5 |
| j_titer_1 | 450.0 | 450.5 | 1.000 [0.994, 1.001] | 401.5 | 401.9 | 1.000 [0.993, 1.001] | 12.8 | 10.8 |
| j_titer_100 | 450.1 | 450.8 | 1.001 [0.996, 1.003] | 401.6 | 402.2 | 1.000 [0.995, 1.003] | 2.5 | 2.5 |
| j_titer_100k | 450.3 | 450.7 | 1.000 [0.992, 1.002] | 401.9 | 401.8 | 0.999 [0.986, 1.001] | 0.0 | 0.0 |
| j_tlist_1 | 296.9 | 302.9 | 1.026 [0.978, 1.068] | 190.2 | 190.8 | 1.012 [0.991, 1.109] | -3277.8 | 339.5 |
| j_tlist_100 | 299.5 | 361.7 | 1.117 [0.941, 1.226] | 233.9 | 301.5 | 1.099 [0.958, 1.188] | 263.1 | 279.8 |
| j_tlist_100k | 446.0 | 446.7 | 1.001 [0.996, 1.007] | 397.6 | 397.3 | 0.999 [0.987, 1.001] | 272.4 | 273.0 |
| n_ctl_point | 151.7 | 151.7 | 1.000 [1.000, 1.001] | 77.8 | 77.9 | 1.001 [1.001, 1.001] | 152.2 | 151.8 |
| n_tx_empty | 113.0 | 103.8 | 0.919 [0.919, 0.920] | 50.9 | 41.7 | 0.820 [0.820, 0.820] | 978.9 | 539.4 |
| n_tx_insert | 144.9 | 145.3 | 1.003 [1.002, 1.004] | 62.4 | 65.4 | 1.047 [1.043, 1.049] | -812.0 | -662.3 |
| n_update_one | 156.9 | 157.0 | 1.001 [1.001, 1.001] | 89.4 | 89.7 | 1.003 [1.003, 1.003] | 40.3 | 53.5 |
| n_vec_chunks | 233.8 | 233.8 | 1.000 [1.000, 1.000] | 163.5 | 163.6 | 1.001 [1.001, 1.001] | 1208.9 | 1209.5 |
| n_vec_onecall | 403.7 | 404.0 | 1.001 [1.001, 1.001] | 328.6 | 328.7 | 1.000 [1.000, 1.001] | 1009.6 | 1010.1 |

## Summary

IMPROVED 8, FASTER 1, SAME 5, UNRESOLVED 3, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, WEAK 3, INVALID 1, ERR 1, MISSING 0, INFO 1.

NO-REGRESSION: FAIL (j_list_1, j_list_100, j_list_100k, j_tlist_1) (target and guard figures; not a speed claim)

CONTROL: drift reported on n_ctl_point (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (4 item(s); first: j_list_1: WEAK CI [0.820, 1.001] wider than 0.10 x median 0.930; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_list_100: WEAK CI [0.929, 1.035] wider than 0.10 x median 0.981; j_list_100k: WEAK CI [0.975, 1.078] wider than 0.10 x median 1.001; j_tlist_1: INVALID A/A CI [0.901, 0.988] excludes 1.00 and the B/A interval does not lie outside it), not reportable until rerun.**
WEAK 4
