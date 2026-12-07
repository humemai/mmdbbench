# ab.py score: durability and page-cache settings, native and JVM wheel (arcadedb 26.11.1.dev0, native and jvm 4d012f3114/e353330c5c)

ab.py --noise, ABBA, round 0 dropped. **Ratio = arm / A (default); < 1 means the arm is faster / smaller than the default.** Rate figures (transactions/s) enter as cost per transaction, so the same reading holds; speedup = 1 / ratio. class: better = more than 10% faster/smaller (CI upper < 0.909), worse = more than 10% slower/larger (CI lower > 1.10), same = CI inside 0.909..1.10, unclear = the CI straddles 0.909 or 1.10 (a complete, narrow figure: no claim of more than 10% either way). gate = the figure feeds the stop rule. A/A = Z vs A.

| unit | figure | gate | arm | clean pairs | arm / A | speedup | class | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|---|
| oltp-native | oltp_tx_s (transactions/s) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_tx_s (transactions/s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_tx_s (transactions/s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_s (transactions/s) | yes | B | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_tx_s (transactions/s) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_tx_s (transactions/s) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | B | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | B | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_load_s (load wall s) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_insert_s (insert_many s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_load_s (load wall s) | yes | B | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | D | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | F | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | B | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | D | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | F | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-jvm | docs_insert_s (insert_many s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | F | 0 | - | - | unclear |  |  |  |

## Arm proof: txlog_*.wal files in the database directory at the end of the timed phase (median, rounds >= 1)

| unit | A | B (WAL off) | C | E | B verdict | JVM max heap MiB |
|---|---|---|---|---|---|---|
| oltp-native | 1 | 0 | 1 | 1 | honored | [0] |
| oltp-jvm | 1 | 0 | 1 | 1 | honored | [4608] |
| bulk-native | 1 | 0 | 2 | 2 | honored | [0] |
| bulk-jvm | 1 | 0 | 2 | 2 | honored | [4608] |

## Medians per arm (rounds >= 1, runs with CHECK ok)

### oltp-native

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 1213 | 1234 | 136.1 | 135.9 | 1303 |
| oltp_commit_p50_ms | 0.3424 | 0.3123 | 6.407 | 6.398 | 0.3496 |
| oltp_commit_p99_ms | 1.395 | 1.001 | 7.358 | 7.398 | 1.266 |
| oltp_commit_mean_ms | 0.4208 | 0.3695 | 6.351 | 6.3 | 0.3983 |
| oltp_tx_p50_ms | 0.643 | 0.6018 | 7.318 | 7.284 | 0.6577 |
| oltp_tx_p99_ms | 4.729 | 4.741 | 17.65 | 17.91 | 4.694 |
| oltp_wall_s | 0.4121 | 0.4051 | 3.674 | 3.678 | 0.3838 |
| oltp_cpu_s | 0.461 | 0.4543 | 1.192 | 1.2 | 0.4328 |
| oltp_peak_rss_mib | 136.2 | 137.1 | 136.4 | 136.6 | 136.2 |
| oltp_close_s | 0.02205 | 0.01906 | 0.01427 | 0.02538 | 0.02219 |

### oltp-jvm

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 399.5 | 361.6 | 114.8 | 111.2 | 350.1 |
| oltp_commit_p50_ms | 0.595 | 0.5444 | 6.502 | 6.606 | 0.6872 |
| oltp_commit_p99_ms | 6.168 | 8.707 | 12.89 | 17.21 | 13.25 |
| oltp_commit_mean_ms | 0.8578 | 0.9937 | 6.742 | 6.901 | 1.173 |
| oltp_tx_p50_ms | 1.613 | 1.602 | 8.184 | 8.325 | 1.796 |
| oltp_tx_p99_ms | 14.22 | 36.01 | 15.92 | 20.31 | 15.76 |
| oltp_wall_s | 1.252 | 1.383 | 4.355 | 4.496 | 1.428 |
| oltp_cpu_s | 2.403 | 2.682 | 4.459 | 4.55 | 2.764 |
| oltp_peak_rss_mib | 266 | 203 | 254.5 | 304.3 | 239.9 |
| oltp_close_s | 0.02444 | 0.02073 | 0.01199 | 0.02143 | 0.02317 |

### bulk-native

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 1.247 | 1.212 | 2.062 | 1.241 | 1.954 | 1.232 | 1.229 |
| docs_peak_rss_mib | 366.6 | 363.6 | 366.7 | 366.4 | 366.7 | 366.6 | 366.7 |
| docs_insert_s | 0.9565 | 0.9059 | 1.771 | 0.9443 | 1.674 | 0.9407 | 0.9347 |
| docs_close_s | 0.03725 | 0.03467 | 0.02602 | 0.03722 | 0.02607 | 0.03451 | 0.03754 |
| docs_total_s | 1.284 | 1.246 | 2.088 | 1.278 | 1.98 | 1.266 | 1.266 |
| docs_db_mib | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 |

### bulk-jvm

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 3.07 | 3.021 | 3.658 | 3.414 | 3.065 | 2.918 | 3.615 |
| docs_peak_rss_mib | 543.1 | 575.9 | 538 | 626.7 | 633.3 | 597.6 | 526.1 |
| docs_insert_s | 2.782 | 2.735 | 3.377 | 3.13 | 2.815 | 2.652 | 3.324 |
| docs_close_s | 0.04712 | 0.04693 | 0.05363 | 0.05136 | 0.04858 | 0.04925 | 0.04833 |
| docs_total_s | 3.118 | 3.068 | 3.712 | 3.465 | 3.113 | 2.967 | 3.663 |
| docs_db_mib | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 |

## What the study decides (generated from the rows above; only status ok counts; WEAK rows are not reportable)

| unit | arm | speed figure: speedup [CI] | class | other gating figures | reading |
|---|---|---|---|---|---|
| oltp-native | B WAL off | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-native | C fsync (yes_full) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-native | E fdatasync (yes_nometadata) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | B WAL off | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | C fsync (yes_full) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | E fdatasync (yes_nometadata) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| bulk-native | B WAL off | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | C fsync (yes_full) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | D maxPageRAM big | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | E fdatasync (yes_nometadata) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | F maxPageRAM small | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | B WAL off | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | C fsync (yes_full) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | D maxPageRAM big | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | E fdatasync (yes_nometadata) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | F maxPageRAM small | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |

**Result: WEAK, not reportable (oltp-native oltp_tx_s B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_tx_s C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_tx_s E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_tx_s B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms E: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s B: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s F: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib B: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib F: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s B: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s C: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s D: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s E: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s F: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib B: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib C: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib D: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib E: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib F: 0 clean pairs, A/A 0 clean pairs).**
