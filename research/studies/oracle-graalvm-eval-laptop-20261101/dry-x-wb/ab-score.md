# ab.py score: line wb of the Oracle GraalVM 25.0.4 (GFTC) evaluation, one native wheel, only libarcadedb.so differs per arm (internal evaluation, not what the arcadedb wheels ship)

Arms scored: A C O Z; maximum heap seen: [15539] MiB. ab.py --noise, ABBA, round 0 dropped. Ratio = second / first arm of the pair, < 1 = the second arm is faster (time) / smaller (RSS) / cheaper (cost); for qps > 1 the second is faster. gate = the figure feeds the stop rule. A = CE -O3 (reference), C = CE -O2 (shipped), O = Oracle -O3, Q = Oracle -O3 + Vector API (panama), Z = A again (A/A).

## A/A control: Z against A

| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |
|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 1 | - | - | too few pairs |
| cold | cold_rss_mib | yes | 1 | - | - | too few pairs |
| cold | cold_create_ms |  | 1 | - | - | too few pairs |
| cold | cold_import_ms |  | 1 | - | - | too few pairs |
| cold | cold_process_ms |  | 1 | - | - | too few pairs |
| cold | cold_query_ms |  | 1 | - | - | too few pairs |
| cold | cold_rss_first_mib |  | 1 | - | - | too few pairs |
| cold | peak_rss_mib |  | 1 | - | - | too few pairs |
| oltp_s | oltp_create_s | yes | 1 | - | - | too few pairs |
| oltp_s | oltp_lookup_key_s | yes | 1 | - | - | too few pairs |
| oltp_s | oltp_select_id_s | yes | 1 | - | - | too few pairs |
| oltp_s | oltp_update_s | yes | 1 | - | - | too few pairs |
| oltp_s | peak_rss_mib | yes | 1 | - | - | too few pairs |
| oltp_s | load_docs_s |  | 1 | - | - | too few pairs |
| oltp_s | rss_base_mib |  | 1 | - | - | too few pairs |
| oltp_m | oltp_create_s | yes | 0 | - | - | too few pairs |
| oltp_m | oltp_lookup_key_s | yes | 0 | - | - | too few pairs |
| oltp_m | oltp_select_id_s | yes | 0 | - | - | too few pairs |
| oltp_m | oltp_update_s | yes | 0 | - | - | too few pairs |
| oltp_m | peak_rss_mib | yes | 0 | - | - | too few pairs |
| oltp_m | load_docs_s |  | 0 | - | - | too few pairs |
| oltp_m | rss_base_mib |  | 0 | - | - | too few pairs |
| oltp_l | oltp_create_s | yes | 1 | - | - | too few pairs |
| oltp_l | oltp_lookup_key_s | yes | 1 | - | - | too few pairs |
| oltp_l | oltp_select_id_s | yes | 1 | - | - | too few pairs |
| oltp_l | oltp_update_s | yes | 1 | - | - | too few pairs |
| oltp_l | peak_rss_mib | yes | 1 | - | - | too few pairs |
| oltp_l | load_docs_s |  | 1 | - | - | too few pairs |
| oltp_l | rss_base_mib |  | 1 | - | - | too few pairs |
| sqlg_s | peak_rss_mib | yes | 1 | - | - | too few pairs |
| sqlg_s | sqlg_twohop_p1_s | yes | 1 | - | - | too few pairs |
| sqlg_s | sqlg_twohop_p2_s | yes | 1 | - | - | too few pairs |
| sqlg_s | sqlg_varlen_p1_s | yes | 1 | - | - | too few pairs |
| sqlg_s | sqlg_varlen_p2_s | yes | 1 | - | - | too few pairs |
| sqlg_s | load_docs_s |  | 1 | - | - | too few pairs |
| sqlg_s | load_graph_s |  | 1 | - | - | too few pairs |
| sqlg_s | rss_base_mib |  | 1 | - | - | too few pairs |
| sqlg_s | sqlg_groupby_p1_s |  | 1 | - | - | too few pairs |
| sqlg_s | sqlg_groupby_p2_s |  | 1 | - | - | too few pairs |
| sqlg_m | peak_rss_mib | yes | 0 | - | - | too few pairs |
| sqlg_m | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs |
| sqlg_m | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs |
| sqlg_m | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs |
| sqlg_m | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs |
| sqlg_m | load_docs_s |  | 0 | - | - | too few pairs |
| sqlg_m | load_graph_s |  | 0 | - | - | too few pairs |
| sqlg_m | rss_base_mib |  | 0 | - | - | too few pairs |
| sqlg_m | sqlg_groupby_p1_s |  | 0 | - | - | too few pairs |
| sqlg_m | sqlg_groupby_p2_s |  | 0 | - | - | too few pairs |
| sqlg_l | peak_rss_mib | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs |
| sqlg_l | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs |
| sqlg_l | load_docs_s |  | 0 | - | - | too few pairs |
| sqlg_l | load_graph_s |  | 0 | - | - | too few pairs |
| sqlg_l | rss_base_mib |  | 0 | - | - | too few pairs |
| ingest_docs | ingest_docs_insert_s | yes | 1 | - | - | too few pairs |
| ingest_docs | peak_rss_mib | yes | 1 | - | - | too few pairs |
| ingest_docs | ingest_docs_load_s |  | 1 | - | - | too few pairs |
| ingest_docs | rss_base_mib |  | 1 | - | - | too few pairs |
| ingest_graph | ingest_graph_phase_s | yes | 1 | - | - | too few pairs |
| ingest_graph | peak_rss_mib | yes | 1 | - | - | too few pairs |
| ingest_graph | ingest_graph_edges_s |  | 1 | - | - | too few pairs |
| ingest_graph | ingest_graph_vertices_s |  | 1 | - | - | too few pairs |
| ingest_graph | rss_base_mib |  | 1 | - | - | too few pairs |
| conc_m | conc_read_s | yes | 1 | - | - | too few pairs |
| conc_m | conc_select_s | yes | 1 | - | - | too few pairs |
| conc_m | conc_update_s | yes | 1 | - | - | too few pairs |
| conc_m | peak_rss_mib | yes | 1 | - | - | too few pairs |
| conc_m | load_docs_s |  | 1 | - | - | too few pairs |
| conc_m | rss_base_mib |  | 1 | - | - | too few pairs |
| conc_l | conc_read_s | yes | 1 | - | - | too few pairs |
| conc_l | conc_select_s | yes | 1 | - | - | too few pairs |
| conc_l | conc_update_s | yes | 1 | - | - | too few pairs |
| conc_l | peak_rss_mib | yes | 1 | - | - | too few pairs |
| conc_l | load_docs_s |  | 1 | - | - | too few pairs |
| conc_l | rss_base_mib |  | 1 | - | - | too few pairs |
| long_m | long_p1_s | yes | 1 | - | - | too few pairs |
| long_m | long_p6_s | yes | 1 | - | - | too few pairs |
| long_m | peak_rss_mib | yes | 1 | - | - | too few pairs |
| long_m | load_docs_s |  | 1 | - | - | too few pairs |
| long_m | long_p2_s |  | 1 | - | - | too few pairs |
| long_m | long_p3_s |  | 1 | - | - | too few pairs |
| long_m | long_p4_s |  | 1 | - | - | too few pairs |
| long_m | long_p5_s |  | 1 | - | - | too few pairs |
| long_m | long_p6_over_p1 |  | 1 | - | - | too few pairs |
| long_m | long_total_s |  | 1 | - | - | too few pairs |
| long_m | rss_base_mib |  | 1 | - | - | too few pairs |

## OvA: Oracle -O3 Serial vs CE -O3 reference (ratio = O / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 1 | - | - | too few pairs | - |
| cold | cold_rss_mib | yes | 1 | - | - | too few pairs | - |
| cold | cold_create_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_import_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_process_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_query_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_rss_first_mib |  | 1 | - | - | too few pairs | - |
| cold | peak_rss_mib |  | 1 | - | - | too few pairs | - |
| oltp_s | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_s | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_s | rss_base_mib |  | 1 | - | - | too few pairs | - |
| oltp_m | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| oltp_l | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_l | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_l | rss_base_mib |  | 1 | - | - | too few pairs | - |
| sqlg_s | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_twohop_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_twohop_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_varlen_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_varlen_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_s | load_docs_s |  | 1 | - | - | too few pairs | - |
| sqlg_s | load_graph_s |  | 1 | - | - | too few pairs | - |
| sqlg_s | rss_base_mib |  | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_groupby_p1_s |  | 1 | - | - | too few pairs | - |
| sqlg_s | sqlg_groupby_p2_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_twohop_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_twohop_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_varlen_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_varlen_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | load_graph_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_groupby_p1_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_groupby_p2_s |  | 1 | - | - | too few pairs | - |
| sqlg_l | peak_rss_mib | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | load_docs_s |  | 0 | - | - | too few pairs | - |
| sqlg_l | load_graph_s |  | 0 | - | - | too few pairs | - |
| sqlg_l | rss_base_mib |  | 0 | - | - | too few pairs | - |
| ingest_docs | ingest_docs_insert_s | yes | 1 | - | - | too few pairs | - |
| ingest_docs | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| ingest_docs | ingest_docs_load_s |  | 1 | - | - | too few pairs | - |
| ingest_docs | rss_base_mib |  | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_phase_s | yes | 1 | - | - | too few pairs | - |
| ingest_graph | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_edges_s |  | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_vertices_s |  | 1 | - | - | too few pairs | - |
| ingest_graph | rss_base_mib |  | 1 | - | - | too few pairs | - |
| conc_m | conc_read_s | yes | 1 | - | - | too few pairs | - |
| conc_m | conc_select_s | yes | 1 | - | - | too few pairs | - |
| conc_m | conc_update_s | yes | 1 | - | - | too few pairs | - |
| conc_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| conc_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| conc_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| conc_l | conc_read_s | yes | 1 | - | - | too few pairs | - |
| conc_l | conc_select_s | yes | 1 | - | - | too few pairs | - |
| conc_l | conc_update_s | yes | 1 | - | - | too few pairs | - |
| conc_l | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| conc_l | load_docs_s |  | 1 | - | - | too few pairs | - |
| conc_l | rss_base_mib |  | 1 | - | - | too few pairs | - |
| long_m | long_p1_s | yes | 1 | - | - | too few pairs | - |
| long_m | long_p6_s | yes | 1 | - | - | too few pairs | - |
| long_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| long_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p2_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p3_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p4_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p5_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p6_over_p1 |  | 1 | - | - | too few pairs | - |
| long_m | long_total_s |  | 1 | - | - | too few pairs | - |
| long_m | rss_base_mib |  | 1 | - | - | too few pairs | - |

## CvA: CE -O2 (shipped) vs CE -O3 reference (ratio = C / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 1 | - | - | too few pairs | - |
| cold | cold_rss_mib | yes | 1 | - | - | too few pairs | - |
| cold | cold_create_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_import_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_process_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_query_ms |  | 1 | - | - | too few pairs | - |
| cold | cold_rss_first_mib |  | 1 | - | - | too few pairs | - |
| cold | peak_rss_mib |  | 1 | - | - | too few pairs | - |
| oltp_s | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_s | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_s | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_s | rss_base_mib |  | 1 | - | - | too few pairs | - |
| oltp_m | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| oltp_l | oltp_create_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_lookup_key_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_select_id_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | oltp_update_s | yes | 1 | - | - | too few pairs | - |
| oltp_l | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| oltp_l | load_docs_s |  | 1 | - | - | too few pairs | - |
| oltp_l | rss_base_mib |  | 1 | - | - | too few pairs | - |
| sqlg_s | peak_rss_mib | yes | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_s | load_docs_s |  | 0 | - | - | too few pairs | - |
| sqlg_s | load_graph_s |  | 0 | - | - | too few pairs | - |
| sqlg_s | rss_base_mib |  | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_groupby_p1_s |  | 0 | - | - | too few pairs | - |
| sqlg_s | sqlg_groupby_p2_s |  | 0 | - | - | too few pairs | - |
| sqlg_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_twohop_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_twohop_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_varlen_p1_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_varlen_p2_s | yes | 1 | - | - | too few pairs | - |
| sqlg_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | load_graph_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_groupby_p1_s |  | 1 | - | - | too few pairs | - |
| sqlg_m | sqlg_groupby_p2_s |  | 1 | - | - | too few pairs | - |
| sqlg_l | peak_rss_mib | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_groupby_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_groupby_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | - |
| sqlg_l | load_docs_s |  | 0 | - | - | too few pairs | - |
| sqlg_l | load_graph_s |  | 0 | - | - | too few pairs | - |
| sqlg_l | rss_base_mib |  | 0 | - | - | too few pairs | - |
| ingest_docs | ingest_docs_insert_s | yes | 1 | - | - | too few pairs | - |
| ingest_docs | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| ingest_docs | ingest_docs_load_s |  | 1 | - | - | too few pairs | - |
| ingest_docs | rss_base_mib |  | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_phase_s | yes | 1 | - | - | too few pairs | - |
| ingest_graph | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_edges_s |  | 1 | - | - | too few pairs | - |
| ingest_graph | ingest_graph_vertices_s |  | 1 | - | - | too few pairs | - |
| ingest_graph | rss_base_mib |  | 1 | - | - | too few pairs | - |
| conc_m | conc_read_s | yes | 1 | - | - | too few pairs | - |
| conc_m | conc_select_s | yes | 1 | - | - | too few pairs | - |
| conc_m | conc_update_s | yes | 1 | - | - | too few pairs | - |
| conc_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| conc_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| conc_m | rss_base_mib |  | 1 | - | - | too few pairs | - |
| conc_l | conc_read_s | yes | 1 | - | - | too few pairs | - |
| conc_l | conc_select_s | yes | 1 | - | - | too few pairs | - |
| conc_l | conc_update_s | yes | 1 | - | - | too few pairs | - |
| conc_l | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| conc_l | load_docs_s |  | 1 | - | - | too few pairs | - |
| conc_l | rss_base_mib |  | 1 | - | - | too few pairs | - |
| long_m | long_p1_s | yes | 1 | - | - | too few pairs | - |
| long_m | long_p6_s | yes | 1 | - | - | too few pairs | - |
| long_m | peak_rss_mib | yes | 1 | - | - | too few pairs | - |
| long_m | load_docs_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p2_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p3_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p4_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p5_s |  | 1 | - | - | too few pairs | - |
| long_m | long_p6_over_p1 |  | 1 | - | - | too few pairs | - |
| long_m | long_total_s |  | 1 | - | - | too few pairs | - |
| long_m | rss_base_mib |  | 1 | - | - | too few pairs | - |

## Verdicts (generated; per unit and gating pair; no SHIP verdict: Oracle GraalVM output cannot be shipped by us)

- VERDICT OvA cold (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (cold_first_query_ms too few pairs)
- VERDICT OvA oltp_s (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT OvA oltp_m (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT OvA oltp_l (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT OvA sqlg_s (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT OvA sqlg_m (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT OvA sqlg_l (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 6 gating time medians n/a (sqlg_groupby_p1_s too few pairs, sqlg_groupby_p2_s too few pairs, sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT OvA ingest_docs (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (ingest_docs_insert_s too few pairs)
- VERDICT OvA ingest_graph (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (ingest_graph_phase_s too few pairs)
- VERDICT OvA conc_m (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 3 gating time medians n/a (conc_read_s too few pairs, conc_select_s too few pairs, conc_update_s too few pairs)
- VERDICT OvA conc_l (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 3 gating time medians n/a (conc_read_s too few pairs, conc_select_s too few pairs, conc_update_s too few pairs)
- VERDICT OvA long_m (Oracle -O3 Serial vs CE -O3 reference): n/a (not enough data); geomean of the 2 gating time medians n/a (long_p1_s too few pairs, long_p6_s too few pairs)
- VERDICT CvA cold (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (cold_first_query_ms too few pairs)
- VERDICT CvA oltp_s (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT CvA oltp_m (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT CvA oltp_l (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (oltp_create_s too few pairs, oltp_lookup_key_s too few pairs, oltp_select_id_s too few pairs, oltp_update_s too few pairs)
- VERDICT CvA sqlg_s (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT CvA sqlg_m (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 4 gating time medians n/a (sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT CvA sqlg_l (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 6 gating time medians n/a (sqlg_groupby_p1_s too few pairs, sqlg_groupby_p2_s too few pairs, sqlg_twohop_p1_s too few pairs, sqlg_twohop_p2_s too few pairs, sqlg_varlen_p1_s too few pairs, sqlg_varlen_p2_s too few pairs)
- VERDICT CvA ingest_docs (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (ingest_docs_insert_s too few pairs)
- VERDICT CvA ingest_graph (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 1 gating time medians n/a (ingest_graph_phase_s too few pairs)
- VERDICT CvA conc_m (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 3 gating time medians n/a (conc_read_s too few pairs, conc_select_s too few pairs, conc_update_s too few pairs)
- VERDICT CvA conc_l (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 3 gating time medians n/a (conc_read_s too few pairs, conc_select_s too few pairs, conc_update_s too few pairs)
- VERDICT CvA long_m (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 2 gating time medians n/a (long_p1_s too few pairs, long_p6_s too few pairs)

## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)

| arm | raw bytes | raw MiB | deflated bytes (wheel) | deflated MiB | raw/A | raw/C | deflated/A | deflated/C | image generation s | gen/A | gen/C | GraalVM version string in the image | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |
| C | 102697376 | 97.9 | 38663042 | 36.9 | 0.618 | 1.000 | 0.598 | 1.000 | - | - | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) (MISMATCH: info.txt says 'GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references)wK') | 2c5acde00d33 |
| O | 185665952 | 177.1 | 75646632 | 72.1 | 1.118 | 1.808 | 1.171 | 1.957 | 256 | 1.255 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | 993248dc2423 |
| Q | 175180192 | 167.1 | 71926065 | 68.6 | 1.054 | 1.706 | 1.113 | 1.860 | 229 | 1.123 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | be50e2dd2c8c |
| Z | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |

**Result: WEAK, not reportable (147 items).**

WEAK: cold cold_first_query_ms A/A: 1 clean pairs (need 10); cold cold_rss_mib A/A: 1 clean pairs (need 10); oltp_s oltp_lookup_key_s A/A: 1 clean pairs (need 10); oltp_s oltp_select_id_s A/A: 1 clean pairs (need 10); oltp_s oltp_update_s A/A: 1 clean pairs (need 10); oltp_s oltp_create_s A/A: 1 clean pairs (need 10); ... (147 items in weak.txt)
