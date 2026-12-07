# Best practices for fast, correct Python bindings to an embedded or native database, mapped onto our two wheels (research, 2026-11-09)

Scope: web research plus code reading only. Nothing was changed, built, benchmarked or run on the mini. No new timing claim is made: every number below is a source's own or is marked as a need to measure.

Marks: SOURCE (url) = read on 2026-11-09 and quoted or paraphrased closely; CODE (file:line) = read in tag `26.11.1` (`2f28a32`) of `$REPOS/humemai/arcadedb-python` (`git show 26.11.1:path`); OPINION = my inference, needs the check named. Where I rely on an earlier note without re-reading the code I say "per <note>".

Path shorthand: N/ = `src/arcadedb/_native/`, J/ = `src/arcadedb/`, G/ = `native/src/main/java/org/humemai/nativelib/`, B/ = `src/java/com/arcadedb/python/`. "native" = the `arcadedb` wheel (GraalVM image, ctypes). "jvm" = the `arcadedb-jvm` wheel (JPype plus bridge jar).

Builds on, not repeated: `native-wheel-large-result-analysis-20261109.md` (NWL), `jvm-wheel-small-result-analysis-20261109.md`, `bindings-parity-audit-20261109.md`, `embedded-cells-read-path-exposure-20261109.md`, `bindings-write-path-audit-20261109.md` (WPA, W1 to W10).

## 0. Sources read (all on 2026-11-09)

| id | url | note |
|---|---|---|
| S1 | https://arrow.apache.org/docs/format/CDataInterface.html | C Data Interface spec |
| S2 | https://arrow.apache.org/docs/format/CStreamInterface.html | C Stream Interface spec |
| S3 | https://arrow.apache.org/docs/format/CDataInterface/PyCapsuleInterface.html | PyCapsule protocol |
| S4 | https://arrow.apache.org/java/current/cdata.html | Java C Data docs (the older `/docs/java/cdata.html` URL is a 404) |
| S5 | https://arrow.apache.org/java/current/reference/org.apache.arrow.c/org/apache/arrow/c/Data.html | Java `Data` class summary |
| S6 | https://arrow.apache.org/docs/python/integration/python_java.html | Python and Java in one process (JPype); page text truncated at 100000 chars, the Java half of the example was not read |
| S7 | https://arrow.apache.org/adbc/current/format/specification.html | ADBC specification |
| S8 | https://arrow.apache.org/adbc/current/python/quickstart.html | ADBC Python quickstart |
| S9 | https://arrow.apache.org/adbc/current/python/api/adbc_driver_manager.html | ADBC `Cursor.adbc_ingest`, fetch methods |
| S10 | https://arrow.apache.org/blog/2023/01/05/introducing-arrow-adbc/ | ADBC announcement (qualitative, no benchmark) |
| S11 | https://arrow.apache.org/docs/format/FlightSql.html | Flight SQL |
| S12 | https://duckdb.org/docs/2.0/clients/python/data_ingestion.html | DuckDB Python ingestion (the `/docs/stable/` URL is a redirect stub) |
| S13 | https://duckdb.org/docs/2.0/data/appender.html | DuckDB appender |
| S14 | https://duckdb.org/docs/2.0/guides/python/export_arrow.html | DuckDB Arrow export |
| S15 | https://docs.pola.rs/api/python/stable/reference/api/polars.read_database.html | Polars `read_database` |
| S16 | https://jpype.readthedocs.io/en/latest/userguide.html | JPype user guide, characters 0 to 200000 of 257759 |
| S17 | https://www.psycopg.org/psycopg3/docs/basic/copy.html | psycopg 3 COPY |
| S18 | https://www.psycopg.org/psycopg3/docs/advanced/pipeline.html | psycopg 3 pipeline mode |
| S19 | https://clickhouse.com/docs/best-practices/selecting-an-insert-strategy | ClickHouse insert strategy |
| S20 | https://clickhouse.com/docs/integrations/python | ClickHouse Connect intro (no method list on this page) |
| S21 | https://www.vldb.org/pvldb/vol10/p1022-muehleisen.pdf | Muehleisen and Raasveldt, "Don't Hold My Data Hostage", VLDB 2017; read as PDF text via `pdftotext` |
| S22 | https://www.graalvm.org/latest/reference-manual/native-image/guides/build-native-shared-library/ | native shared library |
| S23 | https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/MemoryManagement/ | Native Image memory management |
| S24 | https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/PGO/ | PGO |
| S25 | https://peps.python.org/pep-0249/ | PEP 249 |
| S26 | https://peps.python.org/pep-3118/ | PEP 3118 (page says historical) |
| S27 | https://cffi.readthedocs.io/en/stable/ref.html | cffi reference |
| S28 | https://docs.python.org/3/library/ctypes.html | ctypes, characters 0 to 100000 of 151277 |
| S29 | https://arrow.apache.org/docs/python/generated/pyarrow.foreign_buffer.html | `pyarrow.foreign_buffer` |
| S30 | https://arrow.apache.org/docs/python/generated/pyarrow.RecordBatchReader.html | `pyarrow.RecordBatchReader` |

Not found or not usable: a DuckDB appender versus INSERT comparison (S13 makes no comparison); a quantified JPype per-call cost (S16 gives none); thread-safety text in the C Data spec (S1 has none); ClickHouse Connect method list (S20 page lacks it); the SQLite ADBC driver internals (S8 only uses it). Nothing below leans on those.

## 1. Practices per topic

### 1. Arrow C Data and C Stream Interfaces

- SOURCE (S1): the goal is "Enable integration without an explicit dependency (either at compile-time or runtime) on the Arrow software project." Its own example is a database engine that exposes Arrow results "without including the Arrow C++ headers or linking with the Arrow DLLs." Zero-copy by design.
- SOURCE (S1): ownership is by release callback. "Consumers MUST call a base structure's release callback when they won't be using it anymore"; the producer's callback "MUST walk all children structures" and "free any data area directly owned by the structure"; a released structure has a NULL release callback; a consumer that moves a struct marks the source released without calling release. "Any data pointed to by the struct MUST be allocated and maintained by the producer." Buffer alignment is recommended, not required, and consumers may refuse unaligned memory.
- SOURCE (S2): `ArrowArrayStream` is a "blocking pull-style iteration function" (`get_schema`, `get_next`, `get_last_error`, `release`); an array returned with a NULL release callback is the end of the stream; "the stream source is not assumed to be thread-safe." Its stated use case includes a database API returning "the result set as a Arrow C stream".
- SOURCE (S3): Python libraries export through `__arrow_c_schema__`, `__arrow_c_array__`, `__arrow_c_stream__`, as PyCapsules named `arrow_schema`, `arrow_array`, `arrow_array_stream`; the capsule destructor releases unconsumed data; the point is that "any library" can export Arrow data without pyarrow. `requested_schema` is best-effort.
- SOURCE (S30): `RecordBatchReader.from_stream` accepts "objects that have a `__arrow_c_stream__` method"; `_import_from_c` and `_export_to_c` exist but "this interface is intended for expert users."
- SOURCE (S29): `pyarrow.foreign_buffer(address, size, base=None)` wraps an existing address, and "the base object will be kept alive as long as this buffer is alive." This is the zero-copy import of a native result buffer with an owner.
- SOURCE (S4, S5): the Java library exports through `org.apache.arrow.c.Data` (`exportVectorSchemaRoot`, `exportVector`, `exportTable`, `exportArrayStream` "Export a reader as an ArrowArrayStream using the C Stream Interface"), needs an Arrow `BufferAllocator` and the `arrow-c-data` artifact; S4 says its Java-to-C++ example uses JNI to call Java but "transfers data (zero-copy) via the C Data Interface instead."
- SOURCE (S6): in one process Python and Java exchange arrays by address: Python allocates `ArrowArray`/`ArrowSchema` structs, passes their integer addresses to Java, Java fills them; "it only works on a JVM running within the same process like JPype"; it needs `cffi` installed and a Java build with `mvn -Parrow-c-data`.
- OPINION: our native library is a GraalVM image with no Arrow Java inside, so a native Arrow producer means writing the two C structs in the glue (`@CStruct`, `UnmanagedMemory`) and a release callback exported as a function pointer. That is feasible in principle but I have not seen it done under native-image; it needs a one-day spike before it is promised. The cheap standard-conforming step is Python-level: build `pa.RecordBatchReader.from_batches(schema, generator)` and expose `__arrow_c_stream__` on our result set (S3, S30), which every Arrow consumer then reads without a copy of our own.
- OPINION: for the jvm wheel Arrow Java adds jars (vector, memory, c-data) and a conversion into Arrow vectors that `ColumnBatcher` already avoids by writing Arrow-like buffers (CODE B/ColumnBatcher.java:1-22). I would not add it.

### 2. ADBC, DuckDB, SQLite, Polars and pandas

- SOURCE (S10): ADBC is "a columnar, minimal-overhead alternative to JDBC/ODBC"; it "can pass through Arrow data with no overhead thanks to the C Data Interface"; it "does not replace Flight SQL, but instead complements it" (Flight SQL is the wire protocol). The post has no benchmark numbers or method.
- SOURCE (S7): results are read like "what many Arrow libraries call a RecordBatchReader"; bulk ingest is "explicit facilities to ingest batches of Arrow data into a database table"; modes include `replace` and `create_append`; a driver may expose partitioned result sets. S7 does not state thread safety.
- SOURCE (S9): `Cursor.adbc_ingest(table_name, data, mode='create', ...)` accepts a RecordBatch, Table, RecordBatchReader or any object with `__arrow_c_array__` or `__arrow_c_stream__`; modes `append` (error if the table is missing), `create`, `create_append`, `replace`; returns the row count. `fetch_arrow_table()`, `fetch_record_batch()` (a RecordBatchReader), `fetch_df()`. `arraysize` is "the number of rows to fetch at a time with fetchmany()". S8: "ADBC provides a high-level API in the style of the DBAPI standard."
- SOURCE (S14, DuckDB 2.0): results export through `to_arrow_table` and `to_arrow_reader(batch_size=...)`; the old `fetch_arrow_table` and `fetch_record_batch` names are "deprecated aliases"; a relation's reader "streams the result", but on a `con.execute()` result the calls "first copy all rows and warn", and "while a reader is partly read, other queries on its connection raise a `ResourceInUseException`."
- SOURCE (S12): DuckDB queries pandas, Polars and Arrow objects by variable name (replacement scans) or `register()`; "A `RecordBatchReader` can be read once"; "Arrow tables and Polars DataFrames are scanned on all threads, even when they hold a single chunk."
- SOURCE (S13): the DuckDB appender "can be used to load bulk data"; rows "are cached before being inserted"; it commits "every 204,800 rows by default" (non-Python clients); in Python call `flush()` or use `with`; "garbage collection discards any remaining buffered rows." S13 makes no comparison with INSERT and does not mention Arrow.
- SOURCE (S15): Polars `read_database` takes `iter_batches` and `batch_size` ("lower values will typically result in poor performance"), `schema_overrides`; it names ADBC, SQLAlchemy and ODBC as generic routes and says `read_database_uri` (connectorx or ADBC) "can be noticeably faster", because those "optimise translation of the result set into Arrow format".
- OPINION: the convention that has settled across DuckDB, ADBC and Polars is: a whole-result method returning a Table, a batched reader returning a RecordBatchReader with a `batch_size`, and Arrow-native ingest from the same two types. Our two wheels offer the first only (CODE N/database.py:427-436 materialises all rows; J/results.py:956-1135 builds the whole table; JVM `iter_chunks` at J/results.py:1139 is the one batched exception).

### 3. JPype performance practice

- SOURCE (S16, Working with NumPy): "Transferring Arrays to Java ... creates a copy of the NumPy array as a Java multidimensional array, which is typically the fastest approach"; "copying is typically faster than zero-copy setup, even for arrays up to 500MB"; `JArray.of()` is "1.5-18x faster than zero-copy" setup; direct buffers (`jpype.nio.convertToDirectBuffer`) have a slower setup and are for sharing memory.
- SOURCE (S16, Java arrays): "Java arrays provide efficient buffer transfers for primitive types using Python's memoryview"; memory views of Java arrays are not writable; "array slices are views of the original array" (use `clone` for a copy); "If the items being transferred are a buffer, a faster buffer transfer assignment will be used"; array-backed Java buffers raise `BufferError`, direct buffers convert to Python buffers.
- SOURCE (S16, strings): `convertStrings` is "a legacy option and should be avoided"; "Java strings will cache the Python conversion so we only pay the conversion cost once per string."
- SOURCE (S16, best practices): "Avoid frequent back-and-forth calls between Python and Java. Cache results when possible"; lists "can have a large performance penalty for large lists"; "Python callables ... may not be as performant as implementing a full Java proxy for high-frequency calls."
- SOURCE (S16, threading): "JPype releases the GIL every time it leaves from Python into Java"; threads are attached automatically, each attach "allocates a small amount of resources in the JVM" with "a performance penalty each time a thread is attached and detached."
- CODE: the jvm wheel follows the guidance for numerics on write (`jpype.JArray(jpype.JLong)(np.ascontiguousarray(...))`, J/core.py:230-258; `JArray(JFloat)` matrix, :213) and for reads decodes with `np.frombuffer` over one `byte[]` per 25,000 rows (J/results.py:1115, :1035-1038). It misses the guidance for strings and objects on write (per element `JObject[]`, WPA W6, J/core.py:268-279) and for the `byte[]` hand-over (`memoryview(bytes(java_batch[0]))`, J/results.py:1115, copies once more than a direct buffer view would).
- OPINION: S16 does not say whether a JPype memoryview of a `byte[]` pins or copies; check with a 25,000-row batch before dropping the `bytes()` call. The strings path (`bytes(data[...])` twice, J/results.py:1090-1092) is the same question.

### 4. High-rate ingest practice

- SOURCE (S17): "`COPY` is one of the most efficient ways to load data"; `Cursor.copy()`; binary via `FORMAT BINARY`, with the caveat that PostgreSQL "will apply **no cast rules**" so types must be declared with `set_types()`; an error discards the records inserted so far.
- SOURCE (S18): pipeline mode lets a client "send a query without having to read the result of the previously sent query"; `executemany()` uses it internally since psycopg 3.1; it helps when "the server is distant" or "many small operations are being performed in rapid succession", less when each query takes many round trips to run.
- SOURCE (S19): "batches of at least 1,000 rows, and ideally between 10,000 and 100,000 rows"; about one insert query per second; small inserts create many parts and merge load; format ranking: Native "most efficient, column-oriented", RowBinary efficient, JSONEachRow "easy to use but expensive to parse"; async inserts move batching to the server and `wait_for_async_insert=1` is recommended.
- SOURCE (S11): Flight SQL bulk ingest is `CommandStatementIngest` over `DoPut` with a stream of Arrow record batches and a row-count reply; results come through `FlightInfo` endpoints and `DoGet`.
- SOURCE (S21): the paper measured result-set serialization and transfer for `SELECT * FROM lineitem` (TPC-H SF10 lineitem, 60 million rows, plus other datasets) on one machine with a warm-up run before timing, and found that "transferring a CSV file over a socket is an order of magnitude faster" than exporting the same data through any measured system; it proposes a vector-based protocol (chunks of rows in column-major layout) and found performance "optimal when the chunk size is around 1MB", with tiny chunks degrading to a row protocol.
- SOURCE (S28): ctypes `CDLL` calls release the GIL ("released before calling any function exported by these libraries"), so Python work on another thread can overlap with a native call.
- CODE: native ingest is already the column-by-address design: whole columns cross as raw addresses plus int32 offsets and Arrow-layout validity bitmaps in one call (N/bulk.py:24-37, N/columnar.py:1-20, :44, :232-296; G/ArcadeNative.java:566, G/BulkOps.java:125 reads them in place). Because the call is synchronous, Python owns the buffers until it returns, so no release callback is needed. This matches COPY-binary and Native-format practice.
- CODE (per WPA): the native default chunk and commit is 1000 rows for `insert_many` (N/database.py:42-43), against 10,000 for `insert_columns` and for the jvm wheel; one non-columnar column (datetime, Decimal, bytes) pushes a whole chunk to JSON text (W1); vertex-type loads from Arrow or DataFrames never use the columnar entry (W5); `Declared` re-reads the schema per chunk (W7).
- OPINION: S19 and S13 put the good range at 10,000 to 200,000 rows per commit unit, so the native 1000 default for `insert_many` is the low edge; but the commit size is also the failure-atomicity unit, so the default is a behaviour decision. A sweep (item 7) decides.

### 5. GraalVM native-image specifics

- SOURCE (S22): a shared library exposes C entry points with `--shared`, `static` methods annotated `@CEntryPoint` whose first parameter is an `IsolateThread` or `Isolate`; "restrict your parameter and return types to non-object types" (pointers allowed); the build generates `graal_isolate.h` and one header with a declaration per entry point; names must be unique. S22 does not cover `UnmanagedMemory` or pointer ownership.
- SOURCE (S23): "The Serial GC is the default GC in GraalVM Native Image"; G1 is on Linux AMD64 and AArch64 but "(Not available in GraalVM Community Edition.)"; run-time `-Xmn` sets the young generation and `-Xms` the minimum heap; the default maximum heap is 80 percent of physical memory for Serial.
- SOURCE (S24): "PGO is not available in GraalVM Community Edition."
- CODE: the glue returns replies as off-heap `malloc` memory (G/ArcadeNative.java:539-543 float tail, :739-745 text replies, per NWL for the last range) and Python copies them with `ctypes.string_at` then `.decode` and frees with `arcadedb_free` (N/lib.py:330-339, :342-365, :378-401). The isolate runs Serial with `-XX:MaximumHeapSizePercent=50` and no `-Xms` (N/lib.py:108-116; N/lib.py:170 loads with `ctypes.CDLL`).
- SOURCE (existing note NWL section 2, C5; I did not re-read the GraalVM issue): `-Xmn` is ignored on Serial and `-Xms512m` raised eden (oracle/graal#14758). Read workloads have not been measured with it.
- OPINION: CE lacks G1 and PGO (S23, S24), so the achievable native-image read speed ceiling is Serial plus `-O3`; the lever we control is less allocation per row, which is what a columnar frame gives (typed buffers instead of a `StringBuilder` plus boxed values per value, CODE G/NativeCodec.java:54-120 per NWL).

### 6. FFI alternatives to a JSON-over-C protocol

- SOURCE (S26): the buffer protocol exists for "sharing large segments of memory between different high-level objects"; the consumer holds a reference to the exporter until release and the exporter keeps the memory valid until release; `memoryview` "holds on to the memory of base until it is deleted."
- SOURCE (S28): `from_buffer` shares the buffer of a writable source; `from_address` makes a ctypes instance on an integer address (no ownership); `string_at` returns a copy as `bytes`; ctypes keeps referenced objects alive in `_objects`.
- SOURCE (S27): cffi `ffi.from_buffer` keeps "the original object alive ... as long as the cdata object ... is alive"; `ffi.gc(cdata, destructor)` runs the destructor when the cdata is collected; "the newly allocated object goes out of scope instantly, and so is freed immediately" when no owner is kept.
- SOURCE (S29, S1): an Arrow buffer can wrap a foreign address with a Python owner, and the C Data release callback is the cross-language equivalent of that owner.
- CODE: our reply path copies the reply three or four times per batch (`string_at` to `bytes`, `.decode`, JSON text built from `StringBuilder.toString` and `getBytes` on the Java side, per NWL step 4), and carries a float32 tail by address arithmetic (N/lib.py:342-365). Inputs already use ctypes `array.ctypes.data` addresses with a keep-alive list (N/columnar.py:44, N/bulk.py:35-36).
- OPINION: a binary frame (the `ColumnBatcher` layout: JSON header plus per-column little-endian buffers and null bitmaps) read through `from_address` plus a freeing owner (cffi `ffi.gc` style, or a small class holding the pointer and calling `arcadedb_free` in `__del__`) removes the text round trip and the copies. Arrow IPC streams in a shared buffer are the heavier alternative: they add Arrow's own schema and alignment framing and need pyarrow to read, which the native wheel does not require today.

### 7. Result-set API conventions

- SOURCE (S25): `arraysize` "defaults to 1 meaning to fetch a single row at a time"; `fetchmany(size)` returns "a sequence of sequences (e.g. a list of tuples)"; `description` is a sequence of 7-item sequences; cursor iteration is an optional extension ("Return self").
- SOURCE (S9, S14): batched Arrow results are `fetch_record_batch()` in ADBC and `to_arrow_reader(batch_size)` in DuckDB 2.0; whole-result Arrow is `fetch_arrow_table()` (ADBC) and `to_arrow_table` (DuckDB 2.0).
- SOURCE (S15, S14): a smaller batch size costs speed ("lower values will typically result in poor performance"); DuckDB's streaming reader holds its connection busy.
- CODE: no `fetchmany`, `arraysize`, `description` or `__arrow_c_stream__` on either wheel (`git grep` at the tag finds only the ingest-side check `__arrow_c_stream__` at J/dataframe.py:143). Our names are `to_arrow`, `to_columns`, `to_dataframe`, `to_polars` (N/database.py:410-452, J/results.py:688-956). The ingest side already accepts any `__arrow_c_stream__` object (J/dataframe.py:143), which matches `adbc_ingest` (S9).

## 2. Our paths against the practice

Gap size: small, medium, large. "post1" = fits a wheels-only 26.11.1.post1 (same engine commit `a3a5d12457`; Python-only needs no image rebuild, `native/src/main/java` changes need an image rebuild per platform).

| # | path | today (CODE) | the standard | gap | fix | fits post1 |
|---|---|---|---|---|---|---|
| P1 | native `to_arrow`, `to_columns`, `to_dataframe`, `to_polars`, 1M rows | JSON text rows, 1M Python dicts, per-value Python transposition (N/database.py:427-436, N/columns.py:127-167 per NWL) | columnar frames or Arrow buffers, chunks of about 1 MB (S21, S1) | large | Java columnar frame entry beside `arcadedb_n_next_bin`, one decoder shared with J/results.py:1010-1103 (NWL F1) | yes with image rebuild; days |
| P2 | native vector columns on read | per-row `.tolist()` then re-check (N/codec.py:501, N/columns.py:53-78 per NWL) | a (rows, dim) float32 matrix view (S26, S29) | large for vec128 and vec768 | build the matrix from the tail without lists (NWL F6) | yes, Python only; hours |
| P3 | native reply handling | `string_at` copy, `.decode`, `json.loads` (N/lib.py:330-365) | wrap the pointer with an owner, free on release (S27, S29, S1) | medium | read frames via `from_address` plus owner, one copy only where Python objects must be built | yes, Python only; 1 day |
| P4 | native row reads (`to_json_list`, `iter_json_batches`) | JSON text 2048 rows per crossing, parity with the jvm wheel per NWL 1c | pull-style batched stream with a size around 1 MB (S2, S21) | small | keep; size batches by bytes not rows (NWL F4, F5) | yes after a sweep |
| P5 | jvm `to_arrow` and `to_columns` | one `byte[]` per 25,000 rows, `memoryview(bytes(...))`, `np.frombuffer`, Arrow-layout strings (J/results.py:1010-1115, :1090-1092) | buffer views, one hand-over copy at most (S16) | small | drop `bytes()` if a JPype memoryview is safe (S16 silent); decode strings from views | yes, Python only; hours |
| P6 | both wheels, large result memory | `to_arrow` returns one fully materialised table; native first holds all dicts (N/database.py:333-343, J/results.py:1124-1135) | a reader with `batch_size`, `__arrow_c_stream__` (S2, S3, S9, S14) | medium | `to_arrow_reader(batch_size)` and `__arrow_c_stream__` on the result set; reuse `iter_chunks` on jvm | yes, Python only; 1 to 2 days |
| P7 | both wheels, API shape | no `fetchmany`, `arraysize`, `description`; no ADBC | PEP 249 (S25), ADBC fetch and ingest (S9) | medium (PEP 249) to large (ADBC) | thin PEP 249 shim over the existing cursors; ADBC is a decision | shim yes; ADBC no |
| P8 | native `insert_columns`, `insert_arrow`, `insert_dataframe` (document types) | whole columns by address, Arrow strings in place, one crossing (N/bulk.py:24-54, N/columnar.py:232-296) | COPY binary or Native format (S17, S19) | small | none for supported dtypes | already in |
| P9 | native ingest with a temporal, Decimal or bytes column | the whole chunk falls to per-row JSON text (WPA W1; N/bulk.py:57-71 attempts columnar first) | typed binary columns; declared types (S17 `set_types`) | medium | add temporal (int64 epoch) and bytes kinds to `insert_colp`; Decimal as string kind | yes, needs image rebuild; 2 to 3 days |
| P10 | native vertex loads from Arrow or DataFrames | one dict per row, `_prep`, `json.dumps` (WPA W5) | columnar | medium | route vertex types through the columnar entry | yes with image rebuild; 2 days |
| P11 | native `insert_many` row input | dicts to columns and back, chunk and commit 1000 (WPA W4, W8; N/database.py:42-43) | batches of 10,000 to 100,000 rows or more (S19, S13) | medium | fewer per-row steps; decouple chunk size from `commit_every`; sweep | Python only for the first part; a default change is a behaviour change |
| P12 | native `Declared` schema read | `SELECT FROM schema:types` once per chunk for list-valued columns (WPA W7) | cache per (db, type) | small | cache for the call | yes; hours |
| P13 | jvm numeric ingest | `JArray(JLong/JDouble/JBoolean)(np.ascontiguousarray)` (J/core.py:230-258) | copy numpy to a Java array (S16) | none | none | already in |
| P14 | jvm string and object ingest | per element `JObject[]` (J/core.py:268-279, WPA W6) | one blob plus offsets (Arrow layout, S1) | medium | `DocumentBatcher` entry taking `byte[]` and `int[]`; build from Arrow buffers or `"".join` | yes, bridge jar change in the wheel; 1 to 2 days |
| P15 | jvm `insert_many` | JSON text per 10,000 rows, cyclic GC paused (J/core.py:797-805, :815) | columnar input | small to medium | none beyond P14; keep | already in |
| P16 | pack and send overlap | none; each chunk packed then sent (N/bulk.py:24-37) | pipelining (S18); GIL released in ctypes calls (S28) and JPype calls (S16) | medium | producer thread packs chunk k+1 while chunk k runs; measure CPU per row too | yes, Python only; 1 to 2 days |
| P17 | native isolate GC | Serial, no `-Xms`, heap 50 percent of RAM (N/lib.py:108-116) | CE offers Serial only (S23); young-generation flags have run-time effect per the Oracle report | unknown | measure read and write with `-Xms` (NWL E5) | settings only; no code |
| P18 | measurement method | warm-up-aware method of DECISIONS #291 | S21 uses a warm-up run before timing | n/a | follow #291 for every item below | n/a |

## 3. Ranked work items (at most 12)

All measures use the method of DECISIONS #291 and #240: `ab.py` ABBA order, an A/A control, one fresh process per cell, warm-up calls dropped (the first timed work in a fresh JVM or image is warm-up), per-phase peak RSS taken inside each cell (the #291 fault was a last-cell high-water mark), the weak-interval rule written before the run, against the released 26.11.1 wheels. Ingest measures are rows per second and process CPU seconds per row (user plus system, from `resource` deltas in the cell). Read measures are wall seconds and peak RSS per phase at 100k and 1M rows (narrow, wide, vec128). "agents" = days with up to 8 agents in parallel, one task each.

| rank | item | size | proves it worked | post1 |
|---|---|---|---|---|
| 1 | Native Python-side read assembly: drop `_kind`/`row.get` passes and `.tolist()` for vectors, matrix from the float tail (P1 partial, P2) | 0.5 to 1 day, 1 agent | native `to_arrow` seconds and peak RSS at 1M narrow and vec128 against 26.11.1, output tables equal (`Table.equals`) | yes |
| 2 | Native columnar read frames (`arcadedb_n_next_col`, ColumnBatcher-layout, shared decoder) (P1) | 3 to 5 days, 2 agents plus image builds on 5 platforms | native `to_arrow` / `to_columns` / `to_polars` seconds and peak RSS at 100k and 1M; target is ratio to jvm wheel moving from about 3 (study figure, NWL 1c) toward parity; digest equality with the jvm wheel | yes (image rebuild) |
| 3 | Reply handling without text copies: pointer owner class, `from_address`, free on release (P3) | 1 day, 1 agent | CPU seconds per 1M rows of `iter_json_batches` and `to_arrow`; peak RSS; no use-after-free under a stress loop with `gc.collect()` | yes |
| 4 | `to_arrow_reader(batch_size)` and `__arrow_c_stream__` on both wheels (P6) | 1 to 2 days, 1 agent | peak RSS at 10M rows against `to_arrow` (expect a bound near the batch size), seconds within noise of `to_arrow`; DuckDB and Polars read the object directly and agree with `to_arrow` | yes |
| 5 | Native ingest fallbacks: temporal, bytes, Decimal kinds in `insert_colp`, vertex types through the columnar entry (P9, P10) | 3 to 4 days, 2 agents plus image builds | rows per second and CPU per row for an agent-memory-shaped schema (string, float vector, timestamp) against the JSON path; stored values equal | yes (image rebuild) |
| 6 | jvm string and object columns as blob plus offsets (P14) | 1 to 2 days, 1 agent | rows per second and CPU per row for a 2-string-column 1M-row `insert_columns` and `insert_arrow`; JPype conversion count drops to O(1) per column | yes (bridge jar) |
| 7 | Chunk and commit sweep, both wheels: 1k, 10k, 100k, 200k rows per commit for `insert_many`, `insert_columns`, `insert_arrow` (P11) | 1 day study, no code | rows per second and CPU per row curve per size, same engine; decides the default and the docs | study only; a default change is not post1 unless the owner accepts the behaviour change |
| 8 | `Declared` cache per (db, type) and fewer per-row steps in `rows_to_columns` (P11, P12) | 0.5 day, 1 agent | schema queries per 100k rows (count, expect 1); rows per second for vector rows | yes |
| 9 | jvm hand-over without `bytes()` for the batch and string parts, if a JPype memoryview is safe (P5) | 0.5 day, 1 agent | jvm `to_arrow` seconds and CPU at 1M; table equality; a stress run with GC pressure | yes |
| 10 | Pack and send overlap with one producer thread (P16) | 1 to 2 days, 1 agent | rows per second up and CPU per row not worse (report both; pipelining can raise CPU per row); ordering and error propagation tests | yes |
| 11 | PEP 249 shim: `description`, `arraysize`, `fetchmany`, iteration, over the existing cursors (P7) | 1 to 2 days, 1 agent | a stock DB-API consumer (pandas `read_sql` with the shim, Polars `read_database`) reads a 1M-row result; peak RSS bounded by `arraysize` | yes |
| 12 | Native isolate heap study: `-Xms` and the recorded GC counters on read and write cells (P17) | 1 day study, no code | seconds, peak RSS and young-GC count per cell; only a default candidate if it passes the #240 repetition rule | settings only |

Order logic: items 1, 3, 8, 9 are small and Python-only, so they ship first in a post1 with 4; 2 and 5 carry the image rebuild and the larger effect; 7 and 12 are studies that gate defaults; 10 and 11 follow.

## 4. Decisions for the owner

1. Arrow C Data and Stream Interface in the native library. Option A (my recommendation now): Python-level `__arrow_c_stream__` only (item 4), no change to the C ABI. Option B: also export `ArrowArrayStream` from the image with hand-written structs and a release callback, which makes the native library usable by non-Python consumers and is the base for an ADBC driver. B needs a spike under native-image and a freeze of the C ABI surface; the cost is ABI commitments, not speed.
2. Ship an ADBC driver. It would give `adbc_ingest` and `fetch_record_batch` to every Arrow consumer (S9) and is the standard answer for "move row and column data both ways", but it is a product and support commitment (driver manager packaging, per-platform wheels, Arrow ABI) and is only cheap after decision 1B. Alternative: the PEP 249 shim plus `__arrow_c_stream__` covers most users (items 4 and 11).
3. The JSON read path. Keep JSON text as the transport for the row APIs (`to_list`, `to_json_list`, `iter_json_batches`) and add columnar frames beside it (items 1 and 2), or retire JSON for every read and decode rows from columnar frames (one transport, less code, but row APIs then pay for list-of-dict building from typed buffers and the float32 rendering difference found in NWL 3b becomes a choice to settle once). I recommend keeping JSON for rows through post1 and revisiting after item 2 is measured.

A smaller fourth point, only if sweep item 7 shows a clear curve: the native `insert_many` default of 1000 rows per commit is a behaviour decision (failure atomicity), not a tuning change.
