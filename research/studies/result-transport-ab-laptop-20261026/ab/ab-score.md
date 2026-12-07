# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1.dev0, e60a748617)

Kept runs: 249 (rounds 0..20); ab.py --noise, ABBA, round 0 dropped. Cells: native / JVM median ratio [95% CI] and the verdict (N native faster, J JVM faster, = no difference, W weak); < 1 = native faster. Gating figures: 100k and 1M rows; 1k is reported only (marked r).


## narrow: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | 0.225 [0.220, 0.232] N | 0.471 [0.466, 0.473] N | 0.505 [0.500, 0.511] N |
| iter_dict | 0.127 [0.123, 0.129] N | 0.138 [0.135, 0.138] N | 0.137 [0.136, 0.138] N |
| iter_dicts | 0.262 [0.253, 0.267] N | 0.296 [0.288, 0.300] N | 0.300 [0.291, 0.301] N |
| list_rs | 0.860 [0.847, 0.874] N | 0.941 [0.920, 0.974] N | 0.888 [0.880, 0.904] N |
| to_list | 1.161 [1.000, 1.208] W | 1.468 [1.445, 1.538] J | 1.506 [1.493, 1.529] J |
| first | 1.497 [1.304, 1.534] W | 1.838 [1.779, 1.873] J | 2.169 [2.105, 2.222] J |
| count | 0.803 [0.794, 0.852] N | 0.987 [0.973, 0.994] = | 0.993 [0.985, 1.013] = |
| to_json_list | 0.782 [0.726, 0.872] W | 1.957 [1.890, 2.119] W | 2.045 [1.988, 2.092] J |
| iter_json_batches | 1.495 [1.136, 1.543] W | 2.012 [1.942, 2.141] J | 2.119 [2.110, 2.141] J |
| to_columns | 1.337 [1.259, 1.471] W | 2.506 [2.347, 2.611] W | 3.077 [3.058, 3.106] J |
| to_arrow | 1.121 [1.014, 1.517] W | 3.610 [3.344, 3.817] W | 3.831 [3.759, 3.984] J |
| to_dataframe | 1.404 [1.109, 1.585] W | 2.833 [2.632, 3.077] W | 2.674 [2.660, 2.717] J |
| to_polars | 1.575 [1.370, 2.016] W | 4.292 [3.831, 4.367] W | 3.788 [3.704, 3.984] J |
| to_list_rec | 1.140 [0.903, 1.203] W | 1.835 [1.789, 1.855] J | 1.730 [1.618, 1.745] J |
| iter_get_rec | 0.534 [0.506, 0.539] N | 0.596 [0.593, 0.601] N | 0.608 [0.604, 0.616] N |

### narrow: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 3.21 | 14.45 | 248.61 | 528.32 | 2502.40 | 4963.94 |
| iter_dict | 2.73 | 21.56 | 250.12 | 1812.91 | 2447.89 | 17835 |
| iter_dicts | 2.76 | 10.50 | 252.96 | 851.93 | 2461.63 | 8200.93 |
| list_rs | 2.54 | 2.96 | 283.91 | 300.86 | 2842.58 | 3196.01 |
| to_list | 2.40 | 2.08 | 215.45 | 146.88 | 2164.71 | 1436.93 |
| first | 0.73 | 0.52 | 0.73 | 0.40 | 0.85 | 0.39 |
| count | 2.57 | 3.13 | 239.52 | 242.89 | 2372.40 | 2379.04 |
| to_json_list | 3.42 | 4.42 | 331.93 | 169.05 | 3306.99 | 1630.23 |
| iter_json_batches | 3.45 | 2.28 | 337.05 | 168.24 | 3345.80 | 1582.97 |
| to_columns | 3.03 | 2.29 | 287.96 | 114.00 | 2871.92 | 931.22 |
| to_arrow | 2.93 | 2.50 | 266.47 | 74.69 | 2666.19 | 698.78 |
| to_dataframe | 3.09 | 2.17 | 262.64 | 93.70 | 2603.17 | 970.17 |
| to_polars | 3.14 | 2.02 | 261.35 | 61.14 | 2668.03 | 708.67 |
| to_list_rec | 2.40 | 2.11 | 231.45 | 126.12 | 2343.47 | 1368.73 |
| iter_get_rec | 2.70 | 5.12 | 262.78 | 440.51 | 2650.50 | 4359.98 |

- peak_rss_mib: native / JVM 0.542 [0.513, 0.566] (19 clean pairs; native 602.4, JVM 1130) reported only
- timed_phase_s: native / JVM 0.562 [0.558, 0.567] (19 clean pairs; native 52.57, JVM 93.5) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 215 ms | to_list 147 ms | to_polars 261 ms | to_polars 61 ms |
| 1M | to_list 2165 ms | to_list 1437 ms | to_dataframe 2603 ms | to_arrow 699 ms |

## wide: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | 1.049 [0.874, 1.538] W | 2.899 [2.825, 2.924] J | 2.890 [2.809, 2.933] J |
| iter_dict | 0.264 [0.261, 0.266] N | 0.273 [0.270, 0.275] N | 0.276 [0.274, 0.278] N |
| iter_dicts | 1.098 [1.073, 1.163] J | 1.294 [1.279, 1.307] J | 1.330 [1.312, 1.339] J |
| list_rs | 3.425 [3.086, 3.472] W | 2.933 [2.874, 3.030] J | 2.809 [2.725, 2.841] J |
| to_list | 1.795 [1.658, 1.818] J | 1.531 [1.486, 1.548] J | 1.642 [1.623, 1.661] J |
| first | 16.129 [15.873, 16.667] J | 20.408 [19.608, 20.408] J | 21.277 [20.408, 21.739] J |
| count | 3.509 [3.322, 3.534] J | 3.636 [3.472, 3.663] J | 3.831 [3.663, 3.846] J |
| to_json_list | 1.366 [1.131, 1.468] W | 1.802 [1.721, 1.908] W | 1.927 [1.832, 1.965] J |
| iter_json_batches | 1.862 [1.727, 1.894] J | 1.931 [1.901, 1.969] J | 1.969 [1.890, 2.000] J |
| to_columns | 2.262 [2.132, 2.427] W | 2.849 [2.611, 3.311] W | 3.058 [2.762, 3.584] W |
| to_arrow | 3.145 [2.358, 3.367] W | 3.817 [3.546, 4.184] W | 3.788 [3.663, 4.464] W |
| to_dataframe | 2.288 [2.110, 2.564] W | 2.463 [2.342, 2.660] W | 2.299 [1.984, 2.597] W |
| to_polars | 3.257 [2.849, 3.534] W | 3.817 [3.546, 4.115] W | 3.968 [3.636, 4.444] W |
| to_list_rec | 1.653 [1.429, 1.709] W | 1.658 [1.580, 1.704] J | 1.748 [1.709, 1.776] J |
| iter_get_rec | 6.803 [6.667, 6.849] J | 7.812 [7.692, 7.937] J | 7.937 [7.874, 8.000] J |

### wide: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 36.88 | 35.07 | 3763.38 | 1291.08 | 38380 | 13206 |
| iter_dict | 37.02 | 141.40 | 3739.23 | 13671 | 37428 | 135199 |
| iter_dicts | 36.89 | 33.71 | 3747.77 | 2895.29 | 37489 | 28009 |
| list_rs | 36.19 | 10.51 | 3791.71 | 1293.91 | 37740 | 13408 |
| to_list | 36.08 | 20.29 | 3676.46 | 2431.33 | 36853 | 22397 |
| first | 9.31 | 0.58 | 9.46 | 0.47 | 9.59 | 0.46 |
| count | 36.68 | 10.46 | 3718.28 | 1016.20 | 37392 | 9720.64 |
| to_json_list | 46.48 | 34.04 | 4795.87 | 2621.66 | 48074 | 24959 |
| iter_json_batches | 46.86 | 25.06 | 4862.23 | 2509.97 | 48752 | 24665 |
| to_columns | 44.89 | 19.71 | 5528.22 | 1952.55 | 60622 | 20056 |
| to_arrow | 42.81 | 13.71 | 5301.48 | 1389.95 | 54089 | 14051 |
| to_dataframe | 40.90 | 18.60 | 4452.83 | 1803.23 | 44703 | 18520 |
| to_polars | 43.36 | 13.29 | 5232.98 | 1383.44 | 54158 | 13252 |
| to_list_rec | 34.54 | 20.99 | 3456.76 | 2088.90 | 35758 | 20453 |
| iter_get_rec | 35.38 | 5.23 | 3529.70 | 454.66 | 35619 | 4473.85 |

- peak_rss_mib: native / JVM 0.519 [0.483, 0.552] (18 clean pairs; native 2841, JVM 5617) reported only
- timed_phase_s: native / JVM 1.577 [1.541, 1.595] (18 clean pairs; native 677.8, JVM 428.1) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 3676 ms | to_list 2431 ms | to_dataframe 4453 ms | to_polars 1383 ms |
| 1M | to_list 36853 ms | to_list 22397 ms | to_dataframe 44703 ms | to_polars 13252 ms |

## vec128: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | 0.408 [0.303, 0.455] W | 1.311 [1.289, 1.348] J | 1.520 [1.508, 1.558] J |
| iter_dict | 0.274 [0.259, 0.277] N | 0.321 [0.318, 0.323] N | 0.347 [0.343, 0.350] N |
| iter_dicts | 0.469 [0.458, 0.493] N | 0.580 [0.575, 0.588] N | 0.629 [0.623, 0.631] N |
| list_rs | 1.637 [1.597, 1.789] W | 3.289 [3.236, 3.472] J | 3.817 [3.731, 3.861] J |
| to_list | 0.887 [0.868, 0.983] W | 0.976 [0.958, 1.007] = | 0.601 [0.596, 0.609] N |
| first | 3.067 [3.040, 3.472] W | 5.025 [4.808, 5.102] J | 5.236 [5.181, 5.376] J |
| count | 2.174 [2.110, 2.198] J | 2.611 [2.558, 2.625] J | 2.778 [2.762, 2.857] J |
| to_json_list | 0.693 [0.663, 0.742] W | 1.076 [1.062, 1.168] J | 0.861 [0.672, 0.875] W |
| iter_json_batches | 0.830 [0.809, 0.991] W | 1.401 [1.357, 1.433] J | 1.508 [1.325, 1.522] W |
| to_columns | 4.464 [4.065, 4.695] W | 8.696 [8.130, 9.259] W | 15.385 [14.286, 15.873] W |
| to_arrow | 2.577 [2.392, 3.333] W | 7.874 [6.993, 8.333] W | 13.158 [12.658, 13.699] J |
| to_dataframe | 2.591 [2.101, 2.786] W | 5.051 [4.505, 5.155] W | 8.197 [7.937, 8.264] J |
| to_polars | 4.274 [3.584, 4.505] W | 8.264 [6.579, 8.929] W | 11.765 [11.494, 12.048] J |
| to_list_rec | 0.977 [0.951, 1.025] = | 1.048 [1.006, 1.078] J | 0.794 [0.754, 0.810] N |
| iter_get_rec | 1.466 [1.462, 1.495] J | 1.757 [1.739, 1.792] J | 1.828 [1.818, 1.838] J |

### vec128: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 7.09 | 17.86 | 740.23 | 568.48 | 8509.79 | 5577.69 |
| iter_dict | 7.31 | 27.14 | 734.09 | 2283.83 | 7771.38 | 22441 |
| iter_dicts | 7.43 | 15.85 | 738.02 | 1273.00 | 7697.38 | 12298 |
| list_rs | 6.21 | 3.81 | 1151.52 | 348.24 | 13957 | 3658.24 |
| to_list | 5.87 | 6.68 | 1013.23 | 1035.05 | 12740 | 21237 |
| first | 1.86 | 0.60 | 2.18 | 0.43 | 2.25 | 0.43 |
| count | 7.13 | 3.28 | 720.53 | 277.83 | 7432.08 | 2662.07 |
| to_json_list | 29.32 | 43.21 | 4043.65 | 3675.33 | 42849 | 50239 |
| iter_json_batches | 30.07 | 36.31 | 4143.29 | 2941.41 | 43956 | 29514 |
| to_columns | 18.28 | 4.14 | 2343.61 | 270.96 | 26462 | 1733.97 |
| to_arrow | 9.23 | 3.59 | 1412.03 | 178.46 | 17486 | 1331.21 |
| to_dataframe | 7.03 | 2.71 | 1119.26 | 227.61 | 14091 | 1728.22 |
| to_polars | 9.90 | 2.28 | 1423.25 | 172.18 | 17393 | 1472.10 |
| to_list_rec | 6.17 | 6.26 | 1001.86 | 953.25 | 12684 | 16042 |
| iter_get_rec | 7.52 | 5.11 | 780.71 | 444.15 | 8055.07 | 4396.56 |

- peak_rss_mib: native / JVM 0.639 [0.587, 0.711] (19 clean pairs; native 3945, JVM 6236) reported only
- timed_phase_s: native / JVM 1.311 [1.250, 1.328] (19 clean pairs; native 295.6, JVM 226.6) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_dicts 738 ms | to_list 1035 ms | to_dataframe 1119 ms | to_polars 172 ms |
| 1M | iter_dicts 7697 ms | iter_dicts 12298 ms | to_dataframe 14091 ms | to_arrow 1331 ms |

## vec768: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | 1.645 [1.562, 1.706] J | 5.025 [4.902, 5.128] J | 5.587 [5.495, 5.682] J |
| iter_dict | 0.808 [0.764, 0.837] N | 0.956 [0.949, 0.968] N | - |
| iter_dicts | 1.209 [1.127, 1.244] W | 1.433 [1.420, 1.447] J | - |
| list_rs | 6.452 [6.250, 6.536] J | 8.850 [8.696, 9.009] J | - |
| to_list | 1.200 [1.174, 1.271] J | 0.532 [0.524, 0.539] N | - |
| first | 9.804 [9.524, 9.901] J | 13.158 [12.821, 13.333] J | 13.333 [11.905, 13.699] W |
| count | 7.299 [7.143, 7.407] J | 8.547 [8.264, 8.621] J | 9.709 [9.434, 10.101] J |
| to_json_list | 0.864 [0.833, 0.898] N | - | - |
| iter_json_batches | 0.954 [0.943, 0.959] N | - | - |
| to_columns | 4.049 [3.175, 7.812] W | - | - |
| to_arrow | 7.143 [5.236, 7.812] W | - | - |
| to_dataframe | 4.405 [4.016, 4.651] W | - | - |
| to_polars | 7.246 [7.042, 7.299] J | - | - |
| to_list_rec | 1.225 [1.188, 1.263] J | - | - |
| iter_get_rec | 4.587 [4.505, 4.608] J | - | - |

### vec768: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 28.82 | 17.84 | 3170.35 | 630.36 | 36246 | 6474.64 |
| iter_dict | 28.26 | 34.45 | 2929.09 | 3043.83 | - |
| iter_dicts | 27.92 | 23.12 | 2963.61 | 2049.13 | - |
| list_rs | 24.76 | 3.80 | 4005.91 | 453.12 | - |
| to_list | 23.72 | 19.50 | 3614.86 | 6732.53 | - |
| first | 5.75 | 0.59 | 6.71 | 0.52 | 6.95 | 0.53 |
| count | 27.60 | 3.80 | 2781.28 | 327.56 | 32243 | 3260.21 |
| to_json_list | 160.01 | 186.68 | - | - |
| iter_json_batches | 163.63 | 171.03 | - | - |
| to_columns | 83.36 | 20.65 | - | - |
| to_arrow | 36.15 | 5.06 | - | - |
| to_dataframe | 23.68 | 5.10 | - | - |
| to_polars | 36.22 | 4.99 | - | - |
| to_list_rec | 22.45 | 18.27 | - | - |
| iter_get_rec | 24.36 | 5.33 | - | - |

- peak_rss_mib: native / JVM 0.690 [0.670, 0.740] (19 clean pairs; native 4624, JVM 6682) reported only
- timed_phase_s: native / JVM 2.915 [2.874, 2.933] (19 clean pairs; native 95.82, JVM 32.9) reported only

Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_dicts 2964 ms | iter_dicts 2049 ms | - | - |
| 1M | - | - | - | - |

## Summary of the gating figures (100k and 1M)

native faster 20, JVM faster 55, no difference 3, weak 22.

Outliers (non-weak gating figures where one wheel is more than 1.5x slower):

- narrow first_100k: native / JVM 1.84 [1.78, 1.87]
- narrow first_1M: native / JVM 2.17 [2.11, 2.22]
- narrow iter_dict_100k: native / JVM 0.14 [0.14, 0.14]
- narrow iter_dict_1M: native / JVM 0.14 [0.14, 0.14]
- narrow iter_dicts_100k: native / JVM 0.30 [0.29, 0.30]
- narrow iter_dicts_1M: native / JVM 0.30 [0.29, 0.30]
- narrow iter_get_100k: native / JVM 0.47 [0.47, 0.47]
- narrow iter_get_1M: native / JVM 0.50 [0.50, 0.51]
- narrow iter_get_rec_100k: native / JVM 0.60 [0.59, 0.60]
- narrow iter_get_rec_1M: native / JVM 0.61 [0.60, 0.62]
- narrow iter_json_batches_100k: native / JVM 2.01 [1.94, 2.14]
- narrow iter_json_batches_1M: native / JVM 2.12 [2.11, 2.14]
- narrow to_arrow_1M: native / JVM 3.83 [3.76, 3.98]
- narrow to_columns_1M: native / JVM 3.08 [3.06, 3.11]
- narrow to_dataframe_1M: native / JVM 2.67 [2.66, 2.72]
- narrow to_json_list_1M: native / JVM 2.04 [1.99, 2.09]
- narrow to_list_1M: native / JVM 1.51 [1.49, 1.53]
- narrow to_list_rec_100k: native / JVM 1.83 [1.79, 1.86]
- narrow to_list_rec_1M: native / JVM 1.73 [1.62, 1.75]
- narrow to_polars_1M: native / JVM 3.79 [3.70, 3.98]
- vec128 count_100k: native / JVM 2.61 [2.56, 2.62]
- vec128 count_1M: native / JVM 2.78 [2.76, 2.86]
- vec128 first_100k: native / JVM 5.03 [4.81, 5.10]
- vec128 first_1M: native / JVM 5.24 [5.18, 5.38]
- vec128 iter_dict_100k: native / JVM 0.32 [0.32, 0.32]
- vec128 iter_dict_1M: native / JVM 0.35 [0.34, 0.35]
- vec128 iter_dicts_100k: native / JVM 0.58 [0.57, 0.59]
- vec128 iter_dicts_1M: native / JVM 0.63 [0.62, 0.63]
- vec128 iter_get_1M: native / JVM 1.52 [1.51, 1.56]
- vec128 iter_get_rec_100k: native / JVM 1.76 [1.74, 1.79]
- vec128 iter_get_rec_1M: native / JVM 1.83 [1.82, 1.84]
- vec128 list_rs_100k: native / JVM 3.29 [3.24, 3.47]
- vec128 list_rs_1M: native / JVM 3.82 [3.73, 3.86]
- vec128 to_arrow_1M: native / JVM 13.16 [12.66, 13.70]
- vec128 to_dataframe_1M: native / JVM 8.20 [7.94, 8.26]
- vec128 to_list_1M: native / JVM 0.60 [0.60, 0.61]
- vec128 to_polars_1M: native / JVM 11.76 [11.49, 12.05]
- vec768 count_100k: native / JVM 8.55 [8.26, 8.62]
- vec768 count_1M: native / JVM 9.71 [9.43, 10.10]
- vec768 first_100k: native / JVM 13.16 [12.82, 13.33]
- vec768 iter_get_100k: native / JVM 5.03 [4.90, 5.13]
- vec768 iter_get_1M: native / JVM 5.59 [5.49, 5.68]
- vec768 list_rs_100k: native / JVM 8.85 [8.70, 9.01]
- vec768 to_list_100k: native / JVM 0.53 [0.52, 0.54]
- wide count_100k: native / JVM 3.64 [3.47, 3.66]
- wide count_1M: native / JVM 3.83 [3.66, 3.85]
- wide first_100k: native / JVM 20.41 [19.61, 20.41]
- wide first_1M: native / JVM 21.28 [20.41, 21.74]
- wide iter_dict_100k: native / JVM 0.27 [0.27, 0.28]
- wide iter_dict_1M: native / JVM 0.28 [0.27, 0.28]
- wide iter_get_100k: native / JVM 2.90 [2.82, 2.92]
- wide iter_get_1M: native / JVM 2.89 [2.81, 2.93]
- wide iter_get_rec_100k: native / JVM 7.81 [7.69, 7.94]
- wide iter_get_rec_1M: native / JVM 7.94 [7.87, 8.00]
- wide iter_json_batches_100k: native / JVM 1.93 [1.90, 1.97]
- wide iter_json_batches_1M: native / JVM 1.97 [1.89, 2.00]
- wide list_rs_100k: native / JVM 2.93 [2.87, 3.03]
- wide list_rs_1M: native / JVM 2.81 [2.72, 2.84]
- wide to_json_list_1M: native / JVM 1.93 [1.83, 1.96]
- wide to_list_100k: native / JVM 1.53 [1.49, 1.55]
- wide to_list_1M: native / JVM 1.64 [1.62, 1.66]
- wide to_list_rec_100k: native / JVM 1.66 [1.58, 1.70]
- wide to_list_rec_1M: native / JVM 1.75 [1.71, 1.78]

Errors (a path that no run of one wheel produced):

- none

Digest findings (decoded rows differ between the wheels):

- vec128: decoded rows of to_json_list differ between the wheels (native ['6ac3f92120fb4c58'], JVM ['f0300228e0018030'])
- vec768: decoded rows of to_json_list differ between the wheels (native ['d6e1eae36a9f5044'], JVM ['ed7c45c661163a25'])

**Result: WEAK (22 item(s); first: narrow to_arrow_100k: CI [0.262, 0.299] wider than 0.10 x median; narrow to_columns_100k: CI [0.383, 0.426] wider than 0.10 x median; narrow to_dataframe_100k: CI [0.325, 0.38] wider than 0.10 x median; narrow to_json_list_100k: CI [0.472, 0.529] wider than 0.10 x median; narrow to_polars_100k: CI [0.229, 0.261] wider than 0.10 x median; wide to_arrow_100k: CI [0.239, 0.282] wider than 0.10 x median), not reportable until rerun.**
WEAK 22
