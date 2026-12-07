# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [5120] MiB, JVM [5120] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| sqlg_s | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_twohop_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_twohop_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_varlen_p1_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_varlen_p2_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | load_docs_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | load_graph_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | rss_base_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_groupby_p1_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| sqlg_s | sqlg_groupby_p2_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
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

## Rows of the `which-package` decision table (generated; native / JVM, 95% CI, verdict)

- **Start-up**
- **Memory, idle**
- **Memory, peak per workload**
  - sqlg_s peak_rss_mib: no figure
  - sqlg_l peak_rss_mib: no figure
- **Throughput on long loads**
- **Speed on your data: OLTP (small / medium / large)**
- **Speed on your data: SQL and graph (small / medium / large)**
  - sqlg_s sqlg_twohop_p1_s: no figure
  - sqlg_l sqlg_twohop_p1_s: no figure
  - sqlg_s sqlg_varlen_p1_s: no figure
  - sqlg_l sqlg_varlen_p1_s: no figure
  - sqlg_s sqlg_groupby_p1_s: no figure
  - sqlg_l sqlg_groupby_p1_s: no figure
  - sqlg_s sqlg_groupby_p2_s: no figure
  - sqlg_l sqlg_groupby_p2_s: no figure
- **Concurrent use (medium / large)**

Weak list:
- sqlg_s peak_rss_mib: 0 clean pairs (need 10)
- sqlg_s peak_rss_mib A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p1_s: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p1_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p2_s: 0 clean pairs (need 10)
- sqlg_s sqlg_twohop_p2_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p1_s: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p1_s A/A: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p2_s: 0 clean pairs (need 10)
- sqlg_s sqlg_varlen_p2_s A/A: 0 clean pairs (need 10)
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

WEAK: sqlg_s peak_rss_mib: 0 clean pairs (need 10); sqlg_s peak_rss_mib A/A: 0 clean pairs (need 10); sqlg_s sqlg_twohop_p1_s: 0 clean pairs (need 10); sqlg_s sqlg_twohop_p1_s A/A: 0 clean pairs (need 10); sqlg_s sqlg_twohop_p2_s: 0 clean pairs (need 10); sqlg_s sqlg_twohop_p2_s A/A: 0 clean pairs (need 10); ... (24 items in weak.txt)
