<!-- REMOVE WHEN: the native go/no-go is decided and recorded in DECISIONS; fold the numbers there. -->
# Native image, phase 8: the bulk-write gap (generated 2026-10-22 14:19 by perf8/mk8.py)

Untimed laptop work (cores 12-13), NOT ab.py: directions only. Every number below is read from files in `perf8/` (`out8/`, `split-*.out`, `jvm-*.txt`, `parity-*.tsv`, `build-*.done`). Branch `native-perf8` (off `native-perf`), worktree `wt-native-perf8`.

## Images
- image `a`: full a rc=0 Finished generating 'libarcadedb' in 4m 51s.; 113.6 MB; sha256 52d217920408685d
- image `c`: full c rc=0 Finished generating 'libarcadedb' in 4m 43s.; 112.5 MB; sha256 1ec80cb7d766e7b1
- image `b`: full b rc=0 Finished generating 'libarcadedb' in 5m 23s.; 122.8 MB; sha256 5c7496cd78fd2d04
- `a`: phase 7 recipe (CE 25.4.4.1.1, -O2, -H:-VectorAPISupport) plus the phase 8 entry points. `b`: `a` plus the inlining budget flags in chain8.sh (`-H:BaseTargetSpending`, `-H:CallGraphSizeLimit`, `-H:MaximumInliningSize`, `-H:TrivialInliningSize`, `-H:MaxNodesInTrivialMethod`).
- smoke test `smoke-a.out`: no result
- smoke test `smoke-b.out`: no result
- smoke test `smoke-c.out`: no result

## Cost split of one per-row `INSERT INTO T SET id=?, grp=?, cat=?, val=?` (us per row, 100k rows, 10k-row transactions)
| step | img1 old path | image a old path | image a phase 8 path |
|---|---|---|---|
| Python: encode_params + bytes | 3.48 | 3.42 | 3.35 |
| Python+ctypes: the exec crossing (includes the Java time below) | 17.46 | 17.88 | 14.98 |
| Python: json.loads of the reply | 3.2 | 3.22 | - |
| Python: result-set object | 0.64 | 0.62 | 0.46 |
| Python: close (a crossing, or a list append) | 2.08 | 0.51 | 0.45 |
| Java: decode of the text arguments | 0.35 | 0.21 | 0.27 |
| Java: params JSON parse | 1.38 | 1.75 | 1.32 |
| Java: engine call (parse, plan, insert) | 12.29 | 11.56 | 11.34 |
| Java: reply / cursor registration | 0.6 | 0.15 | 0.15 |
| total, instrumented pass | 27.67 | 26.48 | 20.15 |
| total, plain loop as nv.py | 27.85 | 20.57 | - |

Bare crossing (image a): `arcadedb_n_tx` mark + decode 1.58 us, `arcadedb_n_rs_close` 1.12 us; Python `encode_params` alone 2.54 us.
JPype, same loop: full path 21.51 us per row; raw `database.command` per row (no wrapper) 11.14 us.

JVM (JIT) engine alone, no bridge, no Python (Probe8.java, three/four passes of 100k rows, us per row; the first pass includes JIT warm-up):
- `jvm-doc.txt`: P8J mode=doc n=100000 us/row: 8.45 3.23 2.14 2.19
- `jvm-doc.txt`: P8J mode=doc n=100000 us/row: 8.11 3.63 2.29 1.94
- `jvm-edge.txt`: P8J mode=edge n=100000 us/row: 78.17 32.86 30.23
- `jvm-sql.txt`: P8J mode=sql n=100000 us/row: 12.01 5.16 3.60 3.24
- `jvm-sql.txt`: P8J mode=sql n=100000 us/row: 12.77 5.35 3.45 3.08

Legend: `jpype` JPype; `p7` phase 7 image img1 + glue as in phase 7; `a0` image a, every phase 8 glue switch off; `a1` a0 + fast parameter encoding; `a2` a1 + arcadedb_n_cmd (cursor id as a long); `a3` a3: all glue levers on image a; `b3` image b (inlining flags), all glue levers; `a3xmn256` a3 with -Xmn256m; `a3xmn1g` a3 with -Xmn1g; `a3off` image a, insert_many per row (old path).

## Per-row INSERT, 1M rows (nv.py `sql` load), seconds
| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |
|---|---|---|---|---|---|---|---|
| jpype | 12.053 | 11.935 | 11.99 | 1.00x | - | - | - |
| p7 | 28.58 | 28.78 | 28.68 | 2.39x | 12.01 | 1.49 | 0.91 |
| a0 | 28.423 | 28.931 | 28.68 | 2.39x | 11.96 | 1.6 | 0.91 |
| a1 | 27.288 | 27.691 | 27.49 | 2.29x | 11.96 | 1.54 | 0.81 |
| a2 | 21.739 | 21.391 | 21.56 | 1.80x | 11.23 | 1.45 | 0.5 |
| a3 | 19.789 | 19.704 | 19.75 | 1.65x | 11.14 | 1.4 | 0.47 |
| b3 | 19.783 | 19.555 | 19.67 | 1.64x | 11.01 | 1.34 | 0.45 |
| a3xmn256 | 19.332 | 19.711 | 19.52 | 1.63x | 11.16 | 1.43 | 0.46 |
| a3xmn1g | 18.986 | 19.715 | 19.35 | 1.61x | 11.36 | 1.33 | 0.41 |

## Same INSERT, 10k statements per crossing (`_command_many`, experimental), seconds
| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |
|---|---|---|---|---|---|---|---|
| a3 | 12.072 | 12.562 | 12.32 | - | 12051.25 | 0.14 | 5.43 |

## `insert_many`, 1M dict rows, seconds
| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |
|---|---|---|---|---|---|---|---|
| jpype | 5.011 | 5.037 | 5.02 | 1.00x | - | - | - |
| a3off | 21.514 | 23.654 | 22.58 | 4.50x | 10.47 | 1.94 | 0.68 |
| a3 | 9.071 | 9.138 | 9.10 | 1.81x | 12498.82 | 0.13 | 4.73 |
| b3 | 8.79 | 8.879 | 8.83 | 1.76x | 12313.29 | 0.14 | 3.55 |

## Per-row CREATE EDGE FROM (SELECT) TO (SELECT) (nv.py graph), seconds for N edges
| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |
|---|---|---|---|---|---|---|---|
| jpype | 13.08 | 13.277 | 13.18 | 1.00x | - | - | - |
| p7 | 21.407 | 21.343 | 21.38 | 1.62x | 81.09 | 1.02 | 0.91 |
| a0 | 22.198 | 21.436 | 21.82 | 1.66x | 81.11 | 1.11 | 1.12 |
| a3 | 18.594 | 18.718 | 18.66 | 1.42x | 77.66 | 1.27 | 0.64 |
| b3 | 18.065 | 19.245 | 18.66 | 1.42x | 79.42 | 1.14 | 0.58 |

## Same edges, 10k statements per crossing, seconds
| config | run 1 s | run 2 s | mean s | vs JPype | Java engine us/call | Java json us | Java args+reply us |
|---|---|---|---|---|---|---|---|
| a3 | 16.192 | 16.267 | 16.23 | - | 2843.73 | 0.04 | 21.65 |

## Vector build, 100k vectors, untimed (load / build / 1,000 searches, seconds)
| run | load s | build s | search s |
|---|---|---|---|
| c-r1 | 2.81 | 178.83 | 1.534 |
| c-r2 | 2.82 | 179.17 | 1.488 |
| img1-r1 | 3.68 | 179.79 | 1.498 |
| img1-r2 | 3.73 | 176.46 | 1.442 |
| jpype-r1 | 3.08 | 107.29 | 1.376 |
| jpype-r2 | 3.10 | 109.01 | 1.423 |
- `sha-a.txt`: image sha256 52d217920408685d, img1 1088707b18853f64: bytes differ
- `sha-b.txt`: image sha256 5c7496cd78fd2d04, img1 1088707b18853f64: bytes differ
- `sha-c.txt`: image sha256 1ec80cb7d766e7b1, img1 1088707b18853f64: bytes differ

## Parity (tests/ file by file, `parity.py`, native backend)
- `parity-8a.tsv`: {'passed': 1304, 'failed': 50, 'error': 8, 'notyet': 522, 'na_jvm': 288, 'skipped': 4}
  - test_bridge_fixes.py: test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[UTC];test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[Asia/Seoul];test_to_json_list_writes_a_date_as_midnight_utc_in_any_
  - test_bulk_insert.py: test_float_array_column_to_columns
  - test_docs_examples.py: test_docs_api_access_examples
  - test_insert_columns.py: test_a_pandas_frame_and_its_nullable_columns;test_a_dtype_that_does_not_cross_natively;test_an_unsigned_value_beyond_the_signed_range;test_a_string_or_bytes_column_is_refused_not_split[abc0];test_a_st
  - test_interrupt_hygiene.py: test_a_begin_that_refuses_leaves_the_callers_transaction_alone;test_a_failing_rollback_does_not_skip_the_levels_below_it;test_a_begin_that_refuses_leaves_the_callers_transaction_alone
  - test_resultset_arrow.py: test_to_arrow_multi_batch_non_representable_int_forces_string_fallback
  - test_server.py: test_server_creation;test_server_database_operations;test_server_context_manager
  - test_server_http_endpoints.py: test_transaction_spans_requests_and_rolls_back;test_close_and_open_database_commands;test_timeseries_line_protocol_write;test_embedded_and_http_projections_agree
  - test_server_patterns.py: test_server_pattern_recommended;test_server_thread_safety;test_server_context_manager;test_pattern1_embedded_first_requires_close;test_embedded_performance_comparison;test_http_api_access_pattern
- `parity-8b.tsv`: {'passed': 1304, 'failed': 50, 'error': 8, 'notyet': 522, 'na_jvm': 288, 'skipped': 4}
  - test_bridge_fixes.py: test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[UTC];test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[Asia/Seoul];test_to_json_list_writes_a_date_as_midnight_utc_in_any_
  - test_bulk_insert.py: test_float_array_column_to_columns
  - test_docs_examples.py: test_docs_api_access_examples
  - test_insert_columns.py: test_a_pandas_frame_and_its_nullable_columns;test_a_dtype_that_does_not_cross_natively;test_an_unsigned_value_beyond_the_signed_range;test_a_string_or_bytes_column_is_refused_not_split[abc0];test_a_st
  - test_interrupt_hygiene.py: test_a_begin_that_refuses_leaves_the_callers_transaction_alone;test_a_failing_rollback_does_not_skip_the_levels_below_it;test_a_begin_that_refuses_leaves_the_callers_transaction_alone
  - test_resultset_arrow.py: test_to_arrow_multi_batch_non_representable_int_forces_string_fallback
  - test_server.py: test_server_creation;test_server_database_operations;test_server_context_manager
  - test_server_http_endpoints.py: test_transaction_spans_requests_and_rolls_back;test_close_and_open_database_commands;test_timeseries_line_protocol_write;test_embedded_and_http_projections_agree
  - test_server_patterns.py: test_server_pattern_recommended;test_server_thread_safety;test_server_context_manager;test_pattern1_embedded_first_requires_close;test_embedded_performance_comparison;test_http_api_access_pattern
- `parity-p7base.tsv`: {'passed': 1304, 'failed': 50, 'error': 8, 'notyet': 522, 'na_jvm': 288, 'skipped': 4}
  - test_bridge_fixes.py: test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[UTC];test_to_json_list_writes_a_date_as_midnight_utc_in_any_jvm_zone[Asia/Seoul];test_to_json_list_writes_a_date_as_midnight_utc_in_any_
  - test_bulk_insert.py: test_float_array_column_to_columns
  - test_docs_examples.py: test_docs_api_access_examples
  - test_insert_columns.py: test_a_pandas_frame_and_its_nullable_columns;test_a_dtype_that_does_not_cross_natively;test_an_unsigned_value_beyond_the_signed_range;test_a_string_or_bytes_column_is_refused_not_split[abc0];test_a_st
  - test_interrupt_hygiene.py: test_a_begin_that_refuses_leaves_the_callers_transaction_alone;test_a_failing_rollback_does_not_skip_the_levels_below_it;test_a_begin_that_refuses_leaves_the_callers_transaction_alone
  - test_resultset_arrow.py: test_to_arrow_multi_batch_non_representable_int_forces_string_fallback
  - test_server.py: test_server_creation;test_server_database_operations;test_server_context_manager
  - test_server_http_endpoints.py: test_transaction_spans_requests_and_rolls_back;test_close_and_open_database_commands;test_timeseries_line_protocol_write;test_embedded_and_http_projections_agree
  - test_server_patterns.py: test_server_pattern_recommended;test_server_thread_safety;test_server_context_manager;test_pattern1_embedded_first_requires_close;test_embedded_performance_comparison;test_http_api_access_pattern
