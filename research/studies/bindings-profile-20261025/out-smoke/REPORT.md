# bindings-profile report (UNTIMED: directions only, no speed claim)

Source dir: $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bindings-profile-20261025/out-smoke

**SMOKE RUN (size tiny): plumbing check only. JIT, warm-up and sampling noise dominate; no flag below is a finding.**

Wheels:
```
b6d8a3ab116a90a4335a965c176dfd1d0aef224f79fcc908310bae29fcbf8c5a  $BUILD_SCRATCH/wheel-26.10.2-keep/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl
b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6  $BUILD_SCRATCH/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
```

## ingest_docs

### jvm (size tiny, status ok, wall 1.77 s in phases, gen 0.09 s, peak RSS 486 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.352 | 0.660 | 0 | 1.88 |
| insert_many | 1.365 | 4.760 | 20000 | 3.49 |
| verify | 0.052 | 0.250 | 0 | 4.77 |

GC: 19 young, 8 full, pause total 0.281 s = 15.9% of phase wall, max pause 47.7 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 362 | 54.1% | 0 | 0.0% |
| engine | 114 | 17.0% | 114 | 65.5% |
| gc | 78 | 11.7% | 0 | 0.0% |
| python-jpype | 67 | 10.0% | 41 | 23.6% |
| other | 32 | 4.8% | 3 | 1.7% |
| jvm-lib | 16 | 2.4% | 16 | 9.2% |

Top leaf frames, engine: com/arcadedb/serializer/json/JSONObject.elementToObject (6); jdk/internal/math/FloatingDecimal$ASCIIToBinaryBuffer.doubleValue (4); java/lang/String.charAt (4); com/arcadedb/serializer/json/JSONObject.mayLoseDigits (4); jdk/internal/math/FloatingDecimal.readJavaFormatString (3); ClassFileParser::parse_constant_pool (2)

Top leaf frames, python-jpype: _Py_dg_dtoa (20); gc_collect_main.llvm.9478093832837669857 (9); func_traverse (5); deduce_unreachable.warm (4); _PyObject_Malloc (4); _PyEval_EvalFrameDefault (4)

### native (size tiny, status ok, wall 0.89 s in phases, gen 0.06 s, peak RSS 244 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.091 | 0.000 | 0 | 0.00 |
| insert_many | 0.799 | 0.810 | 20000 | 1.01 |
| verify | 0.004 | 0.000 | 0 | 0.00 |

GC: 6 young, 0 full, pause total 0.129 s = 14.4% of phase wall, max pause 32.1 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 8 | 0.091 | 0.0% | 0.0% | 99.5% | 0.0% | 0.5% |
| verify | 1 | 0.004 | 0.0% | 0.0% | 97.3% | 0.3% | 2.4% |


## ingest_graph

### jvm (size tiny, status ok, wall 0.86 s in phases, gen 0.02 s, peak RSS 338 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.325 | 0.750 | 0 | 2.31 |
| graph_batch | 0.492 | 1.910 | 15000 | 3.88 |
| verify | 0.045 | 0.200 | 0 | 4.44 |

GC: 10 young, 4 full, pause total 0.079 s = 9.2% of phase wall, max pause 22.3 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 258 | 68.4% | 0 | 0.0% |
| engine | 84 | 22.3% | 78 | 76.5% |
| jvm-lib | 21 | 5.6% | 21 | 20.6% |
| python-jpype | 7 | 1.9% | 1 | 1.0% |
| gc | 5 | 1.3% | 0 | 0.0% |
| other | 2 | 0.5% | 2 | 2.0% |

Top leaf frames, engine: SymbolTable::do_lookup (5); /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (3); I2C/C2I adapters(0xb) (2); com/arcadedb/serializer/BinarySerializer.serializeProperties (2); com/arcadedb/graph/GraphBatch.connectOutEdgesRangeLocal (2); org/antlr/v4/runtime/misc/Array2DHashSet.expand (1)

Top leaf frames, python-jpype: gc_collect_main.llvm.9478093832837669857 (3); tupletraverse (1); dict_traverse (1); mallinfo2 (1); Assembler::locate_operand (1)

### native (size tiny, status ok, wall 0.22 s in phases, gen 0.01 s, peak RSS 162 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.064 | 0.050 | 0 | 0.78 |
| graph_batch | 0.149 | 0.140 | 15000 | 0.94 |
| verify | 0.004 | 0.010 | 0 | 2.27 |

GC: 1 young, 0 full, pause total 0.005 s = 2.4% of phase wall, max pause 5.2 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 5 | 0.064 | 0.0% | 0.0% | 99.4% | 0.0% | 0.6% |
| verify | 2 | 0.004 | 0.0% | 0.0% | 96.6% | 0.4% | 3.0% |


## ingest_vectors

### jvm (size tiny, status ok, wall 1.17 s in phases, gen 0.01 s, peak RSS 297 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.398 | 0.850 | 0 | 2.13 |
| insert_many | 0.253 | 0.860 | 2000 | 3.40 |
| first_search_graph_build | 0.519 | 2.530 | 1 | 4.87 |

GC: 12 young, 4 full, pause total 0.066 s = 5.7% of phase wall, max pause 16.1 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 261 | 52.9% | 0 | 0.0% |
| engine | 185 | 37.5% | 67 | 69.1% |
| jvm-lib | 25 | 5.1% | 22 | 22.7% |
| python-jpype | 16 | 3.2% | 6 | 6.2% |
| gc | 4 | 0.8% | 0 | 0.0% |
| other | 2 | 0.4% | 2 | 2.1% |

Top leaf frames, engine: jdk/incubator/vector/FloatVector.reduceLanesTemplate (24); io/github/jbellis/jvector/graph/GraphSearcher$$Lambda.0x000000005650d000.mark (8); Unsafe_AllocateInstance (6); io/github/jbellis/jvector/graph/OnHeapGraphIndex$FrozenView.processNeighbors (5); io/github/jbellis/jvector/graph/NodeArray.getNode (5); io/github/jbellis/jvector/graph/OnHeapGraphIndex$ConcurrentGraphIndexView$1.advance (4)

Top leaf frames, python-jpype: gc_collect_main.llvm.9478093832837669857 (5); visit_decref (2); _Py_dg_dtoa (2); dict_traverse (2); BarrierSetNMethod::nmethod_stub_entry_barrier (1); JPMethodDispatch::JPMethodDispatch (1)

### native (size tiny, status ok, wall 0.27 s in phases, gen 0.01 s, peak RSS 159 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| ddl | 0.050 | 0.020 | 0 | 0.40 |
| insert_many | 0.066 | 0.060 | 2000 | 0.91 |
| first_search_graph_build | 0.150 | 0.700 | 1 | 4.67 |

GC: 2 young, 0 full, pause total 0.010 s = 3.7% of phase wall, max pause 5.4 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| ddl | 4 | 0.050 | 0.0% | 0.0% | 99.3% | 0.0% | 0.7% |
| first_search_graph_build | 1 | 0.150 | 0.0% | 0.0% | 3.8% | 96.0% | 0.2% |


## lookups

### jvm (size tiny, status ok, wall 0.93 s in phases, gen 0.00 s, peak RSS 280 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.376 | 1.040 | 800 | 2.77 |
| lookup_by_key | 0.100 | 0.280 | 2000 | 2.79 |
| sql_by_id_first | 0.102 | 0.350 | 2000 | 3.43 |
| index_range_1000_rows | 0.353 | 1.350 | 40 | 3.82 |

GC: 9 young, 9 full, pause total 0.111 s = 11.9% of phase wall, max pause 16.8 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 249 | 64.7% | 0 | 0.0% |
| engine | 70 | 18.2% | 70 | 63.6% |
| jvm-lib | 26 | 6.8% | 26 | 23.6% |
| python-jpype | 22 | 5.7% | 9 | 8.2% |
| gc | 13 | 3.4% | 0 | 0.0% |
| java-glue | 3 | 0.8% | 3 | 2.7% |
| other | 2 | 0.5% | 2 | 1.8% |

Top leaf frames, engine: SymbolTable::do_lookup (4); com/arcadedb/index/lsm/LSMTreeIndexCursor.fetchNext (3); com/arcadedb/query/sql/executor/FilterByTypeStep$1.fetchNextItem (2); com/arcadedb/query/sql/executor/FetchFromIndexStep$1.next (2); InstanceKlass::find_method_index (2); ClassFileParser::skip_over_field_signature (1)

Top leaf frames, java-glue: java/lang/Integer.numberOfLeadingZeros (1); jdk/internal/math/DoubleToDecimal.toChars (1); com/arcadedb/python/TypedRows.nextRows (1)

Top leaf frames, python-jpype: gc_collect_main.llvm.9478093832837669857 (5); _PyEval_EvalFrameDefault (3); visit_reachable (3); visit_decref (2); __memcpy_avx_unaligned_erms (1); _PyObject_Malloc (1)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 1.191 | 78.2% |
| jpype-boundary(incl. Java time) | 0.236 | 15.5% |
| json | 0.036 | 2.3% |
| jpype-python | 0.031 | 2.1% |
| other | 0.030 | 2.0% |

Top functions by tottime: core.py:118(_through_bridge) 0.418s/2440; results.py:410(_to_list_typed) 0.311s/40; core.py:1924(open) 0.196s/1; <built-in method _jpype.startup> 0.166s/1; core.py:1045(lookup_by_key) 0.104s/2400; <built-in method _jpype._getClass> 0.069s/65; results.py:44(hook) 0.039s/40000; core.py:999(close) 0.035s/2

### native (size tiny, status ok, wall 0.41 s in phases, gen 0.00 s, peak RSS 156 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.068 | 0.180 | 800 | 2.64 |
| lookup_by_key | 0.102 | 0.110 | 2000 | 1.07 |
| sql_by_id_first | 0.064 | 0.060 | 2000 | 0.94 |
| index_range_1000_rows | 0.174 | 0.170 | 40 | 0.98 |

GC: 4 young, 0 full, pause total 0.015 s = 3.7% of phase wall, max pause 5.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 800 | 0.068 | 0.3% | 0.8% | 56.4% | 12.9% | 29.4% |
| lookup_by_key | 2000 | 0.102 | 0.4% | 1.2% | 37.9% | 17.7% | 42.8% |
| sql_by_id_first | 2000 | 0.064 | 0.6% | 1.5% | 31.4% | 17.0% | 49.5% |
| index_range_1000_rows | 40 | 0.174 | 0.0% | 0.0% | 1.2% | 19.5% | 79.2% |

Native Java sampler (safepoint-biased, 26 samples, self frames):

| category | samples | share |
|---|---|---|
| runtime/other | 26 | 100.0% |

Top self frames: com.oracle.svm.core.thread.SafepointSlowpath.freezeAtSafepoint (26)

cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):

| category | tottime s | share |
|---|---|---|
| bindings-python | 0.389 | 72.9% |
| json | 0.078 | 14.5% |
| other | 0.055 | 10.3% |
| numpy | 0.006 | 1.2% |
| ctypes-boundary(incl. native time) | 0.006 | 1.1% |

Top functions by tottime: lib.py:245(call_bin) 0.194s/4840; lib.py:233(call) 0.110s/50; decoder.py:344(raw_decode) 0.043s/4890; database.py:465(_exec) 0.013s/4840; codec.py:187(hook) 0.010s/14400; profile_workloads.py:233(lookups) 0.010s/1; codec.py:167(_hook) 0.008s/49680; __init__.py:299(loads) 0.008s/4890


## cypher_2hop

### jvm (size tiny, status ok, wall 0.40 s in phases, gen 0.00 s, peak RSS 213 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.292 | 0.640 | 30 | 2.19 |
| cypher_2hop_count | 0.067 | 0.190 | 150 | 2.84 |
| cypher_2hop_rows | 0.045 | 0.180 | 150 | 4.04 |

GC: 7 young, 2 full, pause total 0.029 s = 7.2% of phase wall, max pause 9.1 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 106 | 57.6% | 0 | 0.0% |
| engine | 44 | 23.9% | 44 | 60.3% |
| jvm-lib | 23 | 12.5% | 23 | 31.5% |
| python-jpype | 7 | 3.8% | 2 | 2.7% |
| other | 3 | 1.6% | 3 | 4.1% |
| java-glue | 1 | 0.5% | 1 | 1.4% |

Top leaf frames, engine: /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (4); SymbolTable::do_lookup (3); __memset_avx2_unaligned_erms (2); StackMapTable::match_stackmap (1); SymbolTable::new_symbol (1); com/arcadedb/database/Binary.<init> (1)

Top leaf frames, java-glue: java/lang/Long.toString (1)

Top leaf frames, python-jpype: visit_reachable (3); gc_collect_main.llvm.9478093832837669857 (2); _PyEval_EvalFrameDefault (1); InstanceKlass::field (1)

### native (size tiny, status ok, wall 0.03 s in phases, gen 0.00 s, peak RSS 108 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.010 | 0.070 | 30 | 6.83 |
| cypher_2hop_count | 0.010 | 0.060 | 150 | 6.17 |
| cypher_2hop_rows | 0.012 | 0.040 | 150 | 3.22 |

GC: 0 young, 0 full, pause total 0.000 s = 0.0% of phase wall, max pause 0.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 30 | 0.010 | 0.1% | 0.4% | 73.4% | 16.3% | 9.8% |
| cypher_2hop_count | 150 | 0.010 | 0.7% | 1.2% | 13.7% | 54.0% | 30.4% |
| cypher_2hop_rows | 150 | 0.012 | 0.6% | 1.1% | 22.3% | 50.4% | 25.6% |


## vector_search

### jvm (size tiny, status ok, wall 0.69 s in phases, gen 0.01 s, peak RSS 240 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.482 | 1.440 | 30 | 2.99 |
| vector_neighbors_res | 0.115 | 0.460 | 150 | 3.99 |
| vector_neighbors_expand | 0.087 | 0.340 | 150 | 3.90 |

GC: 9 young, 5 full, pause total 0.079 s = 11.5% of phase wall, max pause 16.5 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 195 | 63.9% | 0 | 0.0% |
| engine | 63 | 20.7% | 63 | 64.9% |
| jvm-lib | 26 | 8.5% | 26 | 26.8% |
| python-jpype | 16 | 5.2% | 6 | 6.2% |
| gc | 3 | 1.0% | 0 | 0.0% |
| other | 2 | 0.7% | 2 | 2.1% |

Top leaf frames, engine: /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (6); SymbolTable::do_lookup (3); org/agrona/collections/IntHashSet.add (2); jdk/incubator/vector/FloatVector.fromArray0Template (2); __memset_avx2_unaligned_erms (2); java/util/concurrent/atomic/AtomicLong.addAndGet (1)

Top leaf frames, python-jpype: gc_collect_main.llvm.9478093832837669857 (3); visit_reachable (2); deduce_unreachable.warm (2); scan_once_unicode (1); func_traverse (1); _PyEval_EvalFrameDefault (1)

### native (size tiny, status ok, wall 0.16 s in phases, gen 0.01 s, peak RSS 132 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| warmup | 0.029 | 0.040 | 30 | 1.38 |
| vector_neighbors_res | 0.065 | 0.060 | 150 | 0.93 |
| vector_neighbors_expand | 0.065 | 0.070 | 150 | 1.07 |

GC: 0 young, 0 full, pause total 0.000 s = 0.0% of phase wall, max pause 0.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| warmup | 30 | 0.029 | 0.1% | 0.2% | 36.4% | 55.0% | 8.4% |
| vector_neighbors_res | 150 | 0.065 | 0.1% | 0.3% | 1.7% | 83.5% | 14.4% |
| vector_neighbors_expand | 150 | 0.065 | 0.1% | 0.4% | 75.6% | 9.6% | 14.3% |


## mixed

### jvm (size tiny, status ok, wall 4.03 s in phases, gen 0.00 s, peak RSS 410 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 4.034 | 19.960 | 90723 | 4.95 |

GC: 55 young, 14 full, pause total 0.247 s = 6.1% of phase wall, max pause 19.0 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 1177 | 56.9% | 0 | 0.0% |
| engine | 487 | 23.5% | 470 | 60.1% |
| python-jpype | 312 | 15.1% | 258 | 33.0% |
| jvm-lib | 39 | 1.9% | 39 | 5.0% |
| gc | 38 | 1.8% | 0 | 0.0% |
| other | 10 | 0.5% | 9 | 1.2% |
| java-glue | 6 | 0.3% | 6 | 0.8% |

Top leaf frames, engine: __syscall_cancel_arch_end (10); java/util/HashMap.putVal (9); java/util/HashMap.getNode (9); itable stub (6); com/arcadedb/index/lsm/LSMTreeIndexAbstract.compareKey (6); java/util/concurrent/ConcurrentHashMap.get (6)

Top leaf frames, java-glue: com/arcadedb/python/TypedRows.nextRows (2); com/arcadedb/python/RowBatcher.closeDrained (1); java/util/LinkedHashMap.keysToArray (1); jdk/internal/util/DecimalDigits.uncheckedPutCharLatin1 (1); com/arcadedb/python/DbCalls.named (1)

Top leaf frames, python-jpype: _PyEval_EvalFrameDefault (39); __syscall_cancel_arch_end (29); gc_collect_main.llvm.9478093832837669857 (23); pthread_cond_signal@@GLIBC_2.3.2 (14); deduce_unreachable.warm (12); __lll_lock_wake (11)

### native (size tiny, status ok, wall 4.00 s in phases, gen 0.00 s, peak RSS 153 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| mixed_window | 4.001 | 10.030 | 149080 | 2.51 |

GC: 155 young, 1 full, pause total 0.172 s = 4.3% of phase wall, max pause 7.7 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| mixed_window | 147808 | 4.001 | 1.2% | 2.6% | 69.8% | 59.5% | -33.2% |


## coldstart

### jvm (size tiny, status ok, wall 1.08 s in phases, gen 0.00 s, peak RSS 213 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.078 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.507 | 1.090 | 1 | 2.15 |
| first_sql_by_id | 0.251 | 0.640 | 1 | 2.55 |
| second_sql_by_id | 0.000 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.154 | 0.410 | 1 | 2.66 |
| second_cypher_2hop | 0.001 | 0.000 | 1 | 0.00 |
| first_insert_vertex_tx | 0.052 | 0.140 | 1 | 2.70 |
| close | 0.039 | 0.080 | 1 | 2.05 |

GC: 7 young, 4 full, pause total 0.068 s = 6.3% of phase wall, max pause 18.9 ms

async-profiler CPU samples (ctimer, 10 ms; every thread of the process):

| category | samples | share of all | samples (Python-driven threads) | share |
|---|---|---|---|---|
| jit | 111 | 56.3% | 0 | 0.0% |
| engine | 45 | 22.8% | 45 | 60.0% |
| jvm-lib | 27 | 13.7% | 27 | 36.0% |
| python-jpype | 6 | 3.0% | 0 | 0.0% |
| gc | 5 | 2.5% | 0 | 0.0% |
| other | 3 | 1.5% | 3 | 4.0% |

Top leaf frames, engine: /usr/lib/x86_64-linux-gnu/libz.so.1.3.1 (4); inflate (3); SymbolTable::do_lookup (3); __memset_avx2_unaligned_erms (2); ClassVerifier::verify_method (2); org/antlr/v4/runtime/Parser.match (1)

Top leaf frames, python-jpype: gc_collect_main.llvm.9478093832837669857 (3); func_traverse (1); deduce_unreachable.warm (1); visit_decref (1)

### native (size tiny, status ok, wall 0.13 s in phases, gen 0.00 s, peak RSS 117 MiB)

| phase | wall s | process cpu s | ops | cpu/wall |
|---|---|---|---|---|
| import_wheel | 0.092 | 0.000 | 1 | 0.00 |
| open_db_starts_runtime | 0.016 | 0.090 | 1 | 5.66 |
| first_sql_by_id | 0.010 | 0.010 | 1 | 1.04 |
| second_sql_by_id | 0.000 | 0.000 | 1 | 0.00 |
| first_cypher_2hop | 0.007 | 0.010 | 1 | 1.52 |
| second_cypher_2hop | 0.000 | 0.000 | 1 | 0.00 |
| first_insert_vertex_tx | 0.003 | 0.000 | 1 | 0.00 |
| close | 0.005 | 0.000 | 1 | 0.00 |

GC: 0 young, 0 full, pause total 0.000 s = 0.0% of phase wall, max pause 0.0 ms

Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):

| phase | calls | wall s | args | json parse | engine | reply (rows->JSON) | python+ctypes residual |
|---|---|---|---|---|---|---|---|
| first_sql_by_id | 1 | 0.010 | 0.0% | 0.1% | 98.6% | 0.1% | 1.2% |
| second_sql_by_id | 1 | 0.000 | 0.9% | 2.2% | 26.1% | 7.3% | 63.5% |
| first_cypher_2hop | 1 | 0.007 | 0.0% | 0.0% | 88.3% | 10.0% | 1.6% |
| second_cypher_2hop | 1 | 0.000 | 1.5% | 1.4% | 12.0% | 41.3% | 43.8% |
| first_insert_vertex_tx | 1 | 0.003 | 0.0% | 0.0% | 85.9% | 0.0% | 14.0% |


## Hot-spot screen (README rule)

| workload | wheel | kind | verdict | evidence |
|---|---|---|---|---|
| cypher_2hop | native | transport | WATCH | [diag] crossing/transport (args+json+reply+python/ctypes residual) = 64.1% of exec-phase wall (>= 15.0%) |
| ingest_docs | jvm | gc | STUDY | [gc-log] GC pauses 15.9% of wall (>= 10.0%) |
| ingest_docs | jvm | jit | WATCH | [asprof] JIT compiler threads = 54.1% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| ingest_docs | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 23.6% of Python-driven-thread CPU (>= 15.0%) |
| ingest_docs | native | gc | STUDY | [gc-log] GC pauses 14.4% of wall (>= 10.0%) |
| ingest_graph | jvm | jit | WATCH | [asprof] JIT compiler threads = 68.4% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| ingest_vectors | jvm | jit | WATCH | [asprof] JIT compiler threads = 52.9% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| ingest_vectors | native | transport | WATCH | [diag] crossing/transport (args+json+reply+python/ctypes residual) = 72.3% of exec-phase wall (>= 15.0%) |
| lookups | jvm | gc | STUDY | [gc-log] GC pauses 11.9% of wall (>= 10.0%) |
| lookups | jvm | jit | WATCH | [asprof] JIT compiler threads = 64.7% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| lookups | jvm | transport | WATCH | [cprofile] Python-side glue (bindings-python + json + numpy + jpype-python) = 82.6% of profiled time (>= 10.0%) |
| lookups | native | transport | STUDY | [diag] crossing/transport (args+json+reply+python/ctypes residual) = 75.7% of exec-phase wall (>= 15.0%) | [cprofile] Python-side glue (bindings-python + json + numpy + jpype-python) = 88.6% of profiled time (>= 10.0%) |
| mixed | jvm | jit | WATCH | [asprof] JIT compiler threads = 56.9% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| mixed | jvm | transport | WATCH | [asprof] crossing/glue (python-jpype + java-glue) = 33.8% of Python-driven-thread CPU (>= 15.0%) |
| mixed | native | transport | WATCH | [diag] crossing/transport (args+json+reply+python/ctypes residual) = 30.2% of exec-phase wall (>= 15.0%) |
| vector_search | jvm | gc | STUDY | [gc-log] GC pauses 11.5% of wall (>= 10.0%) |
| vector_search | jvm | jit | WATCH | [asprof] JIT compiler threads = 63.9% of all CPU samples (>= 30.0%; warm-up, see jvm-aot studies) |
| vector_search | native | transport | WATCH | [diag] crossing/transport (args+json+reply+python/ctypes residual) = 61.5% of exec-phase wall (>= 15.0%) |

STUDY = two different instruments agree (or the flag is GC share / a failed run); WATCH = one instrument only. Rule text: README.md.
