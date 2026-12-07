# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (matched dev pair, bindings 4d012f3114, engine e353330c5c, 26.11.1.dev0)

Maximum heap seen: native [15539] MiB, JVM [15544] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 14 | 1.62 | [1.6, 1.64] | JVM faster | 14 | 0.999 [0.997, 1] | clean |
| vec128 | fn_def_p50_ms | yes | 14 | 1.42 | [1.4, 1.45] | JVM faster | 14 | 0.999 [0.99, 1.01] | clean |
| vec128 | fn_safe_p50_ms | yes | 14 | 1.57 | [1.54, 1.62] | JVM faster | 14 | 0.999 [0.992, 1.01] | clean |
| vec128 | sql_def_p50_ms | yes | 14 | 1.21 | [1.18, 1.23] | JVM faster | 14 | 0.999 [0.995, 1.01] | clean |
| vec128 | sql_safe_p50_ms | yes | 14 | 1.26 | [1.25, 1.28] | JVM faster | 14 | 1.01 [0.996, 1.01] | clean |
| vec128 | fn_def_p99_ms |  | 14 | 1.32 | [1.29, 1.37] | JVM faster | 14 | 0.992 [0.973, 1.04] | clean |
| vec128 | fn_def_qps |  | 14 | 0.702 | [0.698, 0.732] | JVM faster | 14 | 1 [0.991, 1.01] | clean |
| vec128 | fn_safe_p99_ms |  | 14 | 1.51 | [1.48, 1.55] | JVM faster | 14 | 0.983 [0.954, 1.02] | clean |
| vec128 | fn_safe_qps |  | 14 | 0.632 | [0.613, 0.655] | JVM faster | 14 | 1 [0.991, 1.01] | clean |
| vec128 | peak_rss_build_mib |  | 14 | 0.507 | [0.353, 0.588] | native smaller | 14 | 1 [1, 1] | clean |
| vec128 | peak_rss_mib |  | 14 | 0.505 | [0.357, 0.574] | native smaller | 14 | 1 [0.999, 1] | clean |
| vec128 | safe_cost_fn_p50 |  | 14 | 1.1 | [1.06, 1.12] | JVM cheaper | 14 | 1 [0.994, 1.01] | clean |
| vec128 | safe_cost_sql_p50 |  | 14 | 1.04 | [1.03, 1.07] | JVM cheaper | 14 | 1 [1, 1.01] | clean |
| vec128 | sql_def_p99_ms |  | 14 | 1.17 | [1.15, 1.19] | JVM faster | 14 | 1 [0.979, 1.03] | clean |
| vec128 | sql_def_qps |  | 14 | 0.827 | [0.816, 0.853] | JVM faster | 14 | 0.998 [0.996, 1] | clean |
| vec128 | sql_safe_p99_ms |  | 14 | 1.27 | [1.24, 1.29] | JVM faster | 14 | 0.989 [0.979, 1.01] | clean |
| vec128 | sql_safe_qps |  | 14 | 0.799 | [0.781, 0.806] | JVM faster | 14 | 0.996 [0.989, 1.01] | clean |
| vec128 | vec_load_s |  | 14 | 0.616 | [0.608, 0.632] | native faster | 14 | 1.01 [0.999, 1.01] | clean |
| vec768 | build_s | yes | 13 | 3 | [2.99, 3] | JVM faster | 13 | 1 [0.999, 1] | clean |
| vec768 | fn_def_p50_ms | yes | 13 | 2.09 | [2.06, 2.16] | JVM faster | 13 | 1 [0.994, 1.01] | clean |
| vec768 | fn_safe_p50_ms | yes | 13 | 2.24 | [2.17, 2.28] | JVM faster | 13 | 0.999 [0.994, 1] | clean |
| vec768 | sql_def_p50_ms | yes | 13 | 1.49 | [1.47, 1.51] | JVM faster | 13 | 1 [0.992, 1.01] | clean |
| vec768 | sql_safe_p50_ms | yes | 13 | 1.53 | [1.51, 1.55] | JVM faster | 13 | 0.997 [0.994, 1] | clean |
| vec768 | fn_def_p99_ms |  | 13 | 2.36 | [1.99, 2.4] | JVM faster | 13 | 1.01 [1, 1.03] | clean |
| vec768 | fn_def_qps |  | 13 | 0.424 | [0.411, 0.448] | JVM faster | 13 | 1 [0.989, 1.01] | clean |
| vec768 | fn_safe_p99_ms |  | 13 | 2.08 | [2.02, 2.13] | JVM faster | 13 | 1 [0.994, 1.01] | clean |
| vec768 | fn_safe_qps |  | 13 | 0.433 | [0.42, 0.443] | JVM faster | 13 | 1 [0.992, 1.01] | clean |
| vec768 | peak_rss_build_mib |  | 13 | 0.629 | [0.532, 0.675] | native smaller | 13 | 1 [1, 1] | clean |
| vec768 | peak_rss_mib |  | 13 | 0.621 | [0.569, 0.67] | native smaller | 13 | 1 [0.998, 1.01] | clean |
| vec768 | safe_cost_fn_p50 |  | 13 | 1.05 | [1.03, 1.11] | JVM cheaper | 13 | 0.998 [0.997, 1] | clean |
| vec768 | safe_cost_sql_p50 |  | 13 | 1.03 | [1.02, 1.04] | JVM cheaper | 13 | 0.997 [0.991, 1] | clean |
| vec768 | sql_def_p99_ms |  | 13 | 1.52 | [1.47, 1.57] | JVM faster | 13 | 0.995 [0.985, 1] | clean |
| vec768 | sql_def_qps |  | 13 | 0.671 | [0.654, 0.681] | JVM faster | 13 | 0.997 [0.993, 1.01] | clean |
| vec768 | sql_safe_p99_ms |  | 13 | 1.57 | [1.52, 1.63] | JVM faster | 13 | 1 [0.991, 1.01] | clean |
| vec768 | sql_safe_qps |  | 13 | 0.651 | [0.642, 0.667] | JVM faster | 13 | 1 [0.995, 1.01] | clean |
| vec768 | vec_load_s |  | 13 | 1.16 | [1.13, 1.22] | JVM faster | 13 | 1 [0.996, 1.01] | clean |
| vec1536 | build_s | yes | 12 | 3.25 | [3.22, 3.26] | JVM faster | 12 | 1 [0.998, 1] | clean |
| vec1536 | fn_def_p50_ms | yes | 12 | 2.38 | [2.32, 2.43] | JVM faster | 12 | 1 [0.992, 1.01] | clean |
| vec1536 | fn_safe_p50_ms | yes | 12 | 2.5 | [2.44, 2.67] | JVM faster | 12 | 1 [0.994, 1.01] | clean |
| vec1536 | sql_def_p50_ms | yes | 12 | 1.75 | [1.72, 1.85] | JVM faster | 12 | 1 [0.995, 1.01] | clean |
| vec1536 | sql_safe_p50_ms | yes | 12 | 1.81 | [1.78, 1.93] | JVM faster | 12 | 0.995 [0.992, 1.01] | clean |
| vec1536 | fn_def_p99_ms |  | 12 | 2.79 | [2.58, 2.86] | JVM faster | 12 | 1.01 [0.983, 1.01] | clean |
| vec1536 | fn_def_qps |  | 12 | 0.368 | [0.36, 0.386] | JVM faster | 12 | 0.997 [0.99, 1.01] | clean |
| vec1536 | fn_safe_p99_ms |  | 12 | 2.56 | [2.44, 2.65] | JVM faster | 12 | 1.01 [0.974, 1.04] | clean |
| vec1536 | fn_safe_qps |  | 12 | 0.396 | [0.371, 0.408] | JVM faster | 12 | 1 [0.989, 1.01] | clean |
| vec1536 | peak_rss_build_mib |  | 12 | 0.631 | [0.577, 0.683] | native smaller | 12 | 0.995 [0.941, 1.02] | clean |
| vec1536 | peak_rss_mib |  | 12 | 0.66 | [0.618, 0.733] | native smaller | 12 | 1 [0.994, 1.02] | clean |
| vec1536 | safe_cost_fn_p50 |  | 12 | 1.04 | [1.02, 1.13] | JVM cheaper | 12 | 1 [0.997, 1] | clean |
| vec1536 | safe_cost_sql_p50 |  | 12 | 1.04 | [1.03, 1.04] | JVM cheaper | 12 | 0.997 [0.993, 1] | clean |
| vec1536 | sql_def_p99_ms |  | 12 | 1.92 | [1.87, 1.98] | JVM faster | 12 | 0.987 [0.972, 0.995] | clean |
| vec1536 | sql_def_qps |  | 12 | 0.564 | [0.532, 0.575] | JVM faster | 12 | 1 [0.993, 1.01] | clean |
| vec1536 | sql_safe_p99_ms |  | 12 | 1.95 | [1.9, 1.98] | JVM faster | 12 | 0.996 [0.985, 1.01] | clean |
| vec1536 | sql_safe_qps |  | 12 | 0.547 | [0.515, 0.556] | JVM faster | 12 | 1 [0.993, 1.01] | clean |
| vec1536 | vec_load_s |  | 12 | 1.43 | [1.39, 1.49] | JVM faster | 12 | 0.991 [0.917, 1.03] | clean |

## native-hwy against native (default scalar provider) (amendment 2026-10-30): ratio = native-hwy / native-default; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/native-default | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 13 | 0.998 | [0.995, 1] | no difference | clean |
| vec128 | fn_def_p50_ms | yes | 13 | 1.06 | [1.05, 1.08] | native-default faster | clean |
| vec128 | fn_safe_p50_ms | yes | 13 | 1.06 | [1.05, 1.07] | native-default faster | clean |
| vec128 | sql_def_p50_ms | yes | 13 | 1.06 | [1.06, 1.09] | native-default faster | clean |
| vec128 | sql_safe_p50_ms | yes | 13 | 1.06 | [1.06, 1.07] | native-default faster | clean |
| vec128 | fn_def_p99_ms |  | 13 | 1.1 | [1.08, 1.2] | native-default faster | clean |
| vec128 | fn_def_qps |  | 13 | 0.93 | [0.916, 0.943] | native-default faster | clean |
| vec128 | fn_safe_p99_ms |  | 13 | 1.11 | [1.05, 1.16] | native-default faster | clean |
| vec128 | fn_safe_qps |  | 13 | 0.893 | [0.885, 0.903] | native-default faster | clean |
| vec128 | peak_rss_build_mib |  | 13 | 1.01 | [1.01, 1.01] | no difference | clean |
| vec128 | peak_rss_mib |  | 13 | 0.993 | [0.992, 0.993] | no difference | clean |
| vec128 | safe_cost_fn_p50 |  | 13 | 0.996 | [0.983, 1.01] | no difference | clean |
| vec128 | safe_cost_sql_p50 |  | 13 | 0.997 | [0.986, 1] | no difference | clean |
| vec128 | sql_def_p99_ms |  | 13 | 1.11 | [1.08, 1.13] | native-default faster | clean |
| vec128 | sql_def_qps |  | 13 | 0.939 | [0.92, 0.946] | native-default faster | clean |
| vec128 | sql_safe_p99_ms |  | 13 | 1.07 | [1.04, 1.1] | native-default faster | clean |
| vec128 | sql_safe_qps |  | 13 | 0.939 | [0.929, 0.953] | native-default faster | clean |
| vec128 | vec_load_s |  | 13 | 1.01 | [1.01, 1.01] | no difference | clean |
| vec768 | build_s | yes | 13 | 0.462 | [0.461, 0.463] | native-hwy faster | clean |
| vec768 | fn_def_p50_ms | yes | 13 | 0.862 | [0.857, 0.864] | native-hwy faster | clean |
| vec768 | fn_safe_p50_ms | yes | 13 | 0.856 | [0.85, 0.857] | native-hwy faster | clean |
| vec768 | sql_def_p50_ms | yes | 13 | 0.813 | [0.809, 0.823] | native-hwy faster | clean |
| vec768 | sql_safe_p50_ms | yes | 13 | 0.815 | [0.809, 0.824] | native-hwy faster | clean |
| vec768 | fn_def_p99_ms |  | 13 | 0.853 | [0.836, 0.881] | native-hwy faster | clean |
| vec768 | fn_def_qps |  | 13 | 1.16 | [1.16, 1.17] | native-hwy faster | clean |
| vec768 | fn_safe_p99_ms |  | 13 | 0.838 | [0.833, 0.848] | native-hwy faster | clean |
| vec768 | fn_safe_qps |  | 13 | 1.21 | [1.21, 1.22] | native-hwy faster | clean |
| vec768 | peak_rss_build_mib |  | 13 | 1 | [1, 1] | no difference | clean |
| vec768 | peak_rss_mib |  | 13 | 1.06 | [1.04, 1.07] | native-default smaller | clean |
| vec768 | safe_cost_fn_p50 |  | 13 | 0.992 | [0.989, 0.995] | no difference | clean |
| vec768 | safe_cost_sql_p50 |  | 13 | 1 | [0.996, 1.01] | no difference | clean |
| vec768 | sql_def_p99_ms |  | 13 | 0.827 | [0.809, 0.837] | native-hwy faster | clean |
| vec768 | sql_def_qps |  | 13 | 1.23 | [1.21, 1.24] | native-hwy faster | clean |
| vec768 | sql_safe_p99_ms |  | 13 | 0.84 | [0.827, 0.848] | native-hwy faster | clean |
| vec768 | sql_safe_qps |  | 13 | 1.22 | [1.21, 1.23] | native-hwy faster | clean |
| vec768 | vec_load_s |  | 13 | 1.01 | [1, 1.01] | no difference | clean |
| vec1536 | build_s | yes | 13 | 0.396 | [0.395, 0.397] | native-hwy faster | clean |
| vec1536 | fn_def_p50_ms | yes | 13 | 0.779 | [0.772, 0.785] | native-hwy faster | clean |
| vec1536 | fn_safe_p50_ms | yes | 13 | 0.774 | [0.767, 0.778] | native-hwy faster | clean |
| vec1536 | sql_def_p50_ms | yes | 13 | 0.702 | [0.696, 0.708] | native-hwy faster | clean |
| vec1536 | sql_safe_p50_ms | yes | 13 | 0.7 | [0.697, 0.704] | native-hwy faster | clean |
| vec1536 | fn_def_p99_ms |  | 13 | 0.774 | [0.762, 0.79] | native-hwy faster | clean |
| vec1536 | fn_def_qps |  | 13 | 1.23 | [1.22, 1.24] | native-hwy faster | clean |
| vec1536 | fn_safe_p99_ms |  | 13 | 0.723 | [0.695, 0.732] | native-hwy faster | clean |
| vec1536 | fn_safe_qps |  | 13 | 1.26 | [1.25, 1.27] | native-hwy faster | clean |
| vec1536 | peak_rss_build_mib |  | 13 | 0.97 | [0.934, 1] | no difference | clean |
| vec1536 | peak_rss_mib |  | 13 | 1.02 | [1.01, 1.02] | no difference | clean |
| vec1536 | safe_cost_fn_p50 |  | 13 | 0.994 | [0.986, 0.998] | no difference | clean |
| vec1536 | safe_cost_sql_p50 |  | 13 | 1 | [0.993, 1] | no difference | clean |
| vec1536 | sql_def_p99_ms |  | 13 | 0.698 | [0.676, 0.708] | native-hwy faster | clean |
| vec1536 | sql_def_qps |  | 13 | 1.43 | [1.41, 1.44] | native-hwy faster | clean |
| vec1536 | sql_safe_p99_ms |  | 13 | 0.698 | [0.695, 0.71] | native-hwy faster | clean |
| vec1536 | sql_safe_qps |  | 13 | 1.43 | [1.42, 1.43] | native-hwy faster | clean |
| vec1536 | vec_load_s |  | 13 | 0.929 | [0.907, 0.996] | native-hwy faster | clean |

## native-hwy against the JVM wheel (amendment 2026-10-30): ratio = native-hwy / JVM; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/JVM | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 13 | 1.62 | [1.59, 1.65] | JVM faster | clean |
| vec128 | fn_def_p50_ms | yes | 13 | 1.52 | [1.5, 1.56] | JVM faster | clean |
| vec128 | fn_safe_p50_ms | yes | 13 | 1.69 | [1.62, 1.7] | JVM faster | clean |
| vec128 | sql_def_p50_ms | yes | 13 | 1.29 | [1.28, 1.32] | JVM faster | clean |
| vec128 | sql_safe_p50_ms | yes | 13 | 1.35 | [1.34, 1.36] | JVM faster | clean |
| vec128 | fn_def_p99_ms |  | 13 | 1.5 | [1.45, 1.55] | JVM faster | clean |
| vec128 | fn_def_qps |  | 13 | 0.653 | [0.645, 0.677] | JVM faster | clean |
| vec128 | fn_safe_p99_ms |  | 13 | 1.7 | [1.58, 1.74] | JVM faster | clean |
| vec128 | fn_safe_qps |  | 13 | 0.559 | [0.551, 0.601] | JVM faster | clean |
| vec128 | peak_rss_build_mib |  | 13 | 0.511 | [0.457, 0.591] | native-hwy smaller | clean |
| vec128 | peak_rss_mib |  | 13 | 0.506 | [0.456, 0.603] | native-hwy smaller | clean |
| vec128 | safe_cost_fn_p50 |  | 13 | 1.09 | [1.02, 1.12] | JVM cheaper | clean |
| vec128 | safe_cost_sql_p50 |  | 13 | 1.04 | [1.03, 1.05] | JVM cheaper | clean |
| vec128 | sql_def_p99_ms |  | 13 | 1.31 | [1.26, 1.31] | JVM faster | clean |
| vec128 | sql_def_qps |  | 13 | 0.778 | [0.765, 0.784] | JVM faster | clean |
| vec128 | sql_safe_p99_ms |  | 13 | 1.37 | [1.35, 1.39] | JVM faster | clean |
| vec128 | sql_safe_qps |  | 13 | 0.746 | [0.739, 0.754] | JVM faster | clean |
| vec128 | vec_load_s |  | 13 | 0.634 | [0.619, 0.648] | native-hwy faster | clean |
| vec768 | build_s | yes | 14 | 1.39 | [1.38, 1.4] | JVM faster | clean |
| vec768 | fn_def_p50_ms | yes | 14 | 1.82 | [1.76, 1.85] | JVM faster | clean |
| vec768 | fn_safe_p50_ms | yes | 14 | 1.93 | [1.86, 1.96] | JVM faster | clean |
| vec768 | sql_def_p50_ms | yes | 14 | 1.22 | [1.2, 1.25] | JVM faster | clean |
| vec768 | sql_safe_p50_ms | yes | 14 | 1.24 | [1.23, 1.3] | JVM faster | clean |
| vec768 | fn_def_p99_ms |  | 14 | 2 | [1.81, 2.03] | JVM faster | clean |
| vec768 | fn_def_qps |  | 14 | 0.496 | [0.48, 0.518] | JVM faster | clean |
| vec768 | fn_safe_p99_ms |  | 14 | 1.77 | [1.69, 1.82] | JVM faster | clean |
| vec768 | fn_safe_qps |  | 14 | 0.521 | [0.509, 0.538] | JVM faster | clean |
| vec768 | peak_rss_build_mib |  | 14 | 0.622 | [0.533, 0.668] | native-hwy smaller | clean |
| vec768 | peak_rss_mib |  | 14 | 0.661 | [0.548, 0.71] | native-hwy smaller | clean |
| vec768 | safe_cost_fn_p50 |  | 14 | 1.04 | [1.03, 1.1] | JVM cheaper | clean |
| vec768 | safe_cost_sql_p50 |  | 14 | 1.04 | [1.01, 1.04] | JVM cheaper | clean |
| vec768 | sql_def_p99_ms |  | 14 | 1.26 | [1.21, 1.28] | JVM faster | clean |
| vec768 | sql_def_qps |  | 14 | 0.815 | [0.788, 0.839] | JVM faster | clean |
| vec768 | sql_safe_p99_ms |  | 14 | 1.33 | [1.29, 1.38] | JVM faster | clean |
| vec768 | sql_safe_qps |  | 14 | 0.792 | [0.762, 0.823] | JVM faster | clean |
| vec768 | vec_load_s |  | 14 | 1.16 | [1.13, 1.2] | JVM faster | clean |
| vec1536 | build_s | yes | 13 | 1.28 | [1.28, 1.29] | JVM faster | clean |
| vec1536 | fn_def_p50_ms | yes | 13 | 1.87 | [1.81, 1.89] | JVM faster | clean |
| vec1536 | fn_safe_p50_ms | yes | 13 | 1.94 | [1.9, 2.05] | JVM faster | clean |
| vec1536 | sql_def_p50_ms | yes | 13 | 1.24 | [1.2, 1.29] | JVM faster | clean |
| vec1536 | sql_safe_p50_ms | yes | 13 | 1.25 | [1.24, 1.34] | JVM faster | clean |
| vec1536 | fn_def_p99_ms |  | 13 | 2.15 | [1.9, 2.19] | JVM faster | clean |
| vec1536 | fn_def_qps |  | 13 | 0.454 | [0.442, 0.471] | JVM faster | clean |
| vec1536 | fn_safe_p99_ms |  | 13 | 1.83 | [1.76, 1.85] | JVM faster | clean |
| vec1536 | fn_safe_qps |  | 13 | 0.499 | [0.469, 0.52] | JVM faster | clean |
| vec1536 | peak_rss_build_mib |  | 13 | 0.619 | [0.562, 0.658] | native-hwy smaller | clean |
| vec1536 | peak_rss_mib |  | 13 | 0.666 | [0.633, 0.695] | native-hwy smaller | clean |
| vec1536 | safe_cost_fn_p50 |  | 13 | 1.03 | [1.01, 1.12] | JVM cheaper | clean |
| vec1536 | safe_cost_sql_p50 |  | 13 | 1.03 | [1.03, 1.04] | JVM cheaper | clean |
| vec1536 | sql_def_p99_ms |  | 13 | 1.31 | [1.28, 1.36] | JVM faster | clean |
| vec1536 | sql_def_qps |  | 13 | 0.796 | [0.761, 0.822] | JVM faster | clean |
| vec1536 | sql_safe_p99_ms |  | 13 | 1.36 | [1.33, 1.4] | JVM faster | clean |
| vec1536 | sql_safe_qps |  | 13 | 0.792 | [0.738, 0.8] | JVM faster | clean |
| vec1536 | vec_load_s |  | 13 | 1.37 | [1.34, 1.38] | JVM faster | clean |

## Provider actually used per arm (kept runs; from `arcadedb_n_diag` on native, `VectorizationProvider.getInstance()` on the JVM)

| arm | role | runs | provider class | util support | isa |
|---|---|---|---|---|---|
| A | native, default provider | 45 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| Z | native, default provider (A/A) | 45 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| H | native, ARCADEDB_VECTOR_PROVIDER=native | 45 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `io.github.jbellis.jvector.vector.NativeVectorUtilSupport128` | `null` |
| B | JVM wheel | 45 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `io.github.jbellis.jvector.vector.PanamaVectorUtilSupport` | `jvm` |

## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | native (default provider) | native-hwy | JVM |
|---|---|---|---|---|
| vec128 | build_s | 66.3 [65.9, 66.4] n=28 | 66.2 [65.8, 66.9] n=14 | 41.2 [40.3, 41.5] n=14 |
| vec128 | vec_load_s | 0.515 [0.514, 0.516] n=28 | 0.519 [0.517, 0.52] n=14 | 0.829 [0.814, 0.847] n=14 |
| vec128 | peak_rss_build_mib | 492 [492, 492] n=28 | 495 [494, 495] n=14 | 969 [837, 1.36e+03] n=14 |
| vec128 | peak_rss_mib | 517 [516, 518] n=28 | 514 [513, 514] n=14 | 1.02e+03 [901, 1.43e+03] n=14 |
| vec128 | fn_def_p50_ms | 0.907 [0.902, 0.911] n=28 | 0.963 [0.957, 0.985] n=14 | 0.645 [0.628, 0.648] n=14 |
| vec128 | fn_def_p99_ms | 1.17 [1.16, 1.18] n=28 | 1.31 [1.28, 1.4] n=14 | 0.885 [0.875, 0.901] n=14 |
| vec128 | fn_def_qps | 1.1e+03 [1.1e+03, 1.11e+03] n=28 | 1.03e+03 [1.01e+03, 1.04e+03] n=14 | 1.57e+03 [1.51e+03, 1.59e+03] n=14 |
| vec128 | fn_safe_p50_ms | 0.91 [0.907, 0.917] n=28 | 0.974 [0.955, 0.979] n=14 | 0.581 [0.566, 0.6] n=14 |
| vec128 | fn_safe_p99_ms | 1.17 [1.16, 1.19] n=28 | 1.3 [1.29, 1.38] n=14 | 0.769 [0.761, 0.827] n=14 |
| vec128 | fn_safe_qps | 1.11e+03 [1.1e+03, 1.11e+03] n=28 | 982 [978, 1e+03] n=14 | 1.75e+03 [1.67e+03, 1.79e+03] n=14 |
| vec128 | sql_def_p50_ms | 0.786 [0.783, 0.789] n=28 | 0.838 [0.828, 0.871] n=14 | 0.65 [0.638, 0.663] n=14 |
| vec128 | sql_def_p99_ms | 1.03 [1.01, 1.04] n=28 | 1.12 [1.1, 1.21] n=14 | 0.87 [0.861, 0.904] n=14 |
| vec128 | sql_def_qps | 1.29e+03 [1.29e+03, 1.3e+03] n=28 | 1.22e+03 [1.17e+03, 1.23e+03] n=14 | 1.57e+03 [1.51e+03, 1.59e+03] n=14 |
| vec128 | sql_safe_p50_ms | 0.787 [0.784, 0.79] n=28 | 0.835 [0.827, 0.855] n=14 | 0.624 [0.617, 0.628] n=14 |
| vec128 | sql_safe_p99_ms | 1.03 [1.02, 1.05] n=28 | 1.13 [1.1, 1.14] n=14 | 0.821 [0.807, 0.826] n=14 |
| vec128 | sql_safe_qps | 1.3e+03 [1.29e+03, 1.3e+03] n=28 | 1.22e+03 [1.19e+03, 1.23e+03] n=14 | 1.63e+03 [1.6e+03, 1.65e+03] n=14 |
| vec768 | build_s | 285 [285, 286] n=28 | 132 [131, 132] n=14 | 95.3 [95, 96] n=14 |
| vec768 | vec_load_s | 1.8 [1.78, 1.8] n=28 | 1.8 [1.79, 1.81] n=14 | 1.55 [1.49, 1.59] n=14 |
| vec768 | peak_rss_build_mib | 1.49e+03 [1.49e+03, 1.49e+03] n=28 | 1.5e+03 [1.5e+03, 1.5e+03] n=14 | 2.41e+03 [2.24e+03, 2.81e+03] n=14 |
| vec768 | peak_rss_mib | 1.66e+03 [1.65e+03, 1.67e+03] n=28 | 1.77e+03 [1.77e+03, 1.77e+03] n=14 | 2.67e+03 [2.49e+03, 3.22e+03] n=14 |
| vec768 | fn_def_p50_ms | 1.05 [1.04, 1.05] n=28 | 0.906 [0.897, 0.909] n=14 | 0.499 [0.491, 0.51] n=14 |
| vec768 | fn_def_p99_ms | 2.41 [2.36, 2.43] n=28 | 2.06 [2, 2.07] n=14 | 1.01 [0.99, 1.17] n=14 |
| vec768 | fn_def_qps | 787 [782, 791] n=28 | 911 [908, 919] n=14 | 1.84e+03 [1.74e+03, 1.89e+03] n=14 |
| vec768 | fn_safe_p50_ms | 1.04 [1.03, 1.04] n=28 | 0.887 [0.882, 0.892] n=14 | 0.466 [0.453, 0.474] n=14 |
| vec768 | fn_safe_p99_ms | 1.83 [1.8, 1.84] n=28 | 1.54 [1.51, 1.57] n=14 | 0.887 [0.858, 0.899] n=14 |
| vec768 | fn_safe_qps | 877 [874, 883] n=28 | 1.06e+03 [1.06e+03, 1.07e+03] n=14 | 2.03e+03 [1.99e+03, 2.08e+03] n=14 |
| vec768 | sql_def_p50_ms | 0.784 [0.781, 0.788] n=28 | 0.639 [0.637, 0.641] n=14 | 0.526 [0.516, 0.534] n=14 |
| vec768 | sql_def_p99_ms | 1.48 [1.48, 1.5] n=28 | 1.23 [1.22, 1.25] n=14 | 0.979 [0.961, 1] n=14 |
| vec768 | sql_def_qps | 1.2e+03 [1.19e+03, 1.2e+03] n=28 | 1.47e+03 [1.47e+03, 1.48e+03] n=14 | 1.8e+03 [1.76e+03, 1.84e+03] n=14 |
| vec768 | sql_safe_p50_ms | 0.783 [0.779, 0.786] n=28 | 0.64 [0.636, 0.643] n=14 | 0.515 [0.499, 0.518] n=14 |
| vec768 | sql_safe_p99_ms | 1.48 [1.47, 1.49] n=28 | 1.25 [1.23, 1.26] n=14 | 0.952 [0.915, 0.962] n=14 |
| vec768 | sql_safe_qps | 1.2e+03 [1.2e+03, 1.2e+03] n=28 | 1.46e+03 [1.46e+03, 1.48e+03] n=14 | 1.84e+03 [1.79e+03, 1.9e+03] n=14 |
| vec1536 | build_s | 531 [531, 532] n=28 | 211 [210, 211] n=14 | 164 [163, 165] n=14 |
| vec1536 | vec_load_s | 3.46 [3.23, 3.51] n=28 | 3.2 [3.16, 3.21] n=14 | 2.34 [2.33, 2.37] n=14 |
| vec1536 | peak_rss_build_mib | 2.69e+03 [2.62e+03, 2.73e+03] n=28 | 2.62e+03 [2.62e+03, 2.62e+03] n=14 | 4.33e+03 [3.99e+03, 4.77e+03] n=14 |
| vec1536 | peak_rss_mib | 3.11e+03 [3.09e+03, 3.12e+03] n=28 | 3.14e+03 [3.06e+03, 3.19e+03] n=14 | 4.73e+03 [4.37e+03, 5.11e+03] n=14 |
| vec1536 | fn_def_p50_ms | 1.64 [1.63, 1.65] n=28 | 1.28 [1.27, 1.28] n=14 | 0.686 [0.675, 0.711] n=14 |
| vec1536 | fn_def_p99_ms | 4.32 [4.3, 4.36] n=28 | 3.34 [3.32, 3.37] n=14 | 1.55 [1.52, 1.69] n=14 |
| vec1536 | fn_def_qps | 480 [478, 482] n=28 | 591 [582, 596] n=14 | 1.29e+03 [1.25e+03, 1.34e+03] n=14 |
| vec1536 | fn_safe_p50_ms | 1.62 [1.61, 1.63] n=28 | 1.25 [1.25, 1.25] n=14 | 0.647 [0.614, 0.666] n=14 |
| vec1536 | fn_safe_p99_ms | 3.66 [3.55, 3.69] n=28 | 2.58 [2.55, 2.62] n=14 | 1.44 [1.38, 1.47] n=14 |
| vec1536 | fn_safe_qps | 553 [551, 557] n=28 | 700 [696, 702] n=14 | 1.4e+03 [1.33e+03, 1.48e+03] n=14 |
| vec1536 | sql_def_p50_ms | 1.24 [1.24, 1.25] n=28 | 0.872 [0.868, 0.874] n=14 | 0.71 [0.674, 0.723] n=14 |
| vec1536 | sql_def_p99_ms | 2.87 [2.83, 2.91] n=28 | 2.01 [1.98, 2.02] n=14 | 1.52 [1.48, 1.55] n=14 |
| vec1536 | sql_def_qps | 729 [725, 730] n=28 | 1.04e+03 [1.03e+03, 1.04e+03] n=14 | 1.29e+03 [1.27e+03, 1.36e+03] n=14 |
| vec1536 | sql_safe_p50_ms | 1.24 [1.24, 1.25] n=28 | 0.871 [0.866, 0.874] n=14 | 0.695 [0.651, 0.703] n=14 |
| vec1536 | sql_safe_p99_ms | 2.86 [2.84, 2.87] n=28 | 2 [1.99, 2.03] n=14 | 1.5 [1.44, 1.51] n=14 |
| vec1536 | sql_safe_qps | 727 [726, 731] n=28 | 1.04e+03 [1.04e+03, 1.04e+03] n=14 | 1.31e+03 [1.3e+03, 1.4e+03] n=14 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 1 [1, 1.01] n=28 | 1 [1, 1.01] n=28 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec128 | native-hwy | 1 [0.992, 1.01] n=14 | 0.999 [0.984, 1] n=14 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec128 | JVM | 0.919 [0.9, 0.95] n=14 | 0.962 [0.951, 0.973] n=14 | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0.992 [0.992, 0.992] | 0 | default adequate |
| vec768 | native | 0.99 [0.988, 0.992] n=28 | 0.998 [0.995, 1] n=28 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native-hwy | 0.982 [0.979, 0.985] n=14 | 1 [0.998, 1] n=14 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | JVM | 0.935 [0.893, 0.958] n=14 | 0.965 [0.961, 0.984] n=14 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec1536 | native | 0.988 [0.986, 0.989] n=28 | 0.998 [0.996, 1] n=28 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |
| vec1536 | native-hwy | 0.979 [0.974, 0.984] n=14 | 1 [0.995, 1.01] n=14 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |
| vec1536 | JVM | 0.956 [0.875, 0.965] n=14 | 0.969 [0.962, 0.972] n=14 | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0.994 [0.994, 0.994] | 0 | default adequate |

## Rows of the `which-package` decision table, vector part (generated; native / JVM, 95% CI, verdict)

- **Index build**
  - 128-d SIFT, 100k build_s: 1.62 [1.6, 1.64] n=14, **JVM faster**
  - 768-d clustered, 100k build_s: 3 [2.99, 3] n=13, **JVM faster**
  - 1536-d clustered, 100k build_s: 3.25 [3.22, 3.26] n=12, **JVM faster**
- **Search latency p50, default beam**
  - 128-d SIFT, 100k fn_def_p50_ms: 1.42 [1.4, 1.45] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_def_p50_ms: 1.21 [1.18, 1.23] n=14, **JVM faster**
  - 768-d clustered, 100k fn_def_p50_ms: 2.09 [2.06, 2.16] n=13, **JVM faster**
  - 768-d clustered, 100k sql_def_p50_ms: 1.49 [1.47, 1.51] n=13, **JVM faster**
  - 1536-d clustered, 100k fn_def_p50_ms: 2.38 [2.32, 2.43] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_def_p50_ms: 1.75 [1.72, 1.85] n=12, **JVM faster**
- **Search latency p50, safe beam (efSearch 100)**
  - 128-d SIFT, 100k fn_safe_p50_ms: 1.57 [1.54, 1.62] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_safe_p50_ms: 1.26 [1.25, 1.28] n=14, **JVM faster**
  - 768-d clustered, 100k fn_safe_p50_ms: 2.24 [2.17, 2.28] n=13, **JVM faster**
  - 768-d clustered, 100k sql_safe_p50_ms: 1.53 [1.51, 1.55] n=13, **JVM faster**
  - 1536-d clustered, 100k fn_safe_p50_ms: 2.5 [2.44, 2.67] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_safe_p50_ms: 1.81 [1.78, 1.93] n=12, **JVM faster**
- **Search latency p99 (reported)**
  - 128-d SIFT, 100k fn_def_p99_ms: 1.32 [1.29, 1.37] n=14, **JVM faster**
  - 128-d SIFT, 100k fn_safe_p99_ms: 1.51 [1.48, 1.55] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_def_p99_ms: 1.17 [1.15, 1.19] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_safe_p99_ms: 1.27 [1.24, 1.29] n=14, **JVM faster**
  - 768-d clustered, 100k fn_def_p99_ms: 2.36 [1.99, 2.4] n=13, **JVM faster**
  - 768-d clustered, 100k fn_safe_p99_ms: 2.08 [2.02, 2.13] n=13, **JVM faster**
  - 768-d clustered, 100k sql_def_p99_ms: 1.52 [1.47, 1.57] n=13, **JVM faster**
  - 768-d clustered, 100k sql_safe_p99_ms: 1.57 [1.52, 1.63] n=13, **JVM faster**
  - 1536-d clustered, 100k fn_def_p99_ms: 2.79 [2.58, 2.86] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_safe_p99_ms: 2.56 [2.44, 2.65] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_def_p99_ms: 1.92 [1.87, 1.98] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_safe_p99_ms: 1.95 [1.9, 1.98] n=12, **JVM faster**
- **Search throughput, serial (reported)**
  - 128-d SIFT, 100k fn_def_qps: 0.702 [0.698, 0.732] n=14, **JVM faster**
  - 128-d SIFT, 100k fn_safe_qps: 0.632 [0.613, 0.655] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_def_qps: 0.827 [0.816, 0.853] n=14, **JVM faster**
  - 128-d SIFT, 100k sql_safe_qps: 0.799 [0.781, 0.806] n=14, **JVM faster**
  - 768-d clustered, 100k fn_def_qps: 0.424 [0.411, 0.448] n=13, **JVM faster**
  - 768-d clustered, 100k fn_safe_qps: 0.433 [0.42, 0.443] n=13, **JVM faster**
  - 768-d clustered, 100k sql_def_qps: 0.671 [0.654, 0.681] n=13, **JVM faster**
  - 768-d clustered, 100k sql_safe_qps: 0.651 [0.642, 0.667] n=13, **JVM faster**
  - 1536-d clustered, 100k fn_def_qps: 0.368 [0.36, 0.386] n=12, **JVM faster**
  - 1536-d clustered, 100k fn_safe_qps: 0.396 [0.371, 0.408] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_def_qps: 0.564 [0.532, 0.575] n=12, **JVM faster**
  - 1536-d clustered, 100k sql_safe_qps: 0.547 [0.515, 0.556] n=12, **JVM faster**
- **Peak memory (reported)**
  - 128-d SIFT, 100k peak_rss_build_mib: 0.507 [0.353, 0.588] n=14, **native smaller**
  - 128-d SIFT, 100k peak_rss_mib: 0.505 [0.357, 0.574] n=14, **native smaller**
  - 768-d clustered, 100k peak_rss_build_mib: 0.629 [0.532, 0.675] n=13, **native smaller**
  - 768-d clustered, 100k peak_rss_mib: 0.621 [0.569, 0.67] n=13, **native smaller**
  - 1536-d clustered, 100k peak_rss_build_mib: 0.631 [0.577, 0.683] n=12, **native smaller**
  - 1536-d clustered, 100k peak_rss_mib: 0.66 [0.618, 0.733] n=12, **native smaller**
- **Cost factor of the safe beam, native / JVM (reported)**
  - 128-d SIFT, 100k safe_cost_fn_p50: 1.1 [1.06, 1.12] n=14, **JVM cheaper**
  - 128-d SIFT, 100k safe_cost_sql_p50: 1.04 [1.03, 1.07] n=14, **JVM cheaper**
  - 768-d clustered, 100k safe_cost_fn_p50: 1.05 [1.03, 1.11] n=13, **JVM cheaper**
  - 768-d clustered, 100k safe_cost_sql_p50: 1.03 [1.02, 1.04] n=13, **JVM cheaper**
  - 1536-d clustered, 100k safe_cost_fn_p50: 1.04 [1.02, 1.13] n=12, **JVM cheaper**
  - 1536-d clustered, 100k safe_cost_sql_p50: 1.04 [1.03, 1.04] n=12, **JVM cheaper**

## Native-hwy rows (generated; ratio native-hwy / native-default and native-hwy / JVM, 95% CI, verdict)

- **native-hwy against native (default scalar provider)**
  - Index build: 128-d SIFT, 100k build_s: 0.998 [0.995, 1] n=13, **no difference**
  - Index build: 768-d clustered, 100k build_s: 0.462 [0.461, 0.463] n=13, **native-hwy faster**
  - Index build: 1536-d clustered, 100k build_s: 0.396 [0.395, 0.397] n=13, **native-hwy faster**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 1.06 [1.05, 1.08] n=13, **native-default faster**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 1.06 [1.06, 1.09] n=13, **native-default faster**
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: 0.862 [0.857, 0.864] n=13, **native-hwy faster**
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: 0.813 [0.809, 0.823] n=13, **native-hwy faster**
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: 0.779 [0.772, 0.785] n=13, **native-hwy faster**
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: 0.702 [0.696, 0.708] n=13, **native-hwy faster**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 1.06 [1.05, 1.07] n=13, **native-default faster**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 1.06 [1.06, 1.07] n=13, **native-default faster**
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: 0.856 [0.85, 0.857] n=13, **native-hwy faster**
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: 0.815 [0.809, 0.824] n=13, **native-hwy faster**
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: 0.774 [0.767, 0.778] n=13, **native-hwy faster**
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: 0.7 [0.697, 0.704] n=13, **native-hwy faster**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 1.1 [1.08, 1.2] n=13, **native-default faster**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 1.11 [1.05, 1.16] n=13, **native-default faster**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 1.11 [1.08, 1.13] n=13, **native-default faster**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 1.07 [1.04, 1.1] n=13, **native-default faster**
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: 0.853 [0.836, 0.881] n=13, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: 0.838 [0.833, 0.848] n=13, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: 0.827 [0.809, 0.837] n=13, **native-hwy faster**
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: 0.84 [0.827, 0.848] n=13, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: 0.774 [0.762, 0.79] n=13, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: 0.723 [0.695, 0.732] n=13, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: 0.698 [0.676, 0.708] n=13, **native-hwy faster**
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: 0.698 [0.695, 0.71] n=13, **native-hwy faster**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 0.93 [0.916, 0.943] n=13, **native-default faster**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 0.893 [0.885, 0.903] n=13, **native-default faster**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 0.939 [0.92, 0.946] n=13, **native-default faster**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 0.939 [0.929, 0.953] n=13, **native-default faster**
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: 1.16 [1.16, 1.17] n=13, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: 1.21 [1.21, 1.22] n=13, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: 1.23 [1.21, 1.24] n=13, **native-hwy faster**
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: 1.22 [1.21, 1.23] n=13, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: 1.23 [1.22, 1.24] n=13, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: 1.26 [1.25, 1.27] n=13, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: 1.43 [1.41, 1.44] n=13, **native-hwy faster**
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: 1.43 [1.42, 1.43] n=13, **native-hwy faster**
- **native-hwy against the JVM wheel**
  - Index build: 128-d SIFT, 100k build_s: 1.62 [1.59, 1.65] n=13, **JVM faster**
  - Index build: 768-d clustered, 100k build_s: 1.39 [1.38, 1.4] n=14, **JVM faster**
  - Index build: 1536-d clustered, 100k build_s: 1.28 [1.28, 1.29] n=13, **JVM faster**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 1.52 [1.5, 1.56] n=13, **JVM faster**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 1.29 [1.28, 1.32] n=13, **JVM faster**
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: 1.82 [1.76, 1.85] n=14, **JVM faster**
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: 1.22 [1.2, 1.25] n=14, **JVM faster**
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: 1.87 [1.81, 1.89] n=13, **JVM faster**
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: 1.24 [1.2, 1.29] n=13, **JVM faster**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 1.69 [1.62, 1.7] n=13, **JVM faster**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 1.35 [1.34, 1.36] n=13, **JVM faster**
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: 1.93 [1.86, 1.96] n=14, **JVM faster**
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: 1.24 [1.23, 1.3] n=14, **JVM faster**
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: 1.94 [1.9, 2.05] n=13, **JVM faster**
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: 1.25 [1.24, 1.34] n=13, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 1.5 [1.45, 1.55] n=13, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 1.7 [1.58, 1.74] n=13, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 1.31 [1.26, 1.31] n=13, **JVM faster**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 1.37 [1.35, 1.39] n=13, **JVM faster**
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: 2 [1.81, 2.03] n=14, **JVM faster**
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: 1.77 [1.69, 1.82] n=14, **JVM faster**
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: 1.26 [1.21, 1.28] n=14, **JVM faster**
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: 1.33 [1.29, 1.38] n=14, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: 2.15 [1.9, 2.19] n=13, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: 1.83 [1.76, 1.85] n=13, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: 1.31 [1.28, 1.36] n=13, **JVM faster**
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: 1.36 [1.33, 1.4] n=13, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 0.653 [0.645, 0.677] n=13, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 0.559 [0.551, 0.601] n=13, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 0.778 [0.765, 0.784] n=13, **JVM faster**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 0.746 [0.739, 0.754] n=13, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: 0.496 [0.48, 0.518] n=14, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: 0.521 [0.509, 0.538] n=14, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: 0.815 [0.788, 0.839] n=14, **JVM faster**
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: 0.792 [0.762, 0.823] n=14, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: 0.454 [0.442, 0.471] n=13, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: 0.499 [0.469, 0.52] n=13, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: 0.796 [0.761, 0.822] n=13, **JVM faster**
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: 0.792 [0.738, 0.8] n=13, **JVM faster**

ok
