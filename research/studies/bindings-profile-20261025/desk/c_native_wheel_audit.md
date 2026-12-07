# Native wheel desk audit (origin/native-preview), 2026-10-25

Scope: reading only. No build, no run. Branch read: origin/native-preview. Every file:line below was read in the
branch copy (cat -n of the whole file, so the numbers are file lines).

Path prefixes used below:
- NL = native-spike/src/main/java/org/humemai/nativelib/   (ArcadeNative.java, NativeCodec.java, Json.java, BulkOps.java, Prefetched.java, NativeExtras.java, ArcadeLib.java)
- PY = bindings/python/src/arcadedb_embedded/_native/       (lib.py, codec.py, database.py, records.py, bulk.py, columns.py, extras.py, schema_objects.py, server.py)
- BUILD = native-spike/pom.xml, native-spike/scripts/preview-build.sh, native-spike/src/main/resources/META-INF/native-image/org.humemai/arcadedb-native-lib/{native-image.properties,reachability-metadata.json}

Measured numbers that I copy verbatim (never invented) come from:
- native-preview-20261022/README.md "Levers" (1M rows, cores 12-13, untimed, two runs): per-row commands 28.6 s (phase 7) -> 27.3 (fast param encoding) -> 21.7 (cursor id as a long) -> 19.7 (batched closes), JPype 12.0; insert_many 22.5 s -> 9.1 s with arcadedb_n_insert_rows, JPype 5.0; 200k edges 21.4 s -> 18.6 s.
- native-alloc-20261022/README.md: docs parse only 1260 -> 498 B/row; docs whole path 9286 -> 8344 B/row (-10%); graph edges 1101 -> 555 B/edge.
- native-inline (properties comment, native-image.properties:1-6): jvector scalar force-inline, graph build 94.2 s -> 76.1 s, search 1.07 ms -> 0.89 ms (untimed profile, 50k x 128-d).

---------------------------------------------------------------------------------------------------------
## Part 1. Candidates (ranked by judgment: likely user impact x how sure the cost is x how cheap the fix)
---------------------------------------------------------------------------------------------------------

### N-01  [ingest, per-row commands]  Statement parameters cross as C string -> Java String -> UTF-8 byte[] -> parse
- Evidence: NL/ArcadeNative.java:243 (exec) and :545 (cmd) `final String p = str(params)` (CTypeConversion.toJavaString, :435-437), then :249 / :551 `Json.parse(p, buf.rawValue(), bufFloats)` -> NL/Json.java:63-66 `text.getBytes(StandardCharsets.UTF_8)` -> parse(byte[]). Compare NL/ArcadeNative.java:651-681 `chars()`: insert_rows reads the C string into a reused per-thread byte[] with no String at all.
- Cost: per statement one String decode, one String encode back, two garbage arrays of about the params size; the exact two copies that insert_rows already removed (native-alloc).
- Workload: any statement with parameters: per-row INSERT loads, OLTP lookups, vector search (params carry the vector).
- Prior coverage: PARTLY TRIED. native-alloc-20261022 fixed the insert_rows/exec_many parse (docs parse only 1260 -> 498 B/row) but its harness did not cover the exec/cmd entry points. native-preview-20261022 "fast param encoding" is the Python side only (28.6 -> 27.3 s).
- Expected gain: unmeasured. Related measured: per-row commands 19.7 s vs JPype 12.0 s at 1M rows (native-preview-20261022).
- Cheap probe (untimed): extend native-alloc-20261022/harness/AllocHarness.java to call the cmd body and report allocated bytes per call before/after passing the pointer + length straight to Json.parse(byte[]). Python already knows len(params_bytes).

### N-02  [ingest / OLTP]  Statement text and language are decoded to a new String on every call; no prepared-statement handle
- Evidence: NL/ArcadeNative.java:241-242 (exec) and :543-544 (cmd) `str(language)`, `str(text)`. Python caches the bytes (PY/lib.py:284-291 `bc`) so the same few texts cross a million times, but Java rebuilds a String (and its hash for the engine statement cache) every time. Signature has no statement id: PY/lib.py:158-163.
- Cost: UTF-8 decode + String allocation + String.hashCode per call for text that never changes in a load; language "sql" decoded each time.
- Workload: per-row INSERT/UPDATE/SELECT loops, OLTP point queries.
- Prior coverage: UNTRIED.
- Expected gain: unmeasured.
- Probe: arcadedb_n_diag exec_timers_ns.args bucket (ArcadeNative.java:267) divided by calls = the whole "decode three C strings + handle lookup" cost per call. If it is a small share of wall per call, drop this item.

### N-03  [ingest / OLTP]  Residual per-crossing cost in Python: ctypes argtypes marshalling + encode_params + JSON params
- Evidence: PY/lib.py:294-301 `cmd()` passes 9 arguments (4 of them char*/bytes) through ctypes with argtypes set at :183-197; PY/codec.py:88-109 `encode_params`: `set(map(type, values)) <= plain`, `_dumps({"pos": ...})` per row; PY/database.py:473-483 `lib.bc(text)` on the params text (see N-11). ctypes releases the GIL on each CDLL call.
- Cost: this is where the gap to JPype remains after the phase 7/8 levers: per-row commands 19.7 s vs JPype 12.0 s (native-preview-20261022 ladder). The ladder removed text replies, frees and closes, not the call itself.
- Workload: per-row commands, small transactions, lookups.
- Prior coverage: PARTLY TRIED (ladder above; image variant b with inline flags gave no gain, same README).
- Expected gain: unmeasured.
- Probe: wall_per_call (from the load loop) minus exec_timers_ns (args+json+engine+reply)/calls = Python + ctypes + malloc/free residual. One 100k-row run with before/after diag snapshots, no ab.py needed because it is a decomposition, not a speed claim.

### N-04  [ingest]  insert_many leaves the fast path for rows with datetime, Decimal, bytes, numpy values
- Evidence: PY/database.py:703-727 `_insert_chunk`: `json_bulk_dumps(chunk)` (bindings/python/src/arcadedb_embedded/type_conversion.py:677, ends in `json.dumps(rows, allow_nan=False)`) raises TypeError for datetime/Decimal/bytes/ndarray; line 706-709 turns that into `payload = None`; lines 721-724 then use `_command_many` (PY/database.py:729-746) -> NL/ArcadeNative.java:608-633 `execMany`: whole-payload tree `Json.parse(str(rowsJson))` (:617), then `db.command(lang, sql, map)` per row + cursor drain (:620-626), i.e. `INSERT ... CONTENT :row` per row instead of the newDocument/set/save loop of NL/BulkOps.java:120-131. The Java parser already decodes tagged values D, T, n, b, s (NL/Json.java:441-448) and PY/codec.py:18-64 `_default` already emits them, so the restriction is in the Python JSON check, not in the image (to verify: that Json.rows/object() applies decodeTag to row maps; Json.java lines 330-410 were not read).
- Cost: real datasets almost always have timestamps or decimals; those rows pay SQL command execution + the full-tree parse per chunk instead of the 9.1 s path.
- Workload: insert_many / insert_dataframe / insert_columns fallback with date-time columns; numpy vectors in dict rows also take the "F" list tag (PY/codec.py:52).
- Prior coverage: UNTRIED for the datetime/Decimal case. native-preview-20261022 measured plain scalars only: insert_many 22.5 -> 9.1 s, JPype 5.0.
- Expected gain: unmeasured. The measured contrast available is insert_many 9.1 s (fast path) vs per-row commands 19.7 s (same 1M rows).
- Probe: send one chunk with {"ts": {"\u0001": ["T", "2020-01-01T00:00:00"]}} to arcadedb_n_insert_rows and check it stores a datetime (correctness first); then count crossings and allocated bytes for 10k rows through both paths (AllocHarness).

### N-05  [OLTP / small transactions]  run_in_transaction spends 4 crossings and 4 JSON round trips on the happy path
- Evidence: PY/database.py:593 `_transaction_stack_mark()` (crossing 1, op 3), :596 `begin()` (2), :597 `_transaction_commit_mark()` (3, op 3 again), :599 `commit()` (4). But NL/ArcadeNative.java:193 returns `txState(db)` for every op, and :209 already contains `"commits"`; PY/database.py:547-548 `begin()` discards that reply. Every `_tx` goes `_call` -> `json.loads(lib.call(...))` (PY/database.py:49-53, :541-545).
- Cost: crossing + malloc/free + string_at + decode + json.loads, four times per tiny transaction. commits_at_start is only needed on the exception path.
- Workload: OLTP request handlers, many small transactions, concurrent clients (each crossing also takes the GIL back).
- Prior coverage: UNTRIED (native-scale used bulk-load phases and 1/4/8 threads; the oltp_insert numbers in native-preview are per-row commands inside one transaction).
- Expected gain: unmeasured.
- Probe: count crossings per run_in_transaction call with a wrapper around lib.call (deterministic count: expect 4; the target is 2). Then time with ab.py only if the count changes.

### N-06  [OLTP]  Transaction and close replies are malloc'd JSON text, not integers
- Evidence: NL/ArcadeNative.java:182-197 `tx` returns `out(txState(db))` (string concat -> UTF-8 -> malloc -> byte loop, :683-690); :439-441 `OK()` re-encodes the constant "{\"ok\":true}" and mallocs it each call (used by close :156, rsClose :296, server_stop :375). Python then `string_at` + `.decode` + `json.loads` (PY/lib.py:233-242, PY/database.py:49-53). The arcadedb_n_cmd entry point (:535-583) already shows the cheaper idiom: return a long and keep the error text in a ThreadLocal (:527, :580, :586-590).
- Cost: per begin/commit/rollback/close: three allocations in Java, two in Python, one JSON parse.
- Workload: OLTP; also every bulk commit (small).
- Prior coverage: UNTRIED. The result-transport study in flight concerns query rows, not control replies.
- Expected gain: unmeasured.
- Probe: crossing count and bytes per commit (the reply is "{\"ok\":true,\"active\":false,\"depth\":0,\"commits\":0}" = about 52 bytes plus the malloc/free pair).

### N-07  [vectors]  The query vector is turned into a Python list before the call, which defeats the binary float32 side buffer
- Evidence: PY/schema_objects.py:157-161 `vector = query_vector.tolist() if hasattr(query_vector, "tolist") else list(query_vector)`, then `db.query(..., vector, ...)` (:169-184). In PY/codec.py a list of floats is not "plain" (`_PLAIN`, :67), so `encode_params` goes to `_prep(v)` (:83-85) = one Python call per element, then `json.dumps` formats every float. The binary path exists only for ndarray (PY/codec.py:43-51, tag "B"; NL/Json.java:416-427 reads floats straight from the C buffer, and :255-261 is the fast double parse for the list case). Java then builds ArrayList<Double> and the engine converts to float[].
- Cost: dim Python calls + dim float reprs + dim parses per search. At dim 128-1536 this is paid on every query.
- Workload: vector search (find_nearest, SELECT vectorNeighbors(?,?,?)).
- Prior coverage: UNTRIED for the marshalling. The vector studies (native-vectorapi, native-inline) measured the kernel: search 1.07 ms -> 0.89 ms; ArcadeNative.java:231 "float32 side buffer for numpy float parameters (phase 6)" covered direct db.query(ndarray) only.
- Expected gain: unmeasured. Whether it matters depends on dim relative to the 0.89 ms search.
- Probe: deterministic, no timing: cProfile call count of `_prep` for one find_nearest at dim 768 (expect 768) vs passing the ndarray to db.query directly (expect 0 and a "B" tag in the params). Then diag json bucket per call.

### N-08  [vectors / read result]  find_nearest ships each neighbour's whole record, vector included, to Python
- Evidence: PY/schema_objects.py:186-195: `row.get("record")` is a nested dict wrapped by `_wrap_dict`. Java side: NL/NativeCodec.java:184-185 `value instanceof Document` -> `appendDocument` (:293-309), which appends every property from `doc.getPropertyNames()`, including the float[] vector property; with flag 4 the vector goes to the float tail (NL/ArcadeNative.java:490-510, NativeCodec.java:230-232) and Python does `floats[a:b].tolist()` per vector (PY/codec.py:196-198).
- Cost: k x dim floats per search copied 4 times (FloatSink -> malloc tail -> string_at -> tolist) and boxed into Python floats, then the caller usually reads only RID/id/distance.
- Workload: vector search with k in 10-100 and dim 128-1536.
- Prior coverage: UNTRIED. Not part of the in-flight result-transport item as far as the folder names say (that item is the row JSON path).
- Expected gain: unmeasured.
- Probe: reply byte length and float-tail length for one search (call_bin returns both; PY/lib.py:245-268); compare with `SELECT expand(vectorNeighbors(...))` projected to @rid and distance.
- Caveat: that vectorNeighbors returns the full record with the vector property is inferred from the Python reading code; confirm by looking at the reply.

### N-09  [graph reads / lookups]  RIDs are pasted into SQL text, so every traversal step is a new statement text
- Evidence: PY/records.py:160 `SELECT expand({fn}({args})) FROM {self._rid}` (get_out_edges/in_edges/both_edges), :178 `SELECT expand({fn}()) FROM {self._rid}` (Edge.get_in/get_out), :147 `CREATE EDGE ... FROM {rid} TO {rid}` (new_edge), PY/database.py:644 `SELECT FROM {rid}` (lookup_by_rid). Each distinct RID is a distinct statement text.
- Cost: a statement-text cache miss in the engine (assumption: the engine statement cache is keyed by text; not read here) plus first-batch JSON for 256 rows (`_FIRST_BATCH`, PY/database.py:24) plus pollution of lib._bytes_cache (see N-11). A RID parameter exists: PY/codec.py:24-25 tag "R", NL/Json.java:449-450.
- Workload: graph traversal through the Vertex/Edge objects, lookup_by_rid loops, new_edge loops.
- Prior coverage: PARTLY TRIED for edges (200k edges 21.4 -> 18.6 s, native-preview-20261022; GraphBatch is the intended bulk path, PY/extras.py:101-376). Traversal/lookup loops: UNTRIED.
- Expected gain: unmeasured.
- Probe: count distinct statement texts per 10k traversal calls (expect 10k) and whether `FROM ?` with a RID param is accepted by the SQL parser for expand(outE()) (functional check, untimed).

### N-10  [graph / document writes]  Record-object save echoes the whole record back and update merges all properties
- Evidence: PY/records.py:99-110 `save`: create = `INSERT/CREATE VERTEX ... CONTENT :row` then `.first()` (reads and JSON-encodes the created record), `_adopt` -> `row.to_dict()` (:112-118); update = `UPDATE rid MERGE :row` with the entire property dict (:107-109). `Vertex.new_edge` likewise reads the created edge row (:150-154).
- Cost: reply JSON encode + Python decode of a record the caller already holds; full-props MERGE sends unchanged fields.
- Workload: code that builds data with db.new_vertex()/new_document().set().save() one record at a time (common in notebooks and tests).
- Prior coverage: PARTLY TRIED (phase 7 lazy command rows avoid encoding when nobody reads the row; here `.first()` reads it).
- Expected gain: unmeasured.
- Probe: diag reply bucket per call for save() vs a command whose result is closed unread.

### N-11  [ingest, small]  `_bytes_cache` never evicts and also caches the params JSON of every call
- Evidence: PY/lib.py:281-291: cache fills until 4096 entries, then stops adding (no eviction). PY/database.py:479 `lib.bc(text)` where `text` is the params JSON of each cmd call, which is distinct per row. So the first 4096 rows of a per-row load fill the cache with param texts; later statement texts (a different hot SELECT, N-09 texts) are never cached and are re-encoded on every call.
- Cost: dict lookup + hash of a fresh string per call, 4096 strings kept for nothing, then silent loss of the intended cache.
- Workload: any session that loads rows one by one and then queries.
- Prior coverage: UNTRIED.
- Expected gain: unmeasured, small.
- Probe: print len(lib._bytes_cache) after a 5k-row per-row load (expect 4096), and whether a later new statement text stays uncached.

### N-12  [ingest]  insert_rows: strlen as a Java byte loop, no length argument, extra encode passes
- Evidence: NL/ArcadeNative.java:660-664 `while (p.read(n) != 0) n++` over the whole chunk (a 10k-row JSON chunk is megabytes: `_INSERT_MANY_CHUNK = 10_000`, PY/database.py:22), then `asByteBuffer(p, n).get(b, 0, n)` (:671). The signature carries no length: PY/lib.py:167 `"arcadedb_n_insert_rows": [P, L, S, S]`, although arcadedb_n_insert_cols does pass `bufBytes` (:160, NL/ArcadeNative.java:514-523). Python builds a str with json.dumps and then `.encode` (PY/database.py:706,715 `lib.b(payload)`).
- Cost: one extra full pass over the chunk in Java plus a Python str -> bytes copy; the per-thread scratch avoids allocation (good).
- Workload: insert_many.
- Prior coverage: PARTLY TRIED (native-alloc covered allocation; the strlen pass was not discussed).
- Expected gain: unmeasured. insert_rows has no entry in the diag timers, so its split is currently invisible (see Part 3).
- Probe: add the chunk byte length as an argument and compare allocated bytes/GC counts in the harness; or add a timer around `chars()` plus `Json.rows`.

### N-13  [read, memory]  Streaming APIs materialize the whole result in Python
- Evidence: PY/database.py:275-280 `iter_json_batches` calls `self.to_json_list()` (drains everything, :270-273) and slices; `to_dataframe` (:282-285), `to_columns`/`to_arrow`/`to_polars` (:287-326) start from `_drain_dicts()` (:251-261), i.e. a list of dicts for the full result before any columnar conversion (PY/columns.py builds columns from those rows).
- Cost: peak memory several times the data size for a large analytics read; not streaming despite the batch_size argument.
- Workload: exports, DataFrame loads of 1M+ rows.
- Prior coverage: UNTRIED (adjacent to the in-flight result-transport work, which is about the JSON transport, not about the Python container).
- Expected gain: unmeasured (memory, not speed).
- Probe: peak RSS of `iter_json_batches(10_000)` over a 1M-row query on native vs JPype wheel; expected: native holds all rows.

### N-14  [concurrency, profiling correctness]  The diag timers are plain longs updated by every thread
- Evidence: NL/ArcadeNative.java:232 `static final long[] T = new long[5]`; :266-270 and :572-576 `T[i] += ...` with no atomics, one shared cache line, on every successful exec/cmd; failures skip the update (the catch returns before :266).
- Cost: lost updates (counts and ns under-report with several client threads) and a contended cache line written by all threads on every statement (small).
- Workload: multi-threaded clients (native-scale ran 1/4/8 threads), and any profiling script that trusts exec_timers_ns.
- Prior coverage: UNTRIED.
- Expected gain: unmeasured (correctness of the profiler first).
- Probe: 8 threads x 100k cmd calls, compare diag `calls` with the true count; expect fewer. For the profiling script use single-threaded runs for decompositions.

### N-15  [concurrency]  Thread attach/detach churn for short-lived Python threads
- Evidence: PY/lib.py:222-230 `_thread_handle`: first call on a Python thread does `graal_attach_thread`, stored in a threading.local; PY/lib.py:49-61 `_Thread.__del__` detaches at thread end. Java-side per-thread state is created per thread: NL/ArcadeNative.java:658 `ThreadLocal<Chars>` (64 KB initial), :527 `LAST_ERROR`, NL/NativeCodec.java:123 `SINK`.
- Cost: unmeasured attach cost per new thread; an open transaction on a thread that ends is dropped with the thread (the Java-thread-local transaction context goes away; no rollback call).
- Workload: ThreadPoolExecutor created per request, asyncio.to_thread, web servers that spawn threads.
- Prior coverage: UNTRIED. native-scale-20261022 used long-lived threads.
- Expected gain: unmeasured.
- Probe: 10,000 threads each doing one `SELECT 1`, then the same through a 8-thread pool; count only (RSS, thread count, failures). Second probe: thread that begins a transaction, inserts, exits without commit; reopen and count (expect nothing committed, no crash).

### N-16  [concurrency]  Python UDFs and async callbacks are JSON upcalls under the GIL
- Evidence: NL/NativeExtras.java:73-82 `upcall` (toCString copy + CFunctionPointer invoke + toJavaString reply); :640-654 `PythonFunction.execute` builds JSON for the args of every row, Python json-decodes, replies JSON, Java `Json.parse(reply)` (:650). Async record/edge callbacks use the same path (:359-372). By design the Python side runs on the engine/async thread with the GIL (PY/extras.py:24-66).
- Cost: per call/row: two JSON encodes/decodes + GIL handoff; serializes parallel writers whenever a callback is set.
- Workload: Python functions in SQL; async executor with callbacks.
- Prior coverage: ANSWERED as design (native-spike-20261021/DESIGN-UDF.md) but no cost measurement found in the folders listed.
- Expected gain: not applicable (design limit); a batch form of the upcall is the only lever.
- Probe: rows/s of `SELECT my_udf(x) FROM t` for 100k rows, 1 vs 4 concurrent statements (expect no scaling).

### N-17  [memory]  Per-thread JSON scratch is kept for the life of the thread, up to 32 MB each
- Evidence: NL/ArcadeNative.java:657 `SCRATCH_KEEP = 32 << 20`, :658 `ThreadLocal.withInitial(Chars::new)`, :666-670 grows by doubling and keeps the array (`c.b = b`) when <= 32 MB.
- Cost: each thread that ever ran insert_rows pins its largest chunk x up to 2 in the old generation (large arrays go straight to old gen; threshold noted in gc-survivors-20261023). With 8 loader threads that is up to 256 MB held between loads, never shrunk.
- Workload: multi-threaded loaders, long-lived processes.
- Prior coverage: UNTRIED (gc-survivors/chunk-gc looked at young-GC survivors, not this).
- Expected gain: unmeasured (memory/GC, not speed).
- Probe: RSS and heap after 8 threads each load 1M rows and then sit idle; compare with the same after the threads exit.

### N-18  [robustness]  No isolate tear-down, no atexit close, no shutdown hook
- Evidence: no `graal_tear_down_isolate`, `atexit`, or shutdown-hook code in PY/lib.py, PY/database.py, NL/ArcadeNative.java, NL/NativeExtras.java (grep of the dumped files); `_Thread.__del__` only detaches (PY/lib.py:56-61); `NativeDatabase.__del__` is best effort and swallows errors (PY/database.py:441-445). The isolate is created once (PY/lib.py:137) and never torn down.
- Cost: a database still open (or an async writer queue not drained) at interpreter exit is not closed by the engine; next open depends on WAL recovery. On the JPype wheel the JVM runs shutdown hooks.
- Workload: scripts that exit without close(); crashes; `insert_many(parallel=True)` without wait.
- Prior coverage: UNTRIED.
- Expected gain: not a speed item.
- Probe (untimed, correctness): create db, insert 100k rows with parallel=True, `os._exit(0)` / normal exit without close, reopen, compare counts, note recovery messages and open time; repeat on the JPype wheel as the reference.

### N-19  [robustness]  Out-of-memory handling inside the catch blocks
- Evidence: every entry point is `try { ... } catch (Throwable t) { return err(t); }` (e.g. NL/ArcadeNative.java:135-137, 157-159, 194-196, 272-275). `err` -> `errorJson` (:447-472) -> `out` (:683-690) allocates a StringBuilder, a String, a byte[] and UnmanagedMemory.malloc. After an OutOfMemoryError those allocations can throw again from inside the handler; an exception that leaves a CEntryPoint without an exceptionHandler is fatal for the process (GraalVM behaviour, not in this repo; confirm with a probe). Heap ceiling is fixed at isolate creation (flags only via ARCADEDB_NATIVE_ISOLATE_ARGS, PY/lib.py:115-136).
- Cost: process abort instead of a Python exception on a memory-hungry statement (large JOIN, big vector index build).
- Workload: any large query/build near the heap cap; containers with tight limits.
- Prior coverage: UNTRIED for behaviour. native-maxheap50 (in flight) and native-xms are performance studies.
- Expected gain: not a speed item.
- Probe: ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx256m", `SELECT` that builds a 1M-row list in memory (or load 500k x 768-d vectors): check that an ArcadeDBError reaches Python, the process survives, and the database reopens clean.

### N-20  [robustness]  Handle tables have no owner: cursors survive their database; server-owned handles are never removed
- Evidence: NL/ArcadeNative.java:42-45 three global maps and one shared id counter; :147-160 `close` removes only the DBS entry, open cursors of that database stay in RESULT_SETS until Python closes them (there is no per-database list); :382-393 `serverDb` calls `registered(db)` for every get_database (new id each call); PY/database.py:406-409 closes a server-owned handle without calling arcadedb_n_close, so that DBS entry is never removed. Leaked cursor: `NativeResultSet.close` only closes if `_more and _rs` (PY/database.py:222-232), and pending closes sit in a 64-entry list (PY/lib.py:309-333).
- Cost: monotonic growth of DBS per get_database call (small entries, holds Database refs); cursors of a closed database pin engine objects.
- Workload: servers that call get_database per request; test suites that open/close thousands of databases.
- Prior coverage: UNTRIED.
- Expected gain: not a speed item.
- Probe: 1M x `server.get_database("x")` and watch RSS/heap; open a cursor, close the database, check the Java side still lists it (needs a count in diag).

### N-21  [robustness]  Reflection/metadata gaps are checked against upstream's image, not against this wheel
- Evidence: native-server-diff-20261022 replayed 893 + 206 statements against arcadedata/arcadedb:26.10.2-native (README rows 2 and 6: geo functions fail with NoClassDefFoundError GeoUtils; one IN-subquery timed out). This wheel uses its own metadata: BUILD reachability-metadata.json has 819 reflection entries (counted with a JSON script: allDeclaredFields 246, com.arcadedb.query.sql 220, spatial4j about 24, no entry whose name contains "geo."), 58 resources, no JNI/serialization/bundles. The SqlAstInspector hole (native-inspector-20261022) was caused by missing allDeclaredFields on the SQL parser classes; this metadata does have about 220 such entries, but nobody replayed the diff set through the embedded wheel (srvdiff.py talks HTTP).
- Cost: silent wrong behaviour or NoClassDefFoundError for rarely used functions.
- Workload: geo.*, rarely used SQL functions/methods, Lucene full-text, Cypher corners, import/export formats.
- Prior coverage: PARTLY TRIED (upstream image only).
- Expected gain: not a speed item.
- Probe: run native-server-diff-20261022/names.json function/method names and the ops set through db.query on the native wheel and on the JPype wheel, diff the results (srvdiff `ops` can be reused, transport swapped). Untimed.

### N-22  [robustness]  Known unsupported features a user can hit
- Evidence: README of the wheel ("Not supported yet"), PY/__init__.py:7-10, `not_yet()` call sites: PY/schema_objects.py:154 and :202 (find_nearest_approximate over PRODUCT quantization), :220 (VectorIndex.get_stats), :226 (get_metadata of an index this session did not create), PY/extras.py:677 (AsyncExecutor.transaction), PY/records.py:87 and PY/database.py:830 (Java objects). Engine modules removed in BUILD pom.xml:43-59 (gremlin, grpcw, ha-raft, metrics, mongodbw, tracing, polyglot/JS). NL/ArcadeNative.java:47-52 turns the polyglot engine off.
- Cost: PQ-quantized vector indexes can be created (METADATA, PY/schema_objects.py:363) but the approximate/PQ accessors raise; vector benchmarks over PQ on native are limited to the SQL vectorNeighbors path.
- Workload: PQ vector studies, HA/Raft users, Gremlin users.
- Prior coverage: ANSWERED as scope (README). The PQ interaction with the NONE-vs-jvector-PQ study plan is the item to note.
- Expected gain: not applicable.
- Probe: create a PQ index and run SELECT vectorNeighbors on native vs JPype, compare result sets and recall (functional).

### N-23  [startup]  Class initialization policy and image content
- Evidence: BUILD pom.xml:319-321 lists only `org.wildfly.common.net.HostName` (run time) and jvector FastMode/FfmKernels + slf4j (build time) as explicit init choices; everything else follows the GraalVM default. NL/ArcadeNative.java:47-60 static blocks run at first call; open path builds DatabaseFactory per call (:126). Metadata still lists gRPC netty, Ratis, Mongo wire and Lucene entries (JSON counts: io.grpc.netty.shaded 45, org.apache.ratis.thirdparty 56, de.bwaldvogel.mongo.wire 5, org.apache.lucene.analysis 64) although the pom excludes grpcw, ha-raft and mongodbw (pom.xml:44, 49, 51); either stale or reachable through arcadedb-server (pom.xml:64).
- Cost: cold_create / cold_first_query / image size (wheel is 40.4 MB, native-preview-20261022 README).
- Workload: short scripts, CLI use, test suites that open many processes.
- Prior coverage: PARTLY TRIED: native-ab-20261022 and native-compat-ab-laptop-20261023 measured cold figures against JPype; no build-time-init variant was tried; native-xms-ab (-Xms256m) is not a startup lever (cold_create B/A 0.995 CI [0.979, 1.035]).
- Expected gain: unmeasured.
- Probe: ARCADEDB_NATIVE_SAMPLE=1 around the first open + first query (sampler, Part 3) to see which static-init frames dominate; pom `--emit=build-report` is already available (pom.xml:339) for the image-heap breakdown.

### N-24  [build hygiene]  The pom default is -Os; the shipped recipe passes -O2
- Evidence: BUILD pom.xml:18 `<native.opt>-Os</native.opt>`; preview-build.sh:30 passes `-Dnative.opt=-O2`; no other path in the workflows or build_wheel.py sets it (only preview-build.sh at .github/workflows/native-preview.yml:275, :295).
- Cost: any image built by plain `mvn package` is a smaller/slower image than the wheel; a benchmark on it is not the wheel.
- Workload: local builds, new CI jobs.
- Prior coverage: -O3/-march is in flight (native-opt-ab-laptop-20261025); the default itself is not covered. Hash pinning of the arms (PIN/SHA256SUMS in the A/B folders) already protects the studies.
- Expected gain: not applicable. Change: make -O2 the pom default.
- Probe: grep `Optimization level` in build logs of whichever images the studies used.

### N-25  [error propagation]  Errors carry class + message chain only
- Evidence: NL/ArcadeNative.java:447-472 (chain depth 16, messages only, no stack); PY/database.py:30-47 builds ArcadeDBError with `.native = reply` and `.java_chain`. BUILD pom.xml:315 `-H:+ReportExceptionStackTraces` affects build-time errors only.
- Cost: no Java stack for an engine bug on native; harder to file upstream issues.
- Workload: any failure triage.
- Prior coverage: UNTRIED.
- Expected gain: not a speed item.
- Probe: add `"stack":` for the top 8 frames under an env switch and compare one known failing statement.

---------------------------------------------------------------------------------------------------------
## Part 2. In flight or answered: listed so they are not re-reported (not studied here)
---------------------------------------------------------------------------------------------------------
| id | item | evidence (file:line) | status |
|---|---|---|---|
| R-1 | out(): reply copied byte by byte into malloc'd memory | NL/ArcadeNative.java:683-690 (also :503-509 header loop and :508-509 float loop) | in flight (native-result-transport-20261025 / native-json-transport-20261025) |
| R-2 | Python reply handling: `string_at` + `.decode` (call) and `string_at` + slice + decode (call_bin) | PY/lib.py:239, 253-268 | in flight (same) |
| R-3 | `json.loads(object_hook=_hook)` runs a Python function for every row object | PY/codec.py:167-185 | in flight (same) |
| R-4 | Row JSON building: per-char quote with `Integer.toHexString` for every surrogate (emoji) char, getPropertyNames/Optional per row | NL/NativeCodec.java:365-384, :95-120 | in flight (same) |
| R-5 | batchOf: StringBuilder up to 4M chars -> toString -> getBytes -> malloc; `sb.replace(...,"0")` shifts the tail; cursor id registered before knowing the batch drains | NL/NativeCodec.java:44,80; NL/ArcadeNative.java:299-318, 683 | in flight (same); GC angle also in native-chunk-gc/gc-survivors |
| R-6 | float tail: `reply.substring + concat + getBytes` (3 copies) then per-float write loop | NL/ArcadeNative.java:500-509 | in flight (same) |
| R-7 | Columnar insert: `new float[dims]` and one MutableDocument per row | NL/BulkOps.java:79-98 | in flight (humemai#514, native-columnar-*) |
| R-8 | Commit size / chunk size effect on young GC | PY/database.py:22, 660-701 | in flight (native-commitsize-ab-laptop-20261025; chunk-gc untimed) |
| R-9 | -O3 / -march=x86-64-v3 | BUILD preview-build.sh:16,27 | in flight (native-opt-ab-laptop-20261025); compat-vs-v3 untimed ladder in native-preview-20261022: oltp_insert_100k_s median C/V 1.086 |
| R-10 | Max heap 50% | isolate args PY/lib.py:115-136 | in flight (native-maxheap50-ab-laptop-20261025) |
| R-11 | GC toolchain (Serial only on CE) | native-scale-20261022 "What GraalVM CE allows" | decided: no switch |
| R-12 | -Xms256m | | answered: native-xms-ab-laptop-20261023 post-hoc B vs A: large_docs_ms 0.906 (CI [0.902, 0.914]), peak_rss_oltp_mib 1.244; not adopted as a rule |
| R-13 | Allocation on bulk paths | NL/Json.java:36-47, 255-261 (double fast path, key cache); NL/BulkOps.java:120-131 | answered: native-alloc-20261022 |
| R-14 | Vector kernels: Vector API off (oracle/graal#14751), Highway over FFM, scalar force-inline | BUILD native-image.properties:7, preview-build.sh:27 | answered: native-vectorapi-20261022, native-inline-ab-laptop-20261023 |
| R-15 | SqlAstInspector reflection hole | | answered/draft: native-inspector-20261022 |
| R-16 | Server heap defaults | | answered: native-server-heap-20261023 |

---------------------------------------------------------------------------------------------------------
## Part 3. Tooling for a profiling script (verified by reading)
---------------------------------------------------------------------------------------------------------
Python glue (repo-relative, on origin/native-preview):
- bindings/python/src/arcadedb_embedded/_native/lib.py   (ctypes loader, call/call_bin/cmd, close batching, diag())
- bindings/python/src/arcadedb_embedded/_native/database.py (NativeDatabase, NativeResultSet, insert_many, run_in_transaction)
- bindings/python/src/arcadedb_embedded/_native/codec.py (params out, rows in)
- also: _native/records.py, bulk.py, columns.py, extras.py, schema_objects.py, server.py, __init__.py
- bindings/python/src/arcadedb_embedded/type_conversion.py:677 json_bulk_dumps (shared with JPype)
- In the wheel the import name is `arcadedb_native` (wheel README line 25, bindings/python/native-wheel/README.md); the `_native` sub-package should be the same files (not verified).

Java entry points: native-spike/src/main/java/org/humemai/nativelib/{ArcadeNative,NativeCodec,Json,BulkOps,Prefetched,NativeExtras,ArcadeLib}.java

Timer API:
- Name: entry point `arcadedb_n_diag` (NL/ArcadeNative.java:396-424). Python: `lib.diag()` (PY/lib.py:336-338) -> dict.
- How enabled: always on, no switch, no reset. The counters are cumulative since isolate creation, so take a snapshot before and after the region and subtract.
- Reports: `java`, `vector_module`, `cpus`, `max_heap`, `exec_timers_ns` = {`calls`, `args`, `json`, `engine`, `reply`} (ns, summed), `provider` (jvector VectorizationProvider class), `util_support` (VectorUtilSupport class), `isa` (Highway tier, else "null").
- What the buckets are (NL/ArcadeNative.java:239-270 exec; :541-576 cmd):
  - args = db handle lookup + str() of language, text, params (t1 - t0)
  - json = Json.parse of params (t2 - t1; 0 when params empty)
  - engine = db.query/db.command call until it returns the ResultSet (t3 - t2); includes parse/plan and, for commands, the work done before the first row
  - reply = exec: replyOf/batch (JSON encoding of up to `max` rows, or the lazy Prefetched wrapper when flags bit 1); cmd: `new Prefetched(rs, max)` which PULLS up to `max` (256) rows from the engine, no encoding (t4 - t3)
  - calls = successful exec + cmd calls only. NOT counted: arcadedb_n_next, tx, insert_rows, insert_cols, exec_many, failed calls (catch returns before the update).
- Caveats: not thread-safe (N-14), so decompose single-threaded; includes 5 System.nanoTime calls per statement.
- Sampler (CPU profile without perf): env `ARCADEDB_NATIVE_SAMPLE=<ms>` read in the static initializer of ArcadeNative (NL/ArcadeNative.java:71-99), so set it BEFORE the first native call (before the first database op). A daemon thread calls Thread.getAllStackTraces every <ms> (safepoint-biased, perturbs the run) and counts the top frame per RUNNABLE thread (`self`) and each distinct frame among the top 40 (`incl`). Dump: entry `arcadedb_n_sample_dump` (NL/ArcadeNative.java:101-118) returns {"ok":true,"samples":n,"self":[[frame,count],..70],"incl":[...]}; no Python wrapper, call `json.loads(lib.call("arcadedb_n_sample_dump"))` (the signature is registered at PY/lib.py:172).
- Run-time switches useful for A/B inside one image (all read at import/load): ARCADEDB_NATIVE_CMD, ARCADEDB_NATIVE_CLOSE_BATCH, ARCADEDB_NATIVE_FASTENC, ARCADEDB_NATIVE_INSERT_ROWS, ARCADEDB_NATIVE_EXEC_MANY, ARCADEDB_NATIVE_BINARY (PY/lib.py:19-30), ARCADEDB_NATIVE_BULK (PY/bulk.py:16), ARCADEDB_NATIVE_LAZY_CMD and ARCADEDB_NATIVE_BIN_REPLY (PY/database.py:20-21), ARCADEDB_NATIVE_ISOLATE_ARGS = run-time image options (PY/lib.py:115-136, e.g. -Xmx, -Xms, -XX:MaximumYoungGenerationSizePercent), ARCADEDB_VECTOR_PROVIDER = native|panama|default (NL/ArcadeNative.java:54-60), ARCADEDB_NATIVE_LIB / ARCADEDB_NATIVE_LIBDIR, ARCADEDB_NATIVE_SKIP_CPU_CHECK.
- Gaps worth adding if the script needs them: a timer for insert_rows / next / tx (they are invisible in `exec_timers_ns`), an atomic counter set, and a reset entry point.

Not read (outside the call budget): NL/Json.java:330-410 (object/array/tag dispatch), NL/NativeExtras.java:100-340 and 388-520, PY/columns.py, PY/server.py, PY/extras.py bodies, native-spike/src/main/java/io/github/jbellis/jvector/vector/cnative/*, the ab-score tables of native-ab / native-compat / native-scale (verdicts of those studies are taken from folder names and the lines quoted above only).
