# ab.py score: reopening an existing database and the first queries, native `arcadedb` or `arcadedb-jvm` (merged wheels e60a748617, 26.11.1.dev0)

Maximum heap seen: native [15539] MiB, JVM [3072] MiB (0 = the native diag did not report one). Each round's value is the median of 3 fresh processes. ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). Files are hot in the OS page cache (no privilege to drop it).

| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |
|---|---|---|---|---|---|---|---|---|---|
| d1 | first_query_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | open_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | close_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | import_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | lookup_by_key_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | open_only_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | process_age_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | q_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | ready_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | rss_close_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | rss_end_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | rss_open_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d1 | total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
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
| d3 | first_query_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | open_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | close_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | import_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | open_only_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | process_age_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | q_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | ready_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | rss_close_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | rss_end_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | rss_open_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d3 | total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | first_query_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | open_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | close_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | handle_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | import_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | lookup_first_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | lookup_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | open_only_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | process_age_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | q_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | ready_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | rss_close_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | rss_end_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | rss_open_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4 | vec_sql_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | first_query_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | open_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | peak_rss_mib | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | warm_up_s | yes | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | close_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | handle_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | import_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | lookup_first_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | lookup_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | open_only_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | process_age_ms |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | q_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | ready_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | rss_close_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | rss_end_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | rss_first_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | rss_open_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | rss_warm_mib |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | total_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |
| d4w | vec_sql_med_s |  | 0 | - | - | too few pairs | 0 | - | NOT clean |

## What a user pays: median over rounds >= 1 of the per-round medians (absolute; seconds and MiB; descriptive, no interval)

| unit | figure | native (A, Z) | JVM (B) |
|---|---|---|---|
| d1 | open_s | 0.0904 | 1.08 |
| d1 | import_s | 0.077 | 0.0819 |
| d1 | open_only_s | 0.0101 | 0.975 |
| d1 | first_query_s | 0.0141 | 0.605 |
| d1 | q_med_s | 3.4e-05 | 0.000264 |
| d1 | ready_s | 0.108 | 1.69 |
| d1 | close_s | 0.00125 | 0.0944 |
| d1 | total_s | 0.126 | 2.03 |
| d1 | rss_open_mib | 77.6 | 121 |
| d1 | rss_first_mib | 94.2 | 144 |
| d1 | rss_end_mib | 100 | 147 |
| d1 | peak_rss_mib | 104 | 164 |
| d1 | lookup_by_key_med_s | 5.37e-05 | 8.86e-05 |
| d2 | open_s | 0.105 | 0.86 |
| d2 | import_s | 0.0946 | 0.0808 |
| d2 | open_only_s | 0.00964 | 0.742 |
| d2 | first_query_s | 0.0101 | 0.435 |
| d2 | q_med_s | 3.52e-05 | 0.000308 |
| d2 | ready_s | 0.115 | 1.3 |
| d2 | close_s | 0.00101 | 0.0713 |
| d2 | total_s | 0.144 | 1.92 |
| d2 | rss_open_mib | 72.4 | 121 |
| d2 | rss_first_mib | 89.3 | 142 |
| d2 | rss_end_mib | 105 | 160 |
| d2 | peak_rss_mib | 105 | 162 |
| d2 | first_g_s | 0.00449 | 0.0987 |
| d2 | g_med_s | 9.36e-05 | 0.00204 |
| d2 | lookup_by_key_med_s | 5.72e-05 | 5.94e-05 |
| d3 | open_s | 0.0868 | 1.08 |
| d3 | import_s | 0.0769 | 0.0802 |
| d3 | open_only_s | 0.0104 | 1.01 |
| d3 | first_query_s | 0.0213 | 0.678 |
| d3 | q_med_s | 0.000219 | 0.00753 |
| d3 | ready_s | 0.11 | 1.76 |
| d3 | close_s | 0.000963 | 0.0729 |
| d3 | total_s | 0.141 | 2.65 |
| d3 | rss_open_mib | 66.9 | 121 |
| d3 | rss_first_mib | 87 | 147 |
| d3 | rss_end_mib | 101 | 160 |
| d3 | peak_rss_mib | 105 | 162 |
| d4 | open_s | 0.0904 | 1.08 |
| d4 | import_s | 0.0778 | 0.113 |
| d4 | open_only_s | 0.0118 | 0.962 |
| d4 | handle_s | 0.0131 | 0.0697 |
| d4 | first_query_s | 0.0441 | 0.492 |
| d4 | q_med_s | 0.00297 | 0.00454 |
| d4 | ready_s | 0.152 | 1.64 |
| d4 | close_s | 0.00131 | 0.0757 |
| d4 | total_s | 0.732 | 3.42 |
| d4 | rss_open_mib | 71.7 | 132 |
| d4 | rss_first_mib | 112 | 170 |
| d4 | rss_end_mib | 158 | 213 |
| d4 | peak_rss_mib | 158 | 225 |
| d4 | vec_sql_med_s | 0.00238 | 0.00238 |
| d4 | lookup_first_s | 0.00108 | 0.0804 |
| d4 | lookup_med_s | 2.4e-05 | 0.000165 |
| d4w | open_s | 0.11 | 1.13 |
| d4w | import_s | 0.0962 | 0.081 |
| d4w | open_only_s | 0.0128 | 1.01 |
| d4w | handle_s | 0.0119 | 0.104 |
| d4w | warm_up_s | 0.0412 | 0.0981 |
| d4w | first_query_s | 0.0123 | 0.413 |
| d4w | q_med_s | 0.00294 | 0.00178 |
| d4w | ready_s | 0.176 | 1.75 |
| d4w | close_s | 0.000976 | 0.0372 |
| d4w | total_s | 0.75 | 2.87 |
| d4w | rss_open_mib | 71.7 | 130 |
| d4w | rss_first_mib | 114 | 173 |
| d4w | rss_end_mib | 158 | 208 |
| d4w | peak_rss_mib | 158 | 212 |
| d4w | vec_sql_med_s | 0.00237 | 0.00203 |
| d4w | lookup_first_s | 0.00101 | 0.0494 |
| d4w | lookup_med_s | 2.41e-05 | 0.000162 |

## Warm-up reading (descriptive medians; the README rule: worth it if d4 first > 3 x median AND d4w first <= 1.5 x median AND warm_up + first within 20% of d4 first)

- native: d4 first / median = 14.9; d4w warm_up_s = 0.0412 s, first query after it / median = 4.2; warm_up + first = 0.0534 s against d4 first = 0.0441 s -> warm-up worth it: no
- JVM: d4 first / median = 108.3; d4w warm_up_s = 0.0981 s, first query after it / median = 232.3; warm_up + first = 0.511 s against d4 first = 0.492 s -> warm-up worth it: no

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
- d1 first_query_s: 0 clean pairs (need 10)
- d1 first_query_s A/A: 0 clean pairs (need 10)
- d1 open_s: 0 clean pairs (need 10)
- d1 open_s A/A: 0 clean pairs (need 10)
- d1 peak_rss_mib: 0 clean pairs (need 10)
- d1 peak_rss_mib A/A: 0 clean pairs (need 10)
- d2 first_query_s: 0 clean pairs (need 10)
- d2 first_query_s A/A: 0 clean pairs (need 10)
- d2 open_s: 0 clean pairs (need 10)
- d2 open_s A/A: 0 clean pairs (need 10)
- d2 peak_rss_mib: 0 clean pairs (need 10)
- d2 peak_rss_mib A/A: 0 clean pairs (need 10)
- d3 first_query_s: 0 clean pairs (need 10)
- d3 first_query_s A/A: 0 clean pairs (need 10)
- d3 open_s: 0 clean pairs (need 10)
- d3 open_s A/A: 0 clean pairs (need 10)
- d3 peak_rss_mib: 0 clean pairs (need 10)
- d3 peak_rss_mib A/A: 0 clean pairs (need 10)
- d4 first_query_s: 0 clean pairs (need 10)
- d4 first_query_s A/A: 0 clean pairs (need 10)
- d4 open_s: 0 clean pairs (need 10)
- d4 open_s A/A: 0 clean pairs (need 10)
- d4 peak_rss_mib: 0 clean pairs (need 10)
- d4 peak_rss_mib A/A: 0 clean pairs (need 10)
- d4w first_query_s: 0 clean pairs (need 10)
- d4w first_query_s A/A: 0 clean pairs (need 10)
- d4w open_s: 0 clean pairs (need 10)
- d4w open_s A/A: 0 clean pairs (need 10)
- d4w peak_rss_mib: 0 clean pairs (need 10)
- d4w peak_rss_mib A/A: 0 clean pairs (need 10)
- d4w warm_up_s: 0 clean pairs (need 10)
- d4w warm_up_s A/A: 0 clean pairs (need 10)

WEAK: d1 first_query_s: 0 clean pairs (need 10); d1 first_query_s A/A: 0 clean pairs (need 10); d1 open_s: 0 clean pairs (need 10); d1 open_s A/A: 0 clean pairs (need 10); d1 peak_rss_mib: 0 clean pairs (need 10); d1 peak_rss_mib A/A: 0 clean pairs (need 10); ... (32 items in weak.txt)
