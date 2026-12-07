# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (released pair, bindings 2f28a328be, engine a3a5d12457, 26.11.1)

Maximum heap seen: native [5120] MiB, JVM [5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_def_p50_ms | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_safe_p50_ms | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_def_p50_ms | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_safe_p50_ms | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_def_p99_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_def_qps |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_safe_p99_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | fn_safe_qps |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | peak_rss_build_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | peak_rss_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | safe_cost_fn_p50 |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | safe_cost_sql_p50 |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_def_p99_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_def_qps |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_safe_p99_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | sql_safe_qps |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec128 | vec_load_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| vec768 | build_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | fn_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | peak_rss_build_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | peak_rss_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | sql_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec768 | vec_load_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | build_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | fn_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | peak_rss_build_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | peak_rss_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | sql_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec1536 | vec_load_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |

## native-hwy against native (default scalar provider) (amendment 2026-10-30): ratio = native-hwy / native-default; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/native-default | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |

## native-hwy against the JVM wheel (amendment 2026-10-30): ratio = native-hwy / JVM; < 1 means native-hwy is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means native-hwy is faster; the A/A column is Z against A (the same control for every pair)

| unit | figure | gate | clean pairs | median native-hwy/JVM | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec768 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | build_s | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | fn_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | peak_rss_build_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | peak_rss_mib |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_def_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | sql_safe_qps |  | 0 | - | - | too few pairs | NOT clean |
| vec1536 | vec_load_s |  | 0 | - | - | too few pairs | NOT clean |

## Provider actually used per arm (kept runs; from `arcadedb_n_diag` on native, `VectorizationProvider.getInstance()` on the JVM)

| arm | role | runs | provider class | util support | isa |
|---|---|---|---|---|---|
| A | native, default provider | 6 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| Z | native, default provider (A/A) | 6 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| H | native, ARCADEDB_VECTOR_PROVIDER=native | 6 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `io.github.jbellis.jvector.vector.NativeVectorUtilSupport128` | `null` |
| B | JVM wheel | 6 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `io.github.jbellis.jvector.vector.PanamaVectorUtilSupport` | `jvm` |

## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | native (default provider) | native-hwy | JVM |
|---|---|---|---|---|
| vec128 | build_s | 3.09 n=2 | 2.61 n=1 | 1.76 n=1 |
| vec128 | vec_load_s | 0.0321 n=2 | 0.0346 n=1 | 0.245 n=1 |
| vec128 | peak_rss_build_mib | 176 n=2 | 182 n=1 | 290 n=1 |
| vec128 | peak_rss_mib | 183 n=2 | 189 n=1 | 299 n=1 |
| vec128 | fn_def_p50_ms | 0.437 n=2 | 0.317 n=1 | 0.381 n=1 |
| vec128 | fn_def_p99_ms | 0.707 n=2 | 0.566 n=1 | 0.569 n=1 |
| vec128 | fn_def_qps | 2.11e+03 n=2 | 2.71e+03 n=1 | 2.6e+03 n=1 |
| vec128 | fn_safe_p50_ms | 0.403 n=2 | 0.389 n=1 | 0.312 n=1 |
| vec128 | fn_safe_p99_ms | 0.557 n=2 | 0.591 n=1 | 0.653 n=1 |
| vec128 | fn_safe_qps | 2.41e+03 n=2 | 2.45e+03 n=1 | 2.81e+03 n=1 |
| vec128 | sql_def_p50_ms | 0.301 n=2 | 0.227 n=1 | 0.79 n=1 |
| vec128 | sql_def_p99_ms | 0.435 n=2 | 0.395 n=1 | 1.09 n=1 |
| vec128 | sql_def_qps | 3.23e+03 n=2 | 4.19e+03 n=1 | 1.27e+03 n=1 |
| vec128 | sql_safe_p50_ms | 0.319 n=2 | 0.223 n=1 | 0.628 n=1 |
| vec128 | sql_safe_p99_ms | 0.479 n=2 | 0.329 n=1 | 3.73 n=1 |
| vec128 | sql_safe_qps | 3.08e+03 n=2 | 4.48e+03 n=1 | 1.32e+03 n=1 |
| vec768 | build_s | 33.5 n=2 | 14.5 n=1 | 6.57 n=1 |
| vec768 | vec_load_s | 0.099 n=2 | 0.0873 n=1 | 0.319 n=1 |
| vec768 | peak_rss_build_mib | 315 n=2 | 320 n=1 | 370 n=1 |
| vec768 | peak_rss_mib | 315 n=2 | 320 n=1 | 454 n=1 |
| vec768 | fn_def_p50_ms | 2.09 n=2 | 1.19 n=1 | 0.915 n=1 |
| vec768 | fn_def_p99_ms | 2.67 n=2 | 1.86 n=1 | 1.34 n=1 |
| vec768 | fn_def_qps | 474 n=2 | 776 n=1 | 1.07e+03 n=1 |
| vec768 | fn_safe_p50_ms | 2.03 n=2 | 1.21 n=1 | 0.875 n=1 |
| vec768 | fn_safe_p99_ms | 2.56 n=2 | 1.93 n=1 | 1.31 n=1 |
| vec768 | fn_safe_qps | 481 n=2 | 766 n=1 | 1.1e+03 n=1 |
| vec768 | sql_def_p50_ms | 1.83 n=2 | 0.915 n=1 | 1.25 n=1 |
| vec768 | sql_def_p99_ms | 2.18 n=2 | 1.25 n=1 | 2.18 n=1 |
| vec768 | sql_def_qps | 549 n=2 | 1.07e+03 n=1 | 726 n=1 |
| vec768 | sql_safe_p50_ms | 1.72 n=2 | 0.92 n=1 | 1.08 n=1 |
| vec768 | sql_safe_p99_ms | 2.15 n=2 | 1.48 n=1 | 1.58 n=1 |
| vec768 | sql_safe_qps | 567 n=2 | 1.02e+03 n=1 | 893 n=1 |
| vec1536 | build_s | 63.3 n=2 | 25.3 n=1 | 11.4 n=1 |
| vec1536 | vec_load_s | 0.151 n=2 | 0.148 n=1 | 0.417 n=1 |
| vec1536 | peak_rss_build_mib | 421 n=2 | 427 n=1 | 557 n=1 |
| vec1536 | peak_rss_mib | 453 n=2 | 457 n=1 | 654 n=1 |
| vec1536 | fn_def_p50_ms | 3.67 n=2 | 2.01 n=1 | 1.89 n=1 |
| vec1536 | fn_def_p99_ms | 4.35 n=2 | 3.08 n=1 | 4.05 n=1 |
| vec1536 | fn_def_qps | 267 n=2 | 463 n=1 | 482 n=1 |
| vec1536 | fn_safe_p50_ms | 3.68 n=2 | 2.23 n=1 | 1.47 n=1 |
| vec1536 | fn_safe_p99_ms | 4.4 n=2 | 3.02 n=1 | 2.17 n=1 |
| vec1536 | fn_safe_qps | 268 n=2 | 410 n=1 | 664 n=1 |
| vec1536 | sql_def_p50_ms | 3.34 n=2 | 1.64 n=1 | 1.81 n=1 |
| vec1536 | sql_def_p99_ms | 3.91 n=2 | 2.33 n=1 | 2.68 n=1 |
| vec1536 | sql_def_qps | 286 n=2 | 578 n=1 | 523 n=1 |
| vec1536 | sql_safe_p50_ms | 3.31 n=2 | 1.9 n=1 | 1.85 n=1 |
| vec1536 | sql_safe_p99_ms | 3.8 n=2 | 2.35 n=1 | 2.58 n=1 |
| vec1536 | sql_safe_qps | 300 n=2 | 528 n=1 | 526 n=1 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 0.924 n=2 | 1.06 n=2 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | native-hwy | 1.23 n=1 | 0.982 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | JVM | 0.819 n=1 | 0.795 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native | 0.971 n=2 | 0.944 n=2 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | native-hwy | 1.02 n=1 | 1.01 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | JVM | 0.956 n=1 | 0.862 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec1536 | native | 1 n=2 | 0.993 n=2 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | native-hwy | 1.11 n=1 | 1.16 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | JVM | 0.778 n=1 | 1.02 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |

## Rows of the `which-package` decision table, vector part (generated; native / JVM, 95% CI, verdict)

- **Index build**
  - 128-d SIFT, 100k build_s: no figure
  - 768-d clustered, 100k build_s: no figure
  - 1536-d clustered, 100k build_s: no figure
- **Search latency p50, default beam**
  - 128-d SIFT, 100k fn_def_p50_ms: no figure
  - 128-d SIFT, 100k sql_def_p50_ms: no figure
  - 768-d clustered, 100k fn_def_p50_ms: no figure
  - 768-d clustered, 100k sql_def_p50_ms: no figure
  - 1536-d clustered, 100k fn_def_p50_ms: no figure
  - 1536-d clustered, 100k sql_def_p50_ms: no figure
- **Search latency p50, safe beam (efSearch 100)**
  - 128-d SIFT, 100k fn_safe_p50_ms: no figure
  - 128-d SIFT, 100k sql_safe_p50_ms: no figure
  - 768-d clustered, 100k fn_safe_p50_ms: no figure
  - 768-d clustered, 100k sql_safe_p50_ms: no figure
  - 1536-d clustered, 100k fn_safe_p50_ms: no figure
  - 1536-d clustered, 100k sql_safe_p50_ms: no figure
- **Search latency p99 (reported)**
  - 128-d SIFT, 100k fn_def_p99_ms: no figure
  - 128-d SIFT, 100k fn_safe_p99_ms: no figure
  - 128-d SIFT, 100k sql_def_p99_ms: no figure
  - 128-d SIFT, 100k sql_safe_p99_ms: no figure
  - 768-d clustered, 100k fn_def_p99_ms: no figure
  - 768-d clustered, 100k fn_safe_p99_ms: no figure
  - 768-d clustered, 100k sql_def_p99_ms: no figure
  - 768-d clustered, 100k sql_safe_p99_ms: no figure
  - 1536-d clustered, 100k fn_def_p99_ms: no figure
  - 1536-d clustered, 100k fn_safe_p99_ms: no figure
  - 1536-d clustered, 100k sql_def_p99_ms: no figure
  - 1536-d clustered, 100k sql_safe_p99_ms: no figure
- **Search throughput, serial (reported)**
  - 128-d SIFT, 100k fn_def_qps: no figure
  - 128-d SIFT, 100k fn_safe_qps: no figure
  - 128-d SIFT, 100k sql_def_qps: no figure
  - 128-d SIFT, 100k sql_safe_qps: no figure
  - 768-d clustered, 100k fn_def_qps: no figure
  - 768-d clustered, 100k fn_safe_qps: no figure
  - 768-d clustered, 100k sql_def_qps: no figure
  - 768-d clustered, 100k sql_safe_qps: no figure
  - 1536-d clustered, 100k fn_def_qps: no figure
  - 1536-d clustered, 100k fn_safe_qps: no figure
  - 1536-d clustered, 100k sql_def_qps: no figure
  - 1536-d clustered, 100k sql_safe_qps: no figure
- **Peak memory (reported)**
  - 128-d SIFT, 100k peak_rss_build_mib: no figure
  - 128-d SIFT, 100k peak_rss_mib: no figure
  - 768-d clustered, 100k peak_rss_build_mib: no figure
  - 768-d clustered, 100k peak_rss_mib: no figure
  - 1536-d clustered, 100k peak_rss_build_mib: no figure
  - 1536-d clustered, 100k peak_rss_mib: no figure
- **Cost factor of the safe beam, native / JVM (reported)**
  - 128-d SIFT, 100k safe_cost_fn_p50: no figure
  - 128-d SIFT, 100k safe_cost_sql_p50: no figure
  - 768-d clustered, 100k safe_cost_fn_p50: no figure
  - 768-d clustered, 100k safe_cost_sql_p50: no figure
  - 1536-d clustered, 100k safe_cost_fn_p50: no figure
  - 1536-d clustered, 100k safe_cost_sql_p50: no figure

## Native-hwy rows (generated; ratio native-hwy / native-default and native-hwy / JVM, 95% CI, verdict)

- **native-hwy against native (default scalar provider)**
  - Index build: 128-d SIFT, 100k build_s: no figure
  - Index build: 768-d clustered, 100k build_s: no figure
  - Index build: 1536-d clustered, 100k build_s: no figure
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: no figure
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: no figure
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: no figure
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: no figure
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: no figure
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: no figure
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: no figure
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: no figure
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: no figure
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: no figure
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: no figure
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: no figure
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: no figure
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: no figure
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: no figure
- **native-hwy against the JVM wheel**
  - Index build: 128-d SIFT, 100k build_s: no figure
  - Index build: 768-d clustered, 100k build_s: no figure
  - Index build: 1536-d clustered, 100k build_s: no figure
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: no figure
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: no figure
  - p50 default beam: 768-d clustered, 100k fn_def_p50_ms: no figure
  - p50 default beam: 768-d clustered, 100k sql_def_p50_ms: no figure
  - p50 default beam: 1536-d clustered, 100k fn_def_p50_ms: no figure
  - p50 default beam: 1536-d clustered, 100k sql_def_p50_ms: no figure
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: no figure
  - p50 safe beam: 768-d clustered, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 768-d clustered, 100k sql_safe_p50_ms: no figure
  - p50 safe beam: 1536-d clustered, 100k fn_safe_p50_ms: no figure
  - p50 safe beam: 1536-d clustered, 100k sql_safe_p50_ms: no figure
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: no figure
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k fn_def_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k sql_def_p99_ms: no figure
  - p99 (reported): 768-d clustered, 100k sql_safe_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k fn_def_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k fn_safe_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k sql_def_p99_ms: no figure
  - p99 (reported): 1536-d clustered, 100k sql_safe_p99_ms: no figure
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: no figure
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: no figure
  - serial qps (reported): 768-d clustered, 100k fn_def_qps: no figure
  - serial qps (reported): 768-d clustered, 100k fn_safe_qps: no figure
  - serial qps (reported): 768-d clustered, 100k sql_def_qps: no figure
  - serial qps (reported): 768-d clustered, 100k sql_safe_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k fn_def_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k fn_safe_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k sql_def_qps: no figure
  - serial qps (reported): 1536-d clustered, 100k sql_safe_qps: no figure

Weak list:
- vec128 build_s: 1 clean pairs (need 10)
- vec128 build_s A/A: 1 clean pairs (need 10)
- vec128 fn_def_p50_ms: 1 clean pairs (need 10)
- vec128 fn_def_p50_ms A/A: 1 clean pairs (need 10)
- vec128 fn_safe_p50_ms: 1 clean pairs (need 10)
- vec128 fn_safe_p50_ms A/A: 1 clean pairs (need 10)
- vec128 sql_def_p50_ms: 1 clean pairs (need 10)
- vec128 sql_def_p50_ms A/A: 1 clean pairs (need 10)
- vec128 sql_safe_p50_ms: 1 clean pairs (need 10)
- vec128 sql_safe_p50_ms A/A: 1 clean pairs (need 10)
- vec768 build_s: 0 clean pairs (need 10)
- vec768 build_s A/A: 0 clean pairs (need 10)
- vec768 fn_def_p50_ms: 0 clean pairs (need 10)
- vec768 fn_def_p50_ms A/A: 0 clean pairs (need 10)
- vec768 fn_safe_p50_ms: 0 clean pairs (need 10)
- vec768 fn_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec768 sql_def_p50_ms: 0 clean pairs (need 10)
- vec768 sql_def_p50_ms A/A: 0 clean pairs (need 10)
- vec768 sql_safe_p50_ms: 0 clean pairs (need 10)
- vec768 sql_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec1536 build_s: 0 clean pairs (need 10)
- vec1536 build_s A/A: 0 clean pairs (need 10)
- vec1536 fn_def_p50_ms: 0 clean pairs (need 10)
- vec1536 fn_def_p50_ms A/A: 0 clean pairs (need 10)
- vec1536 fn_safe_p50_ms: 0 clean pairs (need 10)
- vec1536 fn_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec1536 sql_def_p50_ms: 0 clean pairs (need 10)
- vec1536 sql_def_p50_ms A/A: 0 clean pairs (need 10)
- vec1536 sql_safe_p50_ms: 0 clean pairs (need 10)
- vec1536 sql_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec128 build_s [hwy_vs_native]: 0 clean pairs (need 10)
- vec128 fn_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec128 fn_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec128 sql_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec128 sql_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec768 build_s [hwy_vs_native]: 0 clean pairs (need 10)
- vec768 fn_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec768 fn_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec768 sql_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec768 sql_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec1536 build_s [hwy_vs_native]: 0 clean pairs (need 10)
- vec1536 fn_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec1536 fn_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec1536 sql_def_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec1536 sql_safe_p50_ms [hwy_vs_native]: 0 clean pairs (need 10)
- vec128 build_s [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec128 fn_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec128 fn_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec128 sql_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec128 sql_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec768 build_s [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec768 fn_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec768 fn_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec768 sql_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec768 sql_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec1536 build_s [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec1536 fn_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec1536 fn_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec1536 sql_def_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)
- vec1536 sql_safe_p50_ms [hwy_vs_jvm]: 0 clean pairs (need 10)

WEAK: vec128 build_s: 1 clean pairs (need 10); vec128 build_s A/A: 1 clean pairs (need 10); vec128 fn_def_p50_ms: 1 clean pairs (need 10); vec128 fn_def_p50_ms A/A: 1 clean pairs (need 10); vec128 fn_safe_p50_ms: 1 clean pairs (need 10); vec128 fn_safe_p50_ms A/A: 1 clean pairs (need 10); ... (60 items in weak.txt)
