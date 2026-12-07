# ab.py score: the released 26.11.1 wheels (A, Z) against the post1 candidate (B), the glue-fix figures

Kept runs: 402 (rounds 0..14); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 3 and 4.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar | confounded | #319 #335 | 1.156 | 1.493 | 1.304 [1.254, 1.371] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_e2_cv | control | control (#318 #330 on g1) | 1.392 | 1.059 | 0.764 [0.744, 0.808] | 14 | - | WIN |  |
| j_g1_cv | control | control (#318 #330 on g1) | 0.859 | 1.123 | 1.307 [1.282, 1.337] | 14 | - | REGRESSION |  |
| j_g1_df | confounded | #319 #335 | 1.064 | 0.765 | 0.735 [0.609, 0.762] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_l3d_ar | confounded | #319 #335 | 1.246 | 1.740 | 1.399 [1.360, 1.414] | 14 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True')] B [('no_graph_batch', 'none', 'True')] |
| j_l3d_cv | control | control (#318 #330 on g1) | 1.154 | 0.711 | 0.614 [0.606, 0.643] | 14 | - | WIN |  |
| j_li_impar | info | #318 #330 | 3.516 | 7.488 | - | - | - | INFO |  |
| j_li_num | control | control | 0.992 | 0.964 | 1.000 [0.925, 1.044] | 14 | - | WEAK | CI [0.925, 1.044] wider than 0.10 x median 1.000 |
| j_li_par | gating | #324 #334 | 1.574 | 1.258 | 0.792 [0.775, 0.815] | 14 | 1.007 [0.994, 1.047] | WIN |  |
| j_to_arrow_100k | info | control of #331 | 0.141 | 0.162 | - | - | - | INFO |  |
| j_to_arrow_1M | info | control of #331 | 0.763 | 0.790 | - | - | - | INFO |  |
| j_to_columns_100k | info | control of #331 | 0.104 | 0.100 | - | - | - | INFO |  |
| j_to_columns_1M | info | control of #331 | 0.992 | 0.987 | - | - | - | INFO |  |
| j_to_dataframe_100k | info | control of #331 | 0.095 | 0.110 | - | - | - | INFO |  |
| j_to_dataframe_1M | info | control of #331 | 1.005 | 0.994 | - | - | - | INFO |  |
| n_create_batched | gating | #317 #329 | 0.283 | 0.254 | 0.898 [0.893, 0.901] | 14 | 0.994 [0.991, 1.001] | GRAY |  |
| n_create_tx | info | #317 #329 | 0.040 | 0.039 | 0.972 [0.967, 0.978] | 14 | 1.001 [0.993, 1.009] | INFO |  |
| n_e2_ar | confounded | #319 #335 | 3.858 | 0.711 | 0.184 [0.182, 0.188] | 13 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_e2_cv | control | control (#318 #330 on g1) | 0.749 | 0.564 | 0.753 [0.750, 0.759] | 14 | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')] |
| n_edge_batched | gating | #317 #329 | 0.455 | 0.421 | 0.921 [0.916, 0.927] | 14 | 0.997 [0.995, 1.002] | GRAY |  |
| n_g1_cv | control | control (#318 #330 on g1) | 0.706 | 0.702 | 0.992 [0.991, 0.998] | 14 | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')] |
| n_g1_df | confounded | #319 #335 | 0.798 | 0.588 | 0.736 [0.734, 0.740] | 13 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_l3d_ar | confounded | #319 #335 | 5.538 | 0.936 | 0.168 [0.166, 0.170] | 13 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'unknown')] B [('no_graph_batch', 'none', 'unknown')] |
| n_l3d_cv | control | control (#318 #330 on g1) | 0.782 | 0.595 | 0.761 [0.759, 0.764] | 14 | - | INVALID | WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=10000', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=10000', 'unknown')] |
| n_li_date | gating | #316 #333 | 12.000 | 3.782 | 0.315 [0.312, 0.319] | 14 | 1.000 [0.985, 1.007] | WIN |  |
| n_li_par | gating | #325 | 4.118 | 1.974 | 0.480 [0.479, 0.482] | 14 | 1.000 [0.997, 1.005] | WIN |  |
| n_li_seq | control | control | 1.941 | 1.947 | 1.007 [0.999, 1.010] | 14 | - | NO-CHANGE |  |
| n_to_arrow_100k | info | #331 | 0.216 | 0.153 | - | - | - | INFO |  |
| n_to_arrow_1M | info | #331 | 2.151 | 1.534 | - | - | - | INFO |  |
| n_to_columns_100k | info | #331 | 0.240 | 0.187 | - | - | - | INFO |  |
| n_to_columns_1M | info | #331 | 2.342 | 1.752 | - | - | - | INFO |  |
| n_to_dataframe_100k | info | #331 | 0.216 | 0.189 | - | - | - | INFO |  |
| n_to_dataframe_1M | info | #331 | 2.101 | 1.811 | - | - | - | INFO |  |
| n_update_batched | gating | #317 #329 | 0.592 | 0.554 | 0.935 [0.931, 0.941] | 14 | 0.996 [0.994, 1.006] | GRAY |  |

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
| j_e2_ar | 504.8 | 663.3 | 1.290 [1.267, 1.336] | 339.2 | 514.3 | 1.481 [1.431, 1.568] | 148.3 | 1401.1 | 14.1 | 133.6 |
| j_e2_cv | 582.0 | 560.0 | 0.948 [0.920, 0.996] | 485.3 | 493.7 | 1.002 [0.982, 1.063] | 1521.8 | 936.7 | 145.1 | 89.3 |
| j_g1_cv | 422.8 | 391.6 | 0.935 [0.875, 1.010] | 374.0 | 343.8 | 0.929 [0.861, 1.014] | 1989.6 | 1797.7 | 189.7 | 171.4 |
| j_g1_df | 483.9 | 444.3 | 0.906 [0.823, 0.980] | 336.7 | 318.0 | 0.986 [0.718, 1.061] | 894.1 | 1275.2 | 85.1 | 121.6 |
| j_l3d_ar | 549.7 | 781.8 | 1.428 [1.373, 1.519] | 465.6 | 698.0 | 1.506 [1.444, 1.616] | 323.4 | 2143.0 | 30.8 | 204.2 |
| j_l3d_cv | 628.7 | 813.5 | 1.300 [1.225, 1.371] | 579.2 | 764.9 | 1.327 [1.245, 1.406] | 801.0 | 1268.6 | 76.4 | 121.0 |
| j_li_impar | 1074.0 | 920.7 | - | 985.1 | 831.9 | - | 943.4 | 775.0 | 442.2 | 363.1 |
| j_li_num | 465.8 | 420.7 | 0.982 [0.880, 1.043] | 411.4 | 372.6 | 0.980 [0.869, 1.051] | 318.7 | 235.8 | 149.4 | 110.5 |
| j_li_par | 686.3 | 635.0 | 0.962 [0.878, 1.024] | 637.1 | 586.8 | 0.954 [0.870, 1.028] | 662.6 | 688.6 | 310.6 | 322.8 |
| j_to_arrow_100k | 504.1 | 518.8 | - | 422.1 | 434.5 | - | 744.9 | 1048.0 | 71.0 | 99.9 |
| j_to_arrow_1M | 824.2 | 841.2 | - | 425.9 | 454.0 | - | 2.3 | 67.9 | 2.2 | 64.7 |
| j_to_columns_100k | 711.8 | 711.0 | - | 628.6 | 628.4 | - | 1633.0 | 680.4 | 155.7 | 64.9 |
| j_to_columns_1M | 802.5 | 869.4 | - | 542.7 | 421.8 | - | 168.8 | -147.8 | 160.8 | -141.0 |
| j_to_dataframe_100k | 683.4 | 686.8 | - | 599.1 | 602.7 | - | 67.3 | 1294.9 | 6.4 | 123.5 |
| j_to_dataframe_1M | 864.2 | 884.6 | - | 685.5 | 638.3 | - | 208.0 | 178.6 | 198.3 | 170.3 |
| n_create_batched | 171.2 | 158.1 | 0.923 [0.920, 0.924] | 87.5 | 86.8 | 0.992 [0.992, 0.992] | -396.9 | -396.9 | -3.8 | -3.8 |
| n_create_tx | 175.0 | 162.1 | 0.926 [0.925, 0.929] | 91.8 | 92.2 | 1.004 [1.001, 1.005] | -4800.5 | -2826.2 | -2.3 | -1.3 |
| n_e2_ar | 457.7 | 476.7 | 1.046 [1.035, 1.063] | 220.5 | 291.7 | 1.312 [1.303, 1.340] | 307.3 | 722.4 | 29.3 | 68.9 |
| n_e2_cv | 360.9 | 352.1 | 0.975 [0.974, 0.976] | 216.1 | 225.4 | 1.039 [1.038, 1.045] | 692.5 | 734.3 | 66.0 | 70.0 |
| n_edge_batched | 174.8 | 161.4 | 0.923 [0.922, 0.925] | 94.3 | 93.6 | 0.993 [0.991, 0.994] | 400.6 | 403.5 | 3.8 | 3.8 |
| n_g1_cv | 286.6 | 273.8 | 0.955 [0.953, 0.956] | 189.7 | 191.1 | 1.007 [1.007, 1.008] | 1142.6 | 1140.6 | 109.0 | 108.8 |
| n_g1_df | 278.9 | 261.7 | 0.938 [0.937, 0.939] | 143.3 | 156.2 | 1.090 [1.090, 1.090] | 267.9 | 305.4 | 25.4 | 29.1 |
| n_l3d_ar | 471.5 | 483.6 | 1.025 [1.010, 1.053] | 343.6 | 316.7 | 0.929 [0.917, 0.953] | 896.5 | 744.8 | 85.5 | 71.0 |
| n_l3d_cv | 408.7 | 389.1 | 0.953 [0.949, 0.958] | 321.7 | 314.7 | 0.979 [0.976, 0.983] | 865.5 | 995.2 | 82.5 | 94.9 |
| n_li_date | 691.7 | 808.0 | 1.163 [1.104, 1.224] | 452.2 | 609.9 | 1.365 [1.304, 1.404] | 269.3 | 606.4 | 126.1 | 284.3 |
| n_li_par | 324.1 | 282.1 | 0.873 [0.864, 0.880] | 220.2 | 206.4 | 0.937 [0.932, 0.952] | 172.7 | 161.1 | 80.9 | 75.5 |
| n_li_seq | 289.8 | 277.2 | 0.957 [0.955, 0.957] | 194.6 | 194.9 | 1.002 [1.001, 1.005] | 120.7 | 120.2 | 56.6 | 56.3 |
| n_to_arrow_100k | 327.3 | 294.2 | - | 188.2 | 171.7 | - | -84.1 | -152.4 | -8.0 | -14.5 |
| n_to_arrow_1M | 619.3 | 318.3 | - | 201.7 | 178.0 | - | -2.7 | 12.7 | -2.7 | 12.0 |
| n_to_columns_100k | 338.7 | 286.0 | - | 210.9 | 175.1 | - | 40.6 | -29.7 | 3.9 | -2.8 |
| n_to_columns_1M | 641.5 | 384.7 | - | 203.7 | 177.1 | - | 1.2 | -2.4 | 1.2 | -2.3 |
| n_to_dataframe_100k | 306.9 | 290.9 | - | 177.8 | 180.6 | - | 16.6 | -16.2 | 1.6 | -1.5 |
| n_to_dataframe_1M | 661.5 | 403.0 | - | 220.8 | 218.2 | - | -17.7 | 5.9 | -16.8 | 5.6 |
| n_update_batched | 170.9 | 157.6 | 0.923 [0.919, 0.925] | 90.3 | 89.7 | 0.993 [0.992, 0.995] | 295.1 | 305.2 | 2.8 | 2.9 |

## Summary

WIN 5, NO-CHANGE 1, REGRESSION 1, GRAY 3, WEAK 1, INVALID 3, CONFOUNDED 6, ERR 0, INFO 14.

NO-REGRESSION: FAIL (j_li_num, n_e2_cv, n_g1_cv, n_l3d_cv) (gating and control figures only; not a speed claim)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (4 item(s); first: j_li_num: WEAK CI [0.925, 1.044] wider than 0.10 x median 1.000; n_e2_cv: INVALID WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=5000', 'unknown')]; n_g1_cv: INVALID WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=unset', 'unknown')]; n_l3d_cv: INVALID WAL record differs or is unknown on a WAL-matched control: A [('graph_batch;use_wal=True', 'commit_every=10000', 'unknown')] B [('graph_batch;use_wal=True', 'commit_every=10000', 'unknown')]), not reportable until rerun.**
WEAK 4
