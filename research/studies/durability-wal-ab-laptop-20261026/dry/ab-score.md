# ab.py score: durability and page-cache settings, native and JVM wheel (arcadedb 26.11.1, native and jvm bindings 2f28a328be, engine a3a5d12457)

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
| oltp-native | 1 | 0 | 1 | 1 | honored | [0] |
| oltp-jvm | 1 | 0 | 1 | 1 | honored | [4608] |
| bulk-native | 1 | 0 | 2 | 2 | honored | [0] |
| bulk-jvm | 1 | 0 | 2 | 2 | honored | [4608] |

## Medians per arm (rounds >= 1, runs with CHECK ok)

### oltp-native

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 1238 | 1348 | 135.1 | 135.6 | 1345 |
| oltp_commit_p50_ms | 0.3195 | 0.2567 | 6.459 | 6.438 | 0.2872 |
| oltp_commit_p99_ms | 1.4 | 0.7607 | 7.382 | 7.639 | 0.7802 |
| oltp_commit_mean_ms | 0.4034 | 0.3241 | 6.366 | 6.348 | 0.3692 |
| oltp_tx_p50_ms | 0.6146 | 0.5142 | 7.313 | 7.323 | 0.5693 |
| oltp_tx_p99_ms | 4.749 | 4.61 | 18.42 | 18.84 | 4.446 |
| oltp_wall_s | 0.4038 | 0.3709 | 3.7 | 3.687 | 0.3718 |
| oltp_cpu_s | 0.452 | 0.4119 | 1.194 | 1.193 | 0.4128 |
| oltp_peak_rss_mib | 149.6 | 149.8 | 149.4 | 149.5 | 149.7 |
| oltp_close_s | 0.02339 | 0.01924 | 0.01624 | 0.02402 | 0.02566 |

### oltp-jvm

| figure | A | B | C | E | Z |
|---|---|---|---|---|---|
| oltp_tx_s | 429.8 | 546.7 | 111.5 | 109.2 | 395.6 |
| oltp_commit_p50_ms | 0.6449 | 0.4624 | 6.576 | 6.66 | 0.5673 |
| oltp_commit_p99_ms | 3.795 | 3.617 | 11.15 | 11.98 | 4.661 |
| oltp_commit_mean_ms | 0.8244 | 0.5784 | 6.74 | 6.84 | 0.8748 |
| oltp_tx_p50_ms | 1.676 | 1.305 | 8.385 | 8.62 | 1.469 |
| oltp_tx_p99_ms | 8.038 | 6.276 | 13.74 | 15.04 | 12.58 |
| oltp_wall_s | 1.163 | 0.9145 | 4.484 | 4.58 | 1.264 |
| oltp_cpu_s | 2.284 | 1.789 | 4.571 | 4.613 | 2.458 |
| oltp_peak_rss_mib | 237.2 | 251.5 | 233 | 240.9 | 251.3 |
| oltp_close_s | 0.02226 | 0.02081 | 0.01342 | 0.01291 | 0.02409 |

### bulk-native

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 1.078 | 1.039 | 1.851 | 1.091 | 1.842 | 1.088 | 1.074 |
| docs_peak_rss_mib | 379.5 | 374.1 | 380.3 | 379.9 | 380.1 | 379.4 | 379.6 |
| docs_insert_s | 0.7939 | 0.7838 | 1.554 | 0.811 | 1.552 | 0.8088 | 0.7964 |
| docs_close_s | 0.04742 | 0.03534 | 0.02748 | 0.03789 | 0.02598 | 0.03916 | 0.03755 |
| docs_total_s | 1.126 | 1.075 | 1.879 | 1.129 | 1.868 | 1.127 | 1.112 |
| docs_db_mib | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 | 22.75 |

### bulk-jvm

| figure | A | B | C | D | E | F | Z |
|---|---|---|---|---|---|---|---|
| docs_load_s | 2.522 | 2.326 | 2.448 | 2.54 | 2.66 | 2.773 | 2.517 |
| docs_peak_rss_mib | 626.2 | 596.6 | 617.8 | 737.1 | 621.6 | 599.2 | 585.2 |
| docs_insert_s | 2.273 | 2.082 | 2.214 | 2.28 | 2.367 | 2.495 | 2.246 |
| docs_close_s | 0.05141 | 0.047 | 0.04574 | 0.04961 | 0.05161 | 0.05124 | 0.04911 |
| docs_total_s | 2.573 | 2.373 | 2.494 | 2.59 | 2.711 | 2.824 | 2.566 |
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

**Result: WEAK, not reportable (oltp-native oltp_tx_s B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_tx_s C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_tx_s E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p50_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms B: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms C: 1 clean pairs, A/A 1 clean pairs; oltp-native oltp_commit_p99_ms E: 1 clean pairs, A/A 1 clean pairs; oltp-jvm oltp_tx_s B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_tx_s E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p50_ms E: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms B: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms C: 0 clean pairs, A/A 0 clean pairs; oltp-jvm oltp_commit_p99_ms E: 0 clean pairs, A/A 0 clean pairs; bulk-native docs_load_s B: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_load_s F: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib B: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib C: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib D: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib E: 1 clean pairs, A/A 1 clean pairs; bulk-native docs_peak_rss_mib F: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s B: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s C: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s D: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s E: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_load_s F: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib B: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib C: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib D: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib E: 1 clean pairs, A/A 1 clean pairs; bulk-jvm docs_peak_rss_mib F: 1 clean pairs, A/A 1 clean pairs).**
