# ab.py score: what the index types buy at read time (template databases, one process per run), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE LSM), < 1 means the compared arm is faster (per-query mean, microseconds) or smaller (peak RSS). Z rows are the A/A control (A again). Cell text: median ratio [95% CI] verdict (clean pairs).

## jvm wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 1474 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 538.3 | - | - | - | - | - | - |
| grp_count_us | 996.3 | - | - | - | - | - | - |
| grp_eq_us | 182.4 | - | - | - | - | - | - |
| in_int_us | 1.702e+04 | - | - | - | - | - | - |
| in_str_us | 1.434e+04 | - | - | - | - | - | - |
| ins_new_us | 1.098e+04 | - | - | - | - | - | - |
| like_str_us | 1261 | - | - | - | - | - | - |
| miss_int_lbk_us | 9.537 | - | - | - | - | - | - |
| miss_int_sql_us | 35.1 | - | - | - | - | - | - |
| order_asc_us | 9783 | - | - | - | - | - | - |
| order_desc_us | 755.1 | - | - | - | - | - | - |
| pt_int_lbk_us | 81.48 | - | - | - | - | - | - |
| pt_int_sql_us | 382.8 | - | - | - | - | - | - |
| pt_str_lbk_us | 36.07 | - | - | - | - | - | - |
| pt_str_sql_us | 191 | - | - | - | - | - | - |
| range_int_us | 5932 | - | - | - | - | - | - |
| range_str_us | 739.3 | - | - | - | - | - | - |
| peak_rss_mib | 219.3 | - | - | - | - | - | - |

## native wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 94.81 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 69.7 | - | - | - | - | - | - |
| grp_count_us | 74.94 | - | - | - | - | - | - |
| grp_eq_us | 106.8 | - | - | - | - | - | - |
| in_int_us | 7119 | - | - | - | - | - | - |
| in_str_us | 8464 | - | - | - | - | - | - |
| ins_new_us | 886.1 | - | - | - | - | - | - |
| like_str_us | 622 | - | - | - | - | - | - |
| miss_int_lbk_us | 15.44 | - | - | - | - | - | - |
| miss_int_sql_us | 25.81 | - | - | - | - | - | - |
| order_asc_us | 7317 | - | - | - | - | - | - |
| order_desc_us | 453 | - | - | - | - | - | - |
| pt_int_lbk_us | 28.23 | - | - | - | - | - | - |
| pt_int_sql_us | 36.65 | - | - | - | - | - | - |
| pt_str_lbk_us | 29.64 | - | - | - | - | - | - |
| pt_str_sql_us | 38.69 | - | - | - | - | - | - |
| range_int_us | 5276 | - | - | - | - | - | - |
| range_str_us | 514 | - | - | - | - | - | - |
| peak_rss_mib | 150.3 | - | - | - | - | - | - |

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
| jvm | A | open_s | 0.618889 | 0.618889 | 0.618889 | 1 |
| jvm | A | query_s | 1.08455 | 1.08455 | 1.08455 | 1 |
| jvm | A | wall_s | 2.83927 | 2.83927 | 2.83927 | 1 |
| jvm | A | rss_open_mib | 118 | 118 | 118 | 1 |
| jvm | A | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | A | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | A | peak_rss_mib | 219.324 | 219.324 | 219.324 | 1 |
| jvm | B | open_s | 0.613899 | 0.613899 | 0.613899 | 1 |
| jvm | B | query_s | 1.03678 | 1.03678 | 1.03678 | 1 |
| jvm | B | wall_s | 2.93273 | 2.93273 | 2.93273 | 1 |
| jvm | B | rss_open_mib | 117.461 | 117.461 | 117.461 | 1 |
| jvm | B | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | B | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | B | peak_rss_mib | 255.141 | 255.141 | 255.141 | 1 |
| jvm | C | open_s | 0.613024 | 0.613024 | 0.613024 | 1 |
| jvm | C | query_s | 1.15502 | 1.15502 | 1.15502 | 1 |
| jvm | C | wall_s | 2.9528 | 2.9528 | 2.9528 | 1 |
| jvm | C | rss_open_mib | 117.402 | 117.402 | 117.402 | 1 |
| jvm | C | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | C | dupacc_us | 7529 | 7529 | 7529 | 1 |
| jvm | C | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | C | peak_rss_mib | 219.305 | 219.305 | 219.305 | 1 |
| jvm | D | open_s | 0.587087 | 0.587087 | 0.587087 | 1 |
| jvm | D | query_s | 4.71113 | 4.71113 | 4.71113 | 1 |
| jvm | D | wall_s | 7.36557 | 7.36557 | 7.36557 | 1 |
| jvm | D | rss_open_mib | 114.586 | 114.586 | 114.586 | 1 |
| jvm | D | db_bytes | 2.0329e+06 | 2.0329e+06 | 2.0329e+06 | 1 |
| jvm | D | idx_bytes | 0 | 0 | 0 | 1 |
| jvm | D | dupacc_us | 1305.95 | 1305.95 | 1305.95 | 1 |
| jvm | D | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | D | peak_rss_mib | 370.242 | 370.242 | 370.242 | 1 |
| jvm | E | open_s | 0.59851 | 0.59851 | 0.59851 | 1 |
| jvm | E | query_s | 1.22575 | 1.22575 | 1.22575 | 1 |
| jvm | E | wall_s | 2.99771 | 2.99771 | 2.99771 | 1 |
| jvm | E | rss_open_mib | 117.277 | 117.277 | 117.277 | 1 |
| jvm | E | db_bytes | 4.19639e+06 | 4.19639e+06 | 4.19639e+06 | 1 |
| jvm | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| jvm | E | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | E | peak_rss_mib | 273.816 | 273.816 | 273.816 | 1 |
| jvm | F | open_s | 0.606481 | 0.606481 | 0.606481 | 1 |
| jvm | F | query_s | 1.08693 | 1.08693 | 1.08693 | 1 |
| jvm | F | wall_s | 2.97177 | 2.97177 | 2.97177 | 1 |
| jvm | F | rss_open_mib | 116.465 | 116.465 | 116.465 | 1 |
| jvm | F | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | F | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | F | peak_rss_mib | 205.57 | 205.57 | 205.57 | 1 |
| jvm | Z | open_s | 0.64808 | 0.64808 | 0.64808 | 1 |
| jvm | Z | query_s | 1.07554 | 1.07554 | 1.07554 | 1 |
| jvm | Z | wall_s | 2.87866 | 2.87866 | 2.87866 | 1 |
| jvm | Z | rss_open_mib | 117.746 | 117.746 | 117.746 | 1 |
| jvm | Z | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | Z | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | Z | peak_rss_mib | 245.191 | 245.191 | 245.191 | 1 |
| native | A | open_s | 0.01077 | 0.01077 | 0.01077 | 1 |
| native | A | query_s | 0.293224 | 0.293224 | 0.293224 | 1 |
| native | A | wall_s | 0.499318 | 0.499318 | 0.499318 | 1 |
| native | A | rss_open_mib | 67.0781 | 67.0781 | 67.0781 | 1 |
| native | A | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| native | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | A | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | A | peak_rss_mib | 150.34 | 150.34 | 150.34 | 1 |
| native | B | open_s | 0.0101505 | 0.0101505 | 0.0101505 | 1 |
| native | B | query_s | 0.493237 | 0.493237 | 0.493237 | 1 |
| native | B | wall_s | 0.848312 | 0.848312 | 0.848312 | 1 |
| native | B | rss_open_mib | 66.1367 | 66.1367 | 66.1367 | 1 |
| native | B | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| native | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | B | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | B | peak_rss_mib | 138.941 | 138.941 | 138.941 | 1 |
| native | C | open_s | 0.011942 | 0.011942 | 0.011942 | 1 |
| native | C | query_s | 0.316758 | 0.316758 | 0.316758 | 1 |
| native | C | wall_s | 0.525459 | 0.525459 | 0.525459 | 1 |
| native | C | rss_open_mib | 66.9883 | 66.9883 | 66.9883 | 1 |
| native | C | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| native | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | C | dupacc_us | 1027.24 | 1027.24 | 1027.24 | 1 |
| native | C | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | C | peak_rss_mib | 165.465 | 165.465 | 165.465 | 1 |
| native | D | open_s | 0.0132898 | 0.0132898 | 0.0132898 | 1 |
| native | D | query_s | 4.56521 | 4.56521 | 4.56521 | 1 |
| native | D | wall_s | 6.2424 | 6.2424 | 6.2424 | 1 |
| native | D | rss_open_mib | 65.625 | 65.625 | 65.625 | 1 |
| native | D | db_bytes | 2.0329e+06 | 2.0329e+06 | 2.0329e+06 | 1 |
| native | D | idx_bytes | 0 | 0 | 0 | 1 |
| native | D | dupacc_us | 78.3645 | 78.3645 | 78.3645 | 1 |
| native | D | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | D | peak_rss_mib | 133.25 | 133.25 | 133.25 | 1 |
| native | E | open_s | 0.0128905 | 0.0128905 | 0.0128905 | 1 |
| native | E | query_s | 0.30539 | 0.30539 | 0.30539 | 1 |
| native | E | wall_s | 0.528052 | 0.528052 | 0.528052 | 1 |
| native | E | rss_open_mib | 68.3672 | 68.3672 | 68.3672 | 1 |
| native | E | db_bytes | 4.19639e+06 | 4.19639e+06 | 4.19639e+06 | 1 |
| native | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| native | E | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | E | peak_rss_mib | 152.188 | 152.188 | 152.188 | 1 |
| native | F | open_s | 0.0102409 | 0.0102409 | 0.0102409 | 1 |
| native | F | query_s | 0.496785 | 0.496785 | 0.496785 | 1 |
| native | F | wall_s | 0.861601 | 0.861601 | 0.861601 | 1 |
| native | F | rss_open_mib | 66.0273 | 66.0273 | 66.0273 | 1 |
| native | F | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| native | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | F | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | F | peak_rss_mib | 138.582 | 138.582 | 138.582 | 1 |
| native | Z | open_s | 0.0123851 | 0.0123851 | 0.0123851 | 1 |
| native | Z | query_s | 0.29083 | 0.29083 | 0.29083 | 1 |
| native | Z | wall_s | 0.503714 | 0.503714 | 0.503714 | 1 |
| native | Z | rss_open_mib | 67.0234 | 67.0234 | 67.0234 | 1 |
| native | Z | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| native | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | Z | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | Z | peak_rss_mib | 149.785 | 149.785 | 149.785 | 1 |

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

WEAK: 258 weak cell(s): jvm B dup_us: 1 clean pairs (need 10); jvm E dup_us: 1 clean pairs (need 10); jvm F dup_us: 1 clean pairs (need 10); jvm Z dup_us: 1 clean pairs (need 10); jvm Z dup_us: A/A control not clean (CI [None, None] neither contains 1.00 nor lies inside 0.97..1.03); jvm B exists_int_us: 1 clean pairs (need 10); jvm C exists_int_us: 1 clean pairs (need 10); jvm D exists_int_us: 1 clean pairs (need 10); jvm E exists_int_us: 1 clean pairs (need 10); jvm F exists_int_us: 1 clean pairs (need 10) ...
