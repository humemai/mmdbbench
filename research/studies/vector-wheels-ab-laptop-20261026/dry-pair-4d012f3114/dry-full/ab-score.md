# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (matched dev pair, bindings 4d012f3114, engine e353330c5c, 26.11.1.dev0)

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
| A | native, default provider | 3 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| Z | native, default provider (A/A) | 3 | `io.github.jbellis.jvector.vector.DefaultVectorizationProvider` | `io.github.jbellis.jvector.vector.DefaultVectorUtilSupport` | `null` |
| H | native, ARCADEDB_VECTOR_PROVIDER=native | 3 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `io.github.jbellis.jvector.vector.NativeVectorUtilSupport128` | `null` |
| B | JVM wheel | 3 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `io.github.jbellis.jvector.vector.PanamaVectorUtilSupport` | `jvm` |

## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | native (default provider) | native-hwy | JVM |
|---|---|---|---|---|

## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)

| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |
|---|---|---|---|---|---|---|---|---|---|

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

WEAK: vec128 build_s: 0 clean pairs (need 10); vec128 build_s A/A: 0 clean pairs (need 10); vec128 fn_def_p50_ms: 0 clean pairs (need 10); vec128 fn_def_p50_ms A/A: 0 clean pairs (need 10); vec128 fn_safe_p50_ms: 0 clean pairs (need 10); vec128 fn_safe_p50_ms A/A: 0 clean pairs (need 10); ... (60 items in weak.txt)
