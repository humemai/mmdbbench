| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| l3d_sift | harness_load_us | gating | 12 | 0.650 [0.627, 0.674] | 0.998 [0.985, 1.057] (n 12) |
| l3d_sift | ndarray_load_us | control | 12 | 0.986 [0.835, 1.099] | 0.930 [0.894, 1.014] (n 12) |
| l3d_sift | harness_rows_us | info | 12 | 1.017 [1.000, 1.043] | 0.985 [0.977, 1.042] (n 12) |
| l3d_sift | harness_total_us | info | 12 | 0.723 [0.686, 0.739] | 1.020 [0.985, 1.053] (n 12) |
| l3d_sift | ndarray_rows_us | info | 12 | 0.980 [0.925, 1.018] | 1.005 [0.945, 1.042] (n 12) |
| l3d_sift | ndarray_total_us | info | 12 | 0.983 [0.838, 1.097] | 0.926 [0.890, 1.020] (n 12) |
| l3d_deep | harness_load_us | gating | 12 | 0.608 [0.572, 0.659] | 1.008 [0.907, 1.034] (n 12) |
| l3d_deep | ndarray_load_us | control | 12 | 0.950 [0.887, 1.016] | 0.956 [0.826, 1.004] (n 12) |
| l3d_deep | harness_rows_us | info | 12 | 0.978 [0.969, 1.020] | 0.970 [0.949, 1.006] (n 12) |
| l3d_deep | harness_total_us | info | 12 | 0.695 [0.659, 0.751] | 1.008 [0.913, 1.032] (n 12) |
| l3d_deep | ndarray_rows_us | info | 12 | 0.980 [0.957, 0.999] | 1.029 [0.966, 1.071] (n 12) |
| l3d_deep | ndarray_total_us | info | 12 | 0.955 [0.893, 1.010] | 0.963 [0.834, 1.009] (n 12) |
| e2_64 | harness_load_us | gating | 12 | 0.694 [0.645, 0.737] | 1.006 [0.969, 1.047] (n 12) |
| e2_64 | ndarray_load_us | control | 12 | 0.890 [0.803, 0.929] | 0.964 [0.804, 1.120] (n 12) |
| e2_64 | harness_rows_us | info | 12 | 0.986 [0.954, 1.022] | 1.002 [0.973, 1.032] (n 12) |
| e2_64 | harness_total_us | info | 12 | 0.733 [0.701, 0.774] | 0.980 [0.904, 1.001] (n 12) |
| e2_64 | ndarray_rows_us | info | 12 | 0.929 [0.897, 0.977] | 0.975 [0.915, 1.019] (n 12) |
| e2_64 | ndarray_total_us | info | 12 | 0.899 [0.807, 0.936] | 0.946 [0.815, 1.088] (n 12) |

gating wins (upper < 1.00): {'l3d_sift': True, 'l3d_deep': True, 'e2_64': True}; gating worse (lower > 1.00): {'l3d_sift': False, 'l3d_deep': False, 'e2_64': False}; control median within [0.97, 1.03]: {'l3d_sift': True, 'l3d_deep': False, 'e2_64': False}
VERDICT: GRAY: l3d_deep control median outside [0.97, 1.03]; e2_64 control median outside [0.97, 1.03] (no speed claim, report the intervals)
ok
