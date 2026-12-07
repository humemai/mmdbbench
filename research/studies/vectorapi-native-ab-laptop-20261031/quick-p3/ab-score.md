# ab.py score: vector index build and query in the native package, Highway (H0, H1) against the Java Vector API (P1, P3); one wheel (bindings 4d012f3114, engine e353330c5c), four libarcadedb.so images

Maximum heap seen: [15539] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. Every ratio is compared / reference: < 1 the compared arm is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the reference is; for qps > 1 the compared arm is faster. gate = the figure feeds the stop rule. The A/A column is Z against A (H0 against H0, the same bytes in two directories). H0 = the shipped image (GraalVM CE 25.4.4.1.1, Vector API off), P1/P3/H1 are built by GraalVM CE master e9274fd5f8 (25.6.0-dev).

QUICK variant (README "QUICK variant rule"): arms A C Z; n >= 7 clean pairs; claim levels only 'at least 2x slower', 'at least 2x faster' or 'less than 2x apart, no finer claim'; A/A must contain 1.00 or lie inside [0.90, 1.10]; no width rule.

## A/A control: H0 again (Z) against H0 (A)

| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |
|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 8 | 0.993 | [0.99, 0.996] | less than 2x apart, no finer claim |
| vec128 | fn_def_p50_ms | yes | 8 | 1 | [0.992, 1.02] | less than 2x apart, no finer claim |
| vec128 | fn_safe_p50_ms | yes | 8 | 1 | [0.99, 1.02] | less than 2x apart, no finer claim |
| vec128 | sql_def_p50_ms | yes | 8 | 1 | [0.994, 1.01] | less than 2x apart, no finer claim |
| vec128 | sql_safe_p50_ms | yes | 8 | 1 | [0.983, 1.01] | less than 2x apart, no finer claim |
| vec128 | fn_def_p99_ms |  | 8 | 0.989 | [0.903, 1.04] | less than 2x apart, no finer claim |
| vec128 | fn_def_qps |  | 8 | 0.995 | [0.989, 1.03] | less than 2x apart, no finer claim |
| vec128 | fn_safe_p99_ms |  | 8 | 0.992 | [0.974, 1.01] | less than 2x apart, no finer claim |
| vec128 | fn_safe_qps |  | 8 | 1 | [0.991, 1.01] | less than 2x apart, no finer claim |
| vec128 | peak_rss_build_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec128 | peak_rss_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec128 | safe_cost_fn_p50 |  | 8 | 1 | [0.988, 1.01] | less than 2x apart, no finer claim |
| vec128 | safe_cost_sql_p50 |  | 8 | 0.996 | [0.984, 1.01] | less than 2x apart, no finer claim |
| vec128 | sql_def_p99_ms |  | 8 | 0.985 | [0.951, 1.02] | less than 2x apart, no finer claim |
| vec128 | sql_def_qps |  | 8 | 1 | [0.983, 1.01] | less than 2x apart, no finer claim |
| vec128 | sql_safe_p99_ms |  | 8 | 0.999 | [0.966, 1.1] | less than 2x apart, no finer claim |
| vec128 | sql_safe_qps |  | 8 | 0.998 | [0.985, 1.02] | less than 2x apart, no finer claim |
| vec128 | vec_load_s |  | 8 | 0.989 | [0.899, 1] | less than 2x apart, no finer claim |
| vec768 | build_s | yes | 8 | 1 | [0.997, 1] | less than 2x apart, no finer claim |
| vec768 | fn_def_p50_ms | yes | 8 | 1 | [0.997, 1.02] | less than 2x apart, no finer claim |
| vec768 | fn_safe_p50_ms | yes | 8 | 1 | [0.993, 1.01] | less than 2x apart, no finer claim |
| vec768 | sql_def_p50_ms | yes | 8 | 0.998 | [0.996, 1.01] | less than 2x apart, no finer claim |
| vec768 | sql_safe_p50_ms | yes | 8 | 1 | [0.996, 1.01] | less than 2x apart, no finer claim |
| vec768 | fn_def_p99_ms |  | 8 | 0.996 | [0.992, 1.01] | less than 2x apart, no finer claim |
| vec768 | fn_def_qps |  | 8 | 0.999 | [0.983, 1] | less than 2x apart, no finer claim |
| vec768 | fn_safe_p99_ms |  | 8 | 0.99 | [0.978, 1.01] | less than 2x apart, no finer claim |
| vec768 | fn_safe_qps |  | 8 | 1 | [0.992, 1.01] | less than 2x apart, no finer claim |
| vec768 | peak_rss_build_mib |  | 8 | 1 | [0.999, 1] | less than 2x apart, no finer claim |
| vec768 | peak_rss_mib |  | 8 | 1 | [0.999, 1] | less than 2x apart, no finer claim |
| vec768 | safe_cost_fn_p50 |  | 8 | 0.995 | [0.972, 1.01] | less than 2x apart, no finer claim |
| vec768 | safe_cost_sql_p50 |  | 8 | 1 | [0.977, 1.01] | less than 2x apart, no finer claim |
| vec768 | sql_def_p99_ms |  | 8 | 0.996 | [0.9, 1.05] | less than 2x apart, no finer claim |
| vec768 | sql_def_qps |  | 8 | 0.998 | [0.981, 1.02] | less than 2x apart, no finer claim |
| vec768 | sql_safe_p99_ms |  | 8 | 0.999 | [0.972, 1.03] | less than 2x apart, no finer claim |
| vec768 | sql_safe_qps |  | 8 | 1 | [0.992, 1.01] | less than 2x apart, no finer claim |
| vec768 | vec_load_s |  | 8 | 1.01 | [0.977, 1.02] | less than 2x apart, no finer claim |
| vec1536 | build_s | yes | 8 | 1 | [1, 1.01] | less than 2x apart, no finer claim |
| vec1536 | fn_def_p50_ms | yes | 8 | 1 | [0.993, 1] | less than 2x apart, no finer claim |
| vec1536 | fn_safe_p50_ms | yes | 8 | 1 | [0.997, 1.01] | less than 2x apart, no finer claim |
| vec1536 | sql_def_p50_ms | yes | 8 | 1 | [0.989, 1.01] | less than 2x apart, no finer claim |
| vec1536 | sql_safe_p50_ms | yes | 8 | 1 | [0.988, 1.01] | less than 2x apart, no finer claim |
| vec1536 | fn_def_p99_ms |  | 8 | 1.04 | [1.01, 1.04] | less than 2x apart, no finer claim |
| vec1536 | fn_def_qps |  | 8 | 0.997 | [0.994, 1.01] | less than 2x apart, no finer claim |
| vec1536 | fn_safe_p99_ms |  | 8 | 0.996 | [0.977, 1.02] | less than 2x apart, no finer claim |
| vec1536 | fn_safe_qps |  | 8 | 0.993 | [0.99, 1] | less than 2x apart, no finer claim |
| vec1536 | peak_rss_build_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec1536 | peak_rss_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec1536 | safe_cost_fn_p50 |  | 8 | 1 | [0.999, 1.01] | less than 2x apart, no finer claim |
| vec1536 | safe_cost_sql_p50 |  | 8 | 1 | [0.988, 1.01] | less than 2x apart, no finer claim |
| vec1536 | sql_def_p99_ms |  | 8 | 1.05 | [0.938, 1.12] | less than 2x apart, no finer claim |
| vec1536 | sql_def_qps |  | 8 | 0.998 | [0.991, 1.01] | less than 2x apart, no finer claim |
| vec1536 | sql_safe_p99_ms |  | 8 | 0.97 | [0.946, 1.05] | less than 2x apart, no finer claim |
| vec1536 | sql_safe_qps |  | 8 | 1 | [0.986, 1.01] | less than 2x apart, no finer claim |
| vec1536 | vec_load_s |  | 8 | 1 | [0.995, 1.02] | less than 2x apart, no finer claim |

## P3 (Vector API on, x86-64-v3, Panama) against H0 (shipped, Highway): ratio = P3 / H0

| unit | figure | gate | clean pairs | median P3/H0 | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 8 | 6.35 | [6.33, 6.36] | P3 slower by at least 2x | clean |
| vec128 | fn_def_p50_ms | yes | 8 | 2.85 | [2.82, 2.9] | P3 slower by at least 2x | clean |
| vec128 | fn_safe_p50_ms | yes | 8 | 2.83 | [2.78, 2.84] | P3 slower by at least 2x | clean |
| vec128 | sql_def_p50_ms | yes | 8 | 3.56 | [3.54, 3.58] | P3 slower by at least 2x | clean |
| vec128 | sql_safe_p50_ms | yes | 8 | 3.56 | [3.52, 3.58] | P3 slower by at least 2x | clean |
| vec128 | fn_def_p99_ms |  | 8 | 3.19 | [2.85, 3.69] | P3 slower by at least 2x | clean |
| vec128 | fn_def_qps |  | 8 | 0.386 | [0.376, 0.39] | P3 slower by at least 2x | clean |
| vec128 | fn_safe_p99_ms |  | 8 | 4.44 | [4.17, 4.64] | P3 slower by at least 2x | clean |
| vec128 | fn_safe_qps |  | 8 | 0.348 | [0.345, 0.355] | P3 slower by at least 2x | clean |
| vec128 | peak_rss_build_mib |  | 8 | 1.25 | [1.24, 1.26] | less than 2x apart, no finer claim | clean |
| vec128 | peak_rss_mib |  | 8 | 1.27 | [1.26, 1.3] | less than 2x apart, no finer claim | clean |
| vec128 | safe_cost_fn_p50 |  | 8 | 0.985 | [0.979, 0.991] | less than 2x apart, no finer claim | clean |
| vec128 | safe_cost_sql_p50 |  | 8 | 1 | [0.997, 1.01] | less than 2x apart, no finer claim | clean |
| vec128 | sql_def_p99_ms |  | 8 | 4.99 | [4.66, 5.22] | P3 slower by at least 2x | clean |
| vec128 | sql_def_qps |  | 8 | 0.277 | [0.276, 0.279] | P3 slower by at least 2x | clean |
| vec128 | sql_safe_p99_ms |  | 8 | 4.83 | [4.71, 4.96] | P3 slower by at least 2x | clean |
| vec128 | sql_safe_qps |  | 8 | 0.276 | [0.275, 0.279] | P3 slower by at least 2x | clean |
| vec128 | vec_load_s |  | 8 | 0.932 | [0.846, 1.05] | less than 2x apart, no finer claim | clean |
| vec768 | build_s | yes | 8 | 17.7 | [17.6, 17.7] | P3 slower by at least 2x | clean |
| vec768 | fn_def_p50_ms | yes | 8 | 7.77 | [7.66, 7.81] | P3 slower by at least 2x | clean |
| vec768 | fn_safe_p50_ms | yes | 8 | 7.62 | [7.57, 7.74] | P3 slower by at least 2x | clean |
| vec768 | sql_def_p50_ms | yes | 8 | 10.2 | [10.1, 10.3] | P3 slower by at least 2x | clean |
| vec768 | sql_safe_p50_ms | yes | 8 | 10.2 | [10.2, 10.2] | P3 slower by at least 2x | clean |
| vec768 | fn_def_p99_ms |  | 8 | 5.65 | [5.59, 5.76] | P3 slower by at least 2x | clean |
| vec768 | fn_def_qps |  | 8 | 0.142 | [0.141, 0.145] | P3 slower by at least 2x | clean |
| vec768 | fn_safe_p99_ms |  | 8 | 5.75 | [5.6, 5.92] | P3 slower by at least 2x | clean |
| vec768 | fn_safe_qps |  | 8 | 0.138 | [0.137, 0.14] | P3 slower by at least 2x | clean |
| vec768 | peak_rss_build_mib |  | 8 | 1.1 | [1.1, 1.11] | less than 2x apart, no finer claim | clean |
| vec768 | peak_rss_mib |  | 8 | 1.06 | [1.05, 1.07] | less than 2x apart, no finer claim | clean |
| vec768 | safe_cost_fn_p50 |  | 8 | 0.992 | [0.961, 1] | less than 2x apart, no finer claim | clean |
| vec768 | safe_cost_sql_p50 |  | 8 | 1 | [0.987, 1.01] | less than 2x apart, no finer claim | clean |
| vec768 | sql_def_p99_ms |  | 8 | 10.4 | [9.4, 11.3] | P3 slower by at least 2x | clean |
| vec768 | sql_def_qps |  | 8 | 0.098 | [0.097, 0.1] | P3 slower by at least 2x | clean |
| vec768 | sql_safe_p99_ms |  | 8 | 7.83 | [7.75, 7.99] | P3 slower by at least 2x | clean |
| vec768 | sql_safe_qps |  | 8 | 0.12 | [0.118, 0.121] | P3 slower by at least 2x | clean |
| vec768 | vec_load_s |  | 8 | 0.908 | [0.883, 0.937] | less than 2x apart, no finer claim | clean |
| vec1536 | build_s | yes | 8 | 21 | [21, 21.2] | P3 slower by at least 2x | clean |
| vec1536 | fn_def_p50_ms | yes | 8 | 8.58 | [8.55, 8.64] | P3 slower by at least 2x | clean |
| vec1536 | fn_safe_p50_ms | yes | 8 | 8.53 | [8.5, 8.56] | P3 slower by at least 2x | clean |
| vec1536 | sql_def_p50_ms | yes | 8 | 11 | [11, 11.1] | P3 slower by at least 2x | clean |
| vec1536 | sql_safe_p50_ms | yes | 8 | 11 | [10.9, 11] | P3 slower by at least 2x | clean |
| vec1536 | fn_def_p99_ms |  | 8 | 7.5 | [7.36, 7.58] | P3 slower by at least 2x | clean |
| vec1536 | fn_def_qps |  | 8 | 0.122 | [0.121, 0.122] | P3 slower by at least 2x | clean |
| vec1536 | fn_safe_p99_ms |  | 8 | 7.43 | [7.31, 7.68] | P3 slower by at least 2x | clean |
| vec1536 | fn_safe_qps |  | 8 | 0.122 | [0.122, 0.123] | P3 slower by at least 2x | clean |
| vec1536 | peak_rss_build_mib |  | 8 | 1.12 | [1.12, 1.13] | less than 2x apart, no finer claim | clean |
| vec1536 | peak_rss_mib |  | 8 | 1.03 | [1.02, 1.03] | less than 2x apart, no finer claim | clean |
| vec1536 | safe_cost_fn_p50 |  | 8 | 0.994 | [0.984, 0.999] | less than 2x apart, no finer claim | clean |
| vec1536 | safe_cost_sql_p50 |  | 8 | 0.995 | [0.987, 1] | less than 2x apart, no finer claim | clean |
| vec1536 | sql_def_p99_ms |  | 8 | 9.52 | [8.89, 9.82] | P3 slower by at least 2x | clean |
| vec1536 | sql_def_qps |  | 8 | 0.094 | [0.093, 0.094] | P3 slower by at least 2x | clean |
| vec1536 | sql_safe_p99_ms |  | 8 | 10.6 | [10.4, 11] | P3 slower by at least 2x | clean |
| vec1536 | sql_safe_qps |  | 8 | 0.091 | [0.091, 0.092] | P3 slower by at least 2x | clean |
| vec1536 | vec_load_s |  | 8 | 0.9 | [0.896, 0.908] | less than 2x apart, no finer claim | clean |

## What each arm actually ran (kept runs; INFO provider and INFO lib lines)

| arm | role | runs | provider class | libarcadedb.so sha256 | lib_ok | jdk.incubator.vector in the image |
|---|---|---|---|---|---|---|
| A | H0 shipped image, Highway | 27 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `2c5acde00d331cad...` | True | True |
| C | P3 master, Vector API on, x86-64-v3, Panama | 27 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `8857f206ab995abd...` | True | True |
| Z | H0 again (A/A) | 27 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `2c5acde00d331cad...` | True | True |

## Absolute figures per arm (kept runs, rounds >= 1; H0 = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | H0 | P1 | P3 | H1 |
|---|---|---|---|---|---|
| vec128 | build_s | 1.35 [1.35, 1.35] n=16 | - | 8.59 [8.57, 8.61] n=8 | - |
| vec128 | vec_load_s | 0.0257 [0.0255, 0.0269] n=16 | - | 0.0247 [0.0239, 0.0271] n=8 | - |
| vec128 | peak_rss_build_mib | 170 [170, 170] n=16 | - | 212 [211, 214] n=8 | - |
| vec128 | peak_rss_mib | 170 [170, 170] n=16 | - | 215 [215, 221] n=8 | - |
| vec128 | fn_def_p50_ms | 0.351 [0.348, 0.353] n=16 | - | 1 [0.992, 1.01] n=8 | - |
| vec128 | fn_def_p99_ms | 0.559 [0.551, 0.569] n=16 | - | 1.76 [1.7, 2.02] n=8 | - |
| vec128 | fn_def_qps | 2.57e+03 [2.55e+03, 2.59e+03] n=16 | - | 986 [976, 993] n=8 | - |
| vec128 | fn_safe_p50_ms | 0.358 [0.356, 0.36] n=16 | - | 1.01 [1, 1.02] n=8 | - |
| vec128 | fn_safe_p99_ms | 0.423 [0.422, 0.428] n=16 | - | 1.91 [1.81, 1.95] n=8 | - |
| vec128 | fn_safe_qps | 2.8e+03 [2.78e+03, 2.81e+03] n=16 | - | 972 [960, 982] n=8 | - |
| vec128 | sql_def_p50_ms | 0.249 [0.249, 0.25] n=16 | - | 0.886 [0.884, 0.89] n=8 | - |
| vec128 | sql_def_p99_ms | 0.295 [0.291, 0.301] n=16 | - | 1.52 [1.45, 1.54] n=8 | - |
| vec128 | sql_def_qps | 4.04e+03 [4.02e+03, 4.05e+03] n=16 | - | 1.12e+03 [1.12e+03, 1.12e+03] n=8 | - |
| vec128 | sql_safe_p50_ms | 0.249 [0.248, 0.25] n=16 | - | 0.886 [0.884, 0.889] n=8 | - |
| vec128 | sql_safe_p99_ms | 0.288 [0.284, 0.294] n=16 | - | 1.41 [1.37, 1.43] n=8 | - |
| vec128 | sql_safe_qps | 4.05e+03 [4.03e+03, 4.07e+03] n=16 | - | 1.12e+03 [1.11e+03, 1.12e+03] n=8 | - |
| vec768 | build_s | 5.82 [5.81, 5.83] n=16 | - | 103 [103, 103] n=8 | - |
| vec768 | vec_load_s | 0.0786 [0.0783, 0.0796] n=16 | - | 0.0711 [0.0705, 0.0734] n=8 | - |
| vec768 | peak_rss_build_mib | 300 [300, 300] n=16 | - | 332 [330, 333] n=8 | - |
| vec768 | peak_rss_mib | 321 [321, 321] n=16 | - | 342 [339, 345] n=8 | - |
| vec768 | fn_def_p50_ms | 0.942 [0.939, 0.959] n=16 | - | 7.33 [7.3, 7.37] n=8 | - |
| vec768 | fn_def_p99_ms | 1.48 [1.47, 1.49] n=16 | - | 8.41 [8.27, 8.51] n=8 | - |
| vec768 | fn_def_qps | 956 [931, 960] n=16 | - | 136 [135, 136] n=8 | - |
| vec768 | fn_safe_p50_ms | 0.964 [0.959, 0.973] n=16 | - | 7.38 [7.32, 7.41] n=8 | - |
| vec768 | fn_safe_p99_ms | 1.51 [1.5, 1.51] n=16 | - | 8.67 [8.51, 8.9] n=8 | - |
| vec768 | fn_safe_qps | 978 [965, 981] n=16 | - | 135 [135, 135] n=8 | - |
| vec768 | sql_def_p50_ms | 0.693 [0.69, 0.698] n=16 | - | 7.04 [7.03, 7.06] n=8 | - |
| vec768 | sql_def_p99_ms | 0.792 [0.781, 0.844] n=16 | - | 8.3 [8.12, 8.89] n=8 | - |
| vec768 | sql_def_qps | 1.44e+03 [1.41e+03, 1.45e+03] n=16 | - | 141 [141, 142] n=8 | - |
| vec768 | sql_safe_p50_ms | 0.694 [0.692, 0.697] n=16 | - | 7.06 [7.04, 7.09] n=8 | - |
| vec768 | sql_safe_p99_ms | 1.03 [1.03, 1.04] n=16 | - | 8.12 [8, 8.15] n=8 | - |
| vec768 | sql_safe_qps | 1.18e+03 [1.18e+03, 1.19e+03] n=16 | - | 141 [141, 141] n=8 | - |
| vec1536 | build_s | 9.59 [9.56, 9.6] n=16 | - | 202 [201, 202] n=8 | - |
| vec1536 | vec_load_s | 0.131 [0.131, 0.132] n=16 | - | 0.118 [0.117, 0.119] n=8 | - |
| vec1536 | peak_rss_build_mib | 376 [376, 376] n=16 | - | 423 [422, 424] n=8 | - |
| vec1536 | peak_rss_mib | 438 [438, 438] n=16 | - | 452 [448, 453] n=8 | - |
| vec1536 | fn_def_p50_ms | 1.72 [1.71, 1.73] n=16 | - | 14.8 [14.7, 14.8] n=8 | - |
| vec1536 | fn_def_p99_ms | 2.22 [2.2, 2.25] n=16 | - | 16.3 [16.2, 16.6] n=8 | - |
| vec1536 | fn_def_qps | 556 [556, 557] n=16 | - | 67.7 [67.6, 67.8] n=8 | - |
| vec1536 | fn_safe_p50_ms | 1.74 [1.74, 1.75] n=16 | - | 14.9 [14.8, 14.9] n=8 | - |
| vec1536 | fn_safe_p99_ms | 2.23 [2.16, 2.26] n=16 | - | 16.5 [16.3, 16.7] n=8 | - |
| vec1536 | fn_safe_qps | 550 [547, 552] n=16 | - | 67.4 [67.3, 67.5] n=8 | - |
| vec1536 | sql_def_p50_ms | 1.3 [1.3, 1.3] n=16 | - | 14.4 [14.3, 14.4] n=8 | - |
| vec1536 | sql_def_p99_ms | 1.71 [1.67, 1.81] n=16 | - | 16 [15.9, 16.2] n=8 | - |
| vec1536 | sql_def_qps | 742 [741, 746] n=16 | - | 69.7 [69.6, 69.8] n=8 | - |
| vec1536 | sql_safe_p50_ms | 1.3 [1.3, 1.31] n=16 | - | 14.3 [14.3, 14.4] n=8 | - |
| vec1536 | sql_safe_p99_ms | 1.48 [1.45, 1.53] n=16 | - | 16 [15.8, 16.3] n=8 | - |
| vec1536 | sql_safe_qps | 764 [756, 768] n=16 | - | 69.8 [69.6, 69.8] n=8 | - |

## recall@10 on 300 queries per arm (reported, not timed; median [min, max] over the kept runs)

| unit | arm | fn default | fn safe | sql default | sql safe |
|---|---|---|---|---|---|
| vec128 | H0 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] |
| vec128 | P3 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] |
| vec768 | H0 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] |
| vec768 | P3 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] |
| vec1536 | H0 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] |
| vec1536 | P3 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] |

## Headline (QUICK rule): the Vector API image against the shipped Highway default, per unit

| unit | P3 (x86-64-v3) vs H0 |
|---|---|
| vec128 | Highway is at least 2x faster |
| vec768 | Highway is at least 2x faster |
| vec1536 | Highway is at least 2x faster |

## Rows for the native default-provider decision (generated; ratio compared / reference, 95% CI, verdict)

- **P3 (Vector API on, x86-64-v3, Panama) against H0 (shipped, Highway)**
  - Index build: 128-d SIFT, 100k build_s: 6.35 [6.33, 6.36] n=8, **P3 slower by at least 2x**
  - Index build: 768-d clustered, 100k build_s: 17.7 [17.6, 17.7] n=8, **P3 slower by at least 2x**
  - Index build: 1536-d clustered, 100k build_s: 21 [21, 21.2] n=8, **P3 slower by at least 2x**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 2.85 [2.82, 2.9] n=8, **P3 slower by at least 2x**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 3.56 [3.54, 3.58] n=8, **P3 slower by at least 2x**
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: 7.77 [7.66, 7.81] n=8, **P3 slower by at least 2x**
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: 10.2 [10.1, 10.3] n=8, **P3 slower by at least 2x**
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: 8.58 [8.55, 8.64] n=8, **P3 slower by at least 2x**
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: 11 [11, 11.1] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 2.83 [2.78, 2.84] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 3.56 [3.52, 3.58] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: 7.62 [7.57, 7.74] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: 10.2 [10.2, 10.2] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: 8.53 [8.5, 8.56] n=8, **P3 slower by at least 2x**
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: 11 [10.9, 11] n=8, **P3 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 3.19 [2.85, 3.69] n=8, **P3 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 4.44 [4.17, 4.64] n=8, **P3 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 4.99 [4.66, 5.22] n=8, **P3 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 4.83 [4.71, 4.96] n=8, **P3 slower by at least 2x**
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: 5.65 [5.59, 5.76] n=8, **P3 slower by at least 2x**
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: 5.75 [5.6, 5.92] n=8, **P3 slower by at least 2x**
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: 10.4 [9.4, 11.3] n=8, **P3 slower by at least 2x**
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: 7.83 [7.75, 7.99] n=8, **P3 slower by at least 2x**
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: 7.5 [7.36, 7.58] n=8, **P3 slower by at least 2x**
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: 7.43 [7.31, 7.68] n=8, **P3 slower by at least 2x**
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: 9.52 [8.89, 9.82] n=8, **P3 slower by at least 2x**
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: 10.6 [10.4, 11] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 0.386 [0.376, 0.39] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 0.348 [0.345, 0.355] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 0.277 [0.276, 0.279] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 0.276 [0.275, 0.279] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: 0.142 [0.141, 0.145] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: 0.138 [0.137, 0.14] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: 0.098 [0.097, 0.1] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: 0.12 [0.118, 0.121] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: 0.122 [0.121, 0.122] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: 0.122 [0.122, 0.123] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: 0.094 [0.093, 0.094] n=8, **P3 slower by at least 2x**
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: 0.091 [0.091, 0.092] n=8, **P3 slower by at least 2x**

ok
