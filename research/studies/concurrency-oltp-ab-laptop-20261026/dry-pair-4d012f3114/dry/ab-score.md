# ab.py score: native wheel vs JVM wheel, concurrent and OLTP workloads (arcadedb 26.11.1.dev0, e60a748617)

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
| oltp1 | oltp_create_s | 1.334 | 2.843 | 1.348 |
| oltp1 | oltp_update_s | 0.3502 | 0.9958 | 0.3675 |
| oltp1 | oltp_lookup_s | 0.1557 | 0.2996 | 0.1605 |
| oltp1 | oltp_select_s | 0.1139 | 0.262 | 0.1168 |
| oltp1 | oltp_create_p99_us | 2402 | 8330 | 2556 |
| oltp1 | oltp_update_p99_us | 264.2 | 2620 | 301 |
| oltp1 | oltp_lookup_p99_us | 109.6 | 268.2 | 114.6 |
| oltp1 | oltp_select_p99_us | 81.42 | 469.5 | 84.64 |
| oltp1 | oltp_peak_rss_mib | 177 | 405.2 | 176.8 |
| mixed_r1 | mix_total_ops_s | 1.599e+04 | 6370 | 1.539e+04 |
| mixed_r1 | mix_reader_p50_ms | 0.04461 | 0.05835 | 0.04672 |
| mixed_r1 | mix_reader_p99_ms | 0.2792 | 3.398 | 0.2837 |
| mixed_r1 | mix_writer_p50_ms | 0.7163 | 0.9368 | 0.7374 |
| mixed_r1 | mix_writer_p99_ms | 2.562 | 8.512 | 2.51 |
| mixed_r1 | mix_peak_rss_mib | 182.6 | 691.1 | 183.6 |
| mixed_r2 | mix_total_ops_s | 1.789e+04 | 9609 | 1.788e+04 |
| mixed_r2 | mix_reader_p50_ms | 0.05161 | 0.04574 | 0.0512 |
| mixed_r2 | mix_reader_p99_ms | 1.268 | 6.308 | 1.245 |
| mixed_r2 | mix_writer_p50_ms | 0.8299 | 1.062 | 0.8604 |
| mixed_r2 | mix_writer_p99_ms | 2.642 | 15.78 | 2.702 |
| mixed_r2 | mix_peak_rss_mib | 183.6 | 394.5 | 182.4 |
| mixed_r4 | mix_total_ops_s | 2.114e+04 | 1.329e+04 | 2.111e+04 |
| mixed_r4 | mix_reader_p50_ms | 0.0679 | 0.04433 | 0.06839 |
| mixed_r4 | mix_reader_p99_ms | 1.562 | 10.13 | 1.521 |
| mixed_r4 | mix_writer_p50_ms | 1.287 | 1.462 | 1.271 |
| mixed_r4 | mix_writer_p99_ms | 3.296 | 24.42 | 3.322 |
| mixed_r4 | mix_peak_rss_mib | 181.8 | 584.7 | 183.3 |
| writers_w1 | wr_total_ops_s | 1433 | 1294 | 1439 |
| writers_w1 | wr_p50_ms | 0.6531 | 0.6041 | 0.6459 |
| writers_w1 | wr_p99_ms | 2.418 | 3.652 | 2.392 |
| writers_w1 | wr_peak_rss_mib | 177.8 | 657.3 | 177.9 |
| writers_w2 | wr_total_ops_s | 1504 | 860 | 1502 |
| writers_w2 | wr_p50_ms | 1.229 | 1.797 | 1.235 |
| writers_w2 | wr_p99_ms | 3.357 | 14.68 | 3.33 |
| writers_w2 | wr_peak_rss_mib | 178.2 | 640.3 | 178 |
| writers_w4 | wr_total_ops_s | 1306 | 858.3 | 1302 |
| writers_w4 | wr_p50_ms | 2.825 | 3.841 | 2.82 |
| writers_w4 | wr_p99_ms | 5.534 | 29.15 | 5.569 |
| writers_w4 | wr_peak_rss_mib | 180.1 | 686.4 | 180.1 |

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
| writers_w2 | wr_retried | 1 [1] | 6 [6] | 0 [0] |
| writers_w2 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w2 | wr_errors | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_retried | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_errors | 0 [0] | 0 [0] | 0 [0] |

## Scaling (reported, not gating): cost growth = ops/s at 1 thread divided by ops/s at N threads, per arm and round (lower scales better)

| pair | median native A | median JVM B | clean pairs | native / JVM | 95% CI | verdict |
|---|---|---|---|---|---|---|
| mixed_r2 vs mixed_r1 | 0.8941 | 0.663 | 0 | - | - | too few clean pairs |
| mixed_r4 vs mixed_r1 | 0.7565 | 0.4794 | 0 | - | - | too few clean pairs |
| writers_w2 vs writers_w1 | 0.9528 | 1.504 | 0 | - | - | too few clean pairs |
| writers_w4 vs writers_w1 | 1.097 | 1.507 | 0 | - | - | too few clean pairs |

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
