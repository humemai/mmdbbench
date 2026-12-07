# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (the matched dev pair (bindings 4d012f3114, engine e353330c5c), 26.11.1.dev0)

Maximum heap seen: native [15540] MiB, JVM [15544] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 23 | 0.163 | [0.157, 0.173] | native faster | 23 | 1.01 [0.963, 1.05] | clean |
| cold | cold_rss_mib | yes | 23 | 0.547 | [0.53, 0.552] | native smaller | 23 | 1 [1, 1] | clean |
| cold | cold_create_ms |  | 23 | 0.0717 | [0.0634, 0.0759] | native faster | 23 | 0.989 [0.849, 1.04] | clean |
| cold | cold_import_ms |  | 23 | 0.926 | [0.871, 1.04] | no difference | 23 | 1.01 [0.953, 1.08] | clean |
| cold | cold_process_ms |  | 23 | 0.213 | [0.209, 0.219] | native faster | 23 | 1 [1, 1.05] | clean |
| cold | cold_query_ms |  | 23 | 0.0328 | [0.0317, 0.0338] | native faster | 23 | 1 [0.977, 1.06] | clean |
| cold | cold_rss_first_mib |  | 23 | 0.533 | [0.529, 0.552] | native smaller | 23 | 1 [1, 1] | clean |
| cold | peak_rss_mib |  | 23 | 0.531 | [0.527, 0.543] | native smaller | 23 | 1 [1, 1] | clean |
| oltp_s | oltp_create_s | yes | 23 | 0.847 | [0.817, 0.858] | native faster | 24 | 0.997 [0.995, 1] | clean |
| oltp_s | oltp_lookup_key_s | yes | 23 | 0.978 | [0.968, 0.998] | native faster | 24 | 0.997 [0.995, 1] | clean |
| oltp_s | oltp_select_id_s | yes | 23 | 0.542 | [0.535, 0.556] | native faster | 24 | 1 [0.997, 1.01] | clean |
| oltp_s | oltp_update_s | yes | 23 | 0.733 | [0.694, 0.767] | native faster | 24 | 1 [0.997, 1] | clean |
| oltp_s | peak_rss_mib | yes | 23 | 0.331 | [0.309, 0.336] | native smaller | 24 | 1 [1, 1] | clean |
| oltp_s | load_docs_s |  | 23 | 0.162 | [0.143, 0.164] | native faster | 24 | 1 [0.987, 1.01] | clean |
| oltp_s | rss_base_mib |  | 23 | 0.535 | [0.533, 0.539] | native smaller | 24 | 1 [1, 1] | clean |
| oltp_m | oltp_create_s | yes | 22 | 0.858 | [0.818, 0.903] | native faster | 22 | 1 [0.999, 1] | clean |
| oltp_m | oltp_lookup_key_s | yes | 22 | 0.88 | [0.858, 0.92] | native faster | 22 | 0.996 [0.992, 0.999] | clean |
| oltp_m | oltp_select_id_s | yes | 22 | 0.535 | [0.52, 0.553] | native faster | 22 | 0.999 [0.991, 1] | clean |
| oltp_m | oltp_update_s | yes | 22 | 0.792 | [0.759, 0.812] | native faster | 22 | 1 [0.997, 1] | clean |
| oltp_m | peak_rss_mib | yes | 22 | 0.339 | [0.326, 0.352] | native smaller | 22 | 1 [1, 1] | clean |
| oltp_m | load_docs_s |  | 22 | 0.42 | [0.408, 0.432] | native faster | 22 | 1 [0.996, 1] | clean |
| oltp_m | rss_base_mib |  | 22 | 0.533 | [0.532, 0.536] | native smaller | 22 | 1 [1, 1] | clean |
| oltp_l | oltp_create_s | yes | 24 | 1.02 | [0.94, 1.07] | no difference | 23 | 1 [0.999, 1] | clean |
| oltp_l | oltp_lookup_key_s | yes | 24 | 0.986 | [0.935, 1.03] | no difference | 23 | 0.993 [0.989, 1] | clean |
| oltp_l | oltp_select_id_s | yes | 24 | 0.652 | [0.626, 0.678] | native faster | 23 | 0.999 [0.993, 1] | clean |
| oltp_l | oltp_update_s | yes | 24 | 0.943 | [0.914, 0.975] | native faster | 23 | 1 [0.999, 1.01] | clean |
| oltp_l | peak_rss_mib | yes | 24 | 0.333 | [0.322, 0.345] | native smaller | 23 | 0.992 [0.99, 1] | clean |
| oltp_l | load_docs_s |  | 24 | 1.14 | [1.12, 1.16] | JVM faster | 23 | 1 [1, 1] | clean |
| oltp_l | rss_base_mib |  | 24 | 0.538 | [0.533, 0.54] | native smaller | 23 | 1 [1, 1] | clean |
| sqlg_s | peak_rss_mib | yes | 21 | 0.436 | [0.42, 0.45] | native smaller | 21 | 1 [0.999, 1] | clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 21 | 0.186 | [0.179, 0.19] | native faster | 21 | 1 [0.996, 1] | clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 21 | 0.383 | [0.363, 0.396] | native faster | 21 | 0.999 [0.998, 1] | clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 21 | 0.131 | [0.129, 0.139] | native faster | 21 | 1 [0.995, 1] | clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 21 | 0.336 | [0.308, 0.364] | native faster | 21 | 0.996 [0.993, 1] | clean |
| sqlg_s | load_docs_s |  | 21 | 0.134 | [0.125, 0.23] | native faster | 21 | 1.02 [0.959, 1.06] | clean |
| sqlg_s | load_graph_s |  | 21 | 0.132 | [0.126, 0.144] | native faster | 21 | 1.01 [0.994, 1.04] | clean |
| sqlg_s | rss_base_mib |  | 21 | 0.534 | [0.532, 0.539] | native smaller | 21 | 1 [1, 1] | clean |
| sqlg_s | sqlg_groupby_p1_s |  | 21 | 0.104 | [0.0971, 0.11] | native faster | 21 | 1 [0.997, 1.01] | clean |
| sqlg_s | sqlg_groupby_p2_s |  | 21 | 0.148 | [0.13, 0.299] | native faster | 21 | 0.999 [0.993, 1.01] | clean |
| sqlg_m | peak_rss_mib | yes | 21 | 0.406 | [0.329, 0.425] | native smaller | 21 | 1 [0.999, 1] | clean |
| sqlg_m | sqlg_twohop_p1_s | yes | 21 | 0.192 | [0.187, 0.195] | native faster | 21 | 1 [0.998, 1.01] | clean |
| sqlg_m | sqlg_twohop_p2_s | yes | 21 | 0.388 | [0.372, 0.403] | native faster | 21 | 1 [0.997, 1] | clean |
| sqlg_m | sqlg_varlen_p1_s | yes | 21 | 0.123 | [0.115, 0.128] | native faster | 21 | 0.994 [0.981, 1] | clean |
| sqlg_m | sqlg_varlen_p2_s | yes | 21 | 0.328 | [0.319, 0.362] | native faster | 21 | 0.998 [0.986, 1] | clean |
| sqlg_m | load_docs_s |  | 21 | 0.35 | [0.326, 0.363] | native faster | 21 | 0.992 [0.976, 1.01] | clean |
| sqlg_m | load_graph_s |  | 21 | 0.261 | [0.25, 0.27] | native faster | 21 | 0.998 [0.993, 1] | clean |
| sqlg_m | rss_base_mib |  | 21 | 0.536 | [0.531, 0.539] | native smaller | 21 | 1 [1, 1] | clean |
| sqlg_m | sqlg_groupby_p1_s |  | 21 | 0.14 | [0.135, 0.146] | native faster | 21 | 1.01 [0.991, 1.02] | clean |
| sqlg_m | sqlg_groupby_p2_s |  | 21 | 0.355 | [0.25, 0.399] | native faster | 21 | 0.998 [0.992, 1.01] | clean |
| sqlg_l | peak_rss_mib | yes | 20 | 0.364 | [0.352, 0.402] | native smaller | 21 | 1 [0.997, 1.01] | clean |
| sqlg_l | sqlg_groupby_p1_s | yes | 20 | 0.409 | [0.38, 0.421] | native faster | 21 | 0.998 [0.995, 1] | clean |
| sqlg_l | sqlg_groupby_p2_s | yes | 20 | 0.468 | [0.397, 0.527] | native faster | 21 | 1 [0.997, 1] | clean |
| sqlg_l | sqlg_twohop_p1_s | yes | 20 | 0.186 | [0.181, 0.191] | native faster | 21 | 0.999 [0.992, 1.01] | clean |
| sqlg_l | sqlg_twohop_p2_s | yes | 20 | 0.376 | [0.346, 0.385] | native faster | 21 | 1 [0.999, 1] | clean |
| sqlg_l | sqlg_varlen_p1_s | yes | 20 | 0.15 | [0.137, 0.162] | native faster | 21 | 0.998 [0.989, 1.01] | clean |
| sqlg_l | sqlg_varlen_p2_s | yes | 20 | 0.35 | [0.346, 0.38] | native faster | 21 | 1.01 [0.998, 1.01] | clean |
| sqlg_l | load_docs_s |  | 20 | 0.819 | [0.812, 0.839] | native faster | 21 | 0.998 [0.99, 1] | clean |
| sqlg_l | load_graph_s |  | 20 | 0.787 | [0.762, 0.797] | native faster | 21 | 1 [0.998, 1] | clean |
| sqlg_l | rss_base_mib |  | 20 | 0.536 | [0.532, 0.539] | native smaller | 21 | 1 [1, 1] | clean |
| ingest_docs | ingest_docs_insert_s | yes | 21 | 0.918 | [0.881, 0.934] | native faster | 22 | 0.999 [0.997, 1] | clean |
| ingest_docs | peak_rss_mib | yes | 21 | 0.566 | [0.553, 0.577] | native smaller | 22 | 1 [0.997, 1] | clean |
| ingest_docs | ingest_docs_load_s |  | 21 | 0.933 | [0.903, 0.941] | native faster | 22 | 1 [0.997, 1] | clean |
| ingest_docs | rss_base_mib |  | 21 | 0.533 | [0.532, 0.537] | native smaller | 22 | 1 [1, 1] | clean |
| ingest_graph | ingest_graph_phase_s | yes | 24 | 0.742 | [0.727, 0.757] | native faster | 22 | 1 [0.994, 1.01] | clean |
| ingest_graph | peak_rss_mib | yes | 24 | 0.424 | [0.393, 0.442] | native smaller | 22 | 1 [0.997, 1] | clean |
| ingest_graph | ingest_graph_edges_s |  | 24 | 0.863 | [0.836, 0.88] | native faster | 22 | 1 [0.991, 1.02] | clean |
| ingest_graph | ingest_graph_vertices_s |  | 24 | 0.603 | [0.593, 0.612] | native faster | 22 | 0.999 [0.998, 1] | clean |
| ingest_graph | rss_base_mib |  | 24 | 0.533 | [0.533, 0.537] | native smaller | 22 | 1 [1, 1] | clean |
| conc_m | conc_read_s | yes | 23 | 0.832 | [0.789, 0.873] | native faster | 23 | 0.997 [0.992, 1] | clean |
| conc_m | conc_select_s | yes | 23 | 0.346 | [0.338, 0.354] | native faster | 23 | 0.99 [0.98, 1.01] | clean |
| conc_m | conc_update_s | yes | 23 | 0.501 | [0.478, 0.531] | native faster | 23 | 0.999 [0.993, 1] | clean |
| conc_m | peak_rss_mib | yes | 23 | 0.397 | [0.389, 0.399] | native smaller | 23 | 1 [1, 1] | clean |
| conc_m | load_docs_s |  | 23 | 0.418 | [0.415, 0.424] | native faster | 23 | 1 [0.998, 1] | clean |
| conc_m | rss_base_mib |  | 23 | 0.536 | [0.532, 0.537] | native smaller | 23 | 1 [1, 1] | clean |
| conc_l | conc_read_s | yes | 22 | 0.873 | [0.862, 0.885] | native faster | 23 | 1 [0.997, 1.01] | clean |
| conc_l | conc_select_s | yes | 22 | 0.34 | [0.328, 0.352] | native faster | 23 | 1 [0.99, 1.01] | clean |
| conc_l | conc_update_s | yes | 22 | 0.591 | [0.569, 0.606] | native faster | 23 | 1 [0.967, 1.02] | clean |
| conc_l | peak_rss_mib | yes | 22 | 0.322 | [0.305, 0.343] | native smaller | 23 | 1 [0.993, 1.02] | clean |
| conc_l | load_docs_s |  | 22 | 1.14 | [1.11, 1.17] | JVM faster | 23 | 0.999 [0.997, 1] | clean |
| conc_l | rss_base_mib |  | 22 | 0.533 | [0.531, 0.537] | native smaller | 23 | 1 [1, 1] | clean |
| long_m | long_p1_s | yes | 19 | 1.02 | [1, 1.05] | no difference | 19 | 0.998 [0.997, 1] | clean |
| long_m | long_p6_s | yes | 19 | 1.81 | [1.81, 1.83] | JVM faster | 19 | 1 [0.999, 1] | clean |
| long_m | peak_rss_mib | yes | 19 | 0.325 | [0.316, 0.35] | native smaller | 19 | 1 [1, 1] | clean |
| long_m | load_docs_s |  | 19 | 0.424 | [0.412, 0.433] | native faster | 19 | 0.999 [0.996, 1] | clean |
| long_m | long_p2_s |  | 19 | 1.54 | [1.5, 1.58] | JVM faster | 19 | 1 [0.999, 1] | clean |
| long_m | long_p3_s |  | 19 | 1.81 | [1.8, 1.83] | JVM faster | 19 | 1 [0.998, 1] | clean |
| long_m | long_p4_s |  | 19 | 1.82 | [1.81, 1.83] | JVM faster | 19 | 1 [0.997, 1] | clean |
| long_m | long_p5_s |  | 19 | 1.81 | [1.81, 1.83] | JVM faster | 19 | 0.999 [0.997, 1] | clean |
| long_m | long_p6_over_p1 |  | 19 | 1.79 | [1.71, 1.81] | JVM faster | 19 | 1 [0.998, 1] | clean |
| long_m | long_total_s |  | 19 | 1.55 | [1.54, 1.57] | JVM faster | 19 | 1 [0.999, 1] | clean |
| long_m | rss_base_mib |  | 19 | 0.537 | [0.532, 0.545] | native smaller | 19 | 1 [1, 1] | clean |

## Rows of the `which-package` decision table (generated; native / JVM, 95% CI, verdict)

- **Start-up**
  - cold cold_first_query_ms: 0.163 [0.157, 0.173] n=23, **native faster**
- **Memory, idle**
  - cold cold_rss_mib: 0.547 [0.53, 0.552] n=23, **native smaller**
- **Memory, peak per workload**
  - cold peak_rss_mib: 0.531 [0.527, 0.543] n=23, **native smaller**
  - oltp_s peak_rss_mib: 0.331 [0.309, 0.336] n=23, **native smaller**
  - oltp_m peak_rss_mib: 0.339 [0.326, 0.352] n=22, **native smaller**
  - oltp_l peak_rss_mib: 0.333 [0.322, 0.345] n=24, **native smaller**
  - sqlg_s peak_rss_mib: 0.436 [0.42, 0.45] n=21, **native smaller**
  - sqlg_m peak_rss_mib: 0.406 [0.329, 0.425] n=21, **native smaller**
  - sqlg_l peak_rss_mib: 0.364 [0.352, 0.402] n=20, **native smaller**
  - ingest_docs peak_rss_mib: 0.566 [0.553, 0.577] n=21, **native smaller**
  - ingest_graph peak_rss_mib: 0.424 [0.393, 0.442] n=24, **native smaller**
  - conc_m peak_rss_mib: 0.397 [0.389, 0.399] n=23, **native smaller**
  - conc_l peak_rss_mib: 0.322 [0.305, 0.343] n=22, **native smaller**
  - long_m peak_rss_mib: 0.325 [0.316, 0.35] n=19, **native smaller**
- **Throughput on long loads**
  - ingest_docs ingest_docs_insert_s: 0.918 [0.881, 0.934] n=21, **native faster**
  - ingest_graph ingest_graph_phase_s: 0.742 [0.727, 0.757] n=24, **native faster**
  - long_m long_p1_s: 1.02 [1, 1.05] n=19, **no difference**
  - long_m long_p6_s: 1.81 [1.81, 1.83] n=19, **JVM faster**
- **Speed on your data: OLTP (small / medium / large)**
  - oltp_s oltp_lookup_key_s: 0.978 [0.968, 0.998] n=23, **native faster**
  - oltp_m oltp_lookup_key_s: 0.88 [0.858, 0.92] n=22, **native faster**
  - oltp_l oltp_lookup_key_s: 0.986 [0.935, 1.03] n=24, **no difference**
  - oltp_s oltp_select_id_s: 0.542 [0.535, 0.556] n=23, **native faster**
  - oltp_m oltp_select_id_s: 0.535 [0.52, 0.553] n=22, **native faster**
  - oltp_l oltp_select_id_s: 0.652 [0.626, 0.678] n=24, **native faster**
  - oltp_s oltp_update_s: 0.733 [0.694, 0.767] n=23, **native faster**
  - oltp_m oltp_update_s: 0.792 [0.759, 0.812] n=22, **native faster**
  - oltp_l oltp_update_s: 0.943 [0.914, 0.975] n=24, **native faster**
  - oltp_s oltp_create_s: 0.847 [0.817, 0.858] n=23, **native faster**
  - oltp_m oltp_create_s: 0.858 [0.818, 0.903] n=22, **native faster**
  - oltp_l oltp_create_s: 1.02 [0.94, 1.07] n=24, **no difference**
- **Speed on your data: SQL and graph (small / medium / large)**
  - sqlg_s sqlg_twohop_p1_s: 0.186 [0.179, 0.19] n=21, **native faster**
  - sqlg_m sqlg_twohop_p1_s: 0.192 [0.187, 0.195] n=21, **native faster**
  - sqlg_l sqlg_twohop_p1_s: 0.186 [0.181, 0.191] n=20, **native faster**
  - sqlg_s sqlg_varlen_p1_s: 0.131 [0.129, 0.139] n=21, **native faster**
  - sqlg_m sqlg_varlen_p1_s: 0.123 [0.115, 0.128] n=21, **native faster**
  - sqlg_l sqlg_varlen_p1_s: 0.15 [0.137, 0.162] n=20, **native faster**
  - sqlg_s sqlg_groupby_p1_s: 0.104 [0.0971, 0.11] n=21, **native faster**
  - sqlg_m sqlg_groupby_p1_s: 0.14 [0.135, 0.146] n=21, **native faster**
  - sqlg_l sqlg_groupby_p1_s: 0.409 [0.38, 0.421] n=20, **native faster**
  - sqlg_s sqlg_groupby_p2_s: 0.148 [0.13, 0.299] n=21, **native faster**
  - sqlg_m sqlg_groupby_p2_s: 0.355 [0.25, 0.399] n=21, **native faster**
  - sqlg_l sqlg_groupby_p2_s: 0.468 [0.397, 0.527] n=20, **native faster**
- **Concurrent use (medium / large)**
  - conc_m conc_read_s: 0.832 [0.789, 0.873] n=23, **native faster**
  - conc_l conc_read_s: 0.873 [0.862, 0.885] n=22, **native faster**
  - conc_m conc_select_s: 0.346 [0.338, 0.354] n=23, **native faster**
  - conc_l conc_select_s: 0.34 [0.328, 0.352] n=22, **native faster**
  - conc_m conc_update_s: 0.501 [0.478, 0.531] n=23, **native faster**
  - conc_l conc_update_s: 0.591 [0.569, 0.606] n=22, **native faster**

Weak list:
- oltp_l oltp_create_s: relative CI width 0.124 > 0.10 ([0.94, 1.07])
- sqlg_s sqlg_varlen_p2_s: relative CI width 0.165 > 0.10 ([0.308, 0.364])
- sqlg_m peak_rss_mib: relative CI width 0.236 > 0.10 ([0.329, 0.425])
- sqlg_m sqlg_varlen_p1_s: relative CI width 0.103 > 0.10 ([0.115, 0.128])
- sqlg_m sqlg_varlen_p2_s: relative CI width 0.129 > 0.10 ([0.319, 0.362])
- sqlg_l peak_rss_mib: relative CI width 0.138 > 0.10 ([0.352, 0.402])
- sqlg_l sqlg_groupby_p2_s: relative CI width 0.278 > 0.10 ([0.397, 0.527])
- sqlg_l sqlg_twohop_p2_s: relative CI width 0.104 > 0.10 ([0.346, 0.385])
- sqlg_l sqlg_varlen_p1_s: relative CI width 0.166 > 0.10 ([0.137, 0.162])
- ingest_graph peak_rss_mib: relative CI width 0.116 > 0.10 ([0.393, 0.442])
- conc_m conc_read_s: relative CI width 0.102 > 0.10 ([0.789, 0.873])
- conc_m conc_update_s: relative CI width 0.105 > 0.10 ([0.478, 0.531])
- conc_l peak_rss_mib: relative CI width 0.118 > 0.10 ([0.305, 0.343])
- long_m peak_rss_mib: relative CI width 0.105 > 0.10 ([0.316, 0.35])

WEAK: oltp_l oltp_create_s: relative CI width 0.124 > 0.10 ([0.94, 1.07]); sqlg_s sqlg_varlen_p2_s: relative CI width 0.165 > 0.10 ([0.308, 0.364]); sqlg_m peak_rss_mib: relative CI width 0.236 > 0.10 ([0.329, 0.425]); sqlg_m sqlg_varlen_p1_s: relative CI width 0.103 > 0.10 ([0.115, 0.128]); sqlg_m sqlg_varlen_p2_s: relative CI width 0.129 > 0.10 ([0.319, 0.362]); sqlg_l peak_rss_mib: relative CI width 0.138 > 0.10 ([0.352, 0.402]); ... (14 items in weak.txt)
