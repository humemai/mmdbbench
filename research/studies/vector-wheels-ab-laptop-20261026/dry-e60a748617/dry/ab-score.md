# ab.py score: vector workloads, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [5120] MiB, JVM [5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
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
| vec128m | build_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_def_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | fn_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | peak_rss_build_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | peak_rss_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_def_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_def_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_safe_p99_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | sql_safe_qps |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| vec128m | vec_load_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |

## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | native | JVM |
|---|---|---|---|
| vec128 | build_s | 1.73 n=2 | 1.89 n=1 |
| vec128 | vec_load_s | 0.0442 n=2 | 0.297 n=1 |
| vec128 | peak_rss_build_mib | 157 n=2 | 258 n=1 |
| vec128 | peak_rss_mib | 163 n=2 | 266 n=1 |
| vec128 | fn_def_p50_ms | 0.587 n=2 | 0.536 n=1 |
| vec128 | fn_def_p99_ms | 0.863 n=2 | 0.727 n=1 |
| vec128 | fn_def_qps | 1.58e+03 n=2 | 1.88e+03 n=1 |
| vec128 | fn_safe_p50_ms | 0.572 n=2 | 0.408 n=1 |
| vec128 | fn_safe_p99_ms | 0.79 n=2 | 0.695 n=1 |
| vec128 | fn_safe_qps | 1.72e+03 n=2 | 2.13e+03 n=1 |
| vec128 | sql_def_p50_ms | 0.374 n=2 | 0.81 n=1 |
| vec128 | sql_def_p99_ms | 0.604 n=2 | 1.04 n=1 |
| vec128 | sql_def_qps | 2.47e+03 n=2 | 1.22e+03 n=1 |
| vec128 | sql_safe_p50_ms | 0.369 n=2 | 0.651 n=1 |
| vec128 | sql_safe_p99_ms | 0.489 n=2 | 0.843 n=1 |
| vec128 | sql_safe_qps | 2.69e+03 n=2 | 1.54e+03 n=1 |
| vec768 | build_s | 17.9 n=2 | 6.75 n=1 |
| vec768 | vec_load_s | 0.225 n=2 | 0.424 n=1 |
| vec768 | peak_rss_build_mib | 332 n=2 | 435 n=1 |
| vec768 | peak_rss_mib | 351 n=2 | 473 n=1 |
| vec768 | fn_def_p50_ms | 3.12 n=2 | 1.46 n=1 |
| vec768 | fn_def_p99_ms | 3.67 n=2 | 2.62 n=1 |
| vec768 | fn_def_qps | 318 n=2 | 664 n=1 |
| vec768 | fn_safe_p50_ms | 3.14 n=2 | 1.31 n=1 |
| vec768 | fn_safe_p99_ms | 3.51 n=2 | 1.96 n=1 |
| vec768 | fn_safe_qps | 317 n=2 | 748 n=1 |
| vec768 | sql_def_p50_ms | 2 n=2 | 1.63 n=1 |
| vec768 | sql_def_p99_ms | 2.34 n=2 | 2.76 n=1 |
| vec768 | sql_def_qps | 498 n=2 | 590 n=1 |
| vec768 | sql_safe_p50_ms | 2.01 n=2 | 1.53 n=1 |
| vec768 | sql_safe_p99_ms | 2.42 n=2 | 1.82 n=1 |
| vec768 | sql_safe_qps | 495 n=2 | 641 n=1 |
| vec1536 | build_s | 33 n=2 | 11.3 n=1 |
| vec1536 | vec_load_s | 0.435 n=2 | 0.521 n=1 |
| vec1536 | peak_rss_build_mib | 502 n=2 | 764 n=1 |
| vec1536 | peak_rss_mib | 527 n=2 | 824 n=1 |
| vec1536 | fn_def_p50_ms | 5.72 n=2 | 2.02 n=1 |
| vec1536 | fn_def_p99_ms | 12 n=2 | 2.91 n=1 |
| vec1536 | fn_def_qps | 170 n=2 | 430 n=1 |
| vec1536 | fn_safe_p50_ms | 5.74 n=2 | 1.83 n=1 |
| vec1536 | fn_safe_p99_ms | 7.47 n=2 | 2.09 n=1 |
| vec1536 | fn_safe_qps | 171 n=2 | 545 n=1 |
| vec1536 | sql_def_p50_ms | 3.5 n=2 | 2.18 n=1 |
| vec1536 | sql_def_p99_ms | 3.97 n=2 | 2.64 n=1 |
| vec1536 | sql_def_qps | 284 n=2 | 456 n=1 |
| vec1536 | sql_safe_p50_ms | 3.54 n=2 | 2.03 n=1 |
| vec1536 | sql_safe_p99_ms | 4.1 n=2 | 2.33 n=1 |
| vec1536 | sql_safe_qps | 281 n=2 | 494 n=1 |
| vec128m | build_s | 36.2 n=2 | 25 n=1 |
| vec128m | vec_load_s | 0.477 n=2 | 0.845 n=1 |
| vec128m | peak_rss_build_mib | 387 n=2 | 494 n=1 |
| vec128m | peak_rss_mib | 387 n=2 | 498 n=1 |
| vec128m | fn_def_p50_ms | 0.636 n=2 | 0.427 n=1 |
| vec128m | fn_def_p99_ms | 0.917 n=2 | 0.592 n=1 |
| vec128m | fn_def_qps | 1.26e+03 n=2 | 2.31e+03 n=1 |
| vec128m | fn_safe_p50_ms | 1.38 n=2 | 1.09 n=1 |
| vec128m | fn_safe_p99_ms | 1.76 n=2 | 1.35 n=1 |
| vec128m | fn_safe_qps | 732 n=2 | 950 n=1 |
| vec128m | sql_def_p50_ms | 0.394 n=2 | 0.678 n=1 |
| vec128m | sql_def_p99_ms | 0.504 n=2 | 2.28 n=1 |
| vec128m | sql_def_qps | 2.55e+03 n=2 | 1.36e+03 n=1 |
| vec128m | sql_safe_p50_ms | 1.13 n=2 | 1.23 n=1 |
| vec128m | sql_safe_p99_ms | 1.54 n=2 | 1.95 n=1 |
| vec128m | sql_safe_qps | 830 n=2 | 799 n=1 |

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|
| vec128 | native | 0.975 n=2 | 0.985 n=2 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec128 | JVM | 0.762 n=1 | 0.803 n=1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0 | default adequate |
| vec768 | native | 1.01 n=2 | 1 n=2 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec768 | JVM | 0.895 n=1 | 0.94 n=1 | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 1 [1, 1] | 0 | default adequate |
| vec1536 | native | 1 n=2 | 1.01 n=2 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec1536 | JVM | 0.903 n=1 | 0.928 n=1 | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0.999 [0.999, 0.999] | 0 | default adequate |
| vec128m | native | 2.18 n=2 | 2.86 n=2 | 0.956 [0.956, 0.956] | 0.995 [0.995, 0.995] | 0.956 [0.956, 0.956] | 0.995 [0.995, 0.995] | 0.0383 | safe beam recommended |
| vec128m | JVM | 2.54 n=1 | 1.82 n=1 | 0.956 [0.956, 0.956] | 0.995 [0.995, 0.995] | 0.956 [0.956, 0.956] | 0.995 [0.995, 0.995] | 0.0383 | safe beam recommended |

## Rows of the `which-package` decision table, vector part (generated; native / JVM, 95% CI, verdict)

- **Index build**
  - 128-d SIFT, 100k build_s: no figure
  - 768-d clustered, 100k build_s: no figure
  - 1536-d clustered, 100k build_s: no figure
  - 128-d SIFT, 1M build_s: no figure
- **Search latency p50, default beam**
  - 128-d SIFT, 100k fn_def_p50_ms: no figure
  - 128-d SIFT, 100k sql_def_p50_ms: no figure
  - 768-d clustered, 100k fn_def_p50_ms: no figure
  - 768-d clustered, 100k sql_def_p50_ms: no figure
  - 1536-d clustered, 100k fn_def_p50_ms: no figure
  - 1536-d clustered, 100k sql_def_p50_ms: no figure
  - 128-d SIFT, 1M fn_def_p50_ms: no figure
  - 128-d SIFT, 1M sql_def_p50_ms: no figure
- **Search latency p50, safe beam (efSearch 100)**
  - 128-d SIFT, 100k fn_safe_p50_ms: no figure
  - 128-d SIFT, 100k sql_safe_p50_ms: no figure
  - 768-d clustered, 100k fn_safe_p50_ms: no figure
  - 768-d clustered, 100k sql_safe_p50_ms: no figure
  - 1536-d clustered, 100k fn_safe_p50_ms: no figure
  - 1536-d clustered, 100k sql_safe_p50_ms: no figure
  - 128-d SIFT, 1M fn_safe_p50_ms: no figure
  - 128-d SIFT, 1M sql_safe_p50_ms: no figure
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
  - 128-d SIFT, 1M fn_def_p99_ms: no figure
  - 128-d SIFT, 1M fn_safe_p99_ms: no figure
  - 128-d SIFT, 1M sql_def_p99_ms: no figure
  - 128-d SIFT, 1M sql_safe_p99_ms: no figure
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
  - 128-d SIFT, 1M fn_def_qps: no figure
  - 128-d SIFT, 1M fn_safe_qps: no figure
  - 128-d SIFT, 1M sql_def_qps: no figure
  - 128-d SIFT, 1M sql_safe_qps: no figure
- **Peak memory (reported)**
  - 128-d SIFT, 100k peak_rss_build_mib: no figure
  - 128-d SIFT, 100k peak_rss_mib: no figure
  - 768-d clustered, 100k peak_rss_build_mib: no figure
  - 768-d clustered, 100k peak_rss_mib: no figure
  - 1536-d clustered, 100k peak_rss_build_mib: no figure
  - 1536-d clustered, 100k peak_rss_mib: no figure
  - 128-d SIFT, 1M peak_rss_build_mib: no figure
  - 128-d SIFT, 1M peak_rss_mib: no figure
- **Cost factor of the safe beam, native / JVM (reported)**
  - 128-d SIFT, 100k safe_cost_fn_p50: no figure
  - 128-d SIFT, 100k safe_cost_sql_p50: no figure
  - 768-d clustered, 100k safe_cost_fn_p50: no figure
  - 768-d clustered, 100k safe_cost_sql_p50: no figure
  - 1536-d clustered, 100k safe_cost_fn_p50: no figure
  - 1536-d clustered, 100k safe_cost_sql_p50: no figure
  - 128-d SIFT, 1M safe_cost_fn_p50: no figure
  - 128-d SIFT, 1M safe_cost_sql_p50: no figure

Weak list:
- vec128 build_s: 0 clean pairs (need 10)
- vec128 build_s A/A: 0 clean pairs (need 10)
- vec128 fn_def_p50_ms: 0 clean pairs (need 10)
- vec128 fn_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128 fn_safe_p50_ms: 0 clean pairs (need 10)
- vec128 fn_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec128 sql_def_p50_ms: 0 clean pairs (need 10)
- vec128 sql_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128 sql_safe_p50_ms: 0 clean pairs (need 10)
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
- vec128m build_s: 0 clean pairs (need 10)
- vec128m build_s A/A: 0 clean pairs (need 10)
- vec128m fn_def_p50_ms: 0 clean pairs (need 10)
- vec128m fn_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128m fn_safe_p50_ms: 0 clean pairs (need 10)
- vec128m fn_safe_p50_ms A/A: 0 clean pairs (need 10)
- vec128m sql_def_p50_ms: 0 clean pairs (need 10)
- vec128m sql_def_p50_ms A/A: 0 clean pairs (need 10)
- vec128m sql_safe_p50_ms: 0 clean pairs (need 10)
- vec128m sql_safe_p50_ms A/A: 0 clean pairs (need 10)

WEAK: vec128 build_s: 0 clean pairs (need 10); vec128 build_s A/A: 0 clean pairs (need 10); vec128 fn_def_p50_ms: 0 clean pairs (need 10); vec128 fn_def_p50_ms A/A: 0 clean pairs (need 10); vec128 fn_safe_p50_ms: 0 clean pairs (need 10); vec128 fn_safe_p50_ms A/A: 0 clean pairs (need 10); ... (40 items in weak.txt)
