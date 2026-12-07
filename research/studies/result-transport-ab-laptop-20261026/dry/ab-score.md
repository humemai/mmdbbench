# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1.post2, bindings 1454809004 + engine a3a5d12457)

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
| first | 0.97 | 2.27 | 0.62 | 0.60 | 0.66 | 0.63 |
| count | - | - | - |
| to_json_list | 2.69 | 11.00 | 17.56 | 37.16 | 194.64 | 243.99 |
| iter_json_batches | 2.75 | 6.04 | 18.76 | 27.27 | 186.65 | 223.07 |
| to_columns | 2.18 | 3.25 | 15.56 | 9.34 | 191.09 | 158.47 |
| to_arrow | 2.30 | 3.74 | 13.71 | 7.64 | 167.95 | 95.37 |
| to_dataframe | 2.91 | 2.43 | 16.86 | 10.42 | 222.18 | 114.49 |
| to_polars | 2.39 | 2.36 | 14.13 | 7.63 | 191.03 | 62.25 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 18 ms | iter_json_batches 27 ms | to_arrow 14 ms | to_polars 8 ms |
| 1M | iter_json_batches 187 ms | iter_json_batches 223 ms | to_arrow 168 ms | to_polars 62 ms |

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
| first | 7.92 | 4.32 | 7.41 | 0.87 | 7.26 | 0.61 |
| count | - | - | - |
| to_json_list | 28.99 | 74.10 | 287.52 | 393.04 | 3094.58 | 3920.98 |
| iter_json_batches | 28.39 | 55.33 | 293.89 | 406.70 | 2972.36 | 3545.54 |
| to_columns | 28.63 | 26.04 | 267.29 | 270.50 | 2894.57 | 2565.10 |
| to_arrow | 27.05 | 24.45 | 238.43 | 199.88 | 2489.09 | 2309.62 |
| to_dataframe | 31.53 | 28.36 | 280.91 | 262.48 | 3005.37 | 2634.81 |
| to_polars | 28.56 | 26.48 | 222.66 | 243.29 | 2510.29 | 2073.18 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 288 ms | to_json_list 393 ms | to_polars 223 ms | to_arrow 200 ms |
| 1M | iter_json_batches 2972 ms | iter_json_batches 3546 ms | to_arrow 2489 ms | to_polars 2073 ms |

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
| first | 2.47 | 2.05 | 1.77 | 0.62 | 1.89 | 0.63 |
| count | - | - | - |
| to_json_list | 5.74 | 93.76 | 76.62 | 621.94 | 1061.19 | 6442.22 |
| iter_json_batches | 6.58 | 73.24 | 88.70 | 598.28 | 886.66 | 5372.94 |
| to_columns | 7.03 | 5.35 | 40.52 | 29.93 | 387.18 | 368.44 |
| to_arrow | 7.02 | 4.59 | 37.53 | 17.06 | 356.81 | 205.44 |
| to_dataframe | 7.66 | 4.81 | 42.77 | 26.19 | 398.52 | 341.73 |
| to_polars | 7.22 | 2.96 | 40.75 | 16.11 | 363.14 | 249.03 |
| to_list_rec | - | - | - |
| iter_get_rec | - | - | - |


Fastest row-returning path per wheel (median, rounds >= 1; iter_dicts, to_list, to_json_list, iter_json_batches) and fastest columnar path (to_columns, to_arrow, to_dataframe, to_polars):

| count | native rows | JVM rows | native columnar | JVM columnar |
|---|---|---|---|---|
| 100k | to_json_list 77 ms | iter_json_batches 598 ms | to_arrow 38 ms | to_polars 16 ms |
| 1M | iter_json_batches 887 ms | iter_json_batches 5373 ms | to_arrow 357 ms | to_arrow 205 ms |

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
| first | 8.31 | 2.26 | 6.75 | 1.03 | 7.21 | 1.01 |
| count | - | - | - |
| to_json_list | 30.67 | 379.39 | - | - |
| iter_json_batches | 34.38 | 347.97 | - | - |
| to_columns | 30.46 | 39.86 | - | - |
| to_arrow | 28.88 | 10.00 | - | - |
| to_dataframe | 27.62 | 10.35 | - | - |
| to_polars | 27.72 | 8.43 | - | - |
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

- none

**Result: WEAK (44 item(s); first: narrow first_100k: no usable pairs; narrow first_1M: no usable pairs; narrow iter_json_batches_100k: no usable pairs; narrow iter_json_batches_1M: no usable pairs; narrow to_arrow_100k: no usable pairs; narrow to_arrow_1M: no usable pairs), not reportable until rerun.**
WEAK 44
