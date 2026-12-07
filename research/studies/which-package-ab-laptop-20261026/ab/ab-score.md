# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (the matched dev pair (bindings 4d012f3114, engine e353330c5c), 26.11.1.dev0)

Maximum heap seen: native [15540] MiB, JVM [15544] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 23 | 0.171 | [0.153, 0.174] | native faster | 23 | 0.985 [0.958, 1.07] | clean |
| cold | cold_rss_mib | yes | 23 | 0.555 | [0.543, 0.561] | native smaller | 23 | 1 [1, 1] | clean |
| cold | cold_create_ms |  | 23 | 0.0739 | [0.061, 0.0762] | native faster | 23 | 0.975 [0.891, 1.18] | clean |
| cold | cold_import_ms |  | 23 | 0.963 | [0.864, 1.07] | no difference | 23 | 0.984 [0.909, 1.03] | clean |
| cold | cold_process_ms |  | 23 | 0.22 | [0.193, 0.226] | native faster | 23 | 1 [0.95, 1.05] | clean |
| cold | cold_query_ms |  | 23 | 0.0325 | [0.03, 0.0349] | native faster | 23 | 1 [0.985, 1.02] | clean |
| cold | cold_rss_first_mib |  | 23 | 0.544 | [0.533, 0.55] | native smaller | 23 | 1 [1, 1] | clean |
| cold | peak_rss_mib |  | 23 | 0.54 | [0.532, 0.548] | native smaller | 23 | 1 [1, 1] | clean |
| oltp_s | oltp_create_s | yes | 24 | 0.804 | [0.792, 0.842] | native faster | 24 | 1 [0.998, 1] | clean |
| oltp_s | oltp_lookup_key_s | yes | 24 | 0.969 | [0.956, 0.992] | native faster | 24 | 0.998 [0.992, 1] | clean |
| oltp_s | oltp_select_id_s | yes | 24 | 0.542 | [0.523, 0.556] | native faster | 24 | 1 [0.995, 1] | clean |
| oltp_s | oltp_update_s | yes | 24 | 0.719 | [0.71, 0.751] | native faster | 24 | 1 [0.999, 1] | clean |
| oltp_s | peak_rss_mib | yes | 24 | 0.338 | [0.332, 0.344] | native smaller | 24 | 1 [0.999, 1] | clean |
| oltp_s | load_docs_s |  | 24 | 0.152 | [0.149, 0.158] | native faster | 24 | 0.997 [0.975, 1.02] | clean |
| oltp_s | rss_base_mib |  | 24 | 0.546 | [0.542, 0.549] | native smaller | 24 | 1 [1, 1] | clean |
| oltp_m | oltp_create_s | yes | 23 | 0.855 | [0.843, 0.923] | native faster | 23 | 1 [0.998, 1] | clean |
| oltp_m | oltp_lookup_key_s | yes | 23 | 0.935 | [0.891, 0.969] | native faster | 23 | 1 [0.996, 1] | clean |
| oltp_m | oltp_select_id_s | yes | 23 | 0.544 | [0.524, 0.564] | native faster | 23 | 1 [0.994, 1] | clean |
| oltp_m | oltp_update_s | yes | 23 | 0.82 | [0.774, 0.832] | native faster | 23 | 1 [0.998, 1] | clean |
| oltp_m | peak_rss_mib | yes | 23 | 0.336 | [0.32, 0.359] | native smaller | 23 | 1 [1, 1] | clean |
| oltp_m | load_docs_s |  | 23 | 0.423 | [0.415, 0.433] | native faster | 23 | 0.999 [0.997, 1] | clean |
| oltp_m | rss_base_mib |  | 23 | 0.549 | [0.545, 0.549] | native smaller | 23 | 1 [1, 1] | clean |
| oltp_l | oltp_create_s | yes | 24 | 0.939 | [0.905, 1] | no difference | 24 | 0.996 [0.995, 1] | clean |
| oltp_l | oltp_lookup_key_s | yes | 24 | 0.978 | [0.931, 1.01] | no difference | 24 | 1 [0.996, 1.01] | clean |
| oltp_l | oltp_select_id_s | yes | 24 | 0.65 | [0.641, 0.665] | native faster | 24 | 1 [0.998, 1] | clean |
| oltp_l | oltp_update_s | yes | 24 | 0.938 | [0.92, 0.971] | native faster | 24 | 0.999 [0.997, 1] | clean |
| oltp_l | peak_rss_mib | yes | 24 | 0.339 | [0.328, 0.35] | native smaller | 24 | 0.997 [0.989, 1.01] | clean |
| oltp_l | load_docs_s |  | 24 | 1.14 | [1.12, 1.17] | JVM faster | 24 | 0.999 [0.999, 1] | clean |
| oltp_l | rss_base_mib |  | 24 | 0.549 | [0.543, 0.55] | native smaller | 24 | 1 [1, 1] | clean |
| sqlg_s | peak_rss_mib | yes | 21 | 0.453 | [0.447, 0.459] | native smaller | 21 | 1 [1, 1] | clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 21 | 0.184 | [0.174, 0.188] | native faster | 21 | 0.996 [0.994, 1] | clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 21 | 0.392 | [0.384, 0.405] | native faster | 21 | 1 [0.999, 1] | clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 21 | 0.131 | [0.124, 0.14] | native faster | 21 | 0.998 [0.995, 1] | clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 21 | 0.355 | [0.324, 0.369] | native faster | 21 | 1 [0.997, 1.01] | clean |
| sqlg_s | load_docs_s |  | 21 | 0.153 | [0.134, 0.238] | native faster | 21 | 1.03 [0.975, 1.19] | clean |
| sqlg_s | load_graph_s |  | 21 | 0.157 | [0.129, 0.171] | native faster | 21 | 1 [0.943, 1.02] | clean |
| sqlg_s | rss_base_mib |  | 21 | 0.547 | [0.545, 0.549] | native smaller | 21 | 1 [1, 1] | clean |
| sqlg_s | sqlg_groupby_p1_s |  | 21 | 0.107 | [0.1, 0.112] | native faster | 21 | 1 [0.993, 1] | clean |
| sqlg_s | sqlg_groupby_p2_s |  | 21 | 0.141 | [0.122, 0.302] | native faster | 21 | 1 [1, 1.01] | clean |
| sqlg_m | peak_rss_mib | yes | 24 | 0.399 | [0.351, 0.413] | native smaller | 24 | 1 [0.999, 1] | clean |
| sqlg_m | sqlg_twohop_p1_s | yes | 24 | 0.202 | [0.192, 0.213] | native faster | 24 | 0.998 [0.987, 1] | clean |
| sqlg_m | sqlg_twohop_p2_s | yes | 24 | 0.373 | [0.364, 0.391] | native faster | 24 | 0.998 [0.996, 1] | clean |
| sqlg_m | sqlg_varlen_p1_s | yes | 24 | 0.122 | [0.12, 0.13] | native faster | 24 | 1 [0.991, 1.06] | clean |
| sqlg_m | sqlg_varlen_p2_s | yes | 24 | 0.323 | [0.303, 0.332] | native faster | 24 | 1 [0.998, 1.04] | clean |
| sqlg_m | load_docs_s |  | 24 | 0.329 | [0.322, 0.364] | native faster | 24 | 1 [0.996, 1.02] | clean |
| sqlg_m | load_graph_s |  | 24 | 0.262 | [0.253, 0.279] | native faster | 24 | 1 [0.998, 1.01] | clean |
| sqlg_m | rss_base_mib |  | 24 | 0.547 | [0.545, 0.549] | native smaller | 24 | 1 [1, 1] | clean |
| sqlg_m | sqlg_groupby_p1_s |  | 24 | 0.154 | [0.143, 0.162] | native faster | 24 | 1 [0.89, 1.01] | clean |
| sqlg_m | sqlg_groupby_p2_s |  | 24 | 0.278 | [0.251, 0.291] | native faster | 24 | 0.994 [0.9, 1] | clean |
| sqlg_l | peak_rss_mib | yes | 23 | 0.394 | [0.354, 0.411] | native smaller | 23 | 1 [1, 1] | clean |
| sqlg_l | sqlg_groupby_p1_s | yes | 23 | 0.398 | [0.374, 0.437] | native faster | 23 | 0.999 [0.995, 1.01] | clean |
| sqlg_l | sqlg_groupby_p2_s | yes | 23 | 0.482 | [0.439, 0.587] | native faster | 23 | 1 [0.997, 1] | clean |
| sqlg_l | sqlg_twohop_p1_s | yes | 23 | 0.18 | [0.174, 0.186] | native faster | 23 | 1 [0.998, 1] | clean |
| sqlg_l | sqlg_twohop_p2_s | yes | 23 | 0.396 | [0.38, 0.4] | native faster | 23 | 0.998 [0.996, 1] | clean |
| sqlg_l | sqlg_varlen_p1_s | yes | 23 | 0.145 | [0.141, 0.149] | native faster | 23 | 1 [0.996, 1.03] | clean |
| sqlg_l | sqlg_varlen_p2_s | yes | 23 | 0.377 | [0.354, 0.422] | native faster | 23 | 0.997 [0.991, 1] | clean |
| sqlg_l | load_docs_s |  | 23 | 0.814 | [0.809, 0.831] | native faster | 23 | 1 [0.994, 1] | clean |
| sqlg_l | load_graph_s |  | 23 | 0.789 | [0.767, 0.808] | native faster | 23 | 1 [0.996, 1] | clean |
| sqlg_l | rss_base_mib |  | 23 | 0.547 | [0.542, 0.549] | native smaller | 23 | 1 [0.999, 1] | clean |
| ingest_docs | ingest_docs_insert_s | yes | 24 | 0.899 | [0.88, 0.921] | native faster | 24 | 1 [0.997, 1] | clean |
| ingest_docs | peak_rss_mib | yes | 24 | 0.548 | [0.526, 0.581] | native smaller | 24 | 0.999 [0.997, 1] | clean |
| ingest_docs | ingest_docs_load_s |  | 24 | 0.916 | [0.896, 0.93] | native faster | 24 | 1 [0.997, 1] | clean |
| ingest_docs | rss_base_mib |  | 24 | 0.547 | [0.541, 0.549] | native smaller | 24 | 1 [1, 1] | clean |
| ingest_graph | ingest_graph_phase_s | yes | 22 | 0.739 | [0.717, 0.753] | native faster | 23 | 1 [0.989, 1] | clean |
| ingest_graph | peak_rss_mib | yes | 22 | 0.454 | [0.427, 0.495] | native smaller | 23 | 1 [0.996, 1] | clean |
| ingest_graph | ingest_graph_edges_s |  | 22 | 0.849 | [0.836, 0.878] | native faster | 23 | 0.999 [0.981, 1] | clean |
| ingest_graph | ingest_graph_vertices_s |  | 22 | 0.601 | [0.58, 0.61] | native faster | 23 | 1 [0.998, 1] | clean |
| ingest_graph | rss_base_mib |  | 22 | 0.547 | [0.543, 0.549] | native smaller | 23 | 1 [0.999, 1] | clean |
| conc_m | conc_read_s | yes | 23 | 0.827 | [0.776, 0.867] | native faster | 23 | 1 [0.999, 1.01] | clean |
| conc_m | conc_select_s | yes | 23 | 0.344 | [0.326, 0.356] | native faster | 23 | 0.995 [0.991, 1.02] | clean |
| conc_m | conc_update_s | yes | 23 | 0.498 | [0.481, 0.518] | native faster | 23 | 1.02 [1.01, 1.03] | clean |
| conc_m | peak_rss_mib | yes | 23 | 0.4 | [0.392, 0.404] | native smaller | 23 | 1 [1, 1] | clean |
| conc_m | load_docs_s |  | 23 | 0.424 | [0.415, 0.433] | native faster | 23 | 0.997 [0.996, 1] | clean |
| conc_m | rss_base_mib |  | 23 | 0.549 | [0.547, 0.549] | native smaller | 23 | 1 [0.999, 1] | clean |
| conc_l | conc_read_s | yes | 23 | 0.876 | [0.857, 0.887] | native faster | 23 | 1 [1, 1] | clean |
| conc_l | conc_select_s | yes | 23 | 0.347 | [0.343, 0.354] | native faster | 23 | 0.998 [0.991, 1] | clean |
| conc_l | conc_update_s | yes | 23 | 0.592 | [0.565, 0.607] | native faster | 23 | 0.989 [0.96, 1.03] | clean |
| conc_l | peak_rss_mib | yes | 23 | 0.31 | [0.284, 0.333] | native smaller | 23 | 0.999 [0.991, 1] | clean |
| conc_l | load_docs_s |  | 23 | 1.15 | [1.13, 1.17] | JVM faster | 23 | 0.998 [0.997, 1] | clean |
| conc_l | rss_base_mib |  | 23 | 0.547 | [0.543, 0.549] | native smaller | 23 | 1 [0.999, 1] | clean |
| long_m | long_p1_s | yes | 24 | 1.06 | [1.03, 1.08] | JVM faster | 24 | 0.999 [0.997, 1] | clean |
| long_m | long_p6_s | yes | 24 | 1.83 | [1.81, 1.85] | JVM faster | 24 | 0.999 [0.994, 1] | clean |
| long_m | peak_rss_mib | yes | 24 | 0.309 | [0.277, 0.329] | native smaller | 24 | 1 [1, 1] | clean |
| long_m | load_docs_s |  | 24 | 0.416 | [0.412, 0.428] | native faster | 24 | 0.998 [0.996, 1] | clean |
| long_m | long_p2_s |  | 24 | 1.55 | [1.52, 1.67] | JVM faster | 24 | 1 [0.998, 1] | clean |
| long_m | long_p3_s |  | 24 | 1.83 | [1.81, 1.84] | JVM faster | 24 | 1 [0.997, 1] | clean |
| long_m | long_p4_s |  | 24 | 1.84 | [1.82, 1.87] | JVM faster | 24 | 0.998 [0.994, 1] | clean |
| long_m | long_p5_s |  | 24 | 1.84 | [1.82, 1.86] | JVM faster | 24 | 0.998 [0.995, 1] | clean |
| long_m | long_p6_over_p1 |  | 24 | 1.74 | [1.71, 1.77] | JVM faster | 24 | 1 [0.999, 1] | clean |
| long_m | long_total_s |  | 24 | 1.57 | [1.55, 1.6] | JVM faster | 24 | 1 [0.996, 1] | clean |
| long_m | rss_base_mib |  | 24 | 0.547 | [0.543, 0.549] | native smaller | 24 | 1 [1, 1] | clean |

## Rows of the `which-package` decision table (generated; native / JVM, 95% CI, verdict)

- **Start-up**
  - cold cold_first_query_ms: 0.171 [0.153, 0.174] n=23, **native faster**
- **Memory, idle**
  - cold cold_rss_mib: 0.555 [0.543, 0.561] n=23, **native smaller**
- **Memory, peak per workload**
  - cold peak_rss_mib: 0.54 [0.532, 0.548] n=23, **native smaller**
  - oltp_s peak_rss_mib: 0.338 [0.332, 0.344] n=24, **native smaller**
  - oltp_m peak_rss_mib: 0.336 [0.32, 0.359] n=23, **native smaller**
  - oltp_l peak_rss_mib: 0.339 [0.328, 0.35] n=24, **native smaller**
  - sqlg_s peak_rss_mib: 0.453 [0.447, 0.459] n=21, **native smaller**
  - sqlg_m peak_rss_mib: 0.399 [0.351, 0.413] n=24, **native smaller**
  - sqlg_l peak_rss_mib: 0.394 [0.354, 0.411] n=23, **native smaller**
  - ingest_docs peak_rss_mib: 0.548 [0.526, 0.581] n=24, **native smaller**
  - ingest_graph peak_rss_mib: 0.454 [0.427, 0.495] n=22, **native smaller**
  - conc_m peak_rss_mib: 0.4 [0.392, 0.404] n=23, **native smaller**
  - conc_l peak_rss_mib: 0.31 [0.284, 0.333] n=23, **native smaller**
  - long_m peak_rss_mib: 0.309 [0.277, 0.329] n=24, **native smaller**
- **Throughput on long loads**
  - ingest_docs ingest_docs_insert_s: 0.899 [0.88, 0.921] n=24, **native faster**
  - ingest_graph ingest_graph_phase_s: 0.739 [0.717, 0.753] n=22, **native faster**
  - long_m long_p1_s: 1.06 [1.03, 1.08] n=24, **JVM faster**
  - long_m long_p6_s: 1.83 [1.81, 1.85] n=24, **JVM faster**
- **Speed on your data: OLTP (small / medium / large)**
  - oltp_s oltp_lookup_key_s: 0.969 [0.956, 0.992] n=24, **native faster**
  - oltp_m oltp_lookup_key_s: 0.935 [0.891, 0.969] n=23, **native faster**
  - oltp_l oltp_lookup_key_s: 0.978 [0.931, 1.01] n=24, **no difference**
  - oltp_s oltp_select_id_s: 0.542 [0.523, 0.556] n=24, **native faster**
  - oltp_m oltp_select_id_s: 0.544 [0.524, 0.564] n=23, **native faster**
  - oltp_l oltp_select_id_s: 0.65 [0.641, 0.665] n=24, **native faster**
  - oltp_s oltp_update_s: 0.719 [0.71, 0.751] n=24, **native faster**
  - oltp_m oltp_update_s: 0.82 [0.774, 0.832] n=23, **native faster**
  - oltp_l oltp_update_s: 0.938 [0.92, 0.971] n=24, **native faster**
  - oltp_s oltp_create_s: 0.804 [0.792, 0.842] n=24, **native faster**
  - oltp_m oltp_create_s: 0.855 [0.843, 0.923] n=23, **native faster**
  - oltp_l oltp_create_s: 0.939 [0.905, 1] n=24, **no difference**
- **Speed on your data: SQL and graph (small / medium / large)**
  - sqlg_s sqlg_twohop_p1_s: 0.184 [0.174, 0.188] n=21, **native faster**
  - sqlg_m sqlg_twohop_p1_s: 0.202 [0.192, 0.213] n=24, **native faster**
  - sqlg_l sqlg_twohop_p1_s: 0.18 [0.174, 0.186] n=23, **native faster**
  - sqlg_s sqlg_varlen_p1_s: 0.131 [0.124, 0.14] n=21, **native faster**
  - sqlg_m sqlg_varlen_p1_s: 0.122 [0.12, 0.13] n=24, **native faster**
  - sqlg_l sqlg_varlen_p1_s: 0.145 [0.141, 0.149] n=23, **native faster**
  - sqlg_s sqlg_groupby_p1_s: 0.107 [0.1, 0.112] n=21, **native faster**
  - sqlg_m sqlg_groupby_p1_s: 0.154 [0.143, 0.162] n=24, **native faster**
  - sqlg_l sqlg_groupby_p1_s: 0.398 [0.374, 0.437] n=23, **native faster**
  - sqlg_s sqlg_groupby_p2_s: 0.141 [0.122, 0.302] n=21, **native faster**
  - sqlg_m sqlg_groupby_p2_s: 0.278 [0.251, 0.291] n=24, **native faster**
  - sqlg_l sqlg_groupby_p2_s: 0.482 [0.439, 0.587] n=23, **native faster**
- **Concurrent use (medium / large)**
  - conc_m conc_read_s: 0.827 [0.776, 0.867] n=23, **native faster**
  - conc_l conc_read_s: 0.876 [0.857, 0.887] n=23, **native faster**
  - conc_m conc_select_s: 0.344 [0.326, 0.356] n=23, **native faster**
  - conc_l conc_select_s: 0.347 [0.343, 0.354] n=23, **native faster**
  - conc_m conc_update_s: 0.498 [0.481, 0.518] n=23, **native faster**
  - conc_l conc_update_s: 0.592 [0.565, 0.607] n=23, **native faster**

Weak list:
- cold cold_first_query_ms: relative CI width 0.125 > 0.10 ([0.153, 0.174])
- oltp_m peak_rss_mib: relative CI width 0.115 > 0.10 ([0.32, 0.359])
- oltp_l oltp_create_s: relative CI width 0.102 > 0.10 ([0.905, 1])
- sqlg_s sqlg_varlen_p1_s: relative CI width 0.125 > 0.10 ([0.124, 0.14])
- sqlg_s sqlg_varlen_p2_s: relative CI width 0.128 > 0.10 ([0.324, 0.369])
- sqlg_m peak_rss_mib: relative CI width 0.156 > 0.10 ([0.351, 0.413])
- sqlg_m sqlg_twohop_p1_s: relative CI width 0.105 > 0.10 ([0.192, 0.213])
- sqlg_l peak_rss_mib: relative CI width 0.145 > 0.10 ([0.354, 0.411])
- sqlg_l sqlg_groupby_p1_s: relative CI width 0.159 > 0.10 ([0.374, 0.437])
- sqlg_l sqlg_groupby_p2_s: relative CI width 0.307 > 0.10 ([0.439, 0.587])
- sqlg_l sqlg_varlen_p2_s: relative CI width 0.180 > 0.10 ([0.354, 0.422])
- ingest_docs peak_rss_mib: relative CI width 0.100 > 0.10 ([0.526, 0.581])
- ingest_graph peak_rss_mib: relative CI width 0.149 > 0.10 ([0.427, 0.495])
- conc_m conc_read_s: relative CI width 0.111 > 0.10 ([0.776, 0.867])
- conc_l peak_rss_mib: relative CI width 0.158 > 0.10 ([0.284, 0.333])
- long_m peak_rss_mib: relative CI width 0.166 > 0.10 ([0.277, 0.329])

WEAK: cold cold_first_query_ms: relative CI width 0.125 > 0.10 ([0.153, 0.174]); oltp_m peak_rss_mib: relative CI width 0.115 > 0.10 ([0.32, 0.359]); oltp_l oltp_create_s: relative CI width 0.102 > 0.10 ([0.905, 1]); sqlg_s sqlg_varlen_p1_s: relative CI width 0.125 > 0.10 ([0.124, 0.14]); sqlg_s sqlg_varlen_p2_s: relative CI width 0.128 > 0.10 ([0.324, 0.369]); sqlg_m peak_rss_mib: relative CI width 0.156 > 0.10 ([0.351, 0.413]); ... (16 items in weak.txt)
