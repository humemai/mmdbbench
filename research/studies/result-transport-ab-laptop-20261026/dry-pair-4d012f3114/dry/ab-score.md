# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1.dev0, e60a748617)

Kept runs: 24 (rounds 0..1); ab.py --noise, ABBA, round 0 dropped. Cells: native / JVM median ratio [95% CI] and the verdict (N native faster, J JVM faster, = no difference, W weak); < 1 = native faster. Gating figures: 100k and 1M rows; 1k is reported only (marked r).


## narrow: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dict | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dicts | - | WEAK (no pairs) | WEAK (no pairs) |
| list_rs | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list | - | WEAK (no pairs) | WEAK (no pairs) |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | WEAK (no pairs) | WEAK (no pairs) |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list_rec | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_get_rec | - | WEAK (no pairs) | WEAK (no pairs) |

### narrow: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 3.67 | 18.94 | 26.70 | 54.74 | 274.70 | 564.65 |
| iter_dict | 2.98 | 21.76 | 27.45 | 193.36 | 274.78 | 1940.01 |
| iter_dicts | 3.09 | 11.74 | 28.07 | 89.41 | 278.26 | 933.38 |
| list_rs | 2.91 | 3.75 | 25.81 | 26.86 | 336.49 | 347.13 |
| to_list | 2.79 | 2.64 | 23.61 | 16.10 | 232.77 | 150.04 |
| first | 0.86 | 0.79 | 0.79 | 0.49 | 1.00 | 0.56 |
| count | 2.89 | 3.71 | 26.14 | 26.53 | 262.17 | 258.33 |
| to_json_list | 3.76 | 4.12 | 36.07 | 19.39 | 364.25 | 169.95 |
| iter_json_batches | 3.79 | 2.74 | 36.47 | 17.47 | 367.40 | 170.85 |
| to_columns | 3.43 | 2.19 | 31.15 | 9.40 | 319.26 | 236.57 |
| to_arrow | 3.32 | 2.29 | 29.58 | 7.23 | 292.62 | 100.41 |
| to_dataframe | 3.90 | 2.49 | 29.30 | 10.92 | 287.94 | 122.95 |
| to_polars | 3.72 | 2.40 | 30.18 | 8.69 | 292.09 | 105.52 |
| to_list_rec | 2.68 | 2.87 | 26.03 | 15.30 | 261.51 | 178.58 |
| iter_get_rec | 2.94 | 5.65 | 29.43 | 48.78 | 299.55 | 469.03 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 24 ms | to_list 16 ms | to_dataframe 29 ms | to_arrow 7 ms |
| 1M | to_list 233 ms | to_list 150 ms | to_dataframe 288 ms | to_arrow 100 ms |

## wide: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dict | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dicts | - | WEAK (no pairs) | WEAK (no pairs) |
| list_rs | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list | - | WEAK (no pairs) | WEAK (no pairs) |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | WEAK (no pairs) | WEAK (no pairs) |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list_rec | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_get_rec | - | WEAK (no pairs) | WEAK (no pairs) |

### wide: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 39.77 | 40.61 | 406.93 | 139.16 | 4120.21 | 1384.07 |
| iter_dict | 40.51 | 147.91 | 406.66 | 1468.02 | 4086.42 | 14429 |
| iter_dicts | 40.11 | 32.46 | 408.83 | 333.75 | 4015.21 | 3105.02 |
| list_rs | 39.79 | 12.16 | 406.26 | 111.76 | 4052.20 | 1177.98 |
| to_list | 39.71 | 26.24 | 400.51 | 221.61 | 3976.12 | 2797.89 |
| first | 10.23 | 0.89 | 10.07 | 0.51 | 10.14 | 0.57 |
| count | 40.21 | 11.99 | 416.84 | 111.36 | 4025.19 | 1185.37 |
| to_json_list | 50.83 | 35.17 | 522.92 | 334.99 | 5159.12 | 2908.50 |
| iter_json_batches | 51.89 | 27.66 | 529.17 | 338.25 | 5254.10 | 2740.47 |
| to_columns | 49.94 | 21.89 | 614.89 | 197.19 | 6547.74 | 2179.69 |
| to_arrow | 48.13 | 16.14 | 528.35 | 171.14 | 6187.60 | 1597.63 |
| to_dataframe | 45.83 | 21.32 | 481.60 | 201.34 | 4923.40 | 1939.55 |
| to_polars | 49.92 | 14.72 | 554.66 | 141.20 | 5961.51 | 1480.04 |
| to_list_rec | 38.13 | 21.19 | 371.43 | 225.49 | 3749.58 | 2153.05 |
| iter_get_rec | 39.46 | 5.95 | 387.15 | 49.81 | 3838.59 | 489.22 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 401 ms | to_list 222 ms | to_dataframe 482 ms | to_polars 141 ms |
| 1M | to_list 3976 ms | iter_json_batches 2740 ms | to_dataframe 4923 ms | to_polars 1480 ms |

## vec128: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dict | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dicts | - | WEAK (no pairs) | WEAK (no pairs) |
| list_rs | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list | - | WEAK (no pairs) | WEAK (no pairs) |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | WEAK (no pairs) | WEAK (no pairs) |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list_rec | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_get_rec | - | WEAK (no pairs) | WEAK (no pairs) |

### vec128: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 9.06 | 56.85 | 89.07 | 58.16 | 1045.98 | 572.55 |
| iter_dict | 9.10 | 28.07 | 93.62 | 258.26 | 1001.83 | 2409.36 |
| iter_dicts | 9.46 | 17.55 | 92.29 | 164.21 | 986.20 | 1374.48 |
| list_rs | 7.57 | 3.92 | 88.11 | 29.47 | 1383.46 | 374.22 |
| to_list | 7.38 | 7.20 | 85.45 | 104.70 | 1185.40 | 1252.50 |
| first | 2.56 | 0.75 | 2.55 | 0.60 | 2.85 | 0.64 |
| count | 9.12 | 3.80 | 95.66 | 28.89 | 983.47 | 290.84 |
| to_json_list | 33.43 | 49.14 | 364.67 | 432.84 | 4494.02 | 4126.70 |
| iter_json_batches | 34.85 | 47.70 | 382.64 | 462.03 | 4608.56 | 3578.35 |
| to_columns | 22.09 | 5.49 | 239.28 | 54.37 | 2699.76 | 406.73 |
| to_arrow | 11.58 | 2.91 | 129.30 | 16.21 | 1641.92 | 253.32 |
| to_dataframe | 8.11 | 4.62 | 98.98 | 26.26 | 1327.95 | 273.04 |
| to_polars | 12.00 | 3.14 | 132.83 | 17.52 | 1719.55 | 259.09 |
| to_list_rec | 6.83 | 7.34 | 85.22 | 77.62 | 1161.15 | 1225.49 |
| iter_get_rec | 8.23 | 5.83 | 102.04 | 49.94 | 1102.70 | 480.32 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 85 ms | to_list 105 ms | to_dataframe 99 ms | to_arrow 16 ms |
| 1M | iter_dicts 986 ms | to_list 1252 ms | to_dataframe 1328 ms | to_arrow 253 ms |

## vec768: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_dict | - | WEAK (no pairs) | - |
| iter_dicts | - | WEAK (no pairs) | - |
| list_rs | - | WEAK (no pairs) | - |
| to_list | - | WEAK (no pairs) | - |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | WEAK (no pairs) | WEAK (no pairs) |
| to_json_list | - | - | - |
| iter_json_batches | - | - | - |
| to_columns | - | - | - |
| to_arrow | - | - | - |
| to_dataframe | - | - | - |
| to_polars | - | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |

### vec768: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 34.07 | 18.07 | 336.90 | 81.24 | 3560.73 | 764.78 |
| iter_dict | 32.60 | 37.82 | 340.28 | 327.55 | - |
| iter_dicts | 33.90 | 24.86 | 345.20 | 236.84 | - |
| list_rs | 28.03 | 4.51 | 333.84 | 36.85 | - |
| to_list | 27.27 | 20.10 | 332.02 | 283.33 | - |
| first | 6.84 | 0.89 | 8.01 | 0.69 | 9.49 | 0.63 |
| count | 32.89 | 6.07 | 325.50 | 36.65 | 3469.19 | 386.51 |
| to_json_list | 172.81 | 186.24 | - | - |
| iter_json_batches | 177.46 | 189.13 | - | - |
| to_columns | 93.85 | 29.66 | - | - |
| to_arrow | 41.43 | 7.12 | - | - |
| to_dataframe | 27.41 | 6.74 | - | - |
| to_polars | 42.02 | 5.71 | - | - |
| to_list_rec | 26.18 | 21.50 | - | - |
| iter_get_rec | 32.34 | 6.13 | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 332 ms | iter_dicts 237 ms | - | - |
| 1M | - | - | - | - |

## Summary of the gating figures (100k and 1M)

native faster 0, JVM faster 0, no difference 0, weak 0.

Outliers (non-weak gating figures where one wheel is more than 1.5x slower):

- none

Errors (a path that no run of one wheel produced):

- none

Digest findings (decoded rows differ between the wheels):

- vec128: decoded rows of to_json_list differ between the wheels (native ['6ac3f92120fb4c58'], JVM ['f0300228e0018030'])
- vec768: decoded rows of to_json_list differ between the wheels (native ['d6e1eae36a9f5044'], JVM ['ed7c45c661163a25'])

**Result: WEAK (100 item(s); first: narrow count_100k: no usable pairs; narrow count_1M: no usable pairs; narrow first_100k: no usable pairs; narrow first_1M: no usable pairs; narrow iter_dict_100k: no usable pairs; narrow iter_dict_1M: no usable pairs), not reportable until rerun.**
WEAK 100
