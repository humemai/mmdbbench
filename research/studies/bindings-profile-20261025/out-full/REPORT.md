# bindings-profile report (UNTIMED: directions only, no speed claim)

Source dir: out-full

Wheels:
```
88ace8b0953eb4dcaa6eb8f565449ef1798dd9050ef51fb64916f0b3411ae600  $BUILD_SCRATCH/wheel-main-78e97b1cff/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6  $BUILD_SCRATCH/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
```

## ingest_docs

### jvm (size full, status ok, wall 12.39 s in phases, gen 3.57 s, peak RSS 1641 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.332 | 0.620 | 0 | 1.87 |
| insert_many | 12.018 | 20.200 | 1000000 | 1.68 |
| verify | 0.038 | 0.160 | 0 | 4.18 |

GC: 61 young, 10 full, pause total 0.484 s = 3.9% of phase wall, max pause 31.8 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| python-jpype | 879 | 34.5% | 565 | 41.7% |
| engine | 802 | 31.5% | 726 | 53.6% |
| jit | 333 | 13.1% | 0 | 0.0% |
| other | 309 | 12.1% | 31 | 2.3% |
| gc | 194 | 7.6% | 0 | 0.0% |
| jvm-lib | 23 | 0.9% | 23 | 1.7% |
| java-glue | 10 | 0.4% | 10 | 0.7% |

Top leaf frames, engine: java/util/HashMap.getNode (44); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (28); java/util/concurrent/ConcurrentHashMap.get (26); com/arcadedb/engine/PageId.hashCode (24); java/util/HashMap.putVal (23); com/arcadedb/utility/RidHashSet.<init> (21)

Top leaf frames, java-glue: com/arcadedb/python/DocumentBatcher.insertManyJson (4); com/arcadedb/python/FloatVectors.check (2); jint_disjoint_arraycopy (2); com/arcadedb/python/DocumentBatcher.fill (1); java/util/HashMap$Node.getValue (1)

Top leaf frames, python-jpype: list_traverse (122); _PyObject_Malloc (67); _PyEval_EvalFrameDefault (37); PyArray_DiscoverDTypeAndShape_Recursive (34); visit_reachable (27); visit_decref (19)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 12.420 | 85.1% |
| numpy | 0.948 | 6.5% |
| json | 0.680 | 4.7% |
| other | 0.310 | 2.1% |
| jpype-boundary(incl. Java time) | 0.210 | 1.4% |
| jpype-python | 0.024 | 0.2% |

Top functions by tottime: core.py:800(_insert_many_chunk) 5.029s/100; core.py:616(commit) 4.722s/110; type_conversion.py:690(json_bulk_dumps) 1.156s/100; type_conversion.py:751(split_float_vectors) 0.800s/100; <built-in method numpy.array> 0.793s/100; encoder.py:205(iterencode) 0.679s/100; core.py:424(command) 0.338s/8; core.py:2313(create) 0.219s/1

### native (size full, status ok, wall 40.20 s in phases, gen 3.46 s, peak RSS 1097 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.094 | 0.000 | 0 | 0.00 |
| insert_many | 40.102 | 41.100 | 1000000 | 1.02 |
| verify | 0.004 | 0.010 | 0 | 2.34 |

GC: 299 young, 25 full, pause total 6.276 s = 15.6% of phase wall, max pause 68.8 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 8 | 0.094 | 0.0% | 0.0% | 99.4% | 0.0% | 0.6% |
| verify | 1 | 0.004 | 0.0% | 0.0% | 97.3% | 0.3% | 2.3% |

Native Java sampler (safepoint-biased, 2214 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 2158 | 97.5% |
| jvm-lib | 56 | 2.5% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (2157); sun.nio.ch.UnixFileDispatcherImpl.force0 (22); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (18); java.io.FileDescriptor.sync0 (14); java.io.RandomAccessFile.open0 (1); sun.nio.fs.UnixNativeDispatcher.unlink0 (1); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_timedwait (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 41.531 | 68.8% |
| json | 10.942 | 18.1% |
| other | 7.858 | 13.0% |
| ctypes-boundary(incl. native time) | 0.002 | 0.0% |

Top functions by tottime: lib.py:233(call) 25.717s/356; type_conversion.py:642(_json_bulk_check) 14.454s/33000000; encoder.py:205(iterencode) 10.937s/100; <built-in method builtins.isinstance> 5.888s/102000871; <built-in method math.isfinite> 1.617s/32000000; type_conversion.py:675(json_bulk_dumps) 1.246s/100; <method 'isascii' of 'str' objects> 0.145s/2000000; <method 'values' of 'dict' objects> 0.097s/1000000


## ingest_graph

### jvm (size full, status ok, wall 5.17 s in phases, gen 0.36 s, peak RSS 1029 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.285 | 0.660 | 0 | 2.32 |
| graph_batch | 4.842 | 15.510 | 700000 | 3.20 |
| verify | 0.040 | 0.210 | 0 | 5.31 |

GC: 30 young, 11 full, pause total 0.515 s = 10.0% of phase wall, max pause 48.8 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 532 | 30.9% | 0 | 0.0% |
| engine | 426 | 24.7% | 327 | 80.7% |
| other | 381 | 22.1% | 2 | 0.5% |
| gc | 233 | 13.5% | 0 | 0.0% |
| python-jpype | 91 | 5.3% | 48 | 11.9% |
| jvm-lib | 51 | 3.0% | 21 | 5.2% |
| java-glue | 7 | 0.4% | 7 | 1.7% |
| jpype-refqueue | 1 | 0.1% | 0 | 0.0% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (29); com/arcadedb/graph/GraphBatch.mergeSort (10); java/util/concurrent/ConcurrentHashMap.get (8); com/arcadedb/database/TransactionIndexContext$ComparableKey.compareTo (8); com/arcadedb/graph/GraphBatch.createEdgeRecordsBulk (8); com/arcadedb/database/DatabaseContext.getContextIfExists (7)

Top leaf frames, java-glue: com/arcadedb/python/EdgeBatcher.newEdges (2); com/arcadedb/python/VertexBatcher.createVerticesJson (2); java/util/ArrayList.add (1); java/lang/String.<init> (1); java/lang/String.split (1)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (25); PyObject_GenericGetAttr (2); __memcpy_avx_unaligned_erms (2); _PyObject_Malloc (2); _random_Random_getrandbits (2); _Py_dict_lookup (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 5.059 | 93.9% |
| jpype-boundary(incl. Java time) | 0.212 | 3.9% |
| other | 0.064 | 1.2% |
| json | 0.035 | 0.7% |
| jpype-python | 0.016 | 0.3% |

Top functions by tottime: graph_batch.py:238(_create_vertices_json_bulk) 1.952s/1; graph_batch.py:471(close) 1.233s/1; graph_batch.py:333(new_edges) 1.136s/5; core.py:424(command) 0.302s/5; core.py:2313(create) 0.241s/1; <built-in method _jpype.startup> 0.165s/1; core.py:1228(close) 0.077s/2; <built-in method _jpype._getClass> 0.047s/39

### native (size full, status ok, wall 7.09 s in phases, gen 0.27 s, peak RSS 533 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.060 | 0.010 | 0 | 0.17 |
| graph_batch | 7.022 | 7.220 | 700000 | 1.03 |
| verify | 0.004 | 0.010 | 0 | 2.27 |

GC: 47 young, 3 full, pause total 1.831 s = 25.8% of phase wall, max pause 253.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 5 | 0.060 | 0.0% | 0.0% | 99.5% | 0.0% | 0.5% |
| verify | 2 | 0.004 | 0.1% | 0.0% | 96.6% | 0.4% | 3.0% |

Native Java sampler (safepoint-biased, 518 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 498 | 96.1% |
| jvm-lib | 20 | 3.9% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (498); sun.nio.ch.UnixFileDispatcherImpl.force0 (11); java.io.FileDescriptor.sync0 (6); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (2); java.io.UnixFileSystem.getBooleanAttributes0 (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 7.416 | 96.2% |
| other | 0.239 | 3.1% |
| json | 0.053 | 0.7% |
| ctypes-boundary(incl. native time) | 0.001 | 0.0% |

Top functions by tottime: lib.py:233(call) 6.698s/81; codec.py:72(_prep) 0.246s/600314; extras.py:288(new_edges) 0.168s/5; extras.py:263(_rid_text) 0.152s/1000000; lib.py:294(cmd) 0.060s/5; codec.py:80(<genexpr>) 0.060s/600314; <built-in method builtins.all> 0.054s/200072; <built-in method builtins.isinstance> 0.049s/400594


## ingest_vectors

### jvm (size full, status ok, wall 8.75 s in phases, gen 0.58 s, peak RSS 816 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.337 | 0.710 | 0 | 2.11 |
| insert_many | 1.023 | 3.000 | 50000 | 2.93 |
| first_search_graph_build | 7.388 | 44.990 | 1 | 6.09 |

GC: 24 young, 11 full, pause total 0.230 s = 2.6% of phase wall, max pause 17.3 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| engine | 4354 | 86.2% | 108 | 57.1% |
| jit | 270 | 5.3% | 0 | 0.0% |
| other | 247 | 4.9% | 8 | 4.2% |
| python-jpype | 87 | 1.7% | 45 | 23.8% |
| gc | 65 | 1.3% | 0 | 0.0% |
| jvm-lib | 26 | 0.5% | 26 | 13.8% |
| java-glue | 2 | 0.0% | 2 | 1.1% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (26); __syscall_cancel_arch_end (5); com/arcadedb/database/TransactionIndexContext$ComparableKey.compareTo (5); com/arcadedb/engine/LocalBucket.isNewPageOfAnotherTransaction (3); com/arcadedb/database/Binary.checkForAllocation (3); com/arcadedb/index/vector/LSMVectorIndex.putBatch (3)

Top leaf frames, java-glue: com/arcadedb/python/DocumentBatcher.insertManyJson (2)

Top leaf frames, python-jpype: list_traverse (9); _PyObject_Malloc (6); PyArray_DiscoverDTypeAndShape_Recursive (5); DOUBLE_setitem (4); PyArray_Pack (3); PyFloat_FromDouble (3)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 8.841 | 95.1% |
| jpype-boundary(incl. Java time) | 0.243 | 2.6% |
| numpy | 0.156 | 1.7% |
| other | 0.034 | 0.4% |
| jpype-python | 0.017 | 0.2% |
| json | 0.006 | 0.1% |

Top functions by tottime: results.py:412(_to_list_typed) 7.292s/1; core.py:800(_insert_many_chunk) 0.614s/5; core.py:424(command) 0.321s/4; core.py:2313(create) 0.235s/1; core.py:616(commit) 0.196s/10; <built-in method _jpype.startup> 0.161s/1; <built-in method numpy.array> 0.151s/5; <built-in method _jpype._getClass> 0.082s/63

### native (size full, status ok, wall 17.69 s in phases, gen 0.36 s, peak RSS 554 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.049 | 0.020 | 0 | 0.41 |
| insert_many | 5.529 | 5.550 | 50000 | 1.00 |
| first_search_graph_build | 12.109 | 67.770 | 1 | 5.60 |

GC: 70 young, 3 full, pause total 0.969 s = 5.5% of phase wall, max pause 77.2 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 4 | 0.049 | 0.0% | 0.0% | 99.1% | 0.0% | 0.8% |
| first_search_graph_build | 1 | 12.109 | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% |

Native Java sampler (safepoint-biased, 6865 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 6853 | 99.8% |
| jvm-lib | 12 | 0.2% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (6852); java.io.FileDescriptor.sync0 (5); sun.nio.ch.UnixFileDispatcherImpl.force0 (5); java.io.UnixFileSystem.delete0 (1); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (1); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_timedwait (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 18.412 | 83.6% |
| json | 2.105 | 9.6% |
| other | 1.498 | 6.8% |
| ctypes-boundary(incl. native time) | 0.000 | 0.0% |
| numpy | 0.000 | 0.0% |

Top functions by tottime: lib.py:245(call_bin) 12.619s/1; lib.py:233(call) 2.907s/46; type_conversion.py:642(_json_bulk_check) 2.791s/6450000; encoder.py:205(iterencode) 2.105s/7; <built-in method builtins.isinstance> 1.121s/19500196; <built-in method math.isfinite> 0.327s/6400000; lib.py:294(cmd) 0.049s/4; <method 'encode' of 'str' objects> 0.039s/34


## lookups

### jvm (size full, status ok, wall 9.93 s in phases, gen 0.00 s, peak RSS 1193 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 1.464 | 4.420 | 40000 | 3.02 |
| lookup_by_key | 2.013 | 2.400 | 100000 | 1.19 |
| sql_by_id_first | 1.749 | 1.760 | 100000 | 1.01 |
| index_range_1000_rows | 4.700 | 6.490 | 2000 | 1.38 |

GC: 32 young, 13 full, pause total 0.171 s = 1.7% of phase wall, max pause 10.3 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| python-jpype | 470 | 29.7% | 434 | 44.2% |
| engine | 457 | 28.9% | 455 | 46.3% |
| other | 266 | 16.8% | 8 | 0.8% |
| jit | 256 | 16.2% | 0 | 0.0% |
| java-glue | 53 | 3.4% | 53 | 5.4% |
| gc | 48 | 3.0% | 0 | 0.0% |
| jvm-lib | 32 | 2.0% | 32 | 3.3% |

Top leaf frames, engine: com/arcadedb/index/lsm/LSMTreeIndexAbstract.compareKey (31); com/arcadedb/index/lsm/LSMTreeIndexCursor.fetchNext (28); java/util/HashMap.getNode (22); java/util/HashMap.putVal (16); com/arcadedb/engine/PageId.hashCode (15); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (15)

Top leaf frames, java-glue: java/lang/AbstractStringBuilder.append (13); com/arcadedb/python/TypedRows.nextRows (7); jdk/internal/math/DoubleToDecimal.toChars (4); java/util/Arrays.copyOf (3); jbyte_disjoint_arraycopy (3); jdk/internal/math/DoubleToDecimal.toChars1 (2)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (100); _PyEval_EvalFrameDefault (48); _PyObject_Malloc (22); scan_once_unicode (16); PyDict_SetDefault (13); scanstring_unicode (11)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 10.070 | 78.8% |
| json | 1.341 | 10.5% |
| other | 1.090 | 8.5% |
| jpype-boundary(incl. Java time) | 0.223 | 1.7% |
| jpype-python | 0.052 | 0.4% |

Top functions by tottime: results.py:412(_to_list_typed) 3.242s/2000; core.py:130(_through_bridge) 1.927s/122000; core.py:1289(lookup_by_key) 1.378s/120000; decoder.py:344(raw_decode) 1.321s/4000; graph.py:108(get_raw) 0.693s/200000; profile_workloads.py:233(lookups) 0.515s/1; results.py:1197(get_raw) 0.465s/200000; results.py:45(hook) 0.323s/2000000

### native (size full, status ok, wall 18.89 s in phases, gen 0.00 s, peak RSS 464 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 2.058 | 2.070 | 40000 | 1.01 |
| lookup_by_key | 4.963 | 4.960 | 100000 | 1.00 |
| sql_by_id_first | 3.368 | 3.380 | 100000 | 1.00 |
| index_range_1000_rows | 8.504 | 8.510 | 2000 | 1.00 |

GC: 479 young, 2 full, pause total 0.511 s = 2.7% of phase wall, max pause 28.7 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 40000 | 2.058 | 1.2% | 1.0% | 48.7% | 13.1% | 35.9% |
| lookup_by_key | 100000 | 4.963 | 0.4% | 1.2% | 44.2% | 12.1% | 42.1% |
| sql_by_id_first | 100000 | 3.368 | 0.5% | 1.5% | 36.9% | 16.6% | 44.5% |
| index_range_1000_rows | 2000 | 8.504 | 0.0% | 0.0% | 0.9% | 21.6% | 77.5% |

Native Java sampler (safepoint-biased, 1262 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 1260 | 99.8% |
| jvm-lib | 2 | 0.2% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (1260); sun.nio.ch.UnixFileDispatcherImpl.pread0 (2)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 18.535 | 72.6% |
| json | 3.842 | 15.0% |
| other | 2.581 | 10.1% |
| numpy | 0.305 | 1.2% |
| ctypes-boundary(incl. native time) | 0.273 | 1.1% |

Top functions by tottime: lib.py:245(call_bin) 9.431s/242000; lib.py:233(call) 5.023s/2010; decoder.py:344(raw_decode) 2.146s/244010; database.py:465(_exec) 0.656s/242000; codec.py:187(hook) 0.482s/720000; profile_workloads.py:233(lookups) 0.465s/1; __init__.py:299(loads) 0.382s/244010; <method 'get' of 'dict' objects> 0.374s/4212032


## cypher_2hop

### jvm (size full, status ok, wall 0.95 s in phases, gen 0.00 s, peak RSS 276 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.449 | 1.260 | 500 | 2.81 |
| cypher_2hop_count | 0.291 | 1.240 | 2500 | 4.26 |
| cypher_2hop_rows | 0.214 | 0.870 | 2500 | 4.07 |

GC: 14 young, 3 full, pause total 0.041 s = 4.3% of phase wall, max pause 7.2 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 282 | 68.1% | 0 | 0.0% |
| engine | 85 | 20.5% | 85 | 68.5% |
| jvm-lib | 21 | 5.1% | 21 | 16.9% |
| python-jpype | 21 | 5.1% | 14 | 11.3% |
| other | 2 | 0.5% | 2 | 1.6% |
| java-glue | 2 | 0.5% | 2 | 1.6% |
| gc | 1 | 0.2% | 0 | 0.0% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (25); /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (2); _int_malloc (2); java/nio/ByteBuffer.wrap (2); com/arcadedb/database/Binary.getByte (2); com/arcadedb/query/opencypher/executor/steps/MatchRelationshipStep.getBoundTargetRID (1)

Top leaf frames, java-glue: java/lang/reflect/Array.newInstance (1); com/arcadedb/python/TypedRows.appendRow (1)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (2); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/_jpype.so (1); _Py_hashtable_get_entry_generic (1); _PyEvalFramePushAndInit.llvm.5958943866085481370 (1); pthread_mutex_lock@@GLIBC_2.2.5 (1); dict_dealloc (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 1.141 | 78.4% |
| jpype-boundary(incl. Java time) | 0.209 | 14.4% |
| other | 0.052 | 3.5% |
| json | 0.035 | 2.4% |
| jpype-python | 0.018 | 1.2% |

Top functions by tottime: results.py:412(_to_list_typed) 0.482s/5500; core.py:130(_through_bridge) 0.418s/5500; core.py:2321(open) 0.184s/1; <built-in method _jpype.startup> 0.165s/1; <built-in method _jpype._getClass> 0.044s/35; core.py:1228(close) 0.027s/2; __init__.py:299(loads) 0.011s/5500; decoder.py:344(raw_decode) 0.011s/5500

### native (size full, status ok, wall 0.32 s in phases, gen 0.00 s, peak RSS 151 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.049 | 0.050 | 500 | 1.02 |
| cypher_2hop_count | 0.131 | 0.130 | 2500 | 0.99 |
| cypher_2hop_rows | 0.144 | 0.140 | 2500 | 0.97 |

GC: 4 young, 0 full, pause total 0.019 s = 5.9% of phase wall, max pause 9.7 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 500 | 0.049 | 0.4% | 0.7% | 21.3% | 60.0% | 17.6% |
| cypher_2hop_count | 2500 | 0.131 | 0.5% | 0.9% | 10.7% | 60.6% | 27.2% |
| cypher_2hop_rows | 2500 | 0.144 | 0.5% | 0.8% | 10.2% | 59.7% | 28.8% |

Native Java sampler (safepoint-biased, 24 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 24 | 100.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (23); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.349 | 75.9% |
| json | 0.056 | 12.1% |
| other | 0.051 | 11.1% |
| ctypes-boundary(incl. native time) | 0.004 | 0.9% |

Top functions by tottime: lib.py:245(call_bin) 0.271s/5500; database.py:465(_exec) 0.014s/5500; codec.py:88(encode_params) 0.013s/5500; decoder.py:344(raw_decode) 0.013s/5508; lib.py:233(call) 0.009s/8; __init__.py:299(loads) 0.008s/5508; encoder.py:205(iterencode) 0.008s/5500; database.py:249(_drain_dicts) 0.007s/5500


## vector_search

### jvm (size full, status ok, wall 6.21 s in phases, gen 0.06 s, peak RSS 466 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 1.309 | 3.460 | 500 | 2.64 |
| vector_neighbors_res | 2.538 | 3.330 | 2500 | 1.31 |
| vector_neighbors_expand | 2.364 | 2.780 | 2500 | 1.18 |

GC: 13 young, 4 full, pause total 0.065 s = 1.1% of phase wall, max pause 11.8 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| engine | 568 | 54.6% | 567 | 85.9% |
| jit | 193 | 18.5% | 0 | 0.0% |
| other | 180 | 17.3% | 6 | 0.9% |
| python-jpype | 64 | 6.1% | 58 | 8.8% |
| jvm-lib | 25 | 2.4% | 25 | 3.8% |
| gc | 7 | 0.7% | 0 | 0.0% |
| java-glue | 4 | 0.4% | 4 | 0.6% |

Top leaf frames, engine: jdk/incubator/vector/FloatVector.fromArray0Template (142); jdk/incubator/vector/FloatVector.lanewiseTemplate (59); com/arcadedb/index/vector/VectorCache.get (57); com/arcadedb/schema/LocalSchema.getTypeByBucketId (54); jdk/incubator/vector/FloatVector.reduceLanesTemplate (51); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (21)

Top leaf frames, java-glue: java/lang/Integer.toString (1); jdk/internal/math/ToDecimal.special (1); java/util/HashSet.toArray (1); java/util/Arrays.copyOf (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (13); _PyEval_EvalFrameDefault (7); _PyObject_Malloc (5); PyFloat_FromDouble (5); dict_get (3); list_dealloc (2)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 6.509 | 91.6% |
| jpype-boundary(incl. Java time) | 0.212 | 3.0% |
| other | 0.202 | 2.8% |
| json | 0.162 | 2.3% |
| jpype-python | 0.019 | 0.3% |

Top functions by tottime: results.py:412(_to_list_typed) 3.309s/5500; core.py:397(query) 2.449s/5500; core.py:2321(open) 0.247s/1; results.py:45(hook) 0.232s/223000; <built-in method _jpype.startup> 0.157s/1; decoder.py:344(raw_decode) 0.126s/5500; type_conversion.py:222(convert_java_to_python) 0.081s/165000; <method 'tolist' of 'memoryview' objects> 0.066s/55000

### native (size full, status ok, wall 9.18 s in phases, gen 0.07 s, peak RSS 272 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 1.489 | 1.500 | 500 | 1.01 |
| vector_neighbors_res | 3.888 | 3.890 | 2500 | 1.00 |
| vector_neighbors_expand | 3.799 | 3.800 | 2500 | 1.00 |

GC: 15 young, 1 full, pause total 0.157 s = 1.7% of phase wall, max pause 33.5 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 500 | 1.489 | 0.0% | 0.1% | 1.4% | 93.4% | 5.1% |
| vector_neighbors_res | 2500 | 3.888 | 0.0% | 0.1% | 0.5% | 92.9% | 6.5% |
| vector_neighbors_expand | 2500 | 3.799 | 0.0% | 0.1% | 89.6% | 3.6% | 6.6% |

Native Java sampler (safepoint-biased, 796 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 795 | 99.9% |
| jvm-lib | 1 | 0.1% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (795); sun.nio.ch.UnixFileDispatcherImpl.pread0 (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 8.578 | 94.1% |
| json | 0.218 | 2.4% |
| numpy | 0.164 | 1.8% |
| other | 0.134 | 1.5% |
| ctypes-boundary(incl. native time) | 0.017 | 0.2% |

Top functions by tottime: lib.py:245(call_bin) 8.212s/5500; codec.py:187(hook) 0.162s/283500; decoder.py:344(raw_decode) 0.148s/5508; <method 'tolist' of 'numpy.ndarray' objects> 0.146s/110000; codec.py:167(_hook) 0.065s/173500; <method 'get' of 'dict' objects> 0.042s/468024; <built-in method builtins.len> 0.033s/473031; codec.py:88(encode_params) 0.023s/5500


## mixed

### jvm (size full, status ok, wall 60.00 s in phases, gen 0.00 s, peak RSS 1075 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 60.001 | 157.400 | 2582932 | 2.62 |

GC: 275 young, 9 full, pause total 0.498 s = 0.8% of phase wall, max pause 15.6 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| python-jpype | 6994 | 44.3% | 6816 | 52.2% |
| engine | 6556 | 41.5% | 5940 | 45.5% |
| other | 981 | 6.2% | 49 | 0.4% |
| jit | 816 | 5.2% | 0 | 0.0% |
| jvm-lib | 200 | 1.3% | 200 | 1.5% |
| gc | 194 | 1.2% | 0 | 0.0% |
| java-glue | 61 | 0.4% | 61 | 0.5% |

Top leaf frames, engine: jlong_disjoint_arraycopy (387); com/arcadedb/engine/PageId.hashCode (295); com/arcadedb/index/lsm/LSMTreeIndexAbstract.compareKey (291); java/util/HashMap.getNode (247); java/lang/ThreadLocal.get (180); java/util/HashMap.putVal (110)

Top leaf frames, java-glue: com/arcadedb/python/TypedRows.nextRows (9); com/arcadedb/python/DbCalls.queryPositional (6); java/util/HashMap.resize (6); com/arcadedb/python/DbCalls.named (6); com/arcadedb/python/TypedRows.appendRow (4); java/lang/AbstractStringBuilder.append (4)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (1049); __syscall_cancel_arch_end (913); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (888); pthread_cond_signal@@GLIBC_2.3.2 (606); __lll_lock_wake (270); _PyObject_Malloc (245)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 47.595 | 79.3% |
| other | 8.289 | 13.8% |
| json | 4.098 | 6.8% |
| jpype-boundary(incl. Java time) | 0.003 | 0.0% |
| jpype-python | 0.001 | 0.0% |

Top functions by tottime: core.py:130(_through_bridge) 20.638s/1880013; results.py:412(_to_list_typed) 19.423s/940007; profile_workloads.py:344(reader) 3.014s/1; results.py:1052(first) 2.277s/940006; core.py:397(query) 2.061s/1880013; __init__.py:299(loads) 1.460s/940007; decoder.py:333(decode) 0.961s/940007; decoder.py:285(__init__) 0.892s/940007

### native (size full, status ok, wall 60.00 s in phases, gen 0.00 s, peak RSS 260 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 60.001 | 157.170 | 2145560 | 2.62 |

GC: 2047 young, 62 full, pause total 6.969 s = 11.6% of phase wall, max pause 19.6 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| mixed_window | 2127831 | 60.001 | 1.3% | 2.7% | 84.1% | 72.7% | -60.9% |

Native Java sampler (safepoint-biased, 10033 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 9794 | 97.6% |
| jvm-lib | 239 | 2.4% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (9789); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (222); sun.nio.ch.UnixFileDispatcherImpl.force0 (9); sun.nio.ch.UnixFileDispatcherImpl.size0 (4); com.oracle.svm.core.posix.headers.Pthread.pthread_mutex_lock (3); java.io.UnixFileSystem.delete0 (1); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (1); java.io.FileDescriptor.sync0 (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 40.746 | 67.9% |
| other | 9.515 | 15.9% |
| json | 9.017 | 15.0% |
| ctypes-boundary(incl. native time) | 0.721 | 1.2% |

Top functions by tottime: lib.py:245(call_bin) 29.369s/1039914; database.py:465(_exec) 2.698s/1039914; codec.py:88(encode_params) 2.174s/1039914; profile_workloads.py:344(reader) 1.670s/1; decoder.py:344(raw_decode) 1.634s/1039914; __init__.py:299(loads) 1.541s/1039914; encoder.py:205(iterencode) 1.447s/1039914; decoder.py:333(decode) 1.126s/1039914


## coldstart

### jvm (size full, status ok, wall 1.07 s in phases, gen 0.00 s, peak RSS 242 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.101 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.476 | 0.920 | 1 | 1.93 |
| first_sql_by_id | 0.210 | 0.550 | 1 | 2.62 |
| second_sql_by_id | 0.001 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.151 | 0.370 | 1 | 2.46 |
| second_cypher_2hop | 0.002 | 0.010 | 1 | 6.02 |
| first_insert_vertex_tx | 0.085 | 0.300 | 1 | 3.53 |
| close | 0.041 | 0.070 | 1 | 1.72 |

GC: 8 young, 4 full, pause total 0.051 s = 4.8% of phase wall, max pause 13.0 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 112 | 57.1% | 0 | 0.0% |
| engine | 37 | 18.9% | 37 | 49.3% |
| jvm-lib | 36 | 18.4% | 36 | 48.0% |
| python-jpype | 6 | 3.1% | 1 | 1.3% |
| gc | 3 | 1.5% | 0 | 0.0% |
| jpype-refqueue | 1 | 0.5% | 0 | 0.0% |
| other | 1 | 0.5% | 1 | 1.3% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (12); com/arcadedb/engine/LocalBucket.getOrderedRecordsInPage (3); org/antlr/v4/runtime/atn/ATNState.addTransition (2); java/util/concurrent/CopyOnWriteArrayList.getArray (1); com/arcadedb/query/sql/executor/SqlAstInspector$1.computeValue (1); java/lang/runtime/SwitchBootstraps.lambda$generateTypeSwitchSkeleton$0 (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.608 | 71.4% |
| jpype-boundary(incl. Java time) | 0.203 | 23.8% |
| other | 0.024 | 2.8% |
| jpype-python | 0.017 | 2.0% |
| json | 0.000 | 0.0% |

Top functions by tottime: core.py:130(_through_bridge) 0.359s/5; core.py:2321(open) 0.185s/1; <built-in method _jpype.startup> 0.158s/1; <built-in method _jpype._getClass> 0.044s/36; core.py:1228(close) 0.037s/2; results.py:412(_to_list_typed) 0.012s/2; _jclass.py:141(_jclassPost) 0.011s/69; __init__.py:1429(_RealGetContents) 0.010s/1

### native (size full, status ok, wall 0.13 s in phases, gen 0.00 s, peak RSS 98 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.059 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.025 | 0.170 | 1 | 6.70 |
| first_sql_by_id | 0.019 | 0.130 | 1 | 6.77 |
| second_sql_by_id | 0.000 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.007 | 0.010 | 1 | 1.50 |
| second_cypher_2hop | 0.000 | 0.000 | 1 | 0.00 |
| first_insert_vertex_tx | 0.003 | 0.000 | 1 | 0.00 |
| close | 0.012 | 0.000 | 1 | 0.00 |

GC: 0 young, 0 full, pause total 0.000 s = 0.0% of phase wall, max pause 0.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| first_sql_by_id | 1 | 0.019 | 0.0% | 0.0% | 99.2% | 0.1% | 0.6% |
| second_sql_by_id | 1 | 0.000 | 0.7% | 2.7% | 30.3% | 6.9% | 59.4% |
| first_cypher_2hop | 1 | 0.007 | 0.0% | 0.0% | 90.2% | 8.4% | 1.4% |
| second_cypher_2hop | 1 | 0.000 | 0.6% | 1.0% | 12.3% | 37.4% | 48.8% |
| first_insert_vertex_tx | 1 | 0.003 | 0.0% | 0.0% | 85.9% | 0.2% | 13.9% |

Native Java sampler (safepoint-biased, 5 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 4 | 80.0% |
| jvm-lib | 1 | 20.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (4); sun.nio.ch.UnixFileDispatcherImpl.force0 (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.042 | 95.0% |
| other | 0.002 | 3.6% |
| ctypes-boundary(incl. native time) | 0.000 | 0.8% |
| json | 0.000 | 0.6% |

Top functions by tottime: lib.py:233(call) 0.017s/19; lib.py:245(call_bin) 0.016s/4; lib.py:91(_load) 0.005s/1; lib.py:294(cmd) 0.002s/1; <built-in method marshal.loads> 0.000s/2; <built-in method _ctypes.dlopen> 0.000s/1; <built-in method builtins.__build_class__> 0.000s/9; database.py:1(<module>) 0.000s/1


## Hot-spot screen (README rule)

| workload | wheel | kind | verdict | evidence |
|---|---|---|---|---|
| cypher_2hop | jvm | jit | WATCH | [asprof] JIT compiler threads = 68.1% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| cypher_2hop | native | transport | STUDY | [diag] crossing/transport (args+json+python/ctypes residual; 'reply' excluded) = 27.8% of exec-phase wall (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 12.1% of profiled time (>= 10.0%) |
| ingest_docs | jvm | transport | STUDY | [asprof] crossing/glue (python-jpype + java-glue) = 42.4% of Python-driven-thread CPU (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 11.3% of profiled time (>= 10.0%) |
| ingest_docs | native | gc | STUDY | [gc-log] GC pauses 15.6% of wall (>= 10.0%) |
| ingest_docs | native | transport | WATCH | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 18.1% of profiled time (>= 10.0%) |
| ingest_graph | jvm | jit | WATCH | [asprof] JIT compiler threads = 30.9% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| ingest_graph | native | gc | STUDY | [gc-log] GC pauses 25.8% of wall (>= 10.0%) |
| ingest_vectors | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 24.9% of Python-driven-thread CPU (>= 15.0%) |
| lookups | jvm | transport | STUDY | [asprof] crossing/glue (python-jpype + java-glue) = 49.6% of Python-driven-thread CPU (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 10.9% of profiled time (>= 10.0%) |
| lookups | native | transport | STUDY | [diag] crossing/transport (args+json+python/ctypes residual; 'reply' excluded) = 58.8% of exec-phase wall (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 16.2% of profiled time (>= 10.0%) |
| mixed | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 52.6% of Python-driven-thread CPU (>= 15.0%) |
| mixed | native | gc | STUDY | [gc-log] GC pauses 11.6% of wall (>= 10.0%) |
| mixed | native | transport | WATCH | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 15.0% of profiled time (>= 10.0%) |
| vector_search | jvm | engine | WATCH | [asprof] single engine leaf frame jdk/incubator/vector/FloatVector.fromArray0Template = 21.5% of Python-driven CPU (>= 5.0%): upstream perf candidate, not a bindings gap |

STUDY = two different instruments agree (or the flag is GC share / a failed run); WATCH = one instrument only. Rule text: README.md.
