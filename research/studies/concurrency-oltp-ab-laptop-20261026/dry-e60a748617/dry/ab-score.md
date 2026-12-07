# ab.py score: native wheel vs JVM wheel, concurrent and OLTP workloads (arcadedb 26.11.1.dev0, e60a748617)

JVM max heap in every kept JVM run: [4608] MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh).

ab.py --noise, ABBA, round 0 dropped. **Ratio = native / JVM; < 1 means native is better (faster, lower latency, smaller), > 1 means the JVM wheel is better.** Rate figures (ops/s) enter as cost per op, so the same reading holds. gate = the figure feeds the stop rule. A/A = Z vs A (the native arm twice).

| workload | figure | gate | clean pairs | native / JVM | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|
| oltp1 | oltp_create_s (create total s (20k ops)) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| oltp1 | oltp_update_s (update total s (20k ops)) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| oltp1 | oltp_lookup_s (lookup total s (20k ops)) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| oltp1 | oltp_select_s (select total s (20k ops)) | yes | 0 | - | - | too few clean pairs | 0 | - | WEAK |
| oltp1 | oltp_create_2h_s (create last 10k s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_2h_s (update last 10k s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_2h_s (lookup last 10k s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_2h_s (select last 10k s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_create_p50_us (create p50 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_create_p99_us (create p99 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_p50_us (update p50 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_update_p99_us (update p99 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_p50_us (lookup p50 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_lookup_p99_us (lookup p99 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_p50_us (select p50 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_select_p99_us (select p99 us) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_wall_s (loop wall s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_cpu_s (process CPU s) |  | 0 | - | - | too few clean pairs |  |  |  |
| oltp1 | oltp_peak_rss_mib (peak RSS MiB) |  | 0 | - | - | too few clean pairs |  |  |  |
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
| oltp1 | oltp_create_s | 1.231 | 2.293 | 1.233 |
| oltp1 | oltp_update_s | 0.3133 | 0.8588 | 0.2923 |
| oltp1 | oltp_lookup_s | 0.2074 | 0.2877 | 0.2251 |
| oltp1 | oltp_select_s | 0.07951 | 0.2224 | 0.07832 |
| oltp1 | oltp_create_p99_us | 2388 | 7079 | 2365 |
| oltp1 | oltp_update_p99_us | 215.4 | 2213 | 232.6 |
| oltp1 | oltp_lookup_p99_us | 148.2 | 193.5 | 154.1 |
| oltp1 | oltp_select_p99_us | 53.42 | 472.1 | 54.83 |
| oltp1 | oltp_peak_rss_mib | 188.3 | 415 | 188.9 |
| mixed_r1 | mix_total_ops_s | 1.341e+04 | 7146 | 1.385e+04 |
| mixed_r1 | mix_reader_p50_ms | 0.06503 | 0.04752 | 0.06307 |
| mixed_r1 | mix_reader_p99_ms | 0.2525 | 3.504 | 0.2314 |
| mixed_r1 | mix_writer_p50_ms | 0.6761 | 0.7768 | 0.6548 |
| mixed_r1 | mix_writer_p99_ms | 2.319 | 7.085 | 2.233 |
| mixed_r1 | mix_peak_rss_mib | 192.9 | 690.9 | 193.6 |
| mixed_r2 | mix_total_ops_s | 1.693e+04 | 9280 | 1.627e+04 |
| mixed_r2 | mix_reader_p50_ms | 0.06438 | 0.05094 | 0.06595 |
| mixed_r2 | mix_reader_p99_ms | 1.38 | 6.53 | 1.424 |
| mixed_r2 | mix_writer_p50_ms | 0.785 | 0.9311 | 0.8042 |
| mixed_r2 | mix_writer_p99_ms | 2.724 | 13.22 | 2.735 |
| mixed_r2 | mix_peak_rss_mib | 191.8 | 645.3 | 194.2 |
| mixed_r4 | mix_total_ops_s | 1.978e+04 | 1.554e+04 | 1.959e+04 |
| mixed_r4 | mix_reader_p50_ms | 0.07252 | 0.03623 | 0.07304 |
| mixed_r4 | mix_reader_p99_ms | 1.564 | 8.067 | 1.584 |
| mixed_r4 | mix_writer_p50_ms | 1.312 | 0.8835 | 1.291 |
| mixed_r4 | mix_writer_p99_ms | 3.275 | 21.9 | 3.217 |
| mixed_r4 | mix_peak_rss_mib | 192.6 | 368.5 | 192.6 |
| writers_w1 | wr_total_ops_s | 1610 | 1214 | 1603 |
| writers_w1 | wr_p50_ms | 0.5795 | 0.7043 | 0.5831 |
| writers_w1 | wr_p99_ms | 2.111 | 2.319 | 2.135 |
| writers_w1 | wr_peak_rss_mib | 190.1 | 657.3 | 189.5 |
| writers_w2 | wr_total_ops_s | 1549 | 1060 | 1650 |
| writers_w2 | wr_p50_ms | 1.159 | 0.8721 | 1.08 |
| writers_w2 | wr_p99_ms | 4.376 | 12.29 | 4.213 |
| writers_w2 | wr_peak_rss_mib | 187.2 | 651.3 | 188 |
| writers_w4 | wr_total_ops_s | 1456 | 1027 | 1440 |
| writers_w4 | wr_p50_ms | 2.519 | 3.521 | 2.546 |
| writers_w4 | wr_p99_ms | 5.054 | 18.62 | 5.046 |
| writers_w4 | wr_peak_rss_mib | 187.6 | 574.8 | 188.2 |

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
| mixed_r2 vs mixed_r1 | 0.7921 | 0.7701 | 0 | - | - | too few clean pairs |
| mixed_r4 vs mixed_r1 | 0.6779 | 0.4599 | 0 | - | - | too few clean pairs |
| writers_w2 vs writers_w1 | 1.039 | 1.145 | 0 | - | - | too few clean pairs |
| writers_w4 vs writers_w1 | 1.106 | 1.182 | 0 | - | - | too few clean pairs |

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

**Result: WEAK, not reportable (oltp1 oltp_create_s: 0 clean pairs, A/A 0 clean pairs; oltp1 oltp_update_s: 0 clean pairs, A/A 0 clean pairs; oltp1 oltp_lookup_s: 0 clean pairs, A/A 0 clean pairs; oltp1 oltp_select_s: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r1 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r2 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_total_ops_s: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_reader_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_reader_p99_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_writer_p50_ms: 0 clean pairs, A/A 0 clean pairs; mixed_r4 mix_writer_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w1 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w2 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_total_ops_s: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_p50_ms: 0 clean pairs, A/A 0 clean pairs; writers_w4 wr_p99_ms: 0 clean pairs, A/A 0 clean pairs).**
