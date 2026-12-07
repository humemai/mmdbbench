# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (released pair, bindings 2f28a328be, engine a3a5d12457, 26.11.1)

Maximum heap seen: native [15539] MiB, JVM [15544] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 11 | 3.09 | [2.99, 3.15] | JVM faster | 13 | 1 [0.998, 1] | clean |
| vec128 | fn_def_p50_ms | yes | 11 | 1.8 | [1.76, 1.84] | JVM faster | 13 | 1 [0.997, 1.01] | clean |
| vec128 | fn_safe_p50_ms | yes | 11 | 1.9 | [1.86, 1.95] | JVM faster | 13 | 0.998 [0.998, 1.01] | clean |
| vec128 | sql_def_p50_ms | yes | 11 | 1.49 | [1.47, 1.51] | JVM faster | 13 | 1 [0.996, 1.01] | clean |
| vec128 | sql_safe_p50_ms | yes | 11 | 1.57 | [1.54, 1.57] | JVM faster | 13 | 0.999 [0.993, 1.01] | clean |
| vec128 | fn_def_p99_ms |  | 11 | 1.73 | [1.71, 1.79] | JVM faster | 13 | 1 [0.994, 1.03] | clean |
| vec128 | fn_def_qps |  | 11 | 0.566 | [0.553, 0.585] | JVM faster | 13 | 1 [0.986, 1] | clean |
| vec128 | fn_safe_p99_ms |  | 11 | 1.86 | [1.81, 1.91] | JVM faster | 13 | 1 [0.976, 1.01] | clean |
| vec128 | fn_safe_qps |  | 11 | 0.522 | [0.517, 0.538] | JVM faster | 13 | 1 [0.991, 1] | clean |
| vec128 | peak_rss_build_mib |  | 11 | 0.646 | [0.405, 0.683] | native smaller | 13 | 1 [0.999, 1] | clean |
| vec128 | peak_rss_mib |  | 11 | 0.611 | [0.394, 0.643] | native smaller | 13 | 0.998 [0.978, 1] | clean |
| vec128 | safe_cost_fn_p50 |  | 11 | 1.05 | [1.04, 1.08] | JVM cheaper | 13 | 0.998 [0.995, 1] | clean |
| vec128 | safe_cost_sql_p50 |  | 11 | 1.05 | [1.04, 1.06] | JVM cheaper | 13 | 0.994 [0.986, 1.01] | clean |
| vec128 | sql_def_p99_ms |  | 11 | 1.42 | [1.39, 1.47] | JVM faster | 13 | 0.997 [0.966, 1.01] | clean |
| vec128 | sql_def_qps |  | 11 | 0.68 | [0.67, 0.689] | JVM faster | 13 | 0.999 [0.991, 1] | clean |
| vec128 | sql_safe_p99_ms |  | 11 | 1.6 | [1.55, 1.66] | JVM faster | 13 | 0.997 [0.988, 1.04] | clean |
| vec128 | sql_safe_qps |  | 11 | 0.612 | [0.608, 0.637] | JVM faster | 13 | 1 [0.989, 1.01] | clean |
| vec128 | vec_load_s |  | 11 | 0.597 | [0.573, 0.65] | native faster | 13 | 1 [0.898, 1.01] | clean |
| vec768 | build_s | yes | 12 | 5.65 | [5.65, 5.68] | JVM faster | 7 | 1 [0.998, 1] | NOT clean |
| vec768 | fn_def_p50_ms | yes | 12 | 2.23 | [2.16, 2.29] | JVM faster | 7 | 1.01 [0.996, 1.01] | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 12 | 2.4 | [2.34, 2.44] | JVM faster | 7 | 1 [1, 1.01] | NOT clean |
| vec768 | sql_def_p50_ms | yes | 12 | 1.62 | [1.59, 1.66] | JVM faster | 7 | 0.999 [0.997, 1.01] | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 12 | 1.72 | [1.67, 1.73] | JVM faster | 7 | 1 [0.993, 1.01] | NOT clean |
| vec768 | fn_def_p99_ms |  | 12 | 2.3 | [1.92, 2.5] | p99 inconclusive (wide) | 7 | 0.992 [0.986, 1.07] | NOT clean |
| vec768 | fn_def_qps |  | 12 | 0.459 | [0.436, 0.47] | JVM faster | 7 | 0.995 [0.988, 1] | NOT clean |
| vec768 | fn_safe_p99_ms |  | 12 | 2.21 | [2.17, 2.24] | JVM faster | 7 | 1 [0.988, 1.01] | NOT clean |
| vec768 | fn_safe_qps |  | 12 | 0.421 | [0.414, 0.43] | JVM faster | 7 | 0.998 [0.989, 1] | NOT clean |
| vec768 | peak_rss_build_mib |  | 12 | 0.737 | [0.682, 0.763] | native smaller | 7 | 0.995 [0.995, 1] | NOT clean |
| vec768 | peak_rss_mib |  | 12 | 0.614 | [0.562, 0.625] | native smaller | 7 | 0.995 [0.995, 1] | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 12 | 1.06 | [1.06, 1.08] | JVM cheaper | 7 | 1 [0.995, 1.01] | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 12 | 1.05 | [1.04, 1.06] | JVM cheaper | 7 | 0.999 [0.996, 1] | NOT clean |
| vec768 | sql_def_p99_ms |  | 12 | 1.66 | [1.62, 1.7] | JVM faster | 7 | 1 [0.996, 1.02] | NOT clean |
| vec768 | sql_def_qps |  | 12 | 0.616 | [0.6, 0.624] | JVM faster | 7 | 1 [0.988, 1] | NOT clean |
| vec768 | sql_safe_p99_ms |  | 12 | 1.77 | [1.75, 1.79] | JVM faster | 7 | 0.996 [0.99, 1] | NOT clean |
| vec768 | sql_safe_qps |  | 12 | 0.579 | [0.576, 0.594] | JVM faster | 7 | 0.997 [0.995, 1.01] | NOT clean |
| vec768 | vec_load_s |  | 12 | 1.14 | [1.12, 1.17] | JVM faster | 7 | 1.01 [0.999, 1.02] | NOT clean |
| vec1536 | build_s | yes | 9 | 6.06 | [6.06, 6.17] | too few pairs | 9 | 1 [0.998, 1] | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 9 | 2.7 | [2.65, 2.75] | too few pairs | 9 | 0.999 [0.976, 1] | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 9 | 2.72 | [2.68, 2.75] | too few pairs | 9 | 0.996 [0.992, 1] | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 9 | 1.97 | [1.89, 1.99] | too few pairs | 9 | 0.996 [0.974, 1.01] | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 9 | 2.02 | [2, 2.05] | too few pairs | 9 | 0.998 [0.991, 1] | NOT clean |
| vec1536 | fn_def_p99_ms |  | 9 | 2.97 | [2.49, 3.04] | too few pairs | 9 | 0.987 [0.972, 1] | NOT clean |
| vec1536 | fn_def_qps |  | 9 | 0.372 | [0.362, 0.414] | too few pairs | 9 | 1 [0.994, 1.02] | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 9 | 2.65 | [2.58, 2.66] | too few pairs | 9 | 0.992 [0.98, 1.01] | NOT clean |
| vec1536 | fn_safe_qps |  | 9 | 0.374 | [0.37, 0.375] | too few pairs | 9 | 1 [0.994, 1.01] | NOT clean |
| vec1536 | peak_rss_build_mib |  | 9 | 0.699 | [0.614, 0.758] | too few pairs | 9 | 1.01 [0.997, 1.03] | NOT clean |
| vec1536 | peak_rss_mib |  | 9 | 0.642 | [0.599, 0.697] | too few pairs | 9 | 1.01 [0.997, 1.03] | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 9 | 1.01 | [0.99, 1.02] | too few pairs | 9 | 1 [0.992, 1.01] | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 9 | 1.03 | [1.02, 1.05] | too few pairs | 9 | 0.995 [0.991, 1] | NOT clean |
| vec1536 | sql_def_p99_ms |  | 9 | 2.09 | [2.05, 2.11] | too few pairs | 9 | 0.997 [0.981, 1.01] | NOT clean |
| vec1536 | sql_def_qps |  | 9 | 0.502 | [0.495, 0.517] | too few pairs | 9 | 1 [0.989, 1.02] | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 9 | 2.19 | [2.09, 2.23] | too few pairs | 9 | 0.999 [0.988, 1.01] | NOT clean |
| vec1536 | sql_safe_qps |  | 9 | 0.488 | [0.484, 0.497] | too few pairs | 9 | 1 [0.997, 1.01] | NOT clean |
| vec1536 | vec_load_s |  | 9 | 1.37 | [1.34, 1.39] | too few pairs | 9 | 1.01 [0.984, 1.02] | NOT clean |

## native-hwy against native (default scalar provider) (amendment 2026-10-30): ratio = native-hwy / native-default; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/native-default | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 16 | 0.961 | [0.958, 0.969] | native-hwy faster | clean |
| vec128 | fn_def_p50_ms | yes | 16 | 0.733 | [0.728, 0.738] | native-hwy faster | clean |
| vec128 | fn_safe_p50_ms | yes | 16 | 0.731 | [0.727, 0.737] | native-hwy faster | clean |
| vec128 | sql_def_p50_ms | yes | 16 | 0.705 | [0.702, 0.71] | native-hwy faster | clean |
| vec128 | sql_safe_p50_ms | yes | 16 | 0.7 | [0.694, 0.704] | native-hwy faster | clean |
| vec128 | fn_def_p99_ms |  | 16 | 0.733 | [0.725, 0.74] | native-hwy faster | clean |
| vec128 | fn_def_qps |  | 16 | 1.36 | [1.35, 1.37] | native-hwy faster | clean |
| vec128 | fn_safe_p99_ms |  | 16 | 0.726 | [0.7, 0.734] | native-hwy faster | clean |
| vec128 | fn_safe_qps |  | 16 | 1.36 | [1.35, 1.37] | native-hwy faster | clean |
| vec128 | peak_rss_build_mib |  | 16 | 1.07 | [1.06, 1.07] | native-default smaller | clean |
| vec128 | peak_rss_mib |  | 16 | 1.09 | [1.07, 1.1] | native-default smaller | clean |
| vec128 | safe_cost_fn_p50 |  | 16 | 0.995 | [0.991, 1] | no difference | clean |
| vec128 | safe_cost_sql_p50 |  | 16 | 0.993 | [0.986, 1] | no difference | clean |
| vec128 | sql_def_p99_ms |  | 16 | 0.693 | [0.684, 0.711] | native-hwy faster | clean |
| vec128 | sql_def_qps |  | 16 | 1.42 | [1.41, 1.42] | native-hwy faster | clean |
| vec128 | sql_safe_p99_ms |  | 16 | 0.68 | [0.662, 0.71] | native-hwy faster | clean |
| vec128 | sql_safe_qps |  | 16 | 1.5 | [1.46, 1.51] | native-hwy faster | clean |
| vec128 | vec_load_s |  | 16 | 1.01 | [0.905, 1.02] | no difference | clean |
| vec768 | build_s | yes | 10 | 0.46 | [0.46, 0.462] | native-hwy faster | NOT clean |
| vec768 | fn_def_p50_ms | yes | 10 | 0.727 | [0.724, 0.731] | native-hwy faster | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 10 | 0.741 | [0.735, 0.743] | native-hwy faster | NOT clean |
| vec768 | sql_def_p50_ms | yes | 10 | 0.667 | [0.664, 0.67] | native-hwy faster | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 10 | 0.662 | [0.654, 0.668] | native-hwy faster | NOT clean |
| vec768 | fn_def_p99_ms |  | 10 | 0.813 | [0.804, 0.831] | native-hwy faster | NOT clean |
| vec768 | fn_def_qps |  | 10 | 1.35 | [1.34, 1.36] | native-hwy faster | NOT clean |
| vec768 | fn_safe_p99_ms |  | 10 | 0.716 | [0.704, 0.725] | native-hwy faster | NOT clean |
| vec768 | fn_safe_qps |  | 10 | 1.36 | [1.35, 1.36] | native-hwy faster | NOT clean |
| vec768 | peak_rss_build_mib |  | 10 | 1.07 | [1.07, 1.07] | native-default smaller | NOT clean |
| vec768 | peak_rss_mib |  | 10 | 1.07 | [1.07, 1.07] | native-default smaller | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 10 | 1.02 | [1.01, 1.02] | no difference | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 10 | 0.988 | [0.982, 1] | no difference | NOT clean |
| vec768 | sql_def_p99_ms |  | 10 | 0.667 | [0.663, 0.677] | native-hwy faster | NOT clean |
| vec768 | sql_def_qps |  | 10 | 1.5 | [1.49, 1.5] | native-hwy faster | NOT clean |
| vec768 | sql_safe_p99_ms |  | 10 | 0.658 | [0.654, 0.666] | native-hwy faster | NOT clean |
| vec768 | sql_safe_qps |  | 10 | 1.51 | [1.5, 1.53] | native-hwy faster | NOT clean |
| vec768 | vec_load_s |  | 10 | 1 | [0.994, 1.02] | no difference | NOT clean |
| vec1536 | build_s | yes | 10 | 0.399 | [0.398, 0.4] | native-hwy faster | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 10 | 0.658 | [0.65, 0.663] | native-hwy faster | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 10 | 0.652 | [0.648, 0.661] | native-hwy faster | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 10 | 0.552 | [0.548, 0.556] | native-hwy faster | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 10 | 0.554 | [0.551, 0.557] | native-hwy faster | NOT clean |
| vec1536 | fn_def_p99_ms |  | 10 | 0.744 | [0.72, 0.795] | native-hwy faster | NOT clean |
| vec1536 | fn_def_qps |  | 10 | 1.51 | [1.49, 1.53] | native-hwy faster | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 10 | 0.6 | [0.588, 0.623] | native-hwy faster | NOT clean |
| vec1536 | fn_safe_qps |  | 10 | 1.55 | [1.53, 1.56] | native-hwy faster | NOT clean |
| vec1536 | peak_rss_build_mib |  | 10 | 0.997 | [0.986, 1.05] | no difference | NOT clean |
| vec1536 | peak_rss_mib |  | 10 | 0.997 | [0.986, 1.05] | no difference | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 10 | 0.995 | [0.982, 1] | no difference | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 10 | 1 | [0.996, 1.01] | no difference | NOT clean |
| vec1536 | sql_def_p99_ms |  | 10 | 0.541 | [0.535, 0.55] | native-hwy faster | NOT clean |
| vec1536 | sql_def_qps |  | 10 | 1.82 | [1.8, 1.83] | native-hwy faster | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 10 | 0.546 | [0.541, 0.548] | native-hwy faster | NOT clean |
| vec1536 | sql_safe_qps |  | 10 | 1.81 | [1.8, 1.82] | native-hwy faster | NOT clean |
| vec1536 | vec_load_s |  | 10 | 0.974 | [0.951, 1.01] | no difference | NOT clean |

## native-hwy against the JVM wheel (amendment 2026-10-30): ratio = native-hwy / JVM; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/JVM | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 12 | 2.94 | [2.84, 3.01] | JVM faster | clean |
| vec128 | fn_def_p50_ms | yes | 12 | 1.3 | [1.28, 1.34] | JVM faster | clean |
| vec128 | fn_safe_p50_ms | yes | 12 | 1.39 | [1.34, 1.41] | JVM faster | clean |
| vec128 | sql_def_p50_ms | yes | 12 | 1.04 | [1.03, 1.06] | JVM faster | clean |
| vec128 | sql_safe_p50_ms | yes | 12 | 1.09 | [1.08, 1.1] | JVM faster | clean |
| vec128 | fn_def_p99_ms |  | 12 | 1.25 | [1.21, 1.27] | JVM faster | clean |
| vec128 | fn_def_qps |  | 12 | 0.776 | [0.76, 0.797] | JVM faster | clean |
| vec128 | fn_safe_p99_ms |  | 12 | 1.32 | [1.26, 1.37] | JVM faster | clean |
| vec128 | fn_safe_qps |  | 12 | 0.715 | [0.706, 0.742] | JVM faster | clean |
| vec128 | peak_rss_build_mib |  | 12 | 0.689 | [0.525, 0.713] | native-hwy smaller | clean |
| vec128 | peak_rss_mib |  | 12 | 0.644 | [0.501, 0.685] | native-hwy smaller | clean |
| vec128 | safe_cost_fn_p50 |  | 12 | 1.04 | [1.03, 1.08] | JVM cheaper | clean |
| vec128 | safe_cost_sql_p50 |  | 12 | 1.04 | [1.03, 1.05] | JVM cheaper | clean |
| vec128 | sql_def_p99_ms |  | 12 | 0.989 | [0.964, 1.01] | no difference | clean |
| vec128 | sql_def_qps |  | 12 | 0.97 | [0.941, 0.984] | JVM faster | clean |
| vec128 | sql_safe_p99_ms |  | 12 | 1.08 | [1.05, 1.12] | JVM faster | clean |
| vec128 | sql_safe_qps |  | 12 | 0.921 | [0.911, 0.96] | JVM faster | clean |
| vec128 | vec_load_s |  | 12 | 0.599 | [0.549, 0.62] | native-hwy faster | clean |
| vec768 | build_s | yes | 12 | 2.6 | [2.59, 2.61] | JVM faster | NOT clean |
| vec768 | fn_def_p50_ms | yes | 12 | 1.64 | [1.61, 1.67] | JVM faster | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 12 | 1.8 | [1.74, 1.8] | JVM faster | NOT clean |
| vec768 | sql_def_p50_ms | yes | 12 | 1.09 | [1.05, 1.11] | JVM faster | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 12 | 1.14 | [1.11, 1.15] | JVM faster | NOT clean |
| vec768 | fn_def_p99_ms |  | 12 | 1.93 | [1.57, 2.04] | JVM faster | NOT clean |
| vec768 | fn_def_qps |  | 12 | 0.615 | [0.591, 0.635] | JVM faster | NOT clean |
| vec768 | fn_safe_p99_ms |  | 12 | 1.59 | [1.56, 1.6] | JVM faster | NOT clean |
| vec768 | fn_safe_qps |  | 12 | 0.568 | [0.562, 0.581] | JVM faster | NOT clean |
| vec768 | peak_rss_build_mib |  | 12 | 0.745 | [0.678, 0.814] | native-hwy smaller | NOT clean |
| vec768 | peak_rss_mib |  | 12 | 0.644 | [0.597, 0.675] | native-hwy smaller | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 12 | 1.08 | [1.08, 1.09] | JVM cheaper | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 12 | 1.05 | [1.03, 1.06] | JVM cheaper | NOT clean |
| vec768 | sql_def_p99_ms |  | 12 | 1.12 | [1.08, 1.14] | JVM faster | NOT clean |
| vec768 | sql_def_qps |  | 12 | 0.915 | [0.895, 0.938] | JVM faster | NOT clean |
| vec768 | sql_safe_p99_ms |  | 12 | 1.17 | [1.16, 1.19] | JVM faster | NOT clean |
| vec768 | sql_safe_qps |  | 12 | 0.868 | [0.863, 0.891] | JVM faster | NOT clean |
| vec768 | vec_load_s |  | 12 | 1.15 | [1.14, 1.18] | JVM faster | NOT clean |
| vec1536 | build_s | yes | 12 | 2.42 | [2.42, 2.44] | JVM faster | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 12 | 1.78 | [1.77, 1.8] | JVM faster | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 12 | 1.77 | [1.77, 1.78] | JVM faster | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 12 | 1.09 | [1.07, 1.09] | JVM faster | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 12 | 1.12 | [1.11, 1.13] | JVM faster | NOT clean |
| vec1536 | fn_def_p99_ms |  | 12 | 2.18 | [2.13, 2.27] | JVM faster | NOT clean |
| vec1536 | fn_def_qps |  | 12 | 0.555 | [0.551, 0.598] | JVM faster | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 12 | 1.56 | [1.55, 1.6] | JVM faster | NOT clean |
| vec1536 | fn_safe_qps |  | 12 | 0.577 | [0.575, 0.579] | JVM faster | NOT clean |
| vec1536 | peak_rss_build_mib |  | 12 | 0.71 | [0.666, 0.745] | native-hwy smaller | NOT clean |
| vec1536 | peak_rss_mib |  | 12 | 0.657 | [0.643, 0.692] | native-hwy smaller | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 12 | 0.993 | [0.989, 1] | no difference | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 12 | 1.04 | [1.02, 1.05] | JVM cheaper | NOT clean |
| vec1536 | sql_def_p99_ms |  | 12 | 1.13 | [1.11, 1.14] | JVM faster | NOT clean |
| vec1536 | sql_def_qps |  | 12 | 0.912 | [0.907, 0.924] | JVM faster | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 12 | 1.18 | [1.16, 1.21] | JVM faster | NOT clean |
| vec1536 | sql_safe_qps |  | 12 | 0.89 | [0.88, 0.892] | JVM faster | NOT clean |
| vec1536 | vec_load_s |  | 12 | 1.33 | [1.29, 1.36] | JVM faster | NOT clean |

## Provider actually used per arm (kept runs; from `arcadedb_n_diag` on native, `VectorizationProvider.getInstance()` on the JVM)

| arm | role | runs | provider class | util support | isa |
|---|---|---|---|---|---|
| A | native, default provider | 61 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| Z | native, default provider (A/A) | 61 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| H | native, ARCADEDB_VECTOR_PROVIDER=native | 61 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `io.github.jbellis.jvector.vector.NativeVectorUtilSupport128` | `null` |
| B | JVM wheel | 61 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `io.github.jbellis.jvector.vector.PanamaVectorUtilSupport` | `jvm` |

## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | native (default provider) | native-hwy | JVM |
|---|---|---|---|---|
| vec128 | build_s | 124 [123, 125] n=40 | 120 [118, 122] n=20 | 40.9 [40, 42] n=20 |
| vec128 | vec_load_s | 0.48 [0.476, 0.487] n=40 | 0.488 [0.482, 0.49] n=20 | 0.846 [0.81, 0.875] n=20 |
| vec128 | peak_rss_build_mib | 543 [542, 544] n=40 | 582 [577, 583] n=20 | 861 [833, 1.29e+03] n=20 |
| vec128 | peak_rss_mib | 554 [547, 555] n=40 | 595 [586, 604] n=20 | 927 [883, 1.32e+03] n=20 |
| vec128 | fn_def_p50_ms | 0.805 [0.799, 0.814] n=40 | 0.592 [0.586, 0.605] n=20 | 0.453 [0.443, 0.461] n=20 |
| vec128 | fn_def_p99_ms | 1.03 [1.01, 1.04] n=40 | 0.76 [0.734, 0.777] n=20 | 0.596 [0.585, 0.612] n=20 |
| vec128 | fn_def_qps | 1.26e+03 [1.25e+03, 1.28e+03] n=40 | 1.7e+03 [1.68e+03, 1.74e+03] n=20 | 2.2e+03 [2.17e+03, 2.27e+03] n=20 |
| vec128 | fn_safe_p50_ms | 0.805 [0.802, 0.817] n=40 | 0.59 [0.589, 0.605] n=20 | 0.425 [0.418, 0.447] n=20 |
| vec128 | fn_safe_p99_ms | 1.03 [1.01, 1.05] n=40 | 0.74 [0.73, 0.779] n=20 | 0.554 [0.534, 0.581] n=20 |
| vec128 | fn_safe_qps | 1.27e+03 [1.25e+03, 1.27e+03] n=40 | 1.72e+03 [1.68e+03, 1.73e+03] n=20 | 2.41e+03 [2.28e+03, 2.45e+03] n=20 |
| vec128 | sql_def_p50_ms | 0.714 [0.711, 0.722] n=40 | 0.506 [0.501, 0.514] n=20 | 0.483 [0.478, 0.502] n=20 |
| vec128 | sql_def_p99_ms | 0.916 [0.907, 0.934] n=40 | 0.641 [0.63, 0.69] n=20 | 0.654 [0.639, 0.674] n=20 |
| vec128 | sql_def_qps | 1.43e+03 [1.42e+03, 1.44e+03] n=40 | 2.01e+03 [1.99e+03, 2.03e+03] n=20 | 2.08e+03 [2.01e+03, 2.12e+03] n=20 |
| vec128 | sql_safe_p50_ms | 0.723 [0.718, 0.729] n=40 | 0.505 [0.501, 0.524] n=20 | 0.472 [0.457, 0.491] n=20 |
| vec128 | sql_safe_p99_ms | 0.939 [0.929, 0.948] n=40 | 0.631 [0.624, 0.681] n=20 | 0.601 [0.589, 0.616] n=20 |
| vec128 | sql_safe_qps | 1.35e+03 [1.34e+03, 1.36e+03] n=40 | 2.03e+03 [1.94e+03, 2.04e+03] n=20 | 2.14e+03 [2.06e+03, 2.2e+03] n=20 |
| vec768 | build_s | 540 [540, 545] n=38 | 249 [248, 256] n=19 | 95.9 [95.1, 97.5] n=19 |
| vec768 | vec_load_s | 1.8 [1.78, 1.81] n=38 | 1.81 [1.78, 1.81] n=19 | 1.55 [1.52, 1.57] n=19 |
| vec768 | peak_rss_build_mib | 1.68e+03 [1.68e+03, 1.69e+03] n=38 | 1.8e+03 [1.8e+03, 1.81e+03] n=19 | 2.42e+03 [2.24e+03, 2.61e+03] n=19 |
| vec768 | peak_rss_mib | 1.68e+03 [1.68e+03, 1.69e+03] n=38 | 1.8e+03 [1.8e+03, 1.81e+03] n=19 | 2.79e+03 [2.69e+03, 3.09e+03] n=19 |
| vec768 | fn_def_p50_ms | 0.922 [0.919, 0.927] n=38 | 0.672 [0.668, 0.685] n=19 | 0.413 [0.406, 0.429] n=19 |
| vec768 | fn_def_p99_ms | 2.17 [2.16, 2.21] n=38 | 1.79 [1.76, 1.85] n=19 | 0.96 [0.888, 1.14] n=19 |
| vec768 | fn_def_qps | 987 [981, 990] n=38 | 1.33e+03 [1.31e+03, 1.34e+03] n=19 | 2.14e+03 [2.06e+03, 2.19e+03] n=19 |
| vec768 | fn_safe_p50_ms | 0.945 [0.942, 0.952] n=38 | 0.7 [0.695, 0.713] n=19 | 0.396 [0.386, 0.408] n=19 |
| vec768 | fn_safe_p99_ms | 1.62 [1.61, 1.64] n=38 | 1.17 [1.15, 1.21] n=19 | 0.732 [0.725, 0.755] n=19 |
| vec768 | fn_safe_qps | 1.01e+03 [999, 1.01e+03] n=38 | 1.36e+03 [1.34e+03, 1.38e+03] n=19 | 2.38e+03 [2.32e+03, 2.44e+03] n=19 |
| vec768 | sql_def_p50_ms | 0.735 [0.731, 0.739] n=38 | 0.489 [0.487, 0.502] n=19 | 0.454 [0.446, 0.463] n=19 |
| vec768 | sql_def_p99_ms | 1.36 [1.35, 1.37] n=38 | 0.916 [0.907, 0.93] n=19 | 0.828 [0.806, 0.855] n=19 |
| vec768 | sql_def_qps | 1.29e+03 [1.28e+03, 1.29e+03] n=38 | 1.93e+03 [1.87e+03, 1.93e+03] n=19 | 2.09e+03 [2.03e+03, 2.13e+03] n=19 |
| vec768 | sql_safe_p50_ms | 0.733 [0.729, 0.737] n=38 | 0.485 [0.482, 0.489] n=19 | 0.429 [0.42, 0.437] n=19 |
| vec768 | sql_safe_p99_ms | 1.36 [1.35, 1.37] n=38 | 0.908 [0.893, 0.915] n=19 | 0.772 [0.762, 0.793] n=19 |
| vec768 | sql_safe_qps | 1.29e+03 [1.28e+03, 1.3e+03] n=38 | 1.95e+03 [1.93e+03, 1.96e+03] n=19 | 2.19e+03 [2.16e+03, 2.26e+03] n=19 |
| vec1536 | build_s | 1.02e+03 [1.01e+03, 1.02e+03] n=38 | 406 [404, 414] n=19 | 167 [167, 169] n=19 |
| vec1536 | vec_load_s | 3.32 [3.3, 3.35] n=38 | 3.25 [3.19, 3.35] n=19 | 2.43 [2.41, 2.45] n=19 |
| vec1536 | peak_rss_build_mib | 3.09e+03 [3.07e+03, 3.1e+03] n=38 | 3.1e+03 [3.03e+03, 3.21e+03] n=19 | 4.31e+03 [4.24e+03, 4.46e+03] n=19 |
| vec1536 | peak_rss_mib | 3.09e+03 [3.07e+03, 3.1e+03] n=38 | 3.1e+03 [3.03e+03, 3.21e+03] n=19 | 4.75e+03 [4.57e+03, 4.85e+03] n=19 |
| vec1536 | fn_def_p50_ms | 1.61 [1.6, 1.64] n=38 | 1.06 [1.06, 1.08] n=19 | 0.598 [0.592, 0.615] n=19 |
| vec1536 | fn_def_p99_ms | 4.19 [4.15, 4.26] n=38 | 3.12 [3.07, 3.27] n=19 | 1.43 [1.4, 1.46] n=19 |
| vec1536 | fn_def_qps | 549 [540, 551] n=38 | 825 [816, 834] n=19 | 1.45e+03 [1.42e+03, 1.49e+03] n=19 |
| vec1536 | fn_safe_p50_ms | 1.57 [1.56, 1.59] n=38 | 1.03 [1.02, 1.05] n=19 | 0.583 [0.577, 0.598] n=19 |
| vec1536 | fn_safe_p99_ms | 3.3 [3.26, 3.33] n=38 | 2 [1.97, 2.04] n=19 | 1.26 [1.26, 1.33] n=19 |
| vec1536 | fn_safe_qps | 588 [580, 590] n=38 | 899 [882, 910] n=19 | 1.56e+03 [1.52e+03, 1.58e+03] n=19 |
| vec1536 | sql_def_p50_ms | 1.24 [1.24, 1.26] n=38 | 0.691 [0.684, 0.711] n=19 | 0.644 [0.633, 0.655] n=19 |
| vec1536 | sql_def_p99_ms | 2.82 [2.8, 2.84] n=38 | 1.54 [1.52, 1.57] n=19 | 1.37 [1.34, 1.39] n=19 |
| vec1536 | sql_def_qps | 730 [723, 732] n=38 | 1.32e+03 [1.28e+03, 1.33e+03] n=19 | 1.43e+03 [1.41e+03, 1.45e+03] n=19 |
| vec1536 | sql_safe_p50_ms | 1.24 [1.24, 1.25] n=38 | 0.692 [0.686, 0.704] n=19 | 0.616 [0.613, 0.638] n=19 |
| vec1536 | sql_safe_p99_ms | 2.82 [2.8, 2.84] n=38 | 1.54 [1.53, 1.56] n=19 | 1.3 [1.28, 1.35] n=19 |
| vec1536 | sql_safe_qps | 731 [724, 733] n=38 | 1.31e+03 [1.3e+03, 1.32e+03] n=19 | 1.48e+03 [1.44e+03, 1.49e+03] n=19 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 1 [1, 1] n=40 | 1.01 [1, 1.01] n=40 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec128 | native-hwy | 1 [0.998, 1.01] n=20 | 1 [0.998, 1] n=20 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec128 | JVM | 0.958 [0.935, 0.968] n=20 | 0.963 [0.956, 0.968] n=20 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec768 | native | 1.03 [1.02, 1.03] n=38 | 0.997 [0.992, 0.998] n=38 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native-hwy | 1.05 [1.04, 1.05] n=19 | 0.986 [0.979, 0.993] n=19 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | JVM | 0.964 [0.956, 0.967] n=19 | 0.956 [0.947, 0.963] n=19 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec1536 | native | 0.975 [0.972, 0.977] n=38 | 0.999 [0.997, 1] n=38 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |
| vec1536 | native-hwy | 0.969 [0.963, 0.973] n=19 | 1 [0.998, 1] n=19 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |
| vec1536 | JVM | 0.973 [0.966, 0.979] n=19 | 0.968 [0.96, 0.976] n=19 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |

## Rows of the `which-package` decision table, vector part (generated; native / JVM, 95% CI, verdict)

- **Index build**
  - 128-d SIFT, 100k build_s: 3.09 [2.99, 3.15] n=11, **JVM faster**
  - 768-d clustered, 100k build_s: 5.65 [5.65, 5.68] n=12, **JVM faster**
  - 1536-d clustered, 100k build_s: 6.06 [6.06, 6.17] n=9, **too few pairs**
- **Search latency p50, default beam**
  - 128-d SIFT, 100k fn_def_p50_ms: 1.8 [1.76, 1.84] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_def_p50_ms: 1.49 [1.47, 1.51] n=11, **JVM faster**
  - 768-d clustered, 100k fn_def_p50_ms: 2.23 [2.16, 2.29] n=12, **JVM faster**
  - 768-d clustered, 100k sql_def_p50_ms: 1.62 [1.59, 1.66] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_def_p50_ms: 2.7 [2.65, 2.75] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_def_p50_ms: 1.97 [1.89, 1.99] n=9, **too few pairs**
- **Search latency p50, safe beam (efSearch 100)**
  - 128-d SIFT, 100k fn_safe_p50_ms: 1.9 [1.86, 1.95] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_safe_p50_ms: 1.57 [1.54, 1.57] n=11, **JVM faster**
  - 768-d clustered, 100k fn_safe_p50_ms: 2.4 [2.34, 2.44] n=12, **JVM faster**
  - 768-d clustered, 100k sql_safe_p50_ms: 1.72 [1.67, 1.73] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_safe_p50_ms: 2.72 [2.68, 2.75] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_safe_p50_ms: 2.02 [2, 2.05] n=9, **too few pairs**
- **Search latency p99 (reported)**
  - 128-d SIFT, 100k fn_def_p99_ms: 1.73 [1.71, 1.79] n=11, **JVM faster**
  - 128-d SIFT, 100k fn_safe_p99_ms: 1.86 [1.81, 1.91] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_def_p99_ms: 1.42 [1.39, 1.47] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_safe_p99_ms: 1.6 [1.55, 1.66] n=11, **JVM faster**
  - 768-d clustered, 100k fn_def_p99_ms: 2.3 [1.92, 2.5] n=12, **p99 inconclusive (wide)**
  - 768-d clustered, 100k fn_safe_p99_ms: 2.21 [2.17, 2.24] n=12, **JVM faster**
  - 768-d clustered, 100k sql_def_p99_ms: 1.66 [1.62, 1.7] n=12, **JVM faster**
  - 768-d clustered, 100k sql_safe_p99_ms: 1.77 [1.75, 1.79] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_def_p99_ms: 2.97 [2.49, 3.04] n=9, **too few pairs**
  - 1536-d clustered, 100k fn_safe_p99_ms: 2.65 [2.58, 2.66] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_def_p99_ms: 2.09 [2.05, 2.11] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_safe_p99_ms: 2.19 [2.09, 2.23] n=9, **too few pairs**
- **Search throughput, serial (reported)**
  - 128-d SIFT, 100k fn_def_qps: 0.566 [0.553, 0.585] n=11, **JVM faster**
  - 128-d SIFT, 100k fn_safe_qps: 0.522 [0.517, 0.538] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_def_qps: 0.68 [0.67, 0.689] n=11, **JVM faster**
  - 128-d SIFT, 100k sql_safe_qps: 0.612 [0.608, 0.637] n=11, **JVM faster**
  - 768-d clustered, 100k fn_def_qps: 0.459 [0.436, 0.47] n=12, **JVM faster**
  - 768-d clustered, 100k fn_safe_qps: 0.421 [0.414, 0.43] n=12, **JVM faster**
  - 768-d clustered, 100k sql_def_qps: 0.616 [0.6, 0.624] n=12, **JVM faster**
  - 768-d clustered, 100k sql_safe_qps: 0.579 [0.576, 0.594] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_def_qps: 0.372 [0.362, 0.414] n=9, **too few pairs**
  - 1536-d clustered, 100k fn_safe_qps: 0.374 [0.37, 0.375] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_def_qps: 0.502 [0.495, 0.517] n=9, **too few pairs**
  - 1536-d clustered, 100k sql_safe_qps: 0.488 [0.484, 0.497] n=9, **too few pairs**
- **Peak memory (reported)**
  - 128-d SIFT, 100k peak_rss_build_mib: 0.646 [0.405, 0.683] n=11, **native smaller**
  - 128-d SIFT, 100k peak_rss_mib: 0.611 [0.394, 0.643] n=11, **native smaller**
  - 768-d clustered, 100k peak_rss_build_mib: 0.737 [0.682, 0.763] n=12, **native smaller**
  - 768-d clustered, 100k peak_rss_mib: 0.614 [0.562, 0.625] n=12, **native smaller**
  - 1536-d clustered, 100k peak_rss_build_mib: 0.699 [0.614, 0.758] n=9, **too few pairs**
  - 1536-d clustered, 100k peak_rss_mib: 0.642 [0.599, 0.697] n=9, **too few pairs**
- **Cost factor of the safe beam, native / JVM (reported)**
  - 128-d SIFT, 100k safe_cost_fn_p50: 1.05 [1.04, 1.08] n=11, **JVM cheaper**
  - 128-d SIFT, 100k safe_cost_sql_p50: 1.05 [1.04, 1.06] n=11, **JVM cheaper**
  - 768-d clustered, 100k safe_cost_fn_p50: 1.06 [1.06, 1.08] n=12, **JVM cheaper**
  - 768-d clustered, 100k safe_cost_sql_p50: 1.05 [1.04, 1.06] n=12, **JVM cheaper**
  - 1536-d clustered, 100k safe_cost_fn_p50: 1.01 [0.99, 1.02] n=9, **too few pairs**
  - 1536-d clustered, 100k safe_cost_sql_p50: 1.03 [1.02, 1.05] n=9, **too few pairs**

## Native-hwy rows (generated; ratio native-hwy / native-default and native-hwy / JVM, 95% CI, verdict)

- **native-hwy against native (default scalar provider)**
  - Index build: 128-d SIFT, 100k build_s: 0.961 [0.958, 0.969] n=16, **native-hwy faster**
  - Index build: 768-d clustered, 100k build_s: 0.46 [0.46, 0.462] n=10, **native-hwy faster**
  - Index build: 1536-d clustered, 100k build_s: 0.399 [0.398, 0.4] n=10, **native-hwy faster**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 0.733 [0.728, 0.738] n=16, **native-hwy faster**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 0.705 [0.702, 0.71] n=16, **native-hwy faster**
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: 0.727 [0.724, 0.731] n=10, **native-hwy faster**
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: 0.667 [0.664, 0.67] n=10, **native-hwy faster**
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: 0.658 [0.65, 0.663] n=10, **native-hwy faster**
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: 0.552 [0.548, 0.556] n=10, **native-hwy faster**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 0.731 [0.727, 0.737] n=16, **native-hwy faster**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 0.7 [0.694, 0.704] n=16, **native-hwy faster**
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: 0.741 [0.735, 0.743] n=10, **native-hwy faster**
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: 0.662 [0.654, 0.668] n=10, **native-hwy faster**
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: 0.652 [0.648, 0.661] n=10, **native-hwy faster**
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: 0.554 [0.551, 0.557] n=10, **native-hwy faster**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 0.733 [0.725, 0.74] n=16, **native-hwy faster**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 0.726 [0.7, 0.734] n=16, **native-hwy faster**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 0.693 [0.684, 0.711] n=16, **native-hwy faster**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 0.68 [0.662, 0.71] n=16, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: 0.813 [0.804, 0.831] n=10, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: 0.716 [0.704, 0.725] n=10, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: 0.667 [0.663, 0.677] n=10, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: 0.658 [0.654, 0.666] n=10, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: 0.744 [0.72, 0.795] n=10, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: 0.6 [0.588, 0.623] n=10, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: 0.541 [0.535, 0.55] n=10, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: 0.546 [0.541, 0.548] n=10, **native-hwy faster**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 1.36 [1.35, 1.37] n=16, **native-hwy faster**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 1.36 [1.35, 1.37] n=16, **native-hwy faster**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 1.42 [1.41, 1.42] n=16, **native-hwy faster**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 1.5 [1.46, 1.51] n=16, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: 1.35 [1.34, 1.36] n=10, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: 1.36 [1.35, 1.36] n=10, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: 1.5 [1.49, 1.5] n=10, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: 1.51 [1.5, 1.53] n=10, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: 1.51 [1.49, 1.53] n=10, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: 1.55 [1.53, 1.56] n=10, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: 1.82 [1.8, 1.83] n=10, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: 1.81 [1.8, 1.82] n=10, **native-hwy faster**
- **native-hwy against the JVM wheel**
  - Index build: 128-d SIFT, 100k build_s: 2.94 [2.84, 3.01] n=12, **JVM faster**
  - Index build: 768-d clustered, 100k build_s: 2.6 [2.59, 2.61] n=12, **JVM faster**
  - Index build: 1536-d clustered, 100k build_s: 2.42 [2.42, 2.44] n=12, **JVM faster**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 1.3 [1.28, 1.34] n=12, **JVM faster**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 1.04 [1.03, 1.06] n=12, **JVM faster**
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: 1.64 [1.61, 1.67] n=12, **JVM faster**
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: 1.09 [1.05, 1.11] n=12, **JVM faster**
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: 1.78 [1.77, 1.8] n=12, **JVM faster**
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: 1.09 [1.07, 1.09] n=12, **JVM faster**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 1.39 [1.34, 1.41] n=12, **JVM faster**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 1.09 [1.08, 1.1] n=12, **JVM faster**
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: 1.8 [1.74, 1.8] n=12, **JVM faster**
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: 1.14 [1.11, 1.15] n=12, **JVM faster**
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: 1.77 [1.77, 1.78] n=12, **JVM faster**
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: 1.12 [1.11, 1.13] n=12, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 1.25 [1.21, 1.27] n=12, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 1.32 [1.26, 1.37] n=12, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 0.989 [0.964, 1.01] n=12, **no difference**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 1.08 [1.05, 1.12] n=12, **JVM faster**
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: 1.93 [1.57, 2.04] n=12, **JVM faster**
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: 1.59 [1.56, 1.6] n=12, **JVM faster**
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: 1.12 [1.08, 1.14] n=12, **JVM faster**
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: 1.17 [1.16, 1.19] n=12, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: 2.18 [2.13, 2.27] n=12, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: 1.56 [1.55, 1.6] n=12, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: 1.13 [1.11, 1.14] n=12, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: 1.18 [1.16, 1.21] n=12, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 0.776 [0.76, 0.797] n=12, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 0.715 [0.706, 0.742] n=12, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 0.97 [0.941, 0.984] n=12, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 0.921 [0.911, 0.96] n=12, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: 0.615 [0.591, 0.635] n=12, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: 0.568 [0.562, 0.581] n=12, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: 0.915 [0.895, 0.938] n=12, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: 0.868 [0.863, 0.891] n=12, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: 0.555 [0.551, 0.598] n=12, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: 0.577 [0.575, 0.579] n=12, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: 0.912 [0.907, 0.924] n=12, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: 0.89 [0.88, 0.892] n=12, **JVM faster**

Weak list:
- vec768 build_s A/A: 7 clean pairs (need 10)
- vec768 fn_def_p50_ms A/A: 7 clean pairs (need 10)
- vec768 fn_safe_p50_ms A/A: 7 clean pairs (need 10)
- vec768 sql_def_p50_ms A/A: 7 clean pairs (need 10)
- vec768 sql_safe_p50_ms A/A: 7 clean pairs (need 10)
- vec1536 build_s: 9 clean pairs (need 10)
- vec1536 build_s A/A: 9 clean pairs (need 10)
- vec1536 fn_def_p50_ms: 9 clean pairs (need 10)
- vec1536 fn_def_p50_ms A/A: 9 clean pairs (need 10)
- vec1536 fn_safe_p50_ms: 9 clean pairs (need 10)
- vec1536 fn_safe_p50_ms A/A: 9 clean pairs (need 10)
- vec1536 sql_def_p50_ms: 9 clean pairs (need 10)
- vec1536 sql_def_p50_ms A/A: 9 clean pairs (need 10)
- vec1536 sql_safe_p50_ms: 9 clean pairs (need 10)
- vec1536 sql_safe_p50_ms A/A: 9 clean pairs (need 10)
- vec768 sql_def_p50_ms [hwy_vs_jvm]: claims 'JVM faster' [1.05, 1.11] but the A/A control is not clean
- vec1536 sql_def_p50_ms [hwy_vs_jvm]: claims 'JVM faster' [1.07, 1.09] but the A/A control is not clean

WEAK: vec768 build_s A/A: 7 clean pairs (need 10); vec768 fn_def_p50_ms A/A: 7 clean pairs (need 10); vec768 fn_safe_p50_ms A/A: 7 clean pairs (need 10); vec768 sql_def_p50_ms A/A: 7 clean pairs (need 10); vec768 sql_safe_p50_ms A/A: 7 clean pairs (need 10); vec1536 build_s: 9 clean pairs (need 10); ... (17 items in weak.txt)
