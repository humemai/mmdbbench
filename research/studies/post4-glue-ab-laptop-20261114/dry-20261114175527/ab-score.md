# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 132 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1.post3:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.11.1.post3:55b427a51d2e

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 1302.7 | 1329.0 | 1395.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 3388.3 | 3539.8 | 3759.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100 | target | #394 | 1450.4 | 1480.8 | 1576.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 3269.4 | 4093.1 | 3885.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_dataframe_100k | target | #394 | 2867.6 | 2237.7 | 2486.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100 | target | #394 | 1290.9 | 2424.4 | 1429.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 24628.6 | 7492.1 | 6390.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 1457.4 | 1399.9 | 1822.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100 | target | #394 | 1424.3 | 1402.6 | 1520.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 4105.7 | 21999.5 | 20736.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 5708.9 | 1396.9 | 2447.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_dataframe_100k | target | #394 | 3034.3 | 2653.1 | 2593.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_map_to_arrow_100 | control | #394 | 944.0 | 1085.3 | 989.8 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_arrow_100k | control | #394 | 2559.8 | 2742.6 | 2924.0 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_columns_100 | control | #394 | 814.2 | 1180.7 | 900.6 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_columns_100k | control | #394 | 16705.9 | 3565.3 | 3103.9 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_rid_to_arrow_100 | target | #394 | 4111.5 | 3481.6 | 3924.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 5055.6 | 5543.4 | 5322.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100 | target | #394 | 5182.0 | 9486.9 | 4652.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 7265.2 | 7198.5 | 13193.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 3155.3 | 3113.5 | 3602.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ctl_point | control | control | 163.6 | 180.6 | 310.3 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_e2_create_vertices | guard | GUARD | 250.6 | 222.4 | 231.9 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_float_arrays | guard | GUARD | 2.892 | 2.806 | 2.916 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_hybrid_op | guard | GUARD | 4026.5 | 3910.6 | 5900.9 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_new_edges | control | GUARD | 37.686 | 33.967 | 34.399 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_gb_ctl_count | control | control of #391 | 7.628 | 7.152 | 7.995 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_gb_ctl_nested | control | control of #391 | 28.450 | 17.679 | 26.415 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_gb_e_1 | target | #391 | 65.824 | 70.231 | 59.954 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 7.220 | 7.275 | 8.113 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 1008.4 | 949.5 | 1021.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100 | target | #391 | 229.1 | 114.4 | 129.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100k | target | #391 | 61.871 | 89.258 | 93.284 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 34.309 | 27.993 | 34.999 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 29.519 | 13.674 | 14.869 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_ctl_decimal_10k | control | control of #392 | 14.804 | 10.314 | 13.155 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_im_narrow_1 | target | #392 | 1664.2 | 1502.2 | 1344.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100 | target | #392 | 100.4 | 100.8 | 103.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100k | target | #392 | 12.814 | 17.185 | 10.678 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_10k | target | #392 | 23.452 | 20.340 | 11.850 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_par_100k | target | #392 | 28.317 | 20.557 | 22.813 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100 | target | #392 | 94.187 | 148.1 | 101.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100k | target | #392 | 35.319 | 29.355 | 25.068 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_10k | target | #392 | 42.644 | 34.326 | 28.640 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_widenull_10k | target | #392 | 28.304 | 37.350 | 26.628 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_delete | guard | GUARD | 879.6 | 941.3 | 675.3 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 714.4 | 430.8 | 735.3 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 264.9 | 121.5 | 124.2 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 945.4 | 564.0 | 542.2 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 38.048 | 34.869 | 28.431 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 1711.1 | 2347.8 | 1569.2 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 135.3 | 146.7 | 142.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_payment | guard | GUARD | 1440.3 | 1179.0 | 1934.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 124.3 | 158.8 | 138.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 2658.8 | 2333.1 | 2963.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 30.886 | 42.351 | 41.564 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 21.366 | 11.636 | 11.564 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 718.2 | 356.0 | 413.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 139.4 | 146.3 | 144.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 1165.4 | 736.4 | 623.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 3558.5 | 2527.1 | 3097.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 226.9 | 229.3 | 216.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_delete | guard | GUARD | 143.4 | 139.9 | 239.8 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 186.0 | 185.4 | 320.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 1781.2 | 1695.6 | 2024.6 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 57.623 | 13.272 | 15.405 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_ne_np_1 | target | #396 | 4263.8 | 1141.7 | 1614.6 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_100 | target | #396 | 164.3 | 209.5 | 207.6 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_10k | target | #396 | 99.376 | 145.9 | 83.940 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_1 | target | #396 | 1153.4 | 1165.8 | 1113.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_100 | target | #396 | 86.086 | 197.9 | 118.5 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_10k | target | #396 | 54.595 | 68.918 | 51.994 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 9.911 | 10.059 | 8.978 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_rid_doc_1 | target | #395 | 29.685 | 25.871 | 25.426 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_doc_100 | target | #395 | 12.486 | 12.542 | 16.105 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_doc_100k | target | #395 | 11.241 | 11.144 | 10.608 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_docobj_100k | target | #395 | 2.227 | 1.875 | 1.737 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_1 | target | #395 | 31.329 | 27.066 | 29.889 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_100 | target | #395 | 14.243 | 15.128 | 14.166 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_100k | target | #395 | 12.823 | 13.073 | 13.717 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_get_100k | target | #395 | 10.407 | 14.047 | 10.270 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_element_get_100k | target | #395 | 9.080 | 28.371 | 8.425 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_1 | target | #395 | 45.690 | 34.667 | 81.964 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 19.113 | 19.354 | 20.918 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100k | target | #395 | 14.385 | 13.801 | 14.085 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_get_100k | target | #395 | 14.101 | 15.459 | 12.427 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_off | guard | GUARD | 58.814 | 55.526 | 53.490 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_on | guard | GUARD | 363.6 | 331.2 | 239.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 16.275 | 14.864 | 36.895 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_async_nar_1 | control | #393 | 289.6 | 296.7 | 277.2 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_async_nar_100 | target | #393 | 16.471 | 15.874 | 15.631 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_100k | target | #393 | 14.140 | 18.999 | 20.375 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_1k | target | #393 | 15.039 | 14.830 | 14.866 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_cb_100k | target | #393 | 32.663 | 73.578 | 83.296 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_cb_1k | target | #393 | 31.337 | 33.012 | 77.764 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_wide_100k | target | #393 | 18.890 | 19.828 | 43.906 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_arrow_100 | target | #394 | 180.8 | 180.0 | 175.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_arrow_100k | target | #394 | 1484.2 | 1443.9 | 1448.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_columns_100 | target | #394 | 100.4 | 101.9 | 100.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_columns_100k | target | #394 | 1224.9 | 1203.2 | 1294.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_dataframe_100k | target | #394 | 1254.2 | 1345.6 | 1181.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100 | target | #394 | 181.2 | 208.7 | 176.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100k | target | #394 | 1617.5 | 1592.5 | 1747.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 1253.3 | 1153.8 | 1227.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100 | target | #394 | 100.7 | 94.071 | 100.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100k | target | #394 | 1329.6 | 1524.6 | 1482.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100k_bs10k | target | #394 | 1038.4 | 988.8 | 947.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_dataframe_100k | target | #394 | 1288.1 | 1320.1 | 1261.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_map_to_arrow_100 | control | #394 | 190.9 | 160.7 | 158.4 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_col_map_to_arrow_100k | control | #394 | 1070.5 | 1014.8 | 1062.8 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_col_map_to_columns_100 | control | #394 | 90.762 | 97.402 | 99.994 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_col_map_to_columns_100k | control | #394 | 1254.3 | 1240.7 | 1172.1 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_col_rid_to_arrow_100 | target | #394 | 172.2 | 189.8 | 172.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_arrow_100k | target | #394 | 1355.7 | 1510.0 | 1459.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_columns_100 | target | #394 | 88.100 | 105.7 | 86.368 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_columns_100k | target | #394 | 1110.9 | 1212.4 | 1267.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_dataframe_100k | target | #394 | 1191.9 | 1070.2 | 1185.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_count_1 | control | #389 | 1.744 | 1.708 | 2.027 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_count_100 | control | #389 | 25.541 | 28.729 | 24.954 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_count_100k | target | #389 | 5469.1 | 5408.1 | 5625.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_create_vertices | guard | GUARD | 9.692 | 9.476 | 9.666 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_float_arrays | guard | GUARD | 1.431 | 1.474 | 1.513 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_hybrid_op | guard | GUARD | 833.2 | 836.8 | 828.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_new_edges | control | GUARD | 4.909 | 4.640 | 4.705 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_ctl_count | control | control of #390 | 1.292 | 3.251 | 1.222 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_ctl_nested | control | control of #390 | 13.493 | 13.630 | 13.696 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_e_1 | control | #390 does not touch new_edges | 77.926 | 42.494 | 82.286 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_e_100 | control | #390 does not touch new_edges | 4.779 | 2.052 | 4.734 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_v_1 | target | #390 | 403.7 | 407.3 | 152.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100 | target | #390 | 17.606 | 17.057 | 17.301 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100k | target | #390 | 12.759 | 13.397 | 12.681 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100 | target | #390 | 14.362 | 6.689 | 14.079 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100k | target | #390 | 9.328 | 9.413 | 9.261 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_veclist_100k | target | #390 | 31.378 | 31.450 | 31.127 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_delete | guard | GUARD | 198.9 | 202.9 | 215.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_insert | guard | GUARD | 72.947 | 72.243 | 75.230 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_read | guard | GUARD | 26.544 | 28.601 | 27.820 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_update | guard | GUARD | 84.399 | 85.103 | 77.314 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_li_load | guard | GUARD | 4.300 | 4.294 | 7.653 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_new_order | guard | GUARD | 366.2 | 405.1 | 379.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_part_load | guard | GUARD | 16.007 | 7.430 | 15.532 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_payment | guard | GUARD | 157.2 | 154.5 | 156.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_create_vertices | guard | GUARD | 18.560 | 12.654 | 8.398 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_delete | guard | GUARD | 940.6 | 895.2 | 894.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_load_total | guard | GUARD | 10.598 | 10.885 | 11.343 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_new_edges | guard | GUARD | 1.434 | 1.390 | 1.448 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_read_hop1 | guard | GUARD | 45.980 | 43.359 | 42.547 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_read_point | guard | GUARD | 30.822 | 29.644 | 29.242 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_update | guard | GUARD | 84.124 | 81.625 | 86.319 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_write | guard | GUARD | 688.8 | 712.5 | 752.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_create_vertices | guard | GUARD | 8.244 | 8.110 | 11.068 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_delete | guard | GUARD | 16.622 | 16.007 | 17.300 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_insert | guard | GUARD | 36.839 | 35.404 | 34.106 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_search | guard | GUARD | 151.9 | 154.3 | 160.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_ctl_cmd | control | control of #397 | 103.9 | 102.7 | 95.861 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_rep_ctl_tx | control | control of #397 and of #384 | 3.404 | 3.170 | 3.310 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_rep_point | target | #397 | 26.165 | 63.089 | 64.690 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_1 | target | #397 | 1.199 | 1.230 | 1.207 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_100 | target | #397 | 0.062 | 0.062 | 0.066 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_100k | target | #397 | 1.534 | 1.721 | 1.538 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_1 | target | #397 | 1.286 | 1.440 | 1.299 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_100 | target | #397 | 0.146 | 0.134 | 0.134 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_100k | target | #397 | 2.468 | 2.559 | 2.490 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_sv_off | guard | GUARD | 73.268 | 78.659 | 73.863 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_sv_on | guard | GUARD | 163.5 | 156.9 | 159.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 1843.8 | 1789.3 | 1730.7 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_vidx_d128_k1 | target | #398 | 1280.4 | 1251.7 | 1391.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10 | target | #398 | 1599.0 | 1676.9 | 1682.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k100 | target | #398 | 5219.9 | 5306.3 | 5127.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_f64 | target | #398 | 2033.1 | 1626.0 | 1638.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_filt | target | #398 | 1867.8 | 1854.8 | 1825.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k1 | target | #398 | 809.9 | 864.4 | 851.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k10 | target | #398 | 1311.9 | 1352.8 | 1373.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k100 | target | #398 | 5108.8 | 5164.0 | 5217.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| j_col_lf_to_arrow_100k | ok c36b397d9800fffc | ok c36b397d9800fffc |
| j_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| j_col_lf_to_columns_100k | ok 4ec2cfaf3fb0278c | ok 4ec2cfaf3fb0278c |
| j_col_lf_to_dataframe_100k | ok c18ff81e64af643e | ok c18ff81e64af643e |
| j_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| j_col_li_to_arrow_100k | ok be2d1b41348bcc40 | ok be2d1b41348bcc40 |
| j_col_li_to_arrow_100k_bs10k | ok be2d1b41348bcc40 | ok be2d1b41348bcc40 |
| j_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| j_col_li_to_columns_100k | ok 4e621e852d8c4fd2 | ok 4e621e852d8c4fd2 |
| j_col_li_to_columns_100k_bs10k | ok 4e621e852d8c4fd2 | ok 4e621e852d8c4fd2 |
| j_col_li_to_dataframe_100k | ok 3ec8c14d92766667 | ok 3ec8c14d92766667 |
| j_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| j_col_map_to_arrow_100k | ok 783f9f2323408f7b | ok 783f9f2323408f7b |
| j_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| j_col_map_to_columns_100k | ok 1299b79574eb64f5 | ok 1299b79574eb64f5 |
| j_col_rid_to_arrow_100 | ok ca5e531f496d35de | ok ca5e531f496d35de |
| j_col_rid_to_arrow_100k | ok ddc5e09cb0afedc6 | ok ddc5e09cb0afedc6 |
| j_col_rid_to_columns_100 | ok 17df8c56cc72dc6c | ok 17df8c56cc72dc6c |
| j_col_rid_to_columns_100k | ok 9fe1b5ae28a7205d | ok 9fe1b5ae28a7205d |
| j_col_rid_to_dataframe_100k | ok d5695d6bf553ede5 | ok d5695d6bf553ede5 |
| j_ctl_point | ok 43e2d8f87e66345e | ok 43e2d8f87e66345e |
| j_e2_create_vertices | ok 9d62b20ec4cc23a2 | ok 9d62b20ec4cc23a2 |
| j_e2_float_arrays | ok 86eba2ed622b7d49 | ok 86eba2ed622b7d49 |
| j_e2_hybrid_op | ok 11cda5184ae180b9 | ok 11cda5184ae180b9 |
| j_e2_new_edges | ok 238582dd69178e1e | ok 238582dd69178e1e |
| j_gb_ctl_count | ok 9fa3532444b0df60 | ok 9fa3532444b0df60 |
| j_gb_ctl_nested | ok c9b327d2132aba82 | ok c9b327d2132aba82 |
| j_gb_e_1 | ok d0a6d6aae3da0b7c | ok d0a6d6aae3da0b7c |
| j_gb_e_100 | ok bd4124f576665da4 | ok bd4124f576665da4 |
| j_gb_v_1 | ok 57c52d0a996ad679 | ok 57c52d0a996ad679 |
| j_gb_v_100 | ok d81d19ed372ae204 | ok d81d19ed372ae204 |
| j_gb_v_100k | ok 92718175e3402a88 | ok 92718175e3402a88 |
| j_gb_vec_100 | ok 5ff9482a2408fc41 | ok 5ff9482a2408fc41 |
| j_gb_vec_100k | ok 44919447d5abc107 | ok 44919447d5abc107 |
| j_im_ctl_decimal_10k | ok 831b19370257d7e9 | ok 831b19370257d7e9 |
| j_im_narrow_1 | ok 8f62472300077832 | ok 8f62472300077832 |
| j_im_narrow_100 | ok cf7d9dbe63045a49 | ok cf7d9dbe63045a49 |
| j_im_narrow_100k | ok 7aafaef15f4f64ac | ok 7aafaef15f4f64ac |
| j_im_narrow_10k | ok 7aafaef15f4f64ac | ok 7aafaef15f4f64ac |
| j_im_narrow_par_100k | ok 7aafaef15f4f64ac | ok 7aafaef15f4f64ac |
| j_im_wide_100 | ok f92dd90139f63fa9 | ok f92dd90139f63fa9 |
| j_im_wide_100k | ok baf7bdba63181342 | ok baf7bdba63181342 |
| j_im_wide_10k | ok baf7bdba63181342 | ok baf7bdba63181342 |
| j_im_widenull_10k | ok 28d0110e0591107c | ok 28d0110e0591107c |
| j_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| j_l1_crud_insert | ok 47fa60bc1fc7cc83 | ok 47fa60bc1fc7cc83 |
| j_l1_crud_read | ok 3fd51639fbae56f8 | ok 3fd51639fbae56f8 |
| j_l1_crud_update | ok b29d94bc0f2dc108 | ok b29d94bc0f2dc108 |
| j_l1_li_load | ok 834e5974029464cf | ok 834e5974029464cf |
| j_l1_new_order | ok 772ab8fec5496d1f | ok 772ab8fec5496d1f |
| j_l1_part_load | ok 9ed892aba5d44115 | ok 9ed892aba5d44115 |
| j_l1_payment | ok 16acfdd66c1c865b | ok 16acfdd66c1c865b |
| j_l2_create_vertices | ok a5fd4aa2b24d2f8c | ok a5fd4aa2b24d2f8c |
| j_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| j_l2_load_total | ok dbbb7cb3d7ce3196 | ok dbbb7cb3d7ce3196 |
| j_l2_new_edges | ok a1e3f242cfc55869 | ok a1e3f242cfc55869 |
| j_l2_read_hop1 | ok 4d900ec6e2089325 | ok 4d900ec6e2089325 |
| j_l2_read_point | ok 4d900ec6e2089325 | ok 4d900ec6e2089325 |
| j_l2_update | ok 2ad361cef84565ae | ok 2ad361cef84565ae |
| j_l2_write | ok 5abeb9321e5fe277 | ok 5abeb9321e5fe277 |
| j_l3_create_vertices | ok 9d62b20ec4cc23a2 | ok 9d62b20ec4cc23a2 |
| j_l3_delete | ok 11cda5184ae180b9 | ok 11cda5184ae180b9 |
| j_l3_insert | ok 90f4d08badb025c1 | ok 90f4d08badb025c1 |
| j_l3_search | ok 912f14f621973b01 | ok 912f14f621973b01 |
| j_ne_ctl_gb_10k | ok c340277cfc981b40 | ok c340277cfc981b40 |
| j_ne_np_1 | ok 0c25f9759a51cb67 | ok 0c25f9759a51cb67 |
| j_ne_np_100 | ok cdf5e6aaf0458625 | ok cdf5e6aaf0458625 |
| j_ne_np_10k | ok fc2f5aa5c7d6c30f | ok fc2f5aa5c7d6c30f |
| j_ne_p3_1 | ok 958aac3989856054 | ok 958aac3989856054 |
| j_ne_p3_100 | ok 32e93670fb3866c7 | ok 32e93670fb3866c7 |
| j_ne_p3_10k | ok a96ef84728dd638b | ok a96ef84728dd638b |
| j_rid_ctl_get_100k | ok dea836d671b1e5a9 | ok dea836d671b1e5a9 |
| j_rid_doc_1 | ok fc122a72307e8711 | ok fc122a72307e8711 |
| j_rid_doc_100 | ok d18c1d99207b3a7f | ok d18c1d99207b3a7f |
| j_rid_doc_100k | ok 0f6367dcf7912b72 | ok 0f6367dcf7912b72 |
| j_rid_docobj_100k | ok f9b769e51b137b5f | ok f9b769e51b137b5f |
| j_rid_edge_1 | ok c8f30d3060e94fbe | ok c8f30d3060e94fbe |
| j_rid_edge_100 | ok 7e2aa2435f2488c3 | ok 7e2aa2435f2488c3 |
| j_rid_edge_100k | ok f03f1918dea58ef9 | ok f03f1918dea58ef9 |
| j_rid_edge_get_100k | ok a5a78d718907b55f | ok a5a78d718907b55f |
| j_rid_element_get_100k | ok 79de93c113537858 | ok 79de93c113537858 |
| j_rid_vertex_1 | ok e1cf22ab361818da | ok e1cf22ab361818da |
| j_rid_vertex_100 | ok 030ac81b0ae40d1e | ok 030ac81b0ae40d1e |
| j_rid_vertex_100k | ok 63db26643da8ec14 | ok 63db26643da8ec14 |
| j_rid_vertex_get_100k | ok b0f17021f3416130 | ok b0f17021f3416130 |
| j_sv_off | ok e4d695f15c4da7a2 | ok e4d695f15c4da7a2 |
| j_sv_on | ok 0ce718f84b1fb900 | ok 0ce718f84b1fb900 |
| n_async_ctl_keys_1k | ok 6dd3ad9e76c728d0 | ok 6dd3ad9e76c728d0 |
| n_async_nar_1 | ok c7fa860bbc0cfd30 | ok c7fa860bbc0cfd30 |
| n_async_nar_100 | ok d063d944571a84b5 | ok d063d944571a84b5 |
| n_async_nar_100k | ok a62174caeebc0396 | ok a62174caeebc0396 |
| n_async_nar_1k | ok 6dd3ad9e76c728d0 | ok 6dd3ad9e76c728d0 |
| n_async_nar_cb_100k | ok d5276e9e87e9c15f | ok d5276e9e87e9c15f |
| n_async_nar_cb_1k | ok 81469ffc9e7f5c51 | ok 81469ffc9e7f5c51 |
| n_async_wide_100k | ok a62174caeebc0396 | ok a62174caeebc0396 |
| n_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| n_col_lf_to_arrow_100k | ok c36b397d9800fffc | ok c36b397d9800fffc |
| n_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| n_col_lf_to_columns_100k | ok 4ec2cfaf3fb0278c | ok 4ec2cfaf3fb0278c |
| n_col_lf_to_dataframe_100k | ok c18ff81e64af643e | ok c18ff81e64af643e |
| n_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| n_col_li_to_arrow_100k | ok be2d1b41348bcc40 | ok be2d1b41348bcc40 |
| n_col_li_to_arrow_100k_bs10k | ok be2d1b41348bcc40 | ok be2d1b41348bcc40 |
| n_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| n_col_li_to_columns_100k | ok 4e621e852d8c4fd2 | ok 4e621e852d8c4fd2 |
| n_col_li_to_columns_100k_bs10k | ok 4e621e852d8c4fd2 | ok 4e621e852d8c4fd2 |
| n_col_li_to_dataframe_100k | ok 3ec8c14d92766667 | ok 3ec8c14d92766667 |
| n_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| n_col_map_to_arrow_100k | ok 783f9f2323408f7b | ok 783f9f2323408f7b |
| n_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| n_col_map_to_columns_100k | ok 1299b79574eb64f5 | ok 1299b79574eb64f5 |
| n_col_rid_to_arrow_100 | ok ca5e531f496d35de | ok ca5e531f496d35de |
| n_col_rid_to_arrow_100k | ok ddc5e09cb0afedc6 | ok ddc5e09cb0afedc6 |
| n_col_rid_to_columns_100 | ok 6578a46b798b607d | ok 6578a46b798b607d |
| n_col_rid_to_columns_100k | ok bb38e389863cc217 | ok bb38e389863cc217 |
| n_col_rid_to_dataframe_100k | ok 98b3b869bcc71150 | ok 98b3b869bcc71150 |
| n_count_1 | ok aa6e8fc1ce790a60 | ok aa6e8fc1ce790a60 |
| n_count_100 | ok 501c93e751a55f39 | ok 501c93e751a55f39 |
| n_count_100k | ok 3c45bb7117a07f4f | ok 3c45bb7117a07f4f |
| n_e2_create_vertices | ok 9d62b20ec4cc23a2 | ok 9d62b20ec4cc23a2 |
| n_e2_float_arrays | ok 86eba2ed622b7d49 | ok 86eba2ed622b7d49 |
| n_e2_hybrid_op | ok 11cda5184ae180b9 | ok 11cda5184ae180b9 |
| n_e2_new_edges | ok 238582dd69178e1e | ok 238582dd69178e1e |
| n_gb_ctl_count | ok 9fa3532444b0df60 | ok 9fa3532444b0df60 |
| n_gb_ctl_nested | ok c9b327d2132aba82 | ok c9b327d2132aba82 |
| n_gb_e_1 | ok d0a6d6aae3da0b7c | ok d0a6d6aae3da0b7c |
| n_gb_e_100 | ok bd4124f576665da4 | ok bd4124f576665da4 |
| n_gb_v_1 | ok 167c40da40df02f6 | ok 167c40da40df02f6 |
| n_gb_v_100 | ok 1be2732ea186c6fa | ok 1be2732ea186c6fa |
| n_gb_v_100k | ok 9ac0739408b8c35e | ok 9ac0739408b8c35e |
| n_gb_vec_100 | ok 5ff9482a2408fc41 | ok 5ff9482a2408fc41 |
| n_gb_vec_100k | ok 44919447d5abc107 | ok 44919447d5abc107 |
| n_gb_veclist_100k | ok c7dfd5e37e853a88 | ok c7dfd5e37e853a88 |
| n_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| n_l1_crud_insert | ok 47fa60bc1fc7cc83 | ok 47fa60bc1fc7cc83 |
| n_l1_crud_read | ok 3fd51639fbae56f8 | ok 3fd51639fbae56f8 |
| n_l1_crud_update | ok b29d94bc0f2dc108 | ok b29d94bc0f2dc108 |
| n_l1_li_load | ok 834e5974029464cf | ok 834e5974029464cf |
| n_l1_new_order | ok 772ab8fec5496d1f | ok 772ab8fec5496d1f |
| n_l1_part_load | ok 9ed892aba5d44115 | ok 9ed892aba5d44115 |
| n_l1_payment | ok 16acfdd66c1c865b | ok 16acfdd66c1c865b |
| n_l2_create_vertices | ok f4cb680b123e62f8 | ok f4cb680b123e62f8 |
| n_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| n_l2_load_total | ok dbbb7cb3d7ce3196 | ok dbbb7cb3d7ce3196 |
| n_l2_new_edges | ok a1e3f242cfc55869 | ok a1e3f242cfc55869 |
| n_l2_read_hop1 | ok 4d900ec6e2089325 | ok 4d900ec6e2089325 |
| n_l2_read_point | ok 4d900ec6e2089325 | ok 4d900ec6e2089325 |
| n_l2_update | ok 2ad361cef84565ae | ok 2ad361cef84565ae |
| n_l2_write | ok 5abeb9321e5fe277 | ok 5abeb9321e5fe277 |
| n_l3_create_vertices | ok 9d62b20ec4cc23a2 | ok 9d62b20ec4cc23a2 |
| n_l3_delete | ok 11cda5184ae180b9 | ok 11cda5184ae180b9 |
| n_l3_insert | ok 90f4d08badb025c1 | ok 90f4d08badb025c1 |
| n_l3_search | ok 912f14f621973b01 | ok 912f14f621973b01 |
| n_rep_ctl_cmd | ok a491bb2520b520ab | ok a491bb2520b520ab |
| n_rep_ctl_tx | ok b2c0c3d15f319be9 | ok b2c0c3d15f319be9 |
| n_rep_point | ok 34da556372501f07 | ok 34da556372501f07 |
| n_rep_sc_1 | ok 5617b3cae930f057 | ok 5617b3cae930f057 |
| n_rep_sc_100 | ok 1c764ecb3dde54f5 | ok 1c764ecb3dde54f5 |
| n_rep_sc_100k | ok f1bbeb8b326b0d31 | ok f1bbeb8b326b0d31 |
| n_rep_vec_1 | ok ba0f66abb5c36241 | ok ba0f66abb5c36241 |
| n_rep_vec_100 | ok a6ef9e91f324c6f8 | ok a6ef9e91f324c6f8 |
| n_rep_vec_100k | ok 40b599749a64c5dd | ok 40b599749a64c5dd |
| n_sv_off | ok e4d695f15c4da7a2 | ok e4d695f15c4da7a2 |
| n_sv_on | ok 0ce718f84b1fb900 | ok 0ce718f84b1fb900 |
| n_vidx_ctl_find_nearest_d128_k10 | ok f458e7e83dfaaad3 | ok f458e7e83dfaaad3 |
| n_vidx_d128_k1 | ok 60c850b2eaa0e0a6 | ok 60c850b2eaa0e0a6 |
| n_vidx_d128_k10 | ok f458e7e83dfaaad3 | ok f458e7e83dfaaad3 |
| n_vidx_d128_k100 | ok c33b8ba51e9e44fe | ok c33b8ba51e9e44fe |
| n_vidx_d128_k10_f64 | ok f458e7e83dfaaad3 | ok f458e7e83dfaaad3 |
| n_vidx_d128_k10_filt | ok f458e7e83dfaaad3 | ok f458e7e83dfaaad3 |
| n_vidx_d768_k1 | ok 60c850b2eaa0e0a6 | ok 60c850b2eaa0e0a6 |
| n_vidx_d768_k10 | ok f458e7e83dfaaad3 | ok f458e7e83dfaaad3 |
| n_vidx_d768_k100 | ok c33b8ba51e9e44fe | ok c33b8ba51e9e44fe |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #389 | - | n_count_100k (WEAK) |
| #390 | - | n_gb_v_1 (WEAK), n_gb_v_100 (WEAK), n_gb_v_100k (WEAK), n_gb_vec_100 (WEAK), n_gb_vec_100k (WEAK), n_gb_veclist_100k (WEAK) |
| #391 | - | j_gb_v_1 (WEAK), j_gb_v_100 (WEAK), j_gb_v_100k (WEAK), j_gb_vec_100 (WEAK), j_gb_vec_100k (WEAK), j_gb_e_1 (WEAK), j_gb_e_100 (WEAK) |
| #392 | - | j_im_narrow_1 (WEAK), j_im_narrow_100 (WEAK), j_im_narrow_10k (WEAK), j_im_narrow_100k (WEAK), j_im_wide_100 (WEAK), j_im_wide_10k (WEAK), j_im_wide_100k (WEAK), j_im_widenull_10k (WEAK), j_im_narrow_par_100k (WEAK) |
| #393 | - | n_async_nar_100 (WEAK), n_async_nar_1k (WEAK), n_async_nar_100k (WEAK), n_async_nar_cb_1k (WEAK), n_async_nar_cb_100k (WEAK), n_async_wide_100k (WEAK) |
| #394 | - | n_col_rid_to_columns_100 (WEAK), n_col_rid_to_arrow_100 (WEAK), n_col_rid_to_columns_100k (WEAK), n_col_rid_to_arrow_100k (WEAK), n_col_li_to_columns_100 (WEAK), n_col_li_to_arrow_100 (WEAK), n_col_li_to_columns_100k (WEAK), n_col_li_to_arrow_100k (WEAK), n_col_lf_to_columns_100 (WEAK), n_col_lf_to_arrow_100 (WEAK), n_col_lf_to_columns_100k (WEAK), n_col_lf_to_arrow_100k (WEAK), n_col_rid_to_dataframe_100k (WEAK), n_col_li_to_dataframe_100k (WEAK), n_col_lf_to_dataframe_100k (WEAK), n_col_li_to_columns_100k_bs10k (WEAK), n_col_li_to_arrow_100k_bs10k (WEAK), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_rid_to_arrow_100k (WEAK), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (WEAK), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (WEAK), j_col_lf_to_arrow_100k (WEAK), j_col_rid_to_dataframe_100k (WEAK), j_col_li_to_dataframe_100k (WEAK), j_col_lf_to_dataframe_100k (WEAK), j_col_li_to_columns_100k_bs10k (WEAK), j_col_li_to_arrow_100k_bs10k (WEAK) |
| #395 | - | j_rid_vertex_1 (WEAK), j_rid_vertex_100 (WEAK), j_rid_vertex_100k (WEAK), j_rid_edge_1 (WEAK), j_rid_edge_100 (WEAK), j_rid_edge_100k (WEAK), j_rid_doc_1 (WEAK), j_rid_doc_100 (WEAK), j_rid_doc_100k (WEAK), j_rid_vertex_get_100k (WEAK), j_rid_edge_get_100k (WEAK), j_rid_element_get_100k (WEAK), j_rid_docobj_100k (WEAK) |
| #396 | - | j_ne_np_1 (WEAK), j_ne_np_100 (WEAK), j_ne_np_10k (WEAK), j_ne_p3_1 (WEAK), j_ne_p3_100 (WEAK), j_ne_p3_10k (WEAK) |
| #397 | - | n_rep_point (WEAK), n_rep_sc_1 (WEAK), n_rep_sc_100 (WEAK), n_rep_sc_100k (WEAK), n_rep_vec_1 (WEAK), n_rep_vec_100 (WEAK), n_rep_vec_100k (WEAK) |
| #398 | - | n_vidx_d128_k1 (WEAK), n_vidx_d128_k10 (WEAK), n_vidx_d128_k100 (WEAK), n_vidx_d768_k1 (WEAK), n_vidx_d768_k10 (WEAK), n_vidx_d768_k100 (WEAK), n_vidx_d128_k10_f64 (WEAK), n_vidx_d128_k10_filt (WEAK) |
| GUARD | - | n_l1_part_load (WEAK), n_l1_li_load (WEAK), n_l1_new_order (WEAK), n_l1_payment (WEAK), n_l1_crud_insert (WEAK), n_l1_crud_update (WEAK), n_l1_crud_delete (WEAK), n_l1_crud_read (WEAK), n_l2_create_vertices (WEAK), n_l2_new_edges (WEAK), n_l2_load_total (WEAK), n_l2_write (WEAK), n_l2_update (WEAK), n_l2_delete (WEAK), n_l2_read_point (WEAK), n_l2_read_hop1 (WEAK), n_e2_float_arrays (WEAK), n_e2_create_vertices (WEAK), n_e2_hybrid_op (WEAK), n_l3_create_vertices (WEAK), n_l3_search (WEAK), n_l3_insert (WEAK), n_l3_delete (WEAK), j_l1_part_load (WEAK), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK), j_e2_float_arrays (WEAK), j_e2_create_vertices (WEAK), j_e2_hybrid_op (WEAK), j_l3_create_vertices (WEAK), j_l3_search (WEAK), j_l3_insert (WEAK), j_l3_delete (WEAK), n_sv_off (WEAK), n_sv_on (WEAK), j_sv_off (WEAK), j_sv_on (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 266.7 | 269.9 | - | 185.5 | 188.6 | - | 1365.3 | 389120.0 |
| j_col_lf_to_arrow_100k | 267.3 | 277.7 | - | 186.1 | 196.4 | - | 4096.0 | 1294336.0 |
| j_col_lf_to_columns_100 | 266.6 | 268.3 | - | 185.4 | 187.0 | - | 19114.7 | 417792.0 |
| j_col_lf_to_columns_100k | 266.8 | 273.8 | - | 185.6 | 192.4 | - | 2048.0 | 1286144.0 |
| j_col_lf_to_dataframe_100k | 270.7 | 286.4 | - | 188.1 | 203.8 | - | 4096.0 | 4096.0 |
| j_col_li_to_arrow_100 | 266.1 | 260.2 | - | 184.9 | 178.9 | - | 1365.3 | 15018.7 |
| j_col_li_to_arrow_100k | 266.4 | 266.5 | - | 185.2 | 185.2 | - | 28672.0 | 1460224.0 |
| j_col_li_to_arrow_100k_bs10k | 271.3 | 286.4 | - | 188.8 | 203.8 | - | 4096.0 | 8192.0 |
| j_col_li_to_columns_100 | 265.9 | 260.0 | - | 184.8 | 178.8 | - | 4096.0 | 6826.7 |
| j_col_li_to_columns_100k | 266.3 | 262.3 | - | 185.1 | 181.0 | - | 0.0 | 1091584.0 |
| j_col_li_to_columns_100k_bs10k | 271.3 | 286.4 | - | 188.7 | 203.8 | - | 0.0 | 0.0 |
| j_col_li_to_dataframe_100k | 269.0 | 292.4 | - | 186.4 | 209.8 | - | 2048.0 | 4096.0 |
| j_col_map_to_arrow_100 | 267.6 | 281.1 | - | 186.2 | 199.6 | - | 1365.3 | 397312.0 |
| j_col_map_to_arrow_100k | 267.8 | 287.6 | - | 186.3 | 206.0 | - | 4096.0 | 608256.0 |
| j_col_map_to_columns_100 | 267.4 | 279.4 | - | 186.2 | 198.0 | - | 4096.0 | 415061.3 |
| j_col_map_to_columns_100k | 267.7 | 285.1 | - | 186.3 | 203.6 | - | 20480.0 | 1384448.0 |
| j_col_rid_to_arrow_100 | 265.5 | 259.6 | - | 184.8 | 178.7 | - | 25941.3 | 19114.7 |
| j_col_rid_to_arrow_100k | 265.8 | 259.9 | - | 184.8 | 178.8 | - | 2048.0 | 4096.0 |
| j_col_rid_to_columns_100 | 180.4 | 174.7 | - | 132.9 | 127.3 | - | 110592.0 | 87381.3 |
| j_col_rid_to_columns_100k | 265.8 | 259.8 | - | 184.8 | 178.8 | - | 10240.0 | 4096.0 |
| j_col_rid_to_dataframe_100k | 268.0 | 287.8 | - | 186.4 | 206.0 | - | 8192.0 | 2048.0 |
| j_ctl_point | 177.6 | 180.4 | - | 130.1 | 132.9 | - | 1669.1 | 1280.0 |
| j_e2_create_vertices | 171.8 | 168.7 | - | 124.3 | 121.2 | - | 11479.0 | 4341.8 |
| j_e2_float_arrays | 161.5 | 164.8 | - | 114.2 | 117.4 | - | 0.0 | 15.4 |
| j_e2_hybrid_op | 206.6 | 235.0 | - | 157.4 | 185.6 | - | 26624.0 | 21094.4 |
| j_e2_new_edges | 183.7 | 180.9 | - | 135.9 | 133.0 | - | 3030.2 | 1100.0 |
| j_gb_ctl_count | 217.3 | 215.7 | - | 169.4 | 167.8 | - | 12.3 | 38.2 |
| j_gb_ctl_nested | 217.1 | 215.3 | - | 169.1 | 167.5 | - | 1859.6 | 81.9 |
| j_gb_e_1 | 217.8 | 216.4 | - | 169.9 | 168.5 | - | 0.0 | 0.0 |
| j_gb_e_100 | 226.5 | 228.0 | - | 178.6 | 180.2 | - | 0.0 | 0.0 |
| j_gb_v_1 | 167.4 | 159.1 | - | 120.0 | 111.7 | - | 9830.4 | 9011.2 |
| j_gb_v_100 | 180.2 | 171.9 | - | 132.4 | 124.1 | - | 21517.7 | 10103.5 |
| j_gb_v_100k | 188.8 | 189.7 | - | 141.0 | 141.8 | - | 3211.3 | 3522.6 |
| j_gb_vec_100 | 202.2 | 202.9 | - | 154.4 | 155.1 | - | 3659.1 | 3481.6 |
| j_gb_vec_100k | 211.3 | 213.6 | - | 163.4 | 165.7 | - | 4382.7 | 450.6 |
| j_im_ctl_decimal_10k | 199.1 | 216.8 | - | 151.7 | 169.4 | - | 2.0 | 995.3 |
| j_im_narrow_1 | 168.0 | 164.0 | - | 120.8 | 116.9 | - | 4915.2 | 137625.6 |
| j_im_narrow_100 | 159.9 | 174.6 | - | 112.5 | 127.2 | - | 5802.7 | 1747.6 |
| j_im_narrow_100k | 166.2 | 178.5 | - | 118.7 | 131.1 | - | 104.4 | 139.3 |
| j_im_narrow_10k | 165.4 | 176.1 | - | 117.9 | 128.6 | - | 737.3 | 141.3 |
| j_im_narrow_par_100k | 199.1 | 213.1 | - | 151.6 | 165.7 | - | 206.8 | 2818.0 |
| j_im_wide_100 | 169.1 | 178.1 | - | 121.6 | 130.6 | - | 3549.9 | 12943.4 |
| j_im_wide_100k | 181.9 | 184.8 | - | 134.4 | 137.4 | - | 2134.0 | 1620.0 |
| j_im_wide_10k | 177.7 | 180.9 | - | 130.2 | 133.4 | - | 260.1 | 788.5 |
| j_im_widenull_10k | 198.7 | 205.3 | - | 151.2 | 157.8 | - | 997.4 | 7440.4 |
| j_l1_crud_delete | 210.1 | 214.6 | - | 162.4 | 166.9 | - | 1024.0 | 183022.9 |
| j_l1_crud_insert | 195.6 | 197.2 | - | 147.9 | 149.5 | - | 98850.1 | 108134.4 |
| j_l1_crud_read | 200.4 | 198.0 | - | 152.7 | 150.3 | - | 80759.5 | 11195.7 |
| j_l1_crud_update | 207.1 | 204.1 | - | 159.4 | 156.3 | - | 116599.5 | 104721.1 |
| j_l1_li_load | 185.9 | 178.5 | - | 131.2 | 130.8 | - | -3801.1 | 438.3 |
| j_l1_new_order | 188.7 | 183.1 | - | 141.0 | 135.4 | - | 3618.1 | 12629.3 |
| j_l1_part_load | 183.2 | 173.2 | - | 135.8 | 125.9 | - | 6377.5 | 7436.3 |
| j_l1_payment | 189.5 | 183.5 | - | 141.7 | 135.8 | - | 8055.5 | 2935.5 |
| j_l2_create_vertices | 196.3 | 199.7 | - | 149.0 | 152.4 | - | 6628.7 | 20650.7 |
| j_l2_delete | 331.6 | 296.7 | - | 283.9 | 249.1 | - | 14336.0 | 378060.8 |
| j_l2_load_total | 262.2 | 259.6 | - | 214.6 | 212.0 | - | 14989.7 | 9704.1 |
| j_l2_new_edges | 212.6 | 221.8 | - | 165.0 | 174.2 | - | 3920.8 | 1285.7 |
| j_l2_read_hop1 | 332.4 | 297.2 | - | 284.8 | 249.5 | - | 5461.3 | 3003.7 |
| j_l2_read_point | 332.0 | 296.8 | - | 284.3 | 249.2 | - | 546.1 | 819.2 |
| j_l2_update | 330.9 | 282.2 | - | 283.3 | 234.5 | - | 10854.4 | 106393.6 |
| j_l2_write | 327.2 | 324.1 | - | 279.5 | 227.2 | - | 563200.0 | -988672.0 |
| j_l3_create_vertices | 173.7 | 175.8 | - | 116.1 | 128.3 | - | -12277.8 | 12421.1 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 201.6 | 213.6 | - | 152.4 | 164.3 | - | 3276.8 | 27729.9 |
| j_l3_search | 199.7 | 201.0 | - | 150.5 | 151.7 | - | 16793.6 | 63078.4 |
| j_ne_ctl_gb_10k | 172.8 | 184.8 | - | 125.1 | 137.1 | - | 21995.5 | 122.9 |
| j_ne_np_1 | 161.8 | 191.2 | - | 114.5 | 143.8 | - | 4096.0 | 4096.0 |
| j_ne_np_100 | 163.3 | 177.3 | - | 115.8 | 129.8 | - | 1720.3 | 9359.4 |
| j_ne_np_10k | 163.9 | 181.6 | - | 116.5 | 134.1 | - | 1297.1 | 12588.4 |
| j_ne_p3_1 | 165.0 | 182.4 | - | 117.4 | 134.9 | - | 2457.6 | 3276.8 |
| j_ne_p3_100 | 165.2 | 183.6 | - | 117.6 | 136.0 | - | 389.1 | 348.2 |
| j_ne_p3_10k | 165.5 | 183.6 | - | 117.9 | 136.0 | - | 191.1 | 13.7 |
| j_rid_ctl_get_100k | 220.7 | 220.8 | - | 173.2 | 173.2 | - | 1133.2 | 34.1 |
| j_rid_doc_1 | 209.4 | 212.6 | - | 161.9 | 165.1 | - | 7372.8 | 7782.4 |
| j_rid_doc_100 | 209.9 | 213.1 | - | 162.4 | 165.6 | - | 1160.5 | 1146.9 |
| j_rid_doc_100k | 212.1 | 215.2 | - | 164.5 | 167.6 | - | 1092.3 | 1041.1 |
| j_rid_docobj_100k | 219.4 | 220.7 | - | 171.9 | 173.2 | - | 102.4 | 6.8 |
| j_rid_edge_1 | 205.0 | 208.4 | - | 157.4 | 160.9 | - | 7782.4 | 7372.8 |
| j_rid_edge_100 | 205.6 | 209.0 | - | 158.1 | 161.4 | - | 1529.2 | 1215.1 |
| j_rid_edge_100k | 208.0 | 211.3 | - | 160.5 | 163.8 | - | 1194.7 | 1163.9 |
| j_rid_edge_get_100k | 216.7 | 219.7 | - | 169.1 | 172.2 | - | 1232.2 | 1208.3 |
| j_rid_element_get_100k | 217.9 | 220.7 | - | 170.3 | 173.1 | - | 959.1 | 778.2 |
| j_rid_vertex_1 | 200.7 | 204.1 | - | 153.1 | 156.5 | - | 9830.4 | 8601.6 |
| j_rid_vertex_100 | 201.2 | 204.7 | - | 153.7 | 157.1 | - | 1242.5 | 1228.8 |
| j_rid_vertex_100k | 203.5 | 207.0 | - | 156.0 | 159.4 | - | 1215.1 | 1187.8 |
| j_rid_vertex_get_100k | 215.2 | 218.3 | - | 167.6 | 170.7 | - | 1771.5 | 1781.8 |
| j_sv_off | 160.3 | 163.2 | - | 113.0 | 116.0 | - | 583.7 | 471.0 |
| j_sv_on | 169.7 | 165.7 | - | 122.2 | 118.3 | - | 14807.0 | 4669.4 |
| n_async_ctl_keys_1k | 124.9 | 124.9 | - | 59.4 | 59.4 | - | 3099.3 | 3085.7 |
| n_async_nar_1 | 106.6 | 106.6 | - | 42.3 | 42.3 | - | 101580.8 | 102400.0 |
| n_async_nar_100 | 112.2 | 112.2 | - | 46.8 | 46.8 | - | 3481.6 | 3543.0 |
| n_async_nar_100k | 115.1 | 115.1 | - | 49.7 | 49.7 | - | 2614.6 | 2614.6 |
| n_async_nar_1k | 113.3 | 113.3 | - | 47.9 | 47.9 | - | 2867.2 | 2880.9 |
| n_async_nar_cb_100k | 119.8 | 119.8 | - | 54.3 | 54.3 | - | 4792.3 | 4683.1 |
| n_async_nar_cb_1k | 116.8 | 116.8 | - | 51.3 | 51.3 | - | 4164.3 | 4205.2 |
| n_async_wide_100k | 123.6 | 123.6 | - | 58.1 | 58.1 | - | 5939.2 | 5925.5 |
| n_col_lf_to_arrow_100 | 213.1 | 213.4 | - | 110.8 | 110.8 | - | 177493.3 | 177493.3 |
| n_col_lf_to_arrow_100k | 219.9 | 220.2 | - | 117.6 | 117.6 | - | 1185792.0 | 1185792.0 |
| n_col_lf_to_columns_100 | 212.4 | 212.7 | - | 110.1 | 110.2 | - | 187050.7 | 187050.7 |
| n_col_lf_to_columns_100k | 216.5 | 216.8 | - | 114.2 | 114.2 | - | 1187840.0 | 1187840.0 |
| n_col_lf_to_dataframe_100k | 229.0 | 229.3 | - | 124.8 | 124.8 | - | 0.0 | 0.0 |
| n_col_li_to_arrow_100 | 204.2 | 204.5 | - | 101.9 | 102.0 | - | 188416.0 | 188416.0 |
| n_col_li_to_arrow_100k | 211.7 | 211.9 | - | 109.4 | 109.4 | - | 1306624.0 | 1306624.0 |
| n_col_li_to_arrow_100k_bs10k | 229.0 | 229.3 | - | 124.8 | 124.8 | - | 0.0 | 0.0 |
| n_col_li_to_columns_100 | 203.3 | 203.6 | - | 101.2 | 101.2 | - | 199338.7 | 199338.7 |
| n_col_li_to_columns_100k | 207.9 | 208.2 | - | 105.7 | 105.7 | - | 1308672.0 | 1308672.0 |
| n_col_li_to_columns_100k_bs10k | 229.0 | 229.3 | - | 124.8 | 124.8 | - | 2048.0 | 2048.0 |
| n_col_li_to_dataframe_100k | 229.0 | 229.3 | - | 124.8 | 124.8 | - | 4096.0 | 4096.0 |
| n_col_map_to_arrow_100 | 221.6 | 221.9 | - | 119.1 | 119.1 | - | 187050.7 | 187050.7 |
| n_col_map_to_arrow_100k | 228.0 | 228.2 | - | 124.8 | 124.8 | - | 0.0 | 0.0 |
| n_col_map_to_columns_100 | 220.7 | 221.0 | - | 118.4 | 118.4 | - | 196608.0 | 196608.0 |
| n_col_map_to_columns_100k | 225.3 | 225.5 | - | 122.7 | 122.7 | - | 1267712.0 | 1267712.0 |
| n_col_rid_to_arrow_100 | 195.7 | 196.0 | - | 93.9 | 93.9 | - | 170666.7 | 170666.7 |
| n_col_rid_to_arrow_100k | 202.5 | 202.8 | - | 100.4 | 100.5 | - | 1146880.0 | 1146880.0 |
| n_col_rid_to_columns_100 | 118.4 | 118.4 | - | 49.6 | 49.6 | - | 299008.0 | 299008.0 |
| n_col_rid_to_columns_100k | 199.2 | 199.5 | - | 97.1 | 97.2 | - | 1146880.0 | 1146880.0 |
| n_col_rid_to_dataframe_100k | 228.2 | 228.5 | - | 124.8 | 124.8 | - | 0.0 | 0.0 |
| n_count_1 | 119.0 | 118.9 | - | 50.6 | 50.6 | - | 14336.0 | 14131.2 |
| n_count_100 | 121.3 | 121.2 | - | 52.7 | 52.7 | - | 175718.4 | 175308.8 |
| n_count_100k | 131.3 | 131.3 | - | 62.7 | 62.7 | - | 3383296.0 | 3383296.0 |
| n_e2_create_vertices | 116.0 | 116.0 | - | 47.8 | 47.8 | - | 4459.5 | 4454.4 |
| n_e2_float_arrays | 109.2 | 109.3 | - | 43.0 | 43.0 | - | 0.0 | 0.0 |
| n_e2_hybrid_op | 175.9 | 175.8 | - | 94.5 | 94.5 | - | 321126.4 | 320921.6 |
| n_e2_new_edges | 138.4 | 138.4 | - | 67.5 | 67.5 | - | 5645.2 | 5648.7 |
| n_gb_ctl_count | 146.6 | 146.6 | - | 76.2 | 76.2 | - | 0.0 | 0.0 |
| n_gb_ctl_nested | 160.6 | 160.6 | - | 68.8 | 68.8 | - | -6777.5 | -6776.1 |
| n_gb_e_1 | 154.2 | 154.1 | - | 83.4 | 83.4 | - | 0.0 | 0.0 |
| n_gb_e_100 | 140.6 | 140.6 | - | 69.2 | 69.2 | - | 0.0 | 0.0 |
| n_gb_v_1 | 116.4 | 116.4 | - | 51.1 | 51.1 | - | 101580.8 | 102400.0 |
| n_gb_v_100 | 131.5 | 131.5 | - | 63.3 | 63.3 | - | 2607.8 | 2594.1 |
| n_gb_v_100k | 142.2 | 142.3 | - | 74.1 | 74.1 | - | 1744.9 | 1736.7 |
| n_gb_vec_100 | 134.7 | 134.7 | - | 65.7 | 65.7 | - | 0.0 | 0.0 |
| n_gb_vec_100k | 143.0 | 143.0 | - | 72.9 | 72.9 | - | 135.2 | 135.2 |
| n_gb_veclist_100k | 151.8 | 151.8 | - | 81.1 | 81.1 | - | 1085.4 | 1089.5 |
| n_l1_crud_delete | 158.5 | 158.4 | - | 86.6 | 86.6 | - | 74069.3 | 73932.8 |
| n_l1_crud_insert | 153.9 | 153.9 | - | 82.3 | 82.3 | - | 0.0 | 0.0 |
| n_l1_crud_read | 153.9 | 153.9 | - | 82.3 | 82.3 | - | 0.0 | 0.0 |
| n_l1_crud_update | 153.9 | 153.9 | - | 82.3 | 82.3 | - | 0.0 | 0.0 |
| n_l1_li_load | 127.3 | 127.3 | - | 58.5 | 58.5 | - | 2000.9 | 2000.9 |
| n_l1_new_order | 154.1 | 154.2 | - | 82.3 | 82.3 | - | 220569.6 | 220501.3 |
| n_l1_part_load | 118.6 | 118.5 | - | 51.1 | 51.1 | - | 3295.2 | 3295.2 |
| n_l1_payment | 153.7 | 153.7 | - | 82.3 | 82.3 | - | 68.3 | 68.3 |
| n_l2_create_vertices | 128.8 | 128.8 | - | 59.4 | 59.4 | - | 1344.9 | 1344.9 |
| n_l2_delete | 168.2 | 168.5 | - | 63.3 | 63.3 | - | -20377.6 | -21504.0 |
| n_l2_load_total | 164.5 | 164.5 | - | 79.4 | 79.4 | - | -2083.8 | -2085.5 |
| n_l2_new_edges | 137.5 | 137.5 | - | 66.5 | 66.5 | - | 0.0 | 0.0 |
| n_l2_read_hop1 | 142.6 | 142.8 | - | 63.3 | 63.3 | - | 0.0 | 0.0 |
| n_l2_read_point | 142.2 | 142.4 | - | 63.3 | 63.3 | - | 0.0 | 0.0 |
| n_l2_update | 142.7 | 143.0 | - | 64.1 | 64.1 | - | 102.4 | 102.4 |
| n_l2_write | 172.9 | 173.1 | - | 64.1 | 64.1 | - | -591360.0 | -590950.4 |
| n_l3_create_vertices | 114.2 | 114.0 | - | 46.0 | 46.0 | - | 3799.0 | 3804.2 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 165.9 | 165.8 | - | 84.8 | 84.8 | - | 5324.8 | 5324.8 |
| n_l3_search | 164.0 | 163.9 | - | 83.8 | 83.8 | - | 0.0 | 0.0 |
| n_rep_ctl_cmd | 152.9 | 152.4 | - | 80.9 | 80.9 | - | 56401.9 | 56811.5 |
| n_rep_ctl_tx | 151.9 | 151.5 | - | 80.9 | 81.0 | - | 0.0 | 0.0 |
| n_rep_point | 124.3 | 124.2 | - | 55.9 | 55.9 | - | 13885.4 | 13885.4 |
| n_rep_sc_1 | 125.5 | 125.5 | - | 56.9 | 56.9 | - | 14131.2 | 14131.2 |
| n_rep_sc_100 | 126.9 | 126.8 | - | 58.1 | 58.1 | - | 1663.0 | 1663.0 |
| n_rep_sc_100k | 129.7 | 129.7 | - | 60.9 | 60.9 | - | 1638.4 | 1645.2 |
| n_rep_vec_1 | 130.1 | 130.0 | - | 61.3 | 61.3 | - | 14950.4 | 14950.4 |
| n_rep_vec_100 | 131.5 | 131.5 | - | 62.7 | 62.7 | - | 2129.9 | 2121.7 |
| n_rep_vec_100k | 135.8 | 135.8 | - | 67.0 | 67.0 | - | 2553.2 | 2553.2 |
| n_sv_off | 124.5 | 124.5 | - | 59.3 | 59.3 | - | 24975.4 | 24975.4 |
| n_sv_on | 149.0 | 149.0 | - | 81.8 | 81.8 | - | 76656.6 | 76615.7 |
| n_vidx_ctl_find_nearest_d128_k10 | 142.5 | 141.9 | - | 62.5 | 61.9 | - | 33996.8 | 30515.2 |
| n_vidx_d128_k1 | 140.6 | 140.7 | - | 61.4 | 61.1 | - | 13721.6 | -13516.8 |
| n_vidx_d128_k10 | 140.7 | 140.7 | - | 61.4 | 61.4 | - | 16384.0 | 15974.4 |
| n_vidx_d128_k100 | 142.3 | 141.5 | - | 62.8 | 62.2 | - | 48742.4 | 63283.2 |
| n_vidx_d128_k10_f64 | 142.4 | 140.1 | - | 61.3 | 60.7 | - | -81510.4 | 136806.4 |
| n_vidx_d128_k10_filt | 140.8 | 140.2 | - | 61.4 | 60.8 | - | 5120.0 | 4710.4 |
| n_vidx_d768_k1 | 148.5 | 148.2 | - | 68.2 | 68.0 | - | 0.0 | 0.0 |
| n_vidx_d768_k10 | 148.2 | 148.1 | - | 67.7 | 67.6 | - | 0.0 | -24371.2 |
| n_vidx_d768_k100 | 147.8 | 148.5 | - | 67.2 | 68.3 | - | -1843.2 | 36454.4 |

## Summary

IMPROVED 0, FASTER 0, SAME 0, UNRESOLVED 0, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, WEAK 174, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_arrow_100k, j_col_lf_to_columns_100, j_col_lf_to_columns_100k, j_col_lf_to_dataframe_100k, j_col_li_to_arrow_100, j_col_li_to_arrow_100k, j_col_li_to_arrow_100k_bs10k, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_li_to_columns_100k_bs10k, j_col_li_to_dataframe_100k, j_col_rid_to_arrow_100, j_col_rid_to_arrow_100k, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_col_rid_to_dataframe_100k, j_e2_create_vertices, j_e2_float_arrays, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_1, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_part_load, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_create_vertices, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_docobj_100k, j_rid_edge_1, j_rid_edge_100, j_rid_edge_100k, j_rid_edge_get_100k, j_rid_element_get_100k, j_rid_vertex_1, j_rid_vertex_100, j_rid_vertex_100k, j_rid_vertex_get_100k, j_sv_off, j_sv_on, n_async_nar_100, n_async_nar_100k, n_async_nar_1k, n_async_nar_cb_100k, n_async_nar_cb_1k, n_async_wide_100k, n_col_lf_to_arrow_100, n_col_lf_to_arrow_100k, n_col_lf_to_columns_100, n_col_lf_to_columns_100k, n_col_lf_to_dataframe_100k, n_col_li_to_arrow_100, n_col_li_to_arrow_100k, n_col_li_to_arrow_100k_bs10k, n_col_li_to_columns_100, n_col_li_to_columns_100k, n_col_li_to_columns_100k_bs10k, n_col_li_to_dataframe_100k, n_col_rid_to_arrow_100, n_col_rid_to_arrow_100k, n_col_rid_to_columns_100, n_col_rid_to_columns_100k, n_col_rid_to_dataframe_100k, n_count_100k, n_e2_create_vertices, n_e2_float_arrays, n_e2_hybrid_op, n_gb_v_1, n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_vec_100k, n_gb_veclist_100k, n_l1_crud_delete, n_l1_crud_insert, n_l1_crud_read, n_l1_crud_update, n_l1_li_load, n_l1_new_order, n_l1_part_load, n_l1_payment, n_l2_create_vertices, n_l2_delete, n_l2_load_total, n_l2_new_edges, n_l2_read_hop1, n_l2_read_point, n_l2_update, n_l2_write, n_l3_create_vertices, n_l3_delete, n_l3_insert, n_l3_search, n_rep_point, n_rep_sc_1, n_rep_sc_100, n_rep_sc_100k, n_rep_vec_1, n_rep_vec_100, n_rep_vec_100k, n_sv_off, n_sv_on, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10, n_vidx_d768_k100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (147 item(s); first: j_col_lf_to_arrow_100: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_arrow_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_dataframe_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 147
