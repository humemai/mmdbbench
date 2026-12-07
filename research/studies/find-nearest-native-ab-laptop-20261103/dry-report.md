# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)

**108 of 108 runs CHECK ok**

Every run also proves the path (nd: the float32 side buffer is taken by the PR wheel only; lz: the hit is lazy on the PR wheel only, no lookup for hit_id/hit_none) and that the read-only open leaves the database files unchanged.

| sub-study | tree A hash | tree B hash | libarcadedb.so sha256 (same in every tree) |
|---|---|---|---|
| nd | 023207e5d0fbe89c2e710deed885af4876cdd580fa831d8f1fb551d935c0374f | 8ed66eb796e5b0f477fc61f1c1e73e9fa1393629e9b5d5bc33be63abd2bbde17 | e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1 |
| lz | 023207e5d0fbe89c2e710deed885af4876cdd580fa831d8f1fb551d935c0374f | 82315313980b371e25483df5a8a6d817b5ee72b60dfa96d12eb15422cf7eec61 | e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1 |

## nd

| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files touched | proof |
|---|---|---|---|---|---|---|---|---|
| 1536-fn_f32 | A | 0 | yes | 3 | 3.82667 | 7.07302 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_f32 | A | 1 | yes | 3 | 3.77057 | 7.07250 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_f32 | B | 0 | yes | 3 | 3.68243 | 6.86435 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_f32 | B | 1 | yes | 3 | 3.92585 | 6.95625 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_f32 | Z | 0 | yes | 3 | 3.84670 | 7.27955 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_f32 | Z | 1 | yes | 3 | 3.79388 | 7.70762 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_f64 | A | 0 | yes | 4 | 4.86937 | 33.2118 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_f64 | A | 1 | yes | 4 | 5.00139 | 33.4478 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_f64 | B | 0 | yes | 3 | 3.91503 | 7.22718 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_f64 | B | 1 | yes | 3 | 3.75639 | 7.53094 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_f64 | Z | 0 | yes | 4 | 4.97983 | 30.2932 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_f64 | Z | 1 | yes | 4 | 4.71908 | 32.0103 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_list32 | A | 0 | yes | 3 | 4.10291 | 7.79811 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_list32 | A | 1 | yes | 3 | 3.81741 | 6.89004 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_list32 | B | 0 | yes | 3 | 3.91590 | 7.50026 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_list32 | B | 1 | yes | 3 | 3.77867 | 7.00394 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_list32 | Z | 0 | yes | 3 | 4.05551 | 7.56751 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_list32 | Z | 1 | yes | 3 | 4.07572 | 7.26081 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B False tag_BL True text_bytes 60 |
| 1536-fn_list64 | A | 0 | yes | 4 | 5.04644 | 33.8974 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_list64 | A | 1 | yes | 4 | 4.94599 | 33.1487 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_list64 | B | 0 | yes | 3 | 3.82685 | 7.32400 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_list64 | B | 1 | yes | 3 | 3.68044 | 6.84476 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 59 |
| 1536-fn_list64 | Z | 0 | yes | 4 | 4.95638 | 33.4105 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-fn_list64 | Z | 1 | yes | 4 | 4.89681 | 29.5011 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 1536-sql_f32 | A | 0 | yes | 3 | 2.99363 | 5.62439 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 1536-sql_f32 | A | 1 | yes | 3 | 2.88618 | 5.67886 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 1536-sql_f32 | B | 0 | yes | 3 | 2.85126 | 5.18736 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 1536-sql_f32 | B | 1 | yes | 3 | 3.00094 | 5.37567 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 1536-sql_f32 | Z | 0 | yes | 3 | 2.79097 | 5.06634 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 1536-sql_f32 | Z | 1 | yes | 3 | 2.84465 | 5.37605 | last-tx-id.bin,statistics.json | nd side_buffer_floats 1536 tag_B True tag_BL False text_bytes 37 |
| 256-fn_f32 | A | 0 | yes | 1 | 1.33010 | 2.00417 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_f32 | A | 1 | yes | 1 | 1.31896 | 2.10863 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_f32 | B | 0 | yes | 1 | 1.28717 | 1.95708 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_f32 | B | 1 | yes | 1 | 1.35183 | 2.03013 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_f32 | Z | 0 | yes | 1 | 1.32645 | 1.95382 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_f32 | Z | 1 | yes | 1 | 1.28593 | 2.13561 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_f64 | A | 0 | yes | 1 | 1.50803 | 2.30937 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_f64 | A | 1 | yes | 1 | 1.49335 | 2.09867 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_f64 | B | 0 | yes | 1 | 1.40796 | 1.95040 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_f64 | B | 1 | yes | 1 | 1.40373 | 2.14868 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_f64 | Z | 0 | yes | 1 | 1.46521 | 2.06669 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_f64 | Z | 1 | yes | 1 | 1.58631 | 2.27626 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_list32 | A | 0 | yes | 1 | 1.26208 | 1.89895 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_list32 | A | 1 | yes | 1 | 1.28263 | 1.88581 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_list32 | B | 0 | yes | 1 | 1.34500 | 1.92288 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_list32 | B | 1 | yes | 1 | 1.23000 | 1.76804 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_list32 | Z | 0 | yes | 1 | 1.27866 | 2.17672 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_list32 | Z | 1 | yes | 1 | 1.32584 | 2.01929 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B False tag_BL True text_bytes 59 |
| 256-fn_list64 | A | 0 | yes | 1 | 1.57781 | 2.27577 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_list64 | A | 1 | yes | 1 | 1.69345 | 2.38346 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_list64 | B | 0 | yes | 1 | 1.19064 | 1.75055 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_list64 | B | 1 | yes | 1 | 1.24151 | 1.86446 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 58 |
| 256-fn_list64 | Z | 0 | yes | 1 | 1.44232 | 2.09104 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-fn_list64 | Z | 1 | yes | 1 | 1.53639 | 2.16654 | last-tx-id.bin,statistics.json | nd side_buffer_floats 0 tag_B False tag_BL False text_bytes 0 |
| 256-sql_f32 | A | 0 | yes | 1 | 1.21863 | 1.82625 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |
| 256-sql_f32 | A | 1 | yes | 1 | 1.13742 | 1.76142 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |
| 256-sql_f32 | B | 0 | yes | 1 | 1.00246 | 1.58544 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |
| 256-sql_f32 | B | 1 | yes | 1 | 1.22441 | 1.68831 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |
| 256-sql_f32 | Z | 0 | yes | 1 | 1.04968 | 1.66746 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |
| 256-sql_f32 | Z | 1 | yes | 1 | 1.16589 | 1.99585 | last-tx-id.bin,statistics.json | nd side_buffer_floats 256 tag_B True tag_BL False text_bytes 36 |

| unit | round | arm vs A | same answers digest |
|---|---|---|---|
| 1536-fn_f32 | 0 | B | yes |
| 1536-fn_f32 | 0 | Z | yes |
| 1536-fn_f32 | 1 | B | yes |
| 1536-fn_f32 | 1 | Z | yes |
| 1536-fn_f64 | 0 | B | yes |
| 1536-fn_f64 | 0 | Z | yes |
| 1536-fn_f64 | 1 | B | yes |
| 1536-fn_f64 | 1 | Z | yes |
| 1536-fn_list32 | 0 | B | yes |
| 1536-fn_list32 | 0 | Z | yes |
| 1536-fn_list32 | 1 | B | yes |
| 1536-fn_list32 | 1 | Z | yes |
| 1536-fn_list64 | 0 | B | yes |
| 1536-fn_list64 | 0 | Z | yes |
| 1536-fn_list64 | 1 | B | yes |
| 1536-fn_list64 | 1 | Z | yes |
| 1536-sql_f32 | 0 | B | yes |
| 1536-sql_f32 | 0 | Z | yes |
| 1536-sql_f32 | 1 | B | yes |
| 1536-sql_f32 | 1 | Z | yes |
| 256-fn_f32 | 0 | B | yes |
| 256-fn_f32 | 0 | Z | yes |
| 256-fn_f32 | 1 | B | yes |
| 256-fn_f32 | 1 | Z | yes |
| 256-fn_f64 | 0 | B | yes |
| 256-fn_f64 | 0 | Z | yes |
| 256-fn_f64 | 1 | B | yes |
| 256-fn_f64 | 1 | Z | yes |
| 256-fn_list32 | 0 | B | yes |
| 256-fn_list32 | 0 | Z | yes |
| 256-fn_list32 | 1 | B | yes |
| 256-fn_list32 | 1 | Z | yes |
| 256-fn_list64 | 0 | B | yes |
| 256-fn_list64 | 0 | Z | yes |
| 256-fn_list64 | 1 | B | yes |
| 256-fn_list64 | 1 | Z | yes |
| 256-sql_f32 | 0 | B | yes |
| 256-sql_f32 | 0 | Z | yes |
| 256-sql_f32 | 1 | B | yes |
| 256-sql_f32 | 1 | Z | yes |

## lz

| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files touched | proof |
|---|---|---|---|---|---|---|---|---|
| 1536-hit_id | A | 0 | yes | 3 | 3.71884 | 7.16292 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_id | A | 1 | yes | 3 | 3.99207 | 7.10064 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_id | B | 0 | yes | 3 | 3.10641 | 5.36333 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-hit_id | B | 1 | yes | 3 | 2.96842 | 5.19881 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-hit_id | Z | 0 | yes | 3 | 4.10254 | 7.20146 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_id | Z | 1 | yes | 3 | 3.93906 | 7.77773 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_none | A | 0 | yes | 3 | 3.91494 | 7.38454 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_none | A | 1 | yes | 3 | 3.72607 | 7.24694 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_none | B | 0 | yes | 3 | 3.05717 | 5.45577 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-hit_none | B | 1 | yes | 3 | 3.06536 | 5.60654 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 1536-hit_none | Z | 0 | yes | 3 | 3.74495 | 7.28657 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_none | Z | 1 | yes | 3 | 3.71871 | 7.44558 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_vec | A | 0 | yes | 3 | 3.79443 | 6.75556 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_vec | A | 1 | yes | 3 | 3.75231 | 7.05768 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_vec | B | 0 | yes | 3 | 3.73754 | 7.04447 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 10 |
| 1536-hit_vec | B | 1 | yes | 3 | 3.72396 | 6.77341 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 10 |
| 1536-hit_vec | Z | 0 | yes | 3 | 3.97145 | 6.82388 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-hit_vec | Z | 1 | yes | 3 | 3.70869 | 7.46870 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 1536-sql_id | A | 0 | yes | 3 | 2.92544 | 5.54657 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | A | 1 | yes | 3 | 2.82277 | 5.53226 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | B | 0 | yes | 3 | 2.82180 | 5.11828 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | B | 1 | yes | 3 | 2.85495 | 5.46899 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | Z | 0 | yes | 3 | 2.77211 | 5.10231 | last-tx-id.bin,statistics.json | - |
| 1536-sql_id | Z | 1 | yes | 3 | 3.05242 | 5.18595 | last-tx-id.bin,statistics.json | - |
| 256-hit_id | A | 0 | yes | 1 | 1.44897 | 1.98499 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_id | A | 1 | yes | 1 | 1.59623 | 2.21000 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_id | B | 0 | yes | 1 | 1.17445 | 1.97960 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-hit_id | B | 1 | yes | 1 | 1.34029 | 2.00317 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-hit_id | Z | 0 | yes | 1 | 1.24700 | 1.97572 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_id | Z | 1 | yes | 1 | 1.35996 | 2.20920 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_none | A | 0 | yes | 1 | 1.48201 | 2.01088 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_none | A | 1 | yes | 1 | 1.44743 | 1.97278 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_none | B | 0 | yes | 1 | 1.19636 | 2.01922 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-hit_none | B | 1 | yes | 1 | 1.26685 | 1.92554 | last-tx-id.bin,statistics.json | lz lazy ['distance', 'embedding', 'record'] lookups_in_call 0 |
| 256-hit_none | Z | 0 | yes | 1 | 1.31523 | 2.08372 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_none | Z | 1 | yes | 1 | 1.38212 | 2.20854 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_vec | A | 0 | yes | 1 | 1.37604 | 2.02457 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_vec | A | 1 | yes | 1 | 1.49460 | 2.11905 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_vec | B | 0 | yes | 1 | 1.54787 | 2.29981 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 10 |
| 256-hit_vec | B | 1 | yes | 1 | 1.75036 | 2.40615 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 10 |
| 256-hit_vec | Z | 0 | yes | 1 | 1.27997 | 1.91810 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-hit_vec | Z | 1 | yes | 1 | 1.60268 | 2.15720 | last-tx-id.bin,statistics.json | lz lazy None lookups_in_call 0 |
| 256-sql_id | A | 0 | yes | 1 | 0.95255 | 1.54982 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | A | 1 | yes | 1 | 1.11148 | 1.73809 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | B | 0 | yes | 1 | 1.11161 | 1.59171 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | B | 1 | yes | 1 | 1.07093 | 1.68780 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | Z | 0 | yes | 1 | 1.12917 | 1.84019 | last-tx-id.bin,statistics.json | - |
| 256-sql_id | Z | 1 | yes | 1 | 1.09428 | 1.65355 | last-tx-id.bin,statistics.json | - |

| unit | round | arm vs A | same answers digest |
|---|---|---|---|
| 1536-hit_id | 0 | B | yes |
| 1536-hit_id | 0 | Z | yes |
| 1536-hit_id | 1 | B | yes |
| 1536-hit_id | 1 | Z | yes |
| 1536-hit_none | 0 | B | yes |
| 1536-hit_none | 0 | Z | yes |
| 1536-hit_none | 1 | B | yes |
| 1536-hit_none | 1 | Z | yes |
| 1536-hit_vec | 0 | B | yes |
| 1536-hit_vec | 0 | Z | yes |
| 1536-hit_vec | 1 | B | yes |
| 1536-hit_vec | 1 | Z | yes |
| 1536-sql_id | 0 | B | yes |
| 1536-sql_id | 0 | Z | yes |
| 1536-sql_id | 1 | B | yes |
| 1536-sql_id | 1 | Z | yes |
| 256-hit_id | 0 | B | yes |
| 256-hit_id | 0 | Z | yes |
| 256-hit_id | 1 | B | yes |
| 256-hit_id | 1 | Z | yes |
| 256-hit_none | 0 | B | yes |
| 256-hit_none | 0 | Z | yes |
| 256-hit_none | 1 | B | yes |
| 256-hit_none | 1 | Z | yes |
| 256-hit_vec | 0 | B | yes |
| 256-hit_vec | 0 | Z | yes |
| 256-hit_vec | 1 | B | yes |
| 256-hit_vec | 1 | Z | yes |
| 256-sql_id | 0 | B | yes |
| 256-sql_id | 0 | Z | yes |
| 256-sql_id | 1 | B | yes |
| 256-sql_id | 1 | Z | yes |

DRY OK
