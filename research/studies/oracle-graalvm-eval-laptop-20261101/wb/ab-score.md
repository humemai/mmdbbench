# ab.py score: line wb of the Oracle GraalVM 25.0.4 (GFTC) evaluation, one native wheel, only libarcadedb.so differs per arm (internal evaluation, not what the arcadedb wheels ship)

Arms scored: A C O Z; maximum heap seen: [15539] MiB. ab.py --noise, ABBA, round 0 dropped. Ratio = second / first arm of the pair, < 1 = the second arm is faster (time) / smaller (RSS) / cheaper (cost); for qps > 1 the second is faster. gate = the figure feeds the stop rule. A = CE -O3 (reference), C = CE -O2 (shipped), O = Oracle -O3, Q = Oracle -O3 + Vector API (panama), Z = A again (A/A).

## A/A control: Z against A

| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |
|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 18 | 1.03 | [0.952, 1.06] | no difference |
| cold | cold_rss_mib | yes | 18 | 1.01 | [1.01, 1.01] | no difference |
| cold | cold_create_ms |  | 18 | 1.02 | [0.978, 1.06] | no difference |
| cold | cold_import_ms |  | 18 | 1.02 | [0.93, 1.15] | no difference |
| cold | cold_process_ms |  | 18 | 1 | [0.933, 1.05] | no difference |
| cold | cold_query_ms |  | 18 | 0.998 | [0.932, 1.04] | no difference |
| cold | cold_rss_first_mib |  | 18 | 1.01 | [1.01, 1.01] | no difference |
| cold | peak_rss_mib |  | 18 | 1.01 | [1.01, 1.01] | no difference |
| oltp_s | oltp_create_s | yes | 20 | 0.998 | [0.996, 1] | no difference |
| oltp_s | oltp_lookup_key_s | yes | 20 | 1 | [0.998, 1.01] | no difference |
| oltp_s | oltp_select_id_s | yes | 20 | 1 | [0.998, 1.01] | no difference |
| oltp_s | oltp_update_s | yes | 20 | 1 | [0.997, 1] | no difference |
| oltp_s | peak_rss_mib | yes | 20 | 1.01 | [1, 1.01] | no difference |
| oltp_s | load_docs_s |  | 20 | 0.995 | [0.986, 1.01] | no difference |
| oltp_s | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| oltp_m | oltp_create_s | yes | 19 | 1 | [0.998, 1] | no difference |
| oltp_m | oltp_lookup_key_s | yes | 19 | 1 | [0.997, 1] | no difference |
| oltp_m | oltp_select_id_s | yes | 19 | 1 | [0.995, 1] | no difference |
| oltp_m | oltp_update_s | yes | 19 | 1 | [0.998, 1] | no difference |
| oltp_m | peak_rss_mib | yes | 19 | 1 | [1, 1.01] | no difference |
| oltp_m | load_docs_s |  | 19 | 0.999 | [0.995, 1.01] | no difference |
| oltp_m | rss_base_mib |  | 19 | 1.01 | [1.01, 1.01] | no difference |
| oltp_l | oltp_create_s | yes | 20 | 0.998 | [0.996, 1] | no difference |
| oltp_l | oltp_lookup_key_s | yes | 20 | 0.999 | [0.995, 1] | no difference |
| oltp_l | oltp_select_id_s | yes | 20 | 1 | [0.995, 1] | no difference |
| oltp_l | oltp_update_s | yes | 20 | 1 | [1, 1] | no difference |
| oltp_l | peak_rss_mib | yes | 20 | 0.999 | [0.994, 1] | no difference |
| oltp_l | load_docs_s |  | 20 | 1 | [0.997, 1] | no difference |
| oltp_l | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| sqlg_s | peak_rss_mib | yes | 19 | 1 | [1, 1.01] | no difference |
| sqlg_s | sqlg_twohop_p1_s | yes | 19 | 0.997 | [0.994, 1] | no difference |
| sqlg_s | sqlg_twohop_p2_s | yes | 19 | 0.998 | [0.995, 1] | no difference |
| sqlg_s | sqlg_varlen_p1_s | yes | 19 | 0.999 | [0.993, 1.01] | no difference |
| sqlg_s | sqlg_varlen_p2_s | yes | 19 | 1 | [0.995, 1] | no difference |
| sqlg_s | load_docs_s |  | 19 | 0.972 | [0.886, 1.18] | no difference |
| sqlg_s | load_graph_s |  | 19 | 0.973 | [0.928, 1.13] | no difference |
| sqlg_s | rss_base_mib |  | 19 | 1.01 | [1.01, 1.01] | no difference |
| sqlg_s | sqlg_groupby_p1_s |  | 19 | 1 | [0.996, 1.01] | no difference |
| sqlg_s | sqlg_groupby_p2_s |  | 19 | 0.999 | [0.992, 1.01] | no difference |
| sqlg_m | peak_rss_mib | yes | 20 | 1 | [1, 1.01] | no difference |
| sqlg_m | sqlg_twohop_p1_s | yes | 20 | 1.01 | [0.995, 1.01] | no difference |
| sqlg_m | sqlg_twohop_p2_s | yes | 20 | 1 | [0.996, 1.01] | no difference |
| sqlg_m | sqlg_varlen_p1_s | yes | 20 | 0.999 | [0.99, 1.01] | no difference |
| sqlg_m | sqlg_varlen_p2_s | yes | 20 | 0.998 | [0.994, 1.01] | no difference |
| sqlg_m | load_docs_s |  | 20 | 1.01 | [0.995, 1.16] | no difference |
| sqlg_m | load_graph_s |  | 20 | 0.999 | [0.994, 1.01] | no difference |
| sqlg_m | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| sqlg_m | sqlg_groupby_p1_s |  | 20 | 1.01 | [0.999, 1.02] | no difference |
| sqlg_m | sqlg_groupby_p2_s |  | 20 | 1 | [0.996, 1.01] | no difference |
| sqlg_l | peak_rss_mib | yes | 20 | 1 | [1, 1] | no difference |
| sqlg_l | sqlg_groupby_p1_s | yes | 20 | 0.998 | [0.988, 1.01] | no difference |
| sqlg_l | sqlg_groupby_p2_s | yes | 20 | 1 | [0.995, 1] | no difference |
| sqlg_l | sqlg_twohop_p1_s | yes | 20 | 1 | [0.995, 1.01] | no difference |
| sqlg_l | sqlg_twohop_p2_s | yes | 20 | 1 | [0.998, 1] | no difference |
| sqlg_l | sqlg_varlen_p1_s | yes | 20 | 0.998 | [0.994, 1] | no difference |
| sqlg_l | sqlg_varlen_p2_s | yes | 20 | 1 | [0.992, 1.01] | no difference |
| sqlg_l | load_docs_s |  | 20 | 0.998 | [0.988, 1] | no difference |
| sqlg_l | load_graph_s |  | 20 | 0.999 | [0.991, 1.01] | no difference |
| sqlg_l | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| ingest_docs | ingest_docs_insert_s | yes | 20 | 1 | [1, 1] | no difference |
| ingest_docs | peak_rss_mib | yes | 20 | 1 | [0.998, 1] | no difference |
| ingest_docs | ingest_docs_load_s |  | 20 | 1 | [1, 1] | no difference |
| ingest_docs | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| ingest_graph | ingest_graph_phase_s | yes | 20 | 0.998 | [0.994, 1] | no difference |
| ingest_graph | peak_rss_mib | yes | 20 | 1 | [1, 1] | no difference |
| ingest_graph | ingest_graph_edges_s |  | 20 | 0.998 | [0.995, 1] | no difference |
| ingest_graph | ingest_graph_vertices_s |  | 20 | 0.994 | [0.99, 1] | no difference |
| ingest_graph | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| conc_m | conc_read_s | yes | 20 | 1 | [0.993, 1.01] | no difference |
| conc_m | conc_select_s | yes | 20 | 1 | [0.996, 1.01] | no difference |
| conc_m | conc_update_s | yes | 20 | 1.02 | [0.986, 1.04] | no difference |
| conc_m | peak_rss_mib | yes | 20 | 1.01 | [1, 1.01] | no difference |
| conc_m | load_docs_s |  | 20 | 1 | [0.997, 1] | no difference |
| conc_m | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| conc_l | conc_read_s | yes | 20 | 1 | [0.996, 1.01] | no difference |
| conc_l | conc_select_s | yes | 20 | 0.988 | [0.979, 0.997] | no difference |
| conc_l | conc_update_s | yes | 20 | 0.991 | [0.979, 1.01] | no difference |
| conc_l | peak_rss_mib | yes | 20 | 1.02 | [1, 1.04] | larger |
| conc_l | load_docs_s |  | 20 | 1 | [0.999, 1] | no difference |
| conc_l | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |
| long_m | long_p1_s | yes | 20 | 1 | [0.999, 1] | no difference |
| long_m | long_p6_s | yes | 20 | 1 | [0.998, 1] | no difference |
| long_m | peak_rss_mib | yes | 20 | 1 | [1, 1] | no difference |
| long_m | load_docs_s |  | 20 | 1 | [0.999, 1] | no difference |
| long_m | long_p2_s |  | 20 | 1 | [0.998, 1] | no difference |
| long_m | long_p3_s |  | 20 | 1 | [0.999, 1] | no difference |
| long_m | long_p4_s |  | 20 | 1 | [0.996, 1] | no difference |
| long_m | long_p5_s |  | 20 | 1 | [1, 1] | no difference |
| long_m | long_p6_over_p1 |  | 20 | 1 | [0.996, 1] | no difference |
| long_m | long_total_s |  | 20 | 1 | [1, 1] | no difference |
| long_m | rss_base_mib |  | 20 | 1.01 | [1.01, 1.01] | no difference |

## OvA: Oracle -O3 Serial vs CE -O3 reference (ratio = O / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 19 | 1.01 | [0.955, 1.09] | no difference | 1.03 [0.952, 1.06] clean |
| cold | cold_rss_mib | yes | 19 | 1.19 | [1.19, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| cold | cold_create_ms |  | 19 | 1.03 | [1.02, 1.06] | slower | 1.02 [0.978, 1.06] clean |
| cold | cold_import_ms |  | 19 | 0.993 | [0.938, 1.06] | no difference | 1.02 [0.93, 1.15] clean |
| cold | cold_process_ms |  | 19 | 1 | [0.952, 1.05] | no difference | 1 [0.933, 1.05] clean |
| cold | cold_query_ms |  | 19 | 1.06 | [1.03, 1.08] | slower | 0.998 [0.932, 1.04] clean |
| cold | cold_rss_first_mib |  | 19 | 1.19 | [1.19, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| cold | peak_rss_mib |  | 19 | 1.19 | [1.19, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| oltp_s | oltp_create_s | yes | 20 | 0.96 | [0.958, 0.963] | faster | 0.998 [0.996, 1] clean |
| oltp_s | oltp_lookup_key_s | yes | 20 | 0.983 | [0.978, 0.988] | no difference | 1 [0.998, 1.01] clean |
| oltp_s | oltp_select_id_s | yes | 20 | 0.964 | [0.959, 0.968] | faster | 1 [0.998, 1.01] clean |
| oltp_s | oltp_update_s | yes | 20 | 0.895 | [0.893, 0.897] | faster | 1 [0.997, 1] clean |
| oltp_s | peak_rss_mib | yes | 20 | 1.04 | [1.04, 1.04] | larger | 1.01 [1, 1.01] clean |
| oltp_s | load_docs_s |  | 20 | 0.971 | [0.947, 0.997] | faster | 0.995 [0.986, 1.01] clean |
| oltp_s | rss_base_mib |  | 20 | 1.18 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| oltp_m | oltp_create_s | yes | 19 | 0.955 | [0.953, 0.956] | faster | 1 [0.998, 1] clean |
| oltp_m | oltp_lookup_key_s | yes | 19 | 0.979 | [0.973, 0.983] | no difference | 1 [0.997, 1] clean |
| oltp_m | oltp_select_id_s | yes | 19 | 0.975 | [0.967, 0.976] | faster | 1 [0.995, 1] clean |
| oltp_m | oltp_update_s | yes | 19 | 0.929 | [0.927, 0.931] | faster | 1 [0.998, 1] clean |
| oltp_m | peak_rss_mib | yes | 19 | 1.1 | [1.08, 1.11] | larger | 1 [1, 1.01] clean |
| oltp_m | load_docs_s |  | 19 | 0.957 | [0.954, 0.962] | faster | 0.999 [0.995, 1.01] clean |
| oltp_m | rss_base_mib |  | 19 | 1.19 | [1.19, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| oltp_l | oltp_create_s | yes | 20 | 0.936 | [0.933, 0.941] | faster | 0.998 [0.996, 1] clean |
| oltp_l | oltp_lookup_key_s | yes | 20 | 0.968 | [0.959, 0.975] | faster | 0.999 [0.995, 1] clean |
| oltp_l | oltp_select_id_s | yes | 20 | 0.944 | [0.936, 0.949] | faster | 1 [0.995, 1] clean |
| oltp_l | oltp_update_s | yes | 20 | 0.977 | [0.966, 0.985] | faster | 1 [1, 1] clean |
| oltp_l | peak_rss_mib | yes | 20 | 0.905 | [0.889, 0.962] | smaller | 0.999 [0.994, 1] clean |
| oltp_l | load_docs_s |  | 20 | 0.976 | [0.973, 0.98] | no difference | 1 [0.997, 1] clean |
| oltp_l | rss_base_mib |  | 20 | 1.18 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| sqlg_s | peak_rss_mib | yes | 19 | 1.01 | [0.993, 1.1] | no difference | 1 [1, 1.01] clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 19 | 1 | [0.999, 1.01] | no difference | 0.997 [0.994, 1] clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 19 | 0.911 | [0.906, 0.916] | faster | 0.998 [0.995, 1] clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 19 | 0.963 | [0.957, 0.972] | faster | 0.999 [0.993, 1.01] clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 19 | 0.986 | [0.956, 1.01] | no difference | 1 [0.995, 1] clean |
| sqlg_s | load_docs_s |  | 19 | 0.987 | [0.887, 1.01] | no difference | 0.972 [0.886, 1.18] clean |
| sqlg_s | load_graph_s |  | 19 | 0.87 | [0.821, 1.11] | no difference | 0.973 [0.928, 1.13] clean |
| sqlg_s | rss_base_mib |  | 19 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| sqlg_s | sqlg_groupby_p1_s |  | 19 | 0.991 | [0.989, 0.999] | no difference | 1 [0.996, 1.01] clean |
| sqlg_s | sqlg_groupby_p2_s |  | 19 | 0.961 | [0.958, 0.97] | faster | 0.999 [0.992, 1.01] clean |
| sqlg_m | peak_rss_mib | yes | 20 | 1.09 | [1.08, 1.11] | larger | 1 [1, 1.01] clean |
| sqlg_m | sqlg_twohop_p1_s | yes | 20 | 0.926 | [0.923, 0.929] | faster | 1.01 [0.995, 1.01] clean |
| sqlg_m | sqlg_twohop_p2_s | yes | 20 | 0.926 | [0.923, 0.933] | faster | 1 [0.996, 1.01] clean |
| sqlg_m | sqlg_varlen_p1_s | yes | 20 | 0.917 | [0.909, 0.925] | faster | 0.999 [0.99, 1.01] clean |
| sqlg_m | sqlg_varlen_p2_s | yes | 20 | 0.918 | [0.906, 1.01] | no difference | 0.998 [0.994, 1.01] clean |
| sqlg_m | load_docs_s |  | 20 | 1 | [0.986, 1.18] | no difference | 1.01 [0.995, 1.16] clean |
| sqlg_m | load_graph_s |  | 20 | 0.923 | [0.918, 0.93] | faster | 0.999 [0.994, 1.01] clean |
| sqlg_m | rss_base_mib |  | 20 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| sqlg_m | sqlg_groupby_p1_s |  | 20 | 0.626 | [0.623, 0.63] | faster | 1.01 [0.999, 1.02] clean |
| sqlg_m | sqlg_groupby_p2_s |  | 20 | 1.24 | [0.972, 1.29] | no difference | 1 [0.996, 1.01] clean |
| sqlg_l | peak_rss_mib | yes | 20 | 0.914 | [0.894, 0.921] | smaller | 1 [1, 1] clean |
| sqlg_l | sqlg_groupby_p1_s | yes | 20 | 0.935 | [0.925, 0.942] | faster | 0.998 [0.988, 1.01] clean |
| sqlg_l | sqlg_groupby_p2_s | yes | 20 | 0.981 | [0.975, 0.984] | no difference | 1 [0.995, 1] clean |
| sqlg_l | sqlg_twohop_p1_s | yes | 20 | 0.916 | [0.909, 0.922] | faster | 1 [0.995, 1.01] clean |
| sqlg_l | sqlg_twohop_p2_s | yes | 20 | 0.919 | [0.918, 0.921] | faster | 1 [0.998, 1] clean |
| sqlg_l | sqlg_varlen_p1_s | yes | 20 | 0.935 | [0.933, 0.938] | faster | 0.998 [0.994, 1] clean |
| sqlg_l | sqlg_varlen_p2_s | yes | 20 | 0.961 | [0.955, 0.97] | faster | 1 [0.992, 1.01] clean |
| sqlg_l | load_docs_s |  | 20 | 0.984 | [0.979, 0.992] | no difference | 0.998 [0.988, 1] clean |
| sqlg_l | load_graph_s |  | 20 | 0.883 | [0.874, 0.903] | faster | 0.999 [0.991, 1.01] clean |
| sqlg_l | rss_base_mib |  | 20 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| ingest_docs | ingest_docs_insert_s | yes | 20 | 0.981 | [0.979, 0.983] | no difference | 1 [1, 1] clean |
| ingest_docs | peak_rss_mib | yes | 20 | 1.02 | [1.01, 1.04] | larger | 1 [0.998, 1] clean |
| ingest_docs | ingest_docs_load_s |  | 20 | 0.987 | [0.985, 0.988] | no difference | 1 [1, 1] clean |
| ingest_docs | rss_base_mib |  | 20 | 1.19 | [1.19, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| ingest_graph | ingest_graph_phase_s | yes | 20 | 0.868 | [0.863, 0.872] | faster | 0.998 [0.994, 1] clean |
| ingest_graph | peak_rss_mib | yes | 20 | 0.944 | [0.923, 0.949] | smaller | 1 [1, 1] clean |
| ingest_graph | ingest_graph_edges_s |  | 20 | 0.825 | [0.817, 0.829] | faster | 0.998 [0.995, 1] clean |
| ingest_graph | ingest_graph_vertices_s |  | 20 | 0.95 | [0.945, 0.951] | faster | 0.994 [0.99, 1] clean |
| ingest_graph | rss_base_mib |  | 20 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| conc_m | conc_read_s | yes | 20 | 1 | [0.998, 1.01] | no difference | 1 [0.993, 1.01] clean |
| conc_m | conc_select_s | yes | 20 | 0.982 | [0.981, 0.988] | no difference | 1 [0.996, 1.01] clean |
| conc_m | conc_update_s | yes | 20 | 0.945 | [0.937, 0.96] | faster | 1.02 [0.986, 1.04] clean |
| conc_m | peak_rss_mib | yes | 20 | 1.08 | [1.08, 1.08] | larger | 1.01 [1, 1.01] clean |
| conc_m | load_docs_s |  | 20 | 0.955 | [0.953, 0.961] | faster | 1 [0.997, 1] clean |
| conc_m | rss_base_mib |  | 20 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| conc_l | conc_read_s | yes | 20 | 0.97 | [0.963, 0.976] | faster | 1 [0.996, 1.01] clean |
| conc_l | conc_select_s | yes | 20 | 1.02 | [1.01, 1.03] | no difference | 0.988 [0.979, 0.997] clean |
| conc_l | conc_update_s | yes | 20 | 1.02 | [0.985, 1.04] | no difference | 0.991 [0.979, 1.01] clean |
| conc_l | peak_rss_mib | yes | 20 | 0.984 | [0.96, 0.991] | smaller | 1.02 [1, 1.04] NOT clean |
| conc_l | load_docs_s |  | 20 | 0.972 | [0.968, 0.975] | faster | 1 [0.999, 1] clean |
| conc_l | rss_base_mib |  | 20 | 1.18 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |
| long_m | long_p1_s | yes | 20 | 0.952 | [0.949, 0.956] | faster | 1 [0.999, 1] clean |
| long_m | long_p6_s | yes | 20 | 0.949 | [0.944, 0.953] | faster | 1 [0.998, 1] clean |
| long_m | peak_rss_mib | yes | 20 | 1.15 | [1.14, 1.15] | larger | 1 [1, 1] clean |
| long_m | load_docs_s |  | 20 | 0.957 | [0.954, 0.962] | faster | 1 [0.999, 1] clean |
| long_m | long_p2_s |  | 20 | 0.947 | [0.941, 0.95] | faster | 1 [0.998, 1] clean |
| long_m | long_p3_s |  | 20 | 0.944 | [0.941, 0.949] | faster | 1 [0.999, 1] clean |
| long_m | long_p4_s |  | 20 | 0.944 | [0.942, 0.947] | faster | 1 [0.996, 1] clean |
| long_m | long_p5_s |  | 20 | 0.949 | [0.946, 0.952] | faster | 1 [1, 1] clean |
| long_m | long_p6_over_p1 |  | 20 | 0.996 | [0.992, 1] | no difference | 1 [0.996, 1] clean |
| long_m | long_total_s |  | 20 | 0.948 | [0.944, 0.95] | faster | 1 [1, 1] clean |
| long_m | rss_base_mib |  | 20 | 1.19 | [1.18, 1.19] | larger | 1.01 [1.01, 1.01] clean |

## CvA: CE -O2 (shipped) vs CE -O3 reference (ratio = C / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| cold | cold_first_query_ms | yes | 19 | 1.05 | [1.01, 1.08] | slower | 1.03 [0.952, 1.06] clean |
| cold | cold_rss_mib | yes | 19 | 0.905 | [0.905, 0.906] | smaller | 1.01 [1.01, 1.01] clean |
| cold | cold_create_ms |  | 19 | 1 | [0.975, 1.04] | no difference | 1.02 [0.978, 1.06] clean |
| cold | cold_import_ms |  | 19 | 1.05 | [1, 1.09] | slower | 1.02 [0.93, 1.15] clean |
| cold | cold_process_ms |  | 19 | 1.05 | [1, 1.05] | no difference | 1 [0.933, 1.05] clean |
| cold | cold_query_ms |  | 19 | 1.18 | [1.12, 1.19] | slower | 0.998 [0.932, 1.04] clean |
| cold | cold_rss_first_mib |  | 19 | 0.906 | [0.905, 0.907] | smaller | 1.01 [1.01, 1.01] clean |
| cold | peak_rss_mib |  | 19 | 0.906 | [0.905, 0.907] | smaller | 1.01 [1.01, 1.01] clean |
| oltp_s | oltp_create_s | yes | 20 | 1.01 | [1.01, 1.01] | no difference | 0.998 [0.996, 1] clean |
| oltp_s | oltp_lookup_key_s | yes | 20 | 1.06 | [1.05, 1.06] | slower | 1 [0.998, 1.01] clean |
| oltp_s | oltp_select_id_s | yes | 20 | 1.12 | [1.12, 1.12] | slower | 1 [0.998, 1.01] clean |
| oltp_s | oltp_update_s | yes | 20 | 1.22 | [1.22, 1.23] | slower | 1 [0.997, 1] clean |
| oltp_s | peak_rss_mib | yes | 20 | 0.923 | [0.921, 0.924] | smaller | 1.01 [1, 1.01] clean |
| oltp_s | load_docs_s |  | 20 | 1.13 | [1.12, 1.14] | slower | 0.995 [0.986, 1.01] clean |
| oltp_s | rss_base_mib |  | 20 | 0.916 | [0.915, 0.916] | smaller | 1.01 [1.01, 1.01] clean |
| oltp_m | oltp_create_s | yes | 19 | 1.02 | [1.02, 1.02] | no difference | 1 [0.998, 1] clean |
| oltp_m | oltp_lookup_key_s | yes | 19 | 1.07 | [1.07, 1.08] | slower | 1 [0.997, 1] clean |
| oltp_m | oltp_select_id_s | yes | 19 | 1.14 | [1.14, 1.14] | slower | 1 [0.995, 1] clean |
| oltp_m | oltp_update_s | yes | 19 | 1.23 | [1.22, 1.23] | slower | 1 [0.998, 1] clean |
| oltp_m | peak_rss_mib | yes | 19 | 0.931 | [0.93, 0.931] | smaller | 1 [1, 1.01] clean |
| oltp_m | load_docs_s |  | 19 | 1.17 | [1.17, 1.18] | slower | 0.999 [0.995, 1.01] clean |
| oltp_m | rss_base_mib |  | 19 | 0.916 | [0.915, 0.917] | smaller | 1.01 [1.01, 1.01] clean |
| oltp_l | oltp_create_s | yes | 20 | 1.02 | [1.02, 1.02] | no difference | 0.998 [0.996, 1] clean |
| oltp_l | oltp_lookup_key_s | yes | 20 | 1.08 | [1.08, 1.09] | slower | 0.999 [0.995, 1] clean |
| oltp_l | oltp_select_id_s | yes | 20 | 1.13 | [1.13, 1.14] | slower | 1 [0.995, 1] clean |
| oltp_l | oltp_update_s | yes | 20 | 1.2 | [1.19, 1.2] | slower | 1 [1, 1] clean |
| oltp_l | peak_rss_mib | yes | 20 | 0.958 | [0.953, 0.964] | smaller | 0.999 [0.994, 1] clean |
| oltp_l | load_docs_s |  | 20 | 1.21 | [1.21, 1.21] | slower | 1 [0.997, 1] clean |
| oltp_l | rss_base_mib |  | 20 | 0.916 | [0.915, 0.916] | smaller | 1.01 [1.01, 1.01] clean |
| sqlg_s | peak_rss_mib | yes | 19 | 0.908 | [0.906, 0.908] | smaller | 1 [1, 1.01] clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 19 | 1.12 | [1.11, 1.12] | slower | 0.997 [0.994, 1] clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 19 | 1.12 | [1.11, 1.12] | slower | 0.998 [0.995, 1] clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 19 | 1.2 | [1.19, 1.21] | slower | 0.999 [0.993, 1.01] clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 19 | 1.38 | [1.38, 1.39] | slower | 1 [0.995, 1] clean |
| sqlg_s | load_docs_s |  | 19 | 1.12 | [0.656, 1.9] | no difference | 0.972 [0.886, 1.18] clean |
| sqlg_s | load_graph_s |  | 19 | 1.08 | [0.701, 1.18] | no difference | 0.973 [0.928, 1.13] clean |
| sqlg_s | rss_base_mib |  | 19 | 0.916 | [0.916, 0.917] | smaller | 1.01 [1.01, 1.01] clean |
| sqlg_s | sqlg_groupby_p1_s |  | 19 | 1.31 | [1.31, 1.33] | slower | 1 [0.996, 1.01] clean |
| sqlg_s | sqlg_groupby_p2_s |  | 19 | 1.37 | [1.36, 1.38] | slower | 0.999 [0.992, 1.01] clean |
| sqlg_m | peak_rss_mib | yes | 20 | 0.847 | [0.846, 0.847] | smaller | 1 [1, 1.01] clean |
| sqlg_m | sqlg_twohop_p1_s | yes | 20 | 1.09 | [1.09, 1.1] | slower | 1.01 [0.995, 1.01] clean |
| sqlg_m | sqlg_twohop_p2_s | yes | 20 | 1.08 | [1.07, 1.08] | slower | 1 [0.996, 1.01] clean |
| sqlg_m | sqlg_varlen_p1_s | yes | 20 | 0.935 | [0.922, 0.943] | faster | 0.999 [0.99, 1.01] clean |
| sqlg_m | sqlg_varlen_p2_s | yes | 20 | 1.04 | [1.03, 1.04] | slower | 0.998 [0.994, 1.01] clean |
| sqlg_m | load_docs_s |  | 20 | 1.19 | [1.17, 1.38] | slower | 1.01 [0.995, 1.16] clean |
| sqlg_m | load_graph_s |  | 20 | 1.16 | [1.15, 1.17] | slower | 0.999 [0.994, 1.01] clean |
| sqlg_m | rss_base_mib |  | 20 | 0.916 | [0.915, 0.916] | smaller | 1.01 [1.01, 1.01] clean |
| sqlg_m | sqlg_groupby_p1_s |  | 20 | 1.22 | [1.19, 1.23] | slower | 1.01 [0.999, 1.02] clean |
| sqlg_m | sqlg_groupby_p2_s |  | 20 | 1.88 | [1.86, 1.89] | slower | 1 [0.996, 1.01] clean |
| sqlg_l | peak_rss_mib | yes | 20 | 0.85 | [0.824, 0.851] | smaller | 1 [1, 1] clean |
| sqlg_l | sqlg_groupby_p1_s | yes | 20 | 1.51 | [1.49, 1.52] | slower | 0.998 [0.988, 1.01] clean |
| sqlg_l | sqlg_groupby_p2_s | yes | 20 | 1.54 | [1.53, 1.54] | slower | 1 [0.995, 1] clean |
| sqlg_l | sqlg_twohop_p1_s | yes | 20 | 1.14 | [1.13, 1.15] | slower | 1 [0.995, 1.01] clean |
| sqlg_l | sqlg_twohop_p2_s | yes | 20 | 1.11 | [1.11, 1.12] | slower | 1 [0.998, 1] clean |
| sqlg_l | sqlg_varlen_p1_s | yes | 20 | 1.2 | [1.19, 1.21] | slower | 0.998 [0.994, 1] clean |
| sqlg_l | sqlg_varlen_p2_s | yes | 20 | 1.19 | [1.18, 1.2] | slower | 1 [0.992, 1.01] clean |
| sqlg_l | load_docs_s |  | 20 | 1.21 | [1.2, 1.22] | slower | 0.998 [0.988, 1] clean |
| sqlg_l | load_graph_s |  | 20 | 1.18 | [1.17, 1.2] | slower | 0.999 [0.991, 1.01] clean |
| sqlg_l | rss_base_mib |  | 20 | 0.916 | [0.915, 0.916] | smaller | 1.01 [1.01, 1.01] clean |
| ingest_docs | ingest_docs_insert_s | yes | 20 | 1.17 | [1.17, 1.17] | slower | 1 [1, 1] clean |
| ingest_docs | peak_rss_mib | yes | 20 | 0.989 | [0.987, 0.992] | no difference | 1 [0.998, 1] clean |
| ingest_docs | ingest_docs_load_s |  | 20 | 1.12 | [1.12, 1.13] | slower | 1 [1, 1] clean |
| ingest_docs | rss_base_mib |  | 20 | 0.917 | [0.916, 0.918] | smaller | 1.01 [1.01, 1.01] clean |
| ingest_graph | ingest_graph_phase_s | yes | 20 | 1.14 | [1.14, 1.15] | slower | 0.998 [0.994, 1] clean |
| ingest_graph | peak_rss_mib | yes | 20 | 1.22 | [1.21, 1.22] | larger | 1 [1, 1] clean |
| ingest_graph | ingest_graph_edges_s |  | 20 | 1.12 | [1.11, 1.13] | slower | 0.998 [0.995, 1] clean |
| ingest_graph | ingest_graph_vertices_s |  | 20 | 1.18 | [1.18, 1.19] | slower | 0.994 [0.99, 1] clean |
| ingest_graph | rss_base_mib |  | 20 | 0.916 | [0.915, 0.917] | smaller | 1.01 [1.01, 1.01] clean |
| conc_m | conc_read_s | yes | 20 | 1.05 | [1.05, 1.06] | slower | 1 [0.993, 1.01] clean |
| conc_m | conc_select_s | yes | 20 | 0.815 | [0.802, 0.824] | faster | 1 [0.996, 1.01] clean |
| conc_m | conc_update_s | yes | 20 | 1.22 | [1.2, 1.24] | slower | 1.02 [0.986, 1.04] clean |
| conc_m | peak_rss_mib | yes | 20 | 0.931 | [0.93, 0.932] | smaller | 1.01 [1, 1.01] clean |
| conc_m | load_docs_s |  | 20 | 1.17 | [1.17, 1.17] | slower | 1 [0.997, 1] clean |
| conc_m | rss_base_mib |  | 20 | 0.916 | [0.914, 0.916] | smaller | 1.01 [1.01, 1.01] clean |
| conc_l | conc_read_s | yes | 20 | 1.07 | [1.06, 1.08] | slower | 1 [0.996, 1.01] clean |
| conc_l | conc_select_s | yes | 20 | 1.01 | [1.01, 1.02] | no difference | 0.988 [0.979, 0.997] clean |
| conc_l | conc_update_s | yes | 20 | 1.17 | [1.15, 1.21] | slower | 0.991 [0.979, 1.01] clean |
| conc_l | peak_rss_mib | yes | 20 | 0.93 | [0.91, 0.939] | smaller | 1.02 [1, 1.04] NOT clean |
| conc_l | load_docs_s |  | 20 | 1.21 | [1.21, 1.21] | slower | 1 [0.999, 1] clean |
| conc_l | rss_base_mib |  | 20 | 0.916 | [0.915, 0.917] | smaller | 1.01 [1.01, 1.01] clean |
| long_m | long_p1_s | yes | 19 | 1.14 | [1.14, 1.15] | slower | 1 [0.999, 1] clean |
| long_m | long_p6_s | yes | 19 | 1.12 | [1.12, 1.12] | slower | 1 [0.998, 1] clean |
| long_m | peak_rss_mib | yes | 19 | 0.931 | [0.93, 0.931] | smaller | 1 [1, 1] clean |
| long_m | load_docs_s |  | 19 | 1.18 | [1.17, 1.18] | slower | 1 [0.999, 1] clean |
| long_m | long_p2_s |  | 19 | 1.14 | [1.14, 1.14] | slower | 1 [0.998, 1] clean |
| long_m | long_p3_s |  | 19 | 1.13 | [1.13, 1.14] | slower | 1 [0.999, 1] clean |
| long_m | long_p4_s |  | 19 | 1.13 | [1.12, 1.13] | slower | 1 [0.996, 1] clean |
| long_m | long_p5_s |  | 19 | 1.12 | [1.12, 1.13] | slower | 1 [1, 1] clean |
| long_m | long_p6_over_p1 |  | 19 | 0.976 | [0.975, 0.98] | no difference | 1 [0.996, 1] clean |
| long_m | long_total_s |  | 19 | 1.13 | [1.13, 1.13] | slower | 1 [1, 1] clean |
| long_m | rss_base_mib |  | 19 | 0.916 | [0.915, 0.917] | smaller | 1.01 [1.01, 1.01] clean |

## Verdicts (generated; per unit and gating pair; no SHIP verdict: Oracle GraalVM output cannot be shipped by us)

- VERDICT OvA cold (Oracle -O3 Serial vs CE -O3 reference): no difference; geomean of the 1 gating time medians 1.006 (cold_first_query_ms no difference)
- VERDICT OvA oltp_s (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 4 gating time medians 0.950 (oltp_create_s faster, oltp_lookup_key_s no difference, oltp_select_id_s faster, oltp_update_s faster)
- VERDICT OvA oltp_m (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 4 gating time medians 0.959 (oltp_create_s faster, oltp_lookup_key_s no difference, oltp_select_id_s faster, oltp_update_s faster)
- VERDICT OvA oltp_l (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 4 gating time medians 0.956 (oltp_create_s faster, oltp_lookup_key_s faster, oltp_select_id_s faster, oltp_update_s faster)
- VERDICT OvA sqlg_s (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 4 gating time medians 0.966 (sqlg_twohop_p1_s no difference, sqlg_twohop_p2_s faster, sqlg_varlen_p1_s faster, sqlg_varlen_p2_s no difference)
- VERDICT OvA sqlg_m (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 4 gating time medians 0.922 (sqlg_twohop_p1_s faster, sqlg_twohop_p2_s faster, sqlg_varlen_p1_s faster, sqlg_varlen_p2_s no difference)
- VERDICT OvA sqlg_l (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 6 gating time medians 0.941 (sqlg_groupby_p1_s faster, sqlg_groupby_p2_s no difference, sqlg_twohop_p1_s faster, sqlg_twohop_p2_s faster, sqlg_varlen_p1_s faster, sqlg_varlen_p2_s faster)
- VERDICT OvA ingest_docs (Oracle -O3 Serial vs CE -O3 reference): no difference; geomean of the 1 gating time medians 0.981 (ingest_docs_insert_s no difference)
- VERDICT OvA ingest_graph (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 1 gating time medians 0.868 (ingest_graph_phase_s faster)
- VERDICT OvA conc_m (Oracle -O3 Serial vs CE -O3 reference): mixed (see the per-figure labels); geomean of the 3 gating time medians 0.977 (conc_read_s no difference, conc_select_s no difference, conc_update_s faster)
- VERDICT OvA conc_l (Oracle -O3 Serial vs CE -O3 reference): mixed (see the per-figure labels); geomean of the 3 gating time medians 1.002 (conc_read_s faster, conc_select_s no difference, conc_update_s no difference)
- VERDICT OvA long_m (Oracle -O3 Serial vs CE -O3 reference): faster; geomean of the 2 gating time medians 0.950 (long_p1_s faster, long_p6_s faster)
- VERDICT CvA cold (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 1 gating time medians 1.046 (cold_first_query_ms slower)
- VERDICT CvA oltp_s (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 4 gating time medians 1.101 (oltp_create_s no difference, oltp_lookup_key_s slower, oltp_select_id_s slower, oltp_update_s slower)
- VERDICT CvA oltp_m (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 4 gating time medians 1.112 (oltp_create_s no difference, oltp_lookup_key_s slower, oltp_select_id_s slower, oltp_update_s slower)
- VERDICT CvA oltp_l (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 4 gating time medians 1.106 (oltp_create_s no difference, oltp_lookup_key_s slower, oltp_select_id_s slower, oltp_update_s slower)
- VERDICT CvA sqlg_s (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 4 gating time medians 1.200 (sqlg_twohop_p1_s slower, sqlg_twohop_p2_s slower, sqlg_varlen_p1_s slower, sqlg_varlen_p2_s slower)
- VERDICT CvA sqlg_m (CE -O2 (shipped) vs CE -O3 reference): mixed (see the per-figure labels); geomean of the 4 gating time medians 1.034 (sqlg_twohop_p1_s slower, sqlg_twohop_p2_s slower, sqlg_varlen_p1_s faster, sqlg_varlen_p2_s slower)
- VERDICT CvA sqlg_l (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 6 gating time medians 1.271 (sqlg_groupby_p1_s slower, sqlg_groupby_p2_s slower, sqlg_twohop_p1_s slower, sqlg_twohop_p2_s slower, sqlg_varlen_p1_s slower, sqlg_varlen_p2_s slower)
- VERDICT CvA ingest_docs (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 1 gating time medians 1.172 (ingest_docs_insert_s slower)
- VERDICT CvA ingest_graph (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 1 gating time medians 1.141 (ingest_graph_phase_s slower)
- VERDICT CvA conc_m (CE -O2 (shipped) vs CE -O3 reference): mixed (see the per-figure labels); geomean of the 3 gating time medians 1.017 (conc_read_s slower, conc_select_s faster, conc_update_s slower)
- VERDICT CvA conc_l (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 3 gating time medians 1.084 (conc_read_s slower, conc_select_s no difference, conc_update_s slower)
- VERDICT CvA long_m (CE -O2 (shipped) vs CE -O3 reference): slower; geomean of the 2 gating time medians 1.131 (long_p1_s slower, long_p6_s slower)

## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)

| arm | raw bytes | raw MiB | deflated bytes (wheel) | deflated MiB | raw/A | raw/C | deflated/A | deflated/C | image generation s | gen/A | gen/C | GraalVM version string in the image | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |
| C | 102697376 | 97.9 | 38663042 | 36.9 | 0.618 | 1.000 | 0.598 | 1.000 | - | - | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) (MISMATCH: info.txt says 'GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references)wK') | 2c5acde00d33 |
| O | 185665952 | 177.1 | 75646632 | 72.1 | 1.118 | 1.808 | 1.171 | 1.957 | 256 | 1.255 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | 993248dc2423 |
| Q | 175180192 | 167.1 | 71926065 | 68.6 | 1.054 | 1.706 | 1.113 | 1.860 | 229 | 1.123 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | be50e2dd2c8c |
| Z | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |

**Result: WEAK, not reportable (5 items).**

WEAK: OvA cold cold_first_query_ms: relative CI width 0.130 > 0.1 ([0.955, 1.09]); OvA sqlg_s peak_rss_mib: relative CI width 0.105 > 0.1 ([0.993, 1.1]); OvA sqlg_m sqlg_varlen_p2_s: relative CI width 0.114 > 0.1 ([0.906, 1.01]); OvA conc_l peak_rss_mib: claims 'smaller' [0.96, 0.991] but the A/A control is not clean; CvA conc_l peak_rss_mib: claims 'smaller' [0.91, 0.939] but the A/A control is not clean
