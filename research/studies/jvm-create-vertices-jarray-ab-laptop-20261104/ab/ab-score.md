| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| l3d_sift | harness_load_us | gating | 12 | 0.661 [0.628, 0.669] | 0.982 [0.953, 1.040] (n 12) |
| l3d_sift | ndarray_load_us | control | 12 | 0.985 [0.919, 1.094] | 0.999 [0.930, 1.085] (n 12) |
| l3d_sift | harness_rows_us | info | 12 | 1.015 [0.952, 1.058] | 0.968 [0.948, 0.987] (n 12) |
| l3d_sift | harness_total_us | info | 12 | 0.719 [0.703, 0.737] | 0.982 [0.960, 1.023] (n 12) |
| l3d_sift | ndarray_rows_us | info | 12 | 0.946 [0.923, 1.003] | 0.983 [0.947, 0.990] (n 12) |
| l3d_sift | ndarray_total_us | info | 12 | 0.981 [0.924, 1.085] | 0.999 [0.933, 1.085] (n 12) |
| l3d_deep | harness_load_us | gating | 12 | 0.632 [0.572, 0.661] | 0.968 [0.945, 1.012] (n 12) |
| l3d_deep | ndarray_load_us | control | 12 | 1.105 [0.955, 1.170] | 1.044 [0.956, 1.131] (n 12) |
| l3d_deep | harness_rows_us | info | 12 | 1.019 [0.966, 1.091] | 0.971 [0.938, 1.035] (n 12) |
| l3d_deep | harness_total_us | info | 12 | 0.730 [0.675, 0.745] | 0.974 [0.944, 0.994] (n 12) |
| l3d_deep | ndarray_rows_us | info | 12 | 0.990 [0.967, 1.023] | 1.009 [0.958, 1.050] (n 12) |
| l3d_deep | ndarray_total_us | info | 12 | 1.107 [0.958, 1.151] | 1.045 [0.955, 1.125] (n 12) |
| e2_64 | harness_load_us | gating | 12 | 0.643 [0.590, 0.723] | 1.020 [0.969, 1.053] (n 12) |
| e2_64 | ndarray_load_us | control | 12 | 0.895 [0.850, 0.942] | 0.949 [0.854, 0.992] (n 12) |
| e2_64 | harness_rows_us | info | 12 | 0.984 [0.965, 1.029] | 1.010 [0.980, 1.030] (n 12) |
| e2_64 | harness_total_us | info | 12 | 0.782 [0.746, 0.806] | 1.030 [0.962, 1.065] (n 12) |
| e2_64 | ndarray_rows_us | info | 12 | 0.971 [0.854, 1.035] | 0.963 [0.890, 1.077] (n 12) |
| e2_64 | ndarray_total_us | info | 12 | 0.900 [0.838, 0.948] | 0.952 [0.862, 1.023] (n 12) |

gating wins (upper < 1.00): {'l3d_sift': True, 'l3d_deep': True, 'e2_64': True}; gating worse (lower > 1.00): {'l3d_sift': False, 'l3d_deep': False, 'e2_64': False}; control median within [0.97, 1.03]: {'l3d_sift': True, 'l3d_deep': False, 'e2_64': False}
VERDICT: GRAY: l3d_deep control median outside [0.97, 1.03]; e2_64 control median outside [0.97, 1.03] (no speed claim, report the intervals)
ok
