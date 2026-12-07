# ab.py score: native wheel vs JVM wheel, concurrent and OLTP workloads (arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457)

JVM max heap in every kept JVM run: [15544] MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh).

ab.py --noise, ABBA, round 0 dropped. **Ratio = native / JVM; < 1 means native is better (faster, lower latency, smaller), > 1 means the JVM wheel is better.** Rate figures (ops/s) enter as cost per op, so the same reading holds. gate = the figure feeds the stop rule. A/A = Z vs A (the native arm twice).

| workload | figure | gate | clean pairs | native / JVM | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status |
|---|---|---|---|---|---|---|---|---|---|
| oltp1 | oltp_create_s (create total s (20k ops)) | yes | 11 | 1.626 | [1.600, 1.745] | JVM better | 11 | 1.002 [0.995, 1.007] | ok |
| oltp1 | oltp_update_s (update total s (20k ops)) | yes | 11 | 1.252 | [1.193, 1.276] | JVM better | 11 | 0.987 [0.965, 1.017] | ok |
| oltp1 | oltp_lookup_s (lookup total s (20k ops)) | yes | 11 | 1.267 | [1.165, 1.315] | JVM better | 11 | 0.992 [0.979, 1.004] | ok |
| oltp1 | oltp_select_s (select total s (20k ops)) | yes | 11 | 1.104 | [1.080, 1.123] | JVM better | 11 | 0.999 [0.981, 1.019] | ok |
| oltp1 | oltp_create_2h_s (create last 10k s) |  | 11 | 2.614 | [2.445, 2.776] | JVM better |  |  |  |
| oltp1 | oltp_update_2h_s (update last 10k s) |  | 11 | 1.948 | [1.909, 2.066] | JVM better |  |  |  |
| oltp1 | oltp_lookup_2h_s (lookup last 10k s) |  | 11 | 1.756 | [1.650, 1.781] | JVM better |  |  |  |
| oltp1 | oltp_select_2h_s (select last 10k s) |  | 11 | 1.537 | [1.489, 1.566] | JVM better |  |  |  |
| oltp1 | oltp_create_p50_us (create p50 us) |  | 11 | 2.087 | [1.961, 2.130] | JVM better |  |  |  |
| oltp1 | oltp_create_p99_us (create p99 us) |  | 11 | 2.534 | [2.392, 2.958] | JVM better |  |  |  |
| oltp1 | oltp_update_p50_us (update p50 us) |  | 11 | 1.290 | [1.248, 1.365] | JVM better |  |  |  |
| oltp1 | oltp_update_p99_us (update p99 us) |  | 11 | 0.484 | [0.460, 6.562] | no difference |  |  |  |
| oltp1 | oltp_lookup_p50_us (lookup p50 us) |  | 11 | 1.412 | [1.404, 1.425] | JVM better |  |  |  |
| oltp1 | oltp_lookup_p99_us (lookup p99 us) |  | 11 | 0.776 | [0.770, 0.798] | native better |  |  |  |
| oltp1 | oltp_select_p50_us (select p50 us) |  | 11 | 1.226 | [1.189, 1.247] | JVM better |  |  |  |
| oltp1 | oltp_select_p99_us (select p99 us) |  | 11 | 0.526 | [0.515, 0.533] | native better |  |  |  |
| oltp1 | oltp_wall_s (loop wall s) |  | 11 | 1.480 | [1.454, 1.557] | JVM better |  |  |  |
| oltp1 | oltp_cpu_s (process CPU s) |  | 11 | 0.880 | [0.868, 0.903] | native better |  |  |  |
| oltp1 | oltp_peak_rss_mib (peak RSS MiB) |  | 11 | 0.261 | [0.223, 0.265] | native better |  |  |  |
| mixed_r1 | mix_total_ops_s (total ops/s) | yes | 12 | 1.214 | [1.181, 1.229] | JVM better | 13 | 0.999 [0.998, 1.003] | ok |
| mixed_r1 | mix_reader_p50_ms (reader p50 ms) | yes | 12 | 1.144 | [1.121, 1.161] | JVM better | 13 | 1.000 [0.999, 1.007] | ok |
| mixed_r1 | mix_reader_p99_ms (reader p99 ms) | yes | 12 | 1.227 | [1.212, 1.237] | JVM better | 13 | 0.994 [0.988, 0.997] | ok |
| mixed_r1 | mix_writer_p50_ms (writer p50 ms) | yes | 12 | 2.551 | [2.503, 2.639] | JVM better | 13 | 1.000 [1.000, 1.004] | ok |
| mixed_r1 | mix_writer_p99_ms (writer p99 ms) | yes | 12 | 2.736 | [1.813, 3.313] | JVM better | 13 | 0.998 [0.994, 1.002] | ok |
| mixed_r1 | mix_reader_ops_s (reader ops/s) |  | 12 | 1.120 | [1.086, 1.142] | JVM better |  |  |  |
| mixed_r1 | mix_writer_tx_s (writer tx/s) |  | 12 | 2.362 | [2.323, 2.437] | JVM better |  |  |  |
| mixed_r1 | mix_cpu_us_per_op (process CPU us/op) |  | 12 | 1.172 | [1.135, 1.183] | JVM better |  |  |  |
| mixed_r1 | mix_peak_rss_mib (peak RSS MiB) |  | 12 | 0.218 | [0.212, 0.238] | native better |  |  |  |
| mixed_r2 | mix_total_ops_s (total ops/s) | yes | 12 | 1.193 | [1.170, 1.204] | JVM better | 13 | 1.004 [0.997, 1.006] | ok |
| mixed_r2 | mix_reader_p50_ms (reader p50 ms) | yes | 12 | 1.055 | [1.026, 1.066] | JVM better | 13 | 1.001 [0.993, 1.006] | ok |
| mixed_r2 | mix_reader_p99_ms (reader p99 ms) | yes | 12 | 1.886 | [1.827, 1.916] | JVM better | 13 | 0.999 [0.994, 1.008] | ok |
| mixed_r2 | mix_writer_p50_ms (writer p50 ms) | yes | 12 | 1.834 | [1.814, 1.846] | JVM better | 13 | 1.002 [0.999, 1.009] | ok |
| mixed_r2 | mix_writer_p99_ms (writer p99 ms) | yes | 12 | 1.021 | [0.955, 1.048] | no difference | 13 | 0.999 [0.994, 1.010] | ok |
| mixed_r2 | mix_reader_ops_s (reader ops/s) |  | 12 | 1.159 | [1.136, 1.171] | JVM better |  |  |  |
| mixed_r2 | mix_writer_tx_s (writer tx/s) |  | 12 | 1.800 | [1.767, 1.818] | JVM better |  |  |  |
| mixed_r2 | mix_cpu_us_per_op (process CPU us/op) |  | 12 | 1.167 | [1.146, 1.178] | JVM better |  |  |  |
| mixed_r2 | mix_peak_rss_mib (peak RSS MiB) |  | 12 | 0.274 | [0.261, 0.281] | native better |  |  |  |
| mixed_r4 | mix_total_ops_s (total ops/s) | yes | 12 | 1.087 | [1.066, 1.104] | JVM better | 12 | 1.003 [0.998, 1.007] | ok |
| mixed_r4 | mix_reader_p50_ms (reader p50 ms) | yes | 12 | 1.037 | [1.023, 1.047] | JVM better | 12 | 1.002 [1.000, 1.004] | ok |
| mixed_r4 | mix_reader_p99_ms (reader p99 ms) | yes | 12 | 1.528 | [1.517, 1.550] | JVM better | 12 | 1.003 [0.995, 1.010] | ok |
| mixed_r4 | mix_writer_p50_ms (writer p50 ms) | yes | 12 | 1.622 | [1.611, 1.631] | JVM better | 12 | 1.002 [0.999, 1.007] | ok |
| mixed_r4 | mix_writer_p99_ms (writer p99 ms) | yes | 12 | 0.664 | [0.653, 0.783] | native better | 12 | 0.998 [0.993, 1.011] | ok |
| mixed_r4 | mix_reader_ops_s (reader ops/s) |  | 12 | 1.077 | [1.055, 1.094] | JVM better |  |  |  |
| mixed_r4 | mix_writer_tx_s (writer tx/s) |  | 12 | 1.414 | [1.394, 1.443] | JVM better |  |  |  |
| mixed_r4 | mix_cpu_us_per_op (process CPU us/op) |  | 12 | 1.104 | [1.086, 1.120] | JVM better |  |  |  |
| mixed_r4 | mix_peak_rss_mib (peak RSS MiB) |  | 12 | 0.272 | [0.250, 0.307] | native better |  |  |  |
| writers_w1 | wr_total_ops_s (total ops/s) | yes | 14 | 3.391 | [3.284, 3.446] | JVM better | 13 | 1.000 [0.997, 1.003] | ok |
| writers_w1 | wr_p50_ms (tx p50 ms) | yes | 14 | 3.180 | [3.166, 3.221] | JVM better | 13 | 1.001 [0.999, 1.002] | ok |
| writers_w1 | wr_p99_ms (tx p99 ms) | yes | 14 | 11.608 | [11.358, 11.989] | JVM better | 13 | 0.999 [0.997, 1.002] | ok |
| writers_w1 | wr_cpu_us_per_op (process CPU us/op) |  | 14 | 2.539 | [2.462, 2.598] | JVM better |  |  |  |
| writers_w1 | wr_peak_rss_mib (peak RSS MiB) |  | 14 | 0.193 | [0.183, 0.220] | native better |  |  |  |
| writers_w2 | wr_total_ops_s (total ops/s) | yes | 12 | 2.526 | [2.490, 2.550] | JVM better | 12 | 1.001 [0.997, 1.003] | ok |
| writers_w2 | wr_p50_ms (tx p50 ms) | yes | 12 | 2.725 | [2.703, 2.737] | JVM better | 12 | 1.000 [0.998, 1.001] | ok |
| writers_w2 | wr_p99_ms (tx p99 ms) | yes | 12 | 1.293 | [1.278, 1.303] | JVM better | 12 | 1.001 [0.999, 1.003] | ok |
| writers_w2 | wr_cpu_us_per_op (process CPU us/op) |  | 12 | 2.228 | [2.188, 2.266] | JVM better |  |  |  |
| writers_w2 | wr_peak_rss_mib (peak RSS MiB) |  | 12 | 0.199 | [0.189, 0.208] | native better |  |  |  |
| writers_w4 | wr_total_ops_s (total ops/s) | yes | 12 | 2.177 | [2.125, 2.210] | JVM better | 12 | 1.005 [0.998, 1.006] | ok |
| writers_w4 | wr_p50_ms (tx p50 ms) | yes | 12 | 2.080 | [2.064, 2.095] | JVM better | 12 | 1.005 [0.999, 1.008] | ok |
| writers_w4 | wr_p99_ms (tx p99 ms) | yes | 12 | 2.188 | [2.023, 2.632] | JVM better | 12 | 1.006 [0.997, 1.009] | ok |
| writers_w4 | wr_cpu_us_per_op (process CPU us/op) |  | 12 | 1.915 | [1.895, 1.976] | JVM better |  |  |  |
| writers_w4 | wr_peak_rss_mib (peak RSS MiB) |  | 12 | 0.202 | [0.192, 0.209] | native better |  |  |  |

## Medians per arm (rounds >= 1, runs with CHECK ok)

| workload | figure | native A | JVM B | native Z |
|---|---|---|---|---|
| oltp1 | oltp_create_s | 10.29 | 6.348 | 10.28 |
| oltp1 | oltp_update_s | 2.577 | 2.091 | 2.56 |
| oltp1 | oltp_lookup_s | 0.6863 | 0.5375 | 0.6807 |
| oltp1 | oltp_select_s | 0.7469 | 0.6821 | 0.7511 |
| oltp1 | oltp_create_p99_us | 3118 | 1272 | 3120 |
| oltp1 | oltp_update_p99_us | 161.2 | 330.7 | 153.8 |
| oltp1 | oltp_lookup_p99_us | 46.83 | 59.95 | 46.84 |
| oltp1 | oltp_select_p99_us | 48.67 | 93.83 | 48.26 |
| oltp1 | oltp_peak_rss_mib | 393.8 | 1505 | 394.1 |
| mixed_r1 | mix_total_ops_s | 2.371e+04 | 2.877e+04 | 2.373e+04 |
| mixed_r1 | mix_reader_p50_ms | 0.02689 | 0.02344 | 0.02689 |
| mixed_r1 | mix_reader_p99_ms | 0.1401 | 0.1145 | 0.1392 |
| mixed_r1 | mix_writer_p50_ms | 0.4905 | 0.1922 | 0.4908 |
| mixed_r1 | mix_writer_p99_ms | 3.429 | 1.323 | 3.422 |
| mixed_r1 | mix_peak_rss_mib | 406.2 | 1842 | 405.8 |
| mixed_r2 | mix_total_ops_s | 2.703e+04 | 3.216e+04 | 2.705e+04 |
| mixed_r2 | mix_reader_p50_ms | 0.03294 | 0.03148 | 0.03297 |
| mixed_r2 | mix_reader_p99_ms | 0.8461 | 0.4547 | 0.8448 |
| mixed_r2 | mix_writer_p50_ms | 0.554 | 0.302 | 0.5552 |
| mixed_r2 | mix_writer_p99_ms | 3.524 | 3.497 | 3.537 |
| mixed_r2 | mix_peak_rss_mib | 405.6 | 1504 | 405.9 |
| mixed_r4 | mix_total_ops_s | 3.188e+04 | 3.46e+04 | 3.179e+04 |
| mixed_r4 | mix_reader_p50_ms | 0.04447 | 0.04259 | 0.04457 |
| mixed_r4 | mix_reader_p99_ms | 1.023 | 0.6662 | 1.027 |
| mixed_r4 | mix_writer_p50_ms | 0.8913 | 0.5478 | 0.8938 |
| mixed_r4 | mix_writer_p99_ms | 4.068 | 6.102 | 4.063 |
| mixed_r4 | mix_peak_rss_mib | 406.4 | 1505 | 406.1 |
| writers_w1 | wr_total_ops_s | 1892 | 6416 | 1891 |
| writers_w1 | wr_p50_ms | 0.4546 | 0.1428 | 0.455 |
| writers_w1 | wr_p99_ms | 3.426 | 0.2951 | 3.426 |
| writers_w1 | wr_peak_rss_mib | 391.9 | 2020 | 392.2 |
| writers_w2 | wr_total_ops_s | 1975 | 5017 | 1975 |
| writers_w2 | wr_p50_ms | 0.8641 | 0.3163 | 0.8631 |
| writers_w2 | wr_p99_ms | 4.248 | 3.276 | 4.248 |
| writers_w2 | wr_peak_rss_mib | 390.5 | 1985 | 390.2 |
| writers_w4 | wr_total_ops_s | 1766 | 3846 | 1761 |
| writers_w4 | wr_p50_ms | 1.922 | 0.9257 | 1.925 |
| writers_w4 | wr_p99_ms | 5.88 | 2.576 | 5.911 |
| writers_w4 | wr_peak_rss_mib | 389.3 | 1899 | 388.9 |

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
| writers_w2 | wr_retried | 0 [1] | 41.5 [75] | 0 [2] |
| writers_w2 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w2 | wr_errors | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_retried | 0 [0] | 2 [6] | 0 [0] |
| writers_w4 | wr_failed_tx | 0 [0] | 0 [0] | 0 [0] |
| writers_w4 | wr_errors | 0 [0] | 0 [0] | 0 [0] |

## Scaling (reported, not gating): cost growth = ops/s at 1 thread divided by ops/s at N threads, per arm and round (lower scales better)

| pair | median native A | median JVM B | clean pairs | native / JVM | 95% CI | verdict |
|---|---|---|---|---|---|---|
| mixed_r2 vs mixed_r1 | 0.8747 | 0.88 | 12 | 0.999 | [0.961, 1.014] | no difference |
| mixed_r4 vs mixed_r1 | 0.7426 | 0.8236 | 12 | 0.900 | [0.889, 0.914] | native better |
| writers_w2 vs writers_w1 | 0.9584 | 1.274 | 12 | 0.745 | [0.719, 0.777] | native better |
| writers_w4 vs writers_w1 | 1.072 | 1.623 | 12 | 0.664 | [0.612, 0.676] | native better |

## What the study decides (generated from the rows above; only figures with status ok count; WEAK rows are not reportable)

| row | workload | gating figures: JVM better / no difference / native better / weak | reading |
|---|---|---|---|
| single-thread OLTP | oltp1 | 4 / 0 / 0 / 0 | JVM wheel better |
| concurrent: 1 writer + N readers | mixed_r1 | 5 / 0 / 0 / 0 | JVM wheel better |
| concurrent: 1 writer + N readers | mixed_r2 | 4 / 1 / 0 / 0 | JVM wheel better (and no difference elsewhere) |
| concurrent: 1 writer + N readers | mixed_r4 | 4 / 0 / 1 / 0 | split: mix_total_ops_s JVM better; mix_reader_p50_ms JVM better; mix_reader_p99_ms JVM better; mix_writer_p50_ms JVM better; mix_writer_p99_ms native better |
| concurrent: N parallel writers | writers_w1 | 3 / 0 / 0 / 0 | JVM wheel better |
| concurrent: N parallel writers | writers_w2 | 3 / 0 / 0 / 0 | JVM wheel better |
| concurrent: N parallel writers | writers_w4 | 3 / 0 / 0 / 0 | JVM wheel better |

**Result: ok (every gating figure has >= 10 clean pairs, a decided or narrow CI and a clean A/A, no COLLISION, one JVM heap).**
