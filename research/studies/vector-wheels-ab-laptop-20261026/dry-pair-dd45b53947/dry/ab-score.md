# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (matched dev pair, bindings dd45b53947, engine e353330c5c, 26.11.1.dev0)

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
| vec128 | build_s | 2.99 n=2 | 2.48 n=1 | 1.82 n=1 |
| vec128 | vec_load_s | 0.0311 n=2 | 0.0337 n=1 | 0.25 n=1 |
| vec128 | peak_rss_build_mib | 175 n=2 | 181 n=1 | 249 n=1 |
| vec128 | peak_rss_mib | 179 n=2 | 185 n=1 | 257 n=1 |
| vec128 | fn_def_p50_ms | 0.443 n=2 | 0.449 n=1 | 0.472 n=1 |
| vec128 | fn_def_p99_ms | 0.745 n=2 | 0.849 n=1 | 3.01 n=1 |
| vec128 | fn_def_qps | 2.02e+03 n=2 | 1.87e+03 n=1 | 1.69e+03 n=1 |
| vec128 | fn_safe_p50_ms | 0.417 n=2 | 0.457 n=1 | 0.373 n=1 |
| vec128 | fn_safe_p99_ms | 0.665 n=2 | 0.803 n=1 | 0.668 n=1 |
| vec128 | fn_safe_qps | 2.28e+03 n=2 | 2.03e+03 n=1 | 2.55e+03 n=1 |
| vec128 | sql_def_p50_ms | 0.283 n=2 | 0.277 n=1 | 0.668 n=1 |
| vec128 | sql_def_p99_ms | 0.377 n=2 | 0.443 n=1 | 1.23 n=1 |
| vec128 | sql_def_qps | 3.5e+03 n=2 | 3.58e+03 n=1 | 1.35e+03 n=1 |
| vec128 | sql_safe_p50_ms | 0.296 n=2 | 0.28 n=1 | 0.601 n=1 |
| vec128 | sql_safe_p99_ms | 0.411 n=2 | 0.486 n=1 | 1.05 n=1 |
| vec128 | sql_safe_qps | 3.3e+03 n=2 | 3.38e+03 n=1 | 1.54e+03 n=1 |
| vec768 | build_s | 33.4 n=2 | 14.4 n=1 | 6.78 n=1 |
| vec768 | vec_load_s | 0.0912 n=2 | 0.0996 n=1 | 0.334 n=1 |
| vec768 | peak_rss_build_mib | 313 n=2 | 319 n=1 | 477 n=1 |
| vec768 | peak_rss_mib | 313 n=2 | 319 n=1 | 534 n=1 |
| vec768 | fn_def_p50_ms | 2.05 n=2 | 1.61 n=1 | 1.59 n=1 |
| vec768 | fn_def_p99_ms | 2.77 n=2 | 2.41 n=1 | 2.05 n=1 |
| vec768 | fn_def_qps | 465 n=2 | 561 n=1 | 645 n=1 |
| vec768 | fn_safe_p50_ms | 1.97 n=2 | 1.58 n=1 | 1.16 n=1 |
| vec768 | fn_safe_p99_ms | 2.75 n=2 | 2.47 n=1 | 1.99 n=1 |
| vec768 | fn_safe_qps | 480 n=2 | 586 n=1 | 791 n=1 |
| vec768 | sql_def_p50_ms | 1.73 n=2 | 1.3 n=1 | 1.48 n=1 |
| vec768 | sql_def_p99_ms | 2.3 n=2 | 1.95 n=1 | 2.47 n=1 |
| vec768 | sql_def_qps | 558 n=2 | 732 n=1 | 617 n=1 |
| vec768 | sql_safe_p50_ms | 1.72 n=2 | 1.1 n=1 | 1.39 n=1 |
| vec768 | sql_safe_p99_ms | 2.31 n=2 | 1.82 n=1 | 2.13 n=1 |
| vec768 | sql_safe_qps | 558 n=2 | 834 n=1 | 683 n=1 |
| vec1536 | build_s | 62.2 n=2 | 23.7 n=1 | 11.1 n=1 |
| vec1536 | vec_load_s | 0.152 n=2 | 0.142 n=1 | 0.419 n=1 |
| vec1536 | peak_rss_build_mib | 424 n=2 | 430 n=1 | 607 n=1 |
| vec1536 | peak_rss_mib | 479 n=2 | 485 n=1 | 692 n=1 |
| vec1536 | fn_def_p50_ms | 3.54 n=2 | 2.22 n=1 | 2.02 n=1 |
| vec1536 | fn_def_p99_ms | 4.51 n=2 | 3.49 n=1 | 2.9 n=1 |
| vec1536 | fn_def_qps | 272 n=2 | 411 n=1 | 472 n=1 |
| vec1536 | fn_safe_p50_ms | 3.54 n=2 | 2.31 n=1 | 1.81 n=1 |
| vec1536 | fn_safe_p99_ms | 4.5 n=2 | 3.53 n=1 | 2.7 n=1 |
| vec1536 | fn_safe_qps | 263 n=2 | 374 n=1 | 519 n=1 |
| vec1536 | sql_def_p50_ms | 3.19 n=2 | 1.73 n=1 | 2.34 n=1 |
| vec1536 | sql_def_p99_ms | 3.94 n=2 | 2.76 n=1 | 3.13 n=1 |
| vec1536 | sql_def_qps | 306 n=2 | 545 n=1 | 418 n=1 |
| vec1536 | sql_safe_p50_ms | 3.25 n=2 | 1.72 n=1 | 2.06 n=1 |
| vec1536 | sql_safe_p99_ms | 3.97 n=2 | 2.67 n=1 | 2.88 n=1 |
| vec1536 | sql_safe_qps | 303 n=2 | 555 n=1 | 461 n=1 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 0.943 n=2 | 1.04 n=2 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | native-hwy | 1.02 n=1 | 1.01 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | JVM | 0.79 n=1 | 0.9 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native | 0.964 n=2 | 0.995 n=2 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | native-hwy | 0.982 n=1 | 0.849 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | JVM | 0.732 n=1 | 0.937 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec1536 | native | 1 n=2 | 1.02 n=2 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | native-hwy | 1.04 n=1 | 0.993 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | JVM | 0.897 n=1 | 0.883 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |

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
