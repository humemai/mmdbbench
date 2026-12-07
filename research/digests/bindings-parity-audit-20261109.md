# Bindings parity audit: arcadedb (native) vs arcadedb-jvm at 26.11.1 (2026-11-09)

Scope: read-only. Nothing was run, built or changed. Tag 26.11.1 = commit 2f28a328be of humemai/arcadedb-python. `git diff 26.11.1 HEAD` touches only tests, docs and workflows (src/ and native/ are identical to the tag), so files under src/ and native/ were read from the clone's working tree. Tests and docs that exist only after the tag are marked POST-TAG. Engine source: ArcadeData/arcadedb at a3a5d12457, read with `git show` in the arcadedb-embedded-python clone.

Marking: READ = seen in code or test text. HYPOTHESIS = inferred, not seen in code and not run.

Paths below are relative to $REPOS/humemai/arcadedb-python unless they start with engine/.

## 0. How parity is tested today (READ)

- There is no separate parity or conformance test. The same `tests/` suite runs against each installed wheel (`tests/conftest.py`: `BACKEND = arcadedb.__backend__`). `native/wheel/parity_wheel.py` runs it on the native wheel and counts skips by kind.
- Three exclusion lists decide what is NOT compared: `NATIVE_NOT_APPLICABLE` (whole files about the JVM), `NATIVE_NA_JVM_TESTS` (per-test, about 90 entries, tests that build Java objects or count JPype crossings), and `collect_ignore` for native-only files (`test_native_*.py`) on the JVM wheel.
- About 17 test files branch on `arcadedb.__backend__` inside a test (grep on the tag). Each branch is a tolerated difference, for example `tests/test_resultset_read_errors.py:78-87` (error `__cause__`), `tests/test_find_nearest_query_forms.py:49-57` and `tests/test_vector_hit_records.py:70-75` (vector distances exact on native, within a few float32 ulps on JVM), `tests/test_bridge_fixes.py:53,106` (time zone source).
- Consequence: a value test passes on each wheel against ONE expected value written in the test. That is parity when the expected value is a literal. It is not parity when the test only checks a loose property (type, `json.loads`, approx). No test compares the two wheels' output to each other, and no golden file exists.
- The new POST-TAG page `docs/modules/ROOT/pages/how-to/values-and-records.adoc` (tests `test_values_and_records_behavior.py`, `test_docs_values_page.py`) states the value contract, and says the one value that differs is an embedded document (line 78).
- `docs/modules/ROOT/pages/which-package.adoc` (tag) lists runtime differences (start-up, GC, vector speed, Java-object APIs, JVM options). It states NO value or result difference and says "the same public API".

## 1. Result of the lead: to_json_list on vec128 / vec768

Verdict: CONFIRMED from code (READ). The native wheel returns the exact float64 widening of each float32. The JVM wheel returns the float64 parsed from the float32's shortest decimal text, which is a different double for almost every value. Digests 6ac3f92120fb4c58 (native) and f0300228e0018030 (JVM) are expected to differ.

Chain on the JVM wheel:
- `ResultSet.to_json_list` -> `iter_json_batches` -> `RowBatcher.nextJsonBatch` (`src/arcadedb/results.py:581-636,673-676`).
- `RowBatcher.appendRow` puts each property into the engine's `JSONObject` and prints it with `obj.toString()` (`src/java/com/arcadedb/python/RowBatcher.java:172-184`). `keepNonFinite` (lines 59-126) returns finite floats and `float[]` unchanged.
- engine `JSONObject.put(String, Object)` for a `float[]` goes to `primitiveArrayToElement`: `new JsonPrimitive(f)` with `f` a `float` (`engine/.../serializer/json/JSONObject.java`, the `case float[] floats` branch, about lines 849-856 of a3a5d12457). A scalar `Float` goes through `put(String, Number)` (lines 123-126) into `JsonPrimitive(Float)`.
- `toString()` is Gson's `toJson` (JSONObject.java:543-545) with `serializeNulls` (JSONFactory.java:38-44). Gson writes a `Number` primitive with the number's own `toString()` (HYPOTHESIS: Gson internals not read here). `Float.toString(0.1f)` is `0.1`, so the JSON text holds `0.1`. Python's `json.loads` reads `0.1` as the double 0.1, not 0.10000000149011612.

Chain on the native wheel:
- `NativeCodec.append`: a `Float` is widened (`((Number) value).doubleValue()`) and appended as a double, which prints the exact value (`native/src/main/java/org/humemai/nativelib/NativeCodec.java:149-154`); a `float[]` of 8 or more goes to the float32 side buffer (lines 243-245) and Python decodes it with `floats[...].tolist()` (`src/arcadedb/_native/codec.py:456-480`, comment "float32 widens to the same double as the JPype path"); a shorter `float[]` prints each element as a widened double (lines 246-253, 299-304).
- `loads_tagged` / `json_native` leave these values untouched (`codec.py:483-508,537-559`).

Same difference for a scalar FLOAT property and for a `float[]` of any length, not only the vec tables. Which values differ: every float32 that is not exactly representable as a short decimal (nearly all embeddings). Values like 0.5, 1.0, 3.25 are equal on both.

Not affected (READ): `to_list` on both wheels (JVM `TypedRows.java:130-134` and native both widen to double and write `Double` text), `to_columns` (JVM `ColumnBatcher.java:161` reads a `Float` as f8; vectors as a float32 matrix), and the JVM `float[]` memoryview path (`type_conversion.py:404-417`). So on the JVM wheel `to_list()` and `to_json_list()` of the same rows disagree for float32 data; on the native wheel they agree.

What a user can observe:
- Equality: `row["vec"] == original.tolist()` (original a float32 ndarray) is True on native, False on JVM. `np.array(row["vec"], dtype=np.float32)` equals the original on both (round trip), so code that casts back sees no difference.
- Cross-wheel and cross-method comparison: `to_json_list()` rows `==` `to_list()` rows: True on native, False on JVM.
- Hashing and sets/dict keys of floats: different hashes, so dedup and joins on float values differ between wheels.
- JSON output: `json.dumps(rows)` is about 17 digits per number on native and about 8 on JVM, so output files and checksums differ and native output is roughly twice as long.
- Not observable: numeric closeness (`np.allclose`) and recall metrics.

Coverage: no shared test. `tests/test_native_json_list.py:223-236` (native-only, `collect_ignore` on JVM) asserts `have["vec"] == want["vec"]` with `want` = float32 values widened by `struct.pack("f")` (`f32`, line 28-29), i.e. it pins the native behaviour only. No JVM test pins to_json_list floats at all.

Candidate fix (fits a wheels-only post1): change `RowBatcher.keepNonFinite` to widen every `Float` to `Double` and every `float[]` to a `double[]` before `obj.put` (Gson then writes `Double.toString`, which round-trips exactly to the same double). This is a bridge-jar change in `src/java/`, which is compiled during the wheel build, so no engine change is needed. Cost: longer text on the JVM wheel for float32 data, so measure the result-transport time before shipping (the JVM `to_json_list` vector path is what the transport study timed). The opposite fix (native writes shortest float text) is worse: it would make native `to_json_list` disagree with native `to_list`.

## 2. Parity table

Legend for "tested": SHARED = a test that runs on both wheels with the same assertion; NATIVE-ONLY / JVM-ONLY = the other wheel is excluded; NO = no test found.

| Area | Native behaviour | JVM behaviour | Same? | Covered |
|---|---|---|---|---|
| to_json_list FLOAT / float[] / vectors | exact float64 widening (NativeCodec.java:149-154, codec.py:456-480) | float32 shortest text parsed as double (RowBatcher.java:172-184, JSONObject.java) | DIFFERENT (READ) | NATIVE-ONLY (test_native_json_list.py:223) |
| to_json_list DECIMAL | `float(Decimal)` always a float (codec.py:548-549) | BigDecimal written as a JSON number token by Gson; Python parses an integral token as int, a fractional or exponent token as float (HYPOTHESIS) | DIFFERENT (HYPOTHESIS), docs say "DECIMALs as floats" (results.py:594-596) | NATIVE-ONLY (test_native_json_list.py:155-165, 1.50 -> 1.5) |
| to_list DECIMAL | `Decimal(str)` exact (codec.py:429) | `Decimal(str(BigDecimal))` (type_conversion.py:313-314) | same | SHARED (test_type_conversion.py:64) |
| to_json_list / to_list DATE, DATETIME | tags D, T, Z; DATE epoch ms of UTC midnight (codec.py:515-546) | JSONObject writer, UTC midnight ms (RowBatcher.java:11-23) | same | SHARED (test_temporal_writers_agree.py, 2 of its tests are JVM-only) |
| to_list DATETIME naive vs aware | LocalDateTime, Date, Calendar naive UTC wall clock; Instant, ZonedDateTime, OffsetDateTime aware UTC (NativeCodec.java:168-184) | same split (type_conversion.py:324-387) | same | PARTIAL: test_type_conversion.py:114 (offset datetime) and test_conversion_fixes java-instants are JVM-only (NATIVE_NA_JVM_TESTS) |
| Python datetime in (tz-aware) | converted to UTC then naive (codec.py:79-85) | same (type_conversion.py:616) | same | SHARED (test_type_conversion.py:416) |
| Year outside 1..9999 | to_list: ISO text (NativeCodec.java:338-346); to_json_list: stays text (no tag) | to_list: ISO text (TypedRows.java:239-246); to_json_list: epoch ms number via JSONObject (RowBatcher.java:175-178) | to_list same, to_json_list DIFFERENT (HYPOTHESIS for JVM) | NO |
| TZ of the process | native takes TZ env at start | JVM takes `-Duser.timezone` | DIFFERENT source (tests/test_bridge_fixes.py:53,106) | SHARED with a branch |
| INTEGER / LONG | both Python `int` (NativeCodec.java:147, TypedRows.java:128) | same | same | SHARED (test_type_conversion.py:11) |
| Python int beyond 64 bits as parameter | `ArcadeDBError` from IllegalArgumentException (Json.java:268-280) | `OverflowError` (type_conversion.py:591, comment in Json.java:276) | DIFFERENT exception type | tolerated: test_bulk_json_paths.py:63 accepts either |
| FLOAT vs DOUBLE (to_list) | both Python float, exact widening | same | same | SHARED |
| BYTE / BINARY | list of signed ints (NativeCodec.java:262-266) | list of signed ints (type_conversion.py:404-417, 633-639) | same | SHARED (test_type_conversion.py:466) |
| STRING non-BMP | surrogate pairs escaped as \uXXXX, Python joins them (NativeCodec.java:387) | JPype str() of a Java String | same expected (HYPOTHESIS) | input side SHARED (test_graph_batch_tagged_shapes.py:28, test_insert_many_mixed_values.py); output side NO |
| STRING NUL and lone surrogate (read) | NUL escaped; lone surrogate escaped, Python keeps it | JPype conversion of a lone surrogate unknown | UNKNOWN | NO (input lone surrogate raises on both: test_bulk_json_paths.py:96) |
| LIST / MAP (to_list) | list, dict; non-str keys via tag "m" (NativeCodec.java:201-234) | list, dict; `convert_java_to_python` (type_conversion.py:390-401) | same | SHARED (test_type_conversion.py:155,216) |
| EMBEDDED property read whole | `dict` with `@type` | engine Java object, not a dict | DIFFERENT, documented POST-TAG (values-and-records.adoc:78) | POST-TAG test_values_and_records_behavior.py |
| LINK / RID value | `arcadedb._native.codec.RID` (codec.py:334-417), equals its text and hashes as the text | Java `RID`, `rid == "#1:0"` is False, hash is the Java hashCode | DIFFERENT for `==` str and for hash; `str()`, sort, `getBucketId()` same | SHARED for the common contract (tests/test_record_id_values.py, its docstring excludes `== str`) |
| to_json_list RID, non-str map keys | RID text, key via `_json_key` (codec.py:524-534) | Identifiable as text (JSONObject.java), `String.valueOf` keys | same | SHARED (test_to_json_list_links.py) |
| NaN / Infinity | float in to_list and to_json_list (tag "f") | same via keepNonFinite tag (RowBatcher.java:59-130) | same | SHARED (test_nonfinite_floats.py) |
| NULL vs missing | both: null -> None; JSON writer keeps nulls (JSONFactory.java:38-44) | | same (HYPOTHESIS for missing: both return None for an absent property) | partial (test_columnar_readers.py:44 column union) |
| Property order | engine `getPropertyNames` order on both | same | same (HYPOTHESIS) | JVM-ONLY order check (test_resultset.py:386, in NATIVE_NA_JVM_TESTS) |
| Result.to_json() string | rebuilt in Python: compact separators, floats as 17-digit text, `@cat/@type/@rid` appended last, `NaN` literal possible, DATE as days (`_native/database.py:173-187`) | engine `toJSON()` | DIFFERENT text (READ native; engine order HYPOTHESIS) | loose: test_resultset.py:382 accepts both spacings, test_type_conversion.py:345 |
| Error type | one class `ArcadeDBError` (exceptions.py:119) | same | same | SHARED |
| Error message | `"<prefix>: <java class>: <message>"` (_native/database.py:47-56) | `"<prefix>: <str(JException)>"` (core.py:434-468) | same by design, not proven (HYPOTHESIS for JPype `str`) | partial: tests match engine text such as "Duplicate" (test_async_executor.py:393) |
| Error cause | `__cause__` None, `exc.java_chain`, `exc.native` | `__cause__` is a `jpype.JException` | DIFFERENT, tolerated | SHARED with a branch (test_resultset_read_errors.py:78-87) |
| duplicate key, syntax error, constraint | engine messages via the same engine | same | same (HYPOTHESIS beyond the "Duplicate" text) | partial; no timeout case compared |
| Timeout | NO test found comparing the two | | UNKNOWN | NO |
| with db.transaction() rollback on exception | shared `TransactionContext` (transactions.py:8-38) | same class | same | SHARED (test_core.py, test_cross_model_atomicity.py); POST-TAG test_transactions_behavior.py |
| Closing | reads after close raise `ArcadeDBError` | same | same | SHARED (test_results_after_close.py) |
| Thread safety | one Database shared by threads; 7 probe runs, 0 errors (concurrency.adoc:32-53) | same, 3 runs | same in the measured probe | SHARED (test_free_threading.py, one branch); free-threaded 3.14t is native-only (JPype has no 3.14t wheel claim not read, HYPOTHESIS) |
| to_columns / to_arrow dtypes | inferred from decoded Python values over ALL rows (columns.py:17-42, 81-167) | typed per Java value, per batch of 25,000 rows (ColumnBatcher.java:152-196) | mostly same; DIFFERENT for vector-like lists (next row) | SHARED (test_columnar_readers.py: batch-size independence, decimals, dates, nested) |
| to_columns list of floats | a column whose every value is a list of Python floats that survive float32 becomes a float32 `(n, dim)` array, null rows NaN (columns.py:53-78) | float32 matrix only when the Java value is `float[]`; a `List<Double>` column is a Python list column | DIFFERENT (READ native, HYPOTHESIS JVM for List<Double>) | NO (test_columnar_readers.py:447 covers an empty float32 vector only) |
| to_arrow int beyond 2^53 next to floats | degrades the column to exact text (columns.py:137-144) | widens to float64 (ColumnBatcher.java:187-190) | DIFFERENT (HYPOTHESIS for JVM arrow) | NO |
| vector search results | Highway SIMD kernels, deterministic across calls | JVM Vector API, last-float32-bit variation between calls | DIFFERENT at ulp level | tolerated in tests (find_nearest forms, vector_hit_records) |

## 3. Ranked differences a user could trip over

1. FLOAT and vector values in `to_json_list` (section 1). User sees: equality with the float32 source or with `to_list` fails on the JVM wheel only; JSON output text differs. Workload: any embedding or float32 column read with `to_json_list` or `iter_json_batches` (the result-transport study read exactly this). Cheapest check: a 20-line test with 100 float32 values (np.float32(0.1) included): `to_json_list()[0]["v"] == to_list()[0]["v"]` on each wheel; then compare against a literal golden list. Fix: widen Float and float[] in `RowBatcher.keepNonFinite`; fits post1 (bridge Java, rebuilt with the wheel); measure transport time first.
2. DECIMAL in `to_json_list` (HYPOTHESIS on JVM): an integral-valued decimal (`Decimal("100")`) may be int 100 on the JVM wheel and float 100.0 on native; a decimal beyond 2^53 may stay an exact int on JVM and lose digits on native; a large-exponent token (`1E+3`) is a float. Workload: money or measurement columns read as JSON rows. Cheapest check: store `Decimal("100")`, `Decimal("12345678901234567890")`, `Decimal("1.50")` as DECIMAL and print `type` and value of the three from `to_json_list` on both wheels. Fix: convert BigDecimal to double in RowBatcher so the documented "DECIMALs as floats" holds on both; fits post1.
3. `Result.to_json()` of a row (READ native, engine part HYPOTHESIS). Native rebuilds the string in Python (`_native/database.py:173-187`): different key order, separators and float digits than the engine's `toJSON()`, and a float32 prints as 17 digits. Anyone diffing or hashing the string, or sending it to a client expecting engine format, sees it. Cheapest check: print `to_json()` of one record with a float32, an `@rid` and a DATE on both wheels. Fix: either document the string as not byte-identical, or call the engine writer in the native library; a native library change is not wheels-only post1 unless the Java glue is rebuilt (it is rebuilt with the native wheel, so it may fit; needs a build and the parity run).
4. `to_columns` / `to_dataframe` / `to_arrow` of list columns (READ native, HYPOTHESIS JVM): native guesses a vector column from the values, so a DOUBLE list whose values are float32-exact (0.5, 1.0, small integers as floats) becomes a float32 ndarray on native and a Python list column on JVM; a null row in such a column becomes a NaN row. Silent dtype change visible in pandas. Cheapest check: one document type with `v LIST` of `[0.5, 1.0]` rows plus one null, read with `to_columns` on both. Fix: document, or make native read the element type from the reply (a float[] arrives through the "B"/list path, so the type is known in Java, not in Python); not a post1 candidate unless limited to documentation.
5. Vector search distances and tie order across wheels: native is exact and repeatable, JVM varies in the last float32 bit between calls (test comments at test_find_nearest_query_forms.py:44-57). A user moving from JVM to native, or comparing the two, sees different last digits and a different order among near-ties. Cheapest check: no code needed beyond the existing recall test run on both with the same seed; compare id lists at each k. Fix: document; no code change.
6. Exceptions: `__cause__` is a JException on JVM and None on native (code that inspects `e.__cause__.getMessage()` breaks on native, loudly); a Python int beyond 64 bits raises `OverflowError` on JVM and `ArcadeDBError` on native (an `except ArcadeDBError` misses it on JVM). Fix: document in which-package; making native raise OverflowError is a Python-side check in `codec.encode_params`, fits post1 but changes behaviour.
7. RID as a dict key or compared to a string: `rid == "#10:5"` and `{"#10:5": x}[rid]` work on native and not on JVM, silently (False / KeyError). The test file excludes it from the contract. Fix: document in which-package (the docstring in codec.py:340-342 already says it); no code change.
8. Embedded document read whole: dict on native, Java object on JVM (documented POST-TAG; the tag's which-package page does not say it). Loud failure on JVM, so low risk. Fix: add one row to which-package.
9. Time zone: native reads TZ at process start, JVM reads `-Duser.timezone` or the system zone. Affects only zone-dependent statement functions; tests/test_bridge_fixes.py already pins both. Cheapest check: run `SELECT sysdate()` style statements with `TZ=Asia/Seoul` on both. Documentation only.
10. Out-of-range years in `to_json_list` (HYPOTHESIS): JVM number vs native text. Rare.
11. Lone surrogates and NUL on the read side: unknown on JVM (JPype conversion), safe on native. Rare.

## 4. Cases with no parity test that deserve one

A single mechanism covers most of them: a new shared test that builds a fixed table (float32 vectors including 0.1 and 1/3, DECIMALs `100`, `1.50`, `12345678901234567890`, DATE, DATETIME_MICROS, INSTANT-like DATETIME_NANOS, strings with NUL, U+1F600 and a lone surrogate, bytes, nested list and map, an embedded document, a LINK, NULL and a missing property) and asserts the result of `to_list`, `to_json_list`, `to_columns`, `to_arrow` and `Result.to_json()` against a golden literal committed in the test. The suite already runs on both wheels, so one golden compared on both IS the parity test, with no cross-process step. Cases, in the order they should be written:

1. to_json_list of float32 scalar and float32 arrays, equal to `to_list` on the same rows (fails today on JVM).
2. to_json_list DECIMAL: int vs float, 2^53 boundary, `1E+3`.
3. `Result.to_json()` string for a record with float32, `@rid`, DATE, DATETIME (key order, separators, digits).
4. to_columns of a list-of-floats column, with and without nulls, dtype and type of the column.
5. to_arrow with int and float mixed beyond 2^53.
6. Python int beyond 64 bits as parameter: exception class and message on both.
7. Timeout: a statement with a timeout, exception class and message.
8. Syntax error and constraint violation (MANDATORY, NOTNULL, MAX/MIN) messages compared as a string prefix on both wheels.
9. Read side of strings: NUL, non-BMP, lone surrogate in `to_list`, `to_json_list`, `to_columns`.
10. Year outside 1..9999 in to_list and to_json_list.
11. Property order of a record with 30 properties, and of a projection, via `to_dict` and `to_list`, on both wheels (today only JVM-only).
12. Instant and OffsetDateTime reads on native (the JVM-only tests carry them today).
13. A native-versus-JVM vector search cross-check: same seed, same data, compare id lists and distances to float32 ulps (needs two wheels in one run, so CI job level, not a unit test).
14. Free-threaded run on JVM is not possible (no JPype wheel), so thread parity is native-only there; keep as a documented difference.

## 5. Notes on method

- No code was run against either wheel, so every "different" for the JVM wheel that depends on Gson or JPype runtime behaviour is HYPOTHESIS unless marked READ. The digest mismatch in the transport study (ab-score.md around line 236) is the only measured evidence, and the code above explains it.
- Nothing was committed or changed.
