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
| first | 0.203 [0.172, 0.347] W | 1.170 [1.087, 1.230] W | 1.311 [1.289, 1.335] J |
| count | - | - | - |
| to_json_list | 0.171 [0.152, 0.204] W | 0.868 [0.858, 0.897] N | 0.995 [0.987, 1.005] = |
| iter_json_batches | 0.264 [0.251, 0.282] W | 0.962 [0.943, 0.971] N | 1.021 [1.013, 1.034] J |
| to_columns | 0.600 [0.543, 0.640] W | 1.912 [1.653, 2.137] W | 2.519 [2.481, 2.604] J |
| to_arrow | 0.808 [0.629, 0.963] W | 2.899 [2.809, 3.096] J | 3.356 [3.289, 3.436] J |
| to_dataframe | 0.878 [0.729, 1.016] W | 2.203 [2.151, 2.398] W | 2.232 [2.193, 2.278] J |
| to_polars | 1.326 [1.170, 1.429] W | 3.322 [3.106, 3.704] W | 3.300 [3.175, 3.436] J |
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
| first | 0.75 | 3.60 | 0.57 | 0.48 | 0.57 | 0.44 |
| count | - | - | - |
| to_json_list | 2.33 | 13.40 | 176.29 | 201.83 | 1746.68 | 1751.15 |
| iter_json_batches | 1.84 | 6.98 | 167.44 | 175.46 | 1674.80 | 1632.28 |
| to_columns | 2.49 | 4.15 | 241.42 | 129.05 | 2464.02 | 979.68 |
| to_arrow | 2.39 | 3.27 | 221.68 | 76.80 | 2261.21 | 675.97 |
| to_dataframe | 2.54 | 3.05 | 216.65 | 97.00 | 2201.20 | 985.90 |
| to_polars | 2.59 | 1.99 | 220.18 | 65.25 | 2259.70 | 688.71 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 0.808 [0.792, 0.814] (19 clean pairs; native 673.5, JVM 835.8) reported only
- timed_phase_s: native / JVM 0.980 [0.965, 0.988] (19 clean pairs; native 26.6, JVM 27.23) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_json_batches 167 ms | iter_json_batches 175 ms | to_dataframe 217 ms | to_polars 65 ms |
| 1M | iter_json_batches 1675 ms | iter_json_batches 1632 ms | to_dataframe 2201 ms | to_arrow 676 ms |

## wide: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.727 [1.555, 1.789] W | 12.048 [10.101, 12.346] W | 12.987 [11.236, 12.987] W |
| count | - | - | - |
| to_json_list | 0.519 [0.455, 0.567] W | 0.972 [0.943, 1.011] = | 1.060 [1.046, 1.091] J |
| iter_json_batches | 0.831 [0.823, 0.859] N | 1.042 [1.015, 1.070] J | 1.072 [1.022, 1.099] J |
| to_columns | 1.661 [1.443, 1.805] W | 2.632 [2.193, 2.732] W | 3.344 [3.115, 3.460] W |
| to_arrow | 2.066 [1.905, 2.703] W | 3.300 [2.865, 3.356] W | 3.906 [3.690, 4.049] J |
| to_dataframe | 1.901 [1.786, 1.923] J | 1.980 [1.845, 2.079] W | 2.198 [2.045, 2.212] J |
| to_polars | 2.193 [2.119, 2.584] W | 3.135 [2.907, 3.300] W | 3.831 [3.584, 3.984] W |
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
| first | 7.40 | 4.41 | 6.80 | 0.57 | 6.89 | 0.54 |
| count | - | - | - |
| to_json_list | 25.70 | 49.44 | 2809.11 | 2877.66 | 28207 | 26329 |
| iter_json_batches | 26.25 | 31.51 | 2713.97 | 2616.76 | 26975 | 25059 |
| to_columns | 34.43 | 21.24 | 4492.80 | 1675.85 | 50467 | 15201 |
| to_arrow | 32.55 | 16.00 | 4178.99 | 1300.95 | 43589 | 11250 |
| to_dataframe | 30.83 | 16.19 | 3433.82 | 1748.53 | 34801 | 15953 |
| to_polars | 33.06 | 14.17 | 4195.03 | 1396.42 | 43712 | 11438 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 0.962 [0.932, 1.093] (15 clean pairs; native 4693, JVM 4840) reported only
- timed_phase_s: native / JVM 1.908 [1.848, 1.942] (15 clean pairs; native 253.9, JVM 132.6) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_json_batches 2714 ms | iter_json_batches 2617 ms | to_dataframe 3434 ms | to_arrow 1301 ms |
| 1M | iter_json_batches 26975 ms | iter_json_batches 25059 ms | to_dataframe 34801 ms | to_arrow 11250 ms |

## vec128: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 0.445 [0.419, 1.181] W | 3.215 [2.809, 3.300] W | 3.584 [3.413, 3.690] J |
| count | - | - | - |
| to_json_list | 0.088 [0.085, 0.091] N | 0.225 [0.223, 0.228] N | 0.201 [0.195, 0.212] N |
| iter_json_batches | 0.120 [0.115, 0.145] W | 0.245 [0.240, 0.248] N | 0.296 [0.292, 0.300] N |
| to_columns | 3.663 [3.546, 4.184] W | 7.752 [7.407, 7.937] J | 15.625 [14.706, 16.129] J |
| to_arrow | 2.304 [1.866, 2.857] W | 5.814 [5.495, 6.711] W | 12.346 [11.765, 12.821] J |
| to_dataframe | 1.965 [1.590, 2.331] W | 4.167 [3.690, 4.762] W | 7.407 [7.143, 7.519] J |
| to_polars | 3.436 [2.710, 3.788] W | 6.289 [5.747, 7.143] W | 10.638 [10.000, 11.236] W |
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
| first | 1.88 | 3.91 | 1.64 | 0.53 | 1.78 | 0.50 |
| count | - | - | - |
| to_json_list | 4.89 | 55.86 | 976.89 | 4305.68 | 13396 | 66537 |
| iter_json_batches | 5.66 | 48.15 | 795.70 | 3254.75 | 8827.32 | 29650 |
| to_columns | 17.23 | 4.72 | 2274.51 | 290.53 | 26061 | 1693.77 |
| to_arrow | 8.10 | 3.52 | 1346.05 | 226.61 | 16553 | 1361.36 |
| to_dataframe | 6.25 | 2.91 | 1059.73 | 259.02 | 13346 | 1818.14 |
| to_polars | 9.01 | 2.59 | 1368.23 | 224.44 | 16477 | 1573.04 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 1.639 [1.447, 1.786] (16 clean pairs; native 7767, JVM 4935) reported only
- timed_phase_s: native / JVM 0.921 [0.903, 0.942] (16 clean pairs; native 119.2, JVM 129.8) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_json_batches 796 ms | iter_json_batches 3255 ms | to_dataframe 1060 ms | to_polars 224 ms |
| 1M | iter_json_batches 8827 ms | iter_json_batches 29650 ms | to_dataframe 13346 ms | to_arrow 1361 ms |

## vec768: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 1.724 [1.534, 3.968] W | 9.259 [8.929, 9.524] J | 9.434 [9.174, 9.524] J |
| count | - | - | - |
| to_json_list | 0.113 [0.107, 0.115] N | - | - |
| iter_json_batches | 0.144 [0.142, 0.154] N | - | - |
| to_columns | 6.135 [3.106, 7.194] W | - | - |
| to_arrow | 3.788 [3.401, 4.695] W | - | - |
| to_dataframe | 2.941 [2.353, 3.106] W | - | - |
| to_polars | 4.673 [3.559, 6.369] W | - | - |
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
| first | 7.12 | 3.96 | 5.40 | 0.58 | 5.38 | 0.57 |
| count | - | - | - |
| to_json_list | 23.91 | 215.44 | - | - |
| iter_json_batches | 28.25 | 190.65 | - | - |
| to_columns | 83.00 | 14.02 | - | - |
| to_arrow | 36.63 | 9.23 | - | - |
| to_dataframe | 23.51 | 7.84 | - | - |
| to_polars | 35.19 | 6.74 | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

- peak_rss_mib: native / JVM 0.670 [0.645, 0.689] (19 clean pairs; native 465.3, JVM 695.4) reported only
- timed_phase_s: native / JVM 0.794 [0.736, 0.831] (19 clean pairs; native 2.849, JVM 3.624) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | - | - |
| 1M | - | - | - | - |

## Summary of the gating figures (100k and 1M)

native faster 6, JVM faster 19, no difference 2, weak 17.

Outliers (non-weak gating figures where one wheel is more than 1.5x slower):

- narrow to_arrow_100k: native / JVM 2.90 [2.81, 3.10]
- narrow to_arrow_1M: native / JVM 3.36 [3.29, 3.44]
- narrow to_columns_1M: native / JVM 2.52 [2.48, 2.60]
- narrow to_dataframe_1M: native / JVM 2.23 [2.19, 2.28]
- narrow to_polars_1M: native / JVM 3.30 [3.17, 3.44]
- vec128 first_1M: native / JVM 3.58 [3.41, 3.69]
- vec128 iter_json_batches_100k: native / JVM 0.24 [0.24, 0.25]
- vec128 iter_json_batches_1M: native / JVM 0.30 [0.29, 0.30]
- vec128 to_arrow_1M: native / JVM 12.35 [11.76, 12.82]
- vec128 to_columns_100k: native / JVM 7.75 [7.41, 7.94]
- vec128 to_columns_1M: native / JVM 15.62 [14.71, 16.13]
- vec128 to_dataframe_1M: native / JVM 7.41 [7.14, 7.52]
- vec128 to_json_list_100k: native / JVM 0.23 [0.22, 0.23]
- vec128 to_json_list_1M: native / JVM 0.20 [0.20, 0.21]
- vec768 first_100k: native / JVM 9.26 [8.93, 9.52]
- vec768 first_1M: native / JVM 9.43 [9.17, 9.52]
- wide to_arrow_1M: native / JVM 3.91 [3.69, 4.05]
- wide to_dataframe_1M: native / JVM 2.20 [2.04, 2.21]

Errors (a path that no run of one wheel produced):

- none

Digest findings (decoded rows differ between the wheels):

- vec128: decoded rows of to_json_list differ between the wheels (native ['6ac3f92120fb4c58'], JVM ['f0300228e0018030'])
- vec768: decoded rows of to_json_list differ between the wheels (native ['d6e1eae36a9f5044'], JVM ['ed7c45c661163a25'])

**Result: WEAK (17 item(s); first: narrow first_100k: CI [0.813, 0.92] wider than 0.10 x median; narrow to_columns_100k: CI [0.468, 0.605] wider than 0.10 x median; narrow to_dataframe_100k: CI [0.417, 0.465] wider than 0.10 x median; narrow to_polars_100k: CI [0.27, 0.322] wider than 0.10 x median; wide first_100k: CI [0.081, 0.099] wider than 0.10 x median; wide first_1M: CI [0.077, 0.089] wider than 0.10 x median), not reportable until rerun.**
WEAK 17
