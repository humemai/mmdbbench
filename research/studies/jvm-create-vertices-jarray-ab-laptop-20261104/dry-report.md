# Dry run (untimed, cores 14,15, NIGHT_DRY=1, BV_SCALE 0.05, 2 timed passes; no claims)

**18 of 18 runs CHECK ok**

| unit | arm | round | CHECK ok | harness_load_us (dry) | ndarray_load_us (dry) | harness PATH (warm-up pass) |
|---|---|---|---|---|---|---|
| l3d_sift | A | 0 | yes | 26.9215 | 22.9650 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_sift | B | 0 | yes | 25.5914 | 26.3170 | cfg=new calls=3 split_calls=3 split_taken=3 property_matrix_calls=0 |
| l3d_sift | Z | 0 | yes | 26.9060 | 31.1062 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_deep | A | 0 | yes | 29.9230 | 20.5183 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_deep | B | 0 | yes | 26.6895 | 21.1184 | cfg=new calls=3 split_calls=3 split_taken=3 property_matrix_calls=0 |
| l3d_deep | Z | 0 | yes | 29.6495 | 27.2757 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| e2_64 | A | 0 | yes | 35.4199 | 26.2845 | cfg=main calls=1 split_calls=0 split_taken=0 property_matrix_calls=1 |
| e2_64 | B | 0 | yes | 25.3050 | 31.6148 | cfg=new calls=1 split_calls=1 split_taken=1 property_matrix_calls=0 |
| e2_64 | Z | 0 | yes | 36.6373 | 24.2319 | cfg=main calls=1 split_calls=0 split_taken=0 property_matrix_calls=1 |
| l3d_sift | A | 1 | yes | 27.9394 | 27.4902 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_sift | B | 1 | yes | 25.7007 | 28.0994 | cfg=new calls=3 split_calls=3 split_taken=3 property_matrix_calls=0 |
| l3d_sift | Z | 1 | yes | 27.5237 | 24.4577 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_deep | A | 1 | yes | 27.9282 | 28.7324 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| l3d_deep | B | 1 | yes | 28.2658 | 21.5681 | cfg=new calls=3 split_calls=3 split_taken=3 property_matrix_calls=0 |
| l3d_deep | Z | 1 | yes | 31.5609 | 31.4655 | cfg=main calls=3 split_calls=0 split_taken=0 property_matrix_calls=3 |
| e2_64 | A | 1 | yes | 26.8610 | 42.8976 | cfg=main calls=1 split_calls=0 split_taken=0 property_matrix_calls=1 |
| e2_64 | B | 1 | yes | 36.8870 | 34.1927 | cfg=new calls=1 split_calls=1 split_taken=1 property_matrix_calls=0 |
| e2_64 | Z | 1 | yes | 56.0520 | 70.5510 | cfg=main calls=1 split_calls=0 split_taken=0 property_matrix_calls=1 |

DRY OK
