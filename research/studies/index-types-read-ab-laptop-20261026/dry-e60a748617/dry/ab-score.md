# ab.py score: what the index types buy at read time (template databases, one process per run), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE LSM), < 1 means the compared arm is faster (per-query mean, microseconds) or smaller (peak RSS). Z rows are the A/A control (A again). Cell text: median ratio [95% CI] verdict (clean pairs).

## jvm wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 741.1 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 590.2 | - | - | - | - | - | - |
| grp_count_us | 1237 | - | - | - | - | - | - |
| grp_eq_us | 917.2 | - | - | - | - | - | - |
| in_int_us | 1.307e+04 | - | - | - | - | - | - |
| in_str_us | 1.528e+04 | - | - | - | - | - | - |
| ins_new_us | 7265 | - | - | - | - | - | - |
| like_str_us | 2186 | - | - | - | - | - | - |
| miss_int_lbk_us | 15.23 | - | - | - | - | - | - |
| miss_int_sql_us | 101.5 | - | - | - | - | - | - |
| order_asc_us | 1.208e+04 | - | - | - | - | - | - |
| order_desc_us | 965.6 | - | - | - | - | - | - |
| pt_int_lbk_us | 81.16 | - | - | - | - | - | - |
| pt_int_sql_us | 299.4 | - | - | - | - | - | - |
| pt_str_lbk_us | 36.56 | - | - | - | - | - | - |
| pt_str_sql_us | 111.8 | - | - | - | - | - | - |
| range_int_us | 6170 | - | - | - | - | - | - |
| range_str_us | 791 | - | - | - | - | - | - |
| peak_rss_mib | 241.3 | - | - | - | - | - | - |

## native wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)

| figure | A level (us; MiB for peak_rss_mib) | B UNIQUE_HASH | C NOTUNIQUE | D no index | E UNIQUE after load | F UNIQUE_HASH after load | Z A/A |
|---|---|---|---|---|---|---|---|
| dup_us | 89.75 | - | - | - | - | - | - |
| dupacc_us | - | - | - | - | - | - | - |
| exists_int_us | 65.89 | - | - | - | - | - | - |
| grp_count_us | 74.92 | - | - | - | - | - | - |
| grp_eq_us | 101.7 | - | - | - | - | - | - |
| in_int_us | 7712 | - | - | - | - | - | - |
| in_str_us | 9016 | - | - | - | - | - | - |
| ins_new_us | 889.7 | - | - | - | - | - | - |
| like_str_us | 583.9 | - | - | - | - | - | - |
| miss_int_lbk_us | 33.22 | - | - | - | - | - | - |
| miss_int_sql_us | 18.73 | - | - | - | - | - | - |
| order_asc_us | 7632 | - | - | - | - | - | - |
| order_desc_us | 456.5 | - | - | - | - | - | - |
| pt_int_lbk_us | 69.17 | - | - | - | - | - | - |
| pt_int_sql_us | 36.54 | - | - | - | - | - | - |
| pt_str_lbk_us | 61.44 | - | - | - | - | - | - |
| pt_str_sql_us | 29.25 | - | - | - | - | - | - |
| range_int_us | 5235 | - | - | - | - | - | - |
| range_str_us | 505.7 | - | - | - | - | - | - |
| peak_rss_mib | 150.7 | - | - | - | - | - | - |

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
| native | D no index | 0 | 0 | 0 | 17 |
| native | E UNIQUE after load | 0 | 0 | 0 | 18 |
| native | F UNIQUE_HASH after load | 0 | 0 | 0 | 18 |
| native | Z A/A | 0 | 0 | 0 | 18 |

## Levels per arm (median over kept rounds >= 1 [min, max], runs)

| wheel | arm | figure | median | min | max | runs |
|---|---|---|---|---|---|---|
| jvm | A | open_s | 0.575625 | 0.575625 | 0.575625 | 1 |
| jvm | A | query_s | 1.02702 | 1.02702 | 1.02702 | 1 |
| jvm | A | wall_s | 2.75977 | 2.75977 | 2.75977 | 1 |
| jvm | A | rss_open_mib | 116.035 | 116.035 | 116.035 | 1 |
| jvm | A | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | A | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | A | peak_rss_mib | 241.328 | 241.328 | 241.328 | 1 |
| jvm | B | open_s | 0.568725 | 0.568725 | 0.568725 | 1 |
| jvm | B | query_s | 0.996903 | 0.996903 | 0.996903 | 1 |
| jvm | B | wall_s | 2.83554 | 2.83554 | 2.83554 | 1 |
| jvm | B | rss_open_mib | 115.414 | 115.414 | 115.414 | 1 |
| jvm | B | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | B | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | B | peak_rss_mib | 279.645 | 279.645 | 279.645 | 1 |
| jvm | C | open_s | 0.610462 | 0.610462 | 0.610462 | 1 |
| jvm | C | query_s | 1.08592 | 1.08592 | 1.08592 | 1 |
| jvm | C | wall_s | 2.86665 | 2.86665 | 2.86665 | 1 |
| jvm | C | rss_open_mib | 117.926 | 117.926 | 117.926 | 1 |
| jvm | C | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | C | dupacc_us | 2094.66 | 2094.66 | 2094.66 | 1 |
| jvm | C | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | C | peak_rss_mib | 209.949 | 209.949 | 209.949 | 1 |
| jvm | D | open_s | 0.589786 | 0.589786 | 0.589786 | 1 |
| jvm | D | query_s | 4.57869 | 4.57869 | 4.57869 | 1 |
| jvm | D | wall_s | 7.1555 | 7.1555 | 7.1555 | 1 |
| jvm | D | rss_open_mib | 116.199 | 116.199 | 116.199 | 1 |
| jvm | D | db_bytes | 2.0329e+06 | 2.0329e+06 | 2.0329e+06 | 1 |
| jvm | D | idx_bytes | 0 | 0 | 0 | 1 |
| jvm | D | dupacc_us | 1234.62 | 1234.62 | 1234.62 | 1 |
| jvm | D | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | D | peak_rss_mib | 440.523 | 440.523 | 440.523 | 1 |
| jvm | E | open_s | 0.61949 | 0.61949 | 0.61949 | 1 |
| jvm | E | query_s | 1.15024 | 1.15024 | 1.15024 | 1 |
| jvm | E | wall_s | 2.84975 | 2.84975 | 2.84975 | 1 |
| jvm | E | rss_open_mib | 115.797 | 115.797 | 115.797 | 1 |
| jvm | E | db_bytes | 4.19639e+06 | 4.19639e+06 | 4.19639e+06 | 1 |
| jvm | E | idx_bytes | 2.16269e+06 | 2.16269e+06 | 2.16269e+06 | 1 |
| jvm | E | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | E | peak_rss_mib | 257.234 | 257.234 | 257.234 | 1 |
| jvm | F | open_s | 0.597728 | 0.597728 | 0.597728 | 1 |
| jvm | F | query_s | 1.2204 | 1.2204 | 1.2204 | 1 |
| jvm | F | wall_s | 3.19454 | 3.19454 | 3.19454 | 1 |
| jvm | F | rss_open_mib | 115.5 | 115.5 | 115.5 | 1 |
| jvm | F | db_bytes | 3.12711e+06 | 3.12711e+06 | 3.12711e+06 | 1 |
| jvm | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| jvm | F | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | F | peak_rss_mib | 264.84 | 264.84 | 264.84 | 1 |
| jvm | Z | open_s | 0.588393 | 0.588393 | 0.588393 | 1 |
| jvm | Z | query_s | 1.06468 | 1.06468 | 1.06468 | 1 |
| jvm | Z | wall_s | 2.92534 | 2.92534 | 2.92534 | 1 |
| jvm | Z | rss_open_mib | 116.918 | 116.918 | 116.918 | 1 |
| jvm | Z | db_bytes | 3.08207e+06 | 3.08207e+06 | 3.08207e+06 | 1 |
| jvm | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| jvm | Z | jvm_heap_max_mib | 2048 | 2048 | 2048 | 1 |
| jvm | Z | peak_rss_mib | 247.695 | 247.695 | 247.695 | 1 |
| native | A | open_s | 0.0120684 | 0.0120684 | 0.0120684 | 1 |
| native | A | query_s | 0.334507 | 0.334507 | 0.334507 | 1 |
| native | A | wall_s | 0.546572 | 0.546572 | 0.546572 | 1 |
| native | A | rss_open_mib | 65.8867 | 65.8867 | 65.8867 | 1 |
| native | A | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | A | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | A | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | A | peak_rss_mib | 150.664 | 150.664 | 150.664 | 1 |
| native | B | open_s | 0.0119222 | 0.0119222 | 0.0119222 | 1 |
| native | B | query_s | 0.525685 | 0.525685 | 0.525685 | 1 |
| native | B | wall_s | 0.879616 | 0.879616 | 0.879616 | 1 |
| native | B | rss_open_mib | 64.9414 | 64.9414 | 64.9414 | 1 |
| native | B | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | B | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | B | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | B | peak_rss_mib | 139.051 | 139.051 | 139.051 | 1 |
| native | C | open_s | 0.0115474 | 0.0115474 | 0.0115474 | 1 |
| native | C | query_s | 0.359577 | 0.359577 | 0.359577 | 1 |
| native | C | wall_s | 0.578791 | 0.578791 | 0.578791 | 1 |
| native | C | rss_open_mib | 65.8203 | 65.8203 | 65.8203 | 1 |
| native | C | db_bytes | 3.08206e+06 | 3.08206e+06 | 3.08206e+06 | 1 |
| native | C | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | C | dupacc_us | 1245.21 | 1245.21 | 1245.21 | 1 |
| native | C | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | C | peak_rss_mib | 154.73 | 154.73 | 154.73 | 1 |
| native | D | open_s | 0.00977755 | 0.00977755 | 0.00977755 | 1 |
| native | D | query_s | 7.57052 | 7.57052 | 7.57052 | 1 |
| native | D | wall_s | 9.94308 | 9.94308 | 9.94308 | 1 |
| native | D | rss_open_mib | 64.5195 | 64.5195 | 64.5195 | 1 |
| native | D | db_bytes | 2.03288e+06 | 2.03288e+06 | 2.03288e+06 | 1 |
| native | D | idx_bytes | 0 | 0 | 0 | 1 |
| native | D | dupacc_us | 72.7628 | 72.7628 | 72.7628 | 1 |
| native | D | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | D | peak_rss_mib | 132.434 | 132.434 | 132.434 | 1 |
| native | E | open_s | 0.0110661 | 0.0110661 | 0.0110661 | 1 |
| native | E | query_s | 0.333888 | 0.333888 | 0.333888 | 1 |
| native | E | wall_s | 0.549262 | 0.549262 | 0.549262 | 1 |
| native | E | rss_open_mib | 65.8438 | 65.8438 | 65.8438 | 1 |
| native | E | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | E | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | E | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | E | peak_rss_mib | 150.934 | 150.934 | 150.934 | 1 |
| native | F | open_s | 0.0131975 | 0.0131975 | 0.0131975 | 1 |
| native | F | query_s | 0.525245 | 0.525245 | 0.525245 | 1 |
| native | F | wall_s | 0.881423 | 0.881423 | 0.881423 | 1 |
| native | F | rss_open_mib | 64.9102 | 64.9102 | 64.9102 | 1 |
| native | F | db_bytes | 3.12709e+06 | 3.12709e+06 | 3.12709e+06 | 1 |
| native | F | idx_bytes | 1.09363e+06 | 1.09363e+06 | 1.09363e+06 | 1 |
| native | F | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | F | peak_rss_mib | 138.922 | 138.922 | 138.922 | 1 |
| native | Z | open_s | 0.0112748 | 0.0112748 | 0.0112748 | 1 |
| native | Z | query_s | 0.333426 | 0.333426 | 0.333426 | 1 |
| native | Z | wall_s | 0.546498 | 0.546498 | 0.546498 | 1 |
| native | Z | rss_open_mib | 65.8242 | 65.8242 | 65.8242 | 1 |
| native | Z | db_bytes | 3.08205e+06 | 3.08205e+06 | 3.08205e+06 | 1 |
| native | Z | idx_bytes | 1.04858e+06 | 1.04858e+06 | 1.04858e+06 | 1 |
| native | Z | jvm_heap_max_mib | 0 | 0 | 0 | 1 |
| native | Z | peak_rss_mib | 150.555 | 150.555 | 150.555 | 1 |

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
| native | D | all ran | '' | None | pt_int_sql=0 pt_str_sql=0 grp_eq=0 in_int=0 range_int=0 order_asc=0 like_str=0 range_str=0 |
| native | E | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |
| native | F | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE_HASH | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=0 order_asc=0 like_str=0 range_str=0 |
| native | Z | all ran | "ArcadeDBError: Failed to commit transaction: com.arcadedb.exception.DuplicatedKeyExceptio | NOTUNIQUE | pt_int_sql=1 pt_str_sql=1 grp_eq=1 in_int=1 range_int=1 order_asc=1 like_str=1 range_str=1 |

WEAK: 261 weak cell(s): jvm B dup_us: 1 clean pairs (need 10); jvm E dup_us: 1 clean pairs (need 10); jvm F dup_us: 1 clean pairs (need 10); jvm Z dup_us: 0 clean pairs (need 10); jvm Z dup_us: A/A control not clean (CI [None, None] neither contains 1.00 nor lies inside 0.97..1.03); jvm B exists_int_us: 1 clean pairs (need 10); jvm C exists_int_us: 0 clean pairs (need 10); jvm D exists_int_us: 1 clean pairs (need 10); jvm E exists_int_us: 1 clean pairs (need 10); jvm F exists_int_us: 1 clean pairs (need 10) ...
