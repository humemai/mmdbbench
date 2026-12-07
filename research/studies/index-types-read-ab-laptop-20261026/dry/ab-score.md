# ab.py score: what the index types buy at read time (template databases, one process per run), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE LSM), < 1 means the compared arm is faster (per-query mean, microseconds) or smaller (peak RSS). Z rows are the A/A control (A again). Cell text: median ratio [95% CI] verdict (clean pairs).

## jvm wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 6439 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 527.1 | - | - | - | - | - | - |
| grp_count_us | 444.4 | - | - | - | - | - | - |
| grp_eq_us | 150.3 | - | - | - | - | - | - |
| in_int_us | 1.244e+04 | - | - | - | - | - | - |
| in_str_us | 1.497e+04 | - | - | - | - | - | - |
| ins_new_us | 2740 | - | - | - | - | - | - |
| like_str_us | 2316 | - | - | - | - | - | - |
| miss_int_lbk_us | 10.38 | - | - | - | - | - | - |
| miss_int_sql_us | 86.69 | - | - | - | - | - | - |
| order_asc_us | 7841 | - | - | - | - | - | - |
| order_desc_us | 854.5 | - | - | - | - | - | - |
| pt_int_lbk_us | 85.49 | - | - | - | - | - | - |
| pt_int_sql_us | 259.4 | - | - | - | - | - | - |
| pt_str_lbk_us | 50.06 | - | - | - | - | - | - |
| pt_str_sql_us | 131.1 | - | - | - | - | - | - |
| range_int_us | 6185 | - | - | - | - | - | - |
| range_str_us | 816.2 | - | - | - | - | - | - |
| peak_rss_mib | 242.7 | - | - | - | - | - | - |

## native wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 380.1 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 57.36 | - | - | - | - | - | - |
| grp_count_us | 60 | - | - | - | - | - | - |
| grp_eq_us | 82.11 | - | - | - | - | - | - |
| in_int_us | 5469 | - | - | - | - | - | - |
| in_str_us | 6172 | - | - | - | - | - | - |
| ins_new_us | 776.7 | - | - | - | - | - | - |
| like_str_us | 451 | - | - | - | - | - | - |
| miss_int_lbk_us | 10.65 | - | - | - | - | - | - |
| miss_int_sql_us | 18.66 | - | - | - | - | - | - |
| order_asc_us | 5140 | - | - | - | - | - | - |
| order_desc_us | 357.1 | - | - | - | - | - | - |
| pt_int_lbk_us | 18.01 | - | - | - | - | - | - |
| pt_int_sql_us | 27.23 | - | - | - | - | - | - |
| pt_str_lbk_us | 17.33 | - | - | - | - | - | - |
| pt_str_sql_us | 27.78 | - | - | - | - | - | - |
| range_int_us | 3549 | - | - | - | - | - | - |
| range_str_us | 382.4 | - | - | - | - | - | - |
| peak_rss_mib | 161.7 | - | - | - | - | - | - |

## Summary: how many shapes each arm wins or loses against A (A/A row = what noise alone does)

| wheel | arm | faster | slower | no difference | other |
|---|---|---|---|---|---|
| jvm | B UNIQUE_HASH | 0 | 0 | 0 | 18 |
| jvm | C NOTUNIQUE | 0 | 0 | 0 | 17 |
| jvm | D no index | 0 | 0 | 0 | 14 |
| jvm | E UNIQUE after load | 0 | 0 | 0 | 18 |
| jvm | F UNIQUE_HASH after load | 0 | 0 | 0 | 18 |
| jvm | Z A/A | 0 | 0 | 0 | 18 |
| native | B UNIQUE_HASH | 0 | 0 | 0 | 18 |
| native | C NOTUNIQUE | 0 | 0 | 0 | 17 |
| native | D no index | 0 | 0 | 0 | 14 |
| native | E UNIQUE after load | 0 | 0 | 0 | 18 |
| native | F UNIQUE_HASH after load | 0 | 0 | 0 | 18 |
| native | Z A/A | 0 | 0 | 0 | 18 |

## Levels per arm (median over kept rounds >= 1 [min, max], runs)

| wheel | arm | figure | median | min | max | runs |
|---|---|---|---|---|---|---|
| jvm | A | open_s | 0.545926 | 0.545926 | 0.545926 | 1 |
| jvm | A | query_s | 0.933852 | 0.933852 | 0.933852 | 1 |
| jvm | A | wall_s | 2.57452 | 2.57452 | 2.57452 | 1 |
| jvm | A | rss_open_mib | 117.578 | 117.578 | 117.578 | 1 |
| jvm | A | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| jvm | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | A | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | A | peak_rss_mib | 242.664 | 242.664 | 242.664 | 1 |
| jvm | B | open_s | 0.59519 | 0.59519 | 0.59519 | 1 |
| jvm | B | query_s | 1.09339 | 1.09339 | 1.09339 | 1 |
| jvm | B | wall_s | 3.00495 | 3.00495 | 3.00495 | 1 |
| jvm | B | rss_open_mib | 117.062 | 117.062 | 117.062 | 1 |
| jvm | B | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| jvm | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | B | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | B | peak_rss_mib | 250.18 | 250.18 | 250.18 | 1 |
| jvm | C | open_s | 0.623764 | 0.623764 | 0.623764 | 1 |
| jvm | C | query_s | 1.0346 | 1.0346 | 1.0346 | 1 |
| jvm | C | wall_s | 2.69629 | 2.69629 | 2.69629 | 1 |
| jvm | C | rss_open_mib | 118.238 | 118.238 | 118.238 | 1 |
| jvm | C | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| jvm | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | C | dupacc_us | 3582.99 | 3582.99 | 3582.99 | 1 |
| jvm | C | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | C | peak_rss_mib | 239.582 | 239.582 | 239.582 | 1 |
| jvm | D | open_s | 0.538283 | 0.538283 | 0.538283 | 1 |
| jvm | D | query_s | 4.53976 | 4.53976 | 4.53976 | 1 |
| jvm | D | wall_s | 6.94327 | 6.94327 | 6.94327 | 1 |
| jvm | D | rss_open_mib | 116.465 | 116.465 | 116.465 | 1 |
| jvm | D | db_bytes | 2.03288e+06 | 2.03288e+06 | 2.03288e+06 | 1 |
| jvm | D | idx_bytes | 0 | 0 | 0 | 1 |
| jvm | D | dupacc_us | 690.825 | 690.825 | 690.825 | 1 |
| jvm | D | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | D | peak_rss_mib | 374.992 | 374.992 | 374.992 | 1 |
| jvm | E | open_s | 0.580802 | 0.580802 | 0.580802 | 1 |
| jvm | E | query_s | 0.982239 | 0.982239 | 0.982239 | 1 |
| jvm | E | wall_s | 2.64489 | 2.64489 | 2.64489 | 1 |
| jvm | E | rss_open_mib | 117.188 | 117.188 | 117.188 | 1 |
| jvm | E | db_bytes | 4.19638e+06 | 4.19638e+06 | 4.19638e+06 | 1 |
| jvm | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| jvm | E | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | E | peak_rss_mib | 253.492 | 253.492 | 253.492 | 1 |
| jvm | F | open_s | 0.585794 | 0.585794 | 0.585794 | 1 |
| jvm | F | query_s | 1.07644 | 1.07644 | 1.07644 | 1 |
| jvm | F | wall_s | 2.90825 | 2.90825 | 2.90825 | 1 |
| jvm | F | rss_open_mib | 116.773 | 116.773 | 116.773 | 1 |
| jvm | F | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| jvm | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | F | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | F | peak_rss_mib | 219.391 | 219.391 | 219.391 | 1 |
| jvm | Z | open_s | 0.607355 | 0.607355 | 0.607355 | 1 |
| jvm | Z | query_s | 0.964406 | 0.964406 | 0.964406 | 1 |
| jvm | Z | wall_s | 2.63403 | 2.63403 | 2.63403 | 1 |
| jvm | Z | rss_open_mib | 117.113 | 117.113 | 117.113 | 1 |
| jvm | Z | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| jvm | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | Z | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | Z | peak_rss_mib | 193.172 | 193.172 | 193.172 | 1 |
| native | A | open_s | 0.0111472 | 0.0111472 | 0.0111472 | 1 |
| native | A | query_s | 0.21775 | 0.21775 | 0.21775 | 1 |
| native | A | wall_s | 0.388246 | 0.388246 | 0.388246 | 1 |
| native | A | rss_open_mib | 72.3008 | 72.3008 | 72.3008 | 1 |
| native | A | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| native | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | A | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | A | peak_rss_mib | 161.73 | 161.73 | 161.73 | 1 |
| native | B | open_s | 0.00981363 | 0.00981363 | 0.00981363 | 1 |
| native | B | query_s | 0.345924 | 0.345924 | 0.345924 | 1 |
| native | B | wall_s | 0.61457 | 0.61457 | 0.61457 | 1 |
| native | B | rss_open_mib | 71.4141 | 71.4141 | 71.4141 | 1 |
| native | B | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | B | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | B | peak_rss_mib | 151.777 | 151.777 | 151.777 | 1 |
| native | C | open_s | 0.0107507 | 0.0107507 | 0.0107507 | 1 |
| native | C | query_s | 0.232866 | 0.232866 | 0.232866 | 1 |
| native | C | wall_s | 0.402786 | 0.402786 | 0.402786 | 1 |
| native | C | rss_open_mib | 72.2461 | 72.2461 | 72.2461 | 1 |
| native | C | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| native | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | C | dupacc_us | 794.284 | 794.284 | 794.284 | 1 |
| native | C | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | C | peak_rss_mib | 166.375 | 166.375 | 166.375 | 1 |
| native | D | open_s | 0.00948668 | 0.00948668 | 0.00948668 | 1 |
| native | D | query_s | 4.38399 | 4.38399 | 4.38399 | 1 |
| native | D | wall_s | 5.57642 | 5.57642 | 5.57642 | 1 |
| native | D | rss_open_mib | 70.5625 | 70.5625 | 70.5625 | 1 |
| native | D | db_bytes | 2.03288e+06 | 2.03288e+06 | 2.03288e+06 | 1 |
| native | D | idx_bytes | 0 | 0 | 0 | 1 |
| native | D | dupacc_us | 72.1573 | 72.1573 | 72.1573 | 1 |
| native | D | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | D | peak_rss_mib | 143.215 | 143.215 | 143.215 | 1 |
| native | E | open_s | 0.0107964 | 0.0107964 | 0.0107964 | 1 |
| native | E | query_s | 0.227127 | 0.227127 | 0.227127 | 1 |
| native | E | wall_s | 0.396068 | 0.396068 | 0.396068 | 1 |
| native | E | rss_open_mib | 73.7773 | 73.7773 | 73.7773 | 1 |
| native | E | db_bytes | 4.19638e+06 | 4.19638e+06 | 4.19638e+06 | 1 |
| native | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| native | E | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | E | peak_rss_mib | 162.266 | 162.266 | 162.266 | 1 |
| native | F | open_s | 0.0114017 | 0.0114017 | 0.0114017 | 1 |
| native | F | query_s | 0.347458 | 0.347458 | 0.347458 | 1 |
| native | F | wall_s | 0.618177 | 0.618177 | 0.618177 | 1 |
| native | F | rss_open_mib | 71.4453 | 71.4453 | 71.4453 | 1 |
| native | F | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | F | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | F | peak_rss_mib | 151.816 | 151.816 | 151.816 | 1 |
| native | Z | open_s | 0.00951684 | 0.00951684 | 0.00951684 | 1 |
| native | Z | query_s | 0.21466 | 0.21466 | 0.21466 | 1 |
| native | Z | wall_s | 0.379444 | 0.379444 | 0.379444 | 1 |
| native | Z | rss_open_mib | 72.1953 | 72.1953 | 72.1953 | 1 |
| native | Z | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| native | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | Z | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | Z | peak_rss_mib | 161.707 | 161.707 | 161.707 | 1 |

## Outcomes (the last kept round of each arm: what the engine did; a finding, not an error)

| wheel | arm | refused/ran shapes | dup behaviour | grp index | plans (1 = index) |
|---|---|---|---|---|---|
| jvm | A | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| jvm | B | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE_HASH | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=0 order_asc=0 like_str=0 range_str=0 |
| jvm | C | all ran | '' | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| jvm | D | pt_int_lbk=refused:ArcadeDBError; pt_str_lbk=refused:ArcadeDBError; miss_int_lbk=refused:ArcadeDBError | '' | None | pt_int_sql=0 pt_str_sql=0 grp_eq=0 in_int=0 range_int=0 order_asc=0 like_str=0 range_str=0 |
| jvm | E | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| jvm | F | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE_HASH | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=0 order_asc=0 like_str=0 range_str=0 |
| jvm | Z | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| native | A | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| native | B | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE_HASH | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=0 order_asc=0 like_str=0 range_str=0 |
| native | C | all ran | '' | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| native | D | pt_int_lbk=refused:ArcadeDBError; pt_str_lbk=refused:ArcadeDBError; miss_int_lbk=refused:ArcadeDBError | '' | None | pt_int_sql=0 pt_str_sql=0 grp_eq=0 in_int=0 range_int=0 order_asc=0 like_str=0 range_str=0 |
| native | E | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| native | F | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE_HASH | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=0 order_asc=0 like_str=0 range_str=0 |
| native | Z | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |

WEAK: 258 weak cell(s): jvm B dup_us: 1 clean pairs (need 10); jvm E dup_us: 1 clean pairs (need 10); jvm F dup_us: 1 clean pairs (need 10); jvm Z dup_us: 0 clean pairs (need 10); jvm Z dup_us: A/A control not clean (CI [None, None] neither contains 1.00 nor lies inside 0.97..1.03); jvm B exists_int_us: 1 clean pairs (need 10); jvm C exists_int_us: 1 clean pairs (need 10); jvm D exists_int_us: 1 clean pairs (need 10); jvm E exists_int_us: 1 clean pairs (need 10); jvm F exists_int_us: 1 clean pairs (need 10) ...
