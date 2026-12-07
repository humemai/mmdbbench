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
| iter_get | 3.57 | 17.12 | 25.89 | 56.27 | 327.22 | 568.35 |
| iter_dict | 2.99 | 23.68 | 26.54 | 200.39 | 264.21 | 2029.66 |
| iter_dicts | 3.02 | 11.76 | 26.78 | 88.57 | 267.71 | 930.72 |
| list_rs | 2.85 | 3.34 | 24.95 | 27.20 | 312.19 | 365.68 |
| to_list | 2.65 | 2.22 | 22.83 | 15.64 | 224.36 | 178.08 |
| first | 0.89 | 0.61 | 0.92 | 0.50 | 0.94 | 0.45 |
| count | 2.93 | 3.33 | 25.44 | 26.89 | 256.08 | 272.04 |
| to_json_list | 3.86 | 3.85 | 34.66 | 48.39 | 347.23 | 207.93 |
| iter_json_batches | 3.88 | 2.52 | 34.49 | 19.83 | 352.63 | 196.93 |
| to_columns | 3.49 | 2.38 | 29.96 | 9.07 | 307.15 | 220.14 |
| to_arrow | 3.41 | 1.73 | 28.17 | 7.77 | 281.63 | 103.20 |
| to_dataframe | 3.67 | 2.22 | 28.09 | 9.95 | 275.92 | 108.74 |
| to_polars | 3.66 | 2.29 | 28.57 | 8.81 | 282.60 | 77.57 |
| to_list_rec | 2.83 | 2.24 | 25.23 | 14.75 | 251.46 | 166.81 |
| iter_get_rec | 3.15 | 5.72 | 28.59 | 49.28 | 289.72 | 477.68 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 23 ms | to_list 16 ms | to_dataframe 28 ms | to_arrow 8 ms |
| 1M | to_list 224 ms | to_list 178 ms | to_dataframe 276 ms | to_polars 78 ms |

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
| iter_get | 39.05 | 27.33 | 391.62 | 163.69 | 3980.89 | 1356.20 |
| iter_dict | 39.21 | 150.26 | 392.37 | 1514.45 | 3947.11 | 14766 |
| iter_dicts | 39.24 | 60.52 | 394.41 | 342.18 | 3926.28 | 2947.12 |
| list_rs | 38.34 | 13.32 | 385.38 | 136.29 | 3964.59 | 1195.23 |
| to_list | 38.12 | 21.05 | 381.65 | 310.05 | 3840.75 | 2709.02 |
| first | 10.04 | 0.78 | 10.06 | 0.57 | 10.23 | 0.54 |
| count | 38.86 | 11.19 | 395.82 | 106.83 | 3928.64 | 1064.45 |
| to_json_list | 50.25 | 52.21 | 500.29 | 322.72 | 5005.80 | 2635.75 |
| iter_json_batches | 49.82 | 43.53 | 507.53 | 320.98 | 5072.09 | 2786.51 |
| to_columns | 48.01 | 21.41 | 595.31 | 194.65 | 6548.55 | 2138.53 |
| to_arrow | 45.95 | 13.49 | 550.46 | 163.37 | 5895.86 | 1468.72 |
| to_dataframe | 44.16 | 21.38 | 459.11 | 212.57 | 4716.05 | 1983.86 |
| to_polars | 46.70 | 13.67 | 550.61 | 134.66 | 5847.44 | 1389.14 |
| to_list_rec | 36.52 | 21.32 | 362.35 | 197.48 | 3645.69 | 2036.03 |
| iter_get_rec | 37.49 | 6.05 | 372.76 | 49.40 | 3729.60 | 497.49 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 382 ms | to_list 310 ms | to_dataframe 459 ms | to_polars 135 ms |
| 1M | to_list 3841 ms | to_json_list 2636 ms | to_dataframe 4716 ms | to_polars 1389 ms |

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
| iter_get | 10.33 | 17.84 | 109.86 | 64.29 | 1168.73 | 632.61 |
| iter_dict | 10.63 | 28.30 | 112.09 | 264.97 | 1185.15 | 2508.83 |
| iter_dicts | 10.79 | 17.19 | 112.94 | 163.91 | 1196.87 | 1344.25 |
| list_rs | 9.26 | 4.86 | 107.82 | 35.89 | 1478.52 | 410.06 |
| to_list | 8.91 | 7.18 | 101.75 | 81.35 | 1331.66 | 1170.89 |
| first | 2.93 | 0.67 | 3.06 | 0.59 | 3.35 | 0.53 |
| count | 10.60 | 4.38 | 111.46 | 35.32 | 1154.03 | 358.66 |
| to_json_list | 34.12 | 46.58 | 370.16 | 410.15 | 4447.29 | 3599.92 |
| iter_json_batches | 35.00 | 39.40 | 380.21 | 392.34 | 4685.22 | 2986.87 |
| to_columns | 22.76 | 5.50 | 240.31 | 28.11 | 2808.23 | 291.69 |
| to_arrow | 12.89 | 4.60 | 141.71 | 26.34 | 1784.76 | 246.10 |
| to_dataframe | 10.53 | 3.60 | 114.65 | 23.67 | 1463.80 | 290.57 |
| to_polars | 13.91 | 3.23 | 145.28 | 27.71 | 1785.23 | 272.00 |
| to_list_rec | 9.51 | 7.46 | 100.86 | 81.20 | 1334.49 | 1179.36 |
| iter_get_rec | 11.16 | 5.84 | 113.50 | 50.06 | 1272.30 | 482.79 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 102 ms | to_list 81 ms | to_dataframe 115 ms | to_dataframe 24 ms |
| 1M | iter_dicts 1197 ms | to_list 1171 ms | to_dataframe 1464 ms | to_arrow 246 ms |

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
| to_json_list | - | WEAK (no pairs) | - |
| iter_json_batches | - | WEAK (no pairs) | - |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
| to_list_rec | - | WEAK (no pairs) | - |
| iter_get_rec | - | WEAK (no pairs) | WEAK (no pairs) |

### vec768: median wall in ms, native | JVM (rounds >= 1)

| path | 1k | 100k | 1M |
|---|---|---|---|
| iter_get | 54.43 | 51.58 | 462.83 | 103.70 | 5041.41 | 1026.32 |
| iter_dict | 45.26 | 42.47 | 451.11 | 363.72 | - |
| iter_dicts | 45.19 | 27.43 | 538.68 | 342.22 | - |
| list_rs | 40.84 | 8.61 | 454.22 | 86.62 | - |
| to_list | 40.29 | 24.20 | 447.13 | 316.41 | - |
| first | 10.48 | 0.79 | 11.13 | 0.67 | 11.83 | 0.65 |
| count | 44.98 | 8.55 | 443.85 | 75.98 | 4667.00 | 747.74 |
| to_json_list | 180.07 | 197.88 | 1915.62 | 1797.96 | - |
| iter_json_batches | 184.45 | 182.13 | 2120.84 | 1858.19 | - |
| to_columns | 103.23 | 14.16 | 1080.31 | 121.65 | 11630 | 1134.45 |
| to_arrow | 53.13 | 14.18 | 604.81 | 79.44 | 7158.66 | 996.87 |
| to_dataframe | 39.16 | 14.56 | 458.36 | 82.98 | 5267.53 | 1106.13 |
| to_polars | 52.76 | 10.81 | 604.80 | 81.72 | 6852.58 | 1223.36 |
| to_list_rec | 37.14 | 25.15 | 438.95 | 281.56 | - |
| iter_get_rec | 41.84 | 5.88 | 448.16 | 49.82 | 4630.85 | 486.10 |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_list 447 ms | to_list 316 ms | to_dataframe 458 ms | to_arrow 79 ms |
| 1M | - | - | to_dataframe 5268 ms | to_arrow 997 ms |

## Summary of the gating figures (100k and 1M)

native faster 0, JVM faster 0, no difference 0, weak 0.

Outliers (non-weak gating figures where one wheel is more than 1.5x slower):

- none

Errors (a path that no run of one wheel produced):

- none

Digest findings (decoded rows differ between the wheels):

- vec128: decoded rows of to_json_list differ between the wheels (native ['6ac3f92120fb4c58'], JVM ['f0300228e0018030'])
- vec768: decoded rows of to_json_list differ between the wheels (native ['d6e1eae36a9f5044'], JVM ['ed7c45c661163a25'])

**Result: WEAK (113 item(s); first: narrow count_100k: no usable pairs; narrow count_1M: no usable pairs; narrow first_100k: no usable pairs; narrow first_1M: no usable pairs; narrow iter_dict_100k: no usable pairs; narrow iter_dict_1M: no usable pairs), not reportable until rerun.**
WEAK 113
