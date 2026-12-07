# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 1386 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:e83947e64661

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 374.7 | 370.6 | 364.5 | 1.027 [0.943, 1.068] | 14 | 0.959 [0.722, 1.108] | WEAK | CI [0.943, 1.068] wider than 0.10 x median 1.027; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 193190.9 | 194067.4 | 196378.1 | 1.001 [0.979, 1.021] | 14 | 1.015 [0.991, 1.033] | SAME |  |
| j_col_lf_to_columns_100 | target | #394 | 302.7 | 285.0 | 297.6 | 0.979 [0.773, 1.144] | 14 | 0.984 [0.797, 1.266] | WEAK | CI [0.773, 1.144] wider than 0.10 x median 0.979; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 182399.6 | 183715.6 | 183247.3 | 0.983 [0.947, 1.042] | 14 | 0.993 [0.955, 1.015] | UNRESOLVED |  |
| j_col_lf_to_dataframe_100k | target | #394 | 184343.6 | 184015.1 | 187191.1 | 0.991 [0.979, 1.026] | 14 | 1.029 [0.997, 1.067] | SAME |  |
| j_col_li_to_arrow_100 | target | #394 | 640.6 | 646.1 | 683.4 | 1.021 [0.926, 1.227] | 14 | 1.132 [1.024, 1.199] | WEAK | CI [0.926, 1.227] wider than 0.10 x median 1.021; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 231948.2 | 225758.4 | 231131.7 | 0.971 [0.953, 1.023] | 14 | 1.007 [0.974, 1.024] | UNRESOLVED |  |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 221332.3 | 221201.4 | 222515.0 | 1.004 [0.996, 1.019] | 14 | 1.010 [0.995, 1.017] | SAME |  |
| j_col_li_to_columns_100 | target | #394 | 481.5 | 502.3 | 489.3 | 0.947 [0.807, 1.091] | 14 | 0.999 [0.851, 1.136] | WEAK | CI [0.807, 1.091] wider than 0.10 x median 0.947; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 249254.5 | 264631.7 | 255760.1 | 1.076 [0.806, 1.351] | 14 | 0.938 [0.883, 1.062] | WEAK | CI [0.806, 1.351] wider than 0.10 x median 1.076; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 202318.8 | 205894.3 | 203073.3 | 0.998 [0.984, 1.024] | 14 | 1.000 [0.986, 1.011] | SAME |  |
| j_col_li_to_dataframe_100k | target | #394 | 202183.6 | 204924.1 | 202632.0 | 1.001 [0.961, 1.034] | 14 | 1.002 [0.980, 1.011] | UNRESOLVED |  |
| j_col_map_to_arrow_100 | control | #394 | 285.1 | 278.1 | 279.7 | 0.946 [0.833, 0.994] | 14 | 0.914 [0.790, 0.986] | WEAK | CI [0.833, 0.994] wider than 0.10 x median 0.946 |
| j_col_map_to_arrow_100k | control | #394 | 190521.0 | 190734.9 | 193410.4 | 1.010 [0.992, 1.034] | 14 | 1.032 [0.971, 1.060] | UNRESOLVED |  |
| j_col_map_to_columns_100 | control | #394 | 321.7 | 298.1 | 307.9 | 1.067 [0.758, 1.239] | 14 | 1.012 [0.817, 1.120] | WEAK | CI [0.758, 1.239] wider than 0.10 x median 1.067 |
| j_col_map_to_columns_100k | control | #394 | 180621.9 | 185356.5 | 182132.8 | 1.009 [0.986, 1.027] | 14 | 0.999 [0.968, 1.046] | SAME |  |
| j_col_rid_to_arrow_100 | target | #394 | 904.8 | 1025.5 | 1054.0 | 1.071 [0.940, 1.256] | 14 | 1.070 [0.957, 1.205] | WEAK | CI [0.940, 1.256] wider than 0.10 x median 1.071; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 371810.7 | 363886.5 | 369959.6 | 0.972 [0.943, 0.988] | 14 | 0.991 [0.961, 1.029] | UNRESOLVED |  |
| j_col_rid_to_columns_100 | target | #394 | 1170.3 | 1159.1 | 1144.8 | 0.997 [0.935, 1.091] | 14 | 1.054 [0.889, 1.182] | WEAK | CI [0.935, 1.091] wider than 0.10 x median 0.997; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 405140.1 | 404771.1 | 409903.5 | 0.978 [0.900, 1.070] | 14 | 1.029 [0.927, 1.098] | WEAK | CI [0.900, 1.070] wider than 0.10 x median 0.978; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 317193.6 | 320300.8 | 321789.1 | 1.013 [1.001, 1.026] | 14 | 1.008 [0.992, 1.040] | SAME |  |
| j_ctl_point | control | control | 37.774 | 38.315 | 39.398 | 1.037 [0.937, 1.111] | 18 | 1.021 [0.964, 1.054] | WEAK | CI [0.937, 1.111] wider than 0.10 x median 1.037 |
| j_e2_create_vertices | guard | GUARD | 50.035 | 51.694 | 48.937 | 1.026 [0.971, 1.077] | 16 | 0.964 [0.903, 1.031] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_e2_float_arrays | guard | GUARD | 3.092 | 3.067 | 3.090 | 0.989 [0.978, 0.999] | 16 | 1.005 [0.985, 1.013] | SAME |  |
| j_e2_hybrid_op | guard | GUARD | 2469.5 | 2562.5 | 2600.7 | 1.055 [1.006, 1.114] | 16 | 1.046 [0.976, 1.094] | WEAK | CI [1.006, 1.114] wider than 0.10 x median 1.055; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_new_edges | control | GUARD | 9.091 | 9.032 | 8.667 | 1.024 [0.906, 1.102] | 16 | 1.000 [0.869, 1.069] | WEAK | CI [0.906, 1.102] wider than 0.10 x median 1.024 |
| j_gb_ctl_count | control | control of #391 | 5.754 | 5.643 | 5.494 | 1.003 [0.970, 1.037] | 19 | 0.951 [0.871, 1.061] | UNRESOLVED |  |
| j_gb_ctl_nested | control | control of #391 | 21.930 | 21.229 | 21.985 | 1.041 [0.884, 1.147] | 19 | 1.042 [0.939, 1.101] | WEAK | CI [0.884, 1.147] wider than 0.10 x median 1.041 |
| j_gb_e_1 | target | #391 | 18.307 | 18.746 | 17.721 | 0.951 [0.911, 1.147] | 19 | 0.968 [0.900, 1.104] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_gb_e_100 | target | #391 | 3.861 | 4.137 | 4.033 | 1.073 [1.003, 1.203] | 19 | 1.027 [0.881, 1.180] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_gb_v_1 | target | #391 | 477.5 | 475.7 | 480.9 | 1.019 [0.973, 1.036] | 19 | 1.013 [0.935, 1.048] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_v_100 | target | #391 | 16.964 | 16.985 | 16.803 | 1.009 [0.886, 1.090] | 19 | 1.002 [0.881, 1.159] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_v_100k | target | #391 | 10.979 | 10.563 | 10.341 | 0.905 [0.858, 1.072] | 19 | 0.919 [0.884, 1.138] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_vec_100 | target | #391 | 12.010 | 11.710 | 11.818 | 0.969 [0.920, 1.087] | 19 | 1.060 [0.946, 1.150] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_vec_100k | target | #391 | 7.449 | 7.414 | 7.414 | 1.034 [0.976, 1.080] | 19 | 1.040 [0.922, 1.093] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_im_ctl_decimal_10k | control | control of #392 | 4.601 | 4.484 | 4.645 | 1.034 [0.818, 1.096] | 13 | 0.972 [0.934, 1.058] | WEAK | CI [0.818, 1.096] wider than 0.10 x median 1.034 |
| j_im_narrow_1 | target | #392 | 389.6 | 395.5 | 394.2 | 1.007 [0.961, 1.031] | 13 | 1.006 [0.956, 1.045] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_100 | target | #392 | 14.568 | 14.405 | 14.594 | 0.949 [0.910, 1.050] | 13 | 0.997 [0.910, 1.171] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_100k | target | #392 | 4.462 | 4.487 | 4.732 | 1.027 [0.901, 1.040] | 13 | 1.017 [0.933, 1.105] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_10k | target | #392 | 8.140 | 8.101 | 7.985 | 0.987 [0.837, 1.106] | 13 | 0.888 [0.814, 1.068] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_par_100k | target | #392 | 6.303 | 6.246 | 6.291 | 0.986 [0.949, 1.007] | 13 | 0.982 [0.933, 1.023] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumnsParallel, never called |
| j_im_wide_100 | target | #392 | 25.552 | 26.318 | 26.256 | 1.071 [1.007, 1.096] | 13 | 1.002 [0.967, 1.103] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_wide_100k | target | #392 | 13.599 | 13.598 | 13.762 | 0.977 [0.956, 1.059] | 13 | 1.022 [0.994, 1.058] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_wide_10k | target | #392 | 14.478 | 14.525 | 15.287 | 1.025 [0.980, 1.103] | 13 | 1.015 [0.901, 1.143] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_widenull_10k | target | #392 | 16.303 | 16.681 | 16.417 | 1.040 [0.967, 1.059] | 13 | 1.020 [0.919, 1.095] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_l1_crud_delete | guard | GUARD | 283.3 | 281.2 | 274.5 | 0.987 [0.915, 1.240] | 15 | 0.987 [0.825, 1.267] | WEAK | CI [0.915, 1.240] wider than 0.10 x median 0.987; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 114.9 | 107.8 | 109.8 | 0.999 [0.893, 1.195] | 15 | 1.017 [0.885, 1.073] | WEAK | CI [0.893, 1.195] wider than 0.10 x median 0.999; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 33.215 | 31.342 | 31.742 | 0.976 [0.923, 1.035] | 15 | 0.941 [0.921, 1.033] | WEAK | CI [0.923, 1.035] wider than 0.10 x median 0.976; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 125.2 | 118.0 | 131.6 | 0.984 [0.940, 1.058] | 15 | 1.038 [0.935, 1.145] | WEAK | CI [0.940, 1.058] wider than 0.10 x median 0.984; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 8.434 | 8.659 | 8.365 | 1.022 [0.966, 1.110] | 15 | 1.008 [0.947, 1.028] | WEAK | CI [0.966, 1.110] wider than 0.10 x median 1.022 |
| j_l1_new_order | guard | GUARD | 501.6 | 467.9 | 464.6 | 0.955 [0.921, 1.057] | 15 | 0.953 [0.846, 1.120] | WEAK | CI [0.921, 1.057] wider than 0.10 x median 0.955; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 15.717 | 15.420 | 15.323 | 0.983 [0.932, 1.014] | 15 | 0.991 [0.910, 1.023] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_payment | guard | GUARD | 251.7 | 255.9 | 259.7 | 1.018 [0.932, 1.043] | 15 | 1.010 [0.930, 1.098] | WEAK | CI [0.932, 1.043] wider than 0.10 x median 1.018; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 30.716 | 29.615 | 31.586 | 0.964 [0.913, 1.027] | 18 | 1.065 [0.914, 1.233] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_l2_delete | guard | GUARD | 938.7 | 976.9 | 947.9 | 1.021 [0.993, 1.097] | 18 | 0.991 [0.933, 1.100] | WEAK | CI [0.993, 1.097] wider than 0.10 x median 1.021; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 9.429 | 9.206 | 9.253 | 0.998 [0.916, 1.050] | 18 | 1.018 [0.892, 1.065] | WEAK | CI [0.916, 1.050] wider than 0.10 x median 0.998; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 3.906 | 3.806 | 3.612 | 0.981 [0.874, 1.100] | 18 | 0.986 [0.838, 1.085] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_l2_read_hop1 | guard | GUARD | 203.6 | 236.2 | 217.5 | 1.020 [0.884, 1.354] | 18 | 1.101 [0.712, 1.217] | WEAK | CI [0.884, 1.354] wider than 0.10 x median 1.020; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 93.988 | 93.525 | 85.707 | 0.993 [0.881, 1.458] | 18 | 0.923 [0.655, 1.061] | WEAK | CI [0.881, 1.458] wider than 0.10 x median 0.993; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 222.7 | 228.6 | 244.1 | 1.017 [0.911, 1.113] | 18 | 1.113 [1.015, 1.243] | WEAK | CI [0.911, 1.113] wider than 0.10 x median 1.017; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 996.1 | 985.6 | 984.4 | 0.977 [0.924, 1.037] | 18 | 0.958 [0.916, 1.070] | WEAK | CI [0.924, 1.037] wider than 0.10 x median 0.977; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 47.419 | 47.523 | 47.715 | 0.982 [0.971, 1.022] | 17 | 1.019 [0.965, 1.045] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_l3_delete | guard | GUARD | 72.589 | 74.649 | 76.899 | 1.075 [0.986, 1.167] | 17 | 0.990 [0.906, 1.122] | WEAK | CI [0.986, 1.167] wider than 0.10 x median 1.075; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 55.842 | 54.397 | 54.314 | 0.987 [0.919, 1.055] | 17 | 1.004 [0.951, 1.085] | WEAK | CI [0.919, 1.055] wider than 0.10 x median 0.987; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 1140.9 | 1192.8 | 1142.0 | 0.992 [0.889, 1.150] | 17 | 0.949 [0.863, 1.093] | WEAK | CI [0.889, 1.150] wider than 0.10 x median 0.992; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 2.481 | 2.493 | 2.476 | 0.998 [0.880, 1.130] | 17 | 1.004 [0.912, 1.119] | WEAK | CI [0.880, 1.130] wider than 0.10 x median 0.998 |
| j_ne_np_1 | target | #396 | 558.8 | 561.7 | 546.9 | 1.060 [0.917, 1.159] | 17 | 1.022 [0.917, 1.129] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_np_100 | target | #396 | 40.627 | 40.106 | 38.846 | 0.979 [0.941, 1.132] | 17 | 0.989 [0.917, 1.029] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_np_10k | target | #396 | 26.891 | 26.262 | 27.620 | 0.995 [0.896, 1.033] | 17 | 1.040 [0.917, 1.092] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_1 | target | #396 | 366.3 | 322.1 | 341.8 | 0.919 [0.821, 1.081] | 17 | 0.984 [0.902, 1.074] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_100 | target | #396 | 36.835 | 36.457 | 36.650 | 0.956 [0.897, 1.053] | 17 | 0.975 [0.916, 1.063] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_10k | target | #396 | 29.201 | 29.547 | 29.927 | 0.961 [0.891, 1.135] | 17 | 0.999 [0.902, 1.028] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_rid_ctl_get_100k | control | control of #395 | 6.428 | 6.369 | 6.367 | 0.989 [0.980, 1.004] | 13 | 0.994 [0.984, 1.008] | SAME |  |
| j_rid_doc_1 | target | #395 | 11.906 | 8.113 | 11.875 | 0.680 [0.666, 0.688] | 13 | 1.000 [0.983, 1.021] | IMPROVED |  |
| j_rid_doc_100 | target | #395 | 9.279 | 5.813 | 9.386 | 0.626 [0.593, 0.644] | 13 | 1.023 [1.003, 1.050] | IMPROVED |  |
| j_rid_doc_100k | target | #395 | 9.323 | 5.578 | 9.288 | 0.596 [0.592, 0.605] | 13 | 0.994 [0.983, 1.005] | IMPROVED |  |
| j_rid_docobj_100k | target | #395 | 2.152 | 2.137 | 2.139 | 1.005 [0.967, 1.019] | 13 | 0.985 [0.973, 1.018] | PATH-FAIL | probe of arm B: expected j:ReaderCalls.documentRid, never called |
| j_rid_edge_1 | target | #395 | 14.117 | 10.447 | 14.001 | 0.746 [0.714, 0.764] | 13 | 0.995 [0.977, 1.023] | IMPROVED |  |
| j_rid_edge_100 | target | #395 | 9.351 | 5.542 | 9.233 | 0.590 [0.583, 0.595] | 13 | 0.988 [0.976, 1.005] | IMPROVED |  |
| j_rid_edge_100k | target | #395 | 9.391 | 5.580 | 9.320 | 0.595 [0.591, 0.600] | 13 | 1.002 [0.990, 1.009] | IMPROVED |  |
| j_rid_edge_get_100k | target | #395 | 8.462 | 6.232 | 8.472 | 0.739 [0.722, 0.763] | 13 | 0.998 [0.990, 1.016] | IMPROVED |  |
| j_rid_element_get_100k | target | #395 | 8.823 | 6.649 | 8.769 | 0.755 [0.740, 0.777] | 13 | 1.003 [0.988, 1.013] | IMPROVED |  |
| j_rid_vertex_1 | target | #395 | 21.300 | 16.301 | 20.369 | 0.759 [0.688, 0.824] | 13 | 1.027 [0.905, 1.086] | WEAK | CI [0.688, 0.824] wider than 0.10 x median 0.759; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 9.714 | 6.073 | 9.483 | 0.621 [0.587, 0.639] | 13 | 0.986 [0.938, 1.008] | IMPROVED |  |
| j_rid_vertex_100k | target | #395 | 9.340 | 5.577 | 9.309 | 0.599 [0.589, 0.605] | 13 | 1.004 [0.990, 1.013] | IMPROVED |  |
| j_rid_vertex_get_100k | target | #395 | 8.317 | 6.114 | 8.369 | 0.738 [0.724, 0.756] | 13 | 1.010 [1.008, 1.021] | IMPROVED |  |
| j_sv_off | guard | GUARD | 11.651 | 12.059 | 13.645 | 1.025 [0.956, 1.111] | 20 | 1.172 [1.080, 1.259] | WEAK | CI [0.956, 1.111] wider than 0.10 x median 1.025; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_on | guard | GUARD | 94.640 | 91.942 | 93.797 | 1.040 [0.926, 1.104] | 20 | 0.973 [0.923, 1.099] | WEAK | CI [0.926, 1.104] wider than 0.10 x median 1.040; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 16.322 | 17.202 | 16.313 | 1.052 [1.045, 1.074] | 16 | 0.986 [0.979, 1.012] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_1 | control | #393 | 135.7 | 121.7 | 138.0 | 0.873 [0.851, 0.915] | 16 | 0.982 [0.957, 1.046] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_100 | target | #393 | 16.536 | 17.388 | 16.422 | 1.050 [1.045, 1.052] | 16 | 0.995 [0.986, 1.005] | REGRESSION |  |
| n_async_nar_100k | target | #393 | 16.428 | 2.516 | 16.338 | 0.153 [0.150, 0.155] | 16 | 0.990 [0.987, 0.995] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 16.633 | 5.377 | 16.587 | 0.324 [0.322, 0.326] | 16 | 0.996 [0.990, 1.001] | IMPROVED |  |
| n_async_nar_cb_100k | target | #393 | 46.364 | 27.363 | 46.091 | 0.591 [0.583, 0.599] | 16 | 0.989 [0.982, 1.000] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 39.556 | 22.122 | 39.176 | 0.561 [0.556, 0.568] | 16 | 0.989 [0.979, 1.003] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 21.576 | 4.495 | 21.573 | 0.208 [0.206, 0.211] | 16 | 1.002 [0.987, 1.009] | IMPROVED |  |
| n_col_lf_to_arrow_100 | target | #394 | 115.4 | 115.1 | 115.5 | 0.997 [0.988, 1.002] | 16 | 0.999 [0.997, 1.004] | SAME |  |
| n_col_lf_to_arrow_100k | target | #394 | 349059.7 | 341691.9 | 348959.5 | 0.978 [0.975, 0.980] | 16 | 0.999 [0.997, 1.002] | SAME |  |
| n_col_lf_to_columns_100 | target | #394 | 57.869 | 57.238 | 57.461 | 0.991 [0.981, 1.003] | 16 | 0.990 [0.980, 1.026] | SAME |  |
| n_col_lf_to_columns_100k | target | #394 | 332970.1 | 325828.9 | 332914.4 | 0.979 [0.975, 0.981] | 16 | 1.001 [0.998, 1.004] | SAME |  |
| n_col_lf_to_dataframe_100k | target | #394 | 340141.6 | 333341.2 | 340483.4 | 0.981 [0.979, 0.984] | 16 | 1.003 [1.000, 1.006] | SAME |  |
| n_col_li_to_arrow_100 | target | #394 | 128.4 | 127.5 | 128.9 | 0.993 [0.990, 1.000] | 16 | 1.004 [1.001, 1.011] | SAME |  |
| n_col_li_to_arrow_100k | target | #394 | 373540.6 | 367085.7 | 374304.7 | 0.984 [0.977, 0.986] | 16 | 1.002 [0.999, 1.006] | SAME |  |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 370543.8 | 362382.6 | 370544.4 | 0.978 [0.975, 0.980] | 16 | 0.999 [0.997, 1.003] | SAME |  |
| n_col_li_to_columns_100 | target | #394 | 54.787 | 54.899 | 55.316 | 0.996 [0.988, 1.001] | 16 | 1.002 [0.987, 1.029] | SAME |  |
| n_col_li_to_columns_100k | target | #394 | 348934.0 | 340850.7 | 348526.2 | 0.976 [0.974, 0.980] | 16 | 0.998 [0.998, 1.002] | SAME |  |
| n_col_li_to_columns_100k_bs10k | target | #394 | 347956.1 | 340747.2 | 348936.8 | 0.980 [0.977, 0.981] | 16 | 1.002 [0.999, 1.009] | SAME |  |
| n_col_li_to_dataframe_100k | target | #394 | 355610.3 | 347698.5 | 355868.6 | 0.978 [0.976, 0.983] | 16 | 1.000 [0.998, 1.003] | SAME |  |
| n_col_map_to_arrow_100 | control | #394 | 113.0 | 114.6 | 113.7 | 1.012 [1.009, 1.020] | 16 | 1.008 [1.006, 1.014] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_arrow_100k | control | #394 | 346973.1 | 349106.8 | 347577.8 | 0.992 [0.977, 1.031] | 16 | 1.001 [0.958, 1.007] | UNRESOLVED |  |
| n_col_map_to_columns_100 | control | #394 | 55.069 | 55.551 | 55.117 | 1.003 [0.991, 1.020] | 16 | 1.010 [0.985, 1.021] | SAME |  |
| n_col_map_to_columns_100k | control | #394 | 339333.5 | 334861.4 | 335656.9 | 0.985 [0.971, 1.013] | 16 | 0.998 [0.963, 1.004] | SAME |  |
| n_col_rid_to_arrow_100 | target | #394 | 112.6 | 111.7 | 112.8 | 0.996 [0.983, 1.003] | 16 | 1.002 [0.997, 1.012] | SAME |  |
| n_col_rid_to_arrow_100k | target | #394 | 333572.8 | 329171.4 | 333017.6 | 0.986 [0.984, 0.989] | 16 | 1.000 [0.994, 1.002] | SAME |  |
| n_col_rid_to_columns_100 | target | #394 | 54.140 | 54.009 | 54.158 | 0.994 [0.986, 1.002] | 16 | 1.000 [0.992, 1.018] | SAME |  |
| n_col_rid_to_columns_100k | target | #394 | 315569.5 | 311949.3 | 314791.2 | 0.989 [0.986, 0.991] | 16 | 0.996 [0.988, 1.006] | SAME |  |
| n_col_rid_to_dataframe_100k | target | #394 | 357593.4 | 354667.6 | 357353.3 | 0.993 [0.990, 0.996] | 16 | 0.999 [0.993, 1.007] | SAME |  |
| n_count_1 | control | #389 | 1.357 | 1.377 | 1.362 | 0.995 [0.984, 1.029] | 18 | 0.992 [0.976, 1.004] | SAME |  |
| n_count_100 | control | #389 | 32.378 | 32.229 | 32.409 | 0.991 [0.981, 1.003] | 18 | 0.997 [0.989, 1.013] | SAME |  |
| n_count_100k | target | #389 | 322402.7 | 317876.7 | 321926.7 | 0.987 [0.983, 0.990] | 18 | 1.000 [0.995, 1.003] | PATH-FAIL | probe of arm B: expected n:arcadedb n count, never called; n:arcadedb n next bin called 2 times, the row says never |
| n_e2_create_vertices | guard | GUARD | 12.070 | 11.856 | 12.080 | 0.982 [0.980, 0.985] | 17 | 1.001 [0.999, 1.004] | SAME |  |
| n_e2_float_arrays | guard | GUARD | 1.832 | 1.843 | 1.835 | 1.000 [0.958, 1.011] | 17 | 0.993 [0.963, 1.026] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 1074.3 | 1072.4 | 1075.6 | 0.999 [0.994, 1.002] | 17 | 1.001 [0.998, 1.003] | SAME |  |
| n_e2_new_edges | control | GUARD | 2.334 | 2.331 | 2.335 | 1.000 [0.995, 1.004] | 17 | 1.000 [0.996, 1.002] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.822 | 1.823 | 1.824 | 1.001 [0.993, 1.003] | 17 | 0.998 [0.996, 1.004] | SAME |  |
| n_gb_ctl_nested | control | control of #390 | 5.798 | 5.561 | 5.820 | 0.956 [0.950, 0.967] | 17 | 1.002 [0.987, 1.009] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 16.638 | 16.406 | 16.583 | 0.988 [0.982, 1.004] | 17 | 0.995 [0.985, 1.006] | SAME |  |
| n_gb_e_100 | control | #390 does not touch new_edges | 2.075 | 2.054 | 2.068 | 0.988 [0.985, 0.997] | 17 | 0.997 [0.991, 1.003] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_v_1 | target | #390 | 97.523 | 85.664 | 95.359 | 0.885 [0.872, 0.896] | 17 | 0.981 [0.969, 1.008] | IMPROVED |  |
| n_gb_v_100 | target | #390 | 6.235 | 5.570 | 6.228 | 0.894 [0.890, 0.901] | 17 | 0.999 [0.996, 1.002] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 5.568 | 4.098 | 5.568 | 0.735 [0.734, 0.736] | 17 | 0.999 [0.998, 1.003] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 6.830 | 5.825 | 6.841 | 0.853 [0.849, 0.863] | 17 | 1.004 [1.000, 1.010] | IMPROVED |  |
| n_gb_vec_100k | target | #390 | 5.460 | 5.212 | 5.464 | 0.953 [0.952, 0.964] | 17 | 1.000 [0.997, 1.003] | IMPROVED |  |
| n_gb_veclist_100k | target | #390 | 54.872 | 6.480 | 54.850 | 0.118 [0.118, 0.118] | 17 | 1.000 [0.998, 1.001] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 186.5 | 185.4 | 183.7 | 0.995 [0.989, 1.008] | 18 | 0.999 [0.990, 1.006] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 92.203 | 79.461 | 93.133 | 0.868 [0.833, 0.892] | 18 | 1.005 [0.971, 1.031] | FASTER | guard: no claim |
| n_l1_crud_read | guard | GUARD | 25.815 | 25.854 | 25.720 | 0.998 [0.994, 1.002] | 18 | 0.992 [0.987, 1.001] | SAME |  |
| n_l1_crud_update | guard | GUARD | 74.018 | 72.313 | 73.792 | 0.979 [0.971, 0.986] | 18 | 0.997 [0.995, 1.004] | SAME |  |
| n_l1_li_load | guard | GUARD | 6.077 | 6.019 | 6.028 | 0.990 [0.979, 1.005] | 18 | 0.999 [0.985, 1.007] | SAME |  |
| n_l1_new_order | guard | GUARD | 214.2 | 212.2 | 214.6 | 0.990 [0.986, 0.998] | 18 | 0.998 [0.993, 1.008] | SAME |  |
| n_l1_part_load | guard | GUARD | 9.314 | 9.280 | 9.316 | 0.997 [0.995, 0.998] | 18 | 1.000 [0.998, 1.001] | SAME |  |
| n_l1_payment | guard | GUARD | 170.9 | 170.7 | 170.5 | 0.999 [0.996, 1.005] | 18 | 0.999 [0.991, 1.006] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 8.579 | 7.125 | 8.574 | 0.830 [0.829, 0.834] | 17 | 0.998 [0.997, 1.000] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 817.1 | 815.1 | 816.9 | 0.998 [0.994, 1.002] | 17 | 0.999 [0.996, 1.002] | SAME |  |
| n_l2_load_total | guard | GUARD | 5.849 | 5.592 | 5.843 | 0.956 [0.955, 0.958] | 17 | 0.999 [0.997, 1.002] | FASTER | guard: no claim |
| n_l2_new_edges | guard | GUARD | 2.186 | 2.207 | 2.186 | 1.008 [1.007, 1.012] | 17 | 1.000 [0.997, 1.001] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 49.226 | 38.136 | 48.819 | 0.774 [0.769, 0.791] | 17 | 0.988 [0.982, 0.996] | PATH-FAIL | probe of arm B: n:string at called 30 times, the row says never |
| n_l2_read_point | guard | GUARD | 24.056 | 29.494 | 23.928 | 1.230 [1.196, 1.248] | 17 | 0.995 [0.987, 1.009] | PATH-FAIL | probe of arm B: n:string at called 30 times, the row says never |
| n_l2_update | guard | GUARD | 86.917 | 87.600 | 86.800 | 1.004 [0.999, 1.016] | 17 | 1.001 [0.994, 1.006] | SAME |  |
| n_l2_write | guard | GUARD | 615.8 | 599.9 | 614.9 | 0.974 [0.973, 0.977] | 17 | 1.000 [0.996, 1.001] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 13.719 | 13.753 | 13.730 | 1.005 [0.999, 1.010] | 18 | 1.002 [0.999, 1.007] | SAME |  |
| n_l3_delete | guard | GUARD | 62.602 | 62.925 | 62.564 | 1.005 [1.004, 1.006] | 18 | 0.999 [0.998, 1.001] | SAME |  |
| n_l3_insert | guard | GUARD | 37.826 | 38.069 | 37.710 | 1.004 [0.993, 1.010] | 18 | 0.993 [0.984, 1.004] | SAME |  |
| n_l3_search | guard | GUARD | 905.0 | 908.3 | 908.1 | 1.004 [0.998, 1.015] | 18 | 1.001 [0.981, 1.012] | SAME |  |
| n_rep_ctl_cmd | control | control of #397 | 73.384 | 62.074 | 73.467 | 0.861 [0.827, 0.898] | 15 | 0.991 [0.954, 1.046] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_rep_ctl_tx | control | control of #397 and of #384 | 4.424 | 4.422 | 4.436 | 1.002 [0.991, 1.016] | 15 | 1.003 [0.995, 1.010] | SAME |  |
| n_rep_point | target | #397 | 21.056 | 20.673 | 21.059 | 0.984 [0.981, 0.993] | 15 | 0.999 [0.993, 1.008] | PATH-FAIL | probe of arm B: n:string at called 300 times, the row says never |
| n_rep_sc_1 | target | #397 | 0.849 | 0.862 | 0.838 | 1.010 [0.987, 1.059] | 15 | 1.015 [0.957, 1.050] | PATH-FAIL | probe of arm B: n:string at called 20 times, the row says never |
| n_rep_sc_100 | target | #397 | 0.059 | 0.059 | 0.059 | 1.002 [0.984, 1.029] | 15 | 0.989 [0.960, 1.022] | PATH-FAIL | probe of arm B: n:string at called 5 times, the row says never |
| n_rep_sc_100k | target | #397 | 2.746 | 2.680 | 2.751 | 0.978 [0.972, 0.981] | 15 | 0.998 [0.992, 1.005] | PATH-FAIL | probe of arm B: n:string at called 4 times, the row says never |
| n_rep_vec_1 | target | #397 | 1.012 | 1.000 | 0.998 | 0.995 [0.954, 1.015] | 15 | 0.988 [0.961, 1.037] | UNRESOLVED |  |
| n_rep_vec_100 | target | #397 | 0.176 | 0.177 | 0.176 | 1.007 [0.993, 1.009] | 15 | 1.002 [0.991, 1.007] | SAME |  |
| n_rep_vec_100k | target | #397 | 5.890 | 5.821 | 5.861 | 0.990 [0.986, 0.996] | 15 | 0.996 [0.991, 1.003] | SAME |  |
| n_sv_off | guard | GUARD | 65.221 | 66.142 | 65.342 | 1.015 [1.003, 1.025] | 19 | 0.998 [0.994, 1.014] | SAME |  |
| n_sv_on | guard | GUARD | 114.1 | 113.5 | 113.9 | 0.992 [0.984, 1.003] | 19 | 1.000 [0.991, 1.004] | SAME |  |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 3549.0 | 3704.9 | 3772.3 | - | - | - | WEAK | 5 clean pairs (< 10) |
| n_vidx_d128_k1 | target | #398 | 1704.0 | 1715.6 | 1616.8 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10 | target | #398 | 4241.7 | 4320.4 | 4227.0 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k100 | target | #398 | 15139.8 | 18376.5 | 16607.0 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10_f64 | target | #398 | 4198.7 | 4309.4 | 4186.0 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10_filt | target | #398 | 5728.5 | 5775.5 | 5620.9 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k1 | target | #398 | 3956.1 | 4086.2 | 3890.6 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k10 | target | #398 | 4600.9 | 4768.9 | 4566.0 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k100 | target | #398 | 12150.3 | 12352.6 | 12071.5 | - | - | - | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |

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
| #389 | - | n_count_100k (PATH-FAIL) |
| #390 | n_gb_v_1, n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_vec_100k, n_gb_veclist_100k | - |
| #391 | - | j_gb_v_1 (PATH-FAIL), j_gb_v_100 (PATH-FAIL), j_gb_v_100k (PATH-FAIL), j_gb_vec_100 (PATH-FAIL), j_gb_vec_100k (PATH-FAIL), j_gb_e_1 (PATH-FAIL), j_gb_e_100 (PATH-FAIL) |
| #392 | - | j_im_narrow_1 (PATH-FAIL), j_im_narrow_100 (PATH-FAIL), j_im_narrow_10k (PATH-FAIL), j_im_narrow_100k (PATH-FAIL), j_im_wide_100 (PATH-FAIL), j_im_wide_10k (PATH-FAIL), j_im_wide_100k (PATH-FAIL), j_im_widenull_10k (PATH-FAIL), j_im_narrow_par_100k (PATH-FAIL) |
| #393 | n_async_nar_1k, n_async_nar_100k, n_async_nar_cb_1k, n_async_nar_cb_100k, n_async_wide_100k | n_async_nar_100 (REGRESSION) |
| #394 | - | n_col_rid_to_columns_100 (SAME), n_col_rid_to_arrow_100 (SAME), n_col_rid_to_columns_100k (SAME), n_col_rid_to_arrow_100k (SAME), n_col_li_to_columns_100 (SAME), n_col_li_to_arrow_100 (SAME), n_col_li_to_columns_100k (SAME), n_col_li_to_arrow_100k (SAME), n_col_lf_to_columns_100 (SAME), n_col_lf_to_arrow_100 (SAME), n_col_lf_to_columns_100k (SAME), n_col_lf_to_arrow_100k (SAME), n_col_rid_to_dataframe_100k (SAME), n_col_li_to_dataframe_100k (SAME), n_col_lf_to_dataframe_100k (SAME), n_col_li_to_columns_100k_bs10k (SAME), n_col_li_to_arrow_100k_bs10k (SAME), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_rid_to_arrow_100k (UNRESOLVED), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (UNRESOLVED), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (UNRESOLVED), j_col_lf_to_arrow_100k (SAME), j_col_rid_to_dataframe_100k (SAME), j_col_li_to_dataframe_100k (UNRESOLVED), j_col_lf_to_dataframe_100k (SAME), j_col_li_to_columns_100k_bs10k (SAME), j_col_li_to_arrow_100k_bs10k (SAME) |
| #395 | j_rid_vertex_100, j_rid_vertex_100k, j_rid_edge_1, j_rid_edge_100, j_rid_edge_100k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_vertex_get_100k, j_rid_edge_get_100k, j_rid_element_get_100k | j_rid_vertex_1 (WEAK), j_rid_docobj_100k (PATH-FAIL) |
| #396 | - | j_ne_np_1 (PATH-FAIL), j_ne_np_100 (PATH-FAIL), j_ne_np_10k (PATH-FAIL), j_ne_p3_1 (PATH-FAIL), j_ne_p3_100 (PATH-FAIL), j_ne_p3_10k (PATH-FAIL) |
| #397 | - | n_rep_point (PATH-FAIL), n_rep_sc_1 (PATH-FAIL), n_rep_sc_100 (PATH-FAIL), n_rep_sc_100k (PATH-FAIL), n_rep_vec_1 (UNRESOLVED), n_rep_vec_100 (SAME), n_rep_vec_100k (SAME) |
| #398 | - | n_vidx_d128_k1 (PATH-FAIL), n_vidx_d128_k10 (PATH-FAIL), n_vidx_d128_k100 (PATH-FAIL), n_vidx_d768_k1 (PATH-FAIL), n_vidx_d768_k10 (PATH-FAIL), n_vidx_d768_k100 (PATH-FAIL), n_vidx_d128_k10_f64 (PATH-FAIL), n_vidx_d128_k10_filt (PATH-FAIL) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (FASTER), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (SAME), n_l2_load_total (FASTER), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (PATH-FAIL), n_l2_read_hop1 (PATH-FAIL), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (SAME), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME), j_l1_part_load (WEAK), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (PATH-FAIL), j_l2_new_edges (PATH-FAIL), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (SAME), j_e2_create_vertices (PATH-FAIL), j_e2_hybrid_op (WEAK), j_l3_create_vertices (PATH-FAIL), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK), n_sv_off (SAME), n_sv_on (SAME), j_sv_off (WEAK), j_sv_on (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 772.1 | 759.6 | 0.949 [0.905, 0.983] | 678.3 | 658.8 | 0.949 [0.885, 1.147] | 143.4 | 143.4 |
| j_col_lf_to_arrow_100k | 777.4 | 775.8 | 1.001 [0.944, 1.082] | 690.6 | 678.0 | 0.997 [0.930, 1.091] | 901120.0 | 901120.0 |
| j_col_lf_to_columns_100 | 767.3 | 749.2 | 0.946 [0.905, 0.985] | 678.7 | 656.5 | 0.936 [0.888, 0.975] | -3365.5 | -3263.1 |
| j_col_lf_to_columns_100k | 794.0 | 793.3 | 1.007 [0.947, 1.068] | 694.5 | 679.3 | 1.002 [0.931, 1.075] | 3164160.0 | 3095210.7 |
| j_col_lf_to_dataframe_100k | 960.8 | 919.6 | 0.981 [0.945, 1.025] | 861.2 | 809.2 | 0.971 [0.933, 1.028] | 1166677.3 | 1309354.7 |
| j_col_li_to_arrow_100 | 658.7 | 656.0 | 1.000 [0.978, 1.012] | 333.8 | 337.8 | 1.001 [0.849, 1.043] | -796378.5 | -788159.1 |
| j_col_li_to_arrow_100k | 756.5 | 734.3 | 0.940 [0.905, 1.035] | 662.3 | 635.7 | 0.928 [0.888, 1.041] | 26601472.0 | 3898026.7 |
| j_col_li_to_arrow_100k_bs10k | 968.7 | 916.5 | 0.969 [0.910, 1.022] | 881.3 | 816.5 | 0.963 [0.895, 1.024] | 916138.7 | 1261568.0 |
| j_col_li_to_columns_100 | 656.6 | 658.1 | 1.003 [0.987, 1.021] | 559.5 | 557.1 | 1.000 [0.979, 1.016] | 27.3 | 116.1 |
| j_col_li_to_columns_100k | 693.8 | 690.9 | 0.991 [0.925, 1.020] | 579.1 | 558.4 | 0.919 [0.864, 1.019] | 47801685.3 | 51914752.0 |
| j_col_li_to_columns_100k_bs10k | 989.6 | 937.6 | 0.970 [0.916, 1.018] | 886.2 | 821.7 | 0.962 [0.901, 1.019] | 5050368.0 | 4804608.0 |
| j_col_li_to_dataframe_100k | 932.4 | 899.5 | 0.981 [0.945, 1.007] | 820.2 | 781.7 | 0.974 [0.932, 1.002] | 5303637.3 | 5429930.7 |
| j_col_map_to_arrow_100 | 792.4 | 775.0 | 0.989 [0.927, 1.071] | 699.6 | 677.3 | 0.984 [0.913, 1.070] | 143.4 | 95.6 |
| j_col_map_to_arrow_100k | 869.7 | 847.1 | 0.996 [0.952, 1.058] | 782.8 | 755.5 | 0.993 [0.942, 1.066] | 0.0 | 0.0 |
| j_col_map_to_columns_100 | 787.8 | 777.9 | 1.002 [0.944, 1.081] | 696.3 | 678.8 | 0.999 [0.931, 1.090] | -2812.6 | 13.7 |
| j_col_map_to_columns_100k | 837.6 | 868.7 | 1.006 [0.978, 1.068] | 734.8 | 761.0 | 1.001 [0.972, 1.071] | 4054357.3 | 4352682.7 |
| j_col_rid_to_arrow_100 | 366.5 | 368.1 | 1.015 [1.004, 1.037] | 268.5 | 267.8 | 1.006 [0.995, 1.024] | 16657.1 | 24937.8 |
| j_col_rid_to_arrow_100k | 656.6 | 654.7 | 1.002 [0.987, 1.031] | 560.0 | 557.8 | 0.999 [0.977, 1.027] | 6805504.0 | 2165418.7 |
| j_col_rid_to_columns_100 | 381.5 | 383.9 | 0.958 [0.840, 1.097] | 326.8 | 293.5 | 0.964 [0.708, 1.101] | 149278.7 | 12779.5 |
| j_col_rid_to_columns_100k | 491.2 | 595.3 | 1.096 [0.994, 1.381] | 355.9 | 504.1 | 1.137 [0.987, 1.578] | 21568170.7 | 55042730.7 |
| j_col_rid_to_dataframe_100k | 869.5 | 850.2 | 0.990 [0.952, 1.069] | 782.7 | 758.4 | 0.982 [0.943, 1.076] | 3413.3 | 2730.7 |
| j_ctl_point | 274.2 | 240.0 | 0.916 [0.828, 1.033] | 221.8 | 182.0 | 0.850 [0.772, 1.020] | 3097.5 | 1511.7 |
| j_e2_create_vertices | 289.1 | 293.7 | 1.015 [0.955, 1.039] | 221.5 | 230.4 | 1.003 [0.960, 1.017] | 4446.5 | 4989.5 |
| j_e2_float_arrays | 191.1 | 187.4 | 1.006 [0.958, 1.033] | 136.5 | 128.8 | 0.988 [0.933, 1.015] | 352.7 | 352.3 |
| j_e2_hybrid_op | 416.4 | 433.2 | 1.005 [0.946, 1.074] | 361.5 | 373.3 | 0.999 [0.963, 1.131] | 35086.3 | 35647.5 |
| j_e2_new_edges | 348.7 | 359.7 | 1.006 [0.945, 1.108] | 291.8 | 289.4 | 0.999 [0.934, 1.128] | 1175.2 | 1186.9 |
| j_gb_ctl_count | 587.1 | 577.9 | 0.990 [0.979, 1.042] | 531.4 | 519.0 | 0.989 [0.968, 1.038] | 5.5 | 5.5 |
| j_gb_ctl_nested | 581.2 | 577.3 | 1.004 [0.966, 1.017] | 527.5 | 518.4 | 0.994 [0.954, 1.015] | 10.2 | 9.6 |
| j_gb_e_1 | 596.8 | 582.3 | 0.985 [0.952, 1.050] | 539.3 | 523.4 | 0.974 [0.947, 1.055] | 30.7 | 18.4 |
| j_gb_e_100 | 590.0 | 590.1 | 1.068 [0.981, 1.099] | 533.3 | 531.0 | 1.076 [0.970, 1.100] | 2.9 | 1.0 |
| j_gb_v_1 | 289.3 | 276.9 | 0.998 [0.902, 1.060] | 233.0 | 218.2 | 0.993 [0.851, 1.074] | 85188.6 | 68612.1 |
| j_gb_v_100 | 248.2 | 255.6 | 1.028 [0.979, 1.068] | 192.5 | 196.7 | 1.011 [0.961, 1.077] | 2276.8 | 2378.3 |
| j_gb_v_100k | 523.0 | 520.8 | 1.019 [0.984, 1.039] | 461.1 | 458.5 | 1.009 [0.968, 1.034] | 2551.3 | 2627.2 |
| j_gb_vec_100 | 402.3 | 391.7 | 1.012 [0.804, 1.136] | 343.2 | 332.8 | 0.999 [0.768, 1.156] | 20.5 | 179.6 |
| j_gb_vec_100k | 502.3 | 551.6 | 1.074 [0.983, 1.144] | 448.7 | 478.8 | 1.008 [0.981, 1.139] | 1182.7 | 1492.6 |
| j_im_ctl_decimal_10k | 435.0 | 471.9 | 1.090 [0.867, 1.175] | 376.7 | 413.7 | 1.090 [0.843, 1.188] | 709.4 | 846.5 |
| j_im_narrow_1 | 203.8 | 243.2 | 0.999 [0.970, 1.037] | 147.2 | 185.2 | 0.993 [0.941, 1.022] | 25931.8 | 67567.6 |
| j_im_narrow_100 | 191.3 | 200.9 | 1.055 [1.006, 1.076] | 137.4 | 142.5 | 1.052 [1.008, 1.069] | 99.9 | 2226.4 |
| j_im_narrow_100k | 448.7 | 432.2 | 0.996 [0.894, 1.099] | 391.0 | 357.0 | 0.950 [0.886, 1.106] | 858.2 | 827.4 |
| j_im_narrow_10k | 271.6 | 282.9 | 1.096 [1.032, 1.152] | 213.7 | 219.6 | 1.047 [0.973, 1.099] | 1365.0 | 1489.2 |
| j_im_narrow_par_100k | 588.1 | 543.8 | 0.933 [0.912, 1.046] | 392.7 | 457.6 | 1.113 [0.848, 1.373] | -220.7 | 203.9 |
| j_im_wide_100 | 448.6 | 443.1 | 0.983 [0.964, 1.032] | 391.6 | 385.1 | 0.971 [0.942, 1.025] | 95.4 | 57.3 |
| j_im_wide_100k | 868.7 | 791.7 | 0.929 [0.891, 0.971] | 788.6 | 709.9 | 0.938 [0.870, 0.973] | 1340.0 | 919.2 |
| j_im_wide_10k | 537.2 | 550.5 | 1.020 [0.953, 1.124] | 478.5 | 490.7 | 1.060 [0.934, 1.134] | 1496.6 | 1838.7 |
| j_im_widenull_10k | 827.3 | 787.6 | 0.921 [0.708, 1.051] | 479.5 | 421.4 | 0.900 [0.750, 1.049] | 157.9 | 1100.6 |
| j_l1_crud_delete | 415.3 | 496.9 | 1.147 [1.011, 1.375] | 348.2 | 345.4 | 0.999 [0.852, 1.175] | 5412.9 | 3305.5 |
| j_l1_crud_insert | 489.0 | 477.9 | 0.932 [0.789, 1.029] | 340.9 | 396.1 | 1.017 [0.977, 1.550] | 27.6 | 351.2 |
| j_l1_crud_read | 397.0 | 471.1 | 1.018 [0.994, 1.422] | 341.9 | 413.0 | 1.021 [0.977, 1.467] | 9.2 | 7.2 |
| j_l1_crud_update | 410.4 | 495.2 | 1.128 [0.994, 1.471] | 339.1 | 341.8 | 1.003 [0.906, 1.531] | 31.7 | 20.5 |
| j_l1_li_load | 504.1 | 516.5 | 1.013 [0.858, 1.462] | 436.4 | 414.7 | 1.003 [0.843, 1.436] | 343.1 | 242.1 |
| j_l1_new_order | 539.3 | 562.6 | 1.046 [0.945, 1.092] | 443.4 | 488.0 | 1.021 [0.947, 1.092] | 4018.2 | 12277.8 |
| j_l1_part_load | 435.6 | 450.6 | 1.017 [0.890, 1.111] | 308.3 | 386.1 | 1.208 [1.004, 1.359] | 941.2 | 1380.5 |
| j_l1_payment | 544.7 | 585.0 | 0.998 [0.837, 1.403] | 428.3 | 507.3 | 0.965 [0.806, 1.018] | 2224.1 | 4041.7 |
| j_l2_create_vertices | 271.9 | 275.4 | 1.021 [0.981, 1.029] | 216.3 | 217.3 | 1.003 [0.965, 1.030] | 5185.5 | 4516.7 |
| j_l2_delete | 710.2 | 763.6 | 1.031 [0.902, 1.290] | 632.8 | 559.6 | 1.126 [0.714, 1.366] | 123703.3 | 55308.3 |
| j_l2_load_total | 449.5 | 483.4 | 1.047 [0.921, 1.129] | 388.5 | 413.0 | 1.010 [0.893, 1.137] | 366.1 | 332.3 |
| j_l2_new_edges | 339.9 | 361.4 | 1.014 [0.945, 1.059] | 281.7 | 303.3 | 0.995 [0.928, 1.062] | 997.7 | 990.9 |
| j_l2_read_hop1 | 528.6 | 450.5 | 1.078 [0.983, 1.174] | 396.9 | 388.8 | 1.038 [0.822, 1.182] | 1806.3 | 1577.0 |
| j_l2_read_point | 692.4 | 517.0 | 1.038 [0.746, 1.215] | 637.0 | 412.8 | 1.035 [0.713, 1.186] | 249.9 | 245.8 |
| j_l2_update | 457.8 | 575.5 | 1.176 [0.997, 1.396] | 376.8 | 418.7 | 1.094 [1.002, 1.344] | 593.9 | 1415.2 |
| j_l2_write | 646.2 | 693.2 | 1.130 [0.897, 1.228] | 394.9 | 483.3 | 1.048 [0.978, 1.480] | 12845.1 | 80724.0 |
| j_l3_create_vertices | 286.0 | 289.2 | 1.020 [0.918, 1.136] | 229.4 | 230.4 | 1.004 [0.960, 1.142] | 4831.9 | 4490.5 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 442.3 | 435.0 | 0.982 [0.868, 1.004] | 387.0 | 375.0 | 0.971 [0.850, 1.002] | 8032.8 | 7154.2 |
| j_l3_search | 391.6 | 386.8 | 0.994 [0.945, 1.072] | 336.7 | 326.8 | 0.971 [0.923, 1.067] | 13721.6 | 14651.4 |
| j_ne_ctl_gb_10k | 350.0 | 370.6 | 1.077 [0.979, 1.352] | 291.9 | 299.0 | 1.164 [0.901, 1.442] | 148.6 | 138.4 |
| j_ne_np_1 | 405.4 | 419.0 | 1.052 [1.005, 1.136] | 338.4 | 359.7 | 1.045 [0.992, 1.141] | 187740.2 | 215490.6 |
| j_ne_np_100 | 390.1 | 423.7 | 1.037 [0.920, 1.331] | 191.1 | 185.9 | 0.945 [0.885, 1.023] | -3208.6 | -15194.9 |
| j_ne_np_10k | 368.6 | 328.6 | 1.010 [0.766, 1.145] | 256.3 | 253.0 | 1.012 [0.868, 1.276] | 1890.9 | 1624.1 |
| j_ne_p3_1 | 450.1 | 464.7 | 0.971 [0.868, 1.099] | 370.4 | 401.8 | 0.997 [0.902, 1.135] | 153946.1 | 71127.0 |
| j_ne_p3_100 | 458.4 | 465.0 | 1.009 [0.932, 1.116] | 235.6 | 236.3 | 1.011 [0.986, 1.553] | -4529.8 | 13.1 |
| j_ne_p3_10k | 388.7 | 434.3 | 1.006 [0.988, 1.196] | 307.2 | 313.3 | 1.005 [0.955, 1.257] | 2004.7 | 1377.3 |
| j_rid_ctl_get_100k | 652.8 | 841.3 | 1.264 [1.074, 1.610] | 599.2 | 783.0 | 1.281 [1.071, 1.666] | 0.1 | 0.1 |
| j_rid_doc_1 | 561.4 | 560.8 | 1.007 [0.992, 1.027] | 507.6 | 502.6 | 1.000 [0.981, 1.030] | 2.0 | 0.0 |
| j_rid_doc_100 | 571.4 | 571.3 | 1.004 [0.994, 1.026] | 518.3 | 513.1 | 1.000 [0.988, 1.029] | 1.7 | 1.7 |
| j_rid_doc_100k | 583.3 | 585.8 | 1.007 [0.986, 1.054] | 530.9 | 527.5 | 1.000 [0.975, 1.049] | 0.7 | 0.6 |
| j_rid_docobj_100k | 654.6 | 806.1 | 1.262 [1.053, 1.612] | 600.2 | 747.2 | 1.279 [1.059, 1.666] | 3.5 | 3.5 |
| j_rid_edge_1 | 570.1 | 558.0 | 0.992 [0.754, 1.081] | 516.0 | 499.9 | 0.991 [0.729, 1.078] | 2.0 | 1.4 |
| j_rid_edge_100 | 560.8 | 559.0 | 1.005 [0.990, 1.014] | 504.9 | 500.6 | 0.996 [0.982, 1.013] | 0.3 | 0.1 |
| j_rid_edge_100k | 561.4 | 560.1 | 1.007 [0.992, 1.027] | 507.6 | 502.0 | 1.000 [0.981, 1.030] | 0.5 | 0.9 |
| j_rid_edge_get_100k | 650.9 | 742.3 | 1.179 [1.057, 1.319] | 592.7 | 681.0 | 1.186 [1.052, 1.344] | 231.4 | 227.0 |
| j_rid_element_get_100k | 657.7 | 786.2 | 1.123 [1.042, 1.609] | 601.2 | 725.5 | 1.136 [1.045, 1.667] | 7.3 | 7.0 |
| j_rid_vertex_1 | 790.1 | 828.2 | 1.000 [0.894, 1.192] | 730.7 | 744.8 | 0.980 [0.854, 1.113] | 8755.9 | 8840.5 |
| j_rid_vertex_100 | 569.3 | 558.7 | 0.916 [0.665, 1.081] | 512.6 | 498.1 | 0.964 [0.682, 1.078] | 2.9 | 2.2 |
| j_rid_vertex_100k | 568.9 | 556.7 | 0.992 [0.747, 1.081] | 515.4 | 498.4 | 0.991 [0.729, 1.078] | 1.7 | 1.8 |
| j_rid_vertex_get_100k | 596.3 | 599.7 | 1.038 [1.009, 1.089] | 540.1 | 538.3 | 1.033 [1.003, 1.138] | 37.2 | 49.4 |
| j_sv_off | 210.1 | 212.4 | 1.005 [0.977, 1.056] | 152.4 | 154.3 | 0.990 [0.952, 1.051] | 435.9 | 401.6 |
| j_sv_on | 432.7 | 429.6 | 0.989 [0.940, 1.063] | 364.2 | 360.5 | 0.977 [0.908, 1.076] | 38489.7 | 38471.7 |
| n_async_ctl_keys_1k | 234.1 | 326.4 | 1.388 [1.369, 1.399] | 136.0 | 227.1 | 1.666 [1.633, 1.682] | 0.0 | 20.5 |
| n_async_nar_1 | 178.1 | 178.7 | 1.004 [1.003, 1.004] | 81.4 | 82.0 | 1.007 [1.007, 1.007] | 74424.3 | 74416.1 |
| n_async_nar_100 | 178.1 | 178.8 | 1.003 [1.003, 1.004] | 81.5 | 82.0 | 1.007 [1.007, 1.007] | 0.8 | 1.2 |
| n_async_nar_100k | 245.8 | 240.7 | 0.980 [0.978, 0.981] | 147.9 | 142.0 | 0.960 [0.959, 0.961] | 654.4 | 583.1 |
| n_async_nar_1k | 182.6 | 179.7 | 0.984 [0.984, 0.985] | 85.5 | 82.9 | 0.970 [0.970, 0.970] | 414.5 | 57.1 |
| n_async_nar_cb_100k | 374.9 | 375.8 | 1.003 [0.997, 1.007] | 172.0 | 260.0 | 1.512 [1.492, 1.528] | 784.4 | 1716.6 |
| n_async_nar_cb_1k | 200.6 | 195.7 | 0.974 [0.973, 0.976] | 97.1 | 96.3 | 0.987 [0.985, 0.996] | -628.3 | 15.0 |
| n_async_wide_100k | 309.8 | 328.7 | 1.059 [1.049, 1.068] | 210.3 | 227.1 | 1.080 [1.063, 1.092] | 981.7 | 206.8 |
| n_col_lf_to_arrow_100 | 282.7 | 283.9 | 1.002 [0.998, 1.006] | 147.3 | 146.9 | 0.995 [0.991, 1.006] | 1338.0 | 826.0 |
| n_col_lf_to_arrow_100k | 298.0 | 297.3 | 0.997 [0.995, 1.000] | 161.9 | 160.6 | 0.990 [0.984, 1.002] | 2161322.7 | 1836373.3 |
| n_col_lf_to_columns_100 | 285.0 | 286.0 | 1.001 [0.996, 1.005] | 148.0 | 147.6 | 1.000 [0.991, 1.007] | -5693.4 | -4874.2 |
| n_col_lf_to_columns_100k | 315.1 | 316.9 | 1.003 [1.001, 1.006] | 168.9 | 169.5 | 1.004 [1.002, 1.005] | 4167680.0 | 4272810.7 |
| n_col_lf_to_dataframe_100k | 321.3 | 322.4 | 1.001 [0.996, 1.004] | 171.8 | 172.4 | 1.002 [0.987, 1.008] | 3275434.7 | 3753984.0 |
| n_col_li_to_arrow_100 | 283.2 | 284.6 | 1.003 [1.000, 1.005] | 147.4 | 146.8 | 0.997 [0.993, 1.004] | 81.9 | 81.9 |
| n_col_li_to_arrow_100k | 293.4 | 294.2 | 0.999 [0.994, 1.005] | 150.5 | 149.5 | 0.992 [0.985, 1.003] | 860160.0 | 1071786.7 |
| n_col_li_to_arrow_100k_bs10k | 302.3 | 302.5 | 0.996 [0.993, 1.000] | 164.4 | 162.4 | 0.990 [0.974, 0.992] | 663552.0 | 495616.0 |
| n_col_li_to_columns_100 | 295.6 | 297.7 | 1.003 [0.999, 1.006] | 147.2 | 146.8 | 0.998 [0.993, 1.007] | -51985.1 | -52408.3 |
| n_col_li_to_columns_100k | 322.6 | 324.3 | 1.004 [1.003, 1.007] | 170.8 | 171.0 | 1.003 [1.000, 1.004] | 6915413.3 | 7177557.3 |
| n_col_li_to_columns_100k_bs10k | 338.8 | 339.7 | 1.001 [0.993, 1.004] | 184.9 | 185.6 | 1.002 [0.983, 1.009] | 6768640.0 | 6804138.7 |
| n_col_li_to_dataframe_100k | 341.7 | 342.4 | 1.002 [0.996, 1.005] | 188.1 | 188.1 | 0.998 [0.989, 1.003] | 7426730.7 | 7507968.0 |
| n_col_map_to_arrow_100 | 288.6 | 288.4 | 0.998 [0.997, 1.003] | 151.8 | 151.8 | 0.994 [0.987, 1.003] | -416.4 | -423.3 |
| n_col_map_to_arrow_100k | 307.8 | 308.7 | 0.999 [0.995, 1.004] | 165.0 | 164.4 | 0.990 [0.957, 1.001] | -656042.7 | -651264.0 |
| n_col_map_to_columns_100 | 298.4 | 298.0 | 0.997 [0.995, 1.001] | 153.2 | 153.1 | 0.994 [0.988, 1.000] | -35498.7 | -33546.2 |
| n_col_map_to_columns_100k | 333.9 | 335.3 | 1.001 [0.998, 1.003] | 179.8 | 179.0 | 0.993 [0.989, 0.997] | 4857856.0 | 7435605.3 |
| n_col_rid_to_arrow_100 | 292.9 | 294.4 | 1.003 [1.000, 1.006] | 153.4 | 153.4 | 1.000 [1.000, 1.002] | -19770.0 | -21135.4 |
| n_col_rid_to_arrow_100k | 303.3 | 304.4 | 1.003 [0.999, 1.004] | 164.9 | 164.3 | 0.996 [0.994, 1.003] | -1494357.3 | -1494357.3 |
| n_col_rid_to_columns_100 | 210.0 | 211.3 | 1.004 [1.001, 1.007] | 106.4 | 106.4 | 1.000 [1.000, 1.000] | -3604.5 | -3604.5 |
| n_col_rid_to_columns_100k | 303.3 | 304.6 | 1.003 [0.999, 1.006] | 162.9 | 163.5 | 1.000 [0.998, 1.002] | 1570133.3 | 1581056.0 |
| n_col_rid_to_dataframe_100k | 313.2 | 314.3 | 1.002 [0.997, 1.005] | 173.1 | 173.7 | 0.991 [0.988, 1.005] | 2611882.7 | 2745685.3 |
| n_count_1 | 211.3 | 211.7 | 1.001 [1.000, 1.004] | 99.1 | 99.1 | 1.000 [0.990, 1.000] | -3123.2 | -3123.2 |
| n_count_100 | 201.2 | 202.3 | 1.005 [1.001, 1.008] | 91.8 | 92.0 | 1.003 [0.992, 1.003] | -4216.8 | -4245.5 |
| n_count_100k | 195.6 | 196.7 | 1.005 [1.003, 1.009] | 83.2 | 83.0 | 0.999 [0.991, 1.004] | -2248294.4 | -2297446.4 |
| n_e2_create_vertices | 231.9 | 229.9 | 0.991 [0.990, 0.991] | 129.3 | 126.2 | 0.976 [0.975, 0.976] | 3525.2 | 3345.6 |
| n_e2_float_arrays | 147.7 | 147.9 | 1.001 [1.000, 1.004] | 49.3 | 49.3 | 1.000 [1.000, 1.000] | 78.2 | 78.2 |
| n_e2_hybrid_op | 302.0 | 314.9 | 1.043 [1.039, 1.046] | 184.9 | 193.8 | 1.050 [1.041, 1.054] | 21192.7 | 17170.4 |
| n_e2_new_edges | 246.1 | 247.5 | 1.003 [1.000, 1.005] | 144.2 | 143.5 | 0.995 [0.995, 0.995] | 197.0 | 215.7 |
| n_gb_ctl_count | 429.4 | 395.9 | 0.920 [0.918, 0.929] | 327.2 | 292.0 | 0.892 [0.889, 0.907] | 0.0 | 62.1 |
| n_gb_ctl_nested | 424.8 | 388.8 | 0.915 [0.911, 0.921] | 320.0 | 284.9 | 0.888 [0.886, 0.905] | -906.6 | 0.0 |
| n_gb_e_1 | 435.8 | 404.0 | 0.926 [0.924, 0.932] | 333.7 | 300.1 | 0.898 [0.896, 0.911] | 0.0 | 172.0 |
| n_gb_e_100 | 437.2 | 413.3 | 0.945 [0.935, 1.022] | 334.3 | 309.8 | 0.927 [0.912, 1.025] | 0.0 | 0.0 |
| n_gb_v_1 | 213.7 | 215.1 | 1.005 [1.004, 1.006] | 114.1 | 114.8 | 1.006 [1.006, 1.006] | 32333.8 | 32337.9 |
| n_gb_v_100 | 221.9 | 223.6 | 1.006 [1.004, 1.007] | 121.7 | 122.3 | 1.005 [1.005, 1.005] | 40.1 | 39.7 |
| n_gb_v_100k | 282.2 | 280.1 | 0.992 [0.990, 0.993] | 181.1 | 178.7 | 0.987 [0.986, 0.987] | 480.1 | 441.0 |
| n_gb_vec_100 | 294.3 | 307.4 | 1.044 [1.040, 1.046] | 191.6 | 205.0 | 1.068 [1.065, 1.072] | -41.0 | 13.5 |
| n_gb_vec_100k | 354.8 | 362.9 | 1.022 [1.015, 1.023] | 251.3 | 258.7 | 1.029 [1.025, 1.031] | 540.7 | 540.3 |
| n_gb_veclist_100k | 604.7 | 606.2 | 1.003 [1.001, 1.005] | 501.8 | 502.9 | 1.002 [0.999, 1.005] | 2376.1 | 2274.5 |
| n_l1_crud_delete | 228.5 | 231.1 | 1.010 [1.009, 1.012] | 121.9 | 122.5 | 1.004 [0.993, 1.016] | -2314.2 | -2914.3 |
| n_l1_crud_insert | 229.6 | 232.4 | 1.011 [1.008, 1.014] | 127.7 | 129.4 | 1.014 [1.007, 1.019] | -201.7 | -87.0 |
| n_l1_crud_read | 229.7 | 232.4 | 1.011 [1.009, 1.013] | 127.7 | 129.3 | 1.014 [1.007, 1.017] | -30.7 | -45.1 |
| n_l1_crud_update | 229.0 | 231.9 | 1.011 [1.009, 1.013] | 126.7 | 128.2 | 1.012 [1.008, 1.016] | -485.4 | -545.8 |
| n_l1_li_load | 283.3 | 284.9 | 1.006 [1.004, 1.008] | 180.5 | 181.2 | 1.004 [1.003, 1.007] | 356.7 | 358.0 |
| n_l1_new_order | 270.7 | 273.6 | 1.009 [1.007, 1.012] | 155.8 | 157.0 | 1.009 [1.007, 1.014] | -6206.5 | -6187.0 |
| n_l1_part_load | 230.3 | 231.5 | 1.003 [1.002, 1.005] | 130.8 | 131.0 | 1.001 [1.001, 1.002] | 451.2 | 449.3 |
| n_l1_payment | 257.5 | 260.3 | 1.010 [1.007, 1.012] | 127.6 | 128.9 | 1.013 [1.007, 1.016] | -14976.0 | -14985.2 |
| n_l2_create_vertices | 211.2 | 211.0 | 0.999 [0.999, 1.000] | 110.9 | 109.7 | 0.989 [0.989, 0.989] | 397.7 | 324.4 |
| n_l2_delete | 261.6 | 262.0 | 1.001 [0.987, 1.003] | 138.7 | 124.7 | 0.899 [0.894, 0.903] | 2656.3 | -11493.4 |
| n_l2_load_total | 261.4 | 262.9 | 1.004 [1.003, 1.006] | 156.3 | 156.7 | 1.002 [1.002, 1.003] | 582.8 | 581.0 |
| n_l2_new_edges | 229.1 | 231.1 | 1.009 [1.006, 1.009] | 126.5 | 127.7 | 1.009 [1.009, 1.009] | 212.7 | 235.7 |
| n_l2_read_hop1 | 238.6 | 232.3 | 0.970 [0.960, 0.974] | 129.3 | 119.2 | 0.920 [0.917, 0.924] | 22650.9 | 0.0 |
| n_l2_read_point | 227.1 | 246.5 | 1.082 [1.074, 1.089] | 118.1 | 134.2 | 1.136 [1.130, 1.143] | 0.0 | 13103.1 |
| n_l2_update | 254.5 | 258.2 | 1.014 [1.002, 1.016] | 136.3 | 135.6 | 0.995 [0.995, 0.997] | 2834.4 | 2269.2 |
| n_l2_write | 267.2 | 271.1 | 1.013 [1.004, 1.017] | 133.5 | 133.4 | 0.999 [0.998, 1.003] | -8433.7 | -9224.2 |
| n_l3_create_vertices | 264.5 | 269.7 | 1.019 [1.018, 1.019] | 163.7 | 168.0 | 1.026 [1.026, 1.026] | 5654.9 | 5824.3 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 314.3 | 321.1 | 1.022 [1.020, 1.024] | 198.1 | 203.5 | 1.027 [1.022, 1.027] | 963.6 | 787.5 |
| n_l3_search | 300.3 | 307.4 | 1.024 [1.023, 1.025] | 189.1 | 194.7 | 1.030 [1.025, 1.030] | -1007.6 | -958.5 |
| n_rep_ctl_cmd | 283.2 | 288.8 | 1.017 [1.004, 1.054] | 179.8 | 184.2 | 1.014 [1.004, 1.081] | 151.6 | 166.4 |
| n_rep_ctl_tx | 282.2 | 287.1 | 1.013 [1.006, 1.052] | 179.8 | 184.2 | 1.014 [1.004, 1.080] | 0.0 | 0.0 |
| n_rep_point | 224.1 | 225.0 | 1.004 [1.000, 1.004] | 116.3 | 116.2 | 0.999 [0.992, 1.000] | -243.3 | -269.2 |
| n_rep_sc_1 | 217.7 | 218.9 | 1.005 [1.001, 1.007] | 114.2 | 114.4 | 1.004 [0.996, 1.004] | -553.5 | -526.3 |
| n_rep_sc_100 | 214.9 | 216.8 | 1.007 [1.002, 1.010] | 113.0 | 113.4 | 1.003 [1.001, 1.004] | -8.4 | -7.4 |
| n_rep_sc_100k | 257.8 | 259.6 | 1.005 [1.002, 1.008] | 127.9 | 127.7 | 1.000 [0.998, 1.001] | 29.9 | 28.0 |
| n_rep_vec_1 | 203.8 | 206.3 | 1.009 [1.007, 1.014] | 102.1 | 103.1 | 1.011 [1.007, 1.015] | -131.1 | -131.1 |
| n_rep_vec_100 | 203.3 | 205.8 | 1.009 [1.008, 1.014] | 96.2 | 96.7 | 1.007 [1.001, 1.012] | -40.8 | -42.6 |
| n_rep_vec_100k | 363.0 | 364.5 | 1.004 [1.000, 1.004] | 205.1 | 213.1 | 1.005 [0.962, 1.044] | 192.7 | 187.5 |
| n_sv_off | 193.5 | 194.4 | 1.004 [1.001, 1.004] | 95.3 | 95.6 | 1.003 [1.003, 1.003] | 0.2 | 2.9 |
| n_sv_on | 184.8 | 186.7 | 1.008 [1.006, 1.010] | 82.6 | 84.0 | 1.016 [1.015, 1.017] | -575.1 | -583.7 |
| n_vidx_ctl_find_nearest_d128_k10 | 279.3 | 280.7 | - | 164.0 | 164.5 | - | -12076.4 | -12656.6 |
| n_vidx_d128_k1 | 196.7 | 194.5 | - | 80.4 | 81.6 | - | 2717.0 | 4396.4 |
| n_vidx_d128_k10 | 204.0 | 205.3 | - | 93.1 | 93.2 | - | 41977.2 | 41533.4 |
| n_vidx_d128_k100 | 356.4 | 357.5 | - | 245.1 | 245.3 | - | 533838.5 | 531783.7 |
| n_vidx_d128_k10_f64 | 309.4 | 301.9 | - | 176.7 | 171.9 | - | -66484.9 | -70403.4 |
| n_vidx_d128_k10_filt | 283.3 | 282.5 | - | 162.5 | 162.4 | - | -22971.7 | -21940.9 |
| n_vidx_d768_k1 | 396.5 | 396.6 | - | 283.1 | 283.2 | - | -3645.4 | -2129.9 |
| n_vidx_d768_k10 | 411.8 | 412.3 | - | 300.2 | 300.0 | - | 62136.3 | 64464.2 |
| n_vidx_d768_k100 | 1210.2 | 1211.3 | - | 1098.6 | 1098.7 | - | 2884724.1 | 2884171.1 |

## Summary

IMPROVED 22, FASTER 6, SAME 56, UNRESOLVED 9, REGRESSION 1, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 42, BUILD-SUSPECT 0, WEAK 37, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_columns_100, j_col_li_to_arrow_100, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_rid_to_arrow_100, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_e2_create_vertices, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_1, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_part_load, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_create_vertices, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_docobj_100k, j_rid_vertex_1, j_sv_off, j_sv_on, n_async_nar_100, n_count_100k, n_l2_read_hop1, n_l2_read_point, n_rep_point, n_rep_sc_1, n_rep_sc_100, n_rep_sc_100k, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10, n_vidx_d768_k100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_async_ctl_keys_1k, n_async_nar_1, n_col_map_to_arrow_100, n_gb_ctl_nested, n_gb_e_100, n_rep_ctl_cmd (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (29 item(s); first: j_col_lf_to_arrow_100: WEAK CI [0.943, 1.068] wider than 0.10 x median 1.027; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK CI [0.773, 1.144] wider than 0.10 x median 0.979; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100: WEAK CI [0.926, 1.227] wider than 0.10 x median 1.021; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100: WEAK CI [0.807, 1.091] wider than 0.10 x median 0.947; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100k: WEAK CI [0.806, 1.351] wider than 0.10 x median 1.076; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 29
