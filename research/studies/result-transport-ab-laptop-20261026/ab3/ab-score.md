# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457)

Kept runs: 252 (rounds 0..20); ab.py --noise, ABBA, round 0 dropped. Cells: native / JVM median ratio [95% CI] and the verdict (N native faster, J JVM faster, = no difference, W weak); < 1 = native faster. Gating figures: 100k and 1M rows; 1k is reported only (marked r).


## narrow: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.213 [0.189, 0.538] W | 1.054 [1.014, 1.160] W | 1.245 [1.232, 1.269] J |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 0.349 [0.302, 0.454] W | 2.008 [1.887, 2.092] W | 2.747 [2.688, 2.755] J |
| to_arrow | 0.576 [0.525, 0.591] W | 2.857 [2.732, 2.924] J | 3.067 [2.950, 3.226] J |
| to_dataframe | 0.672 [0.575, 0.739] W | 2.336 [2.101, 2.639] W | 2.237 [2.212, 2.299] J |
| to_polars | 0.925 [0.803, 1.138] W | 3.623 [3.145, 3.690] W | 3.460 [3.344, 3.484] J |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### narrow: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.76 | 3.46 | 0.60 | 0.56 | 0.57 | 0.46 |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 3.02 | 8.74 | 258.50 | 130.04 | 2620.74 | 958.58 |
| to_arrow | 2.41 | 4.18 | 223.21 | 79.11 | 2259.76 | 732.58 |
| to_dataframe | 2.57 | 4.05 | 218.84 | 93.96 | 2191.69 | 984.14 |
| to_polars | 2.63 | 3.16 | 221.60 | 61.30 | 2267.44 | 667.09 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 0.730 [0.723, 0.765] (15 clean pairs; native 669.9, JVM 924.1) reported only
- timed_phase_s: native / JVM 0.935 [0.910, 0.941] (15 clean pairs; native 13.59, JVM 14.58) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | to_dataframe 219 ms | to_polars 61 ms |
| 1M | - | - | to_dataframe 2192 ms | to_polars 667 ms |

## wide: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.709 [1.468, 1.880] W | 11.494 [11.236, 11.494] J | 12.346 [10.417, 12.821] W |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 0.785 [0.719, 1.093] W | 2.132 [1.953, 2.288] W | 2.825 [2.755, 2.915] J |
| to_arrow | 2.041 [1.698, 2.083] W | 3.067 [2.747, 3.106] W | 3.610 [3.390, 3.774] W |
| to_dataframe | 1.511 [1.499, 1.792] W | 1.721 [1.672, 2.008] W | 2.083 [1.980, 2.114] J |
| to_polars | 2.404 [1.976, 2.494] W | 3.215 [2.725, 3.610] W | 3.663 [3.571, 3.745] J |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### wide: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 7.41 | 4.07 | 6.78 | 0.59 | 6.89 | 0.58 |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 34.67 | 44.95 | 4835.84 | 2265.81 | 53007 | 18445 |
| to_arrow | 32.72 | 16.46 | 4358.60 | 1401.35 | 45007 | 12445 |
| to_dataframe | 30.61 | 20.27 | 3440.47 | 2003.94 | 35236 | 17258 |
| to_polars | 32.89 | 13.86 | 4317.98 | 1340.06 | 45014 | 12325 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 1.202 [0.855, 1.337] (11 clean pairs; native 4692, JVM 3831) reported only
- timed_phase_s: native / JVM 2.577 [2.433, 2.604] (11 clean pairs; native 197.8, JVM 77.98) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | to_dataframe 3440 ms | to_polars 1340 ms |
| 1M | - | - | to_dataframe 35236 ms | to_polars 12325 ms |

## vec128: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.494 [0.440, 1.110] W | 2.778 [2.012, 3.115] W | 3.311 [3.145, 3.521] W |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 1.261 [0.824, 1.639] W | 7.519 [6.623, 9.259] W | 10.870 [10.309, 12.346] W |
| to_arrow | 0.983 [0.896, 1.351] W | 6.098 [5.376, 7.092] W | 12.821 [11.111, 14.286] W |
| to_dataframe | 0.995 [0.864, 1.068] W | 4.310 [3.571, 4.878] W | 8.065 [7.299, 8.475] W |
| to_polars | 2.114 [1.927, 2.421] W | 6.452 [5.155, 8.547] W | 11.765 [10.638, 12.658] W |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### vec128: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.90 | 2.16 | 1.66 | 0.58 | 1.73 | 0.51 |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 17.27 | 17.69 | 2423.69 | 302.92 | 27168 | 2456.67 |
| to_arrow | 8.13 | 7.49 | 1353.33 | 204.24 | 17122 | 1403.30 |
| to_dataframe | 6.28 | 6.44 | 1055.47 | 234.44 | 13646 | 1733.90 |
| to_polars | 8.99 | 3.99 | 1359.59 | 195.19 | 16911 | 1444.06 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 1.825 [1.681, 1.957] (10 clean pairs; native 7754, JVM 4095) reported only
- timed_phase_s: native / JVM 4.367 [3.968, 4.545] (10 clean pairs; native 92.27, JVM 21.94) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | to_dataframe 1055 ms | to_polars 195 ms |
| 1M | - | - | to_dataframe 13646 ms | to_arrow 1403 ms |

## vec768: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 2.062 [1.580, 4.184] W | 8.547 [8.264, 8.850] J | 9.174 [9.009, 9.434] J |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 2.924 [2.469, 3.279] W | - | - |
| to_arrow | 2.469 [2.193, 2.667] W | - | - |
| to_dataframe | 1.901 [1.524, 2.421] W | - | - |
| to_polars | 3.448 [2.865, 4.255] W | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### vec768: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 7.21 | 3.65 | 5.42 | 0.64 | 5.46 | 0.60 |
| count | - | - | - |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | 83.55 | 31.33 | - | - |
| to_arrow | 36.74 | 14.96 | - | - |
| to_dataframe | 23.46 | 12.02 | - | - |
| to_polars | 35.01 | 9.59 | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 0.635 [0.598, 0.717] (17 clean pairs; native 475.1, JVM 723.5) reported only
- timed_phase_s: native / JVM 1.189 [1.074, 1.236] (17 clean pairs; native 2.345, JVM 2.049) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | - | - |
| 1M | - | - | - | - |

## Summary of the gating figures (100k and 1M)

native faster 0, JVM faster 12, no difference 0, weak 20.

Outliers (non-weak gating figures where one wheel is more than 1.5x slower):

- narrow to_arrow_100k: native / JVM 2.86 [2.73, 2.92]
- narrow to_arrow_1M: native / JVM 3.07 [2.95, 3.23]
- narrow to_columns_1M: native / JVM 2.75 [2.69, 2.75]
- narrow to_dataframe_1M: native / JVM 2.24 [2.21, 2.30]
- narrow to_polars_1M: native / JVM 3.46 [3.34, 3.48]
- vec768 first_100k: native / JVM 8.55 [8.26, 8.85]
- vec768 first_1M: native / JVM 9.17 [9.01, 9.43]
- wide first_100k: native / JVM 11.49 [11.24, 11.49]
- wide to_columns_1M: native / JVM 2.82 [2.75, 2.92]
- wide to_dataframe_1M: native / JVM 2.08 [1.98, 2.11]
- wide to_polars_1M: native / JVM 3.66 [3.57, 3.75]

Errors (a path that no run of one wheel produced):

- none

Digest findings (decoded rows differ between the wheels):

- vec128: decoded rows of to_json_list differ between the wheels (native ['6ac3f92120fb4c58'], JVM ['f0300228e0018030'])
- vec768: decoded rows of to_json_list differ between the wheels (native ['d6e1eae36a9f5044'], JVM ['ed7c45c661163a25'])

**Result: WEAK (20 item(s); first: narrow first_100k: CI [0.862, 0.986] wider than 0.10 x median; narrow to_columns_100k: CI [0.478, 0.53] wider than 0.10 x median; narrow to_dataframe_100k: CI [0.379, 0.476] wider than 0.10 x median; narrow to_polars_100k: CI [0.271, 0.318] wider than 0.10 x median; wide first_1M: CI [0.078, 0.096] wider than 0.10 x median; wide to_arrow_100k: CI [0.322, 0.364] wider than 0.10 x median), not reportable until rerun.**
WEAK 20
