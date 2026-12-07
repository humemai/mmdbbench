# PR #391: laptop (E cores 6,7, turbo on) against mini (P threads 4,6, turbo off), B/A of the median per-round ratios [95% CI]
| figure | role | laptop | mini | agreement |
|---|---|---|---|---|
| j_e2_create_vertices | guard | 0.891 [0.852, 0.913] WEAK | 0.919 [0.872, 0.931] FASTER | different |
| j_e2_float_arrays | guard | 0.992 [0.974, 1.004] SAME | 0.996 [0.994, 1.003] SAME | same verdict |
| j_e2_hybrid_op | guard | 0.956 [0.929, 1.089] WEAK | 1.063 [1.026, 1.087] INVALID | different |
| j_e2_new_edges | control | 1.049 [0.930, 1.200] WEAK | 0.991 [0.923, 1.094] WEAK | same verdict |
| j_gb_ctl_count | control | 1.056 [0.941, 1.092] WEAK | 1.026 [0.990, 1.038] UNRESOLVED | different |
| j_gb_ctl_nested | control | 1.396 [1.184, 1.548] WEAK | 1.336 [1.248, 1.542] WEAK | same verdict |
| j_gb_e_1 | target | 1.828 [1.506, 1.939] WEAK | 1.828 [1.729, 1.866] WEAK | same verdict |
| j_gb_e_100 | target | 0.531 [0.426, 0.719] WEAK | 0.524 [0.507, 0.602] WEAK | same verdict |
| j_gb_v_1 | target | 1.093 [1.003, 1.169] WEAK | 1.111 [1.091, 1.138] REGRESSION | different |
| j_gb_v_100 | target | 0.886 [0.825, 0.916] WEAK | 0.847 [0.814, 0.893] IMPROVED | different |
| j_gb_v_100k | target | 0.691 [0.647, 0.734] WEAK | 0.655 [0.585, 0.691] WEAK | same verdict |
| j_gb_vec_100 | target | 0.922 [0.835, 1.003] WEAK | 0.897 [0.848, 0.942] WEAK | same verdict |
| j_gb_vec_100k | target | 0.874 [0.768, 0.929] WEAK | 0.802 [0.758, 0.849] WEAK | same verdict |
| j_l2_create_vertices | guard | 1.011 [0.991, 1.123] WEAK | 0.996 [0.903, 1.053] WEAK | same verdict |
| j_l2_delete | guard | 0.954 [0.892, 1.154] WEAK | 0.985 [0.925, 1.011] UNRESOLVED | different |
| j_l2_load_total | guard | 0.899 [0.780, 0.914] WEAK | 0.890 [0.841, 0.965] WEAK | same verdict |
| j_l2_new_edges | guard | 0.597 [0.561, 0.665] WEAK | 0.548 [0.513, 0.617] WEAK | same verdict |
| j_l2_read_hop1 | guard | 1.056 [0.867, 1.607] WEAK | 0.973 [0.857, 1.055] WEAK | same verdict |
| j_l2_read_point | guard | 1.039 [0.745, 1.381] WEAK | 1.051 [0.945, 1.146] WEAK | same verdict |
| j_l2_update | guard | 0.890 [0.777, 1.161] WEAK | 1.013 [0.951, 1.151] WEAK | same verdict |
| j_l2_write | guard | 0.976 [0.968, 1.016] WEAK | 1.029 [0.986, 1.068] INVALID | different |
| j_l3_create_vertices | guard | 0.935 [0.900, 0.975] UNRESOLVED | 0.920 [0.897, 0.942] FASTER | different |
| j_l3_delete | guard | 1.179 [1.047, 1.238] WEAK | 0.986 [0.879, 1.067] INVALID | different |
| j_l3_insert | guard | 0.999 [0.962, 1.045] WEAK | 0.993 [0.936, 1.055] WEAK | same verdict |
| j_l3_search | guard | 0.981 [0.879, 1.012] WEAK | 1.016 [0.966, 1.065] WEAK | same verdict |

same verdict 16, same direction 0, different 9, one host only 0
