# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 1386 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:e83947e64661

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 230.4 | 201.8 | 195.6 | 1.027 [0.826, 1.315] | 18 | 0.969 [0.802, 1.040] | WEAK | CI [0.826, 1.315] wider than 0.10 x median 1.027; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 139235.2 | 137148.5 | 136054.7 | 0.980 [0.949, 1.013] | 18 | 1.003 [0.925, 1.021] | UNRESOLVED |  |
| j_col_lf_to_columns_100 | target | #394 | 212.2 | 170.3 | 229.4 | 0.898 [0.656, 1.126] | 18 | 1.131 [0.782, 1.309] | WEAK | CI [0.656, 1.126] wider than 0.10 x median 0.898; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 129813.2 | 129289.8 | 130675.8 | 1.015 [0.991, 1.034] | 18 | 1.017 [0.973, 1.067] | UNRESOLVED |  |
| j_col_lf_to_dataframe_100k | target | #394 | 127956.6 | 129196.9 | 127807.1 | 1.020 [0.984, 1.068] | 18 | 0.994 [0.977, 1.016] | UNRESOLVED |  |
| j_col_li_to_arrow_100 | target | #394 | 397.9 | 388.8 | 439.7 | 0.917 [0.807, 1.062] | 18 | 1.147 [0.992, 1.218] | WEAK | CI [0.807, 1.062] wider than 0.10 x median 0.917; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 166049.9 | 167329.1 | 164454.9 | 1.009 [0.965, 1.041] | 18 | 0.981 [0.964, 1.030] | UNRESOLVED |  |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 147307.5 | 144013.6 | 145214.1 | 0.978 [0.962, 1.011] | 18 | 0.994 [0.970, 1.009] | UNRESOLVED |  |
| j_col_li_to_columns_100 | target | #394 | 349.0 | 344.4 | 333.6 | 1.039 [0.928, 1.211] | 18 | 1.018 [0.831, 1.135] | WEAK | CI [0.928, 1.211] wider than 0.10 x median 1.039; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 221935.4 | 233013.9 | 223742.1 | 1.016 [0.838, 1.115] | 18 | 0.984 [0.888, 1.088] | WEAK | CI [0.838, 1.115] wider than 0.10 x median 1.016; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 146765.4 | 143097.3 | 143056.2 | 0.974 [0.953, 1.002] | 18 | 0.965 [0.949, 1.022] | UNRESOLVED |  |
| j_col_li_to_dataframe_100k | target | #394 | 146358.3 | 142467.7 | 143497.9 | 0.954 [0.931, 1.016] | 18 | 0.985 [0.939, 1.027] | UNRESOLVED |  |
| j_col_map_to_arrow_100 | control | #394 | 186.4 | 178.0 | 179.7 | 0.980 [0.790, 1.030] | 18 | 0.998 [0.872, 1.066] | WEAK | CI [0.790, 1.030] wider than 0.10 x median 0.980 |
| j_col_map_to_arrow_100k | control | #394 | 126458.1 | 128340.0 | 128538.6 | 1.024 [0.974, 1.056] | 18 | 1.001 [0.948, 1.043] | UNRESOLVED |  |
| j_col_map_to_columns_100 | control | #394 | 189.2 | 223.4 | 187.8 | 1.095 [0.964, 1.337] | 18 | 1.054 [1.000, 1.150] | WEAK | CI [0.964, 1.337] wider than 0.10 x median 1.095 |
| j_col_map_to_columns_100k | control | #394 | 122681.6 | 118252.9 | 121851.6 | 0.981 [0.959, 1.003] | 18 | 1.013 [0.977, 1.056] | UNRESOLVED |  |
| j_col_rid_to_arrow_100 | target | #394 | 611.9 | 621.9 | 583.0 | 1.016 [0.868, 1.140] | 18 | 0.966 [0.893, 1.133] | WEAK | CI [0.868, 1.140] wider than 0.10 x median 1.016; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 232563.7 | 236102.1 | 235853.6 | 1.001 [0.981, 1.028] | 18 | 1.004 [0.991, 1.041] | SAME |  |
| j_col_rid_to_columns_100 | target | #394 | 873.2 | 785.1 | 912.7 | 0.913 [0.867, 1.016] | 18 | 1.073 [0.972, 1.179] | WEAK | CI [0.867, 1.016] wider than 0.10 x median 0.913; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 289810.3 | 277868.9 | 281058.9 | 0.952 [0.903, 1.000] | 18 | 0.962 [0.897, 1.071] | WEAK | CI [0.903, 1.000] wider than 0.10 x median 0.952; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 206749.2 | 205145.4 | 203543.2 | 0.997 [0.950, 1.022] | 18 | 0.968 [0.948, 1.013] | UNRESOLVED |  |
| j_ctl_point | control | control | 31.401 | 32.871 | 32.616 | 1.069 [0.996, 1.106] | 16 | 1.034 [0.960, 1.082] | WEAK | CI [0.996, 1.106] wider than 0.10 x median 1.069 |
| j_e2_create_vertices | guard | GUARD | 37.703 | 37.317 | 36.834 | 0.986 [0.950, 1.014] | 19 | 0.982 [0.936, 1.014] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_e2_float_arrays | guard | GUARD | 2.417 | 2.408 | 2.423 | 0.991 [0.967, 1.004] | 19 | 1.000 [0.988, 1.018] | UNRESOLVED |  |
| j_e2_hybrid_op | guard | GUARD | 1794.5 | 1827.0 | 1821.6 | 0.966 [0.925, 1.081] | 19 | 0.988 [0.958, 1.043] | WEAK | CI [0.925, 1.081] wider than 0.10 x median 0.966 |
| j_e2_new_edges | control | GUARD | 6.645 | 6.493 | 5.994 | 1.025 [0.918, 1.124] | 19 | 0.969 [0.857, 1.117] | WEAK | CI [0.918, 1.124] wider than 0.10 x median 1.025 |
| j_gb_ctl_count | control | control of #391 | 3.592 | 3.525 | 3.884 | 1.006 [0.724, 1.233] | 17 | 1.170 [0.930, 1.369] | WEAK | CI [0.724, 1.233] wider than 0.10 x median 1.006 |
| j_gb_ctl_nested | control | control of #391 | 14.466 | 13.814 | 13.745 | 1.055 [0.938, 1.180] | 17 | 1.045 [0.873, 1.099] | WEAK | CI [0.938, 1.180] wider than 0.10 x median 1.055 |
| j_gb_e_1 | target | #391 | 13.289 | 13.812 | 13.576 | 1.036 [0.909, 1.190] | 17 | 1.021 [0.929, 1.113] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_gb_e_100 | target | #391 | 2.458 | 2.427 | 2.542 | 0.947 [0.863, 1.164] | 17 | 1.032 [0.880, 1.178] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_gb_v_1 | target | #391 | 322.1 | 320.8 | 322.9 | 1.030 [0.946, 1.080] | 17 | 0.989 [0.937, 1.095] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_v_100 | target | #391 | 12.099 | 11.371 | 11.805 | 0.962 [0.877, 1.053] | 17 | 0.981 [0.893, 1.087] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_v_100k | target | #391 | 7.659 | 7.453 | 7.726 | 0.914 [0.882, 1.025] | 17 | 1.017 [0.944, 1.052] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_vec_100 | target | #391 | 8.629 | 8.251 | 8.568 | 1.003 [0.888, 1.126] | 17 | 0.999 [0.899, 1.119] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_gb_vec_100k | target | #391 | 5.142 | 5.031 | 5.196 | 1.061 [0.924, 1.185] | 17 | 1.076 [0.950, 1.173] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_im_ctl_decimal_10k | control | control of #392 | 3.005 | 2.826 | 2.706 | 0.967 [0.891, 1.008] | 19 | 0.951 [0.866, 1.016] | WEAK | CI [0.891, 1.008] wider than 0.10 x median 0.967 |
| j_im_narrow_1 | target | #392 | 250.3 | 251.4 | 251.5 | 0.993 [0.961, 1.029] | 19 | 1.009 [0.984, 1.046] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_100 | target | #392 | 10.459 | 10.641 | 10.855 | 1.052 [0.958, 1.089] | 19 | 1.020 [0.974, 1.086] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_100k | target | #392 | 3.010 | 3.026 | 3.068 | 1.012 [0.972, 1.087] | 19 | 1.041 [0.964, 1.148] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_10k | target | #392 | 5.752 | 5.378 | 5.287 | 0.937 [0.924, 1.022] | 19 | 1.037 [0.903, 1.073] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_narrow_par_100k | target | #392 | 4.217 | 4.223 | 4.283 | 1.032 [0.985, 1.052] | 19 | 1.020 [0.991, 1.067] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumnsParallel, never called |
| j_im_wide_100 | target | #392 | 18.345 | 18.480 | 18.801 | 0.972 [0.962, 1.031] | 19 | 0.998 [0.917, 1.068] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_wide_100k | target | #392 | 9.365 | 9.423 | 8.905 | 1.014 [0.962, 1.042] | 19 | 0.961 [0.907, 1.019] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_wide_10k | target | #392 | 11.081 | 10.293 | 10.528 | 0.996 [0.912, 1.100] | 19 | 1.054 [0.851, 1.169] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_im_widenull_10k | target | #392 | 11.375 | 11.890 | 11.362 | 1.035 [0.989, 1.063] | 19 | 0.946 [0.915, 1.082] | PATH-FAIL | probe of arm B: expected j:DocumentBatcher.insertManyColumns, never called |
| j_l1_crud_delete | guard | GUARD | 212.7 | 215.2 | 206.9 | 1.022 [0.816, 1.252] | 17 | 0.999 [0.943, 1.114] | WEAK | CI [0.816, 1.252] wider than 0.10 x median 1.022; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 74.147 | 82.361 | 85.842 | 1.006 [0.902, 1.169] | 17 | 0.927 [0.860, 1.272] | WEAK | CI [0.902, 1.169] wider than 0.10 x median 1.006; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 29.050 | 29.939 | 30.914 | 0.997 [0.965, 1.037] | 17 | 1.048 [0.930, 1.170] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 89.860 | 91.805 | 93.896 | 1.038 [0.941, 1.172] | 17 | 0.987 [0.885, 1.117] | WEAK | CI [0.941, 1.172] wider than 0.10 x median 1.038; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 6.031 | 6.055 | 5.861 | 1.034 [0.961, 1.093] | 17 | 0.969 [0.919, 1.031] | WEAK | CI [0.961, 1.093] wider than 0.10 x median 1.034; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 341.5 | 365.4 | 342.1 | 1.058 [0.974, 1.158] | 17 | 0.969 [0.943, 1.043] | WEAK | CI [0.974, 1.158] wider than 0.10 x median 1.058; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 11.029 | 11.196 | 10.889 | 1.017 [0.971, 1.053] | 17 | 0.980 [0.958, 1.027] | UNRESOLVED |  |
| j_l1_payment | guard | GUARD | 182.6 | 193.7 | 189.1 | 1.018 [0.925, 1.172] | 17 | 1.040 [0.970, 1.094] | WEAK | CI [0.925, 1.172] wider than 0.10 x median 1.018; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 22.921 | 20.770 | 21.708 | 0.880 [0.839, 1.000] | 17 | 0.968 [0.815, 1.181] | PATH-FAIL | probe of arm B: expected j:VertexBatcher.createVerticesColumns, never called |
| j_l2_delete | guard | GUARD | 639.6 | 643.6 | 637.3 | 0.971 [0.929, 1.036] | 17 | 1.010 [0.927, 1.095] | WEAK | CI [0.929, 1.036] wider than 0.10 x median 0.971; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 7.021 | 7.131 | 6.868 | 1.031 [0.987, 1.160] | 17 | 0.970 [0.942, 1.104] | WEAK | CI [0.987, 1.160] wider than 0.10 x median 1.031; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 2.501 | 2.489 | 2.521 | 0.980 [0.886, 1.090] | 17 | 1.041 [0.942, 1.065] | PATH-FAIL | probe of arm B: expected j:EdgeBatcher.newEdgesColumns, never called |
| j_l2_read_hop1 | guard | GUARD | 143.2 | 146.5 | 149.5 | 1.014 [0.962, 1.120] | 17 | 0.955 [0.902, 1.087] | WEAK | CI [0.962, 1.120] wider than 0.10 x median 1.014; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 63.887 | 77.134 | 53.184 | 1.071 [0.975, 1.345] | 17 | 0.974 [0.752, 1.131] | WEAK | CI [0.975, 1.345] wider than 0.10 x median 1.071; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 149.7 | 146.5 | 161.3 | 0.977 [0.767, 1.127] | 17 | 1.164 [0.907, 1.279] | WEAK | CI [0.767, 1.127] wider than 0.10 x median 0.977; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 674.3 | 691.0 | 665.6 | 1.032 [0.942, 1.076] | 17 | 0.980 [0.939, 1.044] | WEAK | CI [0.942, 1.076] wider than 0.10 x median 1.032; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 35.225 | 34.978 | 35.861 | 1.013 [0.981, 1.051] | 18 | 1.028 [1.004, 1.066] | INVALID | A/A CI [1.004, 1.066] excludes 1.00 and the B/A interval does not lie outside it |
| j_l3_delete | guard | GUARD | 53.877 | 54.827 | 54.483 | 1.058 [0.976, 1.173] | 18 | 1.067 [0.920, 1.126] | WEAK | CI [0.976, 1.173] wider than 0.10 x median 1.058; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 45.440 | 47.215 | 44.376 | 1.042 [0.979, 1.110] | 18 | 1.007 [0.919, 1.077] | WEAK | CI [0.979, 1.110] wider than 0.10 x median 1.042; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 890.0 | 842.8 | 873.7 | 0.959 [0.911, 1.011] | 18 | 0.991 [0.909, 1.046] | WEAK | CI [0.911, 1.011] wider than 0.10 x median 0.959; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 1.427 | 1.400 | 1.461 | 0.916 [0.810, 1.025] | 17 | 1.011 [0.871, 1.241] | WEAK | CI [0.810, 1.025] wider than 0.10 x median 0.916 |
| j_ne_np_1 | target | #396 | 372.2 | 389.0 | 405.4 | 1.024 [0.879, 1.216] | 17 | 1.138 [0.953, 1.298] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_np_100 | target | #396 | 34.289 | 32.995 | 33.110 | 0.975 [0.889, 1.053] | 17 | 0.970 [0.932, 1.001] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_np_10k | target | #396 | 21.642 | 21.647 | 21.620 | 0.993 [0.917, 1.087] | 17 | 0.968 [0.919, 1.032] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_1 | target | #396 | 242.0 | 256.0 | 240.8 | 1.014 [0.899, 1.086] | 17 | 0.926 [0.790, 1.194] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_100 | target | #396 | 28.121 | 29.270 | 28.424 | 1.018 [0.943, 1.127] | 17 | 0.999 [0.936, 1.143] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_ne_p3_10k | target | #396 | 23.669 | 23.460 | 24.261 | 1.009 [0.932, 1.089] | 17 | 1.006 [0.931, 1.080] | PATH-FAIL | probe of arm B: expected j:GraphCalls.newEdge, never called |
| j_rid_ctl_get_100k | control | control of #395 | 5.237 | 5.221 | 5.256 | 0.990 [0.984, 1.014] | 15 | 0.996 [0.990, 1.004] | SAME |  |
| j_rid_doc_1 | target | #395 | 9.603 | 7.001 | 9.807 | 0.735 [0.699, 0.754] | 15 | 1.009 [0.984, 1.025] | IMPROVED |  |
| j_rid_doc_100 | target | #395 | 7.000 | 4.414 | 7.032 | 0.631 [0.612, 0.643] | 15 | 1.006 [0.990, 1.011] | IMPROVED |  |
| j_rid_doc_100k | target | #395 | 7.044 | 4.356 | 7.105 | 0.618 [0.605, 0.630] | 15 | 1.008 [0.989, 1.023] | IMPROVED |  |
| j_rid_docobj_100k | target | #395 | 1.550 | 1.569 | 1.582 | 1.012 [1.003, 1.035] | 15 | 0.998 [0.988, 1.032] | PATH-FAIL | probe of arm B: expected j:ReaderCalls.documentRid, never called |
| j_rid_edge_1 | target | #395 | 11.798 | 9.034 | 11.471 | 0.756 [0.673, 0.861] | 15 | 0.975 [0.923, 1.007] | WEAK | CI [0.673, 0.861] wider than 0.10 x median 0.756 |
| j_rid_edge_100 | target | #395 | 7.052 | 4.380 | 7.084 | 0.615 [0.604, 0.626] | 15 | 0.994 [0.983, 1.002] | IMPROVED |  |
| j_rid_edge_100k | target | #395 | 7.096 | 4.384 | 7.114 | 0.616 [0.612, 0.626] | 15 | 0.996 [0.983, 1.014] | IMPROVED |  |
| j_rid_edge_get_100k | target | #395 | 6.460 | 4.760 | 6.411 | 0.742 [0.727, 0.752] | 15 | 0.991 [0.979, 1.003] | IMPROVED |  |
| j_rid_element_get_100k | target | #395 | 6.893 | 5.256 | 6.792 | 0.762 [0.748, 0.764] | 15 | 0.988 [0.974, 1.019] | IMPROVED |  |
| j_rid_vertex_1 | target | #395 | 15.678 | 10.939 | 15.703 | 0.675 [0.626, 0.773] | 15 | 0.971 [0.819, 1.165] | WEAK | CI [0.626, 0.773] wider than 0.10 x median 0.675; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 7.303 | 4.911 | 7.363 | 0.665 [0.625, 0.704] | 15 | 1.002 [0.968, 1.041] | WEAK | CI [0.625, 0.704] wider than 0.10 x median 0.665 |
| j_rid_vertex_100k | target | #395 | 7.039 | 4.327 | 7.071 | 0.604 [0.592, 0.622] | 15 | 1.001 [0.981, 1.010] | IMPROVED |  |
| j_rid_vertex_get_100k | target | #395 | 6.316 | 4.689 | 6.358 | 0.743 [0.728, 0.767] | 15 | 1.011 [0.988, 1.028] | IMPROVED |  |
| j_sv_off | guard | GUARD | 9.805 | 9.736 | 9.868 | 0.976 [0.905, 1.060] | 18 | 1.063 [0.938, 1.142] | WEAK | CI [0.905, 1.060] wider than 0.10 x median 0.976; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_on | guard | GUARD | 69.393 | 69.093 | 74.226 | 1.032 [0.991, 1.125] | 18 | 1.065 [1.035, 1.180] | WEAK | CI [0.991, 1.125] wider than 0.10 x median 1.032; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 12.796 | 13.648 | 13.117 | 1.082 [1.043, 1.142] | 20 | 1.026 [0.957, 1.099] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_async_nar_1 | control | #393 | 93.560 | 93.811 | 97.179 | 0.989 [0.972, 1.071] | 20 | 1.031 [0.971, 1.052] | WEAK | CI [0.972, 1.071] wider than 0.10 x median 0.989 |
| n_async_nar_100 | target | #393 | 11.367 | 12.069 | 11.355 | 1.060 [1.055, 1.067] | 20 | 1.002 [0.991, 1.007] | REGRESSION |  |
| n_async_nar_100k | target | #393 | 11.287 | 1.876 | 11.283 | 0.166 [0.164, 0.167] | 20 | 1.000 [0.995, 1.005] | IMPROVED |  |
| n_async_nar_1k | target | #393 | 11.492 | 3.931 | 11.481 | 0.342 [0.339, 0.345] | 20 | 0.994 [0.991, 1.000] | IMPROVED |  |
| n_async_nar_cb_100k | target | #393 | 35.362 | 24.843 | 35.259 | 0.703 [0.700, 0.706] | 20 | 0.998 [0.993, 1.004] | IMPROVED |  |
| n_async_nar_cb_1k | target | #393 | 27.233 | 18.383 | 27.379 | 0.673 [0.668, 0.680] | 20 | 1.001 [0.996, 1.008] | IMPROVED |  |
| n_async_wide_100k | target | #393 | 15.284 | 3.226 | 15.299 | 0.210 [0.209, 0.212] | 20 | 1.002 [0.994, 1.006] | IMPROVED |  |
| n_col_lf_to_arrow_100 | target | #394 | 69.702 | 70.001 | 70.149 | 1.005 [0.996, 1.008] | 18 | 1.005 [0.998, 1.010] | SAME |  |
| n_col_lf_to_arrow_100k | target | #394 | 251551.6 | 247732.5 | 249864.2 | 0.984 [0.980, 0.991] | 18 | 1.003 [0.988, 1.006] | SAME |  |
| n_col_lf_to_columns_100 | target | #394 | 39.618 | 39.838 | 39.608 | 1.004 [0.998, 1.014] | 18 | 1.002 [0.996, 1.006] | SAME |  |
| n_col_lf_to_columns_100k | target | #394 | 244336.9 | 239639.2 | 243932.6 | 0.980 [0.971, 0.992] | 18 | 1.000 [0.995, 1.007] | SAME |  |
| n_col_lf_to_dataframe_100k | target | #394 | 247254.8 | 243729.7 | 246455.0 | 0.987 [0.978, 0.994] | 18 | 0.997 [0.995, 1.009] | SAME |  |
| n_col_li_to_arrow_100 | target | #394 | 77.868 | 77.881 | 77.757 | 1.001 [0.997, 1.005] | 18 | 0.999 [0.996, 1.004] | SAME |  |
| n_col_li_to_arrow_100k | target | #394 | 271297.9 | 267599.6 | 271869.6 | 0.987 [0.984, 0.991] | 18 | 0.999 [0.994, 1.009] | SAME |  |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 266827.8 | 263832.8 | 267078.2 | 0.988 [0.982, 0.995] | 18 | 1.000 [0.990, 1.005] | SAME |  |
| n_col_li_to_columns_100 | target | #394 | 38.445 | 38.411 | 38.243 | 1.000 [0.993, 1.010] | 18 | 0.997 [0.989, 1.000] | SAME |  |
| n_col_li_to_columns_100k | target | #394 | 253481.8 | 252471.1 | 252878.0 | 0.991 [0.975, 1.009] | 18 | 1.000 [0.990, 1.006] | SAME |  |
| n_col_li_to_columns_100k_bs10k | target | #394 | 246378.1 | 245744.5 | 245252.2 | 0.991 [0.980, 1.006] | 18 | 0.993 [0.979, 1.006] | SAME |  |
| n_col_li_to_dataframe_100k | target | #394 | 256591.7 | 252800.1 | 254757.0 | 0.993 [0.970, 0.997] | 18 | 0.991 [0.986, 0.995] | INVALID | A/A CI [0.986, 0.995] excludes 1.00 and the B/A interval does not lie outside it |
| n_col_map_to_arrow_100 | control | #394 | 68.560 | 68.395 | 68.613 | 0.996 [0.991, 1.000] | 18 | 1.000 [0.997, 1.007] | SAME |  |
| n_col_map_to_arrow_100k | control | #394 | 239755.0 | 239731.9 | 240731.1 | 1.000 [0.990, 1.015] | 18 | 1.002 [0.993, 1.030] | SAME |  |
| n_col_map_to_columns_100 | control | #394 | 38.310 | 38.545 | 38.255 | 1.007 [1.002, 1.012] | 18 | 0.998 [0.994, 1.002] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_columns_100k | control | #394 | 237967.6 | 231897.6 | 235031.7 | 0.984 [0.968, 1.000] | 18 | 0.990 [0.981, 1.001] | UNRESOLVED |  |
| n_col_rid_to_arrow_100 | target | #394 | 71.410 | 71.453 | 71.376 | 1.001 [0.998, 1.005] | 18 | 0.999 [0.994, 1.008] | SAME |  |
| n_col_rid_to_arrow_100k | target | #394 | 239383.8 | 234100.4 | 236713.5 | 0.980 [0.974, 0.989] | 18 | 0.996 [0.984, 1.001] | SAME |  |
| n_col_rid_to_columns_100 | target | #394 | 38.004 | 38.143 | 37.916 | 1.003 [1.000, 1.008] | 18 | 0.997 [0.990, 1.002] | SAME |  |
| n_col_rid_to_columns_100k | target | #394 | 226309.7 | 221389.0 | 224387.1 | 0.982 [0.973, 0.989] | 18 | 0.993 [0.989, 1.001] | SAME |  |
| n_col_rid_to_dataframe_100k | target | #394 | 252703.2 | 249291.0 | 251558.0 | 0.987 [0.979, 0.992] | 18 | 0.998 [0.986, 1.003] | SAME |  |
| n_count_1 | control | #389 | 0.980 | 1.009 | 0.981 | 1.034 [1.020, 1.048] | 19 | 1.000 [0.992, 1.003] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100 | control | #389 | 23.086 | 22.850 | 23.197 | 0.992 [0.986, 0.999] | 19 | 1.007 [0.998, 1.016] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100k | target | #389 | 229394.5 | 224590.1 | 229325.2 | 0.979 [0.977, 0.982] | 19 | 1.000 [0.997, 1.003] | PATH-FAIL | probe of arm B: expected n:arcadedb n count, never called; n:arcadedb n next bin called 2 times, the row says never |
| n_e2_create_vertices | guard | GUARD | 9.350 | 9.225 | 9.345 | 0.985 [0.980, 0.997] | 17 | 0.997 [0.992, 1.005] | SAME |  |
| n_e2_float_arrays | guard | GUARD | 1.358 | 1.371 | 1.370 | 1.013 [0.985, 1.040] | 17 | 1.000 [0.985, 1.023] | UNRESOLVED |  |
| n_e2_hybrid_op | guard | GUARD | 784.6 | 781.9 | 783.5 | 1.000 [0.995, 1.001] | 17 | 0.998 [0.994, 1.003] | SAME |  |
| n_e2_new_edges | control | GUARD | 1.643 | 1.643 | 1.639 | 1.005 [0.994, 1.017] | 17 | 1.002 [0.996, 1.010] | SAME |  |
| n_gb_ctl_count | control | control of #390 | 1.099 | 1.119 | 1.094 | 1.018 [0.998, 1.029] | 16 | 0.995 [0.980, 1.002] | SAME |  |
| n_gb_ctl_nested | control | control of #390 | 4.059 | 3.896 | 4.063 | 0.960 [0.948, 0.978] | 16 | 1.029 [1.002, 1.448] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_gb_e_1 | control | #390 does not touch new_edges | 13.298 | 14.208 | 15.038 | 1.039 [0.741, 1.961] | 16 | 1.034 [0.968, 1.559] | WEAK | CI [0.741, 1.961] wider than 0.10 x median 1.039 |
| n_gb_e_100 | control | #390 does not touch new_edges | 1.590 | 1.535 | 1.564 | 0.997 [0.920, 1.074] | 16 | 0.984 [0.868, 1.071] | WEAK | CI [0.920, 1.074] wider than 0.10 x median 0.997 |
| n_gb_v_1 | target | #390 | 112.2 | 114.2 | 116.0 | 0.984 [0.958, 1.078] | 16 | 1.006 [0.955, 1.361] | WEAK | CI [0.958, 1.078] wider than 0.10 x median 0.984; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100 | target | #390 | 10.101 | 9.470 | 9.849 | 0.944 [0.911, 0.960] | 16 | 1.005 [0.977, 1.044] | IMPROVED |  |
| n_gb_v_100k | target | #390 | 4.125 | 3.187 | 4.139 | 0.778 [0.760, 0.786] | 16 | 1.003 [0.995, 1.013] | IMPROVED |  |
| n_gb_vec_100 | target | #390 | 6.069 | 4.190 | 8.240 | 0.819 [0.610, 1.092] | 16 | 0.999 [0.930, 1.187] | WEAK | CI [0.610, 1.092] wider than 0.10 x median 0.819; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100k | target | #390 | 3.847 | 3.795 | 3.840 | 0.990 [0.983, 0.995] | 16 | 0.997 [0.994, 1.005] | SAME |  |
| n_gb_veclist_100k | target | #390 | 35.661 | 4.780 | 35.685 | 0.134 [0.133, 0.135] | 16 | 1.001 [0.998, 1.003] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 139.9 | 140.2 | 139.8 | 1.002 [0.999, 1.006] | 17 | 0.999 [0.996, 1.001] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 67.077 | 68.216 | 66.973 | 1.018 [1.013, 1.025] | 17 | 0.996 [0.991, 1.008] | SAME |  |
| n_l1_crud_read | guard | GUARD | 21.862 | 21.895 | 21.962 | 1.002 [0.997, 1.006] | 17 | 1.002 [0.994, 1.008] | SAME |  |
| n_l1_crud_update | guard | GUARD | 64.086 | 64.280 | 64.088 | 0.999 [0.994, 1.010] | 17 | 0.999 [0.991, 1.006] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.135 | 4.189 | 4.134 | 1.013 [1.007, 1.019] | 17 | 0.997 [0.995, 1.000] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.8 | 169.1 | 167.4 | 1.008 [1.005, 1.012] | 17 | 0.999 [0.996, 1.002] | SAME |  |
| n_l1_part_load | guard | GUARD | 7.529 | 7.519 | 7.529 | 1.002 [0.993, 1.009] | 17 | 1.001 [0.992, 1.004] | SAME |  |
| n_l1_payment | guard | GUARD | 136.8 | 138.3 | 136.9 | 1.011 [1.007, 1.013] | 17 | 1.001 [0.993, 1.005] | SAME |  |
| n_l2_create_vertices | guard | GUARD | 6.098 | 5.162 | 6.105 | 0.845 [0.840, 0.848] | 17 | 1.003 [0.994, 1.006] | FASTER | guard: no claim |
| n_l2_delete | guard | GUARD | 593.7 | 594.5 | 592.9 | 1.002 [0.995, 1.014] | 17 | 0.997 [0.993, 1.008] | SAME |  |
| n_l2_load_total | guard | GUARD | 3.975 | 3.893 | 3.988 | 0.975 [0.971, 0.982] | 17 | 1.003 [0.998, 1.005] | SAME |  |
| n_l2_new_edges | guard | GUARD | 1.416 | 1.442 | 1.418 | 1.017 [1.011, 1.023] | 17 | 1.004 [0.996, 1.010] | SAME |  |
| n_l2_read_hop1 | guard | GUARD | 32.637 | 33.382 | 41.823 | 1.025 [1.019, 1.036] | 17 | 1.279 [1.265, 1.294] | INVALID | A/A CI [1.265, 1.294] excludes 1.00 and the B/A interval does not lie outside it |
| n_l2_read_point | guard | GUARD | 25.772 | 25.558 | 19.979 | 0.991 [0.973, 1.015] | 17 | 0.781 [0.764, 0.787] | INVALID | A/A CI [0.764, 0.787] excludes 1.00 and the B/A interval does not lie outside it |
| n_l2_update | guard | GUARD | 75.132 | 76.094 | 75.347 | 1.011 [1.006, 1.019] | 17 | 1.006 [0.996, 1.015] | SAME |  |
| n_l2_write | guard | GUARD | 448.4 | 450.3 | 449.9 | 1.004 [0.999, 1.006] | 17 | 1.000 [1.000, 1.004] | SAME |  |
| n_l3_create_vertices | guard | GUARD | 10.826 | 10.913 | 10.856 | 1.007 [1.002, 1.012] | 19 | 1.005 [1.000, 1.010] | SAME |  |
| n_l3_delete | guard | GUARD | 39.585 | 39.607 | 39.613 | 0.999 [0.998, 1.001] | 19 | 0.999 [0.996, 1.004] | SAME |  |
| n_l3_insert | guard | GUARD | 31.229 | 29.160 | 30.984 | 0.930 [0.924, 0.944] | 19 | 0.994 [0.985, 1.000] | FASTER | guard: no claim |
| n_l3_search | guard | GUARD | 778.2 | 783.0 | 780.6 | 1.005 [1.000, 1.008] | 19 | 1.002 [0.998, 1.006] | SAME |  |
| n_rep_ctl_cmd | control | control of #397 | 50.794 | 50.454 | 50.673 | 0.995 [0.992, 1.001] | 17 | 1.000 [0.995, 1.002] | SAME |  |
| n_rep_ctl_tx | control | control of #397 and of #384 | 2.926 | 2.952 | 2.928 | 1.016 [0.995, 1.028] | 17 | 0.990 [0.980, 1.019] | SAME |  |
| n_rep_point | target | #397 | 17.409 | 17.785 | 17.525 | 1.018 [1.016, 1.021] | 17 | 1.009 [0.997, 1.012] | PATH-FAIL | probe of arm B: n:string at called 300 times, the row says never |
| n_rep_sc_1 | target | #397 | 0.656 | 0.658 | 0.656 | 0.998 [0.980, 1.019] | 17 | 1.001 [0.993, 1.006] | PATH-FAIL | probe of arm B: n:string at called 20 times, the row says never |
| n_rep_sc_100 | target | #397 | 0.042 | 0.043 | 0.042 | 1.008 [1.003, 1.018] | 17 | 1.001 [0.990, 1.008] | PATH-FAIL | probe of arm B: n:string at called 5 times, the row says never |
| n_rep_sc_100k | target | #397 | 1.981 | 1.916 | 1.977 | 0.966 [0.963, 0.968] | 17 | 0.998 [0.997, 1.000] | PATH-FAIL | probe of arm B: n:string at called 4 times, the row says never |
| n_rep_vec_1 | target | #397 | 0.746 | 0.782 | 0.759 | 1.053 [1.039, 1.071] | 17 | 1.023 [0.999, 1.030] | REGRESSION |  |
| n_rep_vec_100 | target | #397 | 0.131 | 0.131 | 0.131 | 0.999 [0.995, 1.001] | 17 | 1.000 [0.998, 1.004] | SAME |  |
| n_rep_vec_100k | target | #397 | 4.498 | 4.454 | 4.491 | 0.991 [0.983, 0.999] | 17 | 1.000 [0.994, 1.002] | SAME |  |
| n_sv_off | guard | GUARD | 52.124 | 53.453 | 52.031 | 1.025 [1.024, 1.027] | 17 | 0.998 [0.995, 1.003] | SAME |  |
| n_sv_on | guard | GUARD | 93.354 | 92.991 | 93.199 | 0.997 [0.994, 1.002] | 17 | 0.997 [0.995, 1.000] | SAME |  |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 2596.1 | 2489.3 | 2617.1 | 1.012 [0.875, 1.349] | 13 | 1.070 [0.881, 1.294] | WEAK | CI [0.875, 1.349] wider than 0.10 x median 1.012 |
| n_vidx_d128_k1 | target | #398 | 1191.0 | 1131.5 | 1194.8 | 0.897 [0.883, 0.956] | 13 | 1.009 [0.884, 1.119] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10 | target | #398 | 2937.6 | 2858.1 | 2941.4 | 0.943 [0.889, 1.033] | 13 | 1.045 [0.825, 1.138] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k100 | target | #398 | 13335.7 | 12681.0 | 13176.7 | 0.815 [0.701, 1.048] | 13 | 0.858 [0.612, 1.268] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10_f64 | target | #398 | 2881.2 | 2834.5 | 2926.7 | 0.952 [0.893, 1.038] | 13 | 1.054 [0.789, 1.138] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d128_k10_filt | target | #398 | 3901.6 | 3924.9 | 3988.9 | 0.967 [0.908, 1.080] | 13 | 1.089 [0.818, 1.127] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k1 | target | #398 | 2703.2 | 2682.4 | 2745.7 | 1.025 [1.004, 1.085] | 13 | 0.970 [0.945, 1.180] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k10 | target | #398 | 3281.3 | 3225.5 | 3288.2 | 1.021 [0.999, 1.090] | 13 | 0.977 [0.935, 1.145] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |
| n_vidx_d768_k100 | target | #398 | 9505.3 | 9544.9 | 9500.2 | 1.024 [1.011, 1.029] | 13 | 0.995 [0.977, 1.046] | PATH-FAIL | probe of arm B: expected n:arcadedb n vindex bin, never called |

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
| #390 | n_gb_v_100, n_gb_v_100k, n_gb_veclist_100k | n_gb_v_1 (WEAK), n_gb_vec_100 (WEAK), n_gb_vec_100k (SAME) |
| #391 | - | j_gb_v_1 (PATH-FAIL), j_gb_v_100 (PATH-FAIL), j_gb_v_100k (PATH-FAIL), j_gb_vec_100 (PATH-FAIL), j_gb_vec_100k (PATH-FAIL), j_gb_e_1 (PATH-FAIL), j_gb_e_100 (PATH-FAIL) |
| #392 | - | j_im_narrow_1 (PATH-FAIL), j_im_narrow_100 (PATH-FAIL), j_im_narrow_10k (PATH-FAIL), j_im_narrow_100k (PATH-FAIL), j_im_wide_100 (PATH-FAIL), j_im_wide_10k (PATH-FAIL), j_im_wide_100k (PATH-FAIL), j_im_widenull_10k (PATH-FAIL), j_im_narrow_par_100k (PATH-FAIL) |
| #393 | n_async_nar_1k, n_async_nar_100k, n_async_nar_cb_1k, n_async_nar_cb_100k, n_async_wide_100k | n_async_nar_100 (REGRESSION) |
| #394 | - | n_col_rid_to_columns_100 (SAME), n_col_rid_to_arrow_100 (SAME), n_col_rid_to_columns_100k (SAME), n_col_rid_to_arrow_100k (SAME), n_col_li_to_columns_100 (SAME), n_col_li_to_arrow_100 (SAME), n_col_li_to_columns_100k (SAME), n_col_li_to_arrow_100k (SAME), n_col_lf_to_columns_100 (SAME), n_col_lf_to_arrow_100 (SAME), n_col_lf_to_columns_100k (SAME), n_col_lf_to_arrow_100k (SAME), n_col_rid_to_dataframe_100k (SAME), n_col_li_to_dataframe_100k (INVALID), n_col_lf_to_dataframe_100k (SAME), n_col_li_to_columns_100k_bs10k (SAME), n_col_li_to_arrow_100k_bs10k (SAME), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_rid_to_arrow_100k (SAME), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (UNRESOLVED), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (UNRESOLVED), j_col_lf_to_arrow_100k (UNRESOLVED), j_col_rid_to_dataframe_100k (UNRESOLVED), j_col_li_to_dataframe_100k (UNRESOLVED), j_col_lf_to_dataframe_100k (UNRESOLVED), j_col_li_to_columns_100k_bs10k (UNRESOLVED), j_col_li_to_arrow_100k_bs10k (UNRESOLVED) |
| #395 | j_rid_vertex_100k, j_rid_edge_100, j_rid_edge_100k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_vertex_get_100k, j_rid_edge_get_100k, j_rid_element_get_100k | j_rid_vertex_1 (WEAK), j_rid_vertex_100 (WEAK), j_rid_edge_1 (WEAK), j_rid_docobj_100k (PATH-FAIL) |
| #396 | - | j_ne_np_1 (PATH-FAIL), j_ne_np_100 (PATH-FAIL), j_ne_np_10k (PATH-FAIL), j_ne_p3_1 (PATH-FAIL), j_ne_p3_100 (PATH-FAIL), j_ne_p3_10k (PATH-FAIL) |
| #397 | - | n_rep_point (PATH-FAIL), n_rep_sc_1 (PATH-FAIL), n_rep_sc_100 (PATH-FAIL), n_rep_sc_100k (PATH-FAIL), n_rep_vec_1 (REGRESSION), n_rep_vec_100 (SAME), n_rep_vec_100k (SAME) |
| #398 | - | n_vidx_d128_k1 (PATH-FAIL), n_vidx_d128_k10 (PATH-FAIL), n_vidx_d128_k100 (PATH-FAIL), n_vidx_d768_k1 (PATH-FAIL), n_vidx_d768_k10 (PATH-FAIL), n_vidx_d768_k100 (PATH-FAIL), n_vidx_d128_k10_f64 (PATH-FAIL), n_vidx_d128_k10_filt (PATH-FAIL) |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (SAME), n_l1_payment (SAME), n_l1_crud_insert (SAME), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (SAME), n_l2_create_vertices (FASTER), n_l2_new_edges (SAME), n_l2_load_total (SAME), n_l2_write (SAME), n_l2_update (SAME), n_l2_delete (SAME), n_l2_read_point (INVALID), n_l2_read_hop1 (INVALID), n_e2_float_arrays (UNRESOLVED), n_e2_create_vertices (SAME), n_e2_hybrid_op (SAME), n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (FASTER), n_l3_delete (SAME), j_l1_part_load (UNRESOLVED), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (PATH-FAIL), j_l2_new_edges (PATH-FAIL), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (UNRESOLVED), j_e2_create_vertices (PATH-FAIL), j_e2_hybrid_op (WEAK), j_l3_create_vertices (INVALID), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK), n_sv_off (SAME), n_sv_on (SAME), j_sv_off (WEAK), j_sv_on (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 714.1 | 704.9 | 0.980 [0.945, 1.050] | 634.7 | 625.5 | 0.973 [0.932, 1.056] | 136.5 | 81.9 |
| j_col_lf_to_arrow_100k | 778.4 | 751.6 | 0.985 [0.949, 1.026] | 698.7 | 671.2 | 0.985 [0.943, 1.029] | 908629.3 | 901120.0 |
| j_col_lf_to_columns_100 | 709.1 | 699.6 | 0.982 [0.945, 1.050] | 629.2 | 618.9 | 0.980 [0.937, 1.056] | 75.1 | -1638.4 |
| j_col_lf_to_columns_100k | 736.0 | 753.8 | 0.983 [0.952, 1.055] | 641.9 | 660.4 | 0.981 [0.947, 1.062] | 3274752.0 | 3247445.3 |
| j_col_lf_to_dataframe_100k | 926.9 | 934.2 | 0.992 [0.964, 1.041] | 834.3 | 842.6 | 0.991 [0.965, 1.047] | 1114112.0 | 1044480.0 |
| j_col_li_to_arrow_100 | 588.9 | 591.7 | 1.001 [0.950, 1.071] | 486.8 | 499.9 | 0.996 [0.942, 1.230] | 6.8 | 150.2 |
| j_col_li_to_arrow_100k | 697.5 | 691.0 | 1.025 [0.944, 1.104] | 617.2 | 611.4 | 1.030 [0.937, 1.120] | 29242709.3 | 29408597.3 |
| j_col_li_to_arrow_100k_bs10k | 929.3 | 938.7 | 0.991 [0.937, 1.051] | 844.9 | 858.2 | 0.988 [0.931, 1.059] | 912725.3 | 912042.7 |
| j_col_li_to_columns_100 | 588.3 | 589.1 | 0.996 [0.950, 1.040] | 507.7 | 509.5 | 0.997 [0.942, 1.045] | 122.9 | 88.7 |
| j_col_li_to_columns_100k | 638.6 | 630.0 | 0.979 [0.965, 1.059] | 532.5 | 525.3 | 0.977 [0.891, 1.167] | 17150634.7 | 34581845.3 |
| j_col_li_to_columns_100k_bs10k | 946.4 | 959.0 | 0.992 [0.941, 1.052] | 847.8 | 862.3 | 0.992 [0.933, 1.060] | 4729514.7 | 4491946.7 |
| j_col_li_to_dataframe_100k | 941.3 | 933.4 | 0.973 [0.941, 0.993] | 838.0 | 831.5 | 0.970 [0.933, 0.992] | 5680469.3 | 4748629.3 |
| j_col_map_to_arrow_100 | 781.0 | 783.1 | 0.993 [0.971, 1.046] | 700.8 | 702.0 | 0.991 [0.968, 1.053] | 109.2 | 95.6 |
| j_col_map_to_arrow_100k | 822.0 | 832.9 | 0.983 [0.956, 1.051] | 741.4 | 752.2 | 0.982 [0.951, 1.059] | 173397.3 | 602112.0 |
| j_col_map_to_columns_100 | 783.9 | 782.3 | 0.992 [0.951, 1.046] | 701.8 | 700.8 | 0.992 [0.947, 1.053] | -3345.1 | 68.3 |
| j_col_map_to_columns_100k | 816.2 | 819.4 | 0.988 [0.963, 1.047] | 721.7 | 723.8 | 0.986 [0.958, 1.052] | 4390912.0 | 3792896.0 |
| j_col_rid_to_arrow_100 | 346.0 | 350.2 | 1.015 [0.989, 1.096] | 267.5 | 270.5 | 1.021 [0.986, 1.116] | 16609.3 | 33307.3 |
| j_col_rid_to_arrow_100k | 588.2 | 586.1 | 1.002 [0.950, 1.068] | 508.1 | 507.8 | 1.002 [0.943, 1.079] | 5134336.0 | 18799957.3 |
| j_col_rid_to_columns_100 | 346.2 | 352.8 | 1.024 [0.802, 1.285] | 274.0 | 261.2 | 1.012 [0.772, 1.184] | 58804.9 | 36427.1 |
| j_col_rid_to_columns_100k | 504.7 | 522.9 | 1.058 [0.893, 1.186] | 375.5 | 389.4 | 0.908 [0.811, 1.149] | 24681813.3 | 23511040.0 |
| j_col_rid_to_dataframe_100k | 866.2 | 852.0 | 0.996 [0.970, 1.053] | 785.7 | 771.2 | 0.996 [0.968, 1.061] | 1365.3 | 1365.3 |
| j_ctl_point | 227.3 | 231.4 | 0.942 [0.753, 1.085] | 178.2 | 174.6 | 1.001 [0.716, 1.047] | 1426.4 | 982.3 |
| j_e2_create_vertices | 256.4 | 264.1 | 0.995 [0.951, 1.024] | 208.8 | 209.8 | 0.970 [0.942, 1.030] | 4229.9 | 4236.4 |
| j_e2_float_arrays | 176.2 | 176.0 | 1.007 [0.965, 1.039] | 129.3 | 128.6 | 1.010 [0.954, 1.053] | 360.0 | 360.0 |
| j_e2_hybrid_op | 435.7 | 409.9 | 0.977 [0.918, 1.004] | 386.8 | 361.3 | 0.974 [0.900, 1.007] | 88068.1 | 40595.5 |
| j_e2_new_edges | 335.1 | 348.4 | 0.984 [0.916, 1.125] | 283.0 | 289.1 | 0.965 [0.904, 1.046] | 885.7 | 1169.4 |
| j_gb_ctl_count | 589.3 | 579.0 | 1.022 [0.927, 1.062] | 541.8 | 531.5 | 1.024 [0.923, 1.069] | 213.7 | 4.1 |
| j_gb_ctl_nested | 581.7 | 579.0 | 1.003 [0.943, 1.082] | 534.4 | 531.5 | 1.004 [0.938, 1.089] | 14.3 | 9.6 |
| j_gb_e_1 | 573.2 | 579.0 | 1.033 [0.918, 1.117] | 520.9 | 529.2 | 1.029 [0.911, 1.129] | 12.3 | 16.4 |
| j_gb_e_100 | 578.5 | 566.7 | 1.014 [0.875, 1.106] | 531.2 | 505.1 | 1.008 [0.865, 1.120] | 0.4 | 0.4 |
| j_gb_v_1 | 262.3 | 240.6 | 0.952 [0.774, 0.993] | 215.4 | 194.5 | 0.942 [0.738, 1.014] | 61591.6 | 35708.9 |
| j_gb_v_100 | 248.3 | 246.8 | 0.992 [0.982, 1.088] | 200.8 | 199.5 | 0.994 [0.978, 1.112] | 2487.9 | 2380.6 |
| j_gb_v_100k | 497.0 | 497.8 | 0.965 [0.904, 1.043] | 448.9 | 450.1 | 0.962 [0.882, 1.060] | 2483.7 | 2310.3 |
| j_gb_vec_100 | 379.9 | 408.9 | 1.012 [0.941, 1.108] | 332.6 | 361.1 | 1.013 [0.936, 1.126] | 6.1 | 74.3 |
| j_gb_vec_100k | 506.0 | 513.2 | 1.000 [0.881, 1.111] | 445.8 | 444.6 | 1.051 [0.917, 1.126] | 1177.8 | 983.4 |
| j_im_ctl_decimal_10k | 607.8 | 534.4 | 0.811 [0.732, 0.983] | 561.2 | 475.5 | 0.795 [0.648, 0.955] | 416.6 | 217.5 |
| j_im_narrow_1 | 238.4 | 192.1 | 0.970 [0.720, 1.015] | 192.2 | 141.4 | 0.961 [0.657, 1.027] | 72321.0 | 19822.6 |
| j_im_narrow_100 | 197.2 | 203.5 | 1.026 [0.838, 1.262] | 136.5 | 142.0 | 1.029 [1.010, 1.054] | 88.9 | 104.9 |
| j_im_narrow_100k | 389.0 | 391.2 | 0.990 [0.937, 1.039] | 336.1 | 322.9 | 0.987 [0.903, 1.063] | 567.7 | 622.6 |
| j_im_narrow_10k | 271.6 | 268.3 | 0.961 [0.895, 1.022] | 216.5 | 221.7 | 0.980 [0.934, 1.147] | 1364.5 | 1308.8 |
| j_im_narrow_par_100k | 558.4 | 558.6 | 0.982 [0.945, 1.022] | 448.9 | 453.9 | 0.955 [0.771, 1.330] | 200.6 | 308.5 |
| j_im_wide_100 | 418.8 | 425.9 | 0.990 [0.905, 1.204] | 341.1 | 379.2 | 0.988 [0.897, 1.245] | 850.1 | 931.0 |
| j_im_wide_100k | 802.3 | 830.7 | 1.039 [0.979, 1.173] | 723.2 | 766.3 | 1.050 [0.955, 1.161] | 1413.4 | 2025.0 |
| j_im_wide_10k | 492.9 | 487.1 | 0.999 [0.863, 1.154] | 446.1 | 398.2 | 0.903 [0.822, 1.009] | 1651.7 | 739.7 |
| j_im_widenull_10k | 530.7 | 549.9 | 1.032 [0.927, 1.158] | 453.4 | 456.6 | 1.011 [0.961, 1.101] | 2694.8 | 2836.2 |
| j_l1_crud_delete | 459.1 | 461.7 | 1.093 [0.932, 1.311] | 343.6 | 342.5 | 0.978 [0.913, 1.086] | 2542.6 | 635.9 |
| j_l1_crud_insert | 482.4 | 565.1 | 0.995 [0.966, 1.181] | 369.2 | 333.7 | 0.991 [0.920, 1.120] | 49.2 | 19.5 |
| j_l1_crud_read | 423.1 | 380.2 | 0.992 [0.882, 1.098] | 352.4 | 332.4 | 0.991 [0.867, 1.232] | 2.0 | 10.2 |
| j_l1_crud_update | 452.3 | 455.0 | 1.012 [0.791, 1.314] | 335.1 | 340.5 | 1.141 [0.913, 1.472] | 54.3 | 60.4 |
| j_l1_li_load | 457.0 | 477.5 | 1.004 [0.856, 1.151] | 401.7 | 430.9 | 1.054 [0.910, 1.207] | 255.0 | 321.8 |
| j_l1_new_order | 525.6 | 542.3 | 1.006 [0.873, 1.122] | 360.3 | 422.0 | 1.061 [0.858, 1.254] | -29427.7 | -18302.0 |
| j_l1_part_load | 422.0 | 398.9 | 0.908 [0.848, 1.013] | 367.9 | 342.7 | 0.952 [0.742, 1.250] | 1284.2 | 1148.2 |
| j_l1_payment | 455.1 | 551.2 | 1.022 [0.910, 1.403] | 408.7 | 493.3 | 1.000 [0.867, 1.461] | 321.5 | 447.5 |
| j_l2_create_vertices | 265.3 | 269.4 | 1.024 [1.008, 1.052] | 218.9 | 221.5 | 1.035 [0.993, 1.067] | 3602.6 | 4265.2 |
| j_l2_delete | 716.3 | 706.3 | 0.996 [0.905, 1.199] | 654.5 | 631.9 | 0.956 [0.601, 1.256] | 99942.4 | 71684.1 |
| j_l2_load_total | 441.9 | 426.4 | 0.991 [0.902, 1.075] | 363.5 | 360.8 | 1.001 [0.916, 1.081] | 268.4 | 467.2 |
| j_l2_new_edges | 331.3 | 355.0 | 0.989 [0.913, 1.135] | 284.2 | 309.3 | 0.991 [0.898, 1.162] | 970.5 | 670.3 |
| j_l2_read_hop1 | 680.0 | 431.8 | 0.629 [0.567, 0.990] | 633.0 | 385.8 | 0.601 [0.539, 0.988] | 884.7 | 909.3 |
| j_l2_read_point | 702.5 | 617.5 | 0.917 [0.629, 1.033] | 655.4 | 473.9 | 0.907 [0.600, 1.036] | 323.6 | 208.9 |
| j_l2_update | 427.6 | 470.8 | 1.023 [0.908, 1.178] | 377.5 | 395.6 | 1.025 [0.904, 1.201] | 749.6 | 954.4 |
| j_l2_write | 572.6 | 625.8 | 1.109 [0.926, 1.270] | 373.2 | 465.7 | 1.026 [0.958, 1.593] | 878.6 | 39897.1 |
| j_l3_create_vertices | 263.2 | 273.9 | 1.041 [0.956, 1.111] | 216.2 | 216.3 | 1.030 [0.931, 1.119] | 3858.8 | 3928.5 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 426.9 | 447.3 | 1.022 [0.931, 1.143] | 377.3 | 399.2 | 1.008 [0.923, 1.108] | 1317.4 | 2844.7 |
| j_l3_search | 396.8 | 393.8 | 1.008 [0.888, 1.131] | 347.8 | 344.9 | 1.010 [0.873, 1.154] | 7966.7 | 4726.8 |
| j_ne_ctl_gb_10k | 329.0 | 315.0 | 1.053 [0.922, 1.095] | 266.4 | 266.3 | 0.988 [0.855, 1.112] | 29.7 | 30.0 |
| j_ne_np_1 | 359.1 | 362.0 | 1.018 [0.934, 1.080] | 309.1 | 316.3 | 1.044 [0.990, 1.099] | 163465.2 | 168783.9 |
| j_ne_np_100 | 368.0 | 357.8 | 0.998 [0.639, 1.090] | 188.6 | 197.8 | 1.120 [0.856, 1.491] | -2070.7 | 418.0 |
| j_ne_np_10k | 336.4 | 334.7 | 1.018 [0.868, 1.217] | 236.8 | 253.5 | 0.989 [0.739, 1.259] | 1919.5 | 1206.7 |
| j_ne_p3_1 | 436.7 | 435.6 | 0.989 [0.927, 1.066] | 389.9 | 374.1 | 0.977 [0.896, 1.064] | 153239.6 | 101799.9 |
| j_ne_p3_100 | 443.0 | 410.2 | 0.996 [0.924, 1.023] | 286.8 | 230.4 | 0.978 [0.579, 1.547] | 25.0 | 5.7 |
| j_ne_p3_10k | 438.3 | 347.5 | 0.846 [0.752, 1.297] | 284.8 | 261.8 | 0.999 [0.745, 1.076] | 596.9 | 800.7 |
| j_rid_ctl_get_100k | 864.6 | 864.9 | 0.992 [0.737, 1.182] | 802.4 | 817.8 | 1.091 [0.723, 1.194] | 0.0 | 0.2 |
| j_rid_doc_1 | 566.1 | 553.6 | 0.999 [0.978, 1.343] | 519.4 | 507.4 | 0.999 [0.978, 1.375] | 2.7 | 9.6 |
| j_rid_doc_100 | 578.5 | 565.9 | 0.997 [0.979, 1.021] | 531.8 | 519.4 | 0.997 [0.979, 1.023] | 0.9 | 0.4 |
| j_rid_doc_100k | 591.1 | 569.6 | 0.979 [0.779, 1.031] | 544.4 | 522.4 | 0.979 [0.765, 1.033] | 0.7 | 0.6 |
| j_rid_docobj_100k | 864.1 | 860.6 | 0.988 [0.736, 1.182] | 815.1 | 811.6 | 0.989 [0.722, 1.194] | -1.1 | -2.6 |
| j_rid_edge_1 | 566.0 | 676.3 | 1.030 [0.897, 1.690] | 518.8 | 630.4 | 1.033 [0.905, 1.760] | 13.0 | 13.7 |
| j_rid_edge_100 | 553.1 | 553.5 | 0.990 [0.962, 1.026] | 506.7 | 506.3 | 0.990 [0.959, 1.029] | 0.8 | 0.5 |
| j_rid_edge_100k | 566.1 | 553.6 | 0.999 [0.978, 1.297] | 519.4 | 507.3 | 0.999 [0.978, 1.325] | 2.2 | 0.8 |
| j_rid_edge_get_100k | 736.9 | 761.4 | 1.035 [0.750, 1.242] | 687.1 | 670.5 | 0.987 [0.734, 1.139] | 18.2 | 13.3 |
| j_rid_element_get_100k | 860.4 | 863.9 | 0.989 [0.728, 1.182] | 810.6 | 813.9 | 0.987 [0.713, 1.195] | 7.2 | 7.0 |
| j_rid_vertex_1 | 729.4 | 825.0 | 1.069 [0.918, 1.247] | 633.4 | 778.9 | 1.171 [1.018, 1.488] | 328.4 | 8820.7 |
| j_rid_vertex_100 | 542.3 | 558.6 | 1.056 [0.994, 1.361] | 490.9 | 508.1 | 1.060 [0.955, 1.341] | 3.2 | 3.8 |
| j_rid_vertex_100k | 565.8 | 675.6 | 1.030 [0.907, 1.638] | 518.6 | 629.8 | 1.033 [0.903, 1.703] | 27.7 | 6.8 |
| j_rid_vertex_get_100k | 601.2 | 590.0 | 0.985 [0.730, 1.242] | 551.4 | 540.0 | 0.987 [0.713, 1.257] | 46.9 | 47.9 |
| j_sv_off | 200.4 | 198.3 | 0.992 [0.973, 1.017] | 154.0 | 152.1 | 0.990 [0.966, 1.022] | 529.0 | 526.0 |
| j_sv_on | 379.7 | 386.0 | 0.994 [0.934, 1.035] | 333.1 | 329.4 | 0.973 [0.866, 1.026] | 32798.3 | 31581.4 |
| n_async_ctl_keys_1k | 200.5 | 291.0 | 1.452 [1.432, 1.470] | 134.5 | 225.7 | 1.678 [1.644, 1.701] | 0.0 | 20.5 |
| n_async_nar_1 | 144.8 | 145.0 | 1.002 [1.001, 1.002] | 81.8 | 82.3 | 1.006 [1.005, 1.006] | 74412.0 | 74338.3 |
| n_async_nar_100 | 145.8 | 145.9 | 1.001 [1.000, 1.001] | 81.9 | 82.3 | 1.006 [1.005, 1.006] | 0.8 | 0.8 |
| n_async_nar_100k | 213.1 | 206.9 | 0.971 [0.970, 0.972] | 148.4 | 142.3 | 0.959 [0.959, 0.960] | 655.7 | 582.8 |
| n_async_nar_1k | 149.9 | 146.9 | 0.980 [0.979, 0.981] | 85.9 | 83.3 | 0.970 [0.969, 0.971] | 417.6 | 56.9 |
| n_async_nar_cb_100k | 337.3 | 341.9 | 1.014 [0.994, 1.021] | 167.8 | 259.1 | 1.547 [1.483, 1.577] | 725.6 | 1702.1 |
| n_async_nar_cb_1k | 168.8 | 162.2 | 0.962 [0.960, 0.963] | 97.9 | 96.5 | 0.987 [0.979, 0.990] | -627.1 | 12.1 |
| n_async_wide_100k | 276.5 | 294.4 | 1.069 [1.052, 1.077] | 209.1 | 226.9 | 1.082 [1.071, 1.097] | 988.1 | 210.2 |
| n_col_lf_to_arrow_100 | 250.6 | 250.6 | 1.003 [0.997, 1.011] | 147.0 | 147.8 | 1.009 [1.002, 1.015] | 1754.5 | 232.1 |
| n_col_lf_to_arrow_100k | 271.1 | 270.3 | 1.001 [0.997, 1.012] | 165.9 | 165.5 | 0.998 [0.983, 1.011] | 1368746.7 | 983040.0 |
| n_col_lf_to_columns_100 | 255.3 | 256.4 | 1.001 [0.993, 1.012] | 147.6 | 148.7 | 1.010 [1.004, 1.015] | -16759.5 | -13325.7 |
| n_col_lf_to_columns_100k | 283.8 | 284.8 | 1.005 [0.999, 1.009] | 168.6 | 171.0 | 1.002 [0.993, 1.018] | 3276800.0 | 4325376.0 |
| n_col_lf_to_dataframe_100k | 293.1 | 294.6 | 1.002 [0.996, 1.017] | 175.4 | 174.8 | 0.988 [0.980, 1.016] | 2986666.7 | 2615978.7 |
| n_col_li_to_arrow_100 | 264.4 | 264.9 | 1.002 [0.999, 1.010] | 160.8 | 161.3 | 1.005 [1.002, 1.014] | -1727.1 | -1344.9 |
| n_col_li_to_arrow_100k | 266.8 | 267.2 | 1.001 [0.997, 1.006] | 161.2 | 161.5 | 0.997 [0.987, 1.007] | 504490.7 | 262826.7 |
| n_col_li_to_arrow_100k_bs10k | 277.5 | 280.9 | 1.005 [0.991, 1.019] | 171.9 | 173.2 | 1.004 [0.987, 1.030] | 637610.7 | 671061.3 |
| n_col_li_to_columns_100 | 266.8 | 266.6 | 1.002 [0.996, 1.007] | 161.9 | 162.0 | 1.004 [1.000, 1.014] | -6123.5 | 2225.5 |
| n_col_li_to_columns_100k | 301.9 | 303.0 | 1.005 [1.001, 1.012] | 183.3 | 184.9 | 1.007 [1.001, 1.023] | 7552341.3 | 8381781.3 |
| n_col_li_to_columns_100k_bs10k | 311.6 | 311.4 | 1.002 [0.988, 1.014] | 190.6 | 191.2 | 1.003 [0.979, 1.018] | 5731669.3 | 5940565.3 |
| n_col_li_to_dataframe_100k | 313.7 | 313.4 | 1.006 [0.991, 1.016] | 191.4 | 193.9 | 1.007 [0.980, 1.032] | 7441066.7 | 6905173.3 |
| n_col_map_to_arrow_100 | 255.3 | 260.6 | 1.014 [1.005, 1.028] | 152.5 | 158.5 | 1.024 [1.002, 1.049] | 1836.4 | 95.6 |
| n_col_map_to_arrow_100k | 279.1 | 278.3 | 1.005 [0.990, 1.018] | 169.9 | 169.7 | 1.001 [0.971, 1.025] | 451242.7 | 1531221.3 |
| n_col_map_to_columns_100 | 264.0 | 264.5 | 1.006 [0.999, 1.021] | 153.4 | 159.8 | 1.020 [1.003, 1.052] | -24323.4 | -18930.3 |
| n_col_map_to_columns_100k | 301.0 | 304.2 | 1.004 [1.000, 1.019] | 180.1 | 181.0 | 1.011 [0.996, 1.025] | 5994496.0 | 4971178.7 |
| n_col_rid_to_arrow_100 | 267.6 | 267.8 | 1.001 [1.000, 1.002] | 159.9 | 160.0 | 1.000 [1.000, 1.001] | -24343.9 | -24343.9 |
| n_col_rid_to_arrow_100k | 281.8 | 281.8 | 1.003 [0.999, 1.009] | 164.3 | 170.6 | 1.020 [1.001, 1.041] | -5664768.0 | -3743061.3 |
| n_col_rid_to_columns_100 | 177.8 | 178.1 | 1.004 [1.000, 1.011] | 106.5 | 106.6 | 1.005 [1.000, 1.019] | -3427.0 | -3427.0 |
| n_col_rid_to_columns_100k | 278.1 | 276.0 | 1.000 [0.993, 1.002] | 171.8 | 168.6 | 1.001 [0.994, 1.006] | 2263040.0 | 2189994.7 |
| n_col_rid_to_dataframe_100k | 289.3 | 287.9 | 1.004 [0.993, 1.009] | 178.3 | 180.6 | 1.008 [0.977, 1.028] | 520874.7 | 1216512.0 |
| n_count_1 | 177.7 | 177.8 | 1.006 [1.000, 1.007] | 99.4 | 99.4 | 1.010 [1.000, 1.018] | -3128.3 | -3128.3 |
| n_count_100 | 167.7 | 168.1 | 1.003 [1.002, 1.006] | 92.8 | 93.2 | 1.006 [1.005, 1.013] | -3776.5 | -3805.2 |
| n_count_100k | 162.4 | 162.9 | 1.004 [1.001, 1.007] | 83.3 | 82.9 | 1.002 [0.996, 1.004] | -2260172.8 | -2435481.6 |
| n_e2_create_vertices | 197.8 | 195.4 | 0.988 [0.987, 0.989] | 129.2 | 126.4 | 0.979 [0.976, 0.979] | 3505.8 | 3345.2 |
| n_e2_float_arrays | 113.5 | 113.4 | 1.001 [0.999, 1.002] | 49.6 | 49.6 | 1.001 [1.000, 1.001] | 73.3 | 75.0 |
| n_e2_hybrid_op | 278.7 | 279.3 | 1.001 [0.986, 1.008] | 193.0 | 192.1 | 0.999 [0.968, 1.005] | 17063.9 | 14831.6 |
| n_e2_new_edges | 213.9 | 213.7 | 0.999 [0.997, 1.000] | 144.2 | 143.5 | 0.996 [0.993, 0.997] | 197.1 | 212.4 |
| n_gb_ctl_count | 398.7 | 367.7 | 0.924 [0.918, 0.928] | 329.5 | 298.9 | 0.907 [0.902, 0.912] | 0.0 | 71.7 |
| n_gb_ctl_nested | 394.6 | 360.4 | 0.916 [0.912, 0.920] | 322.3 | 291.5 | 0.904 [0.899, 0.909] | -906.6 | 0.0 |
| n_gb_e_1 | 405.7 | 375.3 | 0.926 [0.922, 0.932] | 336.5 | 306.0 | 0.910 [0.906, 0.918] | 0.0 | 163.8 |
| n_gb_e_100 | 385.9 | 384.9 | 1.016 [0.938, 1.039] | 315.7 | 315.8 | 1.021 [0.926, 1.045] | 0.0 | 0.0 |
| n_gb_v_1 | 179.9 | 180.4 | 1.003 [1.003, 1.004] | 114.5 | 115.0 | 1.004 [1.004, 1.005] | 32327.7 | 32335.9 |
| n_gb_v_100 | 188.9 | 189.4 | 1.003 [1.002, 1.004] | 122.0 | 122.5 | 1.004 [1.004, 1.005] | 38.9 | 38.9 |
| n_gb_v_100k | 248.8 | 245.8 | 0.989 [0.986, 0.991] | 181.4 | 178.9 | 0.986 [0.983, 0.987] | 479.2 | 447.2 |
| n_gb_vec_100 | 261.6 | 272.9 | 1.043 [1.039, 1.046] | 192.8 | 204.8 | 1.062 [1.057, 1.065] | -51.2 | 13.5 |
| n_gb_vec_100k | 322.4 | 328.2 | 1.016 [1.011, 1.021] | 252.0 | 258.3 | 1.025 [1.018, 1.030] | 543.2 | 543.3 |
| n_gb_veclist_100k | 571.6 | 571.6 | 0.999 [0.998, 1.001] | 502.3 | 502.5 | 0.999 [0.998, 1.002] | 2366.5 | 2253.4 |
| n_l1_crud_delete | 199.8 | 200.7 | 1.004 [1.002, 1.009] | 123.3 | 124.6 | 1.008 [0.998, 1.018] | -2651.1 | -2568.2 |
| n_l1_crud_insert | 201.0 | 201.5 | 1.003 [1.001, 1.008] | 129.6 | 130.4 | 1.007 [1.004, 1.011] | -210.9 | -129.0 |
| n_l1_crud_read | 200.8 | 201.5 | 1.003 [1.001, 1.008] | 129.6 | 130.6 | 1.007 [1.004, 1.008] | 90.1 | -8.2 |
| n_l1_crud_update | 200.5 | 201.2 | 1.004 [1.000, 1.009] | 128.7 | 129.7 | 1.008 [1.002, 1.010] | -531.5 | -540.7 |
| n_l1_li_load | 250.8 | 251.7 | 1.002 [1.000, 1.007] | 180.8 | 181.8 | 1.004 [1.002, 1.007] | 353.7 | 353.8 |
| n_l1_new_order | 241.5 | 242.3 | 1.005 [1.001, 1.006] | 157.1 | 158.3 | 1.007 [1.003, 1.009] | -6253.6 | -6187.0 |
| n_l1_part_load | 197.3 | 197.4 | 1.001 [1.000, 1.002] | 131.0 | 131.3 | 1.002 [1.002, 1.002] | 450.1 | 448.8 |
| n_l1_payment | 228.4 | 229.1 | 1.004 [1.001, 1.007] | 129.0 | 130.1 | 1.008 [1.005, 1.009] | -14790.7 | -14867.5 |
| n_l2_create_vertices | 178.1 | 176.6 | 0.991 [0.990, 0.992] | 111.4 | 109.9 | 0.987 [0.987, 0.987] | 398.7 | 324.4 |
| n_l2_delete | 231.8 | 226.5 | 0.980 [0.973, 0.982] | 131.3 | 124.2 | 0.950 [0.941, 0.956] | -5378.0 | -11495.4 |
| n_l2_load_total | 229.6 | 229.5 | 0.999 [0.995, 1.000] | 156.8 | 156.7 | 1.000 [0.993, 1.000] | 582.0 | 580.5 |
| n_l2_new_edges | 196.8 | 196.7 | 1.000 [0.996, 1.002] | 126.9 | 127.7 | 1.006 [0.998, 1.006] | 212.5 | 232.0 |
| n_l2_read_hop1 | 195.9 | 195.5 | 0.997 [0.995, 1.000] | 119.2 | 118.8 | 0.995 [0.993, 0.999] | 0.0 | 0.0 |
| n_l2_read_point | 215.8 | 209.9 | 0.975 [0.968, 0.978] | 119.2 | 134.0 | 1.124 [1.115, 1.129] | -36577.3 | 13103.1 |
| n_l2_update | 222.8 | 222.9 | 0.999 [0.996, 1.001] | 136.7 | 135.2 | 0.990 [0.986, 0.993] | 3053.6 | 2195.5 |
| n_l2_write | 235.8 | 235.1 | 0.997 [0.996, 1.000] | 133.3 | 133.4 | 1.000 [0.996, 1.002] | -9044.0 | -8486.9 |
| n_l3_create_vertices | 231.8 | 235.4 | 1.016 [1.016, 1.017] | 164.8 | 168.5 | 1.023 [1.023, 1.023] | 5700.1 | 5847.0 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 282.0 | 286.5 | 1.016 [1.015, 1.018] | 198.6 | 207.5 | 1.045 [1.045, 1.047] | 973.8 | 1864.2 |
| n_l3_search | 267.4 | 273.2 | 1.022 [1.021, 1.023] | 189.5 | 194.8 | 1.028 [1.028, 1.028] | -909.3 | -942.1 |
| n_rep_ctl_cmd | 260.9 | 263.7 | 1.025 [0.987, 1.064] | 190.6 | 194.2 | 1.023 [1.001, 1.088] | 318.7 | 313.1 |
| n_rep_ctl_tx | 261.1 | 263.0 | 1.020 [0.989, 1.060] | 190.9 | 194.5 | 1.023 [1.000, 1.088] | 0.0 | 0.0 |
| n_rep_point | 191.5 | 191.4 | 1.000 [0.999, 1.001] | 115.8 | 115.8 | 1.000 [1.000, 1.001] | -292.7 | -289.8 |
| n_rep_sc_1 | 184.6 | 184.6 | 1.001 [1.000, 1.002] | 113.8 | 114.0 | 1.002 [1.002, 1.002] | -516.1 | -566.3 |
| n_rep_sc_100 | 182.4 | 182.5 | 1.001 [1.000, 1.002] | 113.6 | 113.8 | 1.002 [1.002, 1.002] | -1.3 | -1.3 |
| n_rep_sc_100k | 226.2 | 225.9 | 1.000 [0.999, 1.001] | 128.6 | 128.5 | 1.000 [1.000, 1.000] | 31.1 | 29.1 |
| n_rep_vec_1 | 171.8 | 172.6 | 1.008 [1.004, 1.011] | 103.1 | 104.1 | 1.010 [1.004, 1.014] | 1.0 | -131.1 |
| n_rep_vec_100 | 171.9 | 172.1 | 1.006 [1.001, 1.008] | 97.4 | 98.3 | 1.014 [1.009, 1.015] | -41.8 | -38.8 |
| n_rep_vec_100k | 331.2 | 330.9 | 1.000 [0.999, 1.000] | 207.3 | 215.2 | 1.032 [1.013, 1.060] | 191.4 | 193.5 |
| n_sv_off | 160.5 | 160.9 | 1.003 [1.003, 1.004] | 95.9 | 96.4 | 1.006 [1.006, 1.006] | 12.7 | 32.5 |
| n_sv_on | 152.6 | 153.5 | 1.006 [1.004, 1.007] | 82.9 | 84.1 | 1.013 [1.002, 1.015] | -670.9 | -707.0 |
| n_vidx_ctl_find_nearest_d128_k10 | 250.5 | 251.4 | 1.046 [0.987, 1.067] | 165.7 | 167.4 | 1.043 [0.986, 1.111] | -14390.6 | -16882.3 |
| n_vidx_d128_k1 | 169.2 | 166.7 | 0.998 [0.969, 1.004] | 88.4 | 88.6 | 1.000 [0.940, 1.012] | 5966.5 | 4369.1 |
| n_vidx_d128_k10 | 173.6 | 173.9 | 1.000 [0.996, 1.007] | 96.6 | 96.0 | 0.991 [0.965, 1.012] | 33587.2 | 30303.6 |
| n_vidx_d128_k100 | 326.6 | 326.2 | 1.000 [0.997, 1.001] | 249.0 | 248.7 | 0.998 [0.992, 1.004] | 531551.6 | 531551.6 |
| n_vidx_d128_k10_f64 | 273.8 | 280.5 | 1.021 [0.978, 1.067] | 179.1 | 179.9 | 1.015 [0.925, 1.081] | -67467.9 | -84705.3 |
| n_vidx_d128_k10_filt | 252.0 | 254.3 | 1.050 [0.974, 1.062] | 165.8 | 167.7 | 1.068 [0.988, 1.114] | -29634.6 | -26869.8 |
| n_vidx_d768_k1 | 368.5 | 368.7 | 1.013 [0.993, 1.051] | 283.5 | 285.7 | 1.022 [0.988, 1.063] | -19128.3 | -18752.9 |
| n_vidx_d768_k10 | 378.3 | 378.7 | 1.001 [0.999, 1.002] | 300.2 | 300.6 | 1.000 [0.999, 1.001] | 66737.5 | 64218.5 |
| n_vidx_d768_k100 | 1176.9 | 1176.9 | 1.000 [0.999, 1.001] | 1099.0 | 1099.0 | 1.000 [0.999, 1.000] | 2886430.7 | 2879378.8 |

## Summary

IMPROVED 17, FASTER 2, SAME 49, UNRESOLVED 16, REGRESSION 2, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 39, BUILD-SUSPECT 0, WEAK 44, INVALID 4, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_columns_100, j_col_li_to_arrow_100, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_rid_to_arrow_100, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_e2_create_vertices, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_1, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_create_vertices, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_docobj_100k, j_rid_edge_1, j_rid_vertex_1, j_rid_vertex_100, j_sv_off, j_sv_on, n_async_nar_100, n_col_li_to_dataframe_100k, n_count_100k, n_gb_v_1, n_gb_vec_100, n_l2_read_hop1, n_l2_read_point, n_rep_point, n_rep_sc_1, n_rep_sc_100, n_rep_sc_100k, n_rep_vec_1, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10, n_vidx_d768_k100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_async_ctl_keys_1k, n_col_map_to_columns_100, n_count_1, n_count_100, n_gb_ctl_nested (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (36 item(s); first: j_col_lf_to_arrow_100: WEAK CI [0.826, 1.315] wider than 0.10 x median 1.027; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK CI [0.656, 1.126] wider than 0.10 x median 0.898; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100: WEAK CI [0.807, 1.062] wider than 0.10 x median 0.917; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100: WEAK CI [0.928, 1.211] wider than 0.10 x median 1.039; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_columns_100k: WEAK CI [0.838, 1.115] wider than 0.10 x median 1.016; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 36
