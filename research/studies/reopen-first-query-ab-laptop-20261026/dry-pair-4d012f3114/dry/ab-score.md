# ab.py score: reopening an existing database and the first queries, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [15539] MiB, JVM [3072] MiB (0 = the native diag did not report one). Each round's value is the median of 3 fresh processes. ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). Files are hot in the OS page cache (no privilege to drop it).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| d1 | first_query_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | open_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | peak_rss_mib | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | close_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | import_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | lookup_by_key_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | open_only_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | process_age_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | q_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | ready_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | rss_close_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | rss_end_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | rss_first_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | rss_open_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d1 | total_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | first_query_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | open_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | close_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | first_g_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | g_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | import_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | lookup_by_key_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | open_only_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | process_age_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | q_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | ready_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | rss_close_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | rss_end_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | rss_open_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d2 | total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | first_query_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | open_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | peak_rss_mib | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | close_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | import_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | open_only_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | process_age_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | q_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | ready_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | rss_close_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | rss_end_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | rss_first_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | rss_open_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d3 | total_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | first_query_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | open_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | peak_rss_mib | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | close_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | handle_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | import_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | lookup_first_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | lookup_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | open_only_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | process_age_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | q_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | ready_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | rss_close_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | rss_end_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | rss_first_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | rss_open_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | total_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4 | vec_sql_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | first_query_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | open_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | peak_rss_mib | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | warm_up_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | close_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | handle_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | import_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | lookup_first_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | lookup_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | open_only_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | process_age_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | q_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | ready_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | rss_close_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | rss_end_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | rss_first_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | rss_open_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | rss_warm_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | total_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d4w | vec_sql_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |

## What a user pays: median over rounds >= 1 of the per-round medians (absolute; seconds and MiB; descriptive, no interval)

| unit | figure | native (A, Z) | JVM (B) |
|---|---|---|---|
| d1 | open_s | 0.09 | 0.71 |
| d1 | import_s | 0.0785 | 0.0851 |
| d1 | open_only_s | 0.0109 | 0.625 |
| d1 | first_query_s | 0.0106 | 0.34 |
| d1 | q_med_s | 3.21e-05 | 0.000274 |
| d1 | ready_s | 0.101 | 1.05 |
| d1 | close_s | 0.000959 | 0.0723 |
| d1 | total_s | 0.114 | 1.24 |
| d1 | rss_open_mib | 66.2 | 121 |
| d1 | rss_first_mib | 82.6 | 160 |
| d1 | rss_end_mib | 84.7 | 143 |
| d1 | peak_rss_mib | 88.9 | 164 |
| d1 | lookup_by_key_med_s | 2.47e-05 | 9.08e-05 |
| d2 | open_s | 0.0902 | 0.714 |
| d2 | import_s | 0.0793 | 0.0837 |
| d2 | open_only_s | 0.0106 | 0.632 |
| d2 | first_query_s | 0.0106 | 0.327 |
| d2 | q_med_s | 3.39e-05 | 0.000285 |
| d2 | ready_s | 0.101 | 1.04 |
| d2 | close_s | 0.000949 | 0.0395 |
| d2 | total_s | 0.127 | 1.4 |
| d2 | rss_open_mib | 66.5 | 122 |
| d2 | rss_first_mib | 82.9 | 161 |
| d2 | rss_end_mib | 93.8 | 156 |
| d2 | peak_rss_mib | 95.1 | 161 |
| d2 | first_g_s | 0.00461 | 0.0406 |
| d2 | g_med_s | 9.58e-05 | 0.00118 |
| d2 | lookup_by_key_med_s | 2.63e-05 | 6.86e-05 |
| d3 | open_s | 0.0901 | 0.703 |
| d3 | import_s | 0.0792 | 0.0829 |
| d3 | open_only_s | 0.011 | 0.617 |
| d3 | first_query_s | 0.0144 | 0.384 |
| d3 | q_med_s | 0.000221 | 0.00216 |
| d3 | ready_s | 0.105 | 1.09 |
| d3 | close_s | 0.00097 | 0.0369 |
| d3 | total_s | 0.136 | 1.5 |
| d3 | rss_open_mib | 66.3 | 122 |
| d3 | rss_first_mib | 86.2 | 148 |
| d3 | rss_end_mib | 99.4 | 152 |
| d3 | peak_rss_mib | 104 | 164 |
| d4 | open_s | 0.0922 | 0.791 |
| d4 | import_s | 0.0813 | 0.0855 |
| d4 | open_only_s | 0.0107 | 0.705 |
| d4 | handle_s | 0.0102 | 0.0624 |
| d4 | first_query_s | 0.0198 | 0.282 |
| d4 | q_med_s | 0.00252 | 0.00218 |
| d4 | ready_s | 0.122 | 1.13 |
| d4 | close_s | 0.000972 | 0.0402 |
| d4 | total_s | 0.596 | 2.11 |
| d4 | rss_open_mib | 71.3 | 132 |
| d4 | rss_first_mib | 109 | 177 |
| d4 | rss_end_mib | 145 | 208 |
| d4 | peak_rss_mib | 146 | 216 |
| d4 | vec_sql_med_s | 0.00208 | 0.00219 |
| d4 | lookup_first_s | 0.00112 | 0.0512 |
| d4 | lookup_med_s | 2.45e-05 | 0.000206 |
| d4w | open_s | 0.0937 | 0.782 |
| d4w | import_s | 0.0827 | 0.0868 |
| d4w | open_only_s | 0.0113 | 0.695 |
| d4w | handle_s | 0.0104 | 0.0573 |
| d4w | warm_up_s | 0.0176 | 0.0464 |
| d4w | first_query_s | 0.00728 | 0.215 |
| d4w | q_med_s | 0.00257 | 0.00222 |
| d4w | ready_s | 0.129 | 1.11 |
| d4w | close_s | 0.000917 | 0.0365 |
| d4w | total_s | 0.619 | 2.11 |
| d4w | rss_open_mib | 71.3 | 133 |
| d4w | rss_first_mib | 110 | 185 |
| d4w | rss_end_mib | 145 | 212 |
| d4w | peak_rss_mib | 146 | 223 |
| d4w | vec_sql_med_s | 0.00212 | 0.00236 |
| d4w | lookup_first_s | 0.00115 | 0.0412 |
| d4w | lookup_med_s | 2.44e-05 | 0.000179 |

## Warm-up reading (descriptive medians; the README rule: worth it if d4 first > 3 x median AND d4w first <= 1.5 x median AND warm_up + first within 20% of d4 first)

- native: d4 first / median = 7.9; d4w warm_up_s = 0.0176 s, first query after it / median = 2.8; warm_up + first = 0.0249 s against d4 first = 0.0198 s -> warm-up worth it: no
- JVM: d4 first / median = 129.1; d4w warm_up_s = 0.0464 s, first query after it / median = 97.1; warm_up + first = 0.262 s against d4 first = 0.282 s -> warm-up worth it: no

## Rows of the `which-package` / agent-memory docs tables (generated; native / JVM, 95% CI, verdict)

- **Open an existing database (import to open_database)**
  - d1 open_s: no figure
  - d2 open_s: no figure
  - d3 open_s: no figure
  - d4 open_s: no figure
  - d4w open_s: no figure
- **First query**
  - d1 first_query_s: no figure
  - d2 first_query_s: no figure
  - d3 first_query_s: no figure
  - d4 first_query_s: no figure
  - d4w first_query_s: no figure
- **Warm-up call (d4w)**
  - d4w warm_up_s: no figure
- **Time to the first answer**
  - d1 ready_s: no figure
  - d2 ready_s: no figure
  - d3 ready_s: no figure
  - d4 ready_s: no figure
  - d4w ready_s: no figure
- **Median of 100 further queries**
  - d1 q_med_s: no figure
  - d2 q_med_s: no figure
  - d3 q_med_s: no figure
  - d4 q_med_s: no figure
  - d4w q_med_s: no figure
- **Memory: peak RSS of the whole process**
  - d1 peak_rss_mib: no figure
  - d2 peak_rss_mib: no figure
  - d3 peak_rss_mib: no figure
  - d4 peak_rss_mib: no figure
  - d4w peak_rss_mib: no figure

Weak list:
- d1 first_query_s: 1 clean pairs (need 10)
- d1 first_query_s A/A: 1 clean pairs (need 10)
- d1 open_s: 1 clean pairs (need 10)
- d1 open_s A/A: 1 clean pairs (need 10)
- d1 peak_rss_mib: 1 clean pairs (need 10)
- d1 peak_rss_mib A/A: 1 clean pairs (need 10)
- d2 first_query_s: 0 clean pairs (need 10)
- d2 first_query_s A/A: 0 clean pairs (need 10)
- d2 open_s: 0 clean pairs (need 10)
- d2 open_s A/A: 0 clean pairs (need 10)
- d2 peak_rss_mib: 0 clean pairs (need 10)
- d2 peak_rss_mib A/A: 0 clean pairs (need 10)
- d3 first_query_s: 1 clean pairs (need 10)
- d3 first_query_s A/A: 1 clean pairs (need 10)
- d3 open_s: 1 clean pairs (need 10)
- d3 open_s A/A: 1 clean pairs (need 10)
- d3 peak_rss_mib: 1 clean pairs (need 10)
- d3 peak_rss_mib A/A: 1 clean pairs (need 10)
- d4 first_query_s: 1 clean pairs (need 10)
- d4 first_query_s A/A: 1 clean pairs (need 10)
- d4 open_s: 1 clean pairs (need 10)
- d4 open_s A/A: 1 clean pairs (need 10)
- d4 peak_rss_mib: 1 clean pairs (need 10)
- d4 peak_rss_mib A/A: 1 clean pairs (need 10)
- d4w first_query_s: 1 clean pairs (need 10)
- d4w first_query_s A/A: 1 clean pairs (need 10)
- d4w open_s: 1 clean pairs (need 10)
- d4w open_s A/A: 1 clean pairs (need 10)
- d4w peak_rss_mib: 1 clean pairs (need 10)
- d4w peak_rss_mib A/A: 1 clean pairs (need 10)
- d4w warm_up_s: 1 clean pairs (need 10)
- d4w warm_up_s A/A: 1 clean pairs (need 10)

WEAK: d1 first_query_s: 1 clean pairs (need 10); d1 first_query_s A/A: 1 clean pairs (need 10); d1 open_s: 1 clean pairs (need 10); d1 open_s A/A: 1 clean pairs (need 10); d1 peak_rss_mib: 1 clean pairs (need 10); d1 peak_rss_mib A/A: 1 clean pairs (need 10); ... (32 items in weak.txt)
