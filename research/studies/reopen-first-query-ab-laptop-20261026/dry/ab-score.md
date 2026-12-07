# ab.py score: reopening an existing database and the first queries, native `arcadedb` or `arcadedb-jvm` (release wheels 26.11.1, bindings 2f28a328be + engine a3a5d12457)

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
| d2 | first_query_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | open_s | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | peak_rss_mib | yes | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | close_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | first_g_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | g_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | import_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | lookup_by_key_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | open_only_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | process_age_ms |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | q_med_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | ready_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | rss_close_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | rss_end_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | rss_first_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | rss_open_mib |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
| d2 | total_s |  | 1 | - | - | too few pairs | 1 | - | NOT clean |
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
| d1 | open_s | 0.0875 | 0.678 |
| d1 | import_s | 0.078 | 0.0814 |
| d1 | open_only_s | 0.00952 | 0.597 |
| d1 | first_query_s | 0.00941 | 0.328 |
| d1 | q_med_s | 2.38e-05 | 0.000267 |
| d1 | ready_s | 0.0968 | 1 |
| d1 | close_s | 0.000888 | 0.0398 |
| d1 | total_s | 0.107 | 1.22 |
| d1 | rss_open_mib | 71.7 | 123 |
| d1 | rss_first_mib | 92.2 | 144 |
| d1 | rss_end_mib | 94.2 | 145 |
| d1 | peak_rss_mib | 99.1 | 162 |
| d1 | lookup_by_key_med_s | 1.49e-05 | 8.54e-05 |
| d2 | open_s | 0.0883 | 0.683 |
| d2 | import_s | 0.0782 | 0.0812 |
| d2 | open_only_s | 0.0101 | 0.6 |
| d2 | first_query_s | 0.00959 | 0.316 |
| d2 | q_med_s | 2.45e-05 | 0.000281 |
| d2 | ready_s | 0.0978 | 0.999 |
| d2 | close_s | 0.000873 | 0.0355 |
| d2 | total_s | 0.119 | 1.34 |
| d2 | rss_open_mib | 71.9 | 123 |
| d2 | rss_first_mib | 92.4 | 144 |
| d2 | rss_end_mib | 104 | 151 |
| d2 | peak_rss_mib | 105 | 157 |
| d2 | first_g_s | 0.00395 | 0.0331 |
| d2 | g_med_s | 7.86e-05 | 0.00108 |
| d2 | lookup_by_key_med_s | 1.61e-05 | 6.16e-05 |
| d3 | open_s | 0.0884 | 0.692 |
| d3 | import_s | 0.0787 | 0.0838 |
| d3 | open_only_s | 0.00983 | 0.608 |
| d3 | first_query_s | 0.0117 | 0.366 |
| d3 | q_med_s | 0.000198 | 0.00229 |
| d3 | ready_s | 0.101 | 1.06 |
| d3 | close_s | 0.000981 | 0.0345 |
| d3 | total_s | 0.129 | 1.47 |
| d3 | rss_open_mib | 71.9 | 123 |
| d3 | rss_first_mib | 96.8 | 147 |
| d3 | rss_end_mib | 110 | 153 |
| d3 | peak_rss_mib | 114 | 163 |
| d4 | open_s | 0.0923 | 0.763 |
| d4 | import_s | 0.0805 | 0.0836 |
| d4 | open_only_s | 0.0119 | 0.68 |
| d4 | handle_s | 0.0082 | 0.0695 |
| d4 | first_query_s | 0.0199 | 0.252 |
| d4 | q_med_s | 0.00128 | 0.0014 |
| d4 | ready_s | 0.12 | 1.08 |
| d4 | close_s | 0.00091 | 0.035 |
| d4 | total_s | 0.391 | 1.88 |
| d4 | rss_open_mib | 83 | 134 |
| d4 | rss_first_mib | 130 | 178 |
| d4 | rss_end_mib | 156 | 221 |
| d4 | peak_rss_mib | 157 | 225 |
| d4 | vec_sql_med_s | 0.00119 | 0.00185 |
| d4 | lookup_first_s | 0.000988 | 0.0388 |
| d4 | lookup_med_s | 1.8e-05 | 0.000175 |
| d4w | open_s | 0.0917 | 0.755 |
| d4w | import_s | 0.0801 | 0.0868 |
| d4w | open_only_s | 0.0115 | 0.67 |
| d4w | handle_s | 0.00813 | 0.06 |
| d4w | warm_up_s | 0.019 | 0.0465 |
| d4w | first_query_s | 0.00573 | 0.212 |
| d4w | q_med_s | 0.00136 | 0.00143 |
| d4w | ready_s | 0.126 | 1.08 |
| d4w | close_s | 0.000919 | 0.0383 |
| d4w | total_s | 0.398 | 1.93 |
| d4w | rss_open_mib | 83 | 133 |
| d4w | rss_first_mib | 133 | 195 |
| d4w | rss_end_mib | 157 | 219 |
| d4w | peak_rss_mib | 158 | 220 |
| d4w | vec_sql_med_s | 0.00118 | 0.00193 |
| d4w | lookup_first_s | 0.00102 | 0.0458 |
| d4w | lookup_med_s | 1.79e-05 | 0.000191 |

## Warm-up reading (descriptive medians; the README rule: worth it if d4 first > 3 x median AND d4w first <= 1.5 x median AND warm_up + first within 20% of d4 first)

- native: d4 first / median = 15.5; d4w warm_up_s = 0.019 s, first query after it / median = 4.2; warm_up + first = 0.0248 s against d4 first = 0.0199 s -> warm-up worth it: no
- JVM: d4 first / median = 180.2; d4w warm_up_s = 0.0465 s, first query after it / median = 148.0; warm_up + first = 0.258 s against d4 first = 0.252 s -> warm-up worth it: no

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
- d2 first_query_s: 1 clean pairs (need 10)
- d2 first_query_s A/A: 1 clean pairs (need 10)
- d2 open_s: 1 clean pairs (need 10)
- d2 open_s A/A: 1 clean pairs (need 10)
- d2 peak_rss_mib: 1 clean pairs (need 10)
- d2 peak_rss_mib A/A: 1 clean pairs (need 10)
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
- d4w first_query_s: 0 clean pairs (need 10)
- d4w first_query_s A/A: 0 clean pairs (need 10)
- d4w open_s: 0 clean pairs (need 10)
- d4w open_s A/A: 0 clean pairs (need 10)
- d4w peak_rss_mib: 0 clean pairs (need 10)
- d4w peak_rss_mib A/A: 0 clean pairs (need 10)
- d4w warm_up_s: 0 clean pairs (need 10)
- d4w warm_up_s A/A: 0 clean pairs (need 10)

WEAK: d1 first_query_s: 1 clean pairs (need 10); d1 first_query_s A/A: 1 clean pairs (need 10); d1 open_s: 1 clean pairs (need 10); d1 open_s A/A: 1 clean pairs (need 10); d1 peak_rss_mib: 1 clean pairs (need 10); d1 peak_rss_mib A/A: 1 clean pairs (need 10); ... (32 items in weak.txt)
