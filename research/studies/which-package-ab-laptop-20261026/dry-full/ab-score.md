# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [5120] MiB, JVM [5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| oltp_l | oltp_create_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_lookup_key_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_select_id_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | oltp_update_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| oltp_l | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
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
- **Memory, idle**
- **Memory, peak per workload**
  - oltp_l peak_rss_mib: no figure
  - sqlg_l peak_rss_mib: no figure
  - ingest_docs peak_rss_mib: no figure
  - long_m peak_rss_mib: no figure
- **Throughput on long loads**
  - ingest_docs ingest_docs_insert_s: no figure
  - long_m long_p1_s: no figure
  - long_m long_p6_s: no figure
- **Speed on your data: OLTP (small / medium / large)**
  - oltp_l oltp_lookup_key_s: no figure
  - oltp_l oltp_select_id_s: no figure
  - oltp_l oltp_update_s: no figure
  - oltp_l oltp_create_s: no figure
- **Speed on your data: SQL and graph (small / medium / large)**
  - sqlg_l sqlg_twohop_p1_s: no figure
  - sqlg_l sqlg_varlen_p1_s: no figure
  - sqlg_l sqlg_groupby_p1_s: no figure
  - sqlg_l sqlg_groupby_p2_s: no figure
- **Concurrent use (medium / large)**

Weak list:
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
- long_m long_p1_s: 0 clean pairs (need 10)
- long_m long_p1_s A/A: 0 clean pairs (need 10)
- long_m long_p6_s: 0 clean pairs (need 10)
- long_m long_p6_s A/A: 0 clean pairs (need 10)
- long_m peak_rss_mib: 0 clean pairs (need 10)
- long_m peak_rss_mib A/A: 0 clean pairs (need 10)

WEAK: oltp_l oltp_create_s: 0 clean pairs (need 10); oltp_l oltp_create_s A/A: 0 clean pairs (need 10); oltp_l oltp_lookup_key_s: 0 clean pairs (need 10); oltp_l oltp_lookup_key_s A/A: 0 clean pairs (need 10); oltp_l oltp_select_id_s: 0 clean pairs (need 10); oltp_l oltp_select_id_s A/A: 0 clean pairs (need 10); ... (34 items in weak.txt)
