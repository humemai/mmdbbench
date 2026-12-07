# ab.py score: what the index types buy at read time (template databases, one process per run), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE LSM), < 1 means the compared arm is faster (per-query mean, microseconds) or smaller (peak RSS). Z rows are the A/A control (A again). Cell text: median ratio [95% CI] verdict (clean pairs).

## jvm wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 777.9 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 362.6 | - | - | - | - | - | - |
| grp_count_us | 671.9 | - | - | - | - | - | - |
| grp_eq_us | 372.6 | - | - | - | - | - | - |
| in_int_us | 1.243e+04 | - | - | - | - | - | - |
| in_str_us | 1.018e+04 | - | - | - | - | - | - |
| ins_new_us | 7670 | - | - | - | - | - | - |
| like_str_us | 1743 | - | - | - | - | - | - |
| miss_int_lbk_us | 10.95 | - | - | - | - | - | - |
| miss_int_sql_us | 36.51 | - | - | - | - | - | - |
| order_asc_us | 9930 | - | - | - | - | - | - |
| order_desc_us | 745.8 | - | - | - | - | - | - |
| pt_int_lbk_us | 96.81 | - | - | - | - | - | - |
| pt_int_sql_us | 217.9 | - | - | - | - | - | - |
| pt_str_lbk_us | 33.72 | - | - | - | - | - | - |
| pt_str_sql_us | 114.6 | - | - | - | - | - | - |
| range_int_us | 5044 | - | - | - | - | - | - |
| range_str_us | 591.5 | - | - | - | - | - | - |
| peak_rss_mib | 262.6 | - | - | - | - | - | - |

## native wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 75.4 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 49.63 | - | - | - | - | - | - |
| grp_count_us | 65.32 | - | - | - | - | - | - |
| grp_eq_us | 93.27 | - | - | - | - | - | - |
| in_int_us | 6867 | - | - | - | - | - | - |
| in_str_us | 7850 | - | - | - | - | - | - |
| ins_new_us | 644.6 | - | - | - | - | - | - |
| like_str_us | 537.4 | - | - | - | - | - | - |
| miss_int_lbk_us | 16.72 | - | - | - | - | - | - |
| miss_int_sql_us | 25.63 | - | - | - | - | - | - |
| order_asc_us | 6823 | - | - | - | - | - | - |
| order_desc_us | 427.5 | - | - | - | - | - | - |
| pt_int_lbk_us | 26.85 | - | - | - | - | - | - |
| pt_int_sql_us | 32.57 | - | - | - | - | - | - |
| pt_str_lbk_us | 27.53 | - | - | - | - | - | - |
| pt_str_sql_us | 33.43 | - | - | - | - | - | - |
| range_int_us | 4705 | - | - | - | - | - | - |
| range_str_us | 460.7 | - | - | - | - | - | - |
| peak_rss_mib | 150.1 | - | - | - | - | - | - |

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
| jvm | A | open_s | 0.458578 | 0.458578 | 0.458578 | 1 |
| jvm | A | query_s | 0.787998 | 0.787998 | 0.787998 | 1 |
| jvm | A | wall_s | 2.15747 | 2.15747 | 2.15747 | 1 |
| jvm | A | rss_open_mib | 117.703 | 117.703 | 117.703 | 1 |
| jvm | A | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | A | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | A | peak_rss_mib | 262.562 | 262.562 | 262.562 | 1 |
| jvm | B | open_s | 0.462194 | 0.462194 | 0.462194 | 1 |
| jvm | B | query_s | 0.798191 | 0.798191 | 0.798191 | 1 |
| jvm | B | wall_s | 2.33508 | 2.33508 | 2.33508 | 1 |
| jvm | B | rss_open_mib | 120.129 | 120.129 | 120.129 | 1 |
| jvm | B | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | B | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | B | peak_rss_mib | 261.816 | 261.816 | 261.816 | 1 |
| jvm | C | open_s | 0.466374 | 0.466374 | 0.466374 | 1 |
| jvm | C | query_s | 0.753916 | 0.753916 | 0.753916 | 1 |
| jvm | C | wall_s | 2.15066 | 2.15066 | 2.15066 | 1 |
| jvm | C | rss_open_mib | 120.273 | 120.273 | 120.273 | 1 |
| jvm | C | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | C | dupacc_us | 1230.91 | 1230.91 | 1230.91 | 1 |
| jvm | C | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | C | peak_rss_mib | 248.781 | 248.781 | 248.781 | 1 |
| jvm | D | open_s | 0.450996 | 0.450996 | 0.450996 | 1 |
| jvm | D | query_s | 4.40761 | 4.40761 | 4.40761 | 1 |
| jvm | D | wall_s | 6.52871 | 6.52871 | 6.52871 | 1 |
| jvm | D | rss_open_mib | 119.895 | 119.895 | 119.895 | 1 |
| jvm | D | db_bytes | 2.0329e+06 | 2.0329e+06 | 2.0329e+06 | 1 |
| jvm | D | idx_bytes | 0 | 0 | 0 | 1 |
| jvm | D | dupacc_us | 632.276 | 632.276 | 632.276 | 1 |
| jvm | D | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | D | peak_rss_mib | 333.43 | 333.43 | 333.43 | 1 |
| jvm | E | open_s | 0.474307 | 0.474307 | 0.474307 | 1 |
| jvm | E | query_s | 0.707867 | 0.707867 | 0.707867 | 1 |
| jvm | E | wall_s | 2.15191 | 2.15191 | 2.15191 | 1 |
| jvm | E | rss_open_mib | 120.25 | 120.25 | 120.25 | 1 |
| jvm | E | db_bytes | 4.19639e+06 | 4.19639e+06 | 4.19639e+06 | 1 |
| jvm | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| jvm | E | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | E | peak_rss_mib | 239.293 | 239.293 | 239.293 | 1 |
| jvm | F | open_s | 0.453459 | 0.453459 | 0.453459 | 1 |
| jvm | F | query_s | 0.810303 | 0.810303 | 0.810303 | 1 |
| jvm | F | wall_s | 2.30006 | 2.30006 | 2.30006 | 1 |
| jvm | F | rss_open_mib | 119.031 | 119.031 | 119.031 | 1 |
| jvm | F | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | F | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | F | peak_rss_mib | 243.824 | 243.824 | 243.824 | 1 |
| jvm | Z | open_s | 0.474188 | 0.474188 | 0.474188 | 1 |
| jvm | Z | query_s | 0.97199 | 0.97199 | 0.97199 | 1 |
| jvm | Z | wall_s | 2.32569 | 2.32569 | 2.32569 | 1 |
| jvm | Z | rss_open_mib | 119.383 | 119.383 | 119.383 | 1 |
| jvm | Z | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | Z | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | Z | peak_rss_mib | 221.172 | 221.172 | 221.172 | 1 |
| native | A | open_s | 0.00877223 | 0.00877223 | 0.00877223 | 1 |
| native | A | query_s | 0.262066 | 0.262066 | 0.262066 | 1 |
| native | A | wall_s | 0.445947 | 0.445947 | 0.445947 | 1 |
| native | A | rss_open_mib | 65.832 | 65.832 | 65.832 | 1 |
| native | A | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | A | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | A | peak_rss_mib | 150.102 | 150.102 | 150.102 | 1 |
| native | B | open_s | 0.00942747 | 0.00942747 | 0.00942747 | 1 |
| native | B | query_s | 0.441917 | 0.441917 | 0.441917 | 1 |
| native | B | wall_s | 0.757572 | 0.757572 | 0.757572 | 1 |
| native | B | rss_open_mib | 64.9023 | 64.9023 | 64.9023 | 1 |
| native | B | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | B | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | B | peak_rss_mib | 137.59 | 137.59 | 137.59 | 1 |
| native | C | open_s | 0.00887296 | 0.00887296 | 0.00887296 | 1 |
| native | C | query_s | 0.281294 | 0.281294 | 0.281294 | 1 |
| native | C | wall_s | 0.474681 | 0.474681 | 0.474681 | 1 |
| native | C | rss_open_mib | 65.7695 | 65.7695 | 65.7695 | 1 |
| native | C | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| native | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | C | dupacc_us | 704 | 704 | 704 | 1 |
| native | C | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | C | peak_rss_mib | 152.566 | 152.566 | 152.566 | 1 |
| native | D | open_s | 0.0107009 | 0.0107009 | 0.0107009 | 1 |
| native | D | query_s | 4.50662 | 4.50662 | 4.50662 | 1 |
| native | D | wall_s | 6.07318 | 6.07318 | 6.07318 | 1 |
| native | D | rss_open_mib | 64.4336 | 64.4336 | 64.4336 | 1 |
| native | D | db_bytes | 2.03288e+06 | 2.03288e+06 | 2.03288e+06 | 1 |
| native | D | idx_bytes | 0 | 0 | 0 | 1 |
| native | D | dupacc_us | 68.9499 | 68.9499 | 68.9499 | 1 |
| native | D | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | D | peak_rss_mib | 132.871 | 132.871 | 132.871 | 1 |
| native | E | open_s | 0.0107411 | 0.0107411 | 0.0107411 | 1 |
| native | E | query_s | 0.263644 | 0.263644 | 0.263644 | 1 |
| native | E | wall_s | 0.451755 | 0.451755 | 0.451755 | 1 |
| native | E | rss_open_mib | 65.7539 | 65.7539 | 65.7539 | 1 |
| native | E | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | E | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | E | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | E | peak_rss_mib | 150.082 | 150.082 | 150.082 | 1 |
| native | F | open_s | 0.0122234 | 0.0122234 | 0.0122234 | 1 |
| native | F | query_s | 0.452018 | 0.452018 | 0.452018 | 1 |
| native | F | wall_s | 0.778377 | 0.778377 | 0.778377 | 1 |
| native | F | rss_open_mib | 64.918 | 64.918 | 64.918 | 1 |
| native | F | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | F | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | F | peak_rss_mib | 137.73 | 137.73 | 137.73 | 1 |
| native | Z | open_s | 0.00784981 | 0.00784981 | 0.00784981 | 1 |
| native | Z | query_s | 0.261828 | 0.261828 | 0.261828 | 1 |
| native | Z | wall_s | 0.443789 | 0.443789 | 0.443789 | 1 |
| native | Z | rss_open_mib | 65.6562 | 65.6562 | 65.6562 | 1 |
| native | Z | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | Z | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | Z | peak_rss_mib | 150.051 | 150.051 | 150.051 | 1 |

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
