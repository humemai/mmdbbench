# bindings-profile report (UNTIMED: directions only, no speed claim)

Source dir: out-small

Wheels:
```
88ace8b0953eb4dcaa6eb8f565449ef1798dd9050ef51fb64916f0b3411ae600  $BUILD_SCRATCH/wheel-main-78e97b1cff/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6  $BUILD_SCRATCH/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
```

## ingest_docs

### jvm (size small, status ok, wall 4.65 s in phases, gen 0.67 s, peak RSS 851 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.426 | 0.700 | 0 | 1.65 |
| insert_many | 4.169 | 9.670 | 200000 | 2.32 |
| verify | 0.052 | 0.220 | 0 | 4.22 |

GC: 43 young, 10 full, pause total 0.465 s = 10.0% of phase wall, max pause 47.1 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 302 | 24.1% | 0 | 0.0% |
| python-jpype | 288 | 22.9% | 121 | 30.6% |
| engine | 258 | 20.6% | 231 | 58.5% |
| other | 246 | 19.6% | 11 | 2.8% |
| gc | 129 | 10.3% | 0 | 0.0% |
| jvm-lib | 25 | 2.0% | 25 | 6.3% |
| java-glue | 7 | 0.6% | 7 | 1.8% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (23); java/util/concurrent/ConcurrentHashMap.get (9); com/arcadedb/database/TransactionIndexContext$ComparableKey.compareTo (7); com/arcadedb/utility/RidHashSet.<init> (7); java/util/HashMap.putVal (6); com/arcadedb/serializer/BinarySerializer.serializeValue (5)

Top leaf frames, java-glue: com/arcadedb/python/DocumentBatcher.insertManyJson (3); jint_disjoint_arraycopy (3); com/arcadedb/python/DocumentBatcher.fill (1)

Top leaf frames, python-jpype: list_traverse (18); _PyObject_Malloc (12); PyArray_DiscoverDTypeAndShape_Recursive (6); _PyObject_Free (6); _Py_dg_dtoa (6); _PyEval_EvalFrameDefault (5)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 4.397 | 87.4% |
| jpype-boundary(incl. Java time) | 0.224 | 4.4% |
| numpy | 0.172 | 3.4% |
| json | 0.130 | 2.6% |
| other | 0.087 | 1.7% |
| jpype-python | 0.018 | 0.4% |

Top functions by tottime: core.py:800(_insert_many_chunk) 1.831s/20; core.py:616(commit) 1.173s/22; core.py:424(command) 0.334s/8; type_conversion.py:690(json_bulk_dumps) 0.299s/20; core.py:2313(create) 0.237s/1; type_conversion.py:751(split_float_vectors) 0.234s/20; <built-in method _jpype.startup> 0.175s/1; <built-in method numpy.array> 0.168s/20

### native (size small, status ok, wall 8.81 s in phases, gen 0.66 s, peak RSS 590 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.125 | 0.010 | 0 | 0.08 |
| insert_many | 8.672 | 8.790 | 200000 | 1.01 |
| verify | 0.017 | 0.000 | 0 | 0.00 |

GC: 57 young, 3 full, pause total 1.391 s = 15.8% of phase wall, max pause 47.6 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 8 | 0.125 | 0.0% | 0.0% | 89.4% | 0.2% | 10.3% |
| verify | 1 | 0.017 | 0.0% | 0.0% | 99.2% | 0.1% | 0.7% |

Native Java sampler (safepoint-biased, 485 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 465 | 95.9% |
| jvm-lib | 20 | 4.1% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (462); sun.nio.ch.UnixFileDispatcherImpl.force0 (11); java.io.FileDescriptor.sync0 (5); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (4); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (3)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 10.195 | 69.2% |
| json | 2.639 | 17.9% |
| other | 1.896 | 12.9% |
| ctypes-boundary(incl. native time) | 0.001 | 0.0% |

Top functions by tottime: lib.py:233(call) 6.409s/76; type_conversion.py:642(_json_bulk_check) 3.298s/6600000; encoder.py:205(iterencode) 2.638s/20; <built-in method builtins.isinstance> 1.317s/20400271; <built-in method math.isfinite> 0.452s/6400000; type_conversion.py:675(json_bulk_dumps) 0.353s/20; lib.py:294(cmd) 0.104s/8; <method 'encode' of 'str' objects> 0.050s/68


## ingest_graph

### jvm (size small, status ok, wall 2.67 s in phases, gen 0.09 s, peak RSS 694 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.390 | 0.780 | 0 | 2.00 |
| graph_batch | 2.219 | 7.680 | 175000 | 3.46 |
| verify | 0.064 | 0.250 | 0 | 3.91 |

GC: 18 young, 6 full, pause total 0.191 s = 7.2% of phase wall, max pause 27.3 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 653 | 66.6% | 0 | 0.0% |
| engine | 222 | 22.6% | 186 | 78.8% |
| gc | 38 | 3.9% | 0 | 0.0% |
| jvm-lib | 31 | 3.2% | 27 | 11.4% |
| python-jpype | 30 | 3.1% | 16 | 6.8% |
| java-glue | 5 | 0.5% | 5 | 2.1% |
| other | 2 | 0.2% | 2 | 0.8% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (31); com/arcadedb/serializer/BinarySerializer.serializeProperties (12); __memset_avx2_unaligned_erms (5); java/util/concurrent/ConcurrentHashMap.get (3); com/arcadedb/database/TransactionIndexContext.checkUniqueIndexKeys (3); com/arcadedb/engine/LocalBucket.updateRecordInternal (3)

Top leaf frames, java-glue: java/lang/String.valueOf (1); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (1); com/arcadedb/python/EdgeBatcher.newEdges (1); __memset_avx2_unaligned_erms (1); java/lang/String.split (1)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (7); __memcpy_avx_unaligned_erms (3); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (2); _random_Random_getrandbits (1); type_new (1); dictiter_iternextitem (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 2.739 | 90.6% |
| jpype-boundary(incl. Java time) | 0.223 | 7.4% |
| other | 0.035 | 1.2% |
| jpype-python | 0.018 | 0.6% |
| json | 0.010 | 0.3% |

Top functions by tottime: graph_batch.py:238(_create_vertices_json_bulk) 0.918s/1; graph_batch.py:471(close) 0.640s/1; graph_batch.py:333(new_edges) 0.509s/2; core.py:424(command) 0.311s/5; core.py:2313(create) 0.235s/1; <built-in method _jpype.startup> 0.174s/1; core.py:1228(close) 0.051s/2; <built-in method _jpype._getClass> 0.049s/39

### native (size small, status ok, wall 1.70 s in phases, gen 0.07 s, peak RSS 232 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.062 | 0.000 | 0 | 0.00 |
| graph_batch | 1.615 | 1.610 | 175000 | 1.00 |
| verify | 0.028 | 0.020 | 0 | 0.72 |

GC: 12 young, 0 full, pause total 0.273 s = 16.0% of phase wall, max pause 51.8 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 5 | 0.062 | 0.0% | 0.0% | 99.3% | 0.0% | 0.7% |
| verify | 2 | 0.028 | 0.0% | 0.0% | 99.4% | 0.1% | 0.6% |

Native Java sampler (safepoint-biased, 139 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 129 | 92.8% |
| jvm-lib | 10 | 7.2% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (129); sun.nio.ch.UnixFileDispatcherImpl.force0 (8); java.io.FileDescriptor.sync0 (2)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 2.013 | 95.8% |
| other | 0.072 | 3.4% |
| json | 0.016 | 0.8% |
| ctypes-boundary(incl. native time) | 0.001 | 0.0% |

Top functions by tottime: lib.py:233(call) 1.708s/29; codec.py:72(_prep) 0.078s/150084; lib.py:294(cmd) 0.064s/5; extras.py:288(new_edges) 0.063s/2; extras.py:263(_rid_text) 0.042s/250000; codec.py:80(<genexpr>) 0.029s/150084; lib.py:245(call_bin) 0.020s/2; <built-in method builtins.all> 0.015s/50020


## ingest_vectors

### jvm (size small, status ok, wall 3.79 s in phases, gen 0.22 s, peak RSS 465 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.394 | 0.800 | 0 | 2.03 |
| insert_many | 0.607 | 1.970 | 20000 | 3.25 |
| first_search_graph_build | 2.790 | 14.250 | 1 | 5.11 |

GC: 19 young, 8 full, pause total 0.155 s = 4.1% of phase wall, max pause 18.2 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| engine | 1233 | 67.5% | 86 | 60.1% |
| jit | 266 | 14.6% | 0 | 0.0% |
| other | 219 | 12.0% | 4 | 2.8% |
| python-jpype | 49 | 2.7% | 22 | 15.4% |
| jvm-lib | 32 | 1.8% | 30 | 21.0% |
| gc | 28 | 1.5% | 0 | 0.0% |
| java-glue | 1 | 0.1% | 1 | 0.7% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (23); /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (5); org/antlr/v4/runtime/atn/ParserATNSimulator.closure_ (3); com/arcadedb/database/TransactionIndexContext.commit (3); com/arcadedb/database/Binary.checkForAllocation (2); inflate (2)

Top leaf frames, java-glue: com/arcadedb/python/DocumentBatcher.insertManyJson (1)

Top leaf frames, python-jpype: _PyObject_Malloc (4); DOUBLE_setitem (2); PyArray_DiscoverDTypeAndShape_Recursive (2); list_traverse (2); _PyObject_Free (1); PyNumber_Float (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 3.890 | 90.9% |
| jpype-boundary(incl. Java time) | 0.237 | 5.5% |
| numpy | 0.066 | 1.5% |
| jpype-python | 0.052 | 1.2% |
| other | 0.031 | 0.7% |
| json | 0.003 | 0.1% |

Top functions by tottime: results.py:412(_to_list_typed) 2.588s/1; core.py:800(_insert_many_chunk) 0.396s/4; core.py:424(command) 0.357s/4; core.py:2313(create) 0.241s/1; <built-in method _jpype.startup> 0.173s/1; core.py:616(commit) 0.106s/4; type_conversion.py:751(split_float_vectors) 0.068s/4; <built-in method numpy.array> 0.064s/4

### native (size small, status ok, wall 6.06 s in phases, gen 0.13 s, peak RSS 294 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.053 | 0.000 | 0 | 0.00 |
| insert_many | 2.210 | 2.200 | 20000 | 1.00 |
| first_search_graph_build | 3.796 | 22.110 | 1 | 5.83 |

GC: 27 young, 1 full, pause total 0.225 s = 3.7% of phase wall, max pause 18.4 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 4 | 0.053 | 0.0% | 0.0% | 98.8% | 0.0% | 1.1% |
| first_search_graph_build | 1 | 3.796 | 0.0% | 0.0% | 0.3% | 99.7% | 0.0% |

Native Java sampler (safepoint-biased, 2435 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 2421 | 99.4% |
| jvm-lib | 13 | 0.5% |
| gc | 1 | 0.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (2418); java.io.FileDescriptor.sync0 (6); sun.nio.ch.UnixFileDispatcherImpl.force0 (5); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (2); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_timedwait (2); com.oracle.svm.core.genscavenge.HeapImpl.transitionToNativeThenAwaitPendingRefs (1); com.oracle.svm.core.posix.headers.Pthread.pthread_create (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 15.680 | 87.9% |
| json | 1.327 | 7.4% |
| other | 0.825 | 4.6% |
| ctypes-boundary(incl. native time) | 0.001 | 0.0% |
| numpy | 0.000 | 0.0% |

Top functions by tottime: lib.py:245(call_bin) 12.470s/1; lib.py:233(call) 1.611s/30; type_conversion.py:642(_json_bulk_check) 1.481s/2580000; encoder.py:205(iterencode) 1.327s/6; <built-in method builtins.isinstance> 0.609s/7800176; <built-in method math.isfinite> 0.190s/2560000; lib.py:294(cmd) 0.086s/4; type_conversion.py:675(json_bulk_dumps) 0.020s/4


## lookups

### jvm (size small, status ok, wall 2.95 s in phases, gen 0.00 s, peak RSS 430 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.695 | 2.010 | 8000 | 2.89 |
| lookup_by_key | 0.454 | 1.200 | 20000 | 2.65 |
| sql_by_id_first | 0.457 | 1.390 | 20000 | 3.04 |
| index_range_1000_rows | 1.339 | 2.900 | 400 | 2.17 |

GC: 22 young, 8 full, pause total 0.097 s = 3.3% of phase wall, max pause 11.0 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| other | 281 | 34.0% | 1 | 0.3% |
| jit | 201 | 24.3% | 0 | 0.0% |
| engine | 145 | 17.6% | 145 | 47.9% |
| python-jpype | 144 | 17.4% | 122 | 40.3% |
| jvm-lib | 25 | 3.0% | 25 | 8.3% |
| gc | 20 | 2.4% | 0 | 0.0% |
| java-glue | 10 | 1.2% | 10 | 3.3% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (17); com/arcadedb/schema/LocalSchema.getTypeByBucketId (4); com/arcadedb/index/lsm/LSMTreeIndexCursor.fetchNext (4); com/arcadedb/engine/PageId.hashCode (4); java/util/HashMap.putVal (3); java/lang/String.equals (3)

Top leaf frames, java-glue: com/arcadedb/python/TypedRows.nextRows (4); jdk/internal/util/DecimalDigits.uncheckedGetCharsLatin1 (2); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (1); java/lang/String.charAt (1); jbyte_disjoint_arraycopy (1); jdk/internal/math/DoubleToDecimal.rop (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (25); _PyEval_EvalFrameDefault (10); scan_once_unicode (7); _PyObject_Malloc (6); JPMethod::invoke (5); PyDict_SetDefault (5)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 3.256 | 79.2% |
| json | 0.290 | 7.1% |
| other | 0.269 | 6.5% |
| jpype-boundary(incl. Java time) | 0.241 | 5.9% |
| jpype-python | 0.053 | 1.3% |

Top functions by tottime: results.py:412(_to_list_typed) 0.990s/400; core.py:130(_through_bridge) 0.790s/24400; core.py:1289(lookup_by_key) 0.424s/24000; decoder.py:344(raw_decode) 0.284s/800; core.py:2321(open) 0.205s/1; <built-in method _jpype.startup> 0.174s/1; graph.py:108(get_raw) 0.162s/40000; profile_workloads.py:233(lookups) 0.117s/1

### native (size small, status ok, wall 3.81 s in phases, gen 0.00 s, peak RSS 211 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.416 | 0.450 | 8000 | 1.08 |
| lookup_by_key | 1.039 | 1.040 | 20000 | 1.00 |
| sql_by_id_first | 0.624 | 0.620 | 20000 | 0.99 |
| index_range_1000_rows | 1.731 | 1.740 | 400 | 1.01 |

GC: 51 young, 0 full, pause total 0.095 s = 2.5% of phase wall, max pause 11.8 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 8000 | 0.416 | 2.8% | 1.1% | 46.4% | 13.3% | 36.5% |
| lookup_by_key | 20000 | 1.039 | 0.4% | 1.2% | 43.1% | 12.2% | 43.2% |
| sql_by_id_first | 20000 | 0.624 | 0.6% | 1.5% | 31.5% | 18.0% | 48.4% |
| index_range_1000_rows | 400 | 1.731 | 0.0% | 0.0% | 0.7% | 20.7% | 78.6% |

Native Java sampler (safepoint-biased, 281 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 281 | 100.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (280); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 5.242 | 71.9% |
| json | 1.094 | 15.0% |
| other | 0.772 | 10.6% |
| numpy | 0.096 | 1.3% |
| ctypes-boundary(incl. native time) | 0.085 | 1.2% |

Top functions by tottime: lib.py:245(call_bin) 2.743s/48400; lib.py:233(call) 1.411s/410; decoder.py:344(raw_decode) 0.601s/48810; profile_workloads.py:233(lookups) 0.201s/1; database.py:465(_exec) 0.165s/48400; codec.py:187(hook) 0.125s/144000; encoder.py:205(iterencode) 0.113s/48400; __init__.py:299(loads) 0.110s/48810


## cypher_2hop

### jvm (size small, status ok, wall 0.82 s in phases, gen 0.00 s, peak RSS 246 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.379 | 0.850 | 200 | 2.24 |
| cypher_2hop_count | 0.302 | 1.030 | 1000 | 3.41 |
| cypher_2hop_rows | 0.137 | 0.560 | 1000 | 4.08 |

GC: 9 young, 5 full, pause total 0.063 s = 7.6% of phase wall, max pause 13.3 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 212 | 64.4% | 0 | 0.0% |
| engine | 67 | 20.4% | 67 | 64.4% |
| jvm-lib | 23 | 7.0% | 23 | 22.1% |
| python-jpype | 22 | 6.7% | 12 | 11.5% |
| gc | 3 | 0.9% | 0 | 0.0% |
| other | 1 | 0.3% | 1 | 1.0% |
| java-glue | 1 | 0.3% | 1 | 1.0% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (24); /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (3); com/arcadedb/query/opencypher/executor/steps/ProjectReturnStep.projectResult (2); __memset_avx2_unaligned_erms (2); C1 Runtime slow_subtype_check_blob (1); com/arcadedb/query/opencypher/Labels.canMatchInSchema (1)

Top leaf frames, java-glue: java/lang/AbstractStringBuilder.needsNewBuffer (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (2); _PyEval_EvalFrameDefault (2); PyUnicode_FromString (2); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/_jpype.so (1); JPIntType::findJavaConversion (1); JPPyObject::~JPPyObject (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.990 | 76.8% |
| jpype-boundary(incl. Java time) | 0.226 | 17.5% |
| other | 0.039 | 3.0% |
| jpype-python | 0.018 | 1.4% |
| json | 0.017 | 1.3% |

Top functions by tottime: core.py:130(_through_bridge) 0.376s/2200; results.py:412(_to_list_typed) 0.348s/2200; core.py:2321(open) 0.206s/1; <built-in method _jpype.startup> 0.178s/1; <built-in method _jpype._getClass> 0.048s/35; core.py:1228(close) 0.044s/2; __init__.py:1429(_RealGetContents) 0.011s/1; _jclass.py:141(_jclassPost) 0.009s/65

### native (size small, status ok, wall 0.16 s in phases, gen 0.00 s, peak RSS 126 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.043 | 0.150 | 200 | 3.48 |
| cypher_2hop_count | 0.062 | 0.060 | 1000 | 0.96 |
| cypher_2hop_rows | 0.059 | 0.060 | 1000 | 1.03 |

GC: 1 young, 0 full, pause total 0.005 s = 3.0% of phase wall, max pause 5.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 200 | 0.043 | 0.2% | 0.5% | 60.5% | 28.7% | 10.2% |
| cypher_2hop_count | 1000 | 0.062 | 1.1% | 1.2% | 12.5% | 59.6% | 25.6% |
| cypher_2hop_rows | 1000 | 0.059 | 0.5% | 0.8% | 19.8% | 50.9% | 28.0% |

Native Java sampler (safepoint-biased, 9 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 9 | 100.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (9)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.217 | 77.5% |
| json | 0.030 | 10.7% |
| other | 0.030 | 10.7% |
| ctypes-boundary(incl. native time) | 0.003 | 1.1% |

Top functions by tottime: lib.py:245(call_bin) 0.155s/2200; lib.py:91(_load) 0.018s/1; lib.py:233(call) 0.010s/8; database.py:465(_exec) 0.007s/2200; decoder.py:344(raw_decode) 0.007s/2208; codec.py:88(encode_params) 0.007s/2200; encoder.py:205(iterencode) 0.005s/2200; __init__.py:299(loads) 0.005s/2208


## vector_search

### jvm (size small, status ok, wall 2.70 s in phases, gen 0.03 s, peak RSS 300 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.857 | 2.730 | 200 | 3.18 |
| vector_neighbors_res | 0.992 | 2.110 | 1000 | 2.13 |
| vector_neighbors_expand | 0.846 | 1.220 | 1000 | 1.44 |

GC: 20 young, 5 full, pause total 0.090 s = 3.3% of phase wall, max pause 17.9 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| engine | 226 | 32.6% | 226 | 75.8% |
| other | 197 | 28.4% | 4 | 1.3% |
| jit | 168 | 24.2% | 0 | 0.0% |
| python-jpype | 48 | 6.9% | 29 | 9.7% |
| jvm-lib | 35 | 5.0% | 35 | 11.7% |
| gc | 16 | 2.3% | 0 | 0.0% |
| java-glue | 4 | 0.6% | 4 | 1.3% |

Top leaf frames, engine: jdk/incubator/vector/FloatVector.fromArray0Template (50); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (19); jdk/incubator/vector/FloatVector.lanewiseTemplate (16); jdk/incubator/vector/FloatVector.reduceLanesTemplate (14); com/arcadedb/schema/LocalSchema.getTypeByBucketId (14); com/arcadedb/index/vector/VectorCache.get (13)

Top leaf frames, java-glue: java/lang/AbstractStringBuilder.append (2); jdk/internal/math/ToDecimal.special (1); java/lang/StringBuilder.append (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (7); _PyEval_EvalFrameDefault (3); _PyObject_Malloc (2); take_gil.llvm.15905769905894696443 (1); [vdso] (1); pthread_mutex_lock@plt (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 3.113 | 87.8% |
| jpype-boundary(incl. Java time) | 0.237 | 6.7% |
| other | 0.104 | 2.9% |
| json | 0.071 | 2.0% |
| jpype-python | 0.020 | 0.6% |

Top functions by tottime: results.py:412(_to_list_typed) 1.501s/2200; core.py:397(query) 1.118s/2200; core.py:2321(open) 0.252s/1; <built-in method _jpype.startup> 0.175s/1; results.py:45(hook) 0.100s/89200; <built-in method _jpype._getClass> 0.061s/59; decoder.py:344(raw_decode) 0.054s/2200; type_conversion.py:222(convert_java_to_python) 0.034s/66000

### native (size small, status ok, wall 3.30 s in phases, gen 0.03 s, peak RSS 180 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.332 | 0.330 | 200 | 0.99 |
| vector_neighbors_res | 1.151 | 1.160 | 1000 | 1.01 |
| vector_neighbors_expand | 1.818 | 1.820 | 1000 | 1.00 |

GC: 6 young, 0 full, pause total 0.044 s = 1.3% of phase wall, max pause 14.8 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 200 | 0.332 | 0.0% | 0.1% | 4.0% | 90.1% | 5.8% |
| vector_neighbors_res | 1000 | 1.151 | 0.0% | 0.1% | 0.6% | 91.0% | 8.2% |
| vector_neighbors_expand | 1000 | 1.818 | 0.0% | 0.1% | 89.2% | 3.6% | 7.0% |

Native Java sampler (safepoint-biased, 252 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 252 | 100.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (252)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 4.493 | 93.4% |
| json | 0.119 | 2.5% |
| numpy | 0.118 | 2.4% |
| other | 0.072 | 1.5% |
| ctypes-boundary(incl. native time) | 0.009 | 0.2% |

Top functions by tottime: lib.py:245(call_bin) 4.293s/2200; <method 'tolist' of 'numpy.ndarray' objects> 0.097s/44000; decoder.py:344(raw_decode) 0.072s/2208; codec.py:187(hook) 0.071s/113400; codec.py:167(_hook) 0.030s/69400; <method 'get' of 'dict' objects> 0.019s/187224; <built-in method numpy.frombuffer> 0.015s/2200; <built-in method builtins.len> 0.015s/189231


## mixed

### jvm (size small, status ok, wall 20.00 s in phases, gen 0.00 s, peak RSS 622 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 20.001 | 62.590 | 795458 | 3.13 |

GC: 218 young, 3 full, pause total 0.258 s = 1.3% of phase wall, max pause 11.2 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| engine | 2264 | 35.8% | 2080 | 47.9% |
| python-jpype | 2123 | 33.5% | 2118 | 48.8% |
| other | 982 | 15.5% | 28 | 0.6% |
| jit | 792 | 12.5% | 0 | 0.0% |
| jvm-lib | 90 | 1.4% | 89 | 2.0% |
| gc | 52 | 0.8% | 0 | 0.0% |
| java-glue | 27 | 0.4% | 27 | 0.6% |

Top leaf frames, engine: com/arcadedb/engine/PageId.hashCode (93); jlong_disjoint_arraycopy (92); java/lang/ThreadLocal.get (65); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (63); com/arcadedb/index/lsm/LSMTreeIndexAbstract.compareKey (63); java/util/HashMap.getNode (59)

Top leaf frames, java-glue: com/arcadedb/python/TypedRows.nextRows (5); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (3); jdk/internal/util/ArraysSupport.hashCodeOfUnsigned (2); com/arcadedb/python/DbCalls.commandPositional (2); com/arcadedb/python/TypedRows.appendRow (1); com/arcadedb/python/DbCalls.named (1)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (334); ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (302); __syscall_cancel_arch_end (281); pthread_cond_signal@@GLIBC_2.3.2 (154); __lll_lock_wake (90); _PyObject_Malloc (74)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 16.026 | 80.1% |
| other | 2.672 | 13.4% |
| json | 1.298 | 6.5% |
| jpype-boundary(incl. Java time) | 0.002 | 0.0% |
| jpype-python | 0.001 | 0.0% |

Top functions by tottime: core.py:130(_through_bridge) 7.273s/586440; results.py:412(_to_list_typed) 6.358s/293220; profile_workloads.py:344(reader) 0.956s/1; results.py:1052(first) 0.718s/293220; core.py:397(query) 0.638s/586440; __init__.py:299(loads) 0.454s/293220; decoder.py:333(decode) 0.311s/293220; decoder.py:285(__init__) 0.281s/293220

### native (size small, status ok, wall 20.00 s in phases, gen 0.00 s, peak RSS 158 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 20.002 | 44.910 | 578025 | 2.25 |

GC: 701 young, 7 full, pause total 1.252 s = 6.3% of phase wall, max pause 20.8 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| mixed_window | 573119 | 20.002 | 1.1% | 2.4% | 75.9% | 59.0% | -38.5% |

Native Java sampler (safepoint-biased, 3144 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 3050 | 97.0% |
| jvm-lib | 94 | 3.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (3036); sun.nio.ch.UnixFileDispatcherImpl.pwrite0 (88); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_timedwait (12); sun.nio.ch.UnixFileDispatcherImpl.size0 (3); sun.nio.ch.UnixFileDispatcherImpl.force0 (3); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (1); com.oracle.svm.core.posix.headers.Pthread.pthread_mutex_lock (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 13.812 | 69.1% |
| other | 3.015 | 15.1% |
| json | 2.923 | 14.6% |
| ctypes-boundary(incl. native time) | 0.250 | 1.3% |

Top functions by tottime: lib.py:245(call_bin) 10.192s/261861; database.py:465(_exec) 0.856s/261861; codec.py:88(encode_params) 0.718s/261861; decoder.py:344(raw_decode) 0.542s/261861; profile_workloads.py:344(reader) 0.535s/1; encoder.py:205(iterencode) 0.485s/261861; __init__.py:299(loads) 0.483s/261861; decoder.py:285(__init__) 0.353s/261861


## coldstart

### jvm (size small, status ok, wall 1.01 s in phases, gen 0.00 s, peak RSS 208 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.078 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.484 | 1.050 | 1 | 2.17 |
| first_sql_by_id | 0.234 | 0.600 | 1 | 2.56 |
| second_sql_by_id | 0.000 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.139 | 0.350 | 1 | 2.52 |
| second_cypher_2hop | 0.001 | 0.000 | 1 | 0.00 |
| first_insert_vertex_tx | 0.026 | 0.110 | 1 | 4.18 |
| close | 0.048 | 0.160 | 1 | 3.37 |

GC: 7 young, 4 full, pause total 0.049 s = 4.9% of phase wall, max pause 11.5 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 109 | 57.1% | 0 | 0.0% |
| engine | 42 | 22.0% | 42 | 57.5% |
| jvm-lib | 29 | 15.2% | 29 | 39.7% |
| python-jpype | 8 | 4.2% | 2 | 2.7% |
| gc | 3 | 1.6% | 0 | 0.0% |

Top leaf frames, engine: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (13); /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (6); com/arcadedb/engine/LocalBucket$Purpose.<clinit> (1); __tls_get_addr (1); [vdso] (1); org/antlr/v4/runtime/atn/ATNState.addTransition (1)

Top leaf frames, python-jpype: ~/.cache/uv/archive-v0/O3_B0nO-Qa9jkYuY/lib/python3.12/site-packages/arcadedb_embedded/jre/lib/server/libjvm.so (2)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.739 | 72.9% |
| jpype-boundary(incl. Java time) | 0.227 | 22.4% |
| other | 0.030 | 3.0% |
| jpype-python | 0.018 | 1.8% |
| json | 0.000 | 0.0% |

Top functions by tottime: core.py:130(_through_bridge) 0.451s/5; core.py:2321(open) 0.215s/1; <built-in method _jpype.startup> 0.177s/1; <built-in method _jpype._getClass> 0.050s/36; core.py:1228(close) 0.042s/2; results.py:412(_to_list_typed) 0.015s/2; core.py:616(commit) 0.012s/1; __init__.py:1429(_RealGetContents) 0.012s/1

### native (size small, status ok, wall 0.15 s in phases, gen 0.00 s, peak RSS 97 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.085 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.036 | 0.150 | 1 | 4.15 |
| first_sql_by_id | 0.011 | 0.020 | 1 | 1.76 |
| second_sql_by_id | 0.000 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.007 | 0.010 | 1 | 1.38 |
| second_cypher_2hop | 0.000 | 0.000 | 1 | 0.00 |
| first_insert_vertex_tx | 0.003 | 0.000 | 1 | 0.00 |
| close | 0.004 | 0.000 | 1 | 0.00 |

GC: 0 young, 0 full, pause total 0.000 s = 0.0% of phase wall, max pause 0.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| first_sql_by_id | 1 | 0.011 | 0.0% | 0.1% | 98.3% | 0.2% | 1.4% |
| second_sql_by_id | 1 | 0.000 | 1.0% | 2.3% | 33.5% | 6.3% | 56.8% |
| first_cypher_2hop | 1 | 0.007 | 0.0% | 0.0% | 90.1% | 8.0% | 1.9% |
| second_cypher_2hop | 1 | 0.000 | 0.7% | 1.9% | 16.2% | 35.3% | 46.0% |
| first_insert_vertex_tx | 1 | 0.003 | 0.1% | 0.1% | 84.1% | 0.2% | 15.5% |

Native Java sampler (safepoint-biased, 6 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 5 | 83.3% |
| jvm-lib | 1 | 16.7% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (4); com.oracle.svm.core.posix.headers.Pthread.pthread_cond_wait (1); sun.nio.ch.UnixFileDispatcherImpl.force0 (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.050 | 94.0% |
| other | 0.002 | 4.4% |
| ctypes-boundary(incl. native time) | 0.000 | 0.9% |
| json | 0.000 | 0.7% |

Top functions by tottime: lib.py:245(call_bin) 0.021s/4; lib.py:233(call) 0.018s/19; lib.py:294(cmd) 0.007s/1; lib.py:91(_load) 0.003s/1; <built-in method marshal.loads> 0.001s/2; <built-in method _ctypes.dlopen> 0.000s/1; <built-in method builtins.__build_class__> 0.000s/9; database.py:1(<module>) 0.000s/1


## Hot-spot screen (README rule)

| workload | wheel | kind | verdict | evidence |
|---|---|---|---|---|
| cypher_2hop | jvm | jit | WATCH | [asprof] JIT compiler threads = 64.4% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| cypher_2hop | native | transport | STUDY | [diag] crossing/transport (args+json+python/ctypes residual; 'reply' excluded) = 23.9% of exec-phase wall (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 10.7% of profiled time (>= 10.0%) |
| ingest_docs | jvm | gc | STUDY | [gc-log] GC pauses 10.0% of wall (>= 10.0%) |
| ingest_docs | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 32.4% of Python-driven-thread CPU (>= 15.0%) |
| ingest_docs | native | gc | STUDY | [gc-log] GC pauses 15.8% of wall (>= 10.0%) |
| ingest_docs | native | transport | WATCH | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 17.9% of profiled time (>= 10.0%) |
| ingest_graph | jvm | engine | WATCH | [asprof] single engine leaf frame com/arcadedb/serializer/BinarySerializer.serializeProperties = 5.1% of Python-driven CPU (>= 5.0%): upstream perf candidate, not a bindings gap |
| ingest_graph | jvm | jit | WATCH | [asprof] JIT compiler threads = 66.6% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| ingest_graph | native | gc | STUDY | [gc-log] GC pauses 16.0% of wall (>= 10.0%) |
| ingest_vectors | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 16.1% of Python-driven-thread CPU (>= 15.0%) |
| lookups | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 43.6% of Python-driven-thread CPU (>= 15.0%) |
| lookups | native | transport | STUDY | [diag] crossing/transport (args+json+python/ctypes residual; 'reply' excluded) = 60.6% of exec-phase wall (>= 15.0%) | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 16.3% of profiled time (>= 10.0%) |
| mixed | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 49.4% of Python-driven-thread CPU (>= 15.0%) |
| mixed | native | transport | WATCH | [cprofile] Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = 14.6% of profiled time (>= 10.0%) |
| vector_search | jvm | engine | WATCH | [asprof] single engine leaf frame jdk/incubator/vector/FloatVector.fromArray0Template = 16.8% of Python-driven CPU (>= 5.0%): upstream perf candidate, not a bindings gap |

STUDY = two different instruments agree (or the flag is GC share / a failed run); WATCH = one instrument only. Rule text: README.md.
