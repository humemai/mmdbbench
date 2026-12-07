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
| iter_get | 3.60 | 13.16 | 26.22 | 55.63 | 269.44 | 575.09 |
| iter_dict | 2.94 | 22.96 | 26.91 | 217.42 | 268.33 | 2033.08 |
| iter_dicts | 3.25 | 11.33 | 27.23 | 118.53 | 268.08 | 949.18 |
| list_rs | 3.02 | 4.03 | 25.21 | 28.44 | 311.96 | 346.35 |
| to_list | 2.59 | 2.32 | 22.88 | 42.99 | 225.44 | 148.33 |
| first | 0.84 | 0.64 | 0.84 | 0.59 | 0.92 | 0.41 |
| count | 2.74 | 3.56 | 25.49 | 26.43 | 255.08 | 261.37 |
| to_json_list | 3.63 | 3.73 | 35.78 | 40.36 | 351.09 | 160.61 |
| iter_json_batches | 3.70 | 2.78 | 35.57 | 42.05 | 355.93 | 161.98 |
| to_columns | 3.26 | 2.49 | 30.44 | 9.13 | 309.97 | 250.92 |
| to_arrow | 3.20 | 2.01 | 28.39 | 7.55 | 283.45 | 91.75 |
| to_dataframe | 3.43 | 2.42 | 28.39 | 10.22 | 276.04 | 115.09 |
| to_polars | 3.53 | 1.97 | 28.74 | 7.75 | 284.20 | 82.65 |
| to_list_rec | 2.60 | 2.56 | 25.61 | 14.25 | 256.21 | 134.37 |
| iter_get_rec | 2.95 | 5.46 | 28.94 | 48.26 | 292.75 | 488.78 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 23 ms | to_json_list 40 ms | to_dataframe 28 ms | to_arrow 8 ms |
| 1M | to_list 225 ms | to_list 148 ms | to_dataframe 276 ms | to_polars 83 ms |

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
| iter_get | 39.79 | 54.99 | 396.93 | 141.50 | 4044.82 | 1409.35 |
| iter_dict | 39.82 | 156.38 | 395.77 | 1564.63 | 3979.83 | 15387 |
| iter_dicts | 39.66 | 32.19 | 393.99 | 321.01 | 3985.52 | 3098.18 |
| list_rs | 38.82 | 12.16 | 396.57 | 112.41 | 4052.96 | 1439.73 |
| to_list | 38.94 | 21.82 | 393.49 | 217.80 | 3928.02 | 2902.38 |
| first | 10.14 | 0.72 | 10.02 | 0.55 | 10.32 | 0.55 |
| count | 39.42 | 11.99 | 407.77 | 111.52 | 4024.75 | 1191.96 |
| to_json_list | 50.06 | 48.71 | 512.89 | 286.04 | 5146.13 | 3088.26 |
| iter_json_batches | 51.02 | 30.27 | 514.21 | 316.32 | 5168.13 | 2852.51 |
| to_columns | 49.28 | 25.60 | 588.50 | 258.57 | 6762.08 | 2131.07 |
| to_arrow | 47.48 | 17.05 | 556.87 | 161.63 | 6029.76 | 1562.31 |
| to_dataframe | 44.72 | 22.35 | 473.07 | 220.95 | 4920.54 | 2004.40 |
| to_polars | 48.04 | 14.29 | 545.09 | 138.09 | 5970.98 | 2084.24 |
| to_list_rec | 37.40 | 23.26 | 368.45 | 206.18 | 3682.86 | 2502.46 |
| iter_get_rec | 37.76 | 6.19 | 379.04 | 51.12 | 3794.56 | 495.11 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 393 ms | to_list 218 ms | to_dataframe 473 ms | to_polars 138 ms |
| 1M | to_list 3928 ms | iter_json_batches 2853 ms | to_dataframe 4921 ms | to_arrow 1562 ms |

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
| iter_get | 10.87 | 15.70 | 116.36 | 64.34 | 1238.26 | 643.04 |
| iter_dict | 11.40 | 30.95 | 121.00 | 267.26 | 1253.37 | 2478.20 |
| iter_dicts | 11.45 | 19.02 | 122.43 | 146.45 | 1280.94 | 1436.91 |
| list_rs | 9.76 | 4.55 | 112.88 | 35.20 | 1537.23 | 414.47 |
| to_list | 9.46 | 7.45 | 107.26 | 91.05 | 1378.13 | 1123.89 |
| first | 3.09 | 0.74 | 3.20 | 0.56 | 3.53 | 0.86 |
| count | 11.48 | 4.51 | 120.43 | 34.64 | 1213.01 | 343.01 |
| to_json_list | 34.96 | 48.67 | 391.88 | 407.97 | 4663.56 | 3597.81 |
| iter_json_batches | 35.63 | 39.32 | 392.30 | 418.07 | 4797.01 | 3411.44 |
| to_columns | 23.59 | 5.36 | 246.49 | 50.67 | 2889.55 | 355.28 |
| to_arrow | 13.44 | 4.66 | 148.87 | 26.23 | 1835.05 | 324.54 |
| to_dataframe | 11.04 | 3.74 | 118.34 | 24.41 | 1498.95 | 383.67 |
| to_polars | 14.26 | 3.21 | 151.45 | 27.47 | 1866.11 | 254.58 |
| to_list_rec | 9.60 | 7.21 | 103.89 | 77.10 | 1368.36 | 1097.04 |
| iter_get_rec | 11.54 | 5.84 | 120.07 | 50.43 | 1301.73 | 501.18 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 107 ms | to_list 91 ms | to_dataframe 118 ms | to_dataframe 24 ms |
| 1M | iter_dicts 1281 ms | to_list 1124 ms | to_dataframe 1499 ms | to_polars 255 ms |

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
| iter_get | 58.34 | 81.14 | 472.81 | 104.67 | 5117.17 | 1110.60 |
| iter_dict | 45.95 | 45.29 | 455.34 | 369.00 | - |
| iter_dicts | 46.64 | 31.22 | 468.62 | 278.26 | - |
| list_rs | 42.21 | 9.41 | 464.72 | 78.07 | - |
| to_list | 41.46 | 25.96 | 457.31 | 314.71 | - |
| first | 10.89 | 0.84 | 11.28 | 0.72 | 12.00 | 0.75 |
| count | 46.59 | 10.44 | 458.06 | 76.80 | 4706.49 | 750.62 |
| to_json_list | 183.84 | 181.90 | - | - |
| iter_json_batches | 188.73 | 188.00 | - | - |
| to_columns | 104.72 | 33.22 | - | - |
| to_arrow | 55.74 | 10.60 | - | - |
| to_dataframe | 42.28 | 11.38 | - | - |
| to_polars | 54.38 | 10.74 | - | - |
| to_list_rec | 39.40 | 24.37 | - | - |
| iter_get_rec | 42.71 | 5.99 | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 457 ms | iter_dicts 278 ms | - | - |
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
