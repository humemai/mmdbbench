# ab.py score: the released 26.11.1.post2 wheels (A, Z) against the post3 candidate (B), the glue figures

Kept runs: 504 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post2:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post2:145480900454, native:B:26.11.1.post3:55b427a51d2e

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_ctl_point | control | control | 32.803 | 31.544 | 31.447 | 0.980 [0.942, 1.012] | 20 | 0.976 [0.931, 1.036] | UNRESOLVED |  |
| j_ins_arrow | target | #383 | 5.534 | 1.604 | 5.522 | 0.295 [0.283, 0.311] | 20 | 0.998 [0.979, 1.015] | IMPROVED |  |
| j_ins_columns | target | #383 | 6.056 | 6.156 | 6.181 | 1.009 [0.983, 1.050] | 20 | 1.022 [0.999, 1.031] | UNRESOLVED |  |
| j_ins_dataframe | target | #383 | 5.497 | 1.585 | 5.452 | 0.283 [0.278, 0.290] | 20 | 0.993 [0.976, 1.004] | IMPROVED |  |
| j_ins_np64 | info | #383 | - | - | - | - | - | - | ERR | A: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many; B: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many |
| j_iter_1 | target | #382 | 16.380 | 12.255 | 16.488 | 0.749 [0.735, 0.777] | 20 | 1.023 [0.987, 1.054] | IMPROVED |  |
| j_iter_100 | target | #382 | 8.563 | 6.462 | 8.633 | 0.763 [0.733, 0.782] | 20 | 1.013 [0.984, 1.027] | IMPROVED |  |
| j_iter_100k | target | #382 | 8.612 | 6.485 | 8.657 | 0.755 [0.744, 0.770] | 20 | 0.999 [0.991, 1.020] | IMPROVED |  |
| j_list_1 | target | #382 | 32.637 | 29.445 | 31.594 | 0.968 [0.910, 0.991] | 20 | 1.065 [0.873, 1.127] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100 | target | #382 | 4.093 | 3.976 | 4.060 | 1.018 [0.919, 1.058] | 20 | 0.979 [0.934, 1.060] | WEAK | CI [0.919, 1.058] wider than 0.10 x median 1.018; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100k | target | #382 | 2.036 | 2.045 | 2.046 | 0.977 [0.951, 1.020] | 20 | 0.990 [0.971, 1.042] | UNRESOLVED |  |
| j_titer_1 | guard | #382 | 19.287 | 17.509 | 19.189 | 0.907 [0.898, 0.913] | 20 | 1.000 [0.980, 1.014] | FASTER | guard: no claim |
| j_titer_100 | guard | #382 | 9.560 | 9.651 | 9.581 | 1.011 [0.988, 1.031] | 20 | 1.003 [0.991, 1.013] | UNRESOLVED |  |
| j_titer_100k | guard | #382 | 9.566 | 9.574 | 9.659 | 1.015 [0.997, 1.025] | 20 | 1.000 [0.989, 1.014] | SAME |  |
| j_tlist_1 | guard | #382 | 34.123 | 33.546 | 35.335 | 0.985 [0.921, 1.048] | 20 | 1.050 [0.932, 1.116] | WEAK | CI [0.921, 1.048] wider than 0.10 x median 0.985; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100 | guard | #382 | 4.293 | 4.330 | 4.487 | 0.997 [0.961, 1.077] | 20 | 1.039 [1.002, 1.106] | WEAK | CI [0.961, 1.077] wider than 0.10 x median 0.997; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100k | guard | #382 | 2.472 | 2.451 | 2.446 | 0.994 [0.969, 1.018] | 20 | 1.000 [0.978, 1.026] | UNRESOLVED |  |
| n_ctl_point | control | control | 17.869 | 17.718 | 17.831 | 0.992 [0.989, 0.995] | 20 | 0.998 [0.996, 1.001] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_tx_empty | target | native-tx | 8.479 | 3.132 | 8.509 | 0.370 [0.368, 0.374] | 20 | 1.006 [0.999, 1.007] | IMPROVED |  |
| n_tx_insert | target | native-tx | 57.763 | 50.550 | 57.779 | 0.875 [0.873, 0.878] | 20 | 1.001 [0.998, 1.002] | IMPROVED |  |
| n_update_one | target | native-update | 55.953 | 52.128 | 55.775 | 0.932 [0.928, 0.935] | 20 | 0.998 [0.994, 0.999] | IMPROVED |  |
| n_vec_chunks | target | native-vec | 3.456 | 3.428 | 3.458 | 0.996 [0.990, 1.010] | 20 | 1.002 [0.972, 1.010] | SAME |  |
| n_vec_onecall | info | native-vec | 4.188 | 4.181 | 4.190 | 1.001 [0.993, 1.004] | 20 | 1.002 [0.996, 1.003] | INFO |  |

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
| #382 | j_iter_1, j_iter_100, j_iter_100k | j_list_1 (WEAK), j_tlist_1 (WEAK), j_titer_1 (FASTER), j_list_100 (WEAK), j_tlist_100 (WEAK), j_titer_100 (UNRESOLVED), j_list_100k (UNRESOLVED), j_tlist_100k (UNRESOLVED), j_titer_100k (SAME) |
| #383 | j_ins_arrow, j_ins_dataframe | j_ins_columns (UNRESOLVED) |
| native-tx | n_tx_empty, n_tx_insert | - |
| native-update | n_update_one | - |
| native-vec | - | n_vec_chunks (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_ctl_point | 216.8 | 251.7 | 1.110 [0.962, 1.387] | 164.0 | 203.6 | 1.143 [0.984, 1.567] | 981.1 | 2861.6 |
| j_ins_arrow | 549.2 | 573.5 | 1.066 [1.014, 1.194] | 465.8 | 490.2 | 1.079 [1.017, 1.233] | 239.1 | 368.0 |
| j_ins_columns | 465.4 | 480.0 | 1.008 [0.962, 1.084] | 385.6 | 399.6 | 1.010 [0.955, 1.102] | 309.5 | 431.9 |
| j_ins_dataframe | 577.8 | 658.7 | 1.202 [1.059, 1.299] | 493.3 | 574.4 | 1.238 [1.068, 1.353] | 30.4 | 218.6 |
| j_ins_np64 | - | - | - | - | - | - | - | - |
| j_iter_1 | 430.1 | 390.2 | 0.930 [0.871, 0.946] | 381.9 | 342.0 | 0.922 [0.854, 0.939] | 16.9 | 15.4 |
| j_iter_100 | 430.2 | 390.2 | 0.930 [0.871, 0.946] | 382.0 | 342.0 | 0.922 [0.855, 0.939] | 2.2 | 2.3 |
| j_iter_100k | 429.7 | 390.2 | 0.933 [0.871, 0.968] | 381.5 | 342.0 | 0.924 [0.855, 0.967] | 0.0 | 0.0 |
| j_list_1 | 308.3 | 315.3 | 1.016 [0.906, 1.141] | 191.3 | 190.1 | 0.998 [0.893, 1.154] | -3381.8 | 294.4 |
| j_list_100 | 372.0 | 372.0 | 1.026 [0.937, 1.086] | 257.4 | 315.2 | 1.030 [0.928, 1.170] | 343.5 | 432.6 |
| j_list_100k | 430.8 | 425.7 | 0.993 [0.932, 1.015] | 380.9 | 346.1 | 0.934 [0.869, 0.954] | 269.8 | 81.5 |
| j_titer_1 | 451.4 | 452.3 | 1.003 [0.996, 1.238] | 402.9 | 403.7 | 1.003 [0.995, 1.277] | 4.1 | 9.2 |
| j_titer_100 | 451.5 | 452.4 | 1.003 [0.996, 1.238] | 403.0 | 403.8 | 1.003 [0.995, 1.277] | 2.6 | 2.8 |
| j_titer_100k | 451.5 | 452.4 | 1.003 [0.996, 1.238] | 403.0 | 403.8 | 1.003 [0.995, 1.277] | 0.0 | 0.0 |
| j_tlist_1 | 330.9 | 293.8 | 0.923 [0.820, 1.043] | 191.2 | 189.7 | 1.000 [0.776, 1.089] | -6853.6 | -7371.8 |
| j_tlist_100 | 340.5 | 364.5 | 0.989 [0.921, 1.040] | 271.2 | 282.7 | 1.004 [0.928, 1.082] | 376.2 | 427.6 |
| j_tlist_100k | 447.3 | 448.2 | 1.001 [0.993, 1.058] | 398.7 | 399.6 | 1.002 [0.995, 1.280] | 222.5 | 340.5 |
| n_ctl_point | 151.7 | 150.7 | 0.994 [0.993, 0.994] | 77.8 | 77.8 | 1.000 [1.000, 1.001] | 151.9 | 152.0 |
| n_tx_empty | 112.9 | 103.7 | 0.918 [0.917, 0.919] | 50.9 | 41.7 | 0.819 [0.818, 0.819] | 978.9 | 539.4 |
| n_tx_insert | 144.9 | 145.1 | 1.001 [1.000, 1.002] | 62.5 | 65.4 | 1.047 [1.041, 1.048] | -812.5 | -658.9 |
| n_update_one | 156.9 | 156.5 | 0.997 [0.996, 0.998] | 89.5 | 89.7 | 1.002 [1.002, 1.002] | 43.0 | 53.2 |
| n_vec_chunks | 233.8 | 233.8 | 1.000 [1.000, 1.001] | 163.5 | 163.5 | 1.000 [1.000, 1.000] | 1208.9 | 1209.6 |
| n_vec_onecall | 403.7 | 404.0 | 1.001 [1.000, 1.001] | 328.7 | 328.7 | 1.000 [1.000, 1.000] | 1009.4 | 1010.1 |

## Summary

IMPROVED 8, FASTER 1, SAME 3, UNRESOLVED 5, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, WEAK 4, INVALID 0, ERR 1, MISSING 0, INFO 1.

NO-REGRESSION: FAIL (j_list_1, j_list_100, j_tlist_1, j_tlist_100) (target and guard figures; not a speed claim)

CONTROL: drift reported on n_ctl_point (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (4 item(s); first: j_list_1: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_list_100: WEAK CI [0.919, 1.058] wider than 0.10 x median 1.018; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_tlist_1: WEAK CI [0.921, 1.048] wider than 0.10 x median 0.985; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_tlist_100: WEAK CI [0.961, 1.077] wider than 0.10 x median 0.997; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 4
