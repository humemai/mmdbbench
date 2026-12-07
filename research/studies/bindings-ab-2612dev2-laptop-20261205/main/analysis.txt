# score: bindings A/B on the released 26.11.1 pair (bindings 2f28a328be, engine a3a5d12457), laptop cores 6,7

Gating figure per pair: `total` (ingest) or `seconds` (udf, callbacks), ab.py --noise, ABBA, round 0 dropped, n >= 12 clean pairs, B/A > 1 = B costs more. Packages are scored separately. Reported = valid, not weak, and the pair's A/A is clean (CI inside [0.97, 1.03]) or the pair CI lies wholly outside the A/A CI. No difference only if the whole CI is inside the band.


## native

| comparison | A -> B | args | n | median B/A | 95% CI | A/A CI | median A, B | status | verdict |
|---|---|---|---|---|---|---|---|---|---|
| ingest | insert_columns -> insert_columns (A/A) | --rows 1000000 --shape mixed | 1 | - | - | - | 6.365, 6.317 s | WEAK | 1 clean pairs on total (need 12; rounds present 20, cap 20) |
| udf | python_function -> python_function (A/A) | --mode select --rows 1000000 | 12 | 0.999 | [0.995, 1.011] | - | 18.11, 18.19 s | REPORTED | A/A clean |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape mixed | 0 | - | - | - | 6.192, 6.038 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape numeric | 0 | - | - | - | 5.315, 5.351 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape temporal | 0 | - | - | - | 21.21, 35.64 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_columns+declared | --rows 1000000 --shape mixed | 3 | - | - | - | 6.247, 6.579 s | WEAK | 3 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_columns+declared | --rows 1000000 --shape numeric | 12 | 1.066 | [1.061, 1.069] | - | 5.221, 5.556 s | WEAK | its A/A pair (ingest-insert_columns-insert_columns-rows-1000000-shape-mixed) is WEAK: 1 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_columns+declared | --rows 1000000 --shape temporal | 3 | - | - | - | 21.21, 21.81 s | WEAK | 3 clean pairs on total (need 12; rounds present 9, cap 20) |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape mixed | 0 | - | - | - | 6.239, 6.093 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape numeric | 5 | - | - | - | 5.33, 5.397 s | WEAK | 5 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape temporal | 0 | - | - | - | 21.16, 35.49 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape mixed | 0 | - | - | - | 6.215, 6.087 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape numeric | 0 | - | - | - | 5.326, 5.364 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape temporal | 0 | - | - | - | 21.19, 35.56 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_pandas+declared | --rows 1000000 --shape mixed | 7 | 1.054 | [1.032, 1.061] | - | 6.093, 6.362 s | WEAK | 7 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_pandas+declared | --rows 1000000 --shape numeric | 12 | 1.052 | [1.049, 1.056] | - | 5.317, 5.59 s | WEAK | its A/A pair (ingest-insert_columns-insert_columns-rows-1000000-shape-mixed) is WEAK: 1 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_pandas+declared | --rows 1000000 --shape temporal | 0 | - | - | - | 35.39, 36 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape mixed | 0 | - | - | - | 6.036, 6.044 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape numeric | 0 | - | - | - | 5.298, 5.289 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape temporal | 12 | 0.992 | [0.989, 0.995] | - | 36.01, 35.81 s | WEAK | its A/A pair (ingest-insert_columns-insert_columns-rows-1000000-shape-mixed) is WEAK: 1 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape mixed | 0 | - | - | - | 6.646, 6.06 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape numeric | 0 | - | - | - | 5.903, 5.324 s | WEAK | 0 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape temporal | 4 | - | - | - | 19.99, 35.8 s | WEAK | 4 clean pairs on total (need 12; rounds present 20, cap 20) |
| udf | python_function -> python_function_det | --mode select --rows 100000 | 12 | 0.996 | [0.991, 1.001] | [0.995, 1.011] | 1.874, 1.86 s | REPORTED | no difference |
| udf | python_function -> python_function_det | --mode select --rows 1000000 | 12 | 0.994 | [0.984, 0.997] | [0.995, 1.011] | 18.26, 18.1 s | REPORTED | B faster |
| udf | python_function -> python_function_det | --mode where --rows 100000 | 12 | 0.997 | [0.992, 1.002] | [0.995, 1.011] | 1.623, 1.62 s | REPORTED | no difference |
| udf | python_function -> python_function_det | --mode where --rows 1000000 | 7 | 0.996 | [0.992, 1.005] | [0.995, 1.011] | 15.79, 15.77 s | WEAK | 7 clean pairs on seconds (need 12; rounds present 20, cap 20) |
| udf | python_function -> sql_expression | --mode select --rows 100000 | 12 | 0.124 | [0.123, 0.125] | [0.995, 1.011] | 1.868, 0.2308 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode select --rows 1000000 | 12 | 0.114 | [0.113, 0.115] | [0.995, 1.011] | 18.15, 2.064 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode where --rows 100000 | 12 | 0.041 | [0.041, 0.041] | [0.995, 1.011] | 1.624, 0.06645 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode where --rows 1000000 | 12 | 0.022 | [0.021, 0.022] | [0.995, 1.011] | 15.73, 0.3392 s | REPORTED | B faster |

## jvm

| comparison | A -> B | args | n | median B/A | 95% CI | A/A CI | median A, B | status | verdict |
|---|---|---|---|---|---|---|---|---|---|
| ingest | insert_columns -> insert_columns (A/A) | --rows 1000000 --shape mixed | 12 | 0.978 | [0.960, 1.037] | - | 7.058, 6.959 s | REPORTED | A/A noisy |
| udf | python_function -> python_function (A/A) | --mode select --rows 1000000 | 12 | 0.992 | [0.976, 1.007] | - | 17.64, 17.45 s | REPORTED | A/A clean |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape mixed | 12 | 0.897 | [0.832, 0.948] | [0.960, 1.037] | 6.759, 6.062 s | REPORTED | B faster |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape numeric | 12 | 0.978 | [0.939, 0.999] | [0.960, 1.037] | 4.162, 3.977 s | NOT REPORTED | A/A CI [0.960, 1.037] is outside [0.97, 1.03] and the pair CI [0.939, 0.999] overlaps it |
| ingest | insert_columns -> insert_arrow | --rows 1000000 --shape temporal | 12 | 0.835 | [0.826, 0.844] | [0.960, 1.037] | 15.66, 13.14 s | REPORTED | B faster |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape mixed | 5 | - | - | [0.960, 1.037] | 6.867, 5.89 s | WEAK | 5 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape numeric | 12 | 1.004 | [0.971, 1.015] | [0.960, 1.037] | 4.007, 3.912 s | NOT REPORTED | A/A CI [0.960, 1.037] is outside [0.97, 1.03] and the pair CI [0.971, 1.015] overlaps it |
| ingest | insert_columns -> insert_dataframe_pandas | --rows 1000000 --shape temporal | 12 | 0.830 | [0.806, 0.833] | [0.960, 1.037] | 15.63, 13 s | REPORTED | B faster |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape mixed | 12 | 0.865 | [0.833, 0.900] | [0.960, 1.037] | 6.847, 5.932 s | REPORTED | B faster |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape numeric | 12 | 1.006 | [0.938, 1.077] | [0.960, 1.037] | 4.066, 4.088 s | NOT REPORTED | A/A CI [0.960, 1.037] is outside [0.97, 1.03] and the pair CI [0.938, 1.077] overlaps it |
| ingest | insert_columns -> insert_dataframe_polars | --rows 1000000 --shape temporal | 12 | 0.828 | [0.811, 0.848] | [0.960, 1.037] | 15.59, 12.96 s | REPORTED | B faster |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape mixed | 12 | 1.046 | [0.962, 1.089] | [0.960, 1.037] | 5.805, 5.993 s | NOT REPORTED | A/A CI [0.960, 1.037] is outside [0.97, 1.03] and the pair CI [0.962, 1.089] overlaps it |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape numeric | 3 | - | - | [0.960, 1.037] | 3.963, 4.025 s | WEAK | 3 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_dataframe_pandas -> insert_dataframe_polars | --rows 1000000 --shape temporal | 9 | 1.003 | [0.992, 1.008] | [0.960, 1.037] | 13, 13.08 s | WEAK | 9 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape mixed | 5 | - | - | [0.960, 1.037] | 9.663, 5.916 s | WEAK | 5 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape numeric | 7 | 0.308 | [0.300, 0.322] | [0.960, 1.037] | 12.49, 3.947 s | WEAK | 7 clean pairs on total (need 12; rounds present 20, cap 20) |
| ingest | insert_many -> insert_dataframe_pandas | --rows 1000000 --shape temporal | 11 | 0.709 | [0.703, 0.720] | [0.960, 1.037] | 18.37, 13.01 s | WEAK | 11 clean pairs on total (need 12; rounds present 20, cap 20) |
| udf | python_function -> python_function_det | --mode select --rows 100000 | 12 | 0.967 | [0.938, 0.993] | [0.976, 1.007] | 2.328, 2.253 s | REPORTED | B faster |
| udf | python_function -> python_function_det | --mode select --rows 1000000 | 12 | 1.005 | [0.997, 1.021] | [0.976, 1.007] | 17.62, 17.76 s | REPORTED | no difference |
| udf | python_function -> python_function_det | --mode where --rows 100000 | 12 | 0.996 | [0.969, 1.043] | [0.976, 1.007] | 2.042, 2.026 s | REPORTED | not resolved |
| udf | python_function -> python_function_det | --mode where --rows 1000000 | 9 | 0.989 | [0.946, 1.018] | [0.976, 1.007] | 16.84, 17.09 s | WEAK | 9 clean pairs on seconds (need 12; rounds present 20, cap 20) |
| udf | python_function -> sql_expression | --mode select --rows 100000 | 12 | 0.295 | [0.280, 0.314] | [0.976, 1.007] | 2.271, 0.6885 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode select --rows 1000000 | 12 | 0.135 | [0.118, 0.147] | [0.976, 1.007] | 17.62, 2.4 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode where --rows 100000 | 12 | 0.209 | [0.204, 0.241] | [0.976, 1.007] | 2.04, 0.4341 s | REPORTED | B faster |
| udf | python_function -> sql_expression | --mode where --rows 1000000 | 12 | 0.069 | [0.065, 0.073] | [0.976, 1.007] | 17.38, 1.181 s | REPORTED | B faster |

## Summary

Pairs scored 56: reported 22 (of which A/A 3), WEAK 30, INVALID 0, NOT REPORTED 4.
Reported verdicts: B faster 15, B slower 0, no difference 3, not resolved 1.

**Result: 36 item(s) not reportable (first: native ingest insert_columns vs insert_arrow [--rows 1000000 --shape mixed]: WEAK: 0 clean pairs on total (need 12; rounds present 20, cap 20); native ingest insert_columns vs insert_arrow [--rows 1000000 --shape numeric]: WEAK: 0 clean pairs on total (need 12; rounds present 20, cap 20); native ingest insert_columns vs insert_arrow [--rows 1000000 --shape temporal]: WEAK: 0 clean pairs on total (need 12; rounds present 20, cap 20); native ingest insert_columns vs insert_columns [--rows 1000000 --shape mixed]: WEAK: 1 clean pairs on total (need 12; rounds present 20, cap 20)): rerun, report nothing for them.**
WEAK 36
