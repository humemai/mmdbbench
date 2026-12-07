# ab.py score: the released 26.11.1.post2 wheels (A, Z) against the post3 candidate (B), the glue figures

Kept runs: 504 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post2:unknown, jvm:B:26.11.1.post3.dev0:unknown, native:A:26.11.1.post2:145480900454, native:B:26.11.1.post3.dev0:efe13a20f91d

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_ctl_point | control | control | 31.277 | 31.558 | 31.702 | 1.027 [0.990, 1.046] | 20 | 1.014 [0.967, 1.035] | UNRESOLVED |  |
| j_ins_arrow | target | #383 | 5.556 | 1.691 | 5.527 | 0.308 [0.291, 0.314] | 20 | 1.004 [0.986, 1.019] | IMPROVED |  |
| j_ins_columns | target | #383 | 6.159 | 6.247 | 6.111 | 1.002 [0.982, 1.026] | 20 | 0.987 [0.966, 1.028] | SAME |  |
| j_ins_dataframe | target | #383 | 5.492 | 1.589 | 5.448 | 0.288 [0.279, 0.293] | 20 | 0.990 [0.983, 0.996] | IMPROVED |  |
| j_ins_np64 | info | #383 | - | - | - | - | - | - | ERR | A: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many; B: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many |
| j_iter_1 | target | #382 | 16.474 | 12.030 | 16.432 | 0.734 [0.714, 0.755] | 20 | 1.021 [0.958, 1.032] | IMPROVED |  |
| j_iter_100 | target | #382 | 8.566 | 6.351 | 8.703 | 0.740 [0.730, 0.760] | 20 | 1.014 [0.996, 1.040] | IMPROVED |  |
| j_iter_100k | target | #382 | 8.555 | 6.407 | 8.635 | 0.745 [0.740, 0.760] | 20 | 1.007 [0.990, 1.034] | IMPROVED |  |
| j_list_1 | target | #382 | 32.955 | 28.472 | 30.479 | 0.897 [0.807, 0.925] | 20 | 0.961 [0.874, 0.987] | WEAK | CI [0.807, 0.925] wider than 0.10 x median 0.897; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100 | target | #382 | 4.148 | 4.137 | 4.063 | 1.015 [0.937, 1.037] | 20 | 0.958 [0.907, 1.015] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100k | target | #382 | 2.083 | 2.110 | 2.032 | 1.012 [0.968, 1.042] | 20 | 0.974 [0.948, 1.020] | UNRESOLVED |  |
| j_titer_1 | guard | #382 | 19.380 | 17.882 | 19.341 | 0.927 [0.898, 0.940] | 20 | 1.002 [0.980, 1.011] | FASTER | guard: no claim |
| j_titer_100 | guard | #382 | 9.623 | 9.750 | 9.680 | 1.010 [0.992, 1.038] | 20 | 1.012 [0.986, 1.019] | UNRESOLVED |  |
| j_titer_100k | guard | #382 | 9.618 | 9.803 | 9.686 | 1.017 [0.993, 1.033] | 20 | 1.008 [0.989, 1.022] | UNRESOLVED |  |
| j_tlist_1 | guard | #382 | 35.046 | 33.575 | 36.938 | 0.934 [0.863, 1.072] | 20 | 1.043 [0.926, 1.128] | WEAK | CI [0.863, 1.072] wider than 0.10 x median 0.934; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100 | guard | #382 | 4.480 | 4.467 | 4.499 | 0.998 [0.966, 1.035] | 20 | 1.013 [0.971, 1.077] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100k | guard | #382 | 2.455 | 2.445 | 2.454 | 0.985 [0.973, 1.012] | 20 | 1.002 [0.979, 1.022] | SAME |  |
| n_ctl_point | control | control | 17.855 | 17.977 | 17.854 | 1.007 [1.004, 1.012] | 20 | 1.001 [0.995, 1.004] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_tx_empty | target | native-tx | 8.520 | 3.228 | 8.550 | 0.376 [0.372, 0.381] | 20 | 0.999 [0.992, 1.008] | IMPROVED |  |
| n_tx_insert | target | native-tx | 57.803 | 50.551 | 57.827 | 0.874 [0.872, 0.877] | 20 | 1.000 [0.999, 1.002] | IMPROVED |  |
| n_update_one | target | native-update | 56.181 | 53.532 | 56.002 | 0.957 [0.951, 0.958] | 20 | 0.997 [0.994, 1.003] | IMPROVED |  |
| n_vec_chunks | target | native-vec | 3.461 | 3.472 | 3.461 | 1.000 [0.991, 1.008] | 20 | 1.000 [0.992, 1.008] | SAME |  |
| n_vec_onecall | info | native-vec | 4.216 | 4.214 | 4.225 | 0.997 [0.995, 1.003] | 20 | 1.002 [0.998, 1.004] | INFO |  |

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
| #382 | j_iter_1, j_iter_100, j_iter_100k | j_list_1 (WEAK), j_tlist_1 (WEAK), j_titer_1 (FASTER), j_list_100 (WEAK), j_tlist_100 (WEAK), j_titer_100 (UNRESOLVED), j_list_100k (UNRESOLVED), j_tlist_100k (SAME), j_titer_100k (UNRESOLVED) |
| #383 | j_ins_arrow, j_ins_dataframe | j_ins_columns (SAME) |
| native-tx | n_tx_empty, n_tx_insert | - |
| native-update | n_update_one | - |
| native-vec | - | n_vec_chunks (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_ctl_point | 215.9 | 244.3 | 1.072 [0.928, 1.360] | 159.8 | 185.6 | 1.018 [0.933, 1.400] | 526.5 | 2113.4 |
| j_ins_arrow | 538.5 | 587.9 | 1.063 [0.984, 1.151] | 455.8 | 505.1 | 1.074 [0.981, 1.182] | 252.6 | 502.9 |
| j_ins_columns | 478.8 | 497.1 | 1.019 [0.984, 1.098] | 399.4 | 417.7 | 1.022 [0.980, 1.120] | 360.1 | 476.8 |
| j_ins_dataframe | 589.7 | 654.6 | 1.057 [1.020, 1.216] | 505.9 | 570.8 | 1.067 [1.026, 1.253] | 26.2 | 200.5 |
| j_ins_np64 | - | - | - | - | - | - | - | - |
| j_iter_1 | 431.3 | 400.5 | 0.930 [0.924, 0.948] | 383.7 | 352.8 | 0.921 [0.914, 0.941] | 10.8 | 14.8 |
| j_iter_100 | 431.4 | 400.6 | 0.930 [0.924, 0.948] | 383.8 | 352.8 | 0.921 [0.914, 0.941] | 2.3 | 2.2 |
| j_iter_100k | 425.6 | 401.1 | 0.939 [0.928, 0.983] | 377.7 | 353.1 | 0.930 [0.919, 0.981] | 0.0 | 0.0 |
| j_list_1 | 310.5 | 298.9 | 0.952 [0.860, 1.036] | 192.2 | 203.6 | 1.027 [0.847, 1.340] | -5397.0 | 545.8 |
| j_list_100 | 373.7 | 321.7 | 0.911 [0.754, 1.110] | 262.2 | 257.3 | 0.979 [0.697, 1.340] | 200.3 | 226.5 |
| j_list_100k | 431.6 | 427.5 | 0.990 [0.981, 1.015] | 382.6 | 357.4 | 0.937 [0.927, 0.955] | 277.6 | 122.0 |
| j_titer_1 | 450.5 | 451.1 | 1.005 [1.000, 1.009] | 402.6 | 403.1 | 1.005 [1.000, 1.010] | 15.9 | 14.8 |
| j_titer_100 | 450.6 | 451.3 | 1.005 [1.000, 1.009] | 402.6 | 403.2 | 1.005 [1.000, 1.010] | 2.6 | 2.6 |
| j_titer_100k | 450.6 | 451.3 | 1.005 [1.000, 1.009] | 402.6 | 403.2 | 1.005 [1.000, 1.010] | 0.0 | 0.0 |
| j_tlist_1 | 289.5 | 262.5 | 0.942 [0.826, 1.008] | 190.6 | 190.3 | 1.008 [0.982, 1.013] | -5802.5 | 223.2 |
| j_tlist_100 | 365.4 | 305.4 | 0.950 [0.668, 1.031] | 288.6 | 257.4 | 1.007 [0.872, 1.052] | 286.3 | 399.9 |
| j_tlist_100k | 446.6 | 446.7 | 1.003 [0.999, 1.009] | 398.4 | 398.6 | 1.003 [0.999, 1.010] | 340.3 | 275.8 |
| n_ctl_point | 151.2 | 151.1 | 0.999 [0.999, 1.000] | 77.8 | 77.8 | 1.000 [1.000, 1.000] | 152.0 | 152.0 |
| n_tx_empty | 112.4 | 103.3 | 0.919 [0.918, 0.919] | 50.9 | 41.7 | 0.819 [0.819, 0.819] | 978.9 | 539.4 |
| n_tx_insert | 144.4 | 144.8 | 1.002 [1.002, 1.004] | 62.4 | 65.3 | 1.048 [1.043, 1.051] | -813.9 | -671.0 |
| n_update_one | 156.4 | 156.5 | 1.001 [1.000, 1.002] | 89.5 | 89.7 | 1.003 [1.002, 1.003] | 43.1 | 53.5 |
| n_vec_chunks | 233.2 | 233.2 | 1.000 [1.000, 1.000] | 163.5 | 163.6 | 1.000 [1.000, 1.000] | 1208.9 | 1209.4 |
| n_vec_onecall | 403.3 | 403.6 | 1.001 [1.001, 1.001] | 328.7 | 328.8 | 1.000 [1.000, 1.000] | 1010.2 | 1009.8 |

## Summary

IMPROVED 8, FASTER 1, SAME 4, UNRESOLVED 4, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, WEAK 4, INVALID 0, ERR 1, MISSING 0, INFO 1.

NO-REGRESSION: FAIL (j_list_1, j_list_100, j_tlist_1, j_tlist_100) (target and guard figures; not a speed claim)

CONTROL: drift reported on n_ctl_point (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (4 item(s); first: j_list_1: WEAK CI [0.807, 0.925] wider than 0.10 x median 0.897; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_list_100: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_tlist_1: WEAK CI [0.863, 1.072] wider than 0.10 x median 0.934; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_tlist_100: WEAK A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 4
