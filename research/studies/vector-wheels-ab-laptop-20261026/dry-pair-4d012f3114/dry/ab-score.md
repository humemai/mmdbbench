# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (matched dev pair, bindings 4d012f3114, engine e353330c5c, 26.11.1.dev0)

Maximum heap seen: native [5120] MiB, JVM [5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_p50_ms | yes | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_p50_ms | yes | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_p50_ms | yes | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_p50_ms | yes | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_p99_ms |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_qps |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_p99_ms |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_qps |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | peak_rss_build_mib |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | peak_rss_mib |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | safe_cost_fn_p50 |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | safe_cost_sql_p50 |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_p99_ms |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_qps |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_p99_ms |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_qps |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | vec_load_s |  | 1 | - | - | too few pairs | 0 | - | NOT clean |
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
| vec128 | build_s | 1.75 n=2 | 1.53 n=1 | 1.85 n=1 |
| vec128 | vec_load_s | 0.0357 n=2 | 0.0354 n=1 | 0.29 n=1 |
| vec128 | peak_rss_build_mib | 157 n=2 | 160 n=1 | 309 n=1 |
| vec128 | peak_rss_mib | 162 n=2 | 165 n=1 | 320 n=1 |
| vec128 | fn_def_p50_ms | 0.534 n=2 | 0.459 n=1 | 0.47 n=1 |
| vec128 | fn_def_p99_ms | 0.729 n=2 | 0.825 n=1 | 1.49 n=1 |
| vec128 | fn_def_qps | 1.76e+03 n=2 | 1.92e+03 n=1 | 1.82e+03 n=1 |
| vec128 | fn_safe_p50_ms | 0.467 n=2 | 0.454 n=1 | 0.422 n=1 |
| vec128 | fn_safe_p99_ms | 0.666 n=2 | 0.764 n=1 | 0.87 n=1 |
| vec128 | fn_safe_qps | 2.07e+03 n=2 | 2.04e+03 n=1 | 2.16e+03 n=1 |
| vec128 | sql_def_p50_ms | 0.315 n=2 | 0.389 n=1 | 0.744 n=1 |
| vec128 | sql_def_p99_ms | 0.446 n=2 | 0.579 n=1 | 1.41 n=1 |
| vec128 | sql_def_qps | 3.11e+03 n=2 | 2.52e+03 n=1 | 1.24e+03 n=1 |
| vec128 | sql_safe_p50_ms | 0.337 n=2 | 0.317 n=1 | 0.903 n=1 |
| vec128 | sql_safe_p99_ms | 0.448 n=2 | 0.523 n=1 | 4.11 n=1 |
| vec128 | sql_safe_qps | 2.95e+03 n=2 | 3.01e+03 n=1 | 966 n=1 |
| vec768 | build_s | 17.8 n=2 | 8.09 n=1 | 6.8 n=1 |
| vec768 | vec_load_s | 0.104 n=2 | 0.105 n=1 | 0.38 n=1 |
| vec768 | peak_rss_build_mib | 297 n=2 | 301 n=1 | 516 n=1 |
| vec768 | peak_rss_mib | 318 n=2 | 321 n=1 | 548 n=1 |
| vec768 | fn_def_p50_ms | 2.07 n=2 | 2.22 n=1 | 1.86 n=1 |
| vec768 | fn_def_p99_ms | 2.91 n=2 | 2.62 n=1 | 2.21 n=1 |
| vec768 | fn_def_qps | 446 n=2 | 432 n=1 | 543 n=1 |
| vec768 | fn_safe_p50_ms | 2.14 n=2 | 1.68 n=1 | 1.14 n=1 |
| vec768 | fn_safe_p99_ms | 2.86 n=2 | 2.62 n=1 | 1.97 n=1 |
| vec768 | fn_safe_qps | 443 n=2 | 549 n=1 | 835 n=1 |
| vec768 | sql_def_p50_ms | 1.77 n=2 | 1.31 n=1 | 1.54 n=1 |
| vec768 | sql_def_p99_ms | 2.31 n=2 | 1.97 n=1 | 2.42 n=1 |
| vec768 | sql_def_qps | 551 n=2 | 710 n=1 | 608 n=1 |
| vec768 | sql_safe_p50_ms | 1.93 n=2 | 1.29 n=1 | 1.43 n=1 |
| vec768 | sql_safe_p99_ms | 2.38 n=2 | 1.94 n=1 | 2.15 n=1 |
| vec768 | sql_safe_qps | 483 n=2 | 649 n=1 | 666 n=1 |
| vec1536 | build_s | 33.2 n=2 | 13.1 n=1 | 11.6 n=1 |
| vec1536 | vec_load_s | 0.162 n=2 | 0.171 n=1 | 0.438 n=1 |
| vec1536 | peak_rss_build_mib | 373 n=2 | 376 n=1 | 666 n=1 |
| vec1536 | peak_rss_mib | 432 n=2 | 438 n=1 | 744 n=1 |
| vec1536 | fn_def_p50_ms | 3.82 n=2 | 2.54 n=1 | 1.74 n=1 |
| vec1536 | fn_def_p99_ms | 4.49 n=2 | 3.53 n=1 | 2.6 n=1 |
| vec1536 | fn_def_qps | 256 n=2 | 370 n=1 | 543 n=1 |
| vec1536 | fn_safe_p50_ms | 3.72 n=2 | 2.47 n=1 | 1.6 n=1 |
| vec1536 | fn_safe_p99_ms | 4.59 n=2 | 3.63 n=1 | 2.49 n=1 |
| vec1536 | fn_safe_qps | 262 n=2 | 370 n=1 | 596 n=1 |
| vec1536 | sql_def_p50_ms | 3.07 n=2 | 1.93 n=1 | 2.24 n=1 |
| vec1536 | sql_def_p99_ms | 3.9 n=2 | 3.03 n=1 | 2.99 n=1 |
| vec1536 | sql_def_qps | 316 n=2 | 472 n=1 | 438 n=1 |
| vec1536 | sql_safe_p50_ms | 3.42 n=2 | 1.96 n=1 | 2.52 n=1 |
| vec1536 | sql_safe_p99_ms | 3.99 n=2 | 2.97 n=1 | 3.07 n=1 |
| vec1536 | sql_safe_qps | 291 n=2 | 487 n=1 | 409 n=1 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 0.875 n=2 | 1.07 n=2 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | native-hwy | 0.989 n=1 | 0.816 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | JVM | 0.897 n=1 | 1.21 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native | 1.03 n=2 | 1.09 n=2 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | native-hwy | 0.754 n=1 | 0.986 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | JVM | 0.614 n=1 | 0.932 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec1536 | native | 0.973 n=2 | 1.11 n=2 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | native-hwy | 0.97 n=1 | 1.02 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | JVM | 0.92 n=1 | 1.13 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |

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
- vec128 build_s A/A: 0 clean pairs (need 10)
- vec128 fn_def_p50_ms: 1 clean pairs (need 10)
- vec128 fn_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128 fn_safe_p50_ms: 1 clean pairs (need 10)
- vec128 fn_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec128 sql_def_p50_ms: 1 clean pairs (need 10)
- vec128 sql_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128 sql_safe_p50_ms: 1 clean pairs (need 10)
- vec128 sql_safe_p50_ms A/A: 0 clean pairs (need 10)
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

WEAK: vec128 build_s: 1 clean pairs (need 10); vec128 build_s A/A: 0 clean pairs (need 10); vec128 fn_def_p50_ms: 1 clean pairs (need 10); vec128 fn_def_p50_ms A/A: 0 clean pairs (need 10); vec128 fn_safe_p50_ms: 1 clean pairs (need 10); vec128 fn_safe_p50_ms A/A: 0 clean pairs (need 10); ... (60 items in weak.txt)
