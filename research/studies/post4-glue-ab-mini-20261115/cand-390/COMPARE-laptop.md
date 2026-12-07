# PR #390: laptop (E cores 6,7, turbo on) against mini (P threads 4,6, turbo off), B/A of the median per-round ratios [95% CI]
| figure | role | laptop | mini | agreement |
|---|---|---|---|---|
| n_e2_create_vertices | guard | 0.940 [0.934, 0.952] FASTER | 0.944 [0.942, 0.945] FASTER | same verdict |
| n_e2_float_arrays | guard | 1.004 [0.963, 1.028] UNRESOLVED | 0.997 [0.987, 1.005] SAME | different |
| n_e2_hybrid_op | guard | 0.999 [0.995, 1.002] SAME | 1.002 [0.997, 1.010] SAME | same verdict |
| n_e2_new_edges | control | 1.000 [0.989, 1.010] SAME | 0.993 [0.989, 0.994] SAME | same verdict |
| n_gb_ctl_count | control | 1.110 [1.095, 1.129] SLOWER | 1.026 [1.021, 1.039] UNRESOLVED | different |
| n_gb_ctl_nested | control | 2.290 [2.204, 2.426] SLOWER | 2.304 [2.267, 2.325] SLOWER | same verdict |
| n_gb_e_1 | control | 1.047 [1.001, 1.103] UNRESOLVED | 0.987 [0.979, 1.003] SAME | different |
| n_gb_e_100 | control | 1.017 [0.973, 1.050] UNRESOLVED | 1.000 [0.999, 1.006] SAME | different |
| n_gb_v_1 | target | 1.626 [1.601, 1.647] REGRESSION | 1.532 [1.520, 1.559] REGRESSION | same verdict |
| n_gb_v_100 | target | 0.910 [0.857, 0.941] IMPROVED | 0.891 [0.886, 0.894] IMPROVED | same verdict |
| n_gb_v_100k | target | 0.768 [0.767, 0.772] IMPROVED | 0.736 [0.732, 0.737] IMPROVED | same verdict |
| n_gb_vec_100 | target | 0.874 [0.866, 0.953] IMPROVED | 0.843 [0.841, 0.850] IMPROVED | same verdict |
| n_gb_vec_100k | target | 1.001 [0.989, 1.011] SAME | 0.956 [0.952, 0.961] IMPROVED | different |
| n_gb_veclist_100k | target | 0.135 [0.134, 0.136] IMPROVED | 0.118 [0.117, 0.118] IMPROVED | same verdict |
| n_l1_crud_delete | guard | 1.004 [1.001, 1.008] SAME | 0.999 [0.972, 1.009] SAME | same verdict |
| n_l1_crud_insert | guard | 1.006 [1.003, 1.012] SAME | 0.860 [0.842, 0.876] FASTER | different |
| n_l1_crud_read | guard | 1.034 [1.027, 1.040] UNRESOLVED | 1.013 [1.008, 1.020] SAME | different |
| n_l1_crud_update | guard | 1.005 [0.998, 1.010] SAME | 0.970 [0.963, 0.972] UNRESOLVED | different |
| n_l1_li_load | guard | 1.008 [1.004, 1.013] SAME | 0.975 [0.956, 0.995] UNRESOLVED | different |
| n_l1_new_order | guard | 1.005 [1.000, 1.009] SAME | 1.006 [0.998, 1.011] SAME | same verdict |
| n_l1_part_load | guard | 0.998 [0.993, 1.019] SAME | 0.996 [0.995, 0.997] SAME | same verdict |
| n_l1_payment | guard | 1.012 [1.008, 1.018] SAME | 1.012 [0.997, 1.014] SAME | same verdict |
| n_l2_create_vertices | guard | 0.843 [0.840, 0.849] FASTER | 0.838 [0.835, 0.841] FASTER | same verdict |
| n_l2_delete | guard | 0.998 [0.995, 1.001] SAME | 1.000 [0.997, 1.001] SAME | same verdict |
| n_l2_load_total | guard | 0.966 [0.960, 0.967] FASTER | 0.965 [0.962, 0.967] FASTER | same verdict |
| n_l2_new_edges | guard | 1.015 [1.011, 1.026] SAME | 1.025 [1.016, 1.031] UNRESOLVED | different |
| n_l2_read_hop1 | guard | 0.812 [0.800, 0.819] FASTER | 0.798 [0.779, 0.803] FASTER | same verdict |
| n_l2_read_point | guard | 1.264 [1.242, 1.318] REGRESSION | 1.268 [1.250, 1.296] REGRESSION | same verdict |
| n_l2_update | guard | 1.013 [0.999, 1.025] SAME | 1.005 [0.992, 1.008] SAME | same verdict |
| n_l2_write | guard | 0.993 [0.988, 0.997] SAME | 0.996 [0.994, 0.997] SAME | same verdict |
| n_l3_create_vertices | guard | 0.997 [0.992, 1.009] SAME | 0.989 [0.983, 0.993] SAME | same verdict |
| n_l3_delete | guard | 1.002 [0.998, 1.010] SAME | 0.923 [0.917, 0.924] FASTER | different |
| n_l3_insert | guard | 0.920 [0.912, 0.963] FASTER | 0.957 [0.939, 0.981] UNRESOLVED | different |
| n_l3_search | guard | 1.004 [0.999, 1.012] SAME | 1.003 [0.981, 1.015] SAME | same verdict |

same verdict 22, same direction 0, different 12, one host only 0
