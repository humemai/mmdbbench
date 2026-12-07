# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457)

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
| first | 0.89 | 1.61 | 0.61 | 0.65 | 0.63 | 0.53 |
| count | - | - | - |
| to_json_list | 2.67 | 19.81 | 17.90 | 25.66 | 196.97 | 228.54 |
| iter_json_batches | 2.55 | 4.63 | 18.61 | 17.78 | 185.59 | 224.55 |
| to_columns | 2.76 | 3.68 | 25.52 | 9.45 | 270.40 | 167.87 |
| to_arrow | 2.67 | 4.24 | 23.67 | 8.03 | 244.83 | 91.90 |
| to_dataframe | 2.87 | 3.75 | 23.11 | 9.53 | 239.95 | 105.78 |
| to_polars | 2.79 | 2.38 | 24.08 | 7.65 | 244.85 | 65.05 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 18 ms | iter_json_batches 18 ms | to_dataframe 23 ms | to_polars 8 ms |
| 1M | iter_json_batches 186 ms | iter_json_batches 225 ms | to_dataframe 240 ms | to_polars 65 ms |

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
| first | 8.07 | 3.95 | 7.32 | 0.59 | 7.64 | 0.63 |
| count | - | - | - |
| to_json_list | 28.39 | 77.06 | 292.20 | 302.70 | 2959.03 | 3157.83 |
| iter_json_batches | 29.19 | 55.61 | 292.92 | 332.98 | 2908.99 | 2830.25 |
| to_columns | 38.02 | 27.31 | 459.30 | 206.51 | 5126.70 | 1758.53 |
| to_arrow | 36.35 | 13.83 | 421.85 | 152.87 | 4637.60 | 1614.59 |
| to_dataframe | 34.07 | 18.38 | 361.11 | 196.57 | 3733.19 | 2026.09 |
| to_polars | 37.00 | 15.23 | 425.11 | 124.63 | 4801.98 | 1328.05 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 292 ms | to_json_list 303 ms | to_dataframe 361 ms | to_polars 125 ms |
| 1M | iter_json_batches 2909 ms | iter_json_batches 2830 ms | to_dataframe 3733 ms | to_polars 1328 ms |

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
| first | 2.08 | 1.51 | 1.99 | 0.60 | 1.72 | 0.59 |
| count | - | - | - |
| to_json_list | 6.09 | 91.83 | 81.81 | 419.72 | 1043.16 | 4671.07 |
| iter_json_batches | 6.35 | 46.91 | 82.93 | 435.59 | 873.75 | 3530.81 |
| to_columns | 20.33 | 6.21 | 209.36 | 40.35 | 2489.26 | 344.89 |
| to_arrow | 9.56 | 4.77 | 111.25 | 20.79 | 1437.31 | 322.05 |
| to_dataframe | 7.00 | 4.31 | 86.86 | 18.23 | 1080.41 | 282.92 |
| to_polars | 11.54 | 2.74 | 112.58 | 16.77 | 1449.88 | 245.53 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 82 ms | to_json_list 420 ms | to_dataframe 87 ms | to_polars 17 ms |
| 1M | iter_json_batches 874 ms | iter_json_batches 3531 ms | to_dataframe 1080 ms | to_polars 246 ms |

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
| first | 9.31 | 1.84 | 5.81 | 0.69 | 5.88 | 0.64 |
| count | - | - | - |
| to_json_list | 25.07 | 234.17 | - | - |
| iter_json_batches | 30.54 | 229.37 | - | - |
| to_columns | 91.95 | 31.95 | - | - |
| to_arrow | 36.72 | 13.62 | - | - |
| to_dataframe | 23.74 | 11.56 | - | - |
| to_polars | 35.11 | 10.38 | - | - |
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
