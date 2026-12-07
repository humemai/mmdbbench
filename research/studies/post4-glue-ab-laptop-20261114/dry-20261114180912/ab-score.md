# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 132 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1.post3:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.11.1.post3:55b427a51d2e

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 1024.9 | 1118.3 | 1207.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_arrow_100k | target | #394 | 4049.1 | 2855.7 | 3163.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100 | target | #394 | 1334.3 | 1336.5 | 1352.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 3767.4 | 4394.9 | 17825.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_dataframe_100k | target | #394 | 2066.5 | 1974.3 | 5842.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100 | target | #394 | 1274.1 | 1516.8 | 1400.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 24447.4 | 24001.2 | 3784.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 1559.0 | 1446.3 | 1329.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100 | target | #394 | 2080.8 | 1340.1 | 1279.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 4167.2 | 5454.0 | 19544.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 1600.0 | 1541.7 | 1641.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_dataframe_100k | target | #394 | 6310.7 | 3150.7 | 17532.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_map_to_arrow_100 | control | #394 | 1237.4 | 859.2 | 9560.4 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_arrow_100k | control | #394 | 2832.5 | 3120.8 | 2205.7 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_columns_100 | control | #394 | 1233.6 | 921.7 | 1014.9 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_map_to_columns_100k | control | #394 | 2949.2 | 3737.2 | 3695.5 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_col_rid_to_arrow_100 | target | #394 | 2200.9 | 2643.4 | 2625.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 5316.9 | 5203.9 | 5299.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100 | target | #394 | 9597.8 | 9914.9 | 8383.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_columns_100k | target | #394 | 4982.7 | 6148.8 | 5226.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 4733.8 | 3714.2 | 3400.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ctl_point | control | control | 165.3 | 184.3 | 200.6 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_e2_create_vertices | guard | GUARD | 263.0 | 248.0 | 242.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_float_arrays | guard | GUARD | 2.884 | 2.846 | 2.771 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_hybrid_op | guard | GUARD | 3763.4 | 5435.0 | 4961.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_e2_new_edges | control | GUARD | 37.935 | 48.204 | 33.003 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_gb_ctl_count | control | control of #391 | 10.669 | 7.563 | 7.114 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_gb_ctl_nested | control | control of #391 | 19.689 | 14.499 | 14.407 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_gb_e_1 | target | #391 | 63.760 | 64.973 | 56.877 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_e_100 | target | #391 | 41.008 | 6.807 | 8.040 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_1 | target | #391 | 960.1 | 3287.0 | 947.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100 | target | #391 | 186.9 | 342.3 | 308.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_v_100k | target | #391 | 57.206 | 62.772 | 88.315 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100 | target | #391 | 29.591 | 28.021 | 38.530 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_gb_vec_100k | target | #391 | 20.723 | 14.712 | 17.274 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_ctl_decimal_10k | control | control of #392 | 11.128 | 9.621 | 11.954 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_im_narrow_1 | target | #392 | 1331.4 | 1873.6 | 1473.5 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100 | target | #392 | 111.5 | 100.1 | 116.3 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_100k | target | #392 | 9.995 | 10.117 | 10.015 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_10k | target | #392 | 27.646 | 17.268 | 18.592 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_narrow_par_100k | target | #392 | 21.703 | 17.488 | 24.206 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100 | target | #392 | 67.498 | 67.808 | 76.931 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_100k | target | #392 | 30.260 | 32.578 | 31.428 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_wide_10k | target | #392 | 27.883 | 38.015 | 31.555 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_im_widenull_10k | target | #392 | 34.558 | 29.013 | 28.044 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_delete | guard | GUARD | 799.5 | 875.5 | 765.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 771.0 | 697.4 | 480.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 112.6 | 216.7 | 273.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 431.7 | 417.4 | 487.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 43.884 | 27.798 | 46.209 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 2158.7 | 2934.5 | 2213.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 135.4 | 140.5 | 135.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_payment | guard | GUARD | 1366.6 | 1533.6 | 1548.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 103.0 | 143.8 | 182.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 2780.0 | 3198.0 | 3112.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 28.516 | 38.024 | 43.633 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 6.533 | 11.632 | 11.027 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 947.1 | 387.1 | 383.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 298.0 | 169.0 | 233.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 578.4 | 681.8 | 783.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 3228.4 | 1379.1 | 2815.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_create_vertices | guard | GUARD | 210.0 | 229.9 | 218.8 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_delete | guard | GUARD | 191.7 | 128.9 | 269.4 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_insert | guard | GUARD | 308.2 | 227.3 | 173.8 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l3_search | guard | GUARD | 1628.9 | 1857.9 | 1590.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 11.254 | 12.559 | 15.106 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_ne_np_1 | target | #396 | 1248.7 | 1527.7 | 2505.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_100 | target | #396 | 267.3 | 166.9 | 219.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_10k | target | #396 | 166.1 | 97.632 | 76.864 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_1 | target | #396 | 1361.2 | 982.6 | 1226.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_100 | target | #396 | 84.893 | 92.291 | 85.407 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_10k | target | #396 | 53.892 | 55.428 | 50.725 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 10.351 | 10.635 | 11.378 | - | - | - | WEAK | 0 clean pairs (< 10) |
| j_rid_doc_1 | target | #395 | 28.426 | 25.513 | 29.664 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_doc_100 | target | #395 | 13.562 | 10.940 | 12.873 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_doc_100k | target | #395 | 11.810 | 10.310 | 11.157 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_docobj_100k | target | #395 | 2.043 | 1.903 | 2.011 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_1 | target | #395 | 27.381 | 27.307 | 29.265 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_100 | target | #395 | 13.814 | 12.242 | 13.182 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_100k | target | #395 | 13.512 | 12.463 | 19.875 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_get_100k | target | #395 | 11.317 | 13.484 | 11.777 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_element_get_100k | target | #395 | 9.604 | 9.197 | 9.387 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_1 | target | #395 | 42.324 | 131.1 | 34.027 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 19.934 | 19.344 | 29.125 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100k | target | #395 | 13.471 | 24.458 | 12.954 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_get_100k | target | #395 | 14.287 | 34.157 | 17.414 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_off | guard | GUARD | 61.129 | 57.920 | 56.416 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_sv_on | guard | GUARD | 300.3 | 226.2 | 232.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_ctl_keys_1k | control | control of #393 | 14.351 | 15.194 | 15.324 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_async_nar_1 | control | #393 | 270.9 | 203.8 | 279.8 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_async_nar_100 | target | #393 | 15.586 | 14.342 | 17.547 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_100k | target | #393 | 14.698 | 14.135 | 14.194 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_1k | target | #393 | 18.993 | 14.342 | 14.377 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_cb_100k | target | #393 | 33.862 | 32.200 | 32.731 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_nar_cb_1k | target | #393 | 52.862 | 34.613 | 33.419 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_async_wide_100k | target | #393 | 18.703 | 17.504 | 20.970 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_arrow_100 | target | #394 | 195.0 | 166.5 | 194.2 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_arrow_100k | target | #394 | 1454.9 | 1376.6 | 1522.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_columns_100 | target | #394 | 105.8 | 87.293 | 83.961 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_columns_100k | target | #394 | 1322.5 | 1268.7 | 1249.4 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_lf_to_dataframe_100k | target | #394 | 1319.9 | 1436.7 | 1083.9 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100 | target | #394 | 191.2 | 201.5 | 202.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100k | target | #394 | 1544.3 | 1738.3 | 1578.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 1099.9 | 1193.9 | 1172.9 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100 | target | #394 | 99.706 | 103.4 | 89.456 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100k | target | #394 | 1255.7 | 1376.1 | 1419.1 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_columns_100k_bs10k | target | #394 | 912.3 | 1045.4 | 1017.7 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_li_to_dataframe_100k | target | #394 | 1306.5 | 1369.5 | 1202.4 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_map_to_arrow_100 | control | #394 | 165.6 | 190.0 | 187.0 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_col_map_to_arrow_100k | control | #394 | 1045.9 | 1078.3 | 1096.6 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_col_map_to_columns_100 | control | #394 | 90.118 | 102.5 | 96.274 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_col_map_to_columns_100k | control | #394 | 3717.7 | 3819.0 | 3874.7 | - | - | - | WEAK | 0 clean pairs (< 10) |
| n_col_rid_to_arrow_100 | target | #394 | 198.3 | 196.6 | 183.8 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_arrow_100k | target | #394 | 1373.7 | 1323.1 | 1232.4 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_columns_100 | target | #394 | 85.462 | 100.8 | 100.5 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_columns_100k | target | #394 | 1285.4 | 1124.2 | 1183.9 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_col_rid_to_dataframe_100k | target | #394 | 1044.2 | 1208.4 | 1228.5 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_count_1 | control | #389 | 1.858 | 2.299 | 1.849 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_count_100 | control | #389 | 24.646 | 26.685 | 25.013 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_count_100k | target | #389 | 5334.3 | 5721.2 | 5618.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_create_vertices | guard | GUARD | 9.753 | 9.257 | 10.243 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_float_arrays | guard | GUARD | 1.458 | 1.485 | 1.499 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_hybrid_op | guard | GUARD | 713.1 | 806.1 | 716.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_e2_new_edges | control | GUARD | 4.348 | 4.279 | 5.170 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_ctl_count | control | control of #390 | 1.286 | 1.266 | 1.221 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_ctl_nested | control | control of #390 | 5.751 | 5.698 | 13.666 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_e_1 | control | #390 does not touch new_edges | 61.247 | 35.519 | 50.999 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_e_100 | control | #390 does not touch new_edges | 2.186 | 2.043 | 2.060 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_gb_v_1 | target | #390 | 183.8 | 163.8 | 176.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100 | target | #390 | 7.278 | 16.731 | 6.907 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_v_100k | target | #390 | 12.462 | 12.823 | 5.191 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100 | target | #390 | 13.917 | 13.831 | 5.913 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_vec_100k | target | #390 | 9.253 | 8.793 | 9.248 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_gb_veclist_100k | target | #390 | 31.208 | 29.495 | 33.612 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_delete | guard | GUARD | 196.3 | 203.6 | 215.9 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_insert | guard | GUARD | 78.597 | 72.200 | 75.104 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_read | guard | GUARD | 26.774 | 27.426 | 27.653 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_crud_update | guard | GUARD | 78.182 | 75.844 | 77.061 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_li_load | guard | GUARD | 4.225 | 4.104 | 4.253 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_new_order | guard | GUARD | 392.4 | 392.1 | 387.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_part_load | guard | GUARD | 7.208 | 17.285 | 16.486 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l1_payment | guard | GUARD | 154.8 | 151.0 | 148.4 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_create_vertices | guard | GUARD | 8.436 | 7.949 | 8.288 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_delete | guard | GUARD | 972.0 | 914.9 | 955.0 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_load_total | guard | GUARD | 11.446 | 11.168 | 11.391 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_new_edges | guard | GUARD | 1.440 | 1.440 | 1.451 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_read_hop1 | guard | GUARD | 44.865 | 46.476 | 45.427 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_read_point | guard | GUARD | 30.653 | 30.475 | 29.962 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_update | guard | GUARD | 84.712 | 88.248 | 84.270 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l2_write | guard | GUARD | 667.3 | 739.9 | 734.0 | - | - | - | WEAK | 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_create_vertices | guard | GUARD | 8.520 | 8.757 | 8.532 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_delete | guard | GUARD | 15.358 | 16.475 | 16.278 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_insert | guard | GUARD | 34.140 | 35.976 | 35.393 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_l3_search | guard | GUARD | 164.7 | 151.3 | 162.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_ctl_cmd | control | control of #397 | 104.0 | 95.019 | 101.4 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_rep_ctl_tx | control | control of #397 and of #384 | 3.570 | 3.383 | 3.279 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_rep_point | target | #397 | 27.037 | 25.976 | 26.804 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_1 | target | #397 | 1.164 | 1.159 | 1.137 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_100 | target | #397 | 0.063 | 0.063 | 0.067 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_sc_100k | target | #397 | 1.642 | 1.526 | 1.624 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_1 | target | #397 | 1.357 | 1.310 | 1.336 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_100 | target | #397 | 0.138 | 0.139 | 0.138 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_rep_vec_100k | target | #397 | 2.380 | 2.567 | 2.503 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_sv_off | guard | GUARD | 75.518 | 72.955 | 74.471 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_sv_on | guard | GUARD | 153.6 | 162.7 | 154.7 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 1816.2 | 1810.5 | 1833.1 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_vidx_d128_k1 | target | #398 | 1329.4 | 1228.6 | 1353.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10 | target | #398 | 1709.6 | 1720.2 | 1791.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k100 | target | #398 | 5437.3 | 5580.3 | 5547.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_f64 | target | #398 | 1987.5 | 1651.7 | 1710.0 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_filt | target | #398 | 1833.8 | 1819.1 | 1841.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k1 | target | #398 | 928.6 | 911.0 | 925.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k10 | target | #398 | 1405.9 | 1360.9 | 1340.3 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k100 | target | #398 | 5239.6 | 5255.7 | 5145.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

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
| j_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| j_col_rid_to_arrow_100k | ok a3fd40900c4093d6 | ok a3fd40900c4093d6 |
| j_col_rid_to_columns_100 | ok 67f88dbeb72c45d0 | ok 67f88dbeb72c45d0 |
| j_col_rid_to_columns_100k | ok 71978c9121ab30d3 | ok 71978c9121ab30d3 |
| j_col_rid_to_dataframe_100k | ok 1a0664a8ce9ba1b9 | ok 1a0664a8ce9ba1b9 |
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
| j_rid_doc_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_doc_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_doc_100k | ok c717a4525ffa8c2b | ok c717a4525ffa8c2b |
| j_rid_docobj_100k | ok c1cdd53410b45e66 | ok c1cdd53410b45e66 |
| j_rid_edge_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_edge_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_edge_100k | ok c717a4525ffa8c2b | ok c717a4525ffa8c2b |
| j_rid_edge_get_100k | ok 4b68b14d7ee90342 | ok 4b68b14d7ee90342 |
| j_rid_element_get_100k | ok 6b10f5a937a63e8c | ok 6b10f5a937a63e8c |
| j_rid_vertex_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_vertex_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_vertex_100k | ok c717a4525ffa8c2b | ok c717a4525ffa8c2b |
| j_rid_vertex_get_100k | ok c1aef9bd23c16f0d | ok c1aef9bd23c16f0d |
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
| n_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| n_col_rid_to_arrow_100k | ok a3fd40900c4093d6 | ok a3fd40900c4093d6 |
| n_col_rid_to_columns_100 | ok 081731e2f3b751d6 | ok 081731e2f3b751d6 |
| n_col_rid_to_columns_100k | ok 8bcf113fe501ef41 | ok 8bcf113fe501ef41 |
| n_col_rid_to_dataframe_100k | ok 052d72ac282d9842 | ok 052d72ac282d9842 |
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
| j_col_lf_to_arrow_100 | 267.3 | 266.9 | - | 186.0 | 185.7 | - | 0.0 | 1365.3 |
| j_col_lf_to_arrow_100k | 272.1 | 267.8 | - | 190.8 | 186.6 | - | 565248.0 | 4096.0 |
| j_col_lf_to_columns_100 | 267.0 | 266.5 | - | 185.8 | 185.4 | - | 8192.0 | 6826.7 |
| j_col_lf_to_columns_100k | 267.5 | 267.7 | - | 186.3 | 186.5 | - | 22528.0 | 2048.0 |
| j_col_lf_to_dataframe_100k | 274.5 | 274.7 | - | 192.0 | 192.2 | - | 0.0 | 0.0 |
| j_col_li_to_arrow_100 | 266.6 | 266.2 | - | 185.4 | 185.1 | - | 2730.7 | 1365.3 |
| j_col_li_to_arrow_100k | 266.8 | 266.3 | - | 185.5 | 185.1 | - | 32768.0 | 34816.0 |
| j_col_li_to_arrow_100k_bs10k | 274.5 | 274.7 | - | 192.0 | 192.2 | - | 0.0 | 0.0 |
| j_col_li_to_columns_100 | 266.5 | 266.0 | - | 185.4 | 185.0 | - | 12288.0 | 6826.7 |
| j_col_li_to_columns_100k | 266.7 | 266.2 | - | 185.5 | 185.1 | - | 2048.0 | 2048.0 |
| j_col_li_to_columns_100k_bs10k | 274.5 | 274.7 | - | 192.0 | 192.2 | - | 0.0 | 0.0 |
| j_col_li_to_dataframe_100k | 274.5 | 274.6 | - | 191.9 | 192.1 | - | 354304.0 | 2048.0 |
| j_col_map_to_arrow_100 | 272.5 | 268.1 | - | 191.1 | 186.7 | - | 6826.7 | 2730.7 |
| j_col_map_to_arrow_100k | 272.6 | 273.5 | - | 191.1 | 192.1 | - | 2048.0 | 106496.0 |
| j_col_map_to_columns_100 | 272.2 | 267.9 | - | 190.9 | 186.7 | - | 9557.3 | 5461.3 |
| j_col_map_to_columns_100k | 272.6 | 272.1 | - | 191.1 | 190.6 | - | 6144.0 | 4096.0 |
| j_col_rid_to_arrow_100 | 266.1 | 265.8 | - | 185.2 | 185.0 | - | 5461.3 | 15018.7 |
| j_col_rid_to_arrow_100k | 266.3 | 266.0 | - | 185.3 | 185.0 | - | 14336.0 | 4096.0 |
| j_col_rid_to_columns_100 | 175.5 | 175.3 | - | 128.0 | 127.8 | - | 139264.0 | 895658.7 |
| j_col_rid_to_columns_100k | 266.3 | 266.0 | - | 185.3 | 185.0 | - | 0.0 | 0.0 |
| j_col_rid_to_dataframe_100k | 272.9 | 273.7 | - | 191.2 | 192.1 | - | 10240.0 | 2048.0 |
| j_ctl_point | 173.5 | 172.9 | - | 126.0 | 125.4 | - | 1515.5 | 1331.2 |
| j_e2_create_vertices | 172.3 | 175.5 | - | 124.7 | 127.9 | - | 13332.5 | 9354.2 |
| j_e2_float_arrays | 161.5 | 167.9 | - | 114.1 | 120.4 | - | 0.0 | 0.0 |
| j_e2_hybrid_op | 249.9 | 277.1 | - | 163.8 | 227.8 | - | -1935564.8 | 43827.2 |
| j_e2_new_edges | 179.8 | 190.3 | - | 131.9 | 142.4 | - | 1387.0 | 1405.8 |
| j_gb_ctl_count | 224.8 | 228.2 | - | 177.0 | 180.5 | - | 2.7 | 8.2 |
| j_gb_ctl_nested | 222.2 | 227.2 | - | 174.3 | 179.5 | - | 49.2 | 221.2 |
| j_gb_e_1 | 225.0 | 189.0 | - | 177.1 | 141.2 | - | 0.0 | 0.0 |
| j_gb_e_100 | 232.5 | 209.4 | - | 184.7 | 161.6 | - | 641.7 | 13.7 |
| j_gb_v_1 | 161.7 | 168.1 | - | 114.3 | 120.8 | - | 8192.0 | 229376.0 |
| j_gb_v_100 | 176.1 | 181.8 | - | 128.3 | 134.0 | - | 26828.8 | 24944.6 |
| j_gb_v_100k | 186.0 | 188.0 | - | 138.2 | 140.2 | - | 3743.7 | 3268.6 |
| j_gb_vec_100 | 199.4 | 201.2 | - | 151.5 | 153.5 | - | 3659.1 | 3618.1 |
| j_gb_vec_100k | 219.7 | 220.8 | - | 171.8 | 173.1 | - | 2940.9 | 2850.8 |
| j_im_ctl_decimal_10k | 200.5 | 200.7 | - | 153.0 | 153.3 | - | 1048.6 | 0.0 |
| j_im_narrow_1 | 158.1 | 164.0 | - | 110.9 | 116.9 | - | 9830.4 | 15564.8 |
| j_im_narrow_100 | 163.7 | 166.6 | - | 116.2 | 119.2 | - | 6062.1 | 2129.9 |
| j_im_narrow_100k | 166.5 | 169.0 | - | 119.0 | 121.6 | - | 122.9 | 141.3 |
| j_im_narrow_10k | 165.7 | 168.0 | - | 118.2 | 120.6 | - | 245.8 | 143.4 |
| j_im_narrow_par_100k | 210.6 | 199.5 | - | 163.2 | 152.1 | - | 210.9 | 217.1 |
| j_im_wide_100 | 167.3 | 169.8 | - | 119.8 | 122.4 | - | 710.0 | 587.1 |
| j_im_wide_100k | 176.5 | 201.3 | - | 129.1 | 153.9 | - | 2889.7 | 8476.7 |
| j_im_wide_10k | 170.6 | 182.9 | - | 123.1 | 135.6 | - | 346.1 | 6012.9 |
| j_im_widenull_10k | 208.7 | 226.9 | - | 161.3 | 151.5 | - | 6742.0 | -14237.7 |
| j_l1_crud_delete | 195.1 | 198.1 | - | 147.4 | 150.4 | - | 6485.3 | 6280.5 |
| j_l1_crud_insert | 194.1 | 197.4 | - | 146.5 | 149.7 | - | 4369.1 | 3003.7 |
| j_l1_crud_read | 194.2 | 197.5 | - | 146.6 | 149.8 | - | 1297.1 | 1501.9 |
| j_l1_crud_update | 194.7 | 197.7 | - | 147.0 | 150.0 | - | 7782.4 | 2935.5 |
| j_l1_li_load | 176.0 | 181.1 | - | 128.4 | 133.5 | - | 397.3 | 352.3 |
| j_l1_new_order | 186.2 | 191.3 | - | 138.6 | 143.6 | - | 154077.9 | 151415.5 |
| j_l1_part_load | 170.0 | 176.3 | - | 122.8 | 129.0 | - | 4804.6 | 6699.0 |
| j_l1_payment | 195.9 | 196.7 | - | 145.2 | 149.0 | - | 14131.2 | 53111.5 |
| j_l2_create_vertices | 205.9 | 199.8 | - | 158.5 | 152.5 | - | 6519.5 | 7011.0 |
| j_l2_delete | 340.6 | 321.0 | - | 292.9 | 250.1 | - | 38707.2 | -618188.8 |
| j_l2_load_total | 263.5 | 259.1 | - | 215.8 | 211.5 | - | 9623.9 | 9296.2 |
| j_l2_new_edges | 223.2 | 216.7 | - | 175.6 | 169.1 | - | 1961.5 | 1704.4 |
| j_l2_read_hop1 | 341.5 | 300.5 | - | 293.8 | 252.9 | - | 6144.0 | 4096.0 |
| j_l2_read_point | 341.1 | 300.2 | - | 293.4 | 252.6 | - | 2321.1 | 6007.5 |
| j_l2_update | 339.1 | 321.3 | - | 291.4 | 273.6 | - | 5632.0 | 19046.4 |
| j_l2_write | 337.2 | 309.8 | - | 289.6 | 262.2 | - | 774041.6 | 109977.6 |
| j_l3_create_vertices | 170.6 | 174.9 | - | 123.0 | 118.9 | - | 12579.8 | -9917.4 |
| j_l3_delete | - | - | - | - | - | - | - | - |
| j_l3_insert | 206.6 | 209.8 | - | 157.2 | 160.6 | - | 27320.3 | 3113.0 |
| j_l3_search | 194.2 | 202.0 | - | 144.9 | 152.8 | - | 63283.2 | 64102.4 |
| j_ne_ctl_gb_10k | 180.2 | 183.3 | - | 132.6 | 135.7 | - | 81.9 | 54.6 |
| j_ne_np_1 | 174.3 | 177.5 | - | 126.9 | 130.1 | - | 5734.4 | 4915.2 |
| j_ne_np_100 | 176.3 | 180.5 | - | 128.8 | 133.0 | - | 1802.2 | 1208.3 |
| j_ne_np_10k | 177.0 | 180.9 | - | 129.6 | 133.4 | - | 1406.3 | 614.4 |
| j_ne_p3_1 | 178.2 | 181.8 | - | 130.6 | 134.2 | - | 4096.0 | 2457.6 |
| j_ne_p3_100 | 178.5 | 182.2 | - | 130.9 | 134.6 | - | 655.4 | 757.8 |
| j_ne_p3_10k | 178.7 | 182.4 | - | 131.1 | 134.8 | - | 286.7 | 163.8 |
| j_rid_ctl_get_100k | 214.9 | 209.0 | - | 167.3 | 161.4 | - | 1167.4 | 1136.6 |
| j_rid_doc_1 | 204.9 | 202.9 | - | 157.3 | 155.4 | - | 7372.8 | 7372.8 |
| j_rid_doc_100 | 206.1 | 203.1 | - | 158.6 | 155.6 | - | 1119.6 | 13.7 |
| j_rid_doc_100k | 208.1 | 203.2 | - | 160.5 | 155.6 | - | 1126.4 | 10.2 |
| j_rid_docobj_100k | 213.5 | 207.7 | - | 166.0 | 160.1 | - | 95.6 | 95.6 |
| j_rid_edge_1 | 201.3 | 201.1 | - | 153.8 | 153.6 | - | 7782.4 | 409.6 |
| j_rid_edge_100 | 202.7 | 201.3 | - | 155.2 | 153.8 | - | 1174.2 | 0.0 |
| j_rid_edge_100k | 204.7 | 202.8 | - | 157.2 | 155.2 | - | 1163.9 | 1187.8 |
| j_rid_edge_get_100k | 211.5 | 205.8 | - | 164.0 | 158.2 | - | 1239.0 | 1191.3 |
| j_rid_element_get_100k | 212.7 | 206.9 | - | 165.2 | 159.4 | - | 959.1 | 918.2 |
| j_rid_vertex_1 | 196.9 | 197.2 | - | 149.4 | 149.7 | - | 10649.6 | 9830.4 |
| j_rid_vertex_100 | 198.9 | 199.3 | - | 151.4 | 151.8 | - | 1488.2 | 1433.6 |
| j_rid_vertex_100k | 201.1 | 201.1 | - | 153.6 | 153.5 | - | 1187.8 | 863.6 |
| j_rid_vertex_get_100k | 210.1 | 204.0 | - | 162.5 | 156.5 | - | 1757.9 | 744.1 |
| j_sv_off | 159.0 | 165.5 | - | 111.8 | 118.3 | - | 2969.6 | 542.7 |
| j_sv_on | 166.0 | 169.1 | - | 118.6 | 121.7 | - | 6164.5 | 6410.2 |
| n_async_ctl_keys_1k | 125.3 | 125.2 | - | 59.8 | 59.7 | - | 3099.3 | 3099.3 |
| n_async_nar_1 | 107.0 | 106.9 | - | 42.7 | 42.7 | - | 101580.8 | 102400.0 |
| n_async_nar_100 | 112.6 | 112.5 | - | 47.1 | 47.1 | - | 3502.1 | 3461.1 |
| n_async_nar_100k | 115.5 | 115.4 | - | 50.0 | 50.0 | - | 2614.6 | 2607.8 |
| n_async_nar_1k | 113.7 | 113.6 | - | 48.2 | 48.2 | - | 2894.5 | 2880.9 |
| n_async_nar_cb_100k | 120.2 | 120.1 | - | 54.7 | 54.6 | - | 4765.0 | 4655.8 |
| n_async_nar_cb_1k | 117.2 | 117.1 | - | 51.6 | 51.6 | - | 4273.5 | 4259.8 |
| n_async_wide_100k | 124.0 | 123.9 | - | 58.5 | 58.4 | - | 5946.0 | 5959.7 |
| n_col_lf_to_arrow_100 | 215.1 | 215.0 | - | 112.3 | 112.4 | - | 177493.3 | 177493.3 |
| n_col_lf_to_arrow_100k | 221.9 | 221.8 | - | 119.1 | 119.2 | - | 1189888.0 | 1187840.0 |
| n_col_lf_to_columns_100 | 214.3 | 214.3 | - | 111.6 | 111.7 | - | 187050.7 | 185685.3 |
| n_col_lf_to_columns_100k | 218.5 | 218.4 | - | 115.7 | 115.8 | - | 1187840.0 | 1187840.0 |
| n_col_lf_to_dataframe_100k | 230.5 | 230.0 | - | 125.5 | 125.5 | - | 0.0 | 0.0 |
| n_col_li_to_arrow_100 | 206.1 | 206.1 | - | 103.4 | 103.5 | - | 189781.3 | 189781.3 |
| n_col_li_to_arrow_100k | 213.6 | 213.6 | - | 110.9 | 110.9 | - | 1302528.0 | 1302528.0 |
| n_col_li_to_arrow_100k_bs10k | 230.5 | 230.0 | - | 125.5 | 125.5 | - | 0.0 | 0.0 |
| n_col_li_to_columns_100 | 205.2 | 205.2 | - | 102.7 | 102.7 | - | 199338.7 | 197973.3 |
| n_col_li_to_columns_100k | 209.9 | 209.8 | - | 107.2 | 107.2 | - | 1302528.0 | 1304576.0 |
| n_col_li_to_columns_100k_bs10k | 230.5 | 230.0 | - | 125.5 | 125.5 | - | 2048.0 | 2048.0 |
| n_col_li_to_dataframe_100k | 230.5 | 230.0 | - | 125.5 | 125.5 | - | 4096.0 | 4096.0 |
| n_col_map_to_arrow_100 | 223.5 | 223.5 | - | 120.6 | 120.6 | - | 185685.3 | 187050.7 |
| n_col_map_to_arrow_100k | 229.4 | 229.0 | - | 125.5 | 125.5 | - | 0.0 | 0.0 |
| n_col_map_to_columns_100 | 222.6 | 222.6 | - | 119.9 | 119.9 | - | 196608.0 | 196608.0 |
| n_col_map_to_columns_100k | 230.0 | 229.6 | - | 125.5 | 125.5 | - | 1914880.0 | 1912832.0 |
| n_col_rid_to_arrow_100 | 197.7 | 197.6 | - | 95.4 | 95.4 | - | 170666.7 | 170666.7 |
| n_col_rid_to_arrow_100k | 204.5 | 204.4 | - | 101.9 | 102.0 | - | 1146880.0 | 1146880.0 |
| n_col_rid_to_columns_100 | 118.8 | 118.8 | - | 49.9 | 49.9 | - | 297642.7 | 297642.7 |
| n_col_rid_to_columns_100k | 201.2 | 201.2 | - | 98.6 | 98.7 | - | 1146880.0 | 1146880.0 |
| n_col_rid_to_dataframe_100k | 229.7 | 229.2 | - | 125.5 | 125.5 | - | 0.0 | 0.0 |
| n_count_1 | 119.3 | 119.3 | - | 50.9 | 50.9 | - | 14540.8 | 14336.0 |
| n_count_100 | 121.6 | 121.6 | - | 53.1 | 53.1 | - | 175308.8 | 175308.8 |
| n_count_100k | 131.7 | 131.6 | - | 63.1 | 63.1 | - | 3383296.0 | 3383296.0 |
| n_e2_create_vertices | 116.4 | 116.2 | - | 48.2 | 48.2 | - | 4454.4 | 4449.3 |
| n_e2_float_arrays | 109.6 | 109.5 | - | 43.4 | 43.4 | - | 0.0 | 0.0 |
| n_e2_hybrid_op | 176.1 | 176.0 | - | 94.8 | 94.8 | - | 320921.6 | 320921.6 |
| n_e2_new_edges | 138.7 | 138.6 | - | 67.9 | 67.9 | - | 5646.9 | 5646.9 |
| n_gb_ctl_count | 146.8 | 147.0 | - | 76.5 | 76.5 | - | 0.0 | 0.0 |
| n_gb_ctl_nested | 160.7 | 160.8 | - | 69.1 | 69.1 | - | -6776.1 | -6777.5 |
| n_gb_e_1 | 154.4 | 154.5 | - | 83.7 | 83.7 | - | 0.0 | 0.0 |
| n_gb_e_100 | 140.9 | 141.0 | - | 69.5 | 69.5 | - | 0.0 | 0.0 |
| n_gb_v_1 | 116.9 | 116.8 | - | 51.5 | 51.5 | - | 101580.8 | 102400.0 |
| n_gb_v_100 | 132.0 | 131.9 | - | 63.7 | 63.7 | - | 2594.1 | 2607.8 |
| n_gb_v_100k | 142.7 | 142.7 | - | 74.5 | 74.5 | - | 1736.7 | 1744.9 |
| n_gb_vec_100 | 135.2 | 135.1 | - | 66.1 | 66.1 | - | 0.0 | 0.0 |
| n_gb_vec_100k | 143.5 | 143.4 | - | 73.3 | 73.4 | - | 135.2 | 135.2 |
| n_gb_veclist_100k | 152.2 | 152.1 | - | 81.4 | 81.4 | - | 1007.6 | 1007.6 |
| n_l1_crud_delete | 158.8 | 158.7 | - | 86.9 | 86.9 | - | 74069.3 | 73932.8 |
| n_l1_crud_insert | 154.3 | 154.2 | - | 82.7 | 82.7 | - | 0.0 | 0.0 |
| n_l1_crud_read | 154.3 | 154.2 | - | 82.7 | 82.7 | - | 0.0 | 0.0 |
| n_l1_crud_update | 154.3 | 154.2 | - | 82.7 | 82.7 | - | 0.0 | 0.0 |
| n_l1_li_load | 127.7 | 127.6 | - | 58.9 | 58.9 | - | 2000.9 | 2000.9 |
| n_l1_new_order | 154.6 | 154.5 | - | 82.7 | 82.7 | - | 220569.6 | 220501.3 |
| n_l1_part_load | 119.0 | 118.9 | - | 51.5 | 51.5 | - | 3311.6 | 3311.6 |
| n_l1_payment | 154.1 | 154.0 | - | 82.7 | 82.7 | - | 68.3 | 68.3 |
| n_l2_create_vertices | 129.2 | 129.2 | - | 59.7 | 59.7 | - | 1344.9 | 1344.9 |
| n_l2_delete | 168.9 | 169.4 | - | 62.5 | 63.5 | - | -79667.2 | -53964.8 |
| n_l2_load_total | 164.8 | 164.9 | - | 79.8 | 79.8 | - | -2085.5 | -2083.8 |
| n_l2_new_edges | 137.9 | 137.9 | - | 66.8 | 66.8 | - | 0.0 | 0.0 |
| n_l2_read_hop1 | 141.8 | 142.8 | - | 62.5 | 63.5 | - | 0.0 | 0.0 |
| n_l2_read_point | 141.5 | 142.5 | - | 62.5 | 63.5 | - | 0.0 | 0.0 |
| n_l2_update | 144.0 | 144.3 | - | 65.5 | 65.5 | - | 102.4 | 102.4 |
| n_l2_write | 173.4 | 173.7 | - | 65.5 | 65.5 | - | -564531.2 | -564531.2 |
| n_l3_create_vertices | 114.4 | 114.5 | - | 46.4 | 46.4 | - | 3799.0 | 3804.2 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 166.2 | 166.3 | - | 85.1 | 85.1 | - | 5324.8 | 5324.8 |
| n_l3_search | 164.3 | 164.4 | - | 84.1 | 84.1 | - | 0.0 | 0.0 |
| n_rep_ctl_cmd | 153.0 | 153.1 | - | 81.3 | 81.3 | - | 56422.4 | 56770.6 |
| n_rep_ctl_tx | 152.2 | 152.2 | - | 81.3 | 81.4 | - | 0.0 | 0.0 |
| n_rep_point | 124.7 | 124.7 | - | 56.3 | 56.3 | - | 13885.4 | 13885.4 |
| n_rep_sc_1 | 126.0 | 125.9 | - | 57.3 | 57.3 | - | 14131.2 | 14131.2 |
| n_rep_sc_100 | 127.3 | 127.3 | - | 58.5 | 58.5 | - | 1663.0 | 1663.0 |
| n_rep_sc_100k | 130.2 | 130.1 | - | 61.3 | 61.3 | - | 1638.4 | 1638.4 |
| n_rep_vec_1 | 130.5 | 130.5 | - | 61.7 | 61.6 | - | 14950.4 | 14950.4 |
| n_rep_vec_100 | 132.0 | 132.0 | - | 63.1 | 63.1 | - | 2121.7 | 2121.7 |
| n_rep_vec_100k | 136.3 | 136.2 | - | 67.4 | 67.4 | - | 2553.2 | 2553.2 |
| n_sv_off | 124.9 | 124.9 | - | 59.7 | 59.7 | - | 24975.4 | 24975.4 |
| n_sv_on | 149.4 | 149.4 | - | 82.2 | 82.2 | - | 76656.6 | 76656.6 |
| n_vidx_ctl_find_nearest_d128_k10 | 141.7 | 142.4 | - | 61.8 | 62.0 | - | 31334.4 | 38092.8 |
| n_vidx_d128_k1 | 140.5 | 141.3 | - | 61.2 | 61.2 | - | 13926.4 | -20684.8 |
| n_vidx_d128_k10 | 140.6 | 141.1 | - | 61.3 | 60.5 | - | 16588.8 | -37478.4 |
| n_vidx_d128_k100 | 141.3 | 142.0 | - | 62.0 | 57.8 | - | 62259.2 | -141107.2 |
| n_vidx_d128_k10_f64 | 141.5 | 140.4 | - | 60.6 | 60.6 | - | -74547.2 | 147456.0 |
| n_vidx_d128_k10_filt | 140.0 | 140.6 | - | 60.7 | 60.8 | - | 4096.0 | 3686.4 |
| n_vidx_d768_k1 | 148.7 | 148.0 | - | 68.5 | 67.6 | - | 54476.8 | 3072.0 |
| n_vidx_d768_k10 | 148.6 | 147.8 | - | 68.1 | 67.1 | - | -23552.0 | -23552.0 |
| n_vidx_d768_k100 | 147.9 | 147.2 | - | 67.6 | 66.6 | - | -1843.2 | -1843.2 |

## Summary

IMPROVED 0, FASTER 0, SAME 0, UNRESOLVED 0, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, WEAK 174, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_arrow_100k, j_col_lf_to_columns_100, j_col_lf_to_columns_100k, j_col_lf_to_dataframe_100k, j_col_li_to_arrow_100, j_col_li_to_arrow_100k, j_col_li_to_arrow_100k_bs10k, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_li_to_columns_100k_bs10k, j_col_li_to_dataframe_100k, j_col_rid_to_arrow_100, j_col_rid_to_arrow_100k, j_col_rid_to_columns_100, j_col_rid_to_columns_100k, j_col_rid_to_dataframe_100k, j_e2_create_vertices, j_e2_float_arrays, j_e2_hybrid_op, j_gb_e_1, j_gb_e_100, j_gb_v_1, j_gb_v_100, j_gb_v_100k, j_gb_vec_100, j_gb_vec_100k, j_im_narrow_1, j_im_narrow_100, j_im_narrow_100k, j_im_narrow_10k, j_im_narrow_par_100k, j_im_wide_100, j_im_wide_100k, j_im_wide_10k, j_im_widenull_10k, j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_part_load, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_l3_create_vertices, j_l3_delete, j_l3_insert, j_l3_search, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_docobj_100k, j_rid_edge_1, j_rid_edge_100, j_rid_edge_100k, j_rid_edge_get_100k, j_rid_element_get_100k, j_rid_vertex_1, j_rid_vertex_100, j_rid_vertex_100k, j_rid_vertex_get_100k, j_sv_off, j_sv_on, n_async_nar_100, n_async_nar_100k, n_async_nar_1k, n_async_nar_cb_100k, n_async_nar_cb_1k, n_async_wide_100k, n_col_lf_to_arrow_100, n_col_lf_to_arrow_100k, n_col_lf_to_columns_100, n_col_lf_to_columns_100k, n_col_lf_to_dataframe_100k, n_col_li_to_arrow_100, n_col_li_to_arrow_100k, n_col_li_to_arrow_100k_bs10k, n_col_li_to_columns_100, n_col_li_to_columns_100k, n_col_li_to_columns_100k_bs10k, n_col_li_to_dataframe_100k, n_col_rid_to_arrow_100, n_col_rid_to_arrow_100k, n_col_rid_to_columns_100, n_col_rid_to_columns_100k, n_col_rid_to_dataframe_100k, n_count_100k, n_e2_create_vertices, n_e2_float_arrays, n_e2_hybrid_op, n_gb_v_1, n_gb_v_100, n_gb_v_100k, n_gb_vec_100, n_gb_vec_100k, n_gb_veclist_100k, n_l1_crud_delete, n_l1_crud_insert, n_l1_crud_read, n_l1_crud_update, n_l1_li_load, n_l1_new_order, n_l1_part_load, n_l1_payment, n_l2_create_vertices, n_l2_delete, n_l2_load_total, n_l2_new_edges, n_l2_read_hop1, n_l2_read_point, n_l2_update, n_l2_write, n_l3_create_vertices, n_l3_delete, n_l3_insert, n_l3_search, n_rep_point, n_rep_sc_1, n_rep_sc_100, n_rep_sc_100k, n_rep_vec_1, n_rep_vec_100, n_rep_vec_100k, n_sv_off, n_sv_on, n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10, n_vidx_d768_k100) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (147 item(s); first: j_col_lf_to_arrow_100: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_arrow_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_dataframe_100k: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 147
