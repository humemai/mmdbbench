| cell | metric (published column?) | original ratio new/pin (verdict) | re-run ratio new/pin (verdict), n pin/new | moved |
|---|---|---|---|---|
| docs_oltp_sf0.01 | ingest documents/s [pub] | 1.21 (better) | 1.15 (better), 3/3 |  |
| docs_oltp_sf0.01 | ingest total s [pub] | 0.83 (better) | 0.87 (better), 3/3 |  |
| docs_oltp_sf0.01 | ingest s (load only) [pub] | 0.83 (better) | 0.85 (better), 3/3 |  |
| docs_oltp_sf0.01 | index s [pub] | 0.93 (same) | 0.94 (same), 3/3 |  |
| docs_oltp_sf0.01 | new-order p50 ms [pub] | 0.77 (better (sub-ms, unreliable)) | 0.87 (better (sub-ms)), 3/3 |  |
| docs_oltp_sf0.01 | new-order p99 ms [pub] | 0.84 (same) | 0.93 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.01 | payment p50 ms [pub] | 0.90 (same (sub-ms, unreliable)) | 0.91 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.01 | insert p50 ms [pub] | 0.20 (better (sub-ms, unreliable)) | 0.53 (same (sub-ms)), 3/3 | MOVED |
| docs_oltp_sf0.01 | read p50 ms [pub] | 0.97 (same (sub-ms, unreliable)) | 0.89 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.01 | update p50 ms [pub] | 1.09 (same (sub-ms, unreliable)) | 0.40 (better (sub-ms)), 3/3 | MOVED |
| docs_oltp_sf0.01 | delete p50 ms [pub] | 1.40 (same (sub-ms, unreliable)) | 1.21 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.01 | OLTP ops/s [pub] | 1.14 (same) | 1.13 (same), 3/3 |  |
| docs_oltp_sf0.01 | cold first query ms | 1.02 (same) | 0.93 (same), 3/3 |  |
| docs_oltp_sf0.01 | peak anon MiB (sampled) [pub] | 0.52 (same) | 0.62 (better), 3/3 | MOVED |
| docs_oltp_sf0.1 | ingest documents/s [pub] | 2.05 (better) | 2.08 (better), 3/3 |  |
| docs_oltp_sf0.1 | ingest total s [pub] | 0.49 (better) | 0.48 (better), 3/3 |  |
| docs_oltp_sf0.1 | ingest s (load only) [pub] | 0.46 (better) | 0.45 (better), 3/3 |  |
| docs_oltp_sf0.1 | index s [pub] | 0.93 (same) | 0.96 (same), 3/3 |  |
| docs_oltp_sf0.1 | new-order p50 ms [pub] | 1.08 (same (sub-ms, unreliable)) | 1.03 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | new-order p99 ms [pub] | 1.34 (same) | 1.62 (same), 3/3 |  |
| docs_oltp_sf0.1 | payment p50 ms [pub] | 0.86 (same (sub-ms, unreliable)) | 0.97 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | insert p50 ms [pub] | 0.51 (better (sub-ms, unreliable)) | 0.61 (better (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | read p50 ms [pub] | 1.03 (same (sub-ms, unreliable)) | 1.00 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | update p50 ms [pub] | 0.65 (better (sub-ms, unreliable)) | 0.74 (better (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | delete p50 ms [pub] | 1.07 (same (sub-ms, unreliable)) | 0.94 (same (sub-ms)), 3/3 |  |
| docs_oltp_sf0.1 | OLTP ops/s [pub] | 0.99 (same) | 1.03 (same), 3/3 |  |
| docs_oltp_sf0.1 | cold first query ms | 0.62 (same) | 0.77 (same), 3/3 |  |
| docs_oltp_sf0.1 | peak anon MiB (sampled) [pub] | 0.56 (better) | 0.63 (better), 3/3 |  |
| docs_olap_tpch1 | Q1 p50 ms [pub] | 0.15 (better) | 0.14 (better), 3/3 |  |
| docs_olap_tpch1 | Q1 p99 ms (max of 5) [pub] | 0.18 (better) | 0.15 (better), 3/3 |  |
| docs_olap_tpch1 | Q6 p50 ms [pub] | 0.29 (better) | 0.27 (better), 3/3 |  |
| docs_olap_tpch1 | top parts p50 ms [pub] | 0.26 (better) | 0.26 (better), 3/3 |  |
| docs_olap_tpch1 | ship mode p50 ms [pub] | 0.11 (better) | 0.14 (better), 3/3 |  |
| docs_olap_tpch1 | by month p50 ms [pub] | 0.15 (better) | 0.15 (better), 3/3 |  |
| docs_olap_tpch1 | cold first query ms [pub] | 0.19 (better) | 0.18 (better), 3/3 |  |
| docs_olap_tpch1 | ingest documents/s [pub] | 2.31 (better) | 2.38 (better), 3/3 |  |
| docs_olap_tpch1 | ingest total s [pub] | 0.43 (better) | 0.42 (better), 3/3 |  |
| docs_olap_tpch1 | ingest s (load only) [pub] | 0.41 (better) | 0.39 (better), 3/3 |  |
| docs_olap_tpch1 | index s [pub] | 0.93 (same) | 0.96 (same), 3/3 |  |
| docs_olap_tpch1 | peak anon MiB (sampled) [pub] | 1.17 (WORSE) | 1.16 (WORSE), 3/3 |  |
| graph_oltp_sf1 | point p50 ms [pub] | 0.93 (same (sub-ms, unreliable)) | 0.97 (same (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | point p99 ms [pub] | 1.05 (same) | 1.01 (same (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | 1-hop p50 ms [pub] | 0.85 (same (sub-ms, unreliable)) | 1.09 (same (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | 1-hop p99 ms [pub] | 1.19 (same) | 1.01 (same), 3/3 |  |
| graph_oltp_sf1 | 2-hop p50 ms [pub] | 0.72 (better (sub-ms, unreliable)) | 0.69 (better (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | 2-hop p99 ms [pub] | 0.52 (same) | 0.55 (better), 3/3 | MOVED |
| graph_oltp_sf1 | 3-hop filtered p50 ms [pub] | 0.48 (better) | 0.49 (better), 3/3 |  |
| graph_oltp_sf1 | 3-hop filtered p99 ms | 0.55 (better) | 0.58 (better), 3/3 |  |
| graph_oltp_sf1 | warm point p50 ms | 0.73 (same (sub-ms, unreliable)) | 0.82 (better (sub-ms)), 3/3 | MOVED |
| graph_oltp_sf1 | warm point p99 ms | 0.57 (same (sub-ms, unreliable)) | 0.90 (better (sub-ms)), 3/3 | MOVED |
| graph_oltp_sf1 | warm 1-hop p50 ms | 0.85 (better (sub-ms, unreliable)) | 0.87 (better (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | warm 2-hop p50 ms | 0.64 (better (sub-ms, unreliable)) | 0.65 (better (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | warm 3-hop filtered p50 ms | 0.46 (better) | 0.47 (better), 3/3 |  |
| graph_oltp_sf1 | OLTP phase total s | 0.50 (better) | 0.51 (better), 3/3 |  |
| graph_oltp_sf1 | insert p50 ms [pub] | 0.75 (better (sub-ms, unreliable)) | 0.79 (better (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | insert p99 ms | 0.86 (same) | 0.95 (same (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | update p50 ms [pub] | 0.81 (better (sub-ms, unreliable)) | 0.76 (better (sub-ms)), 3/3 |  |
| graph_oltp_sf1 | delete p50 ms [pub] | 0.81 (same (sub-ms, unreliable)) | 0.85 (better (sub-ms)), 3/3 | MOVED |
| graph_oltp_sf1 | ingest vertices+edges/s [pub] | 1.08 (same) | 1.05 (same), 3/3 |  |
| graph_oltp_sf1 | ingest total s [pub] | 0.93 (same) | 0.95 (same), 3/3 |  |
| graph_oltp_sf1 | peak anon MiB (sampled) [pub] | 0.98 (same) | 0.97 (same), 3/3 |  |
| graph_oltp_micro | point p50 ms [pub] | 0.98 (same (sub-ms, unreliable)) | 0.92 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | point p99 ms [pub] | 0.92 (same) | 1.20 (same), 3/3 |  |
| graph_oltp_micro | 1-hop p50 ms [pub] | 0.96 (same) | 1.00 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | 1-hop p99 ms [pub] | 1.11 (same) | 1.00 (same), 3/3 |  |
| graph_oltp_micro | 2-hop p50 ms [pub] | 0.86 (better) | 0.90 (same), 3/3 | MOVED |
| graph_oltp_micro | 2-hop p99 ms [pub] | 0.06 (better) | 0.16 (same), 3/3 | MOVED |
| graph_oltp_micro | 3-hop filtered p50 ms [pub] | 0.62 (better) | 0.78 (better), 3/3 |  |
| graph_oltp_micro | 3-hop filtered p99 ms | 0.75 (same) | 0.67 (better), 3/3 | MOVED |
| graph_oltp_micro | warm point p50 ms | 0.74 (better (sub-ms, unreliable)) | 1.20 (same (sub-ms)), 3/3 | MOVED |
| graph_oltp_micro | warm point p99 ms | 0.86 (same (sub-ms, unreliable)) | 1.32 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | warm 1-hop p50 ms | 0.95 (same (sub-ms, unreliable)) | 1.25 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | warm 2-hop p50 ms | 0.59 (better (sub-ms, unreliable)) | 0.76 (same (sub-ms)), 3/3 | MOVED |
| graph_oltp_micro | warm 3-hop filtered p50 ms | 0.52 (better) | 0.46 (better), 3/3 |  |
| graph_oltp_micro | OLTP phase total s | 0.76 (better) | 0.77 (better), 3/3 |  |
| graph_oltp_micro | insert p50 ms [pub] | 0.92 (same (sub-ms, unreliable)) | 0.70 (better (sub-ms)), 3/3 | MOVED |
| graph_oltp_micro | insert p99 ms | 0.85 (same) | 1.04 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | update p50 ms [pub] | 0.74 (same (sub-ms, unreliable)) | 1.03 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | delete p50 ms [pub] | 0.79 (same (sub-ms, unreliable)) | 1.04 (same (sub-ms)), 3/3 |  |
| graph_oltp_micro | ingest vertices+edges/s [pub] | 0.97 (same) | 1.04 (same), 3/3 |  |
| graph_oltp_micro | ingest total s [pub] | 1.03 (same) | 0.97 (same), 3/3 |  |
| graph_oltp_micro | peak anon MiB (sampled) [pub] | 0.50 (better) | 0.62 (better), 3/3 |  |
| graph_olap_sf1_gav | average friend age p50 ms [pub] | 0.41 (better) | 0.40 (better), 3/3 |  |
| graph_olap_sf1_gav | average friend age p99 ms [pub] | 0.68 (same) | 0.60 (better), 3/3 | MOVED |
| graph_olap_sf1_gav | friends in same city p50 ms [pub] | 0.32 (better) | 0.34 (better), 3/3 |  |
| graph_olap_sf1_gav | friends in same city p99 ms [pub] | 0.27 (better) | 0.23 (better), 3/3 |  |
| graph_olap_sf1_gav | most friends p50 ms [pub] | 0.63 (same) | 1.06 (same), 3/3 |  |
| graph_olap_sf1_gav | most friends p99 ms [pub] | 0.56 (better) | 0.69 (better), 3/3 |  |
| graph_olap_sf1_gav | degree distribution p50 ms | 0.74 (better) | 0.72 (better), 3/3 |  |
| graph_olap_sf1_gav | triangle count p50 ms | 0.03 (better) | 0.03 (better), 3/3 |  |
| graph_olap_sf1_gav | cold first query ms | 1.12 (same) | 0.98 (same), 3/3 |  |
| graph_olap_sf1_gav | ingest vertices+edges/s [pub] | 1.00 (same) | 1.01 (same), 3/3 |  |
| graph_olap_sf1_gav | ingest total s [pub] | 1.00 (same) | 0.99 (same), 3/3 |  |
| graph_olap_sf1_gav | view build s | 1.00 (same) | 1.00 (same), 3/3 |  |
| graph_olap_sf1_gav | peak anon MiB (sampled) [pub] | 1.00 (same) | 1.00 (same), 3/3 |  |
| graph_olap_sf1_nogav | average friend age p50 ms [pub] | 0.75 (better) | 0.67 (better), 3/3 |  |
| graph_olap_sf1_nogav | average friend age p99 ms [pub] | 0.86 (same) | 0.74 (better), 3/3 | MOVED |
| graph_olap_sf1_nogav | friends in same city p50 ms [pub] | 0.72 (better) | 0.67 (better), 3/3 |  |
| graph_olap_sf1_nogav | friends in same city p99 ms [pub] | 0.57 (same) | 0.63 (same), 3/3 |  |
| graph_olap_sf1_nogav | most friends p50 ms [pub] | 0.79 (same) | 0.68 (better), 3/3 | MOVED |
| graph_olap_sf1_nogav | most friends p99 ms [pub] | 0.82 (same) | 0.77 (better), 3/3 | MOVED |
| graph_olap_sf1_nogav | degree distribution p50 ms | 0.68 (better) | 0.62 (better), 3/3 |  |
| graph_olap_sf1_nogav | triangle count p50 ms | 0.73 (better) | 0.79 (better), 3/3 |  |
| graph_olap_sf1_nogav | cold first query ms | 1.11 (same) | 1.14 (WORSE), 3/3 | MOVED |
| graph_olap_sf1_nogav | ingest vertices+edges/s [pub] | 0.95 (same) | 1.06 (same), 3/3 |  |
| graph_olap_sf1_nogav | ingest total s [pub] | 1.05 (same) | 0.95 (same), 3/3 |  |
| graph_olap_sf1_nogav | peak anon MiB (sampled) [pub] | 0.98 (same) | 0.99 (same), 3/3 |  |
| ts_native_ts100 | newest reading p50 ms [pub] | 0.05 (better) | 0.05 (better (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | newest reading p99 ms [pub] | 0.64 (better) | 0.70 (better (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | 12h aggregate p50 ms [pub] | 1.05 (same) | 1.41 (WORSE (n=1, no spread)), 1/1 | MOVED |
| ts_native_ts100 | 12h aggregate p99 ms [pub] | 0.62 (same) | 2.07 (WORSE (n=1, no spread)), 1/1 | MOVED |
| ts_native_ts100 | per-host hourly p50 ms | 0.90 (same) | 0.88 (better (n=1, no spread)), 1/1 | MOVED |
| ts_native_ts100 | high-usage p50 ms | 0.99 (same) | 0.96 (same (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | grouped, ordered, limited p50 ms | 0.98 (same) | 1.21 (WORSE (n=1, no spread)), 1/1 | MOVED |
| ts_native_ts100 | cold first query ms | 0.94 (same) | 1.16 (WORSE (n=1, no spread)), 1/1 | MOVED |
| ts_native_ts100 | ingest points/s | 0.95 (same) | 1.08 (same (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | ingest total s | 1.05 (same) | 0.92 (same (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | ingest s (load only) | 1.05 (same) | 0.92 (same (n=1, no spread)), 1/1 |  |
| ts_native_ts100 | peak anon MiB (sampled) [pub] | 1.01 (same) | 0.98 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | ingest+index vectors/s [pub] | 0.95 (same) | 1.01 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | ingest+index total s [pub] | 1.06 (same) | 0.99 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | ingest s | 0.98 (same) | 0.93 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | index s | 1.06 (same) | 1.00 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | lane search p50 ms (one pass, cold) [pub] | 1.08 (same (sub-ms, unreliable)) | 0.99 (same (sub-ms) (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | lane search p99 ms (one pass, cold) [pub] | 0.97 (same) | 0.75 (better (n=1, no spread)), 1/1 | MOVED |
| dense_fp32_tiny | recall@10 | 1.00 (same) | 1.00 (same (n=1, no spread)), 1/1 |  |
| dense_fp32_tiny | peak anon MiB (sampled) [pub] | 1.01 (same) | 0.99 (same (n=1, no spread)), 1/1 |  |
| dense_int8_tiny | ingest+index vectors/s [pub] | 1.02 (same) | 0.98 (same), 3/3 |  |
| dense_int8_tiny | ingest+index total s [pub] | 0.98 (same) | 1.02 (same), 3/3 |  |
| dense_int8_tiny | ingest s | 0.81 (better) | 0.88 (better), 3/3 |  |
| dense_int8_tiny | index s | 1.03 (same) | 1.03 (same), 3/3 |  |
| dense_int8_tiny | lane search p50 ms (one pass, cold) [pub] | 0.95 (same (sub-ms, unreliable)) | 1.02 (same (sub-ms)), 3/3 |  |
| dense_int8_tiny | lane search p99 ms (one pass, cold) [pub] | 0.81 (same) | 0.98 (same), 3/3 |  |
| dense_int8_tiny | recall@10 | 1.00 (same) | 1.00 (same), 3/3 |  |
| dense_int8_tiny | peak anon MiB (sampled) [pub] | 1.04 (same) | 1.02 (same), 3/3 |  |
| sparse_int8_tiny | cold p50 ms [pub] | 1.04 (same) | 0.92 (same), 3/3 |  |
| sparse_int8_tiny | cold p99 ms [pub] | 1.11 (same) | 0.85 (same), 3/3 |  |
| sparse_int8_tiny | warm p50 ms [pub] | 0.98 (same) | 0.91 (same), 3/3 |  |
| sparse_int8_tiny | warm p99 ms [pub] | 0.89 (same) | 1.00 (same), 3/3 |  |
| sparse_int8_tiny | recall@10 (warm) | 1.00 (same) | 1.00 (same), 3/3 |  |
| sparse_int8_tiny | ingest+index vectors/s [pub] | 1.01 (same) | 1.00 (same), 3/3 |  |
| sparse_int8_tiny | ingest+index total s [pub] | 0.99 (same) | 1.00 (same), 3/3 |  |
| sparse_int8_tiny | peak anon MiB (sampled) [pub] | 0.95 (same) | 0.98 (same), 3/3 |  |
| sparse_fp32_tiny | cold p50 ms [pub] | 0.90 (same) | 0.81 (better), 3/3 | MOVED |
| sparse_fp32_tiny | cold p99 ms [pub] | 0.83 (same) | 0.62 (better), 3/3 | MOVED |
| sparse_fp32_tiny | warm p50 ms [pub] | 0.86 (same) | 0.84 (better), 3/3 | MOVED |
| sparse_fp32_tiny | warm p99 ms [pub] | 0.77 (same) | 0.88 (better), 3/3 | MOVED |
| sparse_fp32_tiny | recall@10 (warm) | 1.00 (same) | 1.00 (same), 3/3 |  |
| sparse_fp32_tiny | ingest+index vectors/s [pub] | 1.01 (same) | 0.98 (same), 3/3 |  |
| sparse_fp32_tiny | ingest+index total s [pub] | 0.99 (same) | 1.02 (same), 3/3 |  |
| sparse_fp32_tiny | peak anon MiB (sampled) [pub] | 0.98 (same) | 0.98 (same), 3/3 |  |
| e2_hybrid_50k | transaction p50 ms [pub] | 1.14 (same) | 1.05 (same), 3/3 |  |
| e2_hybrid_50k | transaction p99 ms [pub] | 1.07 (same) | 1.07 (same), 3/3 |  |
| e2_hybrid_50k | retrieval p50 ms [pub] | 1.11 (same) | 1.09 (same), 3/3 |  |
| e2_hybrid_50k | graph-filtered search p50 ms [pub] | 1.16 (same) | 1.35 (WORSE), 3/3 | MOVED |
| e2_hybrid_50k | retrieval recall@10 | 1.02 (same) | 1.00 (same), 3/3 |  |
| e2_hybrid_50k | filtered recall@10 | 1.00 (same) | 1.00 (same), 3/3 |  |
| e2_hybrid_50k | ingest+index vertices+edges/s [pub] | 1.03 (same) | 1.31 (better), 3/3 | MOVED |
| e2_hybrid_50k | ingest+index total s [pub] | 0.97 (same) | 0.77 (better), 3/3 | MOVED |
| e2_hybrid_50k | ingest s | 1.01 (same) | 0.98 (same), 3/3 |  |
| e2_hybrid_50k | index s | 0.97 (same) | 0.72 (better), 3/3 | MOVED |
| e2_hybrid_50k | peak anon MiB (sampled) [pub] | 1.22 (WORSE) | 0.78 (same), 3/3 | MOVED |

## Verdicts that changed

- docs_oltp_sf0.01: insert p50 ms [published column]: 0.20 (better (sub-ms, unreliable)) -> 0.53 (same (sub-ms))
- docs_oltp_sf0.01: update p50 ms [published column]: 1.09 (same (sub-ms, unreliable)) -> 0.40 (better (sub-ms))
- docs_oltp_sf0.01: peak anon MiB (sampled) [published column]: 0.52 (same) -> 0.62 (better)
- graph_oltp_sf1: 2-hop p99 ms [published column]: 0.52 (same) -> 0.55 (better)
- graph_oltp_sf1: warm point p50 ms: 0.73 (same (sub-ms, unreliable)) -> 0.82 (better (sub-ms))
- graph_oltp_sf1: warm point p99 ms: 0.57 (same (sub-ms, unreliable)) -> 0.90 (better (sub-ms))
- graph_oltp_sf1: delete p50 ms [published column]: 0.81 (same (sub-ms, unreliable)) -> 0.85 (better (sub-ms))
- graph_oltp_micro: 2-hop p50 ms [published column]: 0.86 (better) -> 0.90 (same)
- graph_oltp_micro: 2-hop p99 ms [published column]: 0.06 (better) -> 0.16 (same)
- graph_oltp_micro: 3-hop filtered p99 ms: 0.75 (same) -> 0.67 (better)
- graph_oltp_micro: warm point p50 ms: 0.74 (better (sub-ms, unreliable)) -> 1.20 (same (sub-ms))
- graph_oltp_micro: warm 2-hop p50 ms: 0.59 (better (sub-ms, unreliable)) -> 0.76 (same (sub-ms))
- graph_oltp_micro: insert p50 ms [published column]: 0.92 (same (sub-ms, unreliable)) -> 0.70 (better (sub-ms))
- graph_olap_sf1_gav: average friend age p99 ms [published column]: 0.68 (same) -> 0.60 (better)
- graph_olap_sf1_nogav: average friend age p99 ms [published column]: 0.86 (same) -> 0.74 (better)
- graph_olap_sf1_nogav: most friends p50 ms [published column]: 0.79 (same) -> 0.68 (better)
- graph_olap_sf1_nogav: most friends p99 ms [published column]: 0.82 (same) -> 0.77 (better)
- graph_olap_sf1_nogav: cold first query ms: 1.11 (same) -> 1.14 (WORSE)
- ts_native_ts100: 12h aggregate p50 ms [published column]: 1.05 (same) -> 1.41 (WORSE (n=1, no spread))
- ts_native_ts100: 12h aggregate p99 ms [published column]: 0.62 (same) -> 2.07 (WORSE (n=1, no spread))
- ts_native_ts100: per-host hourly p50 ms: 0.90 (same) -> 0.88 (better (n=1, no spread))
- ts_native_ts100: grouped, ordered, limited p50 ms: 0.98 (same) -> 1.21 (WORSE (n=1, no spread))
- ts_native_ts100: cold first query ms: 0.94 (same) -> 1.16 (WORSE (n=1, no spread))
- dense_fp32_tiny: lane search p99 ms (one pass, cold) [published column]: 0.97 (same) -> 0.75 (better (n=1, no spread))
- sparse_fp32_tiny: cold p50 ms [published column]: 0.90 (same) -> 0.81 (better)
- sparse_fp32_tiny: cold p99 ms [published column]: 0.83 (same) -> 0.62 (better)
- sparse_fp32_tiny: warm p50 ms [published column]: 0.86 (same) -> 0.84 (better)
- sparse_fp32_tiny: warm p99 ms [published column]: 0.77 (same) -> 0.88 (better)
- e2_hybrid_50k: graph-filtered search p50 ms [published column]: 1.16 (same) -> 1.35 (WORSE)
- e2_hybrid_50k: ingest+index vertices+edges/s [published column]: 1.03 (same) -> 1.31 (better)
- e2_hybrid_50k: ingest+index total s [published column]: 0.97 (same) -> 0.77 (better)
- e2_hybrid_50k: index s: 0.97 (same) -> 0.72 (better)
- e2_hybrid_50k: peak anon MiB (sampled) [published column]: 1.22 (WORSE) -> 0.78 (same)

## docs_olap_tpch1: disturbed (tag rerun, 16:00-16:12Z page landing) vs rerun2, new/pin per pair

- Q1 p50 ms: disturbed 0.13, 0.14, 0.13 | rerun2 0.15, 0.14, 0.14
- Q1 p99 ms (max of 5): disturbed 0.14, 0.16, 0.14 | rerun2 0.16, 0.15, 0.15
- Q6 p50 ms: disturbed 0.30, 0.27, 0.26 | rerun2 0.27, 0.26, 0.27
- top parts p50 ms: disturbed 0.27, 0.26, 0.27 | rerun2 0.25, 0.26, 0.26
- ship mode p50 ms: disturbed 0.14, 0.10, 0.15 | rerun2 0.15, 0.14, 0.14
- by month p50 ms: disturbed 0.19, 0.15, 0.16 | rerun2 0.16, 0.15, 0.18
- cold first query ms: disturbed 0.20, 0.18, 0.18 | rerun2 0.20, 0.19, 0.18
- ingest documents/s: disturbed 2.32, 2.20, 2.38 | rerun2 2.38, 2.31, 2.39
- ingest total s: disturbed 0.43, 0.46, 0.42 | rerun2 0.42, 0.43, 0.42
- ingest s (load only): disturbed 0.40, 0.43, 0.39 | rerun2 0.39, 0.41, 0.39
- index s: disturbed 0.96, 0.97, 0.93 | rerun2 0.98, 0.89, 0.92
- peak anon MiB (sampled): disturbed 1.17, 1.16, 1.15 | rerun2 1.16, 1.17, 1.15
