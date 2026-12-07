# ab.py score: durability and page-cache settings, native and JVM wheel (arcadedb 26.11.1.dev0, e60a748617)

ab.py --noise, ABBA, round 0 dropped. **Ratio = arm / A (default); < 1 means the arm is faster / smaller than the default.** Rate figures (transactions/s) enter as cost per transaction, so the same reading holds; speedup = 1 / ratio. class: better = more than 10% faster/smaller (CI upper < 0.909), worse = more than 10% slower/larger (CI lower > 1.10), same = CI inside 0.909..1.10, unclear = the CI straddles 0.909 or 1.10 (a complete, narrow figure: no claim of more than 10% either way). gate = the figure feeds the stop rule. A/A = Z vs A.

| unit | figure | gate | arm | clean pairs | arm / A | speedup | class | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|---|
| oltp-native | oltp_tx_s (transactions/s) | yes | B | 0 | - | - | unclear | 0 | - | setting not honored |
| oltp-native | oltp_tx_s (transactions/s) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_tx_s (transactions/s) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | B | 0 | - | - | unclear | 0 | - | setting not honored |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | B | 0 | - | - | unclear | 0 | - | setting not honored |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_commit_mean_ms (commit mean ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p50_ms (tx p50 ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_tx_p99_ms (tx p99 ms) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_wall_s (loop wall s) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_cpu_s (process CPU s) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_peak_rss_mib (peak RSS MiB) |  | E | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | B | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | C | 0 | - | - | unclear |  |  |  |
| oltp-native | oltp_close_s (clean close s) |  | E | 0 | - | - | unclear |  |  |  |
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
| bulk-native | docs_load_s (load wall s) | yes | B | 0 | - | - | unclear | 0 | - | setting not honored |
| bulk-native | docs_load_s (load wall s) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | D | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | F | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | B | 0 | - | - | unclear | 0 | - | setting not honored |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | C | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | D | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | E | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | F | 0 | - | - | unclear | 0 | - | WEAK |
| bulk-native | docs_insert_s (insert_many s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | F | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | C | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | D | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | E | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | F | 0 | - | - | unclear |  |  |  |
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
| oltp-native | 2 | 2 | 2 | 2 | not honored (WAL files still written) | [0] |
| oltp-jvm | 1 | 0 | 1 | 1 | honored | [4608] |
| bulk-native | 2 | 2 | 2 | 2 | not honored (WAL files still written) | [0] |
| bulk-jvm | 1 | 0 | 2 | 2 | honored | [4608] |

## Medians per arm (rounds >= 1, runs with CHECK ok)

### oltp-native

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 1291 | 1263 | 153.2 | 157.8 | 1228 |
| oltp_commit_p50_ms | 0.3891 | 0.391 | 5.995 | 5.968 | 0.4148 |
| oltp_commit_p99_ms | 4.232 | 0.6096 | 17.05 | 9.495 | 0.6632 |
| oltp_commit_mean_ms | 0.4452 | 0.426 | 6.046 | 5.84 | 0.4561 |
| oltp_tx_p50_ms | 0.6893 | 0.7032 | 6.413 | 6.418 | 0.7352 |
| oltp_tx_p99_ms | 4.543 | 5.003 | 17.48 | 10.61 | 4.734 |
| oltp_wall_s | 0.3873 | 0.3959 | 3.263 | 3.169 | 0.4073 |
| oltp_cpu_s | 0.3872 | 0.3959 | 0.5882 | 0.5801 | 0.4073 |
| oltp_peak_rss_mib | 151.3 | 151.5 | 151.1 | 151.4 | 151.5 |
| oltp_close_s | 0.0148 | 0.01033 | 0.01603 | 0.01073 | 0.02371 |

### oltp-jvm

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 303.5 | 302.2 | 113.7 | 112.4 | 378.9 |
| oltp_commit_p50_ms | 0.5808 | 0.4479 | 6.367 | 6.362 | 0.621 |
| oltp_commit_p99_ms | 7.548 | 7.957 | 13.05 | 15.93 | 3.741 |
| oltp_commit_mean_ms | 1.407 | 1.196 | 6.87 | 6.897 | 0.9699 |
| oltp_tx_p50_ms | 1.665 | 1.451 | 7.571 | 7.572 | 1.677 |
| oltp_tx_p99_ms | 15.92 | 16.67 | 18.21 | 18.35 | 10.66 |
| oltp_wall_s | 1.647 | 1.654 | 4.397 | 4.449 | 1.319 |
| oltp_cpu_s | 2.202 | 2.078 | 2.93 | 3.109 | 2.149 |
| oltp_peak_rss_mib | 258.7 | 232.1 | 209.7 | 207.4 | 253.8 |
| oltp_close_s | 0.02781 | 0.01995 | 0.03427 | 0.025 | 0.01393 |

### bulk-native

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 1.477 | 1.449 | 2.046 | 1.46 | 2.04 | 1.46 | 1.45 |
| docs_peak_rss_mib | 381.9 | 381.7 | 382.6 | 382.2 | 381.3 | 382.2 | 382.3 |
| docs_insert_s | 1.221 | 1.196 | 1.796 | 1.209 | 1.788 | 1.202 | 1.202 |
| docs_close_s | 0.03401 | 0.02352 | 0.02565 | 0.03374 | 0.02892 | 0.02572 | 0.03346 |
| docs_total_s | 1.511 | 1.472 | 2.072 | 1.494 | 2.069 | 1.486 | 1.484 |
| docs_db_mib | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 |

### bulk-jvm

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 4.22 | 3.157 | 3.048 | 2.951 | 3.275 | 4.686 | 3.495 |
| docs_peak_rss_mib | 502.9 | 656.1 | 663.1 | 572.9 | 604.1 | 511.1 | 655.1 |
| docs_insert_s | 3.954 | 2.911 | 2.795 | 2.702 | 3.025 | 4.438 | 3.238 |
| docs_close_s | 0.05839 | 0.05908 | 0.04303 | 0.04278 | 0.05925 | 0.06659 | 0.05275 |
| docs_total_s | 4.279 | 3.216 | 3.091 | 2.994 | 3.335 | 4.753 | 3.548 |
| docs_db_mib | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 |

## What the study decides (generated from the rows above; only status ok counts; WEAK rows are not reportable)

| unit | arm | speed figure: speedup [CI] | class | other gating figures | reading |
|---|---|---|---|---|---|
| oltp-native | B WAL off | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | NOT SETTABLE on this wheel this way: WAL files are still written; no claim |
| oltp-native | C fsync (yes_full) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-native | E fdatasync (yes_nometadata) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | B WAL off | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | C fsync (yes_full) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| oltp-jvm | E fdatasync (yes_nometadata) | - | unclear | oltp_commit_p50_ms unclear; oltp_commit_p99_ms unclear | WEAK: not reportable |
| bulk-native | B WAL off | - | unclear | docs_peak_rss_mib unclear | NOT SETTABLE on this wheel this way: WAL files are still written; no claim |
| bulk-native | C fsync (yes_full) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | D maxPageRAM big | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | E fdatasync (yes_nometadata) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-native | F maxPageRAM small | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | B WAL off | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | C fsync (yes_full) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | D maxPageRAM big | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | E fdatasync (yes_nometadata) | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |
| bulk-jvm | F maxPageRAM small | - | unclear | docs_peak_rss_mib unclear | WEAK: not reportable |

**Result: WEAK, not reportable (oltp-native oltp_tx_s C: 0 clean pairs, A/A 0 clean pairs; oltp-native oltp_tx_s E: 0 clean pairs, A/A 0 clean pairs; oltp-native oltp_commit_p50_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-native oltp_commit_p50_ms E: 0 clean pairs, A/A 0 clean pairs; oltp-native oltp_commit_p99_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-native oltp_commit_p99_ms E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms E: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s C: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s D: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s E: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s F: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_peak_rss_mib C: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_peak_rss_mib D: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_peak_rss_mib E: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_peak_rss_mib F: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s B: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s C: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s D: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s E: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_load_s F: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib B: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib C: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib D: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib E: 0 clean pairs, A/A 0 clean pairs; bulk-jvm docs_peak_rss_mib F: 0 clean pairs, A/A 0 clean pairs).**
