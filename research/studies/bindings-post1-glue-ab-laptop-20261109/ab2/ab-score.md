# ab.py score: the released 26.11.1 wheels (A, Z) against the post1 candidate (B), the glue-fix figures

Kept runs: 402 (rounds 0..14); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 3 and 4.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | confounded | #319 #335 | 1.138 | 1.456 | 1.309 [1.215, 1.337] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_e2_cv | control | control (#318 #330 on g1) | 1.398 | 0.749 | 0.544 [0.527, 0.546] | 13 | - | WIN |  |
| j_g1_cv | control | control (#318 #330 on g1) | 0.888 | 0.881 | 1.018 [0.947, 1.026] | 13 | - | GRAY |  |
| j_g1_df | confounded | #319 #335 | 1.053 | 0.765 | 0.719 [0.630, 0.794] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_l3d_ar | confounded | #319 #335 | 1.246 | 1.744 | 1.405 [1.362, 1.438] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_l3d_cv | control | control (#318 #330 on g1) | 1.152 | 0.664 | 0.570 [0.562, 0.588] | 13 | - | WIN |  |
| j_li_impar | info | #318 #330 | 3.577 | 3.385 | - | - | - | INFO |  |
| j_li_num | control | control | 0.986 | 0.926 | 0.930 [0.911, 0.993] | 14 | - | GRAY |  |
| j_li_par | gating | #324 #334 | 1.596 | 1.250 | 0.779 [0.756, 0.813] | 14 | 1.000 [0.975, 1.026] | WIN |  |
| j_to_arrow_100k | info | control of #331 | 0.156 | 0.167 | - | - | - | INFO |  |
| j_to_arrow_1M | info | control of #331 | 0.818 | 0.800 | - | - | - | INFO |  |
| j_to_columns_100k | info | control of #331 | 0.104 | 0.106 | - | - | - | INFO |  |
| j_to_columns_1M | info | control of #331 | 1.010 | 0.968 | - | - | - | INFO |  |
| j_to_dataframe_100k | info | control of #331 | 0.121 | 0.113 | - | - | - | INFO |  |
| j_to_dataframe_1M | info | control of #331 | 1.021 | 0.999 | - | - | - | INFO |  |
| n_create_batched | gating | #317 #329 | 0.283 | 0.258 | 0.911 [0.907, 0.913] | 14 | 1.001 [0.995, 1.004] | GRAY |  |
| n_create_tx | info | #317 #329 | 0.040 | 0.040 | 0.987 [0.979, 0.996] | 14 | 0.998 [0.993, 1.007] | INFO |  |
| n_e2_ar | confounded | #319 #335 | 3.865 | 0.347 | 0.090 [0.087, 0.090] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_e2_cv | control | control (#318 #330 on g1) | 0.752 | 0.567 | 0.755 [0.749, 0.757] | 14 | - | WIN | ; WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_edge_batched | gating | #317 #329 | 0.455 | 0.424 | 0.930 [0.924, 0.935] | 14 | 0.997 [0.994, 1.001] | GRAY |  |
| n_g1_cv | control | control (#318 #330 on g1) | 0.706 | 0.705 | 0.998 [0.995, 1.001] | 14 | - | NO-CHANGE | ; WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_g1_df | confounded | #319 #335 | 0.796 | 0.590 | 0.741 [0.739, 0.744] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_l3d_ar | confounded | #319 #335 | 5.550 | 0.403 | 0.073 [0.071, 0.074] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_l3d_cv | control | control (#318 #330 on g1) | 0.785 | 0.614 | 0.783 [0.781, 0.784] | 14 | - | WIN | ; WAL flag of the database unreadable on both arms, identical records with use_wal=True passed explicitly: treated as matched (amendment 1, 2026-11-10) |
| n_li_date | gating | #316 #333 | 12.108 | 3.825 | 0.316 [0.314, 0.318] | 14 | 1.001 [0.999, 1.004] | WIN |  |
| n_li_par | gating | #325 | 4.125 | 1.982 | 0.480 [0.478, 0.482] | 14 | 1.001 [0.996, 1.003] | WIN |  |
| n_li_seq | control | control | 1.935 | 1.966 | 1.015 [1.013, 1.021] | 14 | - | NO-CHANGE |  |
| n_to_arrow_100k | info | #331 | 0.215 | 0.152 | - | - | - | INFO |  |
| n_to_arrow_1M | info | #331 | 2.136 | 1.550 | - | - | - | INFO |  |
| n_to_columns_100k | info | #331 | 0.238 | 0.192 | - | - | - | INFO |  |
| n_to_columns_1M | info | #331 | 2.351 | 1.790 | - | - | - | INFO |  |
| n_to_dataframe_100k | info | #331 | 0.214 | 0.194 | - | - | - | INFO |  |
| n_to_dataframe_1M | info | #331 | 2.084 | 1.832 | - | - | - | INFO |  |
| n_update_batched | gating | #317 #329 | 0.591 | 0.560 | 0.947 [0.939, 0.952] | 14 | 0.998 [0.993, 1.003] | GRAY |  |

## WAL records of the vertex figures (read in an untimed probe before the measured calls; route, commit, database WAL flag)

| figure | A | B |
|---|---|---|
| j_e2_ar | graph_batch;use_wal=unset commit_every=unset True | no_graph_batch none True |
| j_e2_cv | graph_batch;use_wal=True commit_every=5000 True | graph_batch;use_wal=True commit_every=5000 True |
| j_g1_cv | graph_batch;use_wal=True commit_every=unset True | graph_batch;use_wal=True commit_every=unset True |
| j_g1_df | graph_batch;use_wal=unset commit_every=unset True | no_graph_batch none True |
| j_l3d_ar | graph_batch;use_wal=unset commit_every=unset True | no_graph_batch none True |
| j_l3d_cv | graph_batch;use_wal=True commit_every=10000 True | graph_batch;use_wal=True commit_every=10000 True |
| n_e2_ar | graph_batch;use_wal=unset commit_every=unset unknown | no_graph_batch none unknown |
| n_e2_cv | graph_batch;use_wal=True commit_every=5000 unknown | graph_batch;use_wal=True commit_every=5000 unknown |
| n_g1_cv | graph_batch;use_wal=True commit_every=unset unknown | graph_batch;use_wal=True commit_every=unset unknown |
| n_g1_df | graph_batch;use_wal=unset commit_every=unset unknown | no_graph_batch none unknown |
| n_l3d_ar | graph_batch;use_wal=unset commit_every=unset unknown | no_graph_batch none unknown |
| n_l3d_cv | graph_batch;use_wal=True commit_every=10000 unknown | graph_batch;use_wal=True commit_every=10000 unknown |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A cgroup anon growth MiB | B cgroup anon growth MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | 510.1 | 651.5 | 1.252 [1.219, 1.323] | 348.6 | 518.5 | 1.452 [1.408, 1.563] | 106.6 | 1122.1 | 10.2 | 107.0 |
| j_e2_cv | 573.8 | 522.9 | 0.936 [0.861, 0.954] | 480.6 | 425.7 | 0.854 [0.829, 0.923] | 1439.9 | 978.5 | 137.3 | 93.3 |
| j_g1_cv | 389.8 | 424.1 | 1.097 [0.983, 1.150] | 343.5 | 376.3 | 1.105 [0.977, 1.168] | 1862.7 | 2171.8 | 177.6 | 207.1 |
| j_g1_df | 510.5 | 453.2 | 0.870 [0.822, 0.967] | 331.9 | 322.7 | 0.920 [0.776, 1.064] | 922.4 | 1285.6 | 88.0 | 122.6 |
| j_l3d_ar | 550.5 | 761.8 | 1.414 [1.335, 1.477] | 468.7 | 678.0 | 1.483 [1.388, 1.556] | 565.4 | 1880.0 | 53.9 | 179.2 |
| j_l3d_cv | 648.6 | 599.7 | 0.943 [0.923, 1.017] | 601.5 | 550.9 | 0.936 [0.914, 1.015] | 985.1 | 833.3 | 94.0 | 79.5 |
| j_li_impar | 1089.1 | 1081.9 | - | 1002.2 | 995.1 | - | 1095.4 | 1091.1 | 513.5 | 511.4 |
| j_li_num | 442.5 | 442.8 | 1.004 [0.964, 1.046] | 392.9 | 387.6 | 1.005 [0.943, 1.062] | 214.0 | 269.7 | 100.3 | 126.4 |
| j_li_par | 701.9 | 632.6 | 0.893 [0.817, 0.991] | 654.9 | 584.4 | 0.883 [0.802, 0.993] | 749.6 | 717.4 | 351.4 | 336.3 |
| j_to_arrow_100k | 546.1 | 496.9 | - | 466.5 | 412.2 | - | 1219.6 | 793.9 | 116.3 | 75.7 |
| j_to_arrow_1M | 855.0 | 845.1 | - | 466.1 | 404.6 | - | 112.1 | 39.9 | 106.9 | 38.0 |
| j_to_columns_100k | 719.3 | 698.6 | - | 637.9 | 615.5 | - | 933.5 | 1558.2 | 89.0 | 148.6 |
| j_to_columns_1M | 786.3 | 936.0 | - | 389.6 | 593.7 | - | -41.9 | -20.3 | -40.0 | -19.5 |
| j_to_dataframe_100k | 680.5 | 683.9 | - | 597.9 | 600.0 | - | 2227.3 | 1556.7 | 212.4 | 148.5 |
| j_to_dataframe_1M | 892.5 | 884.4 | - | 661.8 | 726.1 | - | 217.6 | 310.3 | 207.5 | 296.0 |
| n_create_batched | 158.3 | 157.1 | 0.992 [0.992, 0.993] | 87.5 | 86.8 | 0.992 [0.992, 0.992] | -396.9 | -396.5 | -3.8 | -3.8 |
| n_create_tx | 161.9 | 161.1 | 0.994 [0.993, 0.996] | 91.8 | 92.2 | 1.004 [1.001, 1.005] | -4669.4 | -2826.2 | -2.2 | -1.3 |
| n_e2_ar | 439.7 | 444.1 | 1.005 [0.996, 1.013] | 220.2 | 285.1 | 1.302 [1.283, 1.306] | 195.2 | 690.4 | 18.6 | 65.8 |
| n_e2_cv | 347.7 | 350.6 | 1.009 [1.008, 1.009] | 216.1 | 220.3 | 1.018 [1.013, 1.026] | 692.7 | 686.0 | 66.1 | 65.4 |
| n_edge_batched | 161.8 | 160.5 | 0.993 [0.991, 0.994] | 94.1 | 93.5 | 0.993 [0.991, 0.995] | 398.7 | 403.0 | 3.8 | 3.8 |
| n_g1_cv | 273.0 | 272.7 | 0.999 [0.999, 1.000] | 189.7 | 190.0 | 1.001 [1.001, 1.002] | 1142.6 | 1137.2 | 109.0 | 108.5 |
| n_g1_df | 264.9 | 260.9 | 0.985 [0.984, 0.985] | 143.3 | 156.3 | 1.091 [1.089, 1.091] | 267.9 | 305.6 | 25.6 | 29.1 |
| n_l3d_ar | 459.2 | 456.3 | 0.993 [0.960, 1.012] | 344.3 | 305.6 | 0.891 [0.872, 0.919] | 907.8 | 628.8 | 86.6 | 60.0 |
| n_l3d_cv | 395.5 | 392.9 | 0.994 [0.993, 0.995] | 321.8 | 310.2 | 0.965 [0.963, 0.994] | 866.1 | 844.3 | 82.6 | 80.5 |
| n_li_date | 718.3 | 806.6 | 1.128 [1.121, 1.193] | 436.8 | 608.8 | 1.394 [1.362, 1.403] | 281.1 | 604.0 | 131.6 | 283.1 |
| n_li_par | 313.1 | 281.2 | 0.899 [0.897, 0.905] | 221.2 | 206.1 | 0.935 [0.924, 0.948] | 174.0 | 161.3 | 81.6 | 75.6 |
| n_li_seq | 276.7 | 276.7 | 1.000 [1.000, 1.001] | 194.6 | 194.8 | 1.000 [0.997, 1.001] | 120.4 | 120.0 | 56.4 | 56.3 |
| n_to_arrow_100k | 313.5 | 293.0 | - | 187.9 | 171.7 | - | -79.3 | -152.2 | -7.6 | -14.5 |
| n_to_arrow_1M | 603.4 | 317.4 | - | 200.2 | 172.6 | - | -5.4 | 7.0 | -5.3 | 6.5 |
| n_to_columns_100k | 322.9 | 287.2 | - | 207.9 | 174.1 | - | 34.1 | -70.5 | 3.2 | -6.7 |
| n_to_columns_1M | 626.5 | 383.6 | - | 202.5 | 175.3 | - | -0.0 | -2.1 | -0.0 | -2.0 |
| n_to_dataframe_100k | 292.6 | 287.3 | - | 177.5 | 181.7 | - | 19.7 | 34.9 | 1.9 | 3.3 |
| n_to_dataframe_1M | 646.1 | 398.4 | - | 220.0 | 215.9 | - | -16.6 | 4.7 | -15.8 | 4.5 |
| n_update_batched | 158.0 | 156.7 | 0.992 [0.991, 0.993] | 90.2 | 89.7 | 0.994 [0.992, 0.994] | 281.0 | 304.7 | 2.7 | 2.9 |

## Summary

WIN 7, NO-CHANGE 2, REGRESSION 0, GRAY 5, WEAK 0, INVALID 0, CONFOUNDED 6, ERR 0, INFO 14.

NO-REGRESSION: PASS (gating and control figures only; not a speed claim)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating and control figure has a verdict that is not WEAK or INVALID).**
ok
