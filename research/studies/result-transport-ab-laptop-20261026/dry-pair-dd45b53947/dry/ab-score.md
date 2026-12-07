# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1.dev0, bindings dd45b53947 + engine e353330c5c)

Kept runs: 24 (rounds 0..1); ab.py --noise, ABBA, round 0 dropped. Cells: native / JVM median ratio [95% CI] and the verdict (N native faster, J JVM faster, = no difference, W weak); < 1 = native faster. Gating figures: 100k and 1M rows; 1k is reported only (marked r).


## narrow: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | - | - |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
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
| first | 0.91 | 3.55 | 0.62 | 0.51 | 0.64 | 0.47 |
| count | - | - | - |
| to_json_list | 3.82 | 9.73 | 30.89 | 39.40 | 315.34 | 223.93 |
| iter_json_batches | 3.63 | 6.39 | 30.21 | 18.54 | 319.34 | 233.01 |
| to_columns | 2.78 | 5.30 | 25.27 | 8.74 | 269.20 | 180.93 |
| to_arrow | 2.70 | 5.13 | 23.58 | 7.13 | 246.90 | 86.13 |
| to_dataframe | 3.00 | 4.27 | 23.14 | 9.65 | 241.57 | 107.60 |
| to_polars | 2.89 | 2.03 | 23.52 | 7.63 | 242.82 | 66.03 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_json_batches 30 ms | iter_json_batches 19 ms | to_dataframe 23 ms | to_arrow 7 ms |
| 1M | to_json_list 315 ms | to_json_list 224 ms | to_dataframe 242 ms | to_polars 66 ms |

## wide: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | - | - |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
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
| first | 7.92 | 2.92 | 7.35 | 0.69 | 7.59 | 0.63 |
| count | - | - | - |
| to_json_list | 40.53 | 64.62 | 421.94 | 320.20 | 4205.99 | 3060.33 |
| iter_json_batches | 42.54 | 44.10 | 417.76 | 314.74 | 4166.15 | 2790.29 |
| to_columns | 38.88 | 28.96 | 452.61 | 209.49 | 5371.64 | 1856.39 |
| to_arrow | 36.39 | 23.09 | 416.17 | 158.02 | 4718.31 | 1532.55 |
| to_dataframe | 33.84 | 23.42 | 362.00 | 165.52 | 3838.37 | 1807.48 |
| to_polars | 36.88 | 14.26 | 434.44 | 126.78 | 5173.62 | 1363.12 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | iter_json_batches 418 ms | iter_json_batches 315 ms | to_dataframe 362 ms | to_polars 127 ms |
| 1M | iter_json_batches 4166 ms | iter_json_batches 2790 ms | to_dataframe 3838 ms | to_polars 1363 ms |

## vec128: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | - | - |
| to_json_list | - | WEAK (no pairs) | WEAK (no pairs) |
| iter_json_batches | - | WEAK (no pairs) | WEAK (no pairs) |
| to_columns | - | WEAK (no pairs) | WEAK (no pairs) |
| to_arrow | - | WEAK (no pairs) | WEAK (no pairs) |
| to_dataframe | - | WEAK (no pairs) | WEAK (no pairs) |
| to_polars | - | WEAK (no pairs) | WEAK (no pairs) |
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
| first | 2.20 | 6.90 | 1.86 | 0.66 | 1.89 | 0.56 |
| count | - | - | - |
| to_json_list | 31.25 | 77.52 | 355.73 | 404.85 | 4401.48 | 4510.90 |
| iter_json_batches | 31.64 | 48.56 | 368.79 | 420.93 | 4457.77 | 3211.25 |
| to_columns | 19.31 | 5.50 | 216.38 | 22.32 | 2604.88 | 461.45 |
| to_arrow | 9.53 | 3.56 | 108.30 | 14.30 | 1617.74 | 212.51 |
| to_dataframe | 7.25 | 3.06 | 84.50 | 23.01 | 1149.20 | 238.64 |
| to_polars | 10.62 | 2.65 | 119.09 | 15.54 | 1570.05 | 211.18 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 356 ms | to_json_list 405 ms | to_dataframe 84 ms | to_arrow 14 ms |
| 1M | to_json_list 4401 ms | iter_json_batches 3211 ms | to_dataframe 1149 ms | to_polars 211 ms |

## vec768: native / JVM time ratio (wall of query + read path until the result is in hand)

| path | 1k (r) | 100k | 1M |
|---|---|---|---|
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | - | WEAK (no pairs) | WEAK (no pairs) |
| count | - | - | - |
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
| iter_get | - | - | - |
| iter_dict | - | - | - |
| iter_dicts | - | - | - |
| list_rs | - | - | - |
| to_list | - | - | - |
| first | 7.89 | 5.19 | 6.05 | 0.95 | 6.15 | 0.81 |
| count | - | - | - |
| to_json_list | 174.10 | 234.90 | - | - |
| iter_json_batches | 180.90 | 186.98 | - | - |
| to_columns | 91.03 | 35.39 | - | - |
| to_arrow | 39.86 | 39.03 | - | - |
| to_dataframe | 27.56 | 13.27 | - | - |
| to_polars | 41.29 | 7.95 | - | - |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | - | - | - | - |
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

**Result: WEAK (44 item(s); first: narrow first_100k: no usable pairs; narrow first_1M: no usable pairs; narrow iter_json_batches_100k: no usable pairs; narrow iter_json_batches_1M: no usable pairs; narrow to_arrow_100k: no usable pairs; narrow to_arrow_1M: no usable pairs), not reportable until rerun.**
WEAK 44
