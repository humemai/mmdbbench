# Native backend, phase 2 (2026-10-21)

Branch `native-spike` (humemai/arcadedb-embedded-python), nothing merged, no PR. Library builds: CI runs 39597732490, 39600560095 (parity lib), 39601430194 (`-H:+VectorAPISupport` try). Local native builds were not possible (no GraalVM on the laptop); only javac checks ran locally. Everything below is untimed for claims except where an ab.py run is named.

## What exists
- Java (`native-spike/src/main/java/org/humemai/nativelib/`): `ArcadeNative` (entry points `arcadedb_n_open|close|info|tx|exec|next|rs_close|server_start|server_stop|server_db|diag`, every reply a JSON text, errors as `{ok:false,error,cls,chain,retry,retry_ms}`), `NativeCodec` (typed rows: BigDecimal, BigInteger, dates, datetimes, sets, RIDs, NaN/inf, non-string-key maps, vectors as lists; one tagged-JSON scheme, no JVM side array), `Json` (strict reader for parameters). Cursor API: `exec` returns the first batch (256 rows), `next` the following ones (2,048), engine errors met while rows are read travel with the batch and are raised at read time, as on JPype. The old spike entry points are untouched.
- Python (`bindings/python/src/arcadedb_embedded/_native/`, selected by `ARCADEDB_BACKEND=native`, library via `ARCADEDB_NATIVE_LIB` or next to the module): `NativeDatabase` (create/open/read-only/close/drop, query/command SQL + openCypher, positional and named params, begin/commit/rollback, `transaction()`, `run_in_transaction` with retry verdicts from the Java exception chain, `count_type`, `lookup_by_rid|key`, `insert_many` over `INSERT ... CONTENT :row`), `NativeResultSet`/`NativeResult` (same Python values as the JPype path; RID as a `RID` object that goes back out as a link), `NativeServer` (HTTP/Studio/plugins by config; `get_database`/`create_database`), a SQL-backed `schema` subset (create/get_or_create/exists/drop type, property, index), per-thread `graal_attach_thread`. Errors are `ArcadeDBError` with the JPype wording (`Query failed: <java class>: <message>`, cause chain in `.java_chain`). Dispatch is two `__new__` hooks in `core.DatabaseFactory` and `server.ArcadeDBServer`; the JPype path is unchanged (test_core + test_parameter_binding re-run green).
- Not on native yet (raise `NotOnNativeYet`): Python UDFs and record callbacks, `GraphBatch`, `AsyncExecutor` (and `insert_many(parallel=True)`), `new_vertex`/`new_document` and the Document/Vertex/Edge wrappers, `Result.get_vertex|edge|element`, Schema methods that return Java objects (`get_type`, `get_index_by_name`, ...), `create_vector_index`, `insert_columns|dataframe|arrow`, `to_columns|to_arrow|to_polars|iter_chunks` (binary/Arrow path is a later step, not started), `import_documents`, `export_database|export_to_csv`, `get_java_database`, JVM settings (`jvm_kwargs` is ignored with a warning).

## Build
`-Os --no-fallback -march=compatibility`, GraalVM CE 25.0.2, workflow `native-spike.yml` (compat build only now, smoke 3x green). 107.5 MB .so, 38.0 MB zipped, 149-243 s build on the runner. Added spatial4j reflection metadata (geo SQL failed with `ShapeFactoryImpl needs a constructor` and `NoClassDefFoundError GeoUtils` before). `-H:+VectorAPISupport` is accepted by CE 25.0.2 (.so 99.8 MB) but did not help the vector check, so it is dropped.

## Parity (bindings/python/tests, `parity.py`, one process per file, library of run 39600560095)
70 files run (9 JVM/JPype-wheel files are not collected on native: test_jvm, test_jvm_args, test_jvm_payload, test_jar_provenance, test_java_package_shadowing, test_wheel_platform_tag, test_wheel_size, test_server_packaging, test_runtime_cache).

| | tests |
|---|---|
| passed | 488 |
| failed | 6 |
| not on native yet (skip, `NOTYET`) | 483 |
| not applicable, test uses the JVM/bridge directly (`NA-JVM`) | 110 |
| other skip | 1 |

Per file: `parity-native.tsv` (columns passed, failed, error, notyet, na_jvm, skipped). Biggest NOTYET groups: `new_vertex` 110, `create_vector_index` 59, GraphBatch 47, `new_document` 45, AsyncExecutor 35, `to_columns` 35, `insert_columns` 27, `to_arrow` 20, import 14, export 12. The 6 failures: `test_bulk_json_paths` x5 (integers beyond 64 bits are not refused, non-str dict keys come back as str), `test_dml_plan_cache_known_issues::test_named_parameters_bound_by_position` (an engine named-parameter order quirk; the native image binds differently from the JPype run, not investigated). NA-JVM is decided by failure text (JVMNotRunning, bridge classes, `_java_db`, injected KeyboardInterrupt) in `tests/conftest.py` (`NATIVE_JVM_MARKERS`), so it is an upper bound on what is truly about JPype; 110 tests is the number to audit before any claim. Server mode: test_server, test_server_http_endpoints, test_server_patterns pass; wire-protocol file passes except tests that read engine classes through the JVM.

## Vector check (direction only, `vector_check.py`, 100k x 128-d random float32, LSM_VECTOR EUCLIDEAN, 1,000 searches k=10, cores 12-13, nice 10, not ab.py, one run each)
| | JPype | native (run2) | native (VectorAPISupport) |
|---|---|---|---|
| load 100k inserts (s) | 8.8 | 24.4 | 28.0 |
| index build (s) | 122.6 | 179.6 | 247.1 |
| 1,000 searches (s) | 1.28 | 2.42 | 2.81 |

Provider: JPype logs `Java incubating Vector API enabled. Using PanamaVectorizationProvider` and `Preferred f32 species is 256`. Native logs nothing at run time; `arcadedb_n_diag` reports `jdk.incubator.vector` present, `PanamaVectorizationProvider` and `PanamaVectorUtilSupport` selected. So the same classes are chosen, but a native image has no JIT intrinsics for the Vector API, and the 1.5-1.9x gap (and 2.8x on load, where the cost is also the float-list JSON) says the math runs the Java fallback loops, i.e. scalar. Direction: native is slower on vectors today; `-H:+VectorAPISupport` did not change that. Upstream ArcadeData/arcadedb#10072 is the same finding.

## ab.py comparison, ready to run (not run)
`repros/native-ab-20261021/native_ab.py --cores 12,13 --work DIR --src <worktree>/bindings/python/src --lib <libarcadedb.so> [--python PY]` (dry check: `--dry`, passed on cores 12-13, sizes tiny, no figure). Arms A = JPype, B = native, same Python and source, `taskset` on the same cores (parametrized for mini's P-cores), fresh process per run, interleaved A B / B A, round 0 warm-up, `quiet_gate.py 30 900` + thermal gate before every run, sidecar t0/t1/pkg_c/throttle_ms, `ab.py --noise` verdict, rounds continue to 10 clean pairs or round 20, resumable. Figures: `cold_open_first_query` (import + library/JVM start + open + first query), `point_lookup` (20k indexed lookups), `batch_insert_100k` (100k parameterized INSERTs, 10k per transaction), `tpch_agg` (Q1-shaped GROUP BY over 300k rows x5), `vector_search` (1,000 vectorNeighbors, 20k x 128-d), `cypher_2hop` (500 two-hop counts). `prep.py` builds the one shared database (JPype arm, DSL only). B/A above 1 means native slower. Thermal zone path via `--thermal-zone` (mini differs). JPype heap is the bindings default; native heap is the isolate default (80% of RAM): set both explicitly on mini before the real run.

## Blockers for the Nov 1 go/no-go
1. Feature gate: 483 tests (about 44%) need Java-object APIs; the big ones are record wrappers (`new_vertex`/`new_document`, 155), GraphBatch, async executor, columnar/Arrow, vector-index wrapper, import/export. UDFs and callbacks are not started (they need Python callbacks from inside the image). Most wrappers can be re-expressed in DSL or the cursor API, but it is real work; the columnar/Arrow path needs a binary format.
2. Speed gate: vectors 1.5-1.9x slower with the same provider classes; no SIMD in the image. Candidates: jvector's FFM/Highway path, Oracle GraalVM with PGO. Per-call overhead and parameter encoding (JSON of lists) shows in the load figure; a binary parameter path is likely needed. No ab.py figure exists yet.
3. Server mode: HTTP/Studio pass; Postgres/Redis/Bolt/GraphQL/MCP plugins not exercised in the image; GraalJS absent (JS functions fail).
4. Platforms: only linux x86_64 built (macOS arm64, Windows, linux aarch64 untested). Isolate heap/GC settings untuned. Semantic gaps: >64-bit ints, non-string map keys in parameters (JSON), `RID` is a class, not the engine object.
