### Per-operation wall (microseconds per operation, untimed main pass; JVM = main wheel, native = dev1 image)

| operation | JVM us/op | native us/op | native / JVM |
|---|---|---|---|
| insert_many, 1M docs with a 32-float vector (ingest_docs) | 12.0 | 40.1 | 3.34 |
| insert_many, 50k docs with a 128-float vector (ingest_vectors) | 20.5 | 110.6 | 5.41 |
| graph_batch, vertices + edges (ingest_graph) | 6.9 | 10.0 | 1.45 |
| lookup_by_key | 20.1 | 49.6 | 2.47 |
| SELECT WHERE id = ? .first() | 17.5 | 33.7 | 1.93 |
| index range scan returning 1000 rows (per query) | 2350.1 | 4252.0 | 1.81 |
| Cypher 2-hop count (per query) | 116.5 | 52.5 | 0.45 |
| Cypher 2-hop rows (per query) | 85.5 | 57.5 | 0.67 |
| vectorNeighbors res form (per query) | 1015.3 | 1555.1 | 1.53 |
| vectorNeighbors expand form (per query) | 945.4 | 1519.7 | 1.61 |

mixed (jvm): 2582932 operations in 60.0 s = 43048 ops/s; counts {'reader_cypher': 1012745, 'reader_point': 1012742, 'writer_tx': 26545, 'writer_rows': 530900}

mixed (native): 2145560 operations in 60.0 s = 35759 ops/s; counts {'reader_cypher': 893462, 'reader_point': 893460, 'writer_tx': 17078, 'writer_rows': 341560}

first_search_graph_build (jvm): wall 7.39 s, process cpu 45.0 s (engine work; Vector API on the JVM, scalar on native)

first_search_graph_build (native): wall 12.11 s, process cpu 67.8 s (engine work; Vector API on the JVM, scalar on native)

### JVM wheel: where the calling (Python-driven) thread's CPU goes (async-profiler ctimer, 10 ms)

| workload | samples | engine | java glue | JNI / JVM runtime (libjvm) | lock / futex / GIL handoff | Python cyclic GC | JPype C++ | JVM library | CPython (interpreter, malloc, json, rest) |
|---|---|---|---|---|---|---|---|---|---|
| ingest_docs | 1355 | 53.6% | 0.7% | 1.3% | 0.0% | 14.5% | 0.2% | 1.2% | 28.5% |
| ingest_graph | 405 | 80.7% | 1.7% | 1.5% | 0.5% | 0.0% | 0.0% | 3.5% | 12.1% |
| ingest_vectors | 189 | 57.1% | 1.1% | 5.3% | 0.0% | 4.8% | 1.1% | 8.5% | 22.2% |
| lookups | 982 | 46.3% | 5.4% | 10.7% | 1.0% | 0.1% | 5.2% | 2.5% | 28.7% |
| cypher_2hop | 124 | 68.5% | 1.6% | 4.8% | 0.8% | 0.0% | 2.4% | 12.9% | 8.9% |
| vector_search | 660 | 85.9% | 0.6% | 3.2% | 0.0% | 0.0% | 0.6% | 2.6% | 7.1% |
| mixed | 13066 | 45.5% | 0.5% | 7.6% | 17.7% | 0.0% | 4.7% | 0.7% | 23.3% |
| coldstart | 75 | 49.3% | 0.0% | 16.0% | 1.3% | 0.0% | 0.0% | 33.3% | 0.0% |

### Native wheel: arcadedb_n_diag split of exec/cmd calls (share of phase wall; single-threaded phases only; 'reply' also holds the engine work of lazy result sets)

| workload / phase | calls | args | json parse | engine | reply | python + ctypes + JSON decode residual |
|---|---|---|---|---|---|---|
| lookups / lookup_by_key | 100000 | 0.4% | 1.2% | 44.2% | 12.1% | 42.1% |
| lookups / sql_by_id_first | 100000 | 0.5% | 1.5% | 36.9% | 16.6% | 44.5% |
| lookups / index_range_1000_rows | 2000 | 0.0% | 0.0% | 0.9% | 21.6% | 77.5% |
| cypher_2hop / cypher_2hop_count | 2500 | 0.5% | 0.9% | 10.7% | 60.6% | 27.2% |
| cypher_2hop / cypher_2hop_rows | 2500 | 0.5% | 0.8% | 10.2% | 59.7% | 28.8% |
| vector_search / vector_neighbors_res | 2500 | 0.0% | 0.1% | 0.5% | 92.9% | 6.5% |
| vector_search / vector_neighbors_expand | 2500 | 0.0% | 0.1% | 89.6% | 3.6% | 6.6% |

### GC (pause total / phase wall, main pass)

| workload | JVM | native |
|---|---|---|
| ingest_docs | 4.0% (81 pauses, max 32 ms) | 15.6% (324 pauses, max 69 ms) |
| ingest_graph | 10.1% (52 pauses, max 49 ms) | 25.8% (50 pauses, max 253 ms) |
| ingest_vectors | 2.7% (43 pauses, max 17 ms) | 5.5% (73 pauses, max 77 ms) |
| lookups | 1.8% (58 pauses, max 10 ms) | 2.7% (481 pauses, max 29 ms) |
| cypher_2hop | 4.5% (19 pauses, max 7 ms) | 5.9% (4 pauses, max 10 ms) |
| vector_search | 1.1% (19 pauses, max 12 ms) | 1.7% (16 pauses, max 34 ms) |
| mixed | 0.8% (287 pauses, max 16 ms) | 11.6% (2109 pauses, max 20 ms) |
| coldstart | 5.0% (15 pauses, max 13 ms) | 0.0% (0 pauses, max 0 ms) |
