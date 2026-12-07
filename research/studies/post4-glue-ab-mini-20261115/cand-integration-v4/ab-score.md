# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 792 (rounds 0..11); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:0423735a383b

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 365.2 | 419.8 | 304.8 | 1.156 [0.894, 1.453] | 11 | 0.875 [0.726, 1.018] | WEAK | CI [0.894, 1.453] wider than 0.10 x median 1.156; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 194650.3 | 133515.6 | 195213.7 | 0.688 [0.678, 0.736] | 11 | 1.000 [0.975, 1.019] | IMPROVED |  |
| j_col_lf_to_columns_100 | target | #394 | 292.1 | 278.7 | 324.1 | 0.944 [0.712, 1.610] | 11 | 1.064 [0.672, 1.346] | WEAK | CI [0.712, 1.610] wider than 0.10 x median 0.944; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 184710.0 | 252485.1 | 188084.5 | 1.343 [1.281, 1.469] | 11 | 1.031 [0.946, 1.102] | WEAK | CI [1.281, 1.469] wider than 0.10 x median 1.343; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_dataframe_100k | target | #394 | 185121.2 | 206147.0 | 188058.7 | 1.124 [1.055, 1.143] | 11 | 1.002 [0.989, 1.033] | REGRESSION |  |
| j_col_li_to_arrow_100 | target | #394 | 552.7 | 657.5 | 693.5 | 1.034 [0.922, 1.273] | 11 | 1.107 [0.931, 1.428] | WEAK | CI [0.922, 1.273] wider than 0.10 x median 1.034; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 230246.3 | 148245.2 | 238292.6 | 0.654 [0.600, 0.739] | 11 | 0.989 [0.936, 1.064] | WEAK | CI [0.600, 0.739] wider than 0.10 x median 0.654; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 219267.5 | 134267.4 | 221531.2 | 0.612 [0.602, 0.615] | 11 | 1.004 [0.997, 1.043] | IMPROVED |  |
| j_col_li_to_columns_100 | target | #394 | 477.3 | 677.1 | 445.6 | 1.519 [1.167, 1.724] | 11 | 0.966 [0.785, 1.029] | WEAK | CI [1.167, 1.724] wider than 0.10 x median 1.519; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 246089.1 | 297630.3 | 281117.8 | 1.181 [0.999, 1.267] | 11 | 1.072 [0.780, 1.272] | WEAK | CI [0.999, 1.267] wider than 0.10 x median 1.181; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 203690.6 | 215237.4 | 204813.2 | 1.058 [1.040, 1.074] | 11 | 1.000 [0.986, 1.026] | REGRESSION |  |
| j_col_li_to_dataframe_100k | target | #394 | 202942.0 | 227538.9 | 205376.4 | 1.098 [1.089, 1.179] | 11 | 1.029 [0.985, 1.044] | REGRESSION |  |
| j_col_map_to_arrow_100 | control | #394 | 277.7 | 438.9 | 282.5 | 1.595 [1.093, 2.350] | 11 | 1.006 [0.957, 1.116] | WEAK | CI [1.093, 2.350] wider than 0.10 x median 1.595 |
| j_col_map_to_arrow_100k | control | #394 | 194825.5 | 209552.5 | 190383.4 | 1.050 [0.991, 1.110] | 11 | 0.973 [0.940, 1.011] | WEAK | CI [0.991, 1.110] wider than 0.10 x median 1.050 |
| j_col_map_to_columns_100 | control | #394 | 345.8 | 489.5 | 321.2 | 1.481 [1.151, 1.838] | 11 | 0.908 [0.732, 1.177] | WEAK | CI [1.151, 1.838] wider than 0.10 x median 1.481 |
| j_col_map_to_columns_100k | control | #394 | 178810.6 | 242008.4 | 179007.9 | 1.371 [1.163, 1.522] | 11 | 0.996 [0.967, 1.015] | WEAK | CI [1.163, 1.522] wider than 0.10 x median 1.371 |
| j_col_rid_to_arrow_100 | target | #394 | 974.7 | 675.9 | 1012.9 | 0.714 [0.546, 0.907] | 11 | 0.957 [0.925, 1.215] | WEAK | CI [0.546, 0.907] wider than 0.10 x median 0.714; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 368945.4 | 154683.0 | 369524.2 | 0.428 [0.368, 0.472] | 11 | 0.997 [0.973, 1.034] | WEAK | CI [0.368, 0.472] wider than 0.10 x median 0.428 |
| j_col_rid_to_columns_100 | target | #394 | 1176.5 | 1136.7 | 1186.2 | 1.006 [0.922, 1.052] | 11 | 1.004 [0.930, 1.131] | WEAK | CI [0.922, 1.052] wider than 0.10 x median 1.006; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 403633.3 | 374799.3 | 421002.6 | 0.904 [0.868, 0.995] | 11 | 1.032 [0.942, 1.109] | WEAK | CI [0.868, 0.995] wider than 0.10 x median 0.904; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 318656.7 | 277390.2 | 317554.1 | 0.871 [0.839, 0.896] | 11 | 1.000 [0.978, 1.041] | IMPROVED |  |
| j_ctl_point | control | control | 40.119 | 38.024 | 42.011 | 0.996 [0.880, 1.059] | 11 | 1.046 [0.963, 1.158] | WEAK | CI [0.880, 1.059] wider than 0.10 x median 0.996 |
| j_e2_create_vertices | guard | GUARD | 50.793 | 45.236 | 48.888 | 0.893 [0.804, 0.929] | 10 | 0.923 [0.884, 0.998] | WEAK | CI [0.804, 0.929] wider than 0.10 x median 0.893; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_float_arrays | guard | GUARD | 3.091 | 3.073 | 3.045 | 0.998 [0.983, 1.034] | 10 | 1.000 [0.978, 1.048] | UNRESOLVED |  |
| j_e2_hybrid_op | guard | GUARD | 2508.9 | 2633.5 | 2537.3 | 1.037 [0.961, 1.112] | 10 | 1.013 [0.972, 1.105] | WEAK | CI [0.961, 1.112] wider than 0.10 x median 1.037; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_new_edges | control | GUARD | 9.178 | 9.755 | 8.247 | 1.030 [0.936, 1.216] | 10 | 0.921 [0.849, 1.036] | WEAK | CI [0.936, 1.216] wider than 0.10 x median 1.030 |
| j_gb_ctl_count | control | control of #391 | 5.463 | 5.634 | 5.759 | 1.029 [0.960, 1.062] | 11 | 1.062 [0.906, 1.070] | UNRESOLVED |  |
| j_gb_ctl_nested | control | control of #391 | 17.754 | 29.793 | 21.246 | 1.407 [1.317, 1.769] | 11 | 1.073 [0.980, 1.225] | WEAK | CI [1.317, 1.769] wider than 0.10 x median 1.407 |
| j_gb_e_1 | target | #391 | 17.557 | 31.964 | 18.809 | 1.832 [1.775, 1.927] | 11 | 1.131 [0.978, 1.197] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 3.840 | 2.165 | 4.076 | 0.573 [0.528, 0.720] | 11 | 1.117 [0.862, 1.201] | WEAK | CI [0.528, 0.720] wider than 0.10 x median 0.573; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 470.5 | 531.7 | 477.0 | 1.123 [1.092, 1.227] | 11 | 1.011 [0.992, 1.087] | WEAK | CI [1.092, 1.227] wider than 0.10 x median 1.123 |
| j_gb_v_100 | target | #391 | 18.011 | 14.539 | 17.565 | 0.827 [0.760, 0.853] | 11 | 1.088 [0.842, 1.162] | WEAK | CI [0.760, 0.853] wider than 0.10 x median 0.827; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100k | target | #391 | 10.206 | 7.132 | 10.425 | 0.679 [0.624, 0.845] | 11 | 1.023 [0.885, 1.197] | WEAK | CI [0.624, 0.845] wider than 0.10 x median 0.679; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 12.268 | 10.971 | 12.224 | 0.951 [0.887, 1.063] | 11 | 1.084 [0.886, 1.231] | WEAK | CI [0.887, 1.063] wider than 0.10 x median 0.951; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 7.604 | 6.180 | 7.338 | 0.814 [0.780, 0.893] | 11 | 0.992 [0.794, 1.171] | WEAK | CI [0.780, 0.893] wider than 0.10 x median 0.814; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_ctl_decimal_10k | control | control of #392 | 4.712 | 5.799 | 4.317 | 1.244 [1.220, 1.438] | 11 | 0.925 [0.892, 1.138] | WEAK | CI [1.220, 1.438] wider than 0.10 x median 1.244 |
| j_im_narrow_1 | target | #392 | 396.2 | 404.0 | 386.7 | 1.008 [0.990, 1.026] | 11 | 0.985 [0.952, 1.011] | SAME |  |
| j_im_narrow_100 | target | #392 | 14.841 | 10.941 | 14.547 | 0.748 [0.689, 0.852] | 11 | 1.035 [0.940, 1.111] | WEAK | CI [0.689, 0.852] wider than 0.10 x median 0.748; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100k | target | #392 | 4.592 | 2.930 | 5.150 | 0.691 [0.602, 0.739] | 11 | 1.066 [1.000, 1.260] | WEAK | CI [0.602, 0.739] wider than 0.10 x median 0.691; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_10k | target | #392 | 8.065 | 5.007 | 7.925 | 0.626 [0.493, 0.677] | 11 | 0.917 [0.853, 1.131] | WEAK | CI [0.493, 0.677] wider than 0.10 x median 0.626; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_par_100k | target | #392 | 6.367 | 5.289 | 6.366 | 0.850 [0.781, 0.865] | 11 | 1.032 [0.946, 1.113] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100 | target | #392 | 25.556 | 10.842 | 26.623 | 0.431 [0.393, 0.459] | 11 | 1.044 [0.922, 1.113] | WEAK | CI [0.393, 0.459] wider than 0.10 x median 0.431; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100k | target | #392 | 14.324 | 5.011 | 14.035 | 0.342 [0.328, 0.353] | 11 | 1.016 [0.941, 1.034] | IMPROVED |  |
| j_im_wide_10k | target | #392 | 15.791 | 5.220 | 15.505 | 0.324 [0.285, 0.363] | 11 | 0.947 [0.883, 1.202] | WEAK | CI [0.285, 0.363] wider than 0.10 x median 0.324; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_widenull_10k | target | #392 | 15.927 | 7.795 | 16.831 | 0.487 [0.452, 0.531] | 11 | 1.026 [0.948, 1.149] | WEAK | CI [0.452, 0.531] wider than 0.10 x median 0.487; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_delete | guard | GUARD | 304.8 | 285.1 | 282.9 | 0.909 [0.836, 1.084] | 11 | 0.972 [0.850, 1.107] | WEAK | CI [0.836, 1.084] wider than 0.10 x median 0.909; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 108.1 | 117.3 | 101.4 | 1.143 [1.087, 1.167] | 11 | 0.912 [0.840, 1.160] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 31.144 | 32.022 | 30.884 | 0.998 [0.845, 1.186] | 11 | 1.028 [0.811, 1.146] | WEAK | CI [0.845, 1.186] wider than 0.10 x median 0.998; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 135.2 | 130.2 | 125.8 | 0.893 [0.832, 0.937] | 11 | 0.966 [0.824, 1.083] | WEAK | CI [0.832, 0.937] wider than 0.10 x median 0.893; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 8.568 | 8.428 | 8.381 | 1.001 [0.922, 1.017] | 11 | 0.951 [0.892, 1.006] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 515.1 | 511.3 | 480.1 | 1.019 [0.954, 1.080] | 11 | 0.897 [0.834, 1.174] | WEAK | CI [0.954, 1.080] wider than 0.10 x median 1.019; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 15.731 | 12.699 | 15.420 | 0.812 [0.776, 0.825] | 11 | 0.978 [0.906, 1.046] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_payment | guard | GUARD | 269.3 | 266.5 | 267.4 | 1.015 [0.861, 1.079] | 11 | 0.917 [0.810, 1.101] | WEAK | CI [0.861, 1.079] wider than 0.10 x median 1.015; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 32.789 | 27.929 | 30.848 | 0.882 [0.802, 0.953] | 11 | 0.985 [0.860, 1.022] | WEAK | CI [0.802, 0.953] wider than 0.10 x median 0.882; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 922.7 | 996.9 | 949.3 | 1.081 [1.022, 1.207] | 11 | 1.081 [1.011, 1.150] | WEAK | CI [1.022, 1.207] wider than 0.10 x median 1.081; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 9.547 | 8.469 | 9.546 | 0.906 [0.869, 0.939] | 11 | 1.021 [0.976, 1.060] | FASTER | guard: no claim |
| j_l2_new_edges | guard | GUARD | 3.510 | 2.101 | 3.536 | 0.633 [0.494, 0.724] | 11 | 1.039 [0.922, 1.088] | WEAK | CI [0.494, 0.724] wider than 0.10 x median 0.633; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 219.9 | 239.2 | 290.9 | 1.105 [0.917, 1.302] | 11 | 1.323 [0.976, 1.845] | WEAK | CI [0.917, 1.302] wider than 0.10 x median 1.105; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 103.9 | 107.2 | 104.2 | 1.059 [0.873, 1.081] | 11 | 0.955 [0.628, 1.387] | WEAK | CI [0.873, 1.081] wider than 0.10 x median 1.059; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 248.7 | 251.4 | 237.5 | 1.007 [0.866, 1.205] | 11 | 0.927 [0.810, 1.108] | WEAK | CI [0.866, 1.205] wider than 0.10 x median 1.007; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 973.7 | 1001.0 | 971.5 | 1.016 [0.938, 1.114] | 11 | 1.008 [0.871, 1.069] | WEAK | CI [0.938, 1.114] wider than 0.10 x median 1.016; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 47.238 | 43.550 | 48.038 | 0.932 [0.906, 0.951] | 10 | 1.024 [0.975, 1.073] | FASTER | guard: no claim |
| j_l3_delete | guard | GUARD | 81.639 | 76.609 | 77.814 | 0.933 [0.847, 1.031] | 10 | 0.968 [0.822, 1.411] | WEAK | CI [0.847, 1.031] wider than 0.10 x median 0.933; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 53.840 | 54.641 | 56.028 | 0.987 [0.847, 1.104] | 10 | 1.028 [0.917, 1.075] | WEAK | CI [0.847, 1.104] wider than 0.10 x median 0.987; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 1084.4 | 1077.9 | 1176.7 | 1.050 [0.937, 1.096] | 10 | 1.058 [0.997, 1.174] | WEAK | CI [0.937, 1.096] wider than 0.10 x median 1.050; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 2.759 | 2.314 | 2.291 | 0.969 [0.789, 1.121] | 11 | 0.964 [0.729, 1.041] | WEAK | CI [0.789, 1.121] wider than 0.10 x median 0.969 |
| j_ne_np_1 | target | #396 | 520.7 | 610.8 | 559.2 | 1.180 [0.894, 1.314] | 11 | 1.154 [0.944, 1.206] | WEAK | CI [0.894, 1.314] wider than 0.10 x median 1.180; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_100 | target | #396 | 39.379 | 29.943 | 39.422 | 0.762 [0.701, 0.872] | 11 | 0.928 [0.918, 1.052] | WEAK | CI [0.701, 0.872] wider than 0.10 x median 0.762; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_10k | target | #396 | 26.709 | 16.934 | 26.428 | 0.658 [0.599, 0.702] | 11 | 1.008 [0.929, 1.085] | WEAK | CI [0.599, 0.702] wider than 0.10 x median 0.658; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_1 | target | #396 | 355.3 | 328.8 | 315.8 | 0.943 [0.740, 1.144] | 11 | 0.882 [0.736, 1.185] | WEAK | CI [0.740, 1.144] wider than 0.10 x median 0.943; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_100 | target | #396 | 36.377 | 32.447 | 37.326 | 0.881 [0.761, 0.914] | 11 | 0.989 [0.913, 1.068] | WEAK | CI [0.761, 0.914] wider than 0.10 x median 0.881; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_10k | target | #396 | 30.219 | 21.738 | 29.767 | 0.747 [0.660, 0.774] | 11 | 0.972 [0.909, 1.033] | WEAK | CI [0.660, 0.774] wider than 0.10 x median 0.747; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 6.415 | 6.420 | 6.332 | 1.010 [0.973, 1.016] | 11 | 0.986 [0.979, 1.003] | SAME |  |
| j_rid_doc_1 | target | #395 | 11.882 | 8.305 | 12.008 | 0.698 [0.671, 0.711] | 11 | 1.010 [0.993, 1.028] | IMPROVED |  |
| j_rid_doc_100 | target | #395 | 9.318 | 5.850 | 9.461 | 0.613 [0.595, 0.647] | 11 | 1.009 [0.998, 1.021] | IMPROVED |  |
| j_rid_doc_100k | target | #395 | 9.386 | 5.569 | 9.380 | 0.594 [0.584, 0.637] | 11 | 0.996 [0.980, 0.997] | IMPROVED |  |
| j_rid_docobj_100k | target | #395 | 2.124 | 2.147 | 2.140 | 0.999 [0.993, 1.022] | 11 | 1.009 [0.985, 1.017] | PATH-FAIL | probe of arm B: expected j:ReaderCalls.documentRid, never called |
| j_rid_edge_1 | target | #395 | 14.294 | 10.652 | 14.055 | 0.745 [0.721, 0.757] | 11 | 0.982 [0.962, 1.028] | IMPROVED |  |
| j_rid_edge_100 | target | #395 | 9.346 | 5.561 | 9.378 | 0.595 [0.586, 0.602] | 11 | 1.008 [0.990, 1.017] | IMPROVED |  |
| j_rid_edge_100k | target | #395 | 9.452 | 5.611 | 9.401 | 0.592 [0.587, 0.635] | 11 | 0.994 [0.989, 1.039] | IMPROVED |  |
| j_rid_edge_get_100k | target | #395 | 8.346 | 6.113 | 8.365 | 0.718 [0.711, 0.745] | 11 | 1.001 [0.983, 1.036] | IMPROVED |  |
| j_rid_element_get_100k | target | #395 | 8.777 | 6.531 | 8.814 | 0.744 [0.727, 0.753] | 11 | 1.010 [0.989, 1.014] | IMPROVED |  |
| j_rid_vertex_1 | target | #395 | 21.886 | 15.760 | 22.238 | 0.823 [0.609, 0.899] | 11 | 1.016 [0.854, 1.409] | WEAK | CI [0.609, 0.899] wider than 0.10 x median 0.823; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 9.713 | 6.071 | 9.610 | 0.619 [0.609, 0.639] | 11 | 0.995 [0.959, 1.020] | IMPROVED |  |
| j_rid_vertex_100k | target | #395 | 9.354 | 5.536 | 9.344 | 0.591 [0.585, 0.605] | 11 | 0.997 [0.989, 1.005] | IMPROVED |  |
| j_rid_vertex_get_100k | target | #395 | 8.366 | 6.040 | 8.375 | 0.726 [0.700, 0.770] | 11 | 1.007 [0.979, 1.021] | IMPROVED |  |
| j_sv_off | guard | GUARD | 12.250 | 12.471 | 12.543 | 1.065 [0.950, 1.154] | 11 | 0.990 [0.894, 1.126] | WEAK | CI [0.950, 1.154] wider than 0.10 x median 1.065; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_on | guard | GUARD | 92.769 | 88.118 | 85.914 | 0.944 [0.720, 1.165] | 11 | 0.921 [0.710, 0.987] | WEAK | CI [0.720, 1.165] wider than 0.10 x median 0.944; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 16.467 | 17.326 | 16.349 | 1.062 [1.047, 1.079] | 11 | 0.999 [0.984, 1.009] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_1 | control | #393 | 138.4 | 121.7 | 134.7 | 0.899 [0.864, 0.933] | 11 | 0.983 [0.929, 1.035] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_100 | target | #393 | 16.542 | 17.595 | 16.498 | 1.071 [1.046, 1.080] | 11 | 1.002 [0.988, 1.005] | REGRESSION |  |
| n_async_nar_100k | target | #393 | 16.491 | 2.547 | 16.460 | 0.155 [0.154, 0.156] | 11 | 0.999 [0.996, 1.012] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 16.758 | 5.447 | 16.639 | 0.327 [0.323, 0.328] | 11 | 0.997 [0.985, 1.013] | IMPROVED |  |
| n_async_nar_cb_100k | target | #393 | 46.238 | 27.286 | 46.233 | 0.591 [0.584, 0.595] | 11 | 1.004 [0.983, 1.012] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 39.382 | 22.114 | 39.321 | 0.564 [0.556, 0.575] | 11 | 1.003 [0.984, 1.016] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 21.560 | 4.575 | 21.696 | 0.212 [0.209, 0.217] | 11 | 1.008 [0.999, 1.018] | IMPROVED |  |
| n_col_lf_to_arrow_100 | target | #394 | 114.7 | 113.4 | 115.4 | 0.990 [0.972, 0.996] | 11 | 0.991 [0.987, 1.019] | SAME |  |
| n_col_lf_to_arrow_100k | target | #394 | 349439.6 | 266907.6 | 349972.2 | 0.764 [0.761, 0.765] | 11 | 1.001 [0.997, 1.003] | IMPROVED |  |
| n_col_lf_to_columns_100 | target | #394 | 57.538 | 56.417 | 58.041 | 0.976 [0.972, 0.988] | 11 | 1.012 [0.997, 1.035] | SAME |  |
| n_col_lf_to_columns_100k | target | #394 | 332927.1 | 326159.3 | 333020.3 | 0.980 [0.978, 0.983] | 11 | 1.000 [0.998, 1.004] | SAME |  |
| n_col_lf_to_dataframe_100k | target | #394 | 340301.6 | 331210.4 | 340640.3 | 0.977 [0.969, 0.979] | 11 | 1.000 [0.997, 1.005] | UNRESOLVED |  |
| n_col_li_to_arrow_100 | target | #394 | 128.7 | 128.4 | 128.0 | 0.996 [0.988, 1.010] | 11 | 0.998 [0.989, 1.029] | SAME |  |
| n_col_li_to_arrow_100k | target | #394 | 373658.9 | 266631.6 | 374687.6 | 0.713 [0.712, 0.716] | 11 | 1.002 [0.999, 1.007] | IMPROVED |  |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 370134.9 | 262250.1 | 370327.7 | 0.707 [0.706, 0.709] | 11 | 1.000 [0.998, 1.004] | IMPROVED |  |
| n_col_li_to_columns_100 | target | #394 | 55.121 | 55.535 | 54.474 | 1.008 [1.002, 1.032] | 11 | 1.002 [0.977, 1.020] | UNRESOLVED |  |
| n_col_li_to_columns_100k | target | #394 | 348956.1 | 331141.3 | 349306.5 | 0.950 [0.948, 0.955] | 11 | 1.001 [0.998, 1.004] | IMPROVED |  |
| n_col_li_to_columns_100k_bs10k | target | #394 | 348684.5 | 334947.0 | 348539.4 | 0.960 [0.956, 0.964] | 11 | 1.000 [0.997, 1.004] | IMPROVED |  |
| n_col_li_to_dataframe_100k | target | #394 | 356122.0 | 342991.9 | 356162.4 | 0.964 [0.957, 0.969] | 11 | 1.001 [0.996, 1.002] | IMPROVED |  |
| n_col_map_to_arrow_100 | control | #394 | 112.6 | 112.0 | 113.1 | 0.993 [0.982, 1.005] | 11 | 1.005 [0.987, 1.010] | SAME |  |
| n_col_map_to_arrow_100k | control | #394 | 353688.1 | 333520.8 | 353013.8 | 0.971 [0.941, 0.995] | 11 | 1.000 [0.995, 1.004] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_columns_100 | control | #394 | 55.055 | 54.787 | 55.178 | 0.992 [0.985, 1.006] | 11 | 1.007 [0.986, 1.018] | SAME |  |
| n_col_map_to_columns_100k | control | #394 | 342692.8 | 333541.7 | 329452.1 | 0.975 [0.954, 1.006] | 11 | 0.968 [0.959, 0.999] | UNRESOLVED |  |
| n_col_rid_to_arrow_100 | target | #394 | 112.6 | 113.8 | 112.4 | 1.015 [1.001, 1.027] | 11 | 0.999 [0.992, 1.016] | SAME |  |
| n_col_rid_to_arrow_100k | target | #394 | 333528.2 | 242066.2 | 334068.3 | 0.725 [0.723, 0.726] | 11 | 1.001 [0.998, 1.002] | IMPROVED |  |
| n_col_rid_to_columns_100 | target | #394 | 54.017 | 54.476 | 53.966 | 1.008 [0.999, 1.026] | 11 | 0.999 [0.992, 1.015] | SAME |  |
| n_col_rid_to_columns_100k | target | #394 | 314630.2 | 281850.7 | 315398.4 | 0.896 [0.891, 0.901] | 11 | 1.003 [0.998, 1.006] | IMPROVED |  |
| n_col_rid_to_dataframe_100k | target | #394 | 358046.3 | 307530.0 | 358167.0 | 0.861 [0.853, 0.867] | 11 | 1.001 [0.992, 1.010] | IMPROVED |  |
| n_count_1 | control | #389 | 1.366 | 0.497 | 1.361 | 0.364 [0.355, 0.373] | 11 | 0.984 [0.974, 1.003] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100 | control | #389 | 32.317 | 3.327 | 32.262 | 0.103 [0.101, 0.105] | 11 | 0.996 [0.991, 1.005] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100k | target | #389 | 321796.5 | 186443.7 | 321970.1 | 0.579 [0.577, 0.583] | 11 | 1.000 [0.998, 1.003] | IMPROVED |  |
| n_e2_create_vertices | guard | GUARD | 12.080 | 11.759 | 12.070 | 0.973 [0.971, 0.976] | 11 | 0.999 [0.998, 1.002] | SAME |  |
| n_e2_float_arrays | guard | GUARD | 1.833 | 1.839 | 1.830 | 0.999 [0.969, 1.012] | 11 | 0.998 [0.959, 1.013] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 1078.2 | 1070.1 | 1079.3 | 0.991 [0.989, 1.045] | 11 | 1.002 [0.998, 1.005] | UNRESOLVED |  |
| n_e2_new_edges | control | GUARD | 2.328 | 2.338 | 2.340 | 1.003 [1.001, 1.008] | 11 | 1.005 [1.001, 1.010] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_count | control | control of #390 | 1.821 | 1.799 | 1.818 | 0.988 [0.980, 0.995] | 11 | 0.999 [0.995, 1.001] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_ctl_nested | control | control of #390 | 5.794 | 5.548 | 5.821 | 0.955 [0.941, 0.958] | 11 | 0.998 [0.986, 1.024] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 16.522 | 16.531 | 16.612 | 1.002 [0.993, 1.013] | 11 | 1.012 [1.003, 1.023] | SAME |  |
| n_gb_e_100 | control | #390 does not touch new_edges | 2.073 | 2.073 | 2.067 | 1.002 [0.994, 1.004] | 11 | 0.998 [0.994, 1.004] | SAME |  |
| n_gb_v_1 | target | #390 | 94.918 | 85.321 | 96.533 | 0.899 [0.882, 0.913] | 11 | 1.006 [0.992, 1.019] | IMPROVED |  |
| n_gb_v_100 | target | #390 | 6.233 | 5.652 | 6.230 | 0.908 [0.905, 0.910] | 11 | 1.000 [0.991, 1.005] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 5.580 | 4.185 | 5.576 | 0.750 [0.748, 0.752] | 11 | 1.000 [0.997, 1.001] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 6.848 | 5.816 | 6.828 | 0.853 [0.846, 0.861] | 11 | 0.997 [0.985, 1.005] | IMPROVED |  |
| n_gb_vec_100k | target | #390 | 5.468 | 5.254 | 5.456 | 0.961 [0.957, 0.966] | 11 | 0.998 [0.994, 1.004] | IMPROVED |  |
| n_gb_veclist_100k | target | #390 | 54.909 | 6.509 | 54.872 | 0.118 [0.118, 0.119] | 11 | 1.000 [0.996, 1.003] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 187.0 | 184.8 | 186.8 | 0.989 [0.985, 1.011] | 11 | 0.999 [0.977, 1.010] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 94.441 | 78.826 | 92.205 | 0.835 [0.821, 0.881] | 11 | 1.001 [0.933, 1.047] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_read | guard | GUARD | 25.853 | 25.682 | 25.814 | 0.991 [0.986, 1.005] | 11 | 0.999 [0.990, 1.013] | SAME |  |
| n_l1_crud_update | guard | GUARD | 73.939 | 71.051 | 73.809 | 0.961 [0.955, 0.966] | 11 | 0.997 [0.992, 1.010] | FASTER | guard: no claim |
| n_l1_li_load | guard | GUARD | 6.102 | 5.925 | 6.102 | 0.974 [0.964, 0.990] | 11 | 0.999 [0.985, 1.018] | UNRESOLVED |  |
| n_l1_new_order | guard | GUARD | 214.3 | 209.8 | 214.6 | 0.978 [0.975, 0.989] | 11 | 1.002 [0.992, 1.007] | SAME |  |
| n_l1_part_load | guard | GUARD | 9.324 | 9.318 | 9.323 | 0.999 [0.998, 1.001] | 11 | 1.000 [0.997, 1.001] | SAME |  |
| n_l1_payment | guard | GUARD | 171.1 | 167.8 | 171.6 | 0.984 [0.972, 0.988] | 11 | 1.003 [0.995, 1.005] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 8.563 | 7.184 | 8.580 | 0.839 [0.834, 0.842] | 11 | 0.999 [0.998, 1.002] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 817.3 | 817.7 | 816.4 | 0.998 [0.995, 1.003] | 11 | 0.997 [0.993, 1.003] | SAME |  |
| n_l2_load_total | guard | GUARD | 5.846 | 5.648 | 5.849 | 0.965 [0.964, 0.967] | 11 | 1.001 [0.999, 1.006] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 2.183 | 2.198 | 2.186 | 1.006 [1.004, 1.013] | 11 | 1.000 [0.998, 1.003] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 49.154 | 38.593 | 49.212 | 0.784 [0.781, 0.790] | 11 | 1.000 [0.986, 1.017] | FASTER | guard: no claim |
| n_l2_read_point | guard | GUARD | 24.034 | 29.600 | 23.987 | 1.230 [1.218, 1.245] | 11 | 0.997 [0.989, 1.010] | REGRESSION |  |
| n_l2_update | guard | GUARD | 87.364 | 86.330 | 87.192 | 0.988 [0.984, 0.996] | 11 | 1.000 [0.989, 1.016] | SAME |  |
| n_l2_write | guard | GUARD | 617.6 | 600.4 | 617.6 | 0.972 [0.969, 0.974] | 11 | 0.995 [0.991, 1.003] | UNRESOLVED |  |
| n_l3_create_vertices | guard | GUARD | 13.751 | 13.706 | 13.764 | 0.995 [0.992, 1.000] | 11 | 1.004 [0.992, 1.009] | SAME |  |
| n_l3_delete | guard | GUARD | 62.622 | 64.133 | 62.713 | 1.024 [1.019, 1.027] | 11 | 1.002 [0.999, 1.006] | SAME |  |
| n_l3_insert | guard | GUARD | 37.713 | 38.225 | 37.693 | 1.014 [0.999, 1.019] | 11 | 1.001 [0.985, 1.004] | SAME |  |
| n_l3_search | guard | GUARD | 908.6 | 910.0 | 910.9 | 1.005 [0.994, 1.014] | 11 | 1.003 [0.997, 1.013] | SAME |  |
| n_rep_ctl_cmd | control | control of #397 | 72.224 | 61.494 | 74.797 | 0.851 [0.816, 0.886] | 11 | 0.992 [0.968, 1.085] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_rep_ctl_tx | control | control of #397 and of #384 | 4.429 | 4.519 | 4.467 | 1.021 [0.999, 1.029] | 11 | 1.005 [0.992, 1.018] | SAME |  |
| n_rep_point | target | #397 | 21.025 | 20.115 | 21.227 | 0.958 [0.953, 0.974] | 11 | 1.008 [1.001, 1.019] | UNRESOLVED |  |
| n_rep_sc_1 | target | #397 | 0.834 | 0.874 | 0.881 | 1.033 [1.015, 1.063] | 11 | 1.032 [1.004, 1.053] | INVALID | A/A CI [1.004, 1.053] excludes 1.00 and the B/A interval does not lie outside it |
| n_rep_sc_100 | target | #397 | 0.059 | 0.060 | 0.059 | 1.019 [1.002, 1.039] | 11 | 0.993 [0.962, 1.029] | UNRESOLVED |  |
| n_rep_sc_100k | target | #397 | 2.751 | 2.665 | 2.745 | 0.969 [0.967, 0.976] | 11 | 1.002 [0.995, 1.005] | UNRESOLVED |  |
| n_rep_vec_1 | target | #397 | 0.987 | 0.994 | 1.022 | 1.007 [0.983, 1.013] | 11 | 1.018 [1.004, 1.099] | INVALID | A/A CI [1.004, 1.099] excludes 1.00 and the B/A interval does not lie outside it |
| n_rep_vec_100 | target | #397 | 0.177 | 0.177 | 0.176 | 1.005 [0.993, 1.012] | 11 | 0.998 [0.992, 1.022] | SAME |  |
| n_rep_vec_100k | target | #397 | 5.882 | 5.825 | 5.886 | 0.989 [0.986, 0.999] | 11 | 0.997 [0.993, 1.010] | SAME |  |
| n_sv_off | guard | GUARD | 65.317 | 64.873 | 65.415 | 0.990 [0.983, 1.018] | 11 | 0.996 [0.984, 1.011] | SAME |  |
| n_sv_on | guard | GUARD | 114.2 | 112.6 | 113.9 | 0.990 [0.973, 0.997] | 11 | 0.996 [0.989, 1.008] | SAME |  |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 3483.2 | 4185.5 | 3872.7 | 1.144 [0.883, 1.323] | 9 | 1.101 [0.834, 1.601] | WEAK | 9 clean pairs (< 10) |
| n_vidx_d128_k1 | target | #398 | 1693.7 | 1727.7 | 1578.4 | 1.020 [0.801, 1.127] | 9 | 0.928 [0.849, 1.051] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10 | target | #398 | 4243.5 | 4153.3 | 4225.3 | 0.980 [0.860, 1.073] | 9 | 1.019 [0.894, 1.072] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k100 | target | #398 | 17599.1 | 17789.8 | 17014.1 | 0.836 [0.787, 1.390] | 9 | 0.941 [0.724, 1.165] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_f64 | target | #398 | 4242.3 | 4120.4 | 4106.9 | 0.977 [0.859, 1.073] | 9 | 1.021 [0.893, 1.070] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_filt | target | #398 | 5794.9 | 6327.7 | 5687.0 | 1.081 [0.994, 1.217] | 9 | 1.003 [0.854, 1.134] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k1 | target | #398 | 3929.1 | 3341.4 | 3870.2 | 0.792 [0.699, 0.948] | 9 | 0.985 [0.896, 1.071] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k10 | target | #398 | 4609.9 | 3997.5 | 4581.7 | 0.811 [0.732, 0.956] | 9 | 0.996 [0.911, 1.070] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k100 | target | #398 | 12216.0 | 11498.9 | 12183.3 | 0.929 [0.876, 0.979] | 9 | 1.001 [0.958, 1.023] | WEAK | 9 clean pairs (< 10) |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| j_col_lf_to_arrow_100k | ok 4729e1ee296b2564 | ok 4729e1ee296b2564 |
| j_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| j_col_lf_to_columns_100k | ok d911d5250a799880 | ok d911d5250a799880 |
| j_col_lf_to_dataframe_100k | ok 3650afb27f73ac89 | ok 3650afb27f73ac89 |
| j_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| j_col_li_to_arrow_100k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| j_col_li_to_arrow_100k_bs10k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| j_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| j_col_li_to_columns_100k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| j_col_li_to_columns_100k_bs10k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| j_col_li_to_dataframe_100k | ok 5e174aefe182fdd6 | ok 5e174aefe182fdd6 |
| j_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| j_col_map_to_arrow_100k | ok e84a7f9e70252938 | ok e84a7f9e70252938 |
| j_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| j_col_map_to_columns_100k | ok 6e7ac80f85c32635 | ok 6e7ac80f85c32635 |
| j_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| j_col_rid_to_arrow_100k | ok b5f51efb9a6b8ee6 | ok b5f51efb9a6b8ee6 |
| j_col_rid_to_columns_100 | ok 67f88dbeb72c45d0 | ok 67f88dbeb72c45d0 |
| j_col_rid_to_columns_100k | ok 4d2e58ac04d1ac40 | ok 4d2e58ac04d1ac40 |
| j_col_rid_to_dataframe_100k | ok 1d749b9ef33f6c52 | ok 1d749b9ef33f6c52 |
| j_ctl_point | ok bf0eeb116b672fdf | ok bf0eeb116b672fdf |
| j_e2_create_vertices | ok 220f963099ad5b55 | ok 220f963099ad5b55 |
| j_e2_float_arrays | ok dbe8a2f707a1aa0b | ok dbe8a2f707a1aa0b |
| j_e2_hybrid_op | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| j_e2_new_edges | ok 2e359df5fb812e81 | ok 2e359df5fb812e81 |
| j_gb_ctl_count | ok 9fa3532444b0df60 | ok 9fa3532444b0df60 |
| j_gb_ctl_nested | ok c9b327d2132aba82 | ok c9b327d2132aba82 |
| j_gb_e_1 | ok 691239853ee5eb22 | ok 691239853ee5eb22 |
| j_gb_e_100 | ok 595edeaf664a1090 | ok 595edeaf664a1090 |
| j_gb_v_1 | ok 92718175e3402a88 | ok 92718175e3402a88 |
| j_gb_v_100 | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_gb_v_100k | ok 47c8bfa458075e3f | ok 47c8bfa458075e3f |
| j_gb_vec_100 | ok a813ec043a4a3b31 | ok a813ec043a4a3b31 |
| j_gb_vec_100k | ok 5720d42865149b0f | ok 5720d42865149b0f |
| j_im_ctl_decimal_10k | ok e268413abe64bd02 | ok e268413abe64bd02 |
| j_im_narrow_1 | ok 9619fc3801582191 | ok 9619fc3801582191 |
| j_im_narrow_100 | ok b826295cf4118128 | ok b826295cf4118128 |
| j_im_narrow_100k | ok 948408c893b343db | ok 948408c893b343db |
| j_im_narrow_10k | ok 9db67d3a9739d468 | ok 9db67d3a9739d468 |
| j_im_narrow_par_100k | ok 1393b888ca41ba52 | ok 1393b888ca41ba52 |
| j_im_wide_100 | ok f6e6d6d972adee43 | ok f6e6d6d972adee43 |
| j_im_wide_100k | ok 58d0d3c7f878e1ac | ok 58d0d3c7f878e1ac |
| j_im_wide_10k | ok f5caa821bb5d338f | ok f5caa821bb5d338f |
| j_im_widenull_10k | ok 2e01e5b01d57734e | ok 2e01e5b01d57734e |
| j_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| j_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| j_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| j_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| j_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| j_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| j_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| j_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |
| j_l2_create_vertices | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| j_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| j_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| j_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| j_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |
| j_l3_create_vertices | ok 08bdfe94bfda8486 | ok 08bdfe94bfda8486 |
| j_l3_delete | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| j_l3_insert | ok 0b4be8a9564be144 | ok 0b4be8a9564be144 |
| j_l3_search | ok 7c0a907a6680819f | ok 7c0a907a6680819f |
| j_ne_ctl_gb_10k | ok 9f3d6fad3655e211 | ok 9f3d6fad3655e211 |
| j_ne_np_1 | ok 9e53aa1557de494c | ok 9e53aa1557de494c |
| j_ne_np_100 | ok 25fc5971d2faa903 | ok 25fc5971d2faa903 |
| j_ne_np_10k | ok a2aee467d417cec2 | ok a2aee467d417cec2 |
| j_ne_p3_1 | ok 1f7165b5cdc2a4fa | ok 1f7165b5cdc2a4fa |
| j_ne_p3_100 | ok d65504be29dcde91 | ok d65504be29dcde91 |
| j_ne_p3_10k | ok 3bbc0e22145901cb | ok 3bbc0e22145901cb |
| j_rid_ctl_get_100k | ok 1dba8a6507ef706c | ok 1dba8a6507ef706c |
| j_rid_doc_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_doc_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_doc_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_docobj_100k | ok 0a5167b52bdee26c | ok 0a5167b52bdee26c |
| j_rid_edge_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_edge_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_edge_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_edge_get_100k | ok da365559d2bd409c | ok da365559d2bd409c |
| j_rid_element_get_100k | ok dbb6a175f75d1b28 | ok dbb6a175f75d1b28 |
| j_rid_vertex_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_vertex_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_vertex_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_vertex_get_100k | ok a8408ff1756619b4 | ok a8408ff1756619b4 |
| j_sv_off | ok 016b3068a8697882 | ok 016b3068a8697882 |
| j_sv_on | ok 11292e54363547a4 | ok 11292e54363547a4 |
| n_async_ctl_keys_1k | ok b9182b6f5e395984 | ok b9182b6f5e395984 |
| n_async_nar_1 | ok 0c2795b2a8833e8e | ok 0c2795b2a8833e8e |
| n_async_nar_100 | ok c90877be73ceca13 | ok c90877be73ceca13 |
| n_async_nar_100k | ok b5e3c68156ba672c | ok b5e3c68156ba672c |
| n_async_nar_1k | ok 536d79285bf03582 | ok 536d79285bf03582 |
| n_async_nar_cb_100k | ok acdc45e6bcea0bed | ok acdc45e6bcea0bed |
| n_async_nar_cb_1k | ok d8fc6d9bacba4484 | ok d8fc6d9bacba4484 |
| n_async_wide_100k | ok b5e3c68156ba672c | ok b5e3c68156ba672c |
| n_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| n_col_lf_to_arrow_100k | ok 4729e1ee296b2564 | ok 4729e1ee296b2564 |
| n_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| n_col_lf_to_columns_100k | ok d911d5250a799880 | ok d911d5250a799880 |
| n_col_lf_to_dataframe_100k | ok 3650afb27f73ac89 | ok 3650afb27f73ac89 |
| n_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| n_col_li_to_arrow_100k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| n_col_li_to_arrow_100k_bs10k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| n_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| n_col_li_to_columns_100k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| n_col_li_to_columns_100k_bs10k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| n_col_li_to_dataframe_100k | ok 5e174aefe182fdd6 | ok 5e174aefe182fdd6 |
| n_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| n_col_map_to_arrow_100k | ok e84a7f9e70252938 | ok e84a7f9e70252938 |
| n_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| n_col_map_to_columns_100k | ok 6e7ac80f85c32635 | ok 6e7ac80f85c32635 |
| n_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| n_col_rid_to_arrow_100k | ok b5f51efb9a6b8ee6 | ok b5f51efb9a6b8ee6 |
| n_col_rid_to_columns_100 | ok 081731e2f3b751d6 | ok 081731e2f3b751d6 |
| n_col_rid_to_columns_100k | ok 98869cfb969fe4a1 | ok 98869cfb969fe4a1 |
| n_col_rid_to_dataframe_100k | ok fd0167605dad9313 | ok fd0167605dad9313 |
| n_count_1 | ok aa6e8fc1ce790a60 | ok aa6e8fc1ce790a60 |
| n_count_100 | ok 501c93e751a55f39 | ok 501c93e751a55f39 |
| n_count_100k | ok db8393767dc6253a | ok db8393767dc6253a |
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
| n_vidx_ctl_find_nearest_d128_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k1 | ok b88da1d8e5eb3471 | ok b88da1d8e5eb3471 |
| n_vidx_d128_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k100 | ok 749ac5b438efb2d8 | ok 749ac5b438efb2d8 |
| n_vidx_d128_k10_f64 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k10_filt | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d768_k1 | ok b88da1d8e5eb3471 | ok b88da1d8e5eb3471 |
| n_vidx_d768_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d768_k100 | ok 749ac5b438efb2d8 | ok 749ac5b438efb2d8 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #389 | n_count_100k | - |
| #390 | n_gb_v_1, n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_vec_100k, n_gb_veclist_100k | - |
| #391 | - | j_gb_v_1 (WEAK), j_gb_v_100 (WEAK), j_gb_v_100k (WEAK), j_gb_vec_100 (WEAK), j_gb_vec_100k (WEAK), j_gb_e_1 (WEAK), j_gb_e_100 (WEAK) |
| #392 | j_im_wide_100k | j_im_narrow_1 (SAME), j_im_narrow_100 (WEAK), j_im_narrow_10k (WEAK), j_im_narrow_100k (WEAK), j_im_wide_100 (WEAK), j_im_wide_10k (WEAK), j_im_widenull_10k (WEAK), j_im_narrow_par_100k (WEAK) |
| #393 | n_async_nar_1k, n_async_nar_100k, n_async_nar_cb_1k, n_async_nar_cb_100k, n_async_wide_100k | n_async_nar_100 (REGRESSION) |
| #394 | n_col_rid_to_columns_100k, n_col_rid_to_arrow_100k, n_col_li_to_columns_100k, n_col_li_to_arrow_100k, n_col_lf_to_arrow_100k, n_col_rid_to_dataframe_100k, n_col_li_to_dataframe_100k, n_col_li_to_columns_100k_bs10k, n_col_li_to_arrow_100k_bs10k, j_col_lf_to_arrow_100k, j_col_rid_to_dataframe_100k, j_col_li_to_arrow_100k_bs10k | n_col_rid_to_columns_100 (SAME), n_col_rid_to_arrow_100 (SAME), n_col_li_to_columns_100 (UNRESOLVED), n_col_li_to_arrow_100 (SAME), n_col_lf_to_columns_100 (SAME), n_col_lf_to_arrow_100 (SAME), n_col_lf_to_columns_100k (SAME), n_col_lf_to_dataframe_100k (UNRESOLVED), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_rid_to_arrow_100k (WEAK), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (WEAK), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (WEAK), j_col_li_to_dataframe_100k (REGRESSION), j_col_lf_to_dataframe_100k (REGRESSION), j_col_li_to_columns_100k_bs10k (REGRESSION) |
| #395 | j_rid_vertex_100, j_rid_vertex_100k, j_rid_edge_1, j_rid_edge_100, j_rid_edge_100k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_vertex_get_100k, j_rid_edge_get_100k, j_rid_element_get_100k | j_rid_vertex_1 (WEAK), j_rid_docobj_100k (PATH-FAIL) |
| #396 | - | j_ne_np_1 (WEAK), j_ne_np_100 (WEAK), j_ne_np_10k (WEAK), j_ne_p3_1 (WEAK), j_ne_p3_100 (WEAK), j_ne_p3_10k (WEAK) |
| #397 | - | n_rep_point (UNRESOLVED), n_rep_sc_1 (INVALID), n_rep_sc_100 (UNRESOLVED), n_rep_sc_100k (UNRESOLVED), n_rep_vec_1 (INVALID), n_rep_vec_100 (SAME), n_rep_vec_100k (SAME) |
| #398 | - | n_vidx_d128_k1 (WEAK), n_vidx_d128_k10 (WEAK), n_vidx_d128_k100 (WEAK), n_vidx_d768_k1 (WEAK), n_vidx_d768_k10 (WEAK), n_vidx_d768_k100 (WEAK), n_vidx_d128_k10_f64 (WEAK), n_vidx_d128_k10_filt (WEAK) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (UNRESOLVED), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (WEAK), n_l1_crud_update (FASTER), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (SAME), n_l2_load_total (FASTER), n_l2_write (UNRESOLVED), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (REGRESSION), n_l2_read_hop1 (FASTER), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (SAME), n_e2_hybrid_op (UNRESOLVED), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME), j_l1_part_load (WEAK), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (FASTER), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (UNRESOLVED), j_e2_create_vertices (WEAK), j_e2_hybrid_op (WEAK), j_l3_create_vertices (FASTER), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK), n_sv_off (SAME), n_sv_on (SAME), j_sv_off (WEAK), j_sv_on (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 761.3 | 692.4 | 0.895 [0.794, 1.077] | 657.0 | 570.1 | 0.870 [0.694, 1.092] | 13.7 | 95.6 |
| j_col_lf_to_arrow_100k | 792.1 | 667.2 | 0.821 [0.803, 0.968] | 687.8 | 563.1 | 0.799 [0.775, 0.963] | 1967445.3 | 2086229.3 |
| j_col_lf_to_columns_100 | 762.1 | 668.0 | 0.827 [0.704, 1.079] | 656.4 | 563.6 | 0.804 [0.658, 1.096] | -3304.1 | 286.7 |
| j_col_lf_to_columns_100k | 803.4 | 689.0 | 0.838 [0.817, 0.951] | 685.4 | 549.5 | 0.810 [0.737, 0.831] | 3496618.7 | 6449834.7 |
| j_col_lf_to_dataframe_100k | 993.6 | 867.3 | 0.899 [0.824, 0.972] | 877.0 | 752.3 | 0.888 [0.802, 0.970] | 1231530.7 | 4281685.3 |
| j_col_li_to_arrow_100 | 661.4 | 648.9 | 0.947 [0.695, 0.996] | 354.2 | 332.2 | 0.981 [0.596, 1.060] | 13.7 | 122.9 |
| j_col_li_to_arrow_100k | 761.6 | 676.1 | 0.974 [0.816, 1.086] | 657.3 | 560.5 | 0.800 [0.691, 1.102] | 9084928.0 | 1018538.7 |
| j_col_li_to_arrow_100k_bs10k | 993.8 | 860.6 | 0.886 [0.807, 0.976] | 887.8 | 754.7 | 0.872 [0.785, 0.973] | 1261568.0 | 0.0 |
| j_col_li_to_columns_100 | 661.0 | 653.8 | 0.957 [0.850, 1.023] | 557.1 | 545.7 | 0.948 [0.827, 1.028] | 68.3 | 122.9 |
| j_col_li_to_columns_100k | 703.0 | 665.4 | 0.943 [0.857, 1.055] | 576.1 | 544.8 | 0.939 [0.838, 1.428] | 30718634.7 | 70945450.7 |
| j_col_li_to_columns_100k_bs10k | 1013.7 | 892.4 | 0.896 [0.823, 0.991] | 890.9 | 781.7 | 0.895 [0.812, 1.001] | 4725418.7 | 9682944.0 |
| j_col_li_to_dataframe_100k | 968.2 | 882.0 | 0.880 [0.824, 0.968] | 839.0 | 762.0 | 0.871 [0.807, 0.973] | 4827818.7 | 7524352.0 |
| j_col_map_to_arrow_100 | 829.1 | 669.4 | 0.825 [0.781, 0.874] | 724.6 | 562.6 | 0.751 [0.465, 0.851] | 150.2 | 0.0 |
| j_col_map_to_arrow_100k | 883.0 | 794.1 | 0.877 [0.718, 0.968] | 778.8 | 690.3 | 0.856 [0.681, 0.964] | 0.0 | 40970922.7 |
| j_col_map_to_columns_100 | 830.7 | 667.6 | 0.810 [0.779, 0.870] | 725.6 | 563.4 | 0.781 [0.749, 0.850] | 81.9 | 13.7 |
| j_col_map_to_columns_100k | 881.9 | 701.8 | 0.827 [0.773, 0.877] | 761.9 | 577.6 | 0.740 [0.662, 0.800] | 3556693.3 | 12928341.3 |
| j_col_rid_to_arrow_100 | 375.0 | 370.6 | 0.993 [0.912, 1.087] | 270.7 | 266.6 | 0.991 [0.882, 1.118] | 36126.7 | 10772.5 |
| j_col_rid_to_arrow_100k | 660.9 | 653.8 | 0.986 [0.952, 1.038] | 557.1 | 549.9 | 0.981 [0.639, 1.019] | 3025578.7 | 3274069.3 |
| j_col_rid_to_columns_100 | 377.9 | 374.3 | 0.921 [0.831, 1.048] | 319.7 | 276.8 | 0.918 [0.799, 1.064] | 112093.9 | 66109.4 |
| j_col_rid_to_columns_100k | 521.3 | 472.8 | 0.841 [0.705, 1.164] | 379.3 | 335.2 | 0.908 [0.674, 1.298] | 25452544.0 | 23724032.0 |
| j_col_rid_to_dataframe_100k | 887.0 | 844.8 | 0.925 [0.808, 0.974] | 782.3 | 740.7 | 0.915 [0.787, 0.971] | 2730.7 | 9557.3 |
| j_ctl_point | 248.0 | 290.0 | 1.013 [0.844, 1.226] | 190.1 | 232.0 | 0.954 [0.816, 1.298] | 1996.4 | 3745.2 |
| j_e2_create_vertices | 295.1 | 270.9 | 0.958 [0.889, 1.023] | 223.6 | 212.2 | 0.948 [0.866, 1.030] | 4816.7 | 4178.3 |
| j_e2_float_arrays | 189.6 | 191.8 | 0.980 [0.945, 1.038] | 131.4 | 133.5 | 0.970 [0.921, 1.055] | 353.3 | 354.1 |
| j_e2_hybrid_op | 423.4 | 418.5 | 0.999 [0.751, 1.082] | 363.2 | 358.4 | 0.999 [0.724, 1.097] | 38731.8 | 18440.2 |
| j_e2_new_edges | 348.3 | 356.1 | 1.010 [0.971, 1.064] | 289.9 | 284.3 | 0.987 [0.962, 1.069] | 1285.4 | 732.7 |
| j_gb_ctl_count | 614.9 | 580.2 | 0.915 [0.890, 1.042] | 555.6 | 520.7 | 0.905 [0.879, 1.046] | 4.1 | 25.9 |
| j_gb_ctl_nested | 614.8 | 580.2 | 0.943 [0.895, 1.042] | 555.6 | 521.4 | 0.936 [0.884, 1.046] | 6.8 | 38.2 |
| j_gb_e_1 | 590.7 | 581.4 | 1.042 [0.906, 1.122] | 531.5 | 522.0 | 1.046 [0.896, 1.137] | 16.4 | 24.6 |
| j_gb_e_100 | 585.2 | 571.3 | 1.038 [0.850, 1.139] | 526.5 | 512.3 | 1.042 [0.833, 1.157] | 4.9 | 0.0 |
| j_gb_v_1 | 306.5 | 277.2 | 0.978 [0.764, 1.270] | 248.0 | 218.5 | 0.983 [0.707, 1.350] | 102232.1 | 73441.3 |
| j_gb_v_100 | 249.5 | 248.9 | 0.997 [0.991, 1.094] | 190.2 | 189.9 | 0.995 [0.987, 1.119] | 2225.8 | 2369.5 |
| j_gb_v_100k | 542.6 | 426.8 | 0.789 [0.764, 0.891] | 479.8 | 366.7 | 0.760 [0.733, 0.876] | 2806.0 | 1629.3 |
| j_gb_vec_100 | 420.1 | 443.5 | 0.991 [0.751, 1.269] | 361.4 | 384.5 | 0.989 [0.716, 1.316] | 1171.5 | 3974.8 |
| j_gb_vec_100k | 566.6 | 545.7 | 0.932 [0.846, 1.132] | 500.4 | 463.7 | 0.928 [0.865, 0.976] | 1497.8 | 1122.3 |
| j_im_ctl_decimal_10k | 516.9 | 382.7 | 0.744 [0.661, 0.807] | 458.6 | 324.4 | 0.711 [0.623, 0.757] | 1844.2 | 84.4 |
| j_im_narrow_1 | 280.5 | 207.0 | 0.801 [0.715, 0.988] | 222.5 | 148.8 | 0.748 [0.640, 0.984] | 97271.8 | 29114.4 |
| j_im_narrow_100 | 200.8 | 193.2 | 0.980 [0.956, 1.037] | 141.6 | 134.7 | 0.985 [0.937, 1.008] | 2100.8 | 191.3 |
| j_im_narrow_100k | 424.7 | 426.8 | 0.894 [0.797, 1.082] | 360.0 | 368.3 | 0.879 [0.788, 1.138] | 784.1 | 937.0 |
| j_im_narrow_10k | 280.3 | 233.6 | 0.829 [0.805, 0.900] | 222.1 | 175.1 | 0.781 [0.726, 0.899] | 1666.1 | 569.6 |
| j_im_narrow_par_100k | 534.9 | 392.6 | 0.697 [0.402, 0.896] | 367.8 | 330.4 | 0.898 [0.737, 0.982] | -522.9 | 190.2 |
| j_im_wide_100 | 402.7 | 418.2 | 0.886 [0.815, 1.126] | 344.6 | 359.5 | 0.871 [0.786, 1.147] | 52.8 | 3.7 |
| j_im_wide_100k | 889.7 | 543.2 | 0.600 [0.539, 0.675] | 789.6 | 446.8 | 0.523 [0.488, 0.681] | 1713.3 | 739.7 |
| j_im_wide_10k | 511.6 | 348.1 | 0.731 [0.520, 0.838] | 451.5 | 289.5 | 0.701 [0.467, 0.836] | 2012.8 | 234.9 |
| j_im_widenull_10k | 876.4 | 375.7 | 0.509 [0.399, 0.884] | 461.7 | 291.0 | 0.628 [0.350, 0.893] | 869.3 | 68.8 |
| j_l1_crud_delete | 466.1 | 483.7 | 1.020 [0.852, 1.362] | 394.4 | 423.7 | 1.058 [0.831, 1.413] | 1097.7 | 3852.3 |
| j_l1_crud_insert | 482.0 | 447.8 | 1.087 [0.774, 1.258] | 345.8 | 343.4 | 0.989 [0.722, 1.267] | 141.3 | 28.7 |
| j_l1_crud_read | 425.0 | 401.9 | 0.990 [0.731, 1.227] | 366.9 | 338.6 | 0.863 [0.696, 1.267] | 16.4 | 4.1 |
| j_l1_crud_update | 484.3 | 404.1 | 0.983 [0.619, 1.241] | 357.3 | 343.5 | 0.980 [0.744, 1.271] | 3653.6 | 77.8 |
| j_l1_li_load | 529.0 | 512.7 | 0.963 [0.876, 1.036] | 413.0 | 408.5 | 0.958 [0.848, 1.191] | 156.1 | 570.6 |
| j_l1_new_order | 523.5 | 565.7 | 0.996 [0.797, 1.490] | 377.6 | 335.2 | 0.847 [0.671, 1.157] | 602.1 | -71292.9 |
| j_l1_part_load | 437.0 | 435.3 | 0.990 [0.925, 1.068] | 356.8 | 309.3 | 0.893 [0.776, 1.070] | 1248.7 | 959.0 |
| j_l1_payment | 478.7 | 429.9 | 1.015 [0.769, 1.379] | 376.0 | 371.7 | 0.979 [0.739, 1.484] | 540.7 | 446.5 |
| j_l2_create_vertices | 277.6 | 273.6 | 0.974 [0.927, 1.025] | 219.5 | 215.3 | 0.967 [0.909, 1.032] | 5302.7 | 3860.9 |
| j_l2_delete | 762.0 | 738.9 | 0.984 [0.771, 1.105] | 664.4 | 555.1 | 0.904 [0.727, 1.000] | 135172.1 | 188026.9 |
| j_l2_load_total | 482.0 | 443.6 | 0.915 [0.836, 1.052] | 424.1 | 385.4 | 0.902 [0.815, 1.059] | 1282.0 | 927.9 |
| j_l2_new_edges | 368.2 | 319.9 | 0.961 [0.734, 0.989] | 310.2 | 261.7 | 0.952 [0.690, 0.986] | 1005.2 | 180.6 |
| j_l2_read_hop1 | 558.3 | 476.0 | 0.982 [0.814, 1.034] | 500.1 | 417.5 | 0.978 [0.791, 1.040] | 1163.3 | 2064.4 |
| j_l2_read_point | 723.2 | 635.7 | 0.914 [0.756, 1.043] | 651.6 | 543.1 | 0.983 [0.727, 1.168] | 270.3 | 335.9 |
| j_l2_update | 690.4 | 452.0 | 0.767 [0.653, 1.012] | 565.0 | 393.4 | 0.787 [0.664, 1.213] | 9322.5 | 7090.2 |
| j_l2_write | 709.1 | 512.6 | 0.808 [0.598, 0.962] | 651.1 | 386.9 | 0.658 [0.550, 0.978] | 88539.1 | -15011.8 |
| j_l3_create_vertices | 278.7 | 291.0 | 0.981 [0.876, 1.081] | 211.7 | 232.1 | 0.975 [0.847, 1.151] | 3435.9 | 4406.3 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 502.9 | 435.4 | 0.888 [0.791, 1.014] | 411.2 | 375.4 | 0.872 [0.766, 1.047] | 9602.0 | 4492.3 |
| j_l3_search | 431.5 | 409.4 | 0.958 [0.783, 1.077] | 371.3 | 349.5 | 0.950 [0.755, 1.043] | 46170.1 | 2547.7 |
| j_ne_ctl_gb_10k | 328.1 | 373.6 | 0.975 [0.893, 1.248] | 252.6 | 315.4 | 1.068 [0.893, 1.549] | 32.6 | 167.4 |
| j_ne_np_1 | 413.6 | 414.4 | 1.011 [0.937, 1.067] | 355.4 | 352.2 | 0.989 [0.917, 1.072] | 210587.6 | 203104.3 |
| j_ne_np_100 | 431.4 | 411.7 | 0.966 [0.611, 1.022] | 187.6 | 353.8 | 1.105 [0.874, 1.988] | -19077.1 | 498.1 |
| j_ne_np_10k | 321.5 | 432.1 | 1.322 [0.878, 1.405] | 263.6 | 360.6 | 1.033 [0.862, 1.446] | 1775.9 | 981.4 |
| j_ne_p3_1 | 465.0 | 459.9 | 1.006 [0.865, 1.207] | 398.2 | 342.6 | 0.904 [0.694, 1.077] | 7278.6 | 3264.5 |
| j_ne_p3_100 | 371.0 | 451.9 | 1.000 [0.944, 1.333] | 202.2 | 229.1 | 1.035 [0.734, 2.025] | -2669.0 | 12.3 |
| j_ne_p3_10k | 371.2 | 384.8 | 1.012 [0.790, 1.320] | 300.4 | 293.1 | 0.980 [0.766, 1.342] | 1447.0 | 3276.1 |
| j_rid_ctl_get_100k | 663.0 | 716.0 | 1.147 [0.885, 1.525] | 604.7 | 643.4 | 1.130 [0.875, 1.530] | 0.1 | 0.2 |
| j_rid_doc_1 | 575.3 | 581.3 | 1.021 [0.973, 1.478] | 516.8 | 522.8 | 1.023 [0.970, 1.532] | 6.8 | 2.7 |
| j_rid_doc_100 | 583.3 | 594.6 | 1.020 [0.987, 1.473] | 524.7 | 523.5 | 1.010 [0.986, 1.525] | 2.2 | 1.9 |
| j_rid_doc_100k | 585.5 | 600.4 | 1.025 [0.957, 1.441] | 526.9 | 541.8 | 1.028 [0.952, 1.489] | 2.0 | 0.3 |
| j_rid_docobj_100k | 662.9 | 667.4 | 1.118 [0.884, 1.516] | 604.7 | 609.1 | 1.132 [0.875, 1.573] | 3.5 | 3.5 |
| j_rid_edge_1 | 559.7 | 556.0 | 0.991 [0.960, 1.026] | 501.2 | 497.9 | 0.990 [0.955, 1.029] | 5.5 | 1.4 |
| j_rid_edge_100 | 570.2 | 564.4 | 0.992 [0.965, 1.026] | 511.8 | 505.9 | 0.990 [0.961, 1.029] | 1.4 | 0.1 |
| j_rid_edge_100k | 575.3 | 581.3 | 1.021 [0.973, 1.478] | 516.8 | 522.7 | 1.023 [0.970, 1.532] | 1.4 | 0.5 |
| j_rid_edge_get_100k | 649.8 | 665.7 | 1.019 [0.884, 1.513] | 588.6 | 603.8 | 1.020 [0.872, 1.570] | 23.3 | 24.6 |
| j_rid_element_get_100k | 665.6 | 670.2 | 1.079 [0.884, 1.513] | 605.7 | 608.3 | 1.086 [0.874, 1.570] | 7.0 | 4.4 |
| j_rid_vertex_1 | 750.7 | 685.1 | 0.932 [0.848, 1.224] | 572.3 | 613.1 | 0.898 [0.836, 1.443] | 8260.3 | 292.2 |
| j_rid_vertex_100 | 558.2 | 548.9 | 0.963 [0.933, 1.017] | 499.6 | 490.4 | 0.958 [0.925, 1.019] | 2.0 | 2.3 |
| j_rid_vertex_100k | 559.7 | 556.0 | 0.991 [0.960, 1.026] | 501.2 | 497.9 | 0.990 [0.956, 1.029] | 1.7 | 0.6 |
| j_rid_vertex_get_100k | 604.6 | 672.5 | 1.116 [0.945, 1.519] | 543.8 | 541.6 | 1.008 [0.937, 1.580] | 50.9 | 40.3 |
| j_sv_off | 213.5 | 215.9 | 0.990 [0.978, 1.042] | 155.6 | 157.9 | 0.986 [0.970, 1.058] | 653.3 | 491.5 |
| j_sv_on | 433.4 | 440.6 | 1.009 [0.972, 1.059] | 363.3 | 379.4 | 1.016 [0.690, 1.138] | 37776.6 | 36706.7 |
| n_async_ctl_keys_1k | 234.7 | 318.9 | 1.359 [1.351, 1.369] | 135.2 | 223.6 | 1.652 [1.643, 1.670] | 0.0 | 20.5 |
| n_async_nar_1 | 178.5 | 175.2 | 0.982 [0.979, 0.983] | 81.4 | 82.4 | 1.011 [1.011, 1.011] | 74416.1 | 74424.3 |
| n_async_nar_100 | 178.8 | 175.6 | 0.983 [0.980, 0.983] | 81.5 | 82.4 | 1.011 [1.011, 1.011] | 0.8 | 0.8 |
| n_async_nar_100k | 246.3 | 237.2 | 0.962 [0.961, 0.965] | 148.0 | 142.5 | 0.962 [0.962, 0.963] | 655.3 | 584.5 |
| n_async_nar_1k | 183.2 | 176.7 | 0.966 [0.963, 0.967] | 85.5 | 83.3 | 0.974 [0.974, 0.974] | 414.5 | 56.5 |
| n_async_nar_cb_100k | 375.1 | 372.2 | 0.991 [0.989, 1.000] | 171.6 | 258.1 | 1.502 [1.492, 1.536] | 773.7 | 1693.8 |
| n_async_nar_cb_1k | 201.6 | 192.5 | 0.955 [0.950, 0.958] | 97.2 | 97.0 | 0.993 [0.982, 0.998] | -635.3 | 27.9 |
| n_async_wide_100k | 310.4 | 321.5 | 1.037 [1.034, 1.046] | 210.3 | 224.4 | 1.069 [1.064, 1.081] | 974.9 | 202.1 |
| n_col_lf_to_arrow_100 | 296.5 | 287.9 | 0.970 [0.967, 0.975] | 147.1 | 142.0 | 0.961 [0.958, 0.973] | 1774.9 | 81.9 |
| n_col_lf_to_arrow_100k | 310.4 | 300.3 | 0.967 [0.965, 0.968] | 161.2 | 152.6 | 0.944 [0.940, 0.948] | 1901909.3 | 518826.7 |
| n_col_lf_to_columns_100 | 298.9 | 289.7 | 0.968 [0.966, 0.975] | 147.5 | 142.9 | 0.969 [0.958, 0.972] | -5898.2 | -2020.7 |
| n_col_lf_to_columns_100k | 329.2 | 324.2 | 0.985 [0.983, 0.988] | 168.8 | 167.8 | 0.993 [0.983, 0.996] | 4396373.3 | 6449834.7 |
| n_col_lf_to_dataframe_100k | 336.2 | 329.6 | 0.981 [0.977, 0.988] | 173.1 | 175.4 | 1.013 [1.007, 1.019] | 3153920.0 | 6609578.7 |
| n_col_li_to_arrow_100 | 297.0 | 293.1 | 0.986 [0.984, 0.990] | 146.8 | 147.0 | 1.002 [0.996, 1.008] | 81.9 | -5161.0 |
| n_col_li_to_arrow_100k | 307.1 | 296.2 | 0.965 [0.959, 0.968] | 149.9 | 143.2 | 0.960 [0.951, 0.986] | 720896.0 | 51882.7 |
| n_col_li_to_arrow_100k_bs10k | 316.4 | 313.9 | 0.992 [0.987, 0.999] | 164.7 | 167.3 | 1.014 [1.008, 1.022] | 610304.0 | 2519040.0 |
| n_col_li_to_columns_100 | 310.3 | 300.9 | 0.969 [0.968, 0.972] | 146.8 | 148.2 | 1.010 [1.003, 1.015] | -52811.1 | -29737.0 |
| n_col_li_to_columns_100k | 337.0 | 331.6 | 0.985 [0.983, 0.987] | 170.6 | 178.4 | 1.049 [1.043, 1.051] | 6956373.3 | 8743594.7 |
| n_col_li_to_columns_100k_bs10k | 353.8 | 346.3 | 0.979 [0.975, 0.982] | 186.5 | 194.0 | 1.036 [1.034, 1.048] | 7120213.3 | 12162389.3 |
| n_col_li_to_dataframe_100k | 356.8 | 349.8 | 0.981 [0.976, 0.986] | 189.6 | 188.8 | 0.997 [0.992, 1.025] | 7740074.7 | 9362090.7 |
| n_col_map_to_arrow_100 | 301.3 | 291.1 | 0.966 [0.962, 0.969] | 151.5 | 144.8 | 0.956 [0.952, 0.959] | -409.6 | -2089.0 |
| n_col_map_to_arrow_100k | 320.5 | 316.8 | 0.987 [0.981, 0.991] | 165.0 | 164.4 | 0.996 [0.987, 1.005] | -472405.3 | -147456.0 |
| n_col_map_to_columns_100 | 311.1 | 298.8 | 0.961 [0.958, 0.962] | 152.6 | 146.2 | 0.958 [0.952, 0.962] | -34925.2 | -26214.4 |
| n_col_map_to_columns_100k | 347.4 | 339.8 | 0.979 [0.977, 0.980] | 179.9 | 177.2 | 0.980 [0.966, 0.988] | 5208746.7 | 9146368.0 |
| n_col_rid_to_arrow_100 | 307.8 | 303.9 | 0.988 [0.986, 0.988] | 153.4 | 153.5 | 1.001 [1.000, 1.001] | -21162.7 | -19729.1 |
| n_col_rid_to_arrow_100k | 317.0 | 311.0 | 0.981 [0.978, 0.985] | 164.7 | 158.1 | 0.958 [0.953, 0.962] | -1329834.7 | -3013290.7 |
| n_col_rid_to_columns_100 | 211.4 | 208.2 | 0.984 [0.984, 0.985] | 106.4 | 106.5 | 1.001 [1.001, 1.006] | -3604.5 | -3604.5 |
| n_col_rid_to_columns_100k | 317.5 | 318.5 | 1.003 [1.002, 1.006] | 162.8 | 166.2 | 1.020 [1.016, 1.023] | 1242453.3 | 2648746.7 |
| n_col_rid_to_dataframe_100k | 327.2 | 323.9 | 0.991 [0.988, 0.995] | 175.0 | 169.4 | 0.974 [0.961, 0.982] | 2751146.7 | 1338026.7 |
| n_count_1 | 212.1 | 208.8 | 0.983 [0.981, 0.986] | 99.1 | 99.8 | 1.007 [0.997, 1.007] | -3123.2 | -3128.3 |
| n_count_100 | 202.5 | 199.2 | 0.982 [0.979, 0.984] | 91.8 | 92.5 | 1.007 [0.997, 1.009] | -4214.8 | -4245.5 |
| n_count_100k | 197.0 | 191.6 | 0.972 [0.970, 0.975] | 82.8 | 88.0 | 1.060 [1.057, 1.069] | -2288844.8 | -1153433.6 |
| n_e2_create_vertices | 232.5 | 226.0 | 0.972 [0.970, 0.973] | 129.3 | 126.5 | 0.979 [0.978, 0.980] | 3525.4 | 3349.7 |
| n_e2_float_arrays | 147.7 | 144.2 | 0.976 [0.975, 0.976] | 49.3 | 49.6 | 1.008 [1.008, 1.008] | 78.2 | 81.5 |
| n_e2_hybrid_op | 303.5 | 312.7 | 1.025 [1.003, 1.031] | 185.9 | 193.8 | 1.006 [0.795, 1.054] | 19562.5 | 16834.6 |
| n_e2_new_edges | 247.7 | 243.2 | 0.982 [0.980, 0.983] | 144.2 | 143.7 | 0.996 [0.995, 0.997] | 197.0 | 215.5 |
| n_gb_ctl_count | 433.1 | 393.2 | 0.906 [0.899, 0.908] | 329.3 | 294.0 | 0.890 [0.883, 0.894] | 0.0 | 60.1 |
| n_gb_ctl_nested | 428.3 | 385.8 | 0.898 [0.892, 0.901] | 322.1 | 286.6 | 0.886 [0.880, 0.891] | -906.6 | 0.0 |
| n_gb_e_1 | 440.3 | 400.7 | 0.908 [0.905, 0.911] | 336.5 | 302.1 | 0.894 [0.890, 0.899] | 0.0 | 167.9 |
| n_gb_e_100 | 409.2 | 410.9 | 0.996 [0.919, 1.011] | 305.3 | 312.1 | 1.011 [0.908, 1.032] | 0.0 | 0.0 |
| n_gb_v_1 | 214.5 | 210.0 | 0.978 [0.978, 0.982] | 114.1 | 114.8 | 1.006 [1.006, 1.006] | 32337.9 | 32346.1 |
| n_gb_v_100 | 223.3 | 220.1 | 0.986 [0.985, 0.988] | 121.6 | 122.3 | 1.005 [1.005, 1.005] | 40.1 | 39.3 |
| n_gb_v_100k | 283.0 | 276.5 | 0.977 [0.975, 0.978] | 181.1 | 178.7 | 0.987 [0.986, 0.987] | 479.4 | 442.0 |
| n_gb_vec_100 | 295.8 | 303.4 | 1.024 [1.018, 1.031] | 192.3 | 204.8 | 1.068 [1.059, 1.075] | -41.0 | 13.5 |
| n_gb_vec_100k | 356.6 | 358.7 | 1.006 [1.000, 1.010] | 251.4 | 258.4 | 1.028 [1.024, 1.037] | 536.8 | 542.7 |
| n_gb_veclist_100k | 605.9 | 601.5 | 0.992 [0.991, 0.994] | 501.7 | 502.3 | 1.000 [0.999, 1.002] | 2363.3 | 2257.7 |
| n_l1_crud_delete | 229.9 | 227.9 | 0.989 [0.987, 0.994] | 122.3 | 122.9 | 1.002 [1.000, 1.016] | -2234.4 | -2826.2 |
| n_l1_crud_insert | 231.2 | 228.9 | 0.987 [0.987, 0.992] | 127.7 | 129.1 | 1.009 [1.006, 1.018] | -202.8 | -286.7 |
| n_l1_crud_read | 231.0 | 228.9 | 0.988 [0.986, 0.994] | 127.6 | 129.2 | 1.010 [1.007, 1.019] | -34.8 | 22.5 |
| n_l1_crud_update | 230.7 | 228.4 | 0.989 [0.987, 0.994] | 126.4 | 128.4 | 1.010 [1.008, 1.020] | -518.1 | -493.6 |
| n_l1_li_load | 284.6 | 282.4 | 0.993 [0.990, 0.995] | 180.5 | 182.7 | 1.012 [1.006, 1.015] | 356.4 | 360.1 |
| n_l1_new_order | 272.6 | 270.1 | 0.991 [0.991, 0.995] | 155.7 | 157.2 | 1.010 [1.008, 1.016] | -6201.3 | -6162.4 |
| n_l1_part_load | 231.2 | 228.1 | 0.987 [0.985, 0.988] | 130.8 | 131.3 | 1.004 [1.003, 1.004] | 451.2 | 449.0 |
| n_l1_payment | 259.1 | 256.6 | 0.991 [0.988, 0.994] | 127.4 | 129.2 | 1.010 [1.008, 1.018] | -14798.8 | -14911.5 |
| n_l2_create_vertices | 212.0 | 207.5 | 0.980 [0.976, 0.980] | 110.9 | 109.7 | 0.989 [0.989, 0.989] | 396.9 | 325.2 |
| n_l2_delete | 265.7 | 257.4 | 0.968 [0.966, 0.972] | 137.9 | 124.3 | 0.901 [0.894, 0.906] | 2056.2 | -11378.7 |
| n_l2_load_total | 263.0 | 259.0 | 0.985 [0.983, 0.987] | 156.3 | 156.7 | 1.002 [0.996, 1.002] | 582.8 | 582.5 |
| n_l2_new_edges | 230.5 | 227.3 | 0.986 [0.985, 0.988] | 126.5 | 127.5 | 1.008 [1.000, 1.008] | 212.8 | 232.7 |
| n_l2_read_hop1 | 242.2 | 227.2 | 0.939 [0.937, 0.941] | 129.0 | 118.9 | 0.919 [0.916, 0.922] | 21758.0 | 0.0 |
| n_l2_read_point | 230.9 | 241.8 | 1.047 [1.042, 1.051] | 118.1 | 133.7 | 1.132 [1.124, 1.137] | 0.0 | 13099.0 |
| n_l2_update | 258.5 | 253.8 | 0.983 [0.980, 0.985] | 136.3 | 135.5 | 0.993 [0.988, 0.995] | 2715.6 | 2154.5 |
| n_l2_write | 270.8 | 266.6 | 0.984 [0.982, 0.988] | 133.7 | 133.3 | 0.997 [0.994, 1.003] | -8323.1 | -9162.8 |
| n_l3_create_vertices | 265.3 | 266.0 | 1.003 [1.002, 1.005] | 163.7 | 168.8 | 1.031 [1.031, 1.031] | 5654.9 | 5864.2 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 315.7 | 318.9 | 1.009 [1.009, 1.011] | 198.1 | 203.6 | 1.026 [1.025, 1.030] | 963.6 | 788.5 |
| n_l3_search | 301.6 | 305.2 | 1.012 [1.010, 1.013] | 189.1 | 195.3 | 1.028 [1.028, 1.033] | -917.5 | -1007.6 |
| n_rep_ctl_cmd | 295.6 | 289.0 | 0.942 [0.900, 1.054] | 190.2 | 188.7 | 0.947 [0.864, 1.110] | 202.5 | 192.9 |
| n_rep_ctl_tx | 293.6 | 288.0 | 0.952 [0.899, 1.055] | 190.2 | 188.7 | 0.948 [0.864, 1.107] | 0.0 | 0.0 |
| n_rep_point | 225.4 | 222.2 | 0.985 [0.983, 0.987] | 116.3 | 116.3 | 1.000 [1.000, 1.000] | -243.1 | -246.0 |
| n_rep_sc_1 | 219.1 | 216.1 | 0.985 [0.984, 0.987] | 114.2 | 114.8 | 1.005 [1.005, 1.005] | -550.9 | -526.3 |
| n_rep_sc_100 | 216.9 | 213.5 | 0.985 [0.982, 0.985] | 113.0 | 113.5 | 1.005 [1.005, 1.005] | -8.4 | -8.7 |
| n_rep_sc_100k | 259.6 | 255.6 | 0.985 [0.984, 0.986] | 127.6 | 127.8 | 1.002 [1.002, 1.004] | 29.0 | 27.2 |
| n_rep_vec_1 | 205.0 | 202.6 | 0.987 [0.986, 0.990] | 101.7 | 103.0 | 1.012 [1.012, 1.015] | -131.1 | -131.1 |
| n_rep_vec_100 | 204.5 | 202.1 | 0.987 [0.986, 0.990] | 96.6 | 97.3 | 1.007 [1.007, 1.008] | -35.9 | -41.8 |
| n_rep_vec_100k | 364.7 | 360.8 | 0.989 [0.988, 0.990] | 212.0 | 215.2 | 0.974 [0.899, 1.077] | 210.5 | 208.5 |
| n_sv_off | 194.7 | 189.9 | 0.976 [0.974, 0.980] | 95.3 | 95.6 | 1.003 [1.003, 1.009] | 0.2 | 3.1 |
| n_sv_on | 186.2 | 182.4 | 0.980 [0.978, 0.984] | 82.6 | 83.9 | 1.015 [1.013, 1.016] | -580.8 | -619.3 |
| n_vidx_ctl_find_nearest_d128_k10 | 284.7 | 291.6 | 1.015 [0.988, 1.095] | 170.5 | 178.8 | 1.033 [1.001, 1.160] | -3700.1 | -11100.2 |
| n_vidx_d128_k1 | 194.5 | 190.7 | 0.979 [0.955, 1.006] | 80.6 | 80.9 | 1.002 [0.957, 1.018] | 3700.1 | 1652.1 |
| n_vidx_d128_k10 | 205.1 | 203.4 | 0.990 [0.985, 0.994] | 93.1 | 93.4 | 1.002 [0.994, 1.006] | 43281.1 | 43608.7 |
| n_vidx_d128_k100 | 357.3 | 355.1 | 0.995 [0.992, 0.996] | 245.3 | 245.5 | 1.002 [0.997, 1.004] | 531032.7 | 529831.3 |
| n_vidx_d128_k10_f64 | 315.0 | 323.6 | 1.063 [1.023, 1.112] | 181.9 | 203.6 | 1.116 [1.082, 1.231] | -52579.0 | -62259.2 |
| n_vidx_d128_k10_filt | 290.4 | 303.8 | 1.043 [1.021, 1.125] | 169.0 | 176.1 | 1.040 [0.986, 1.160] | -29504.9 | -46189.2 |
| n_vidx_d768_k1 | 403.7 | 406.2 | 1.004 [0.985, 1.055] | 290.0 | 286.3 | 1.000 [0.962, 1.089] | -1693.0 | -6908.6 |
| n_vidx_d768_k10 | 412.5 | 410.7 | 0.996 [0.991, 1.025] | 300.3 | 300.5 | 1.001 [0.996, 1.028] | 45042.3 | 57862.8 |
| n_vidx_d768_k100 | 1211.2 | 1208.8 | 0.997 [0.997, 0.998] | 1099.2 | 1098.6 | 0.999 [0.999, 1.000] | 2867541.3 | 2852918.6 |

## Summary

IMPROVED 36, FASTER 11, SAME 32, UNRESOLVED 13, REGRESSION 5, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 1, BUILD-SUSPECT 0, WEAK 73, INVALID 2, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_columns_100, j_col_lf_to_columns_100k, j_col_lf_to_dataframe_100k, j_col_li_to_arrow_100, j_col_li_to_arrow_100k, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_li_to_columns_100k_bs10k, j_col_li_to_dataframe_100k, j_col_rid_to_arrow_100, j_col_rid_to_arrow_100k, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_e2_create_vertices, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_part_load, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_docobj_100k, j_rid_vertex_1, j_sv_off, j_sv_on, n_async_nar_100, n_l1_crud_insert, n_l2_read_point, n_rep_sc_1, n_rep_vec_1, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10, n_vidx_d768_k100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_async_ctl_keys_1k, n_async_nar_1, n_col_map_to_arrow_100k, n_count_1, n_count_100, n_e2_new_edges, n_gb_ctl_count, n_gb_ctl_nested, n_rep_ctl_cmd (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (65 item(s); first: j_col_lf_to_arrow_100: WEAK CI [0.894, 1.453] wider than 0.10 x median 1.156; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK CI [0.712, 1.610] wider than 0.10 x median 0.944; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100k: WEAK CI [1.281, 1.469] wider than 0.10 x median 1.343; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100: WEAK CI [0.922, 1.273] wider than 0.10 x median 1.034; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100k: WEAK CI [0.600, 0.739] wider than 0.10 x median 0.654; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 65
