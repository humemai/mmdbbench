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

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|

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
