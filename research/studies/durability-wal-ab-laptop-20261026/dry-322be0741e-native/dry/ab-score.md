# ab.py score: durability and page-cache settings, native and JVM wheel (arcadedb 26.11.1.dev0, native 322be0741e, jvm 4d012f3114/e353330c5c)

ab.py --noise, ABBA, round 0 dropped. **Ratio = arm / A (default); < 1 means the arm is faster / smaller than the default.** Rate figures (transactions/s) enter as cost per transaction, so the same reading holds; speedup = 1 / ratio. class: better = more than 10% faster/smaller (CI upper < 0.909), worse = more than 10% slower/larger (CI lower > 1.10), same = CI inside 0.909..1.10, unclear = the CI straddles 0.909 or 1.10 (a complete, narrow figure: no claim of more than 10% either way). gate = the figure feeds the stop rule. A/A = Z vs A.

| unit | figure | gate | arm | clean pairs | arm / A | speedup | class | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|---|
| oltp-native | oltp_tx_s (transactions/s) | yes | B | 1 | - | - | unclear | 1 | - | setting not honored |
| oltp-native | oltp_tx_s (transactions/s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_tx_s (transactions/s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | B | 1 | - | - | unclear | 1 | - | setting not honored |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p50_ms (commit p50 ms) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-native | oltp_commit_p99_ms (commit p99 ms) | yes | B | 1 | - | - | unclear | 1 | - | setting not honored |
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
| oltp-jvm | oltp_tx_s (transactions/s) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_tx_s (transactions/s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_tx_s (transactions/s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p50_ms (commit p50 ms) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_p99_ms (commit p99 ms) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_commit_mean_ms (commit mean ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p50_ms (tx p50 ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_tx_p99_ms (tx p99 ms) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_wall_s (loop wall s) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_cpu_s (process CPU s) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_peak_rss_mib (peak RSS MiB) |  | E | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | B | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | C | 1 | - | - | unclear |  |  |  |
| oltp-jvm | oltp_close_s (clean close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_load_s (load wall s) | yes | B | 0 | - | - | unclear | 1 | - | setting not honored |
| bulk-native | docs_load_s (load wall s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_load_s (load wall s) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | B | 0 | - | - | unclear | 1 | - | setting not honored |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_peak_rss_mib (peak RSS MiB) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-native | docs_insert_s (insert_many s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_insert_s (insert_many s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_close_s (clean close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_total_s (load + close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | B | 0 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-native | docs_db_mib (database MiB) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_load_s (load wall s) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_load_s (load wall s) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | B | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | C | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | D | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | E | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_peak_rss_mib (peak RSS MiB) | yes | F | 1 | - | - | unclear | 1 | - | WEAK |
| bulk-jvm | docs_insert_s (insert_many s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_insert_s (insert_many s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_close_s (clean close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_total_s (load + close s) |  | F | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | B | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | C | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | D | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | E | 1 | - | - | unclear |  |  |  |
| bulk-jvm | docs_db_mib (database MiB) |  | F | 1 | - | - | unclear |  |  |  |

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
| oltp_tx_s | 1731 | 1800 | 170.9 | 175 | 1724 |
| oltp_commit_p50_ms | 0.2678 | 0.2463 | 5.666 | 5.599 | 0.2694 |
| oltp_commit_p99_ms | 0.3198 | 0.3572 | 9.572 | 6.384 | 0.5092 |
| oltp_commit_mean_ms | 0.2959 | 0.2628 | 5.529 | 5.392 | 0.3019 |
| oltp_tx_p50_ms | 0.5097 | 0.4853 | 5.929 | 5.897 | 0.5092 |
| oltp_tx_p99_ms | 4.069 | 3.968 | 10.01 | 9.781 | 3.996 |
| oltp_wall_s | 0.2888 | 0.2778 | 2.926 | 2.856 | 0.29 |
| oltp_cpu_s | 0.3128 | 0.3006 | 0.3898 | 0.3953 | 0.3137 |
| oltp_peak_rss_mib | 151.3 | 151.7 | 151.1 | 151.4 | 151.4 |
| oltp_close_s | 0.01081 | 0.01798 | 0.009643 | 0.01024 | 0.0105 |

### oltp-jvm

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 580 | 635.8 | 145.1 | 147.8 | 584.9 |
| oltp_commit_p50_ms | 0.3703 | 0.3294 | 5.717 | 5.687 | 0.317 |
| oltp_commit_p99_ms | 4.226 | 5.522 | 10.01 | 10.06 | 3.782 |
| oltp_commit_mean_ms | 0.6462 | 0.5499 | 5.956 | 5.759 | 0.5208 |
| oltp_tx_p50_ms | 1.044 | 0.9578 | 6.26 | 6.227 | 0.9806 |
| oltp_tx_p99_ms | 9.337 | 9.379 | 12.71 | 12.24 | 9.004 |
| oltp_wall_s | 0.8621 | 0.7864 | 3.446 | 3.383 | 0.8548 |
| oltp_cpu_s | 1.678 | 1.536 | 2.578 | 2.452 | 1.665 |
| oltp_peak_rss_mib | 259.7 | 243.2 | 197.4 | 219.3 | 255.7 |
| oltp_close_s | 0.01301 | 0.01926 | 0.01093 | 0.01371 | 0.02243 |

### bulk-native

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 1.316 | 1.318 | 1.906 | 1.334 | 1.877 | 1.295 | 1.307 |
| docs_peak_rss_mib | 376.4 | 376.3 | 376.3 | 376.2 | 376.9 | 376.7 | 376.1 |
| docs_insert_s | 1.067 | 1.072 | 1.66 | 1.085 | 1.632 | 1.049 | 1.06 |
| docs_close_s | 0.03235 | 0.0236 | 0.02878 | 0.03701 | 0.02252 | 0.03813 | 0.03205 |
| docs_total_s | 1.348 | 1.342 | 1.935 | 1.371 | 1.9 | 1.333 | 1.339 |
| docs_db_mib | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 | 26.25 |

### bulk-jvm

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 2.678 | 2.485 | 2.654 | 2.982 | 2.369 | 3.237 | 2.744 |
| docs_peak_rss_mib | 574.3 | 615.5 | 637.1 | 683.2 | 589 | 524.2 | 606.5 |
| docs_insert_s | 2.434 | 2.241 | 2.404 | 2.728 | 2.119 | 2.992 | 2.503 |
| docs_close_s | 0.04452 | 0.03986 | 0.04281 | 0.0451 | 0.04339 | 0.03715 | 0.06424 |
| docs_total_s | 2.723 | 2.524 | 2.697 | 3.028 | 2.412 | 3.274 | 2.808 |
| docs_db_mib | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 |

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

**Result: WEAK, not reportable (oltp-native oltp_tx_s C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_tx_s E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_tx_s B: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_tx_s C: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_tx_s E: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p50_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p50_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p50_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p99_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p99_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_commit_p99_ms E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s F: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib F: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s B: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s C: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s D: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s E: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s F: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib B: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib C: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib D: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib E: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib F: 1 clean pairs, A/A 1 clean pairs).**
