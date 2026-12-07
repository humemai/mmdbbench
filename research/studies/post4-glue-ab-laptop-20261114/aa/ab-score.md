# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 1374 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1.post3:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.11.1.post3:55b427a51d2e

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 222.8 | 199.1 | 248.6 | 0.991 [0.764, 1.049] | 20 | 1.021 [0.849, 1.259] | WEAK | CI [0.764, 1.049] wider than 0.10 x median 0.991; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 139258.2 | 137486.0 | 135392.1 | 0.972 [0.957, 1.011] | 20 | 0.995 [0.985, 1.019] | UNRESOLVED |  |
| j_col_lf_to_columns_100 | target | #394 | 187.4 | 228.9 | 184.8 | 0.949 [0.899, 1.260] | 20 | 0.934 [0.799, 1.193] | WEAK | CI [0.899, 1.260] wider than 0.10 x median 0.949; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 134159.5 | 132188.6 | 131289.0 | 0.984 [0.952, 1.011] | 20 | 0.973 [0.937, 1.027] | UNRESOLVED |  |
| j_col_lf_to_dataframe_100k | target | #394 | 130106.9 | 127773.0 | 128784.4 | 0.980 [0.940, 1.019] | 20 | 0.986 [0.964, 1.025] | UNRESOLVED |  |
| j_col_li_to_arrow_100 | target | #394 | 402.5 | 454.5 | 431.3 | 1.150 [0.969, 1.368] | 20 | 0.977 [0.779, 1.134] | WEAK | CI [0.969, 1.368] wider than 0.10 x median 1.150; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 166272.0 | 165553.2 | 170544.4 | 1.012 [0.972, 1.036] | 20 | 1.029 [0.996, 1.052] | UNRESOLVED |  |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 146411.5 | 147473.3 | 146343.1 | 0.999 [0.973, 1.028] | 20 | 0.999 [0.982, 1.003] | SAME |  |
| j_col_li_to_columns_100 | target | #394 | 356.8 | 352.1 | 348.1 | 0.944 [0.816, 1.066] | 20 | 1.018 [0.865, 1.118] | WEAK | CI [0.816, 1.066] wider than 0.10 x median 0.944; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 210110.5 | 217817.7 | 235760.5 | 1.017 [0.920, 1.115] | 20 | 1.128 [0.926, 1.251] | WEAK | CI [0.920, 1.115] wider than 0.10 x median 1.017; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 146898.6 | 141421.5 | 147692.9 | 0.946 [0.934, 0.998] | 20 | 1.002 [0.991, 1.023] | UNRESOLVED |  |
| j_col_li_to_dataframe_100k | target | #394 | 144528.4 | 144212.9 | 145392.7 | 0.990 [0.963, 1.024] | 20 | 0.998 [0.987, 1.036] | UNRESOLVED |  |
| j_col_map_to_arrow_100 | control | #394 | 190.0 | 232.1 | 180.7 | 1.022 [0.930, 1.306] | 20 | 0.992 [0.740, 1.174] | WEAK | CI [0.930, 1.306] wider than 0.10 x median 1.022 |
| j_col_map_to_arrow_100k | control | #394 | 130797.2 | 129180.4 | 126113.9 | 0.961 [0.920, 1.010] | 20 | 0.971 [0.924, 1.040] | UNRESOLVED |  |
| j_col_map_to_columns_100 | control | #394 | 190.1 | 167.7 | 222.2 | 0.911 [0.772, 0.968] | 20 | 1.063 [0.861, 1.290] | WEAK | CI [0.772, 0.968] wider than 0.10 x median 0.911 |
| j_col_map_to_columns_100k | control | #394 | 121674.4 | 120220.6 | 117911.2 | 1.002 [0.977, 1.021] | 20 | 0.981 [0.945, 1.007] | SAME |  |
| j_col_rid_to_arrow_100 | target | #394 | 606.9 | 632.0 | 694.5 | 1.039 [0.915, 1.266] | 20 | 1.061 [0.996, 1.136] | WEAK | CI [0.915, 1.266] wider than 0.10 x median 1.039; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 233719.7 | 232255.9 | 233666.3 | 0.990 [0.980, 1.007] | 20 | 0.995 [0.987, 1.010] | SAME |  |
| j_col_rid_to_columns_100 | target | #394 | 803.6 | 823.5 | 816.9 | 1.028 [0.954, 1.104] | 20 | 1.018 [0.934, 1.065] | WEAK | CI [0.954, 1.104] wider than 0.10 x median 1.028; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 290873.0 | 291910.0 | 291008.1 | 0.985 [0.938, 1.071] | 20 | 1.026 [0.913, 1.093] | WEAK | CI [0.938, 1.071] wider than 0.10 x median 0.985; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 210733.0 | 205901.3 | 201936.3 | 0.991 [0.959, 1.011] | 20 | 0.970 [0.953, 0.999] | INVALID | A/A CI [0.953, 0.999] excludes 1.00 and the B/A interval does not lie outside it |
| j_ctl_point | control | control | 31.965 | 32.008 | 31.931 | 1.014 [0.957, 1.074] | 18 | 1.012 [0.953, 1.043] | WEAK | CI [0.957, 1.074] wider than 0.10 x median 1.014 |
| j_e2_create_vertices | guard | GUARD | 36.773 | 37.758 | 38.661 | 0.989 [0.972, 1.087] | 18 | 1.009 [0.983, 1.049] | WEAK | CI [0.972, 1.087] wider than 0.10 x median 0.989 |
| j_e2_float_arrays | guard | GUARD | 2.417 | 2.430 | 2.391 | 1.006 [0.990, 1.022] | 18 | 0.994 [0.987, 1.006] | SAME |  |
| j_e2_hybrid_op | guard | GUARD | 1791.0 | 1830.3 | 1855.3 | 1.000 [0.974, 1.046] | 18 | 1.033 [0.975, 1.057] | UNRESOLVED |  |
| j_e2_new_edges | control | GUARD | 6.884 | 6.107 | 6.522 | 0.958 [0.837, 1.043] | 18 | 0.958 [0.819, 1.001] | WEAK | CI [0.837, 1.043] wider than 0.10 x median 0.958 |
| j_gb_ctl_count | control | control of #391 | 3.810 | 3.789 | 3.840 | 0.993 [0.923, 1.198] | 16 | 1.004 [0.874, 1.076] | WEAK | CI [0.923, 1.198] wider than 0.10 x median 0.993 |
| j_gb_ctl_nested | control | control of #391 | 14.419 | 14.131 | 13.736 | 0.954 [0.874, 1.051] | 16 | 0.971 [0.920, 1.010] | WEAK | CI [0.874, 1.051] wider than 0.10 x median 0.954 |
| j_gb_e_1 | target | #391 | 14.334 | 13.722 | 14.739 | 0.982 [0.780, 1.265] | 16 | 1.063 [0.921, 1.111] | WEAK | CI [0.780, 1.265] wider than 0.10 x median 0.982; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 2.559 | 2.412 | 2.535 | 0.905 [0.836, 1.027] | 16 | 0.947 [0.782, 1.063] | WEAK | CI [0.836, 1.027] wider than 0.10 x median 0.905; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 326.2 | 323.6 | 323.7 | 0.989 [0.953, 1.038] | 16 | 1.031 [0.972, 1.071] | UNRESOLVED |  |
| j_gb_v_100 | target | #391 | 11.798 | 12.097 | 11.662 | 1.009 [0.984, 1.067] | 16 | 0.994 [0.903, 1.057] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100k | target | #391 | 7.473 | 7.754 | 7.712 | 1.004 [0.864, 1.056] | 16 | 0.975 [0.889, 1.059] | WEAK | CI [0.864, 1.056] wider than 0.10 x median 1.004; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 7.969 | 8.284 | 8.231 | 1.011 [0.949, 1.085] | 16 | 1.046 [0.990, 1.118] | WEAK | CI [0.949, 1.085] wider than 0.10 x median 1.011; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 5.278 | 5.386 | 5.321 | 0.997 [0.893, 1.186] | 16 | 1.011 [0.926, 1.059] | WEAK | CI [0.893, 1.186] wider than 0.10 x median 0.997; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_ctl_decimal_10k | control | control of #392 | 3.040 | 2.995 | 2.640 | 0.976 [0.849, 1.130] | 17 | 0.928 [0.866, 0.979] | WEAK | CI [0.849, 1.130] wider than 0.10 x median 0.976 |
| j_im_narrow_1 | target | #392 | 250.9 | 252.2 | 254.3 | 1.008 [0.978, 1.026] | 17 | 1.005 [0.987, 1.045] | SAME |  |
| j_im_narrow_100 | target | #392 | 10.308 | 11.173 | 10.361 | 0.989 [0.920, 1.052] | 17 | 0.945 [0.884, 1.021] | WEAK | CI [0.920, 1.052] wider than 0.10 x median 0.989; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100k | target | #392 | 2.854 | 2.948 | 2.968 | 1.061 [0.922, 1.132] | 17 | 1.065 [0.930, 1.180] | WEAK | CI [0.922, 1.132] wider than 0.10 x median 1.061; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_10k | target | #392 | 5.451 | 5.312 | 5.569 | 0.988 [0.930, 1.054] | 17 | 1.041 [0.961, 1.073] | WEAK | CI [0.930, 1.054] wider than 0.10 x median 0.988; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_par_100k | target | #392 | 4.366 | 4.128 | 4.296 | 0.967 [0.880, 0.988] | 17 | 0.982 [0.961, 1.040] | WEAK | CI [0.880, 0.988] wider than 0.10 x median 0.967 |
| j_im_wide_100 | target | #392 | 18.175 | 18.416 | 18.106 | 1.016 [0.885, 1.051] | 17 | 0.936 [0.898, 1.083] | WEAK | CI [0.885, 1.051] wider than 0.10 x median 1.016; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100k | target | #392 | 8.956 | 9.561 | 9.036 | 1.072 [0.961, 1.095] | 17 | 1.011 [0.965, 1.047] | WEAK | CI [0.961, 1.095] wider than 0.10 x median 1.072 |
| j_im_wide_10k | target | #392 | 10.102 | 10.135 | 10.514 | 1.051 [0.884, 1.226] | 17 | 1.025 [0.889, 1.195] | WEAK | CI [0.884, 1.226] wider than 0.10 x median 1.051; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_widenull_10k | target | #392 | 11.585 | 11.997 | 10.478 | 1.040 [0.935, 1.130] | 17 | 0.892 [0.813, 1.066] | WEAK | CI [0.935, 1.130] wider than 0.10 x median 1.040; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_delete | guard | GUARD | 217.6 | 210.2 | 195.7 | 1.015 [0.937, 1.051] | 20 | 0.960 [0.806, 1.038] | WEAK | CI [0.937, 1.051] wider than 0.10 x median 1.015; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 88.275 | 84.469 | 86.684 | 0.950 [0.844, 1.126] | 20 | 0.987 [0.770, 1.196] | WEAK | CI [0.844, 1.126] wider than 0.10 x median 0.950; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 32.010 | 29.607 | 29.394 | 0.941 [0.864, 0.983] | 20 | 0.957 [0.867, 1.023] | WEAK | CI [0.864, 0.983] wider than 0.10 x median 0.941; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 91.097 | 99.538 | 92.166 | 1.097 [1.001, 1.223] | 20 | 0.983 [0.872, 1.169] | WEAK | CI [1.001, 1.223] wider than 0.10 x median 1.097; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 5.883 | 6.096 | 5.837 | 1.038 [0.999, 1.120] | 20 | 1.002 [0.930, 1.082] | WEAK | CI [0.999, 1.120] wider than 0.10 x median 1.038; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 339.9 | 356.4 | 336.6 | 1.017 [0.957, 1.102] | 20 | 0.956 [0.886, 1.060] | WEAK | CI [0.957, 1.102] wider than 0.10 x median 1.017; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 11.030 | 11.064 | 10.959 | 1.007 [0.989, 1.051] | 20 | 0.997 [0.957, 1.025] | UNRESOLVED |  |
| j_l1_payment | guard | GUARD | 198.2 | 188.2 | 185.2 | 0.970 [0.910, 1.062] | 20 | 0.985 [0.904, 1.074] | WEAK | CI [0.910, 1.062] wider than 0.10 x median 0.970; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 24.619 | 22.218 | 24.114 | 0.978 [0.834, 1.048] | 19 | 0.974 [0.903, 1.078] | WEAK | CI [0.834, 1.048] wider than 0.10 x median 0.978; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 634.7 | 615.8 | 645.7 | 0.962 [0.896, 1.070] | 19 | 1.063 [0.969, 1.106] | WEAK | CI [0.896, 1.070] wider than 0.10 x median 0.962; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 7.064 | 6.772 | 7.063 | 0.998 [0.906, 1.049] | 19 | 1.008 [0.958, 1.058] | WEAK | CI [0.906, 1.049] wider than 0.10 x median 0.998 |
| j_l2_new_edges | guard | GUARD | 2.577 | 2.620 | 2.670 | 1.004 [0.887, 1.074] | 19 | 0.985 [0.883, 1.119] | WEAK | CI [0.887, 1.074] wider than 0.10 x median 1.004; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 161.1 | 169.1 | 161.2 | 1.136 [0.908, 1.264] | 19 | 0.924 [0.805, 1.042] | WEAK | CI [0.908, 1.264] wider than 0.10 x median 1.136; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 75.084 | 60.562 | 75.815 | 0.961 [0.790, 1.076] | 19 | 0.984 [0.696, 1.165] | WEAK | CI [0.790, 1.076] wider than 0.10 x median 0.961; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 161.3 | 152.4 | 156.0 | 0.952 [0.856, 0.994] | 19 | 0.884 [0.804, 1.160] | WEAK | CI [0.856, 0.994] wider than 0.10 x median 0.952; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 678.3 | 676.2 | 658.8 | 1.005 [0.970, 1.049] | 19 | 0.961 [0.924, 1.063] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 36.306 | 35.798 | 35.216 | 0.954 [0.942, 0.999] | 19 | 0.978 [0.953, 1.021] | UNRESOLVED |  |
| j_l3_delete | guard | GUARD | 56.378 | 53.667 | 53.406 | 0.928 [0.805, 0.994] | 19 | 0.931 [0.804, 0.988] | WEAK | CI [0.805, 0.994] wider than 0.10 x median 0.928; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 44.642 | 45.430 | 45.432 | 0.992 [0.942, 1.061] | 19 | 1.014 [0.891, 1.073] | WEAK | CI [0.942, 1.061] wider than 0.10 x median 0.992; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 853.2 | 812.4 | 848.5 | 0.922 [0.910, 1.036] | 19 | 1.001 [0.913, 1.082] | WEAK | CI [0.910, 1.036] wider than 0.10 x median 0.922; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 1.545 | 1.401 | 1.540 | 0.906 [0.774, 1.145] | 17 | 0.978 [0.782, 1.181] | WEAK | CI [0.774, 1.145] wider than 0.10 x median 0.906 |
| j_ne_np_1 | target | #396 | 373.4 | 377.5 | 381.1 | 0.996 [0.916, 1.090] | 17 | 0.959 [0.878, 1.161] | WEAK | CI [0.916, 1.090] wider than 0.10 x median 0.996; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_100 | target | #396 | 30.789 | 31.225 | 31.448 | 1.007 [0.961, 1.082] | 17 | 1.004 [0.962, 1.054] | WEAK | CI [0.961, 1.082] wider than 0.10 x median 1.007 |
| j_ne_np_10k | target | #396 | 21.274 | 21.894 | 21.275 | 1.017 [0.972, 1.071] | 17 | 1.013 [0.963, 1.056] | UNRESOLVED |  |
| j_ne_p3_1 | target | #396 | 236.5 | 237.6 | 254.7 | 0.964 [0.879, 1.305] | 17 | 0.997 [0.961, 1.163] | WEAK | CI [0.879, 1.305] wider than 0.10 x median 0.964; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_100 | target | #396 | 29.024 | 27.364 | 28.360 | 0.950 [0.910, 1.110] | 17 | 1.019 [0.912, 1.103] | WEAK | CI [0.910, 1.110] wider than 0.10 x median 0.950; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_10k | target | #396 | 23.857 | 23.966 | 23.978 | 0.999 [0.932, 1.037] | 17 | 1.067 [0.972, 1.092] | WEAK | CI [0.932, 1.037] wider than 0.10 x median 0.999; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 5.245 | 5.247 | 5.247 | 1.004 [0.992, 1.026] | 19 | 1.010 [0.998, 1.018] | SAME |  |
| j_rid_doc_1 | target | #395 | 9.640 | 9.819 | 9.735 | 1.019 [0.994, 1.050] | 19 | 1.008 [0.991, 1.017] | UNRESOLVED |  |
| j_rid_doc_100 | target | #395 | 7.074 | 7.092 | 7.091 | 1.000 [0.996, 1.018] | 19 | 1.003 [0.990, 1.013] | SAME |  |
| j_rid_doc_100k | target | #395 | 7.054 | 7.081 | 7.077 | 1.005 [0.987, 1.015] | 19 | 1.000 [0.992, 1.013] | SAME |  |
| j_rid_docobj_100k | target | #395 | 1.566 | 1.567 | 1.549 | 0.994 [0.976, 1.008] | 19 | 0.991 [0.983, 1.010] | SAME |  |
| j_rid_edge_1 | target | #395 | 11.571 | 11.634 | 11.676 | 1.000 [0.980, 1.022] | 19 | 1.008 [0.964, 1.020] | SAME |  |
| j_rid_edge_100 | target | #395 | 7.089 | 7.124 | 7.083 | 1.009 [0.995, 1.014] | 19 | 1.001 [0.992, 1.008] | SAME |  |
| j_rid_edge_100k | target | #395 | 7.119 | 7.122 | 7.135 | 0.996 [0.992, 1.016] | 19 | 1.006 [0.993, 1.010] | SAME |  |
| j_rid_edge_get_100k | target | #395 | 6.542 | 6.421 | 6.397 | 0.994 [0.971, 1.011] | 19 | 0.998 [0.974, 1.022] | SAME |  |
| j_rid_element_get_100k | target | #395 | 6.802 | 6.836 | 6.901 | 1.014 [0.999, 1.028] | 19 | 1.019 [0.999, 1.031] | SAME |  |
| j_rid_vertex_1 | target | #395 | 14.650 | 15.911 | 14.379 | 1.052 [0.964, 1.164] | 19 | 0.977 [0.806, 1.127] | WEAK | CI [0.964, 1.164] wider than 0.10 x median 1.052; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 7.437 | 7.416 | 7.366 | 0.991 [0.970, 1.018] | 19 | 0.990 [0.973, 1.031] | SAME |  |
| j_rid_vertex_100k | target | #395 | 7.055 | 7.114 | 7.019 | 1.012 [0.998, 1.031] | 19 | 1.001 [0.991, 1.014] | UNRESOLVED |  |
| j_rid_vertex_get_100k | target | #395 | 6.346 | 6.316 | 6.341 | 1.004 [0.995, 1.017] | 19 | 1.001 [0.982, 1.013] | SAME |  |
| j_sv_off | guard | GUARD | 9.974 | 9.559 | 9.913 | 0.941 [0.881, 1.007] | 19 | 0.981 [0.910, 1.005] | WEAK | CI [0.881, 1.007] wider than 0.10 x median 0.941 |
| j_sv_on | guard | GUARD | 69.881 | 69.696 | 73.318 | 0.960 [0.877, 1.175] | 19 | 1.088 [0.918, 1.226] | WEAK | CI [0.877, 1.175] wider than 0.10 x median 0.960; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 12.570 | 12.872 | 12.857 | 1.033 [0.965, 1.049] | 20 | 1.017 [0.960, 1.087] | UNRESOLVED |  |
| n_async_nar_1 | control | #393 | 90.839 | 91.500 | 92.415 | 1.002 [0.979, 1.048] | 20 | 1.014 [0.977, 1.043] | UNRESOLVED |  |
| n_async_nar_100 | target | #393 | 11.363 | 11.346 | 11.345 | 1.002 [0.994, 1.010] | 20 | 1.001 [0.996, 1.009] | SAME |  |
| n_async_nar_100k | target | #393 | 11.307 | 11.373 | 11.381 | 1.004 [0.999, 1.005] | 20 | 1.004 [0.996, 1.010] | SAME |  |
| n_async_nar_1k | target | #393 | 11.501 | 11.561 | 11.524 | 1.003 [0.999, 1.006] | 20 | 1.005 [1.001, 1.008] | INVALID | A/A CI [1.001, 1.008] excludes 1.00 and the B/A interval does not lie outside it |
| n_async_nar_cb_100k | target | #393 | 35.238 | 35.370 | 35.356 | 1.003 [0.998, 1.006] | 20 | 0.999 [0.997, 1.006] | SAME |  |
| n_async_nar_cb_1k | target | #393 | 27.305 | 27.256 | 27.274 | 0.998 [0.995, 1.002] | 20 | 1.002 [0.998, 1.006] | SAME |  |
| n_async_wide_100k | target | #393 | 15.204 | 15.225 | 15.196 | 1.003 [0.998, 1.006] | 20 | 1.001 [0.997, 1.004] | SAME |  |
| n_col_lf_to_arrow_100 | target | #394 | 70.003 | 70.340 | 69.948 | 1.007 [1.000, 1.011] | 17 | 0.997 [0.991, 1.003] | SAME |  |
| n_col_lf_to_arrow_100k | target | #394 | 245329.1 | 245062.4 | 245241.7 | 0.997 [0.993, 1.012] | 17 | 1.002 [0.997, 1.012] | SAME |  |
| n_col_lf_to_columns_100 | target | #394 | 40.170 | 40.134 | 40.112 | 1.005 [0.988, 1.010] | 17 | 1.001 [0.992, 1.006] | SAME |  |
| n_col_lf_to_columns_100k | target | #394 | 238466.2 | 237490.8 | 237863.9 | 0.998 [0.989, 1.006] | 17 | 0.995 [0.992, 1.005] | SAME |  |
| n_col_lf_to_dataframe_100k | target | #394 | 241163.2 | 240630.5 | 241076.4 | 0.996 [0.988, 1.012] | 17 | 1.000 [0.992, 1.014] | SAME |  |
| n_col_li_to_arrow_100 | target | #394 | 78.427 | 78.074 | 78.154 | 0.998 [0.990, 0.999] | 17 | 0.997 [0.994, 1.003] | SAME |  |
| n_col_li_to_arrow_100k | target | #394 | 266309.9 | 265903.6 | 268688.7 | 1.003 [0.996, 1.013] | 17 | 1.003 [0.991, 1.015] | SAME |  |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 262491.2 | 263410.9 | 263286.2 | 0.997 [0.987, 1.008] | 17 | 1.003 [0.993, 1.007] | SAME |  |
| n_col_li_to_columns_100 | target | #394 | 38.648 | 38.808 | 38.779 | 0.994 [0.991, 1.009] | 17 | 1.000 [0.993, 1.004] | SAME |  |
| n_col_li_to_columns_100k | target | #394 | 246849.5 | 246251.7 | 248625.7 | 0.999 [0.984, 1.002] | 17 | 1.000 [0.989, 1.016] | SAME |  |
| n_col_li_to_columns_100k_bs10k | target | #394 | 246868.4 | 250136.1 | 250453.4 | 1.016 [0.991, 1.024] | 17 | 1.007 [0.988, 1.022] | SAME |  |
| n_col_li_to_dataframe_100k | target | #394 | 250619.1 | 249599.4 | 250610.8 | 0.998 [0.992, 1.024] | 17 | 1.002 [0.993, 1.015] | SAME |  |
| n_col_map_to_arrow_100 | control | #394 | 68.377 | 68.451 | 68.293 | 0.998 [0.996, 1.005] | 17 | 1.000 [0.995, 1.005] | SAME |  |
| n_col_map_to_arrow_100k | control | #394 | 240454.2 | 236378.8 | 236830.9 | 0.992 [0.976, 0.996] | 17 | 0.980 [0.943, 1.007] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_columns_100 | control | #394 | 38.696 | 38.789 | 38.690 | 1.002 [0.995, 1.006] | 17 | 0.996 [0.993, 1.003] | SAME |  |
| n_col_map_to_columns_100k | control | #394 | 232355.6 | 236977.5 | 239428.1 | 1.013 [0.981, 1.051] | 17 | 1.029 [0.997, 1.067] | UNRESOLVED |  |
| n_col_rid_to_arrow_100 | target | #394 | 71.411 | 71.491 | 71.569 | 1.002 [0.996, 1.004] | 17 | 0.999 [0.996, 1.005] | SAME |  |
| n_col_rid_to_arrow_100k | target | #394 | 228985.7 | 228775.3 | 229238.8 | 0.997 [0.996, 1.005] | 17 | 1.000 [0.992, 1.008] | SAME |  |
| n_col_rid_to_columns_100 | target | #394 | 38.435 | 38.425 | 38.425 | 1.001 [0.997, 1.005] | 17 | 1.000 [0.996, 1.004] | SAME |  |
| n_col_rid_to_columns_100k | target | #394 | 214768.3 | 215151.7 | 214869.0 | 0.999 [0.996, 1.007] | 17 | 1.001 [0.999, 1.006] | SAME |  |
| n_col_rid_to_dataframe_100k | target | #394 | 242461.8 | 243537.5 | 242394.8 | 1.004 [0.993, 1.010] | 17 | 1.002 [0.994, 1.009] | SAME |  |
| n_count_1 | control | #389 | 0.976 | 0.963 | 0.971 | 0.991 [0.955, 1.003] | 17 | 0.993 [0.970, 1.000] | UNRESOLVED |  |
| n_count_100 | control | #389 | 22.889 | 22.714 | 22.741 | 0.995 [0.981, 1.011] | 17 | 0.990 [0.984, 0.995] | SAME |  |
| n_count_100k | target | #389 | 221283.8 | 221261.9 | 220960.0 | 0.999 [0.998, 1.002] | 17 | 0.997 [0.996, 1.001] | SAME |  |
| n_e2_create_vertices | guard | GUARD | 9.362 | 9.351 | 9.295 | 0.998 [0.992, 1.005] | 20 | 0.993 [0.983, 1.005] | SAME |  |
| n_e2_float_arrays | guard | GUARD | 1.379 | 1.354 | 1.342 | 0.983 [0.966, 1.022] | 20 | 0.968 [0.959, 1.003] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 783.6 | 785.4 | 783.8 | 1.002 [0.999, 1.005] | 20 | 0.999 [0.998, 1.004] | SAME |  |
| n_e2_new_edges | control | GUARD | 1.656 | 1.656 | 1.656 | 0.999 [0.989, 1.004] | 20 | 0.999 [0.994, 1.008] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.095 | 1.093 | 1.102 | 0.994 [0.986, 1.004] | 18 | 1.006 [1.000, 1.013] | SAME |  |
| n_gb_ctl_nested | control | control of #390 | 4.059 | 4.060 | 4.109 | 0.995 [0.970, 1.012] | 18 | 1.017 [0.992, 1.029] | SAME |  |
| n_gb_e_1 | control | #390 does not touch new_edges | 13.222 | 13.146 | 13.093 | 0.975 [0.914, 1.040] | 18 | 0.987 [0.947, 1.056] | WEAK | CI [0.914, 1.040] wider than 0.10 x median 0.975 |
| n_gb_e_100 | control | #390 does not touch new_edges | 1.481 | 1.475 | 1.454 | 1.015 [0.952, 1.032] | 18 | 0.991 [0.948, 1.019] | UNRESOLVED |  |
| n_gb_v_1 | target | #390 | 69.986 | 69.660 | 69.114 | 0.997 [0.964, 1.017] | 18 | 0.985 [0.974, 1.025] | UNRESOLVED |  |
| n_gb_v_100 | target | #390 | 4.381 | 4.366 | 4.337 | 1.000 [0.953, 1.275] | 18 | 0.991 [0.964, 1.030] | WEAK | CI [0.953, 1.275] wider than 0.10 x median 1.000 |
| n_gb_v_100k | target | #390 | 3.844 | 3.846 | 3.850 | 0.999 [0.996, 1.003] | 18 | 1.004 [1.000, 1.005] | SAME |  |
| n_gb_vec_100 | target | #390 | 4.791 | 4.775 | 4.806 | 0.996 [0.987, 1.006] | 18 | 0.998 [0.994, 1.014] | SAME |  |
| n_gb_vec_100k | target | #390 | 3.844 | 3.845 | 3.856 | 1.001 [0.990, 1.007] | 18 | 1.003 [0.999, 1.013] | SAME |  |
| n_gb_veclist_100k | target | #390 | 35.441 | 35.416 | 35.461 | 1.000 [0.998, 1.002] | 18 | 1.001 [0.999, 1.003] | SAME |  |
| n_l1_crud_delete | guard | GUARD | 139.6 | 139.8 | 139.1 | 1.002 [0.996, 1.005] | 17 | 1.000 [0.995, 1.002] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 67.224 | 67.051 | 67.209 | 0.997 [0.993, 1.001] | 17 | 0.998 [0.994, 1.007] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.280 | 21.278 | 21.319 | 1.000 [0.989, 1.010] | 17 | 1.002 [0.994, 1.007] | SAME |  |
| n_l1_crud_update | guard | GUARD | 63.952 | 63.791 | 63.869 | 1.001 [0.994, 1.005] | 17 | 1.002 [0.994, 1.012] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.132 | 4.148 | 4.139 | 1.003 [0.998, 1.007] | 17 | 1.002 [0.998, 1.005] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.3 | 167.2 | 167.2 | 0.999 [0.998, 1.002] | 17 | 1.001 [0.997, 1.002] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.404 | 7.429 | 7.445 | 1.012 [0.996, 1.018] | 17 | 1.001 [0.992, 1.006] | SAME |  |
| n_l1_payment | guard | GUARD | 137.0 | 136.6 | 137.0 | 0.998 [0.989, 1.000] | 17 | 1.000 [0.996, 1.006] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 6.048 | 6.045 | 6.022 | 1.000 [0.996, 1.004] | 20 | 0.997 [0.993, 1.001] | SAME |  |
| n_l2_delete | guard | GUARD | 594.5 | 595.4 | 595.6 | 1.001 [0.999, 1.006] | 20 | 1.002 [0.997, 1.006] | SAME |  |
| n_l2_load_total | guard | GUARD | 4.003 | 3.998 | 4.000 | 0.999 [0.996, 1.004] | 20 | 0.999 [0.998, 1.000] | SAME |  |
| n_l2_new_edges | guard | GUARD | 1.421 | 1.418 | 1.424 | 1.000 [0.993, 1.006] | 20 | 1.000 [0.993, 1.006] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 42.868 | 43.045 | 42.784 | 1.003 [0.993, 1.012] | 20 | 0.995 [0.988, 1.004] | SAME |  |
| n_l2_read_point | guard | GUARD | 20.410 | 20.522 | 20.539 | 1.001 [0.994, 1.008] | 20 | 1.005 [1.000, 1.009] | SAME |  |
| n_l2_update | guard | GUARD | 75.257 | 75.131 | 74.967 | 1.003 [0.996, 1.005] | 20 | 0.996 [0.994, 1.006] | SAME |  |
| n_l2_write | guard | GUARD | 449.0 | 450.0 | 449.6 | 1.002 [1.000, 1.006] | 20 | 1.001 [0.997, 1.003] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 10.965 | 10.948 | 10.928 | 0.994 [0.991, 1.000] | 18 | 0.997 [0.991, 1.004] | SAME |  |
| n_l3_delete | guard | GUARD | 39.604 | 39.507 | 39.570 | 0.997 [0.991, 1.001] | 18 | 0.999 [0.984, 1.005] | SAME |  |
| n_l3_insert | guard | GUARD | 30.805 | 30.934 | 30.901 | 1.005 [0.996, 1.015] | 18 | 1.001 [0.990, 1.009] | SAME |  |
| n_l3_search | guard | GUARD | 783.7 | 784.5 | 781.2 | 1.000 [0.995, 1.003] | 18 | 0.997 [0.996, 1.000] | SAME |  |
| n_rep_ctl_cmd | control | control of #397 | 50.153 | 50.177 | 50.133 | 1.000 [0.999, 1.003] | 19 | 1.001 [0.998, 1.005] | SAME |  |
| n_rep_ctl_tx | control | control of #397 and of #384 | 2.885 | 2.853 | 2.880 | 0.991 [0.978, 1.002] | 19 | 1.000 [0.986, 1.006] | SAME |  |
| n_rep_point | target | #397 | 17.766 | 17.750 | 17.782 | 1.001 [0.996, 1.006] | 19 | 1.000 [0.994, 1.008] | SAME |  |
| n_rep_sc_1 | target | #397 | 0.629 | 0.627 | 0.626 | 0.999 [0.983, 1.010] | 19 | 0.988 [0.981, 1.003] | SAME |  |
| n_rep_sc_100 | target | #397 | 0.043 | 0.043 | 0.043 | 0.996 [0.986, 1.008] | 19 | 0.996 [0.984, 1.006] | SAME |  |
| n_rep_sc_100k | target | #397 | 1.897 | 1.897 | 1.894 | 1.000 [0.997, 1.001] | 19 | 0.998 [0.995, 1.001] | SAME |  |
| n_rep_vec_1 | target | #397 | 0.727 | 0.736 | 0.734 | 1.005 [0.996, 1.016] | 19 | 1.017 [0.995, 1.025] | SAME |  |
| n_rep_vec_100 | target | #397 | 0.131 | 0.131 | 0.131 | 0.999 [0.990, 1.005] | 19 | 1.000 [0.991, 1.010] | SAME |  |
| n_rep_vec_100k | target | #397 | 4.422 | 4.432 | 4.414 | 1.002 [0.994, 1.006] | 19 | 0.998 [0.995, 1.000] | SAME |  |
| n_sv_off | guard | GUARD | 52.714 | 52.825 | 52.728 | 1.001 [0.998, 1.005] | 19 | 1.001 [0.995, 1.003] | SAME |  |
| n_sv_on | guard | GUARD | 92.418 | 92.758 | 92.382 | 1.004 [0.999, 1.007] | 19 | 0.998 [0.996, 1.003] | SAME |  |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 2826.5 | 2878.5 | 2541.0 | 0.922 [0.836, 1.235] | 16 | 0.887 [0.818, 1.225] | WEAK | CI [0.836, 1.235] wider than 0.10 x median 0.922 |
| n_vidx_d128_k1 | target | #398 | 1237.2 | 1285.9 | 1128.3 | 1.035 [0.891, 1.194] | 16 | 0.958 [0.861, 1.028] | WEAK | CI [0.891, 1.194] wider than 0.10 x median 1.035; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10 | target | #398 | 3024.5 | 3108.3 | 2941.9 | 1.042 [0.977, 1.128] | 16 | 1.040 [0.910, 1.079] | WEAK | CI [0.977, 1.128] wider than 0.10 x median 1.042; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k100 | target | #398 | 12608.9 | 13279.6 | 13694.6 | 1.214 [0.806, 1.550] | 16 | 1.193 [0.808, 1.395] | WEAK | CI [0.806, 1.550] wider than 0.10 x median 1.214; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_f64 | target | #398 | 2975.0 | 3059.1 | 2912.5 | 1.039 [0.983, 1.128] | 16 | 1.046 [0.908, 1.072] | WEAK | CI [0.983, 1.128] wider than 0.10 x median 1.039; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_filt | target | #398 | 4165.9 | 4129.4 | 3933.0 | 1.023 [0.945, 1.144] | 16 | 0.972 [0.891, 1.070] | WEAK | CI [0.945, 1.144] wider than 0.10 x median 1.023; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k1 | target | #398 | 2680.6 | 2601.3 | 2738.5 | 1.025 [0.900, 1.078] | 16 | 1.056 [0.941, 1.087] | WEAK | CI [0.900, 1.078] wider than 0.10 x median 1.025; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k10 | target | #398 | 3219.2 | 3135.3 | 3286.1 | 1.013 [0.902, 1.070] | 16 | 1.040 [0.961, 1.081] | WEAK | CI [0.902, 1.070] wider than 0.10 x median 1.013; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k100 | target | #398 | 9461.1 | 9388.7 | 9509.0 | 1.002 [0.965, 1.035] | 16 | 1.011 [0.984, 1.026] | UNRESOLVED |  |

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
| #389 | - | n_count_100k (SAME) |
| #390 | - | n_gb_v_1 (UNRESOLVED), n_gb_v_100 (WEAK), n_gb_v_100k (SAME), n_gb_vec_100 (SAME), n_gb_vec_100k (SAME), n_gb_veclist_100k (SAME) |
| #391 | - | j_gb_v_1 (UNRESOLVED), j_gb_v_100 (WEAK), j_gb_v_100k (WEAK), j_gb_vec_100 (WEAK), j_gb_vec_100k (WEAK), j_gb_e_1 (WEAK), j_gb_e_100 (WEAK) |
| #392 | - | j_im_narrow_1 (SAME), j_im_narrow_100 (WEAK), j_im_narrow_10k (WEAK), j_im_narrow_100k (WEAK), j_im_wide_100 (WEAK), j_im_wide_10k (WEAK), j_im_wide_100k (WEAK), j_im_widenull_10k (WEAK), j_im_narrow_par_100k (WEAK) |
| #393 | - | n_async_nar_100 (SAME), n_async_nar_1k (INVALID), n_async_nar_100k (SAME), n_async_nar_cb_1k (SAME), n_async_nar_cb_100k (SAME), n_async_wide_100k (SAME) |
| #394 | - | n_col_rid_to_columns_100 (SAME), n_col_rid_to_arrow_100 (SAME), n_col_rid_to_columns_100k (SAME), n_col_rid_to_arrow_100k (SAME), n_col_li_to_columns_100 (SAME), n_col_li_to_arrow_100 (SAME), n_col_li_to_columns_100k (SAME), n_col_li_to_arrow_100k (SAME), n_col_lf_to_columns_100 (SAME), n_col_lf_to_arrow_100 (SAME), n_col_lf_to_columns_100k (SAME), n_col_lf_to_arrow_100k (SAME), n_col_rid_to_dataframe_100k (SAME), n_col_li_to_dataframe_100k (SAME), n_col_lf_to_dataframe_100k (SAME), n_col_li_to_columns_100k_bs10k (SAME), n_col_li_to_arrow_100k_bs10k (SAME), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_rid_to_arrow_100k (SAME), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (UNRESOLVED), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (UNRESOLVED), j_col_lf_to_arrow_100k (UNRESOLVED), j_col_rid_to_dataframe_100k (INVALID), j_col_li_to_dataframe_100k (UNRESOLVED), j_col_lf_to_dataframe_100k (UNRESOLVED), j_col_li_to_columns_100k_bs10k (UNRESOLVED), j_col_li_to_arrow_100k_bs10k (SAME) |
| #395 | - | j_rid_vertex_1 (WEAK), j_rid_vertex_100 (SAME), j_rid_vertex_100k (UNRESOLVED), j_rid_edge_1 (SAME), j_rid_edge_100 (SAME), j_rid_edge_100k (SAME), j_rid_doc_1 (UNRESOLVED), j_rid_doc_100 (SAME), j_rid_doc_100k (SAME), j_rid_vertex_get_100k (SAME), j_rid_edge_get_100k (SAME), j_rid_element_get_100k (SAME), j_rid_docobj_100k (SAME) |
| #396 | - | j_ne_np_1 (WEAK), j_ne_np_100 (WEAK), j_ne_np_10k (UNRESOLVED), j_ne_p3_1 (WEAK), j_ne_p3_100 (WEAK), j_ne_p3_10k (WEAK) |
| #397 | - | n_rep_point (SAME), n_rep_sc_1 (SAME), n_rep_sc_100 (SAME), n_rep_sc_100k (SAME), n_rep_vec_1 (SAME), n_rep_vec_100 (SAME), n_rep_vec_100k (SAME) |
| #398 | - | n_vidx_d128_k1 (WEAK), n_vidx_d128_k10 (WEAK), n_vidx_d128_k100 (WEAK), n_vidx_d768_k1 (WEAK), n_vidx_d768_k10 (WEAK), n_vidx_d768_k100 (UNRESOLVED), n_vidx_d128_k10_f64 (WEAK), n_vidx_d128_k10_filt (WEAK) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (SAME), n_l2_new_edges (SAME), n_l2_load_total (SAME), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (SAME), n_l2_read_hop1 (SAME), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (SAME), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME), j_l1_part_load (UNRESOLVED), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (SAME), j_e2_create_vertices (WEAK), j_e2_hybrid_op (UNRESOLVED), j_l3_create_vertices (UNRESOLVED), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK), n_sv_off (SAME), n_sv_on (SAME), j_sv_off (WEAK), j_sv_on (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 708.0 | 721.6 | 1.021 [0.951, 1.064] | 619.5 | 635.0 | 1.047 [0.945, 1.139] | 27.3 | 75.1 |
| j_col_lf_to_arrow_100k | 774.6 | 752.9 | 0.992 [0.939, 1.079] | 694.1 | 672.6 | 0.992 [0.932, 1.089] | 25712640.0 | 2044586.7 |
| j_col_lf_to_columns_100 | 710.3 | 717.1 | 1.010 [0.940, 1.050] | 627.2 | 635.4 | 1.011 [0.932, 1.055] | 41.0 | -3454.3 |
| j_col_lf_to_columns_100k | 732.1 | 737.4 | 1.015 [0.940, 1.160] | 638.5 | 644.3 | 1.017 [0.933, 1.186] | 3710293.3 | 3975850.7 |
| j_col_lf_to_dataframe_100k | 927.9 | 937.4 | 0.993 [0.943, 1.080] | 834.7 | 843.5 | 0.993 [0.938, 1.089] | 1237674.7 | 1158485.3 |
| j_col_li_to_arrow_100 | 590.3 | 588.0 | 0.973 [0.918, 1.010] | 474.7 | 402.2 | 0.903 [0.788, 1.189] | 150.2 | -117630.3 |
| j_col_li_to_arrow_100k | 699.1 | 713.6 | 1.029 [0.955, 1.050] | 618.4 | 633.3 | 1.032 [0.950, 1.057] | 23856469.3 | 32364544.0 |
| j_col_li_to_arrow_100k_bs10k | 931.4 | 935.9 | 0.990 [0.935, 1.070] | 848.2 | 852.9 | 0.991 [0.930, 1.078] | 912042.7 | 1261568.0 |
| j_col_li_to_columns_100 | 588.6 | 583.0 | 0.980 [0.925, 1.010] | 507.9 | 501.9 | 0.977 [0.914, 1.011] | 41.0 | 68.3 |
| j_col_li_to_columns_100k | 635.4 | 630.9 | 0.981 [0.930, 1.033] | 528.7 | 526.5 | 0.967 [0.913, 1.009] | 35552597.3 | 39728469.3 |
| j_col_li_to_columns_100k_bs10k | 948.5 | 955.1 | 0.993 [0.938, 1.071] | 850.3 | 858.2 | 0.992 [0.932, 1.079] | 4676949.3 | 4860586.7 |
| j_col_li_to_dataframe_100k | 925.8 | 940.4 | 1.052 [0.964, 1.081] | 821.5 | 837.0 | 1.060 [0.959, 1.092] | 5431296.0 | 5584213.3 |
| j_col_map_to_arrow_100 | 777.1 | 789.0 | 1.009 [0.942, 1.053] | 696.2 | 708.4 | 1.010 [0.937, 1.060] | 95.6 | 129.7 |
| j_col_map_to_arrow_100k | 826.9 | 835.4 | 1.042 [0.948, 1.065] | 746.2 | 754.7 | 1.046 [0.943, 1.072] | 174080.0 | 173397.3 |
| j_col_map_to_columns_100 | 774.9 | 753.2 | 0.964 [0.937, 1.066] | 693.6 | 672.0 | 0.961 [0.930, 1.074] | 61.4 | -1645.2 |
| j_col_map_to_columns_100k | 815.5 | 820.3 | 1.014 [0.943, 1.074] | 718.7 | 723.9 | 1.016 [0.936, 1.085] | 3874133.3 | 4382037.3 |
| j_col_rid_to_arrow_100 | 377.2 | 351.0 | 0.962 [0.907, 1.002] | 290.9 | 270.7 | 0.970 [0.886, 1.003] | 98201.6 | 37219.0 |
| j_col_rid_to_arrow_100k | 589.2 | 583.0 | 0.986 [0.958, 1.010] | 509.0 | 502.8 | 0.984 [0.952, 1.012] | 4150613.3 | 3353941.3 |
| j_col_rid_to_columns_100 | 366.3 | 362.4 | 1.021 [0.868, 1.202] | 314.8 | 305.9 | 1.015 [0.851, 1.159] | 175008.4 | 91811.8 |
| j_col_rid_to_columns_100k | 473.5 | 479.9 | 1.003 [0.916, 1.070] | 354.3 | 364.7 | 1.001 [0.935, 1.095] | 16363520.0 | 29263872.0 |
| j_col_rid_to_dataframe_100k | 873.5 | 856.6 | 1.021 [0.947, 1.060] | 792.5 | 775.7 | 1.023 [0.942, 1.067] | 7509.3 | 2730.7 |
| j_ctl_point | 246.8 | 277.1 | 0.994 [0.842, 1.195] | 200.0 | 230.4 | 1.014 [0.770, 1.233] | 2599.9 | 4161.9 |
| j_e2_create_vertices | 256.6 | 257.9 | 1.001 [0.970, 1.053] | 209.2 | 210.5 | 1.001 [0.964, 1.084] | 4207.5 | 4285.8 |
| j_e2_float_arrays | 175.9 | 176.9 | 1.005 [0.986, 1.042] | 128.6 | 129.7 | 1.007 [0.980, 1.057] | 360.4 | 359.5 |
| j_e2_hybrid_op | 466.2 | 436.1 | 1.005 [0.899, 1.166] | 389.3 | 387.1 | 1.017 [0.907, 1.383] | 63742.0 | 71213.1 |
| j_e2_new_edges | 333.6 | 323.0 | 1.005 [0.906, 1.064] | 277.6 | 274.6 | 1.021 [0.926, 1.049] | 736.0 | 887.9 |
| j_gb_ctl_count | 620.9 | 577.3 | 0.968 [0.911, 1.006] | 573.2 | 529.2 | 0.965 [0.904, 1.007] | 4.1 | 4.1 |
| j_gb_ctl_nested | 609.5 | 570.8 | 0.953 [0.900, 1.000] | 561.9 | 523.1 | 0.949 [0.891, 1.000] | 9.6 | 39.6 |
| j_gb_e_1 | 614.5 | 576.5 | 0.992 [0.874, 1.038] | 566.8 | 525.9 | 0.991 [0.859, 1.041] | 12.3 | 14.3 |
| j_gb_e_100 | 592.7 | 577.2 | 0.965 [0.867, 1.072] | 537.6 | 529.5 | 0.973 [0.857, 1.078] | 4.3 | 3.3 |
| j_gb_v_1 | 248.4 | 236.5 | 0.992 [0.902, 1.005] | 198.0 | 189.2 | 0.981 [0.917, 1.002] | 43274.2 | 33550.3 |
| j_gb_v_100 | 255.1 | 249.4 | 0.945 [0.870, 1.005] | 206.8 | 201.4 | 0.958 [0.847, 1.006] | 3471.0 | 1691.6 |
| j_gb_v_100k | 510.1 | 503.9 | 0.981 [0.948, 1.016] | 462.4 | 454.2 | 0.980 [0.932, 1.018] | 2515.3 | 2431.7 |
| j_gb_vec_100 | 381.0 | 380.0 | 0.992 [0.735, 1.135] | 333.3 | 332.0 | 0.991 [0.709, 1.157] | 5.9 | 9.8 |
| j_gb_vec_100k | 511.3 | 502.3 | 0.969 [0.881, 1.008] | 463.7 | 441.3 | 0.955 [0.870, 0.989] | 1187.4 | 1273.8 |
| j_im_ctl_decimal_10k | 554.8 | 545.7 | 0.976 [0.865, 1.159] | 508.0 | 498.9 | 0.974 [0.853, 1.175] | 2080.2 | 1387.5 |
| j_im_narrow_1 | 191.7 | 254.9 | 1.091 [0.954, 1.408] | 140.5 | 208.4 | 1.123 [0.943, 1.586] | 16543.7 | 95473.7 |
| j_im_narrow_100 | 197.1 | 218.7 | 1.012 [0.971, 1.162] | 141.5 | 141.3 | 0.999 [0.955, 1.021] | 400.2 | -3010.2 |
| j_im_narrow_100k | 415.3 | 410.9 | 1.003 [0.926, 1.051] | 344.7 | 355.6 | 1.026 [0.923, 1.091] | 585.3 | 585.8 |
| j_im_narrow_10k | 276.6 | 267.1 | 0.967 [0.890, 1.036] | 229.1 | 220.3 | 0.960 [0.867, 1.044] | 1633.4 | 1600.6 |
| j_im_narrow_par_100k | 547.0 | 526.8 | 0.993 [0.930, 1.088] | 420.0 | 436.8 | 1.013 [0.912, 1.269] | 149.5 | 198.8 |
| j_im_wide_100 | 400.3 | 409.0 | 1.020 [0.864, 1.128] | 353.5 | 354.7 | 0.904 [0.820, 1.146] | 189.2 | 68.8 |
| j_im_wide_100k | 827.6 | 835.3 | 1.059 [0.860, 1.169] | 763.4 | 788.6 | 1.063 [0.809, 1.189] | 1699.8 | 1361.7 |
| j_im_wide_10k | 515.5 | 475.0 | 0.960 [0.851, 1.087] | 456.7 | 420.2 | 0.966 [0.791, 1.164] | 1665.4 | 2461.7 |
| j_im_widenull_10k | 532.3 | 525.6 | 1.037 [0.930, 1.407] | 435.9 | 436.0 | 1.041 [0.932, 1.175] | 2726.5 | 2656.3 |
| j_l1_crud_delete | 498.0 | 584.7 | 0.999 [0.839, 1.381] | 343.2 | 341.5 | 0.962 [0.814, 1.105] | 325.6 | 88.1 |
| j_l1_crud_insert | 488.3 | 506.6 | 0.990 [0.798, 1.234] | 338.8 | 330.2 | 0.931 [0.670, 1.054] | 27.6 | 25.6 |
| j_l1_crud_read | 386.6 | 378.8 | 0.922 [0.698, 1.057] | 335.1 | 331.8 | 0.933 [0.821, 1.081] | 16.4 | 10.2 |
| j_l1_crud_update | 419.4 | 475.6 | 1.010 [0.901, 1.196] | 342.8 | 342.8 | 1.003 [0.881, 1.144] | 105.5 | 2103.3 |
| j_l1_li_load | 465.6 | 457.6 | 0.932 [0.906, 1.044] | 418.1 | 397.0 | 0.926 [0.863, 1.036] | 406.7 | 296.1 |
| j_l1_new_order | 517.7 | 530.4 | 1.032 [0.961, 1.088] | 339.2 | 371.1 | 1.006 [0.899, 1.146] | -52075.5 | -36984.8 |
| j_l1_part_load | 419.6 | 393.1 | 0.954 [0.860, 1.095] | 314.2 | 309.7 | 0.996 [0.810, 1.227] | 1023.6 | 972.8 |
| j_l1_payment | 553.5 | 525.3 | 0.945 [0.825, 1.073] | 430.1 | 457.6 | 0.991 [0.796, 1.156] | 1871.9 | 285.7 |
| j_l2_create_vertices | 265.6 | 263.1 | 0.970 [0.951, 1.014] | 217.7 | 211.7 | 0.964 [0.943, 0.984] | 3604.7 | 4057.5 |
| j_l2_delete | 706.9 | 693.2 | 1.005 [0.951, 1.102] | 660.1 | 628.1 | 1.004 [0.930, 1.092] | 104798.2 | 60508.2 |
| j_l2_load_total | 434.9 | 444.8 | 1.050 [0.946, 1.134] | 357.2 | 394.0 | 1.036 [0.981, 1.147] | 294.8 | 473.8 |
| j_l2_new_edges | 343.0 | 323.4 | 1.003 [0.906, 1.084] | 296.1 | 270.6 | 1.003 [0.875, 1.100] | 591.3 | 923.5 |
| j_l2_read_hop1 | 610.0 | 644.3 | 1.005 [0.942, 1.097] | 415.5 | 597.4 | 1.005 [0.924, 1.114] | 966.7 | 1044.5 |
| j_l2_read_point | 715.4 | 637.2 | 0.989 [0.935, 1.080] | 668.5 | 590.2 | 0.989 [0.930, 1.085] | 262.1 | 270.3 |
| j_l2_update | 424.9 | 489.9 | 1.106 [1.003, 1.457] | 378.0 | 391.6 | 1.042 [0.814, 1.504] | 1202.2 | 1073.2 |
| j_l2_write | 520.7 | 582.5 | 1.196 [1.068, 1.297] | 373.7 | 441.9 | 1.115 [1.001, 1.369] | 3407.9 | 10774.5 |
| j_l3_create_vertices | 288.8 | 290.6 | 0.969 [0.912, 1.047] | 241.4 | 231.4 | 0.949 [0.872, 1.057] | 5560.5 | 4832.1 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 436.7 | 426.0 | 1.000 [0.930, 1.089] | 385.0 | 376.9 | 1.000 [0.925, 1.101] | 1157.6 | 1213.4 |
| j_l3_search | 394.3 | 391.1 | 1.019 [0.926, 1.060] | 345.3 | 342.1 | 1.021 [0.917, 1.069] | 7438.3 | 9113.6 |
| j_ne_ctl_gb_10k | 333.7 | 333.1 | 0.968 [0.907, 1.003] | 285.0 | 281.9 | 0.983 [0.900, 1.019] | 35.2 | 31.4 |
| j_ne_np_1 | 374.8 | 356.0 | 0.974 [0.924, 0.989] | 328.2 | 307.8 | 0.960 [0.897, 0.978] | 180592.6 | 158527.5 |
| j_ne_np_100 | 372.5 | 365.6 | 0.988 [0.942, 1.034] | 221.3 | 191.2 | 0.965 [0.768, 1.016] | 81.5 | -4682.1 |
| j_ne_np_10k | 348.3 | 327.4 | 0.905 [0.850, 0.985] | 258.7 | 218.7 | 0.896 [0.749, 0.959] | 770.2 | 604.3 |
| j_ne_p3_1 | 435.4 | 420.1 | 0.983 [0.886, 1.046] | 365.1 | 372.6 | 0.994 [0.873, 1.191] | 72880.1 | 143310.8 |
| j_ne_p3_100 | 416.1 | 424.6 | 0.932 [0.855, 1.074] | 310.9 | 233.9 | 0.968 [0.704, 1.696] | 7.0 | 27.0 |
| j_ne_p3_10k | 423.9 | 403.0 | 0.975 [0.854, 1.084] | 293.7 | 284.4 | 0.952 [0.761, 1.017] | 930.5 | 1342.0 |
| j_rid_ctl_get_100k | 712.1 | 699.7 | 0.988 [0.778, 1.390] | 612.0 | 648.8 | 1.024 [0.790, 1.151] | 0.1 | 0.1 |
| j_rid_doc_1 | 577.4 | 571.5 | 0.986 [0.673, 1.027] | 529.7 | 524.6 | 0.985 [0.654, 1.030] | 10.9 | 10.9 |
| j_rid_doc_100 | 566.4 | 580.9 | 0.994 [0.980, 1.009] | 519.3 | 524.5 | 0.996 [0.979, 1.010] | 1.5 | 0.5 |
| j_rid_doc_100k | 567.8 | 585.5 | 0.996 [0.977, 1.045] | 521.0 | 538.5 | 0.996 [0.976, 1.049] | 0.1 | 0.1 |
| j_rid_docobj_100k | 676.5 | 701.3 | 0.993 [0.801, 1.389] | 629.0 | 652.8 | 0.992 [0.790, 1.417] | 0.0 | 0.0 |
| j_rid_edge_1 | 553.3 | 700.4 | 0.996 [0.975, 1.293] | 506.4 | 653.5 | 0.995 [0.972, 1.321] | 13.7 | 16.4 |
| j_rid_edge_100 | 554.4 | 564.1 | 0.996 [0.975, 1.026] | 507.5 | 516.5 | 0.996 [0.972, 1.029] | 2.0 | 2.2 |
| j_rid_edge_100k | 577.4 | 571.4 | 0.986 [0.694, 1.027] | 529.7 | 524.5 | 0.985 [0.676, 1.030] | 0.1 | 0.8 |
| j_rid_edge_get_100k | 604.1 | 646.4 | 0.993 [0.780, 1.103] | 553.6 | 596.9 | 0.992 [0.767, 1.112] | 7.5 | 7.0 |
| j_rid_element_get_100k | 640.0 | 704.6 | 1.037 [0.801, 1.350] | 590.4 | 655.0 | 1.038 [0.789, 1.382] | 4.8 | 7.0 |
| j_rid_vertex_1 | 766.2 | 722.6 | 0.947 [0.867, 1.120] | 719.2 | 667.4 | 0.928 [0.832, 1.139] | 341.3 | 355.0 |
| j_rid_vertex_100 | 658.2 | 563.6 | 0.981 [0.800, 1.149] | 506.0 | 507.1 | 0.992 [0.882, 1.370] | 3.0 | 4.4 |
| j_rid_vertex_100k | 565.7 | 727.3 | 0.997 [0.975, 1.350] | 506.3 | 651.7 | 0.997 [0.974, 1.325] | 2.3 | 2.4 |
| j_rid_vertex_get_100k | 599.6 | 594.6 | 0.990 [0.941, 1.044] | 549.8 | 545.0 | 0.991 [0.935, 1.046] | 17.5 | 38.6 |
| j_sv_off | 198.1 | 198.4 | 1.002 [0.989, 1.023] | 151.2 | 151.5 | 1.003 [0.985, 1.030] | 425.4 | 403.7 |
| j_sv_on | 375.4 | 379.7 | 1.014 [0.956, 1.045] | 325.0 | 328.9 | 1.019 [0.950, 1.054] | 30670.4 | 29904.1 |
| n_async_ctl_keys_1k | 200.8 | 201.2 | 1.002 [0.998, 1.005] | 133.6 | 133.9 | 1.003 [0.996, 1.008] | 0.0 | 0.0 |
| n_async_nar_1 | 147.0 | 147.0 | 1.000 [1.000, 1.001] | 81.8 | 81.8 | 1.000 [1.000, 1.000] | 74416.1 | 74407.9 |
| n_async_nar_100 | 147.8 | 147.8 | 1.000 [0.999, 1.000] | 81.9 | 81.8 | 1.000 [0.999, 1.000] | 0.8 | 0.8 |
| n_async_nar_100k | 215.2 | 215.0 | 1.000 [0.999, 1.001] | 148.4 | 148.3 | 1.000 [0.999, 1.000] | 656.6 | 656.5 |
| n_async_nar_1k | 152.0 | 151.9 | 1.000 [0.999, 1.000] | 85.8 | 85.8 | 1.000 [0.999, 1.000] | 413.7 | 413.7 |
| n_async_nar_cb_100k | 336.7 | 336.9 | 1.001 [0.999, 1.002] | 165.4 | 165.5 | 1.002 [0.993, 1.009] | 710.9 | 708.8 |
| n_async_nar_cb_1k | 170.5 | 170.6 | 1.000 [0.998, 1.000] | 97.7 | 97.7 | 1.000 [0.997, 1.002] | -641.6 | -595.4 |
| n_async_wide_100k | 276.3 | 276.5 | 1.000 [0.998, 1.003] | 208.2 | 208.3 | 1.000 [0.997, 1.003] | 993.9 | 990.0 |
| n_col_lf_to_arrow_100 | 253.3 | 253.3 | 0.999 [0.994, 1.003] | 147.9 | 147.4 | 1.001 [0.987, 1.001] | 47.8 | 54.6 |
| n_col_lf_to_arrow_100k | 273.4 | 273.6 | 1.000 [0.995, 1.003] | 166.8 | 166.2 | 0.992 [0.982, 1.009] | 1053354.7 | 1064277.3 |
| n_col_lf_to_columns_100 | 258.8 | 257.9 | 1.000 [0.993, 1.008] | 148.8 | 148.3 | 0.997 [0.990, 1.003] | -12137.8 | -14438.4 |
| n_col_lf_to_columns_100k | 288.0 | 287.8 | 0.998 [0.992, 1.005] | 170.8 | 171.2 | 0.994 [0.985, 1.005] | 5324117.3 | 4768426.7 |
| n_col_lf_to_dataframe_100k | 298.9 | 299.5 | 1.006 [0.997, 1.011] | 179.3 | 180.8 | 1.003 [0.976, 1.021] | 3137536.0 | 2848768.0 |
| n_col_li_to_arrow_100 | 267.9 | 268.2 | 1.001 [0.992, 1.004] | 161.7 | 161.5 | 1.000 [0.986, 1.004] | -3386.0 | -3386.0 |
| n_col_li_to_arrow_100k | 269.2 | 269.7 | 1.001 [0.994, 1.006] | 160.4 | 160.3 | 0.997 [0.984, 1.012] | -3413.3 | -167253.3 |
| n_col_li_to_arrow_100k_bs10k | 288.2 | 287.5 | 1.004 [0.978, 1.009] | 179.7 | 179.5 | 0.998 [0.958, 1.017] | 803498.7 | 703829.3 |
| n_col_li_to_columns_100 | 269.4 | 269.5 | 1.001 [0.991, 1.004] | 162.7 | 162.5 | 1.000 [0.986, 1.006] | 3508.9 | 3508.9 |
| n_col_li_to_columns_100k | 305.2 | 305.6 | 1.000 [0.996, 1.004] | 184.1 | 183.9 | 0.998 [0.987, 1.004] | 7150933.3 | 7368021.3 |
| n_col_li_to_columns_100k_bs10k | 316.9 | 317.3 | 1.004 [0.996, 1.011] | 194.6 | 194.8 | 1.005 [0.995, 1.014] | 6470314.7 | 6546090.7 |
| n_col_li_to_dataframe_100k | 318.8 | 319.1 | 1.005 [1.000, 1.009] | 195.9 | 195.4 | 1.012 [0.998, 1.023] | 6338560.0 | 7444480.0 |
| n_col_map_to_arrow_100 | 265.0 | 264.6 | 0.997 [0.992, 0.999] | 159.8 | 159.3 | 0.995 [0.982, 0.997] | 102.4 | 68.3 |
| n_col_map_to_arrow_100k | 284.8 | 284.7 | 0.996 [0.988, 1.005] | 172.8 | 174.2 | 0.999 [0.978, 1.019] | 952320.0 | 823978.7 |
| n_col_map_to_columns_100 | 272.8 | 268.8 | 0.989 [0.978, 0.998] | 160.8 | 160.8 | 0.996 [0.983, 1.001] | -24507.7 | -21961.4 |
| n_col_map_to_columns_100k | 313.1 | 314.3 | 0.999 [0.987, 1.033] | 188.6 | 189.4 | 1.009 [0.991, 1.029] | 5747370.7 | 6300330.7 |
| n_col_rid_to_arrow_100 | 271.0 | 271.0 | 1.000 [1.000, 1.001] | 159.9 | 159.9 | 1.000 [0.996, 1.000] | -24343.9 | -24357.5 |
| n_col_rid_to_arrow_100k | 285.0 | 285.2 | 1.000 [0.992, 1.002] | 172.0 | 171.6 | 1.000 [0.983, 1.010] | -3129344.0 | -3129344.0 |
| n_col_rid_to_columns_100 | 179.0 | 180.8 | 1.001 [1.000, 1.011] | 106.3 | 106.6 | 1.000 [1.000, 1.019] | -3427.0 | -3427.0 |
| n_col_rid_to_columns_100k | 278.1 | 278.1 | 1.000 [0.999, 1.001] | 168.3 | 167.6 | 0.995 [0.992, 1.003] | 1912832.0 | 1846613.3 |
| n_col_rid_to_dataframe_100k | 294.9 | 295.7 | 1.000 [0.999, 1.005] | 182.3 | 183.1 | 1.006 [0.994, 1.029] | 284672.0 | 941397.3 |
| n_count_1 | 180.7 | 180.6 | 1.000 [0.995, 1.001] | 99.4 | 99.4 | 1.000 [0.990, 1.000] | -3128.3 | -3128.3 |
| n_count_100 | 170.6 | 170.6 | 1.000 [0.994, 1.001] | 92.9 | 92.9 | 1.000 [0.989, 1.000] | -3805.2 | -3805.2 |
| n_count_100k | 165.2 | 165.0 | 0.999 [0.997, 1.004] | 82.7 | 82.6 | 1.000 [0.988, 1.000] | -2349465.6 | -2346188.8 |
| n_e2_create_vertices | 200.7 | 200.7 | 1.000 [1.000, 1.001] | 129.3 | 129.4 | 1.000 [1.000, 1.000] | 3514.8 | 3520.6 |
| n_e2_float_arrays | 116.3 | 116.3 | 1.000 [1.000, 1.000] | 49.5 | 49.5 | 1.000 [1.000, 1.000] | 73.3 | 73.3 |
| n_e2_hybrid_op | 276.4 | 280.9 | 1.016 [0.994, 1.030] | 187.8 | 190.2 | 1.017 [0.992, 1.047] | 14684.2 | 14131.2 |
| n_e2_new_edges | 217.0 | 217.2 | 1.000 [1.000, 1.002] | 144.5 | 144.7 | 1.000 [1.000, 1.002] | 201.9 | 203.0 |
| n_gb_ctl_count | 402.5 | 402.8 | 1.000 [0.996, 1.007] | 330.7 | 330.6 | 1.000 [0.996, 1.008] | 0.0 | 0.0 |
| n_gb_ctl_nested | 397.6 | 398.1 | 0.999 [0.997, 1.008] | 323.5 | 323.4 | 1.000 [0.995, 1.008] | -906.6 | -907.9 |
| n_gb_e_1 | 408.6 | 408.8 | 1.000 [0.994, 1.007] | 336.8 | 336.7 | 1.000 [0.994, 1.009] | 0.0 | 0.0 |
| n_gb_e_100 | 395.3 | 382.0 | 0.998 [0.988, 1.021] | 322.9 | 310.3 | 0.998 [0.985, 1.025] | 0.0 | 0.0 |
| n_gb_v_1 | 182.3 | 182.3 | 1.000 [0.999, 1.000] | 114.5 | 114.5 | 1.000 [1.000, 1.000] | 32329.7 | 32329.7 |
| n_gb_v_100 | 191.5 | 191.5 | 1.000 [1.000, 1.000] | 122.0 | 122.0 | 1.000 [1.000, 1.000] | 38.9 | 38.9 |
| n_gb_v_100k | 251.2 | 251.2 | 1.000 [0.999, 1.001] | 181.4 | 181.4 | 1.000 [1.000, 1.000] | 479.4 | 479.7 |
| n_gb_vec_100 | 263.1 | 263.9 | 1.001 [0.997, 1.005] | 192.5 | 192.9 | 1.001 [0.996, 1.007] | -51.2 | -51.2 |
| n_gb_vec_100k | 325.1 | 325.6 | 1.003 [0.998, 1.005] | 252.2 | 252.9 | 1.004 [0.997, 1.007] | 541.8 | 539.3 |
| n_gb_veclist_100k | 573.8 | 574.7 | 1.002 [1.000, 1.003] | 501.9 | 503.0 | 1.002 [1.000, 1.003] | 2361.7 | 2380.7 |
| n_l1_crud_delete | 202.1 | 202.4 | 1.003 [0.998, 1.004] | 123.7 | 123.6 | 1.003 [0.989, 1.008] | -2525.2 | -2517.0 |
| n_l1_crud_insert | 203.3 | 203.5 | 1.001 [0.998, 1.004] | 129.3 | 129.4 | 1.002 [0.998, 1.007] | -203.8 | -173.1 |
| n_l1_crud_read | 203.3 | 203.5 | 1.002 [0.999, 1.005] | 129.3 | 129.4 | 1.002 [0.996, 1.007] | 6.1 | -28.7 |
| n_l1_crud_update | 202.7 | 203.1 | 1.003 [0.999, 1.004] | 128.4 | 128.4 | 1.001 [0.995, 1.005] | -553.0 | -571.4 |
| n_l1_li_load | 253.9 | 253.4 | 0.998 [0.996, 1.001] | 181.0 | 180.5 | 0.999 [0.993, 1.002] | 353.9 | 353.2 |
| n_l1_new_order | 244.3 | 243.9 | 0.997 [0.996, 1.002] | 157.4 | 157.0 | 0.997 [0.991, 1.003] | -6277.1 | -6197.2 |
| n_l1_part_load | 200.6 | 200.3 | 0.998 [0.998, 0.999] | 131.5 | 131.2 | 0.997 [0.997, 0.998] | 452.8 | 451.0 |
| n_l1_payment | 231.0 | 230.5 | 0.999 [0.996, 1.002] | 129.2 | 129.0 | 1.002 [0.996, 1.006] | -14945.3 | -14752.8 |
| n_l2_create_vertices | 180.8 | 180.8 | 1.000 [1.000, 1.000] | 111.4 | 111.4 | 1.000 [1.000, 1.000] | 400.2 | 400.2 |
| n_l2_delete | 233.2 | 233.4 | 0.999 [0.998, 1.001] | 138.6 | 138.2 | 0.998 [0.994, 1.000] | 2031.6 | 1579.0 |
| n_l2_load_total | 232.4 | 232.4 | 1.000 [1.000, 1.000] | 156.7 | 156.7 | 1.000 [1.000, 1.000] | 582.7 | 582.7 |
| n_l2_new_edges | 199.7 | 199.6 | 1.000 [1.000, 1.000] | 126.9 | 126.9 | 1.000 [1.000, 1.000] | 214.3 | 214.5 |
| n_l2_read_hop1 | 208.7 | 209.2 | 1.002 [1.001, 1.003] | 128.7 | 129.2 | 1.004 [1.000, 1.004] | 22827.0 | 23298.0 |
| n_l2_read_point | 197.3 | 197.5 | 1.001 [1.000, 1.002] | 117.8 | 117.9 | 1.001 [0.999, 1.003] | 0.0 | 0.0 |
| n_l2_update | 226.3 | 226.2 | 1.000 [0.998, 1.002] | 136.6 | 136.6 | 1.000 [1.000, 1.002] | 2805.8 | 3029.0 |
| n_l2_write | 238.6 | 238.7 | 1.000 [1.000, 1.000] | 133.8 | 133.8 | 1.000 [0.994, 1.004] | -8331.3 | -8515.6 |
| n_l3_create_vertices | 240.3 | 240.3 | 1.000 [1.000, 1.000] | 170.7 | 170.7 | 1.000 [1.000, 1.000] | 6008.7 | 6009.1 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 290.9 | 291.5 | 1.002 [1.000, 1.003] | 204.3 | 204.4 | 1.002 [1.000, 1.004] | 976.4 | 974.8 |
| n_l3_search | 276.6 | 276.9 | 1.001 [1.000, 1.004] | 195.3 | 195.4 | 1.000 [1.000, 1.005] | -909.3 | -905.2 |
| n_rep_ctl_cmd | 264.7 | 265.5 | 1.011 [0.949, 1.074] | 189.6 | 195.0 | 1.016 [0.932, 1.108] | 322.2 | 315.9 |
| n_rep_ctl_tx | 263.6 | 265.3 | 1.011 [0.945, 1.077] | 190.5 | 195.0 | 1.016 [0.927, 1.108] | 0.0 | 0.0 |
| n_rep_point | 194.4 | 194.4 | 1.000 [1.000, 1.000] | 115.8 | 115.7 | 0.999 [0.999, 1.000] | -289.4 | -292.5 |
| n_rep_sc_1 | 187.7 | 187.6 | 1.000 [0.999, 1.000] | 113.8 | 113.7 | 0.999 [0.999, 0.999] | -522.2 | -535.0 |
| n_rep_sc_100 | 185.0 | 184.9 | 0.999 [0.999, 0.999] | 113.5 | 113.0 | 0.999 [0.999, 0.999] | -3.5 | -4.8 |
| n_rep_sc_100k | 228.8 | 228.8 | 1.000 [1.000, 1.000] | 128.7 | 128.9 | 1.000 [1.000, 1.000] | 32.0 | 32.0 |
| n_rep_vec_1 | 174.5 | 174.7 | 1.000 [0.999, 1.001] | 102.8 | 102.9 | 1.000 [0.999, 1.000] | -131.1 | -131.1 |
| n_rep_vec_100 | 174.0 | 174.2 | 1.000 [0.999, 1.001] | 97.1 | 97.4 | 1.000 [0.999, 1.003] | -38.8 | -38.8 |
| n_rep_vec_100k | 333.6 | 333.6 | 1.000 [1.000, 1.000] | 213.2 | 216.6 | 1.019 [0.980, 1.050] | 207.6 | 198.7 |
| n_sv_off | 162.6 | 162.9 | 1.002 [1.001, 1.003] | 95.8 | 96.2 | 1.004 [1.004, 1.004] | 12.7 | 32.2 |
| n_sv_on | 153.5 | 154.1 | 0.999 [0.995, 1.004] | 82.8 | 82.8 | 0.999 [0.991, 1.012] | -678.3 | -725.0 |
| n_vidx_ctl_find_nearest_d128_k10 | 244.7 | 247.2 | 1.017 [0.977, 1.077] | 159.3 | 162.7 | 1.059 [0.952, 1.121] | -17339.7 | -11018.2 |
| n_vidx_d128_k1 | 169.2 | 169.9 | 0.996 [0.969, 1.030] | 87.9 | 88.5 | 0.986 [0.949, 1.029] | 5952.9 | 4478.3 |
| n_vidx_d128_k10 | 176.6 | 176.9 | 0.999 [0.993, 1.006] | 96.0 | 96.1 | 1.002 [0.996, 1.010] | 36235.9 | 37232.6 |
| n_vidx_d128_k100 | 329.2 | 329.5 | 0.997 [0.988, 1.009] | 248.8 | 248.4 | 0.995 [0.985, 1.012] | 532596.1 | 530350.1 |
| n_vidx_d128_k10_f64 | 272.6 | 274.6 | 1.029 [0.960, 1.066] | 169.1 | 176.3 | 1.090 [0.995, 1.123] | -82118.0 | -67106.1 |
| n_vidx_d128_k10_filt | 245.2 | 249.9 | 1.034 [0.978, 1.067] | 157.3 | 161.0 | 1.049 [0.983, 1.121] | -24623.8 | -23715.8 |
| n_vidx_d768_k1 | 361.5 | 366.1 | 1.026 [0.983, 1.050] | 277.6 | 281.4 | 1.031 [0.981, 1.066] | -17967.8 | -16131.4 |
| n_vidx_d768_k10 | 381.9 | 381.5 | 0.998 [0.996, 1.005] | 300.6 | 300.2 | 0.998 [0.996, 1.007] | 106653.0 | 85729.3 |
| n_vidx_d768_k100 | 1180.4 | 1180.3 | 1.000 [0.999, 1.001] | 1099.0 | 1098.8 | 1.000 [0.999, 1.001] | 2909074.8 | 2897687.9 |

## Summary

IMPROVED 0, FASTER 0, SAME 83, UNRESOLVED 22, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, WEAK 67, INVALID 2, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_columns_100, j_col_li_to_arrow_100, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_rid_to_arrow_100, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_col_rid_to_dataframe_100k, j_e2_create_vertices, j_gb_e_1, j_gb_e_100, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_vertex_1, j_sv_off, j_sv_on, n_async_nar_1k, n_gb_v_100, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_col_map_to_arrow_100k (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (59 item(s); first: j_col_lf_to_arrow_100: WEAK CI [0.764, 1.049] wider than 0.10 x median 0.991; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK CI [0.899, 1.260] wider than 0.10 x median 0.949; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100: WEAK CI [0.969, 1.368] wider than 0.10 x median 1.150; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100: WEAK CI [0.816, 1.066] wider than 0.10 x median 0.944; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100k: WEAK CI [0.920, 1.115] wider than 0.10 x median 1.017; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 59
