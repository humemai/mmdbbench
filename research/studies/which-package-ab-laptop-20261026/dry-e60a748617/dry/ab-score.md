# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [0, 5120] MiB, JVM [0, 5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_create_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_import_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_process_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_query_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | cold_rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| cold | peak_rss_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | oltp_create_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | oltp_lookup_key_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | oltp_select_id_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | oltp_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_s | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | oltp_create_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | oltp_lookup_key_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | oltp_select_id_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | oltp_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_m | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_create_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_lookup_key_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_select_id_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | load_graph_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | load_graph_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_m | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | load_graph_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_l | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_docs | ingest_docs_insert_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_docs | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_docs | ingest_docs_load_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_docs | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_graph | ingest_graph_phase_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_graph | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_graph | ingest_graph_edges_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_graph | ingest_graph_vertices_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| ingest_graph | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | conc_read_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | conc_select_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | conc_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_m | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | conc_read_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | conc_select_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | conc_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| conc_l | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p6_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p2_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p3_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p4_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p5_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_p6_over_p1 |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | long_total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| long_m | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |

## Rows of the `which-package` decision table (generated; native / JVM, 95% CI, verdict)

- **Start-up**
  - cold cold_first_query_ms: no figure
- **Memory, idle**
  - cold cold_rss_mib: no figure
- **Memory, peak per workload**
  - cold peak_rss_mib: no figure
  - oltp_s peak_rss_mib: no figure
  - oltp_m peak_rss_mib: no figure
  - oltp_l peak_rss_mib: no figure
  - sqlg_s peak_rss_mib: no figure
  - sqlg_m peak_rss_mib: no figure
  - sqlg_l peak_rss_mib: no figure
  - ingest_docs peak_rss_mib: no figure
  - ingest_graph peak_rss_mib: no figure
  - conc_m peak_rss_mib: no figure
  - conc_l peak_rss_mib: no figure
  - long_m peak_rss_mib: no figure
- **Throughput on long loads**
  - ingest_docs ingest_docs_insert_s: no figure
  - ingest_graph ingest_graph_phase_s: no figure
  - long_m long_p1_s: no figure
  - long_m long_p6_s: no figure
- **Speed on your data: OLTP (small / medium / large)**
  - oltp_s oltp_lookup_key_s: no figure
  - oltp_m oltp_lookup_key_s: no figure
  - oltp_l oltp_lookup_key_s: no figure
  - oltp_s oltp_select_id_s: no figure
  - oltp_m oltp_select_id_s: no figure
  - oltp_l oltp_select_id_s: no figure
  - oltp_s oltp_update_s: no figure
  - oltp_m oltp_update_s: no figure
  - oltp_l oltp_update_s: no figure
  - oltp_s oltp_create_s: no figure
  - oltp_m oltp_create_s: no figure
  - oltp_l oltp_create_s: no figure
- **Speed on your data: SQL and graph (small / medium / large)**
  - sqlg_s sqlg_twohop_p1_s: no figure
  - sqlg_m sqlg_twohop_p1_s: no figure
  - sqlg_l sqlg_twohop_p1_s: no figure
  - sqlg_s sqlg_varlen_p1_s: no figure
  - sqlg_m sqlg_varlen_p1_s: no figure
  - sqlg_l sqlg_varlen_p1_s: no figure
  - sqlg_s sqlg_groupby_p1_s: no figure
  - sqlg_m sqlg_groupby_p1_s: no figure
  - sqlg_l sqlg_groupby_p1_s: no figure
  - sqlg_s sqlg_groupby_p2_s: no figure
  - sqlg_m sqlg_groupby_p2_s: no figure
  - sqlg_l sqlg_groupby_p2_s: no figure
- **Concurrent use (medium / large)**
  - conc_m conc_read_s: no figure
  - conc_l conc_read_s: no figure
  - conc_m conc_select_s: no figure
  - conc_l conc_select_s: no figure
  - conc_m conc_update_s: no figure
  - conc_l conc_update_s: no figure

Weak list:
- the native runs did not all get the same maximum heap (heap_max_mib [0, 5120]): the wheel default follows the RAM the process sees
- the jvm runs did not all get the same maximum heap (heap_max_mib [0, 5120]): the wheel default follows the RAM the process sees
- cold cold_first_query_ms: 0 clean pairs (need 10)
- cold cold_first_query_ms A/A: 0 clean pairs (need 10)
- cold cold_rss_mib: 0 clean pairs (need 10)
- cold cold_rss_mib A/A: 0 clean pairs (need 10)
- oltp_s oltp_create_s: 0 clean pairs (need 10)
- oltp_s oltp_create_s A/A: 0 clean pairs (need 10)
- oltp_s oltp_lookup_key_s: 0 clean pairs (need 10)
- oltp_s oltp_lookup_key_s A/A: 0 clean pairs (need 10)
- oltp_s oltp_select_id_s: 0 clean pairs (need 10)
- oltp_s oltp_select_id_s A/A: 0 clean pairs (need 10)
- oltp_s oltp_update_s: 0 clean pairs (need 10)
- oltp_s oltp_update_s A/A: 0 clean pairs (need 10)
- oltp_s peak_rss_mib: 0 clean pairs (need 10)
- oltp_s peak_rss_mib A/A: 0 clean pairs (need 10)
- oltp_m oltp_create_s: 0 clean pairs (need 10)
- oltp_m oltp_create_s A/A: 0 clean pairs (need 10)
- oltp_m oltp_lookup_key_s: 0 clean pairs (need 10)
- oltp_m oltp_lookup_key_s A/A: 0 clean pairs (need 10)
- oltp_m oltp_select_id_s: 0 clean pairs (need 10)
- oltp_m oltp_select_id_s A/A: 0 clean pairs (need 10)
- oltp_m oltp_update_s: 0 clean pairs (need 10)
- oltp_m oltp_update_s A/A: 0 clean pairs (need 10)
- oltp_m peak_rss_mib: 0 clean pairs (need 10)
- oltp_m peak_rss_mib A/A: 0 clean pairs (need 10)
- oltp_l oltp_create_s: 0 clean pairs (need 10)
- oltp_l oltp_create_s A/A: 0 clean pairs (need 10)
- oltp_l oltp_lookup_key_s: 0 clean pairs (need 10)
- oltp_l oltp_lookup_key_s A/A: 0 clean pairs (need 10)
- oltp_l oltp_select_id_s: 0 clean pairs (need 10)
- oltp_l oltp_select_id_s A/A: 0 clean pairs (need 10)
- oltp_l oltp_update_s: 0 clean pairs (need 10)
- oltp_l oltp_update_s A/A: 0 clean pairs (need 10)
- oltp_l peak_rss_mib: 0 clean pairs (need 10)
- oltp_l peak_rss_mib A/A: 0 clean pairs (need 10)
- sqlg_s peak_rss_mib: 0 clean pairs (need 10)
- sqlg_s peak_rss_mib A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_groupby_p1_s: 0 clean pairs (need 10)
- sqlg_s sqlg_groupby_p1_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_groupby_p2_s: 0 clean pairs (need 10)
- sqlg_s sqlg_groupby_p2_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p1_s: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p1_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p2_s: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p2_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p1_s: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p1_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p2_s: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p2_s A/A: 0 clean pairs (need 10)
- sqlg_m peak_rss_mib: 0 clean pairs (need 10)
- sqlg_m peak_rss_mib A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_groupby_p1_s: 0 clean pairs (need 10)
- sqlg_m sqlg_groupby_p1_s A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_groupby_p2_s: 0 clean pairs (need 10)
- sqlg_m sqlg_groupby_p2_s A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_twohop_p1_s: 0 clean pairs (need 10)
- sqlg_m sqlg_twohop_p1_s A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_twohop_p2_s: 0 clean pairs (need 10)
- sqlg_m sqlg_twohop_p2_s A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_varlen_p1_s: 0 clean pairs (need 10)
- sqlg_m sqlg_varlen_p1_s A/A: 0 clean pairs (need 10)
- sqlg_m sqlg_varlen_p2_s: 0 clean pairs (need 10)
- sqlg_m sqlg_varlen_p2_s A/A: 0 clean pairs (need 10)
- sqlg_l peak_rss_mib: 0 clean pairs (need 10)
- sqlg_l peak_rss_mib A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_groupby_p1_s: 0 clean pairs (need 10)
- sqlg_l sqlg_groupby_p1_s A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_groupby_p2_s: 0 clean pairs (need 10)
- sqlg_l sqlg_groupby_p2_s A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_twohop_p1_s: 0 clean pairs (need 10)
- sqlg_l sqlg_twohop_p1_s A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_twohop_p2_s: 0 clean pairs (need 10)
- sqlg_l sqlg_twohop_p2_s A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_varlen_p1_s: 0 clean pairs (need 10)
- sqlg_l sqlg_varlen_p1_s A/A: 0 clean pairs (need 10)
- sqlg_l sqlg_varlen_p2_s: 0 clean pairs (need 10)
- sqlg_l sqlg_varlen_p2_s A/A: 0 clean pairs (need 10)
- ingest_docs ingest_docs_insert_s: 0 clean pairs (need 10)
- ingest_docs ingest_docs_insert_s A/A: 0 clean pairs (need 10)
- ingest_docs peak_rss_mib: 0 clean pairs (need 10)
- ingest_docs peak_rss_mib A/A: 0 clean pairs (need 10)
- ingest_graph ingest_graph_phase_s: 0 clean pairs (need 10)
- ingest_graph ingest_graph_phase_s A/A: 0 clean pairs (need 10)
- ingest_graph peak_rss_mib: 0 clean pairs (need 10)
- ingest_graph peak_rss_mib A/A: 0 clean pairs (need 10)
- conc_m conc_read_s: 0 clean pairs (need 10)
- conc_m conc_read_s A/A: 0 clean pairs (need 10)
- conc_m conc_select_s: 0 clean pairs (need 10)
- conc_m conc_select_s A/A: 0 clean pairs (need 10)
- conc_m conc_update_s: 0 clean pairs (need 10)
- conc_m conc_update_s A/A: 0 clean pairs (need 10)
- conc_m peak_rss_mib: 0 clean pairs (need 10)
- conc_m peak_rss_mib A/A: 0 clean pairs (need 10)
- conc_l conc_read_s: 0 clean pairs (need 10)
- conc_l conc_read_s A/A: 0 clean pairs (need 10)
- conc_l conc_select_s: 0 clean pairs (need 10)
- conc_l conc_select_s A/A: 0 clean pairs (need 10)
- conc_l conc_update_s: 0 clean pairs (need 10)
- conc_l conc_update_s A/A: 0 clean pairs (need 10)
- conc_l peak_rss_mib: 0 clean pairs (need 10)
- conc_l peak_rss_mib A/A: 0 clean pairs (need 10)
- long_m long_p1_s: 0 clean pairs (need 10)
- long_m long_p1_s A/A: 0 clean pairs (need 10)
- long_m long_p6_s: 0 clean pairs (need 10)
- long_m long_p6_s A/A: 0 clean pairs (need 10)
- long_m peak_rss_mib: 0 clean pairs (need 10)
- long_m peak_rss_mib A/A: 0 clean pairs (need 10)

WEAK: the native runs did not all get the same maximum heap (heap_max_mib [0, 5120]): the wheel default follows the RAM the process sees; the jvm runs did not all get the same maximum heap (heap_max_mib [0, 5120]): the wheel default follows the RAM the process sees; cold cold_first_query_ms: 0 clean pairs (need 10); cold cold_first_query_ms A/A: 0 clean pairs (need 10); cold cold_rss_mib: 0 clean pairs (need 10); cold cold_rss_mib A/A: 0 clean pairs (need 10); ... (108 items in weak.txt)
