# ab.py score: native wheel vs JVM wheel, concurrent and OLTP workloads (arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457)

JVM max heap in every kept JVM run: [4608] MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh).

ab.py --noise, ABBA, round 0 dropped. **Ratio = native / JVM; < 1 means native is better (faster, lower latency, smaller), > 1 means the JVM wheel is better.** Rate figures (ops/s) enter as cost per op, so the same reading holds. gate = the figure feeds the stop rule. A/A = Z vs A (the native arm twice).

| workload | figure | gate | clean pairs | native / JVM | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|
| oltp1 | oltp_create_s (create total s (20k ops)) | yes | 1 | - | - | too few clean pairs | 1 | - | WEAK |
| oltp1 | oltp_update_s (update total s (20k ops)) | yes | 1 | - | - | too few clean pairs | 1 | - | WEAK |
| oltp1 | oltp_lookup_s (lookup total s (20k ops)) | yes | 1 | - | - | too few clean pairs | 1 | - | WEAK |
| oltp1 | oltp_select_s (select total s (20k ops)) | yes | 1 | - | - | too few clean pairs | 1 | - | WEAK |
| oltp1 | oltp_create_2h_s (create last 10k s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_2h_s (update last 10k s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_2h_s (lookup last 10k s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_2h_s (select last 10k s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_create_p50_us (create p50 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_create_p99_us (create p99 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_p50_us (update p50 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_p99_us (update p99 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_p50_us (lookup p50 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_p99_us (lookup p99 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_p50_us (select p50 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_p99_us (select p99 us) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_wall_s (loop wall s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_cpu_s (process CPU s) |  | 1 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_peak_rss_mib (peak RSS MiB) |  | 1 | - | - | too few clean pairs |  |  |  |
| mixed_r1 | mix_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r1 | mix_reader_p50_ms (reader p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r1 | mix_reader_p99_ms (reader p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r1 | mix_writer_p50_ms (writer p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r1 | mix_writer_p99_ms (writer p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r1 | mix_reader_ops_s (reader ops/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r1 | mix_writer_tx_s (writer tx/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r1 | mix_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r1 | mix_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r2 | mix_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r2 | mix_reader_p50_ms (reader p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r2 | mix_reader_p99_ms (reader p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r2 | mix_writer_p50_ms (writer p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r2 | mix_writer_p99_ms (writer p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r2 | mix_reader_ops_s (reader ops/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r2 | mix_writer_tx_s (writer tx/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r2 | mix_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r2 | mix_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r4 | mix_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r4 | mix_reader_p50_ms (reader p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r4 | mix_reader_p99_ms (reader p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r4 | mix_writer_p50_ms (writer p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r4 | mix_writer_p99_ms (writer p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| mixed_r4 | mix_reader_ops_s (reader ops/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r4 | mix_writer_tx_s (writer tx/s) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r4 | mix_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| mixed_r4 | mix_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w1 | wr_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w1 | wr_p50_ms (tx p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w1 | wr_p99_ms (tx p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w1 | wr_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w1 | wr_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w2 | wr_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w2 | wr_p50_ms (tx p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w2 | wr_p99_ms (tx p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w2 | wr_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w2 | wr_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w4 | wr_total_ops_s (total ops/s) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w4 | wr_p50_ms (tx p50 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w4 | wr_p99_ms (tx p99 ms) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| writers_w4 | wr_cpu_us_per_op (process CPU us/op) |  | 0 | - | - | too few clean pairs |  |  |  |
| writers_w4 | wr_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |

## Medians per arm (rounds >= 1, runs with CHECK ok)

| workload | figure | native A | JVM B | native Z |
|---|---|---|---|---|
| oltp1 | oltp_create_s | 1.252 | 2.152 | 1.218 |
| oltp1 | oltp_update_s | 0.3439 | 0.8678 | 0.3212 |
| oltp1 | oltp_lookup_s | 0.105 | 0.1999 | 0.09294 |
| oltp1 | oltp_select_s | 0.1099 | 0.2345 | 0.101 |
| oltp1 | oltp_create_p99_us | 1991 | 4803 | 1953 |
| oltp1 | oltp_update_p99_us | 264.1 | 2241 | 285.6 |
| oltp1 | oltp_lookup_p99_us | 92.77 | 204.5 | 79.36 |
| oltp1 | oltp_select_p99_us | 90.39 | 336.4 | 90.02 |
| oltp1 | oltp_peak_rss_mib | 192.3 | 476.9 | 192.7 |
| mixed_r1 | mix_total_ops_s | 1.748e+04 | 6423 | 1.698e+04 |
| mixed_r1 | mix_reader_p50_ms | 0.03783 | 0.04994 | 0.03899 |
| mixed_r1 | mix_reader_p99_ms | 0.273 | 3.693 | 0.278 |
| mixed_r1 | mix_writer_p50_ms | 0.715 | 1.048 | 0.7152 |
| mixed_r1 | mix_writer_p99_ms | 2.589 | 10.2 | 2.521 |
| mixed_r1 | mix_peak_rss_mib | 200.6 | 675 | 201.3 |
| mixed_r2 | mix_total_ops_s | 2.014e+04 | 1.127e+04 | 2.04e+04 |
| mixed_r2 | mix_reader_p50_ms | 0.04142 | 0.03711 | 0.04118 |
| mixed_r2 | mix_reader_p99_ms | 1.233 | 6.183 | 1.214 |
| mixed_r2 | mix_writer_p50_ms | 0.8498 | 0.8871 | 0.8516 |
| mixed_r2 | mix_writer_p99_ms | 2.865 | 12.89 | 2.834 |
| mixed_r2 | mix_peak_rss_mib | 201.1 | 658.9 | 203.4 |
| mixed_r4 | mix_total_ops_s | 2.401e+04 | 1.079e+04 | 2.404e+04 |
| mixed_r4 | mix_reader_p50_ms | 0.05433 | 0.05293 | 0.05433 |
| mixed_r4 | mix_reader_p99_ms | 1.739 | 12.19 | 1.735 |
| mixed_r4 | mix_writer_p50_ms | 1.214 | 1.139 | 1.244 |
| mixed_r4 | mix_writer_p99_ms | 3.565 | 26.1 | 3.504 |
| mixed_r4 | mix_peak_rss_mib | 200.5 | 412.7 | 200.8 |
| writers_w1 | wr_total_ops_s | 1474 | 1345 | 1409 |
| writers_w1 | wr_p50_ms | 0.6342 | 0.6058 | 0.6643 |
| writers_w1 | wr_p99_ms | 2.403 | 1.533 | 2.438 |
| writers_w1 | wr_peak_rss_mib | 195.4 | 657.5 | 194.4 |
| writers_w2 | wr_total_ops_s | 1498 | 1119 | 1508 |
| writers_w2 | wr_p50_ms | 1.224 | 0.9131 | 1.228 |
| writers_w2 | wr_p99_ms | 3.511 | 11.09 | 3.355 |
| writers_w2 | wr_peak_rss_mib | 195.2 | 681.4 | 193.4 |
| writers_w4 | wr_total_ops_s | 1315 | 833.4 | 1294 |
| writers_w4 | wr_p50_ms | 2.819 | 4.24 | 2.862 |
| writers_w4 | wr_p99_ms | 5.629 | 21.96 | 5.841 |
| writers_w4 | wr_peak_rss_mib | 195.9 | 639.7 | 195 |

## Retried conflicts, failed transactions, errors (median [max] over rounds >= 1)

| workload | count | native A | JVM B | native Z |
|---|---|---|---|---|
| oltp1 | oltp_retried | 0 [0] | 0 [0] | 0 [0] |
| oltp1 | oltp_errors | 0 [0] | 0 [0] | 0 [0] |
| mixed_r1 | mix_retried | 0 [0] | 0 [0] | 0 [0] |
| mixed_r1 | mix_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| mixed_r1 | mix_errors | 0 [0] | 0 [0] | 0 [0] |
| mixed_r2 | mix_retried | 0 [0] | 0 [0] | 0 [0] |
| mixed_r2 | mix_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| mixed_r2 | mix_errors | 0 [0] | 0 [0] | 0 [0] |
| mixed_r4 | mix_retried | 0 [0] | 0 [0] | 0 [0] |
| mixed_r4 | mix_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| mixed_r4 | mix_errors | 0 [0] | 0 [0] | 0 [0] |
| writers_w1 | wr_retried | 0 [0] | 0 [0] | 0 [0] |
| writers_w1 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w1 | wr_errors | 0 [0] | 0 [0] | 0 [0] |
| writers_w2 | wr_retried | 0 [0] | 11 [11] | 0 [0] |
| writers_w2 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w2 | wr_errors | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_retried | 0 [0] | 1 [1] | 0 [0] |
| writers_w4 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_errors | 0 [0] | 0 [0] | 0 [0] |

## Scaling (reported, not gating): cost growth = ops/s at 1 thread divided by ops/s at N threads, per arm and round (lower scales better)

| pair | median native A | median JVM B | clean pairs | native / JVM | 95% CI | verdict |
|---|---|---|---|---|---|---|
| mixed_r2 vs mixed_r1 | 0.8678 | 0.5698 | 0 | - | - | too few clean pairs |
| mixed_r4 vs mixed_r1 | 0.728 | 0.5951 | 0 | - | - | too few clean pairs |
| writers_w2 vs writers_w1 | 0.9845 | 1.202 | 0 | - | - | too few clean pairs |
| writers_w4 vs writers_w1 | 1.121 | 1.614 | 0 | - | - | too few clean pairs |

## What the study decides (generated from the rows above; only figures with status ok count; WEAK rows are not reportable)

| row | workload | gating figures: JVM better / no difference / native better / weak | reading |
|---|---|---|---|
| single-thread OLTP | oltp1 | 0 / 0 / 0 / 4 | incomplete (WEAK figures): not reportable |
| concurrent: 1 writer + N readers | mixed_r1 | 0 / 0 / 0 / 5 | incomplete (WEAK figures): not reportable |
| concurrent: 1 writer + N readers | mixed_r2 | 0 / 0 / 0 / 5 | incomplete (WEAK figures): not reportable |
| concurrent: 1 writer + N readers | mixed_r4 | 0 / 0 / 0 / 5 | incomplete (WEAK figures): not reportable |
| concurrent: N parallel writers | writers_w1 | 0 / 0 / 0 / 3 | incomplete (WEAK figures): not reportable |
| concurrent: N parallel writers | writers_w2 | 0 / 0 / 0 / 3 | incomplete (WEAK figures): not reportable |
| concurrent: N parallel writers | writers_w4 | 0 / 0 / 0 / 3 | incomplete (WEAK figures): not reportable |

**Result: WEAK, not reportable (oltp1 oltp_create_s: 1 clean pairs, A/A 1 clean pairs; oltp1 oltp_update_s: 1 clean pairs, A/A 1 clean pairs; oltp1 oltp_lookup_s: 1 clean pairs, A/A 1 clean pairs; oltp1 oltp_select_s: 1 clean pairs, A/A 1 clean pairs; mixed_r1 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs).**
