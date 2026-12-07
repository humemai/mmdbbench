# TRIAGE: native vs JVM value round trip (2026-11-01)

Inputs: `compare.out` (22,042 cells, 2,183 DIFF, 32 EXC-MSG-DIFF, 327 BOTH-RAISE, 3,808 + 3,184 INPUT-MISMATCH), `native.out`, `jvm.out`, `probe.py`.
Wheels probed: bindings 4d012f3114, engine e353330c5c, both 26.11.1.dev0. Code read: `origin/main` of arcadedb-python (read through `git show`, nothing run).
Read-only work: no wheel was executed. Every "mechanism" below is read from code; the ones I could not confirm in code are marked UNVERIFIED.

## How the DIFF cells were grouped

One script assigned each DIFF cell to the first matching rule (value family, write path, read path), see the `Cells` column. A cell that has two causes at once (for example a float64 vector read through `to_dataframe` after a float32 write) counts under the first rule only, so counts are cause sizes, not exact. The 2,183 cells are all assigned (12 cells first fell outside the rules and are in E2). Examples are verbatim from the files (`N` = native, `J` = JVM, abbreviated to the fields that differ).

## Main since the probed wheels

`git log 4d012f3114..origin/main -- src native` lists 9 commits. Only one touches a cause here: **a7082f6 (#142/#143)** changed `core.py` `_convert_args` so positional integer and bool ndarrays bind as lists, not `float[]`. That removes cause A2 on the JVM build (not re-run). The other eight (vector provider, build flags, point-read fast path in `encode_params`, `loads` skipping the tag hook, vector rerank) do not change float64 binding, datetime encoding, `json_native`, `columns.py` or the JVM readers. Every other cause below is still present on main as far as the code shows.

## Ranked causes (severity x reach)

Severity: S1 silent wrong value, S2 type differs but value equal, S3 different exception class, S4 message only. Reach: H common user path, M occasional, L rare.

| Rank | Id | Cause | Verdict | Sev | Reach | Cells | On main |
|---|---|---|---|---|---|---|---|
| 1 | A1 | float64 ndarray bound as float32 on native named, content-named and record paths (and on both builds for a lone positional `?`) | NATIVE-BUG (named, record); shared limit (positional) | S1 | H | 282 | still there |
| 2 | S1 | a dict as the only positional parameter is read as the named map, `?` binds NULL, no error (both builds) | shared BUG | S1 | H | 14 per map value read-through, plus 252 `CONTENT ?` writes that raise | still there |
| 3 | C2 | `to_dataframe` on datetimes: JVM goes through `datetime64[ms]` (drops microseconds, dates become Timestamp), native keeps the row values | JVM-BUG against the stored value (DOCUMENTED ms for `to_columns`) | S1 | H | 386 | still there |
| 4 | B1 | NaN and infinities: JVM returns None from `to_json_list`, and inside lists and maps from `to_columns`, `to_dataframe`, `to_arrow` | JVM-BUG | S1 | M | 234 | still there |
| 5 | C1 | native `to_json_list` computes epoch millis with float seconds and `int()`: pre-1970 microseconds round toward zero, year 9999 .999999 rolls to the next millisecond | NATIVE-BUG | S1 (1 ms) | M | 80 | still there |
| 6 | B3 | datetimes, dates, Decimals and int keys inside a list or map: JVM columnar readers decode JSON, so date becomes epoch ms int, Decimal becomes float, int key becomes str | JVM-BUG | S1 | M | 546 | still there |
| 7 | E1 | `to_json_list` of float32 data: JVM prints the shortest float32 text (0.1), native prints the widened double (0.10000000149011612) | BOTH-DIFFERENT (JVM text matches what the user typed, native matches the stored value) | S1 (1e-8 relative) | M | 108 | still there |
| 8 | E2 | float vector columns in `to_dataframe`, `to_arrow`, `to_columns`: JVM types by the Java element type (float[] gives float32 vector), native by value (a list stays a list, but `to_columns` turns any float32-exact float list into a float32 matrix) | BOTH-DIFFERENT, type only | S2 | M | 268 | still there |
| 9 | A2 | int and bool ndarray as positional parameter: JVM bound them as `float[]` (ints came back as floats, 2**62 lost digits in `to_json_list`) | JVM-BUG | S1 | L | 66 | FIXED on main for JVM (a7082f6), not re-run |
| 10 | B2 | empty float32 vector: JVM `to_columns`, `to_dataframe`, `to_arrow` raise `KeyError: 'dim'`, native returns `[]` | JVM-BUG | S3 (crash) | L | 36 | still there |
| 11 | A3 | `np.float32(0.1)` into a DOUBLE property: JVM stores 0.1, native stores 0.10000000149011612 | BOTH-DIFFERENT (native is the exact widening, JVM the text form) | S1 (1e-8) | L | 54 | still there |
| 12 | A4 | `5e-324` through `insert_many` comes back as `Decimal('5E-324')` on JVM, float on native | JVM-BUG | S2 | L | 20 | still there |
| 13 | W1-W4 | exception classes: int past 64 bits (12), time and uuid (16), lone surrogate (3), raw Java `IllegalArgumentException` from `record_api` (2) | see section W | S3/S4 | L | 33 | still there |
| 14 | D1, D2 | all-null columns in `to_arrow` are `null` type on native, `string` on JVM (46); Decimal `1E+2` reads `100` in JVM columns (24) | cosmetic, S2 | S2 | L | 70 | still there |

DIFF cells by cause: 282 + 386 + 234 + 80 + 546 + 108 + 268 + 66 + 36 + 54 + 20 + 33 + 70 = 2,183. Cause S1 (rank 2) is not in that sum: its cells are SAME on both builds and appear under INPUT-MISMATCH and BOTH-RAISE.

## Details

### A1 float64 ndarray becomes float32 (rank 1)

| Write path | native | JVM |
|---|---|---|
| `sql_named`, `sql_content_named`, `record_api` | float32 widened (lossy) | exact doubles |
| `sql_param` (lone `?`) | float32 widened | float32 widened (same) |
| `insert_many`, `insert_many3` | exact doubles | exact doubles |
| declared `ARRAY_OF_FLOATS` | float32 both | float32 both |

Examples (object reader `to_list`, `np.array([0.1, 0.2, 0.3])`):

- `np_f64_3/undecl/sql_named/to_list`: N `[0.10000000149011612, 0.20000000298023224, 0.30000001192092896]` (`eq` false, `eqv` false), J `[0.1, 0.2, 0.3]` (`eqv` true).
- `np_f64_768/undecl/sql_named/to_list`: N hash `6984ad3348d487ef` (`eqv` false), J hash `7428de16be54b4ed` (`eqv` true).
- `np_f64_3/undecl/sql_param/to_list`: N and J both `0.10000000149011612...` (shared).

Native lines: `src/arcadedb/_native/codec.py:93-101` (`_default`, binary mode: `ascontiguousarray(value.ravel(), dtype=np.float32)` and the `"B"` tag) reached from `encode_params` through `_prep` (`:180-187`) and sent by `database.py:531-540` (`if lib.BINARY_PARAMS`). The bulk path avoids it on purpose: `row_default` (`codec.py:203-214`) turns a non-float32 float array into `tolist()`, comment "a float64 array stored on an undeclared property keeps its doubles, as on the JPype path". So the predicted cause is confirmed, but only for named and record paths.

JVM lines: `type_conversion.py:531-546` (`convert_python_to_java`: "a float64 array keeps its doubles", float32 crosses as `float[]`) for named, content and record; `core.py:327-331` (`_convert_args`: a float ndarray among positional arguments is `to_java_float_array`, comment "a float array is a query vector") for `?`. So positional float64 loses on both builds by design of the query-vector rule. Main: unchanged for floats (a7082f6 only moved int and bool arrays).

Fix direction: in `_default` send only `dtype == float32` through `"B"`; a float64 array goes as `["F", value.tolist()]` (the non-binary branch at `:102` already does it). For the positional rule on both builds, keep float32 only for float32 arrays and bind float64 arrays as `ArrayList<Double>` once `vectorNeighbors` is confirmed to accept a double list.

Shared test: `np.array([0.1, 0.2, 0.3])` (float64) as `v` in `INSERT INTO T SET v = :v` (and `CONTENT :row`, and `new_document().set("v", arr).save()`), undeclared property, read by `to_list` and `lookup_rid`. Expect `[0.1, 0.2, 0.3]` exactly on both builds. A second test with the lone `?` form pins whichever contract is chosen (float32 on both or doubles on both).

### S1 (shared) a lone dict as the positional parameter is NULL

Cells: `map_nested/undecl/sql_param/to_list`, `M_none/MAP/sql_param/to_list`: N and J both `NoneType`; the same map by `sql_named` reads back whole. All 20 `M_<x>` values and the four `map_*` values behave so (2 cells per reader: `undecl` and `MAP`).
`sql_content` (`CONTENT ?` with `[{...}]`) raises on both builds for 112 values x declared types (252 BOTH-RAISE cells), message `Invalid value for UPDATE CONTENT: null`. Same cause: the probe's `[dict]` wrapper is itself read as the named map.

Native: `codec.py:163` takes the lone list as the parameter list, then `:180-184` ("a lone mapping (also alone in a list) is the named map"). JVM: `core.py:314-320` expands the lone list, then the Java call sees one `Map` and uses it as named parameters. The docstring of `encode_params` states the rule ("Same selection as the JPype path"), so it is DOCUMENTED as a selection rule, but the result is a silent NULL, not an error.

Fix direction: when named parameters are chosen and the statement text has `?` placeholders (and no `:name`), raise `ValueError` ("a dict alone is the named map; wrap it as `(d,)`"), or accept a one-element tuple as the way to bind one map. Do this in both builds.

Shared test: `db.command("sql", "INSERT INTO T SET k = 1, v = ?", {"a": 1})` and the `[{"a": 1}]` form. Expect a clear error (or the map stored, once a binding form exists) on both builds, never a NULL.

### C2 `to_dataframe` on datetimes (rank 3)

- `dt_naive_us/undecl/sql_param/to_dataframe`: N dtype `datetime64[us]`, `2026-10-03T12:34:56.123456`; J dtype `datetime64[ms]`, `2026-10-03T12:34:56.123000`.
- `dt_y9999_us/undecl/sql_param/to_dataframe`: N `9999-12-31T23:59:59.999999`, J `9999-12-31T23:59:59.999000`.
- `date_2026/undecl/sql_param/to_dataframe`: N `datetime.date` in an object column, J `pandas.Timestamp` in `datetime64[ms]`.

Native: `_native/database.py:305-308` (`to_dataframe` is `pd.DataFrame(self._drain_dicts())`, the row values untouched). JVM: `results.py:610-650` (`to_dataframe` builds from `to_columns`, whose datetimes are `datetime64[ms]`, `:767` and the docstring at `:695-700`). Native `to_columns` and `to_arrow` also cut to ms (`_native/columns.py:106-117`, `:147-150`), so those two agree with the JVM and are DOCUMENTED (`results.py:700` says `datetime64[ms]`); only native `to_dataframe` differs from them.
Stored value is microseconds (the object readers return `.123456` on both builds), so the JVM `to_dataframe` drops digits that the engine holds.

Fix direction: decide one contract. Preferred: when the column is DATETIME_MICROS (or any value has microseconds), emit `datetime64[us]` in `to_columns`, `to_arrow` (`timestamp[us]`) and `to_dataframe` on both builds; native `to_dataframe` then also stops returning `date` objects (or JVM returns object `date` for DATE columns).

Shared test: undeclared `datetime(2026, 10, 3, 12, 34, 56, 123456)` and `date(2026, 10, 3)`, `insert_many`, read by `to_dataframe`, `to_columns`, `to_arrow`. Expect the same dtype and `.123456` on both builds.

### B1 NaN and infinities (rank 4)

- `float_nan/undecl/sql_param/to_json_list`: N `nan`, J `NoneType`.
- `L_float_nan/undecl/sql_param/to_dataframe`: N `[nan]`, J `[None]`.
- `L_float_inf/undecl/sql_param/to_arrow`: N `list<item: double>` `[inf]`, J `list<item: null>` `[None]`.
- `M_float_inf/undecl/sql_named/to_json_list`: N `{'x': inf}`, J `{'x': None}`.

The object readers (`to_list` and the others) agree: NaN and inf survive on both. The loss is in the JSON route of the JVM: `to_json_list` serialises on the Java side (`results.py:521-566`), list and map columns of `to_columns` are JSON-typed (`results.py:785`, `json.loads(bytes(data))`), and JSON has no NaN. Native keeps Python floats (`NativeCodec.java:11` carries non-finite values as `["f", "NaN"]`, `codec.py:309-318` restores them). The probe author's "NaN in a list loses on both" is refuted: only the JVM loses.
Top-level NaN in `to_columns` is fine on both (float64 array).

Fix direction: Java side emit non-finite values as the tagged form (or strings that the Python decode restores) in the JSON column and `to_json_list` writers; at least document that `to_json_list` maps NaN to None.

Shared test: `[float('nan')]`, `{"x": float('inf')}` and top-level `float('-inf')` through `sql_named`, read by `to_json_list`, `to_columns`, `to_dataframe`, `to_arrow`. Expect NaN or inf back (or the documented replacement, identical on both builds).

### C1 native `to_json_list` epoch milliseconds (rank 5)

- `dt_pre1970_us/undecl/sql_param/to_json_list`: N `-14182939499`, J `-14182939500` (value `1969-07-20T20:17:40.500001`, floor is `...500`).
- `dt_y9999_us/undecl/sql_param/to_json_list`: N `253402300800000` (that is year 10000-01-01), J `253402300799999`.
- `M_dt_y9999_us/undecl/sql_named/to_json_list`: same pair in a map.

Native: `codec.py:367-373` `json_native`: `int((value - EPOCH).total_seconds() * 1000)`. `total_seconds()` is a float, `int()` truncates toward zero, so negative non-integer milliseconds round up and values near 2.5e11 seconds round across a millisecond. DATE (`:374-380`) has the same shape but whole days are exact, so no cell differs. JVM floors in Java. The form (DATE and DATETIME as epoch ms) is DOCUMENTED (`results.py:535-541`); only the rounding differs.
Untested hazard of the same line: a value whose milliseconds are exact (for example `.123000`) can come out one millisecond low when the float product is just under the integer. The probe has no such value.

Fix direction: integer arithmetic: `(value - EPOCH) // timedelta(milliseconds=1)` (floor, exact).

Shared test: datetimes `1969-07-20T20:17:40.500001`, `9999-12-31T23:59:59.999999`, and `2026-10-03T12:34:56.123000`, `.001000`, `.002000` through `insert_many`, read by `to_json_list`. Expect floor of exact milliseconds on both builds.

### B3 nested temporal, Decimal and int keys in lists and maps (rank 6)

- `L_dt_naive_us/undecl/sql_param/to_dataframe`: N `[datetime(2026,10,3,12,34,56,123456)]`, J `[1791030896123]`.
- `L_date_2026/undecl/sql_param/to_arrow`: N `list<item: date32[day]>`, J `list<item: int64>` `[1790985600000]`.
- `L_dec_1p10/undecl/sql_param/to_columns`: N `[Decimal('1.10')]`, J `[1.1]` (float).
- `map_intkeys/undecl/sql_named/to_json_list`: N keys `1, 2` (int), J keys `'1', '2'` (str).

Native keeps Python values from the rows (`columns.py:127-167` only types top-level scalars; a list falls to `pa.array`). JVM list and map columns are `json` typed (`results.py:785`), so the Java JSON writer applies its to-JSON rule (date and datetime as epoch ms, Decimal as double, keys as text). The same rule is DOCUMENTED for `to_json_list` (`results.py:535-541`), but not for `to_columns`, `to_dataframe`, `to_arrow`, where a list of datetimes silently changes meaning. The object readers agree on both builds (the value comes back whole), so this is read-path only. A 30-digit Decimal inside a list would also lose its digits on JVM (the top-level Decimal does not, `dec_30digits` `to_arrow` is `decimal128(31, 1)` on both).

Fix direction: JVM `ColumnBatcher` (jar side) should write nested values through the typed row encoder that `to_list` already uses, or the Python side should read list and map columns back through `convert_java_to_python`. Until then document that nested values in the columnar readers are JSON-typed.

Shared test: `[datetime, date, Decimal("1.10")]` and `{"k": date}` stored on an undeclared property, read by `to_list` (expect whole) and `to_dataframe` (expect the same Python types on both builds).

### E1 `to_json_list` and float32 text (rank 7)

- `float_0p1/FLOAT/sql_param/to_json_list`: N `0.10000000149011612`, J `0.1`.
- `np_f32_7/undecl/sql_param/to_json_list`: N `0.3333333432674408`, J `0.33333334` (JVM text of a float32).
- `np_i64_3/undecl/sql_param/to_json_list`: J `1099511600000.0`, N `1099511627776` (JVM side of A2, fixed on main).

JVM `to_json_list` serialises float and `float[]` values with Java `Float.toString` (shortest text for a float32); parsed as a double it is not the stored float32 value. Native widens the float32 exactly (`NativeCodec.java:17`: "a float widens to double"). The object readers on both builds return the widened value. So `to_json_list` and `to_list` disagree on the JVM for float32 data. JVM is nearer to the typed decimal, native nearer to the stored number. Fix direction: JVM writer widens float to double before printing (one rule with `to_list`). Cause lives in the engine JSON writer or the `ColumnBatcher`/JSON batch code in the jar: UNVERIFIED which.

Shared test: `FLOAT` property holding `0.1`, read by `to_list` and `to_json_list`. Expect the same double on both readers, on both builds.

### E2 float vector column typing (rank 8)

- `np_f32_3/undecl/sql_param/to_dataframe`: N object column of Python float lists, J object column of `float32` ndarray slices (`eq` true on JVM).
- `np_f64_3/undecl/sql_named/to_arrow`: J `fixed_size_list<item: float>[3]`, N `list<item: double>`.
- `list_f32exact_100/undecl/sql_param/to_columns`: N float32 matrix shape `[1, 100]`, J list of 100 floats.
- `L_float_m0/undecl/sql_param/to_columns`: N `float32` array shape `[1, 1]` with `-0.0`, J `[-0.0]`.

Native `to_columns` calls `_float_vectors` (`columns.py:53-78`, used at `:87-91`) on every non-numeric column: any column of equal-length float lists that float32 holds exactly becomes a float32 matrix, so a one-element list `[-0.0]` or `[0.5, 1.5]` changes type (and a column of mixed lengths does not). Native `to_dataframe` and `to_arrow` do not do this (`pd.DataFrame(rows)`, `pa.array`), so the three native readers disagree among themselves. JVM decides on the Java element type: a stored `float[]` reads as `f4v` (`results.py:779-784`), a `List<Double>` as JSON. The docstring of `_float_vectors` states the native rule. Value is equal in all these cells, type and shape differ.

Fix direction: make `to_columns` vector detection depend on the declared type (`ARRAY_OF_FLOATS`) where the engine says so; for undeclared lists return lists on both builds. Make native `to_dataframe` and `to_arrow` produce the same column kinds as native `to_columns`.

Shared test: undeclared `[0.5, 1.5]` (LIST) and declared `ARRAY_OF_FLOATS` `[0.5, 1.5]`, both read by `to_columns`, `to_dataframe`, `to_arrow`. Expect list for the first and float32 matrix for the second, on both builds.

### A2 int and bool ndarray as positional parameter (fixed on main)

`np_i64_3/undecl/sql_param/to_list`: N `[1, 2, 1099511627776]` (int), J `[1.0, 2.0, 1099511627776.0]` (float). `np_i64_big`: J `4.611686018427388e+18` (float). Only `sql_param` differs (11 cells per value). Cause was `core.py` `_convert_args` sending every ndarray through `to_java_float_array`; a7082f6 limits that to float dtypes and adds tests in `tests/test_numpy_support.py`. Needs one re-run of the 66 cells on a wheel built from main; if the shared test below passes, close it.

Shared test: `np.array([1, 2, 2**40])` int64 and `np.array([True, False])` as the lone `?` in `INSERT ... SET v = ?`, read by `to_list`. Expect Python ints (bools) on both builds.

### B2 empty float32 vector

`np_f32_empty/undecl/sql_param/to_columns`: N `[]` (list), J raises `KeyError: 'dim'`. Same for `to_dataframe` and `to_arrow` (36 cells). JVM: `results.py:782` and `:937` read `col["dim"]` for an `f4v` column; the Java header evidently omits `dim` for a zero-length vector (jar side UNVERIFIED). Fix direction: write `dim: 0` in the jar, and read `col.get("dim", 0)` in Python. Shared test: an empty float32 array stored and read by `to_columns`; expect an empty list or `(1, 0)` array on both builds, never an exception.

### A3 `np.float32` scalar into DOUBLE

`np_float32_scalar/DOUBLE/sql_named/to_list`: N `0.10000000149011612`, J `0.1`. Undeclared and `FLOAT` are SAME on both. Native: `codec.py:108-109` `float(value)` (exact widening). JVM: JPype hands a Java `Float`; the engine's Float to DOUBLE conversion appears to go through decimal text (UNVERIFIED, engine side). Verdict BOTH-DIFFERENT. Fix direction: convert `np.floating` to Python `float` in `convert_python_to_java` for both builds (one value, no engine rule involved). Test: `np.float32(0.1)` into a DOUBLE property, `to_list`; expect `0.10000000149011612` on both.

### A4 `5e-324` through `insert_many`

`float_tiny/undecl/insert_many/to_list`: N `5e-324` (float), J `Decimal('5E-324')`. Only `insert_many` and `insert_many3` differ; other write paths return float. JVM bulk path is `json_bulk_dumps` (`type_conversion.py:734-766`, `allow_nan=False`), read by the engine's JSON parser; the parser apparently reads a number that underflows a double as a `BigDecimal` (UNVERIFIED, engine). Native does not go through that parser for floats (`insert_rows_columnar`, `database.py:_insert_chunk`). Fix direction: engine JSON number parse keeps `Double` when the text is a valid double; or `json_bulk_scalar_ok` (`type_conversion.py:669-695`) refuses subnormals. Test: `5e-324` and `2.2250738585072014e-308` through `insert_many`; expect `float`.

### W exception classes (rank 13)

| Cause | Cells | Native | JVM | Where |
|---|---|---|---|---|
| W1 int past 64 bits (`int_2p63`, `int_2p64`, `int_m2p63m1`) | 12 DIFF (+20 EXC-MSG-DIFF) | `ArcadeDBError` "integer out of range for a 64-bit parameter" | `OverflowError` "int too big to convert" on `insert_many`, `insert_many3`, `record_api`; `ArcadeDBError` wrapping the same text on SQL paths | native Java side (`Json.java`/`NativeCodec.java`), JVM JPype (`type_conversion.py:589` comment) |
| W4 `time`, `uuid` | 16 | `TypeError` "cannot pass time as a parameter on the native backend" (`codec.py:112-114`) | `ArcadeDBError` "Unable to convert" / "must be real number, not UUID" / "No matching overloads found" | refusal on both; native class is the clearer one |
| W3 lone surrogate | 3 (+8 EXC-MSG-DIFF) | `ArcadeDBError` "The string cannot be stored with the UTF-8 charset" | `UnicodeEncodeError` on bulk and record paths, `ArcadeDBError` on SQL | refusal on both, nothing stored |
| W2 raw Java exception | 2 | `ArcadeDBError` wrapper | raw `java.lang.IllegalArgumentException` from `record_api` for `int_2p31` into INTEGER and `1e308` into FLOAT | JVM `Document.set` is not wrapped |

All four refuse the value on both builds; none stores a wrong value. Fix direction: one error contract in both builds (`ArcadeDBError` subclass or `ValueError`/`TypeError` mapping for unsupported types and out-of-range numbers); wrap `record_api` JVM exceptions. Shared tests: `2**63` (`pytest.raises(ArcadeDBError)` or `OverflowError`, one class), `datetime.time(1, 2, 3)` and `uuid.uuid4()` as parameter (same class), `"a\ud800b"` (same class), `2**31` into INTEGER by `record_api` (same class).

### D1, D2 cosmetic

- D1: `none/undecl/sql_param/to_arrow` N `arrow_type null`, J `string` (all-null column; 46 cells including the `M_*` rows that read NULL through S1). Fix: JVM column type for an all-null column should be `null`, or native `string`; pick one.
- D2: `dec_exp/undecl/sql_param/to_columns` N `Decimal('1E+2')`, J `Decimal('100')` (value equal, `eqv` true; 24 cells). JVM decodes through plain text.

## Predictions of the probe author, checked

| # | Prediction | Result |
|---|---|---|
| 1 | float64 ndarray param sent as float32 on native | confirmed for named, content-named, record paths; the lone `?` is float32 on both builds; `insert_many` is exact on both (A1) |
| 2 | ints past 64 bits raise with different classes | confirmed, class differs only on bulk and record paths, SQL paths differ in text only; both refuse (W1) |
| 3 | time and uuid refused with TypeError on native | confirmed, JVM also refuses (different class) (W4) |
| 4 | set values | refuted as a parity cause: set and tuple come back as lists on both builds (by design); no DIFF |
| 5 | dicts with non-str keys | object readers SAME (int keys kept on both); differ only in `to_json_list`, `to_columns`, `to_dataframe` where JVM turns keys into str (B3). The shared problem is S1 (lone dict) |
| 6 | float list length boundary (JVM 31/32, native 64) | refuted as a cause: `np_f64_31` and `np_f64_32` give identical DIFF counts and the same output classes. `type_conversion.py:_FLOAT_LIST_MIN = 32` and `codec.py:20 _FLOAT_LIST_MIN = 64` only choose a transport (double[] or float32 side buffer, the latter only when exact in float32), the value is the same either way |
| 7 | numpy float32 scalar widening | confirmed only for a DOUBLE-declared property (A3) |
| 8 | datetimes: DATETIME vs micros, years 1 and 9999, pre-1970 | object readers agree on both builds for all of them; DIFF only in `to_dataframe` (C2) and native `to_json_list` rounding (C1) |
| 9 | columnar readers differ | confirmed: B1, B2, B3, C2, D1, D2, E2 |
| 10 | `to_json_list` DATE as millis, Decimal as float | same on both builds and DOCUMENTED (`results.py:535-541`); only the rounding (C1) and NaN (B1) and float32 text (E1) differ |
| 11 | bytes come back as int lists on both | confirmed, shared, DOCUMENTED (`NativeCodec.java:17`; JVM comment in `type_conversion.py` "reads back as a list of signed ints") |
| 12 | Decimal | object readers same; JVM loses exponent form in columns (D2) and nested Decimal to float (B3) |
| 13 | lone surrogate | both refuse, class differs (W3) |
| 14 | NaN and inf | object readers same; JVM None in JSON routes (B1) |

## Shared INPUT-MISMATCH: both builds lose or change information

Counts are cells in the INPUT-MISMATCH section (object readers unless stated). "Documented" means the code or comment says so.

| Id | What both builds return | Cells (object readers) | Status |
|---|---|---|---|
| S1 | a dict alone as the positional parameter is stored as NULL (`map_*`, `M_*`, `sql_param`) | 14 per map value (2 per reader) | BUG, not documented as a result (see S1 above) |
| S1b | `INSERT ... CONTENT ?` with a dict cannot be run: error `Invalid value for UPDATE CONTENT: null`; the whole `sql_content` write path of the probe is therefore untested for values | 252 BOTH-RAISE | same cause as S1; use `CONTENT :row` |
| S2 | float32 or float64 ndarray as lone `?`: float32 values stored (`np_f64_*/undecl/sql_param`) | 6 to 18 per reader per value | limit by the query-vector rule (`core.py:331`, `codec.py:94-101`); document or change (A1) |
| S3 | `bytes` come back as a list of ints (`bytes_empty`, `bytes_nul`, `bytes_all256`, `bytes_1mb`, `L_`/`M_bytes_nul`) | 84 per value | DOCUMENTED (`NativeCodec.java:17`, `type_conversion.py` byte[] comment); nothing restores `bytes` |
| S4 | tz-aware datetime comes back naive UTC wall clock (`dt_utc_us`, `dt_p0900_us`, `dt_y9999_p0900`, nested) | 126 per value | DOCUMENTED (`type_conversion.py`: "The engine stores DATETIME as a UTC wall clock") |
| S5 | a declared type coerces (`DOUBLE` of `2**53+1` is `2**53`, `FLOAT` of `0.1` widens, `DATETIME` keeps ms, `DOUBLE` of Decimal is float) | 42 to 126 per value | by design of the schema |
| S6 | `to_json_list`: DATE and DATETIME as epoch ms, Decimal as float (30-digit Decimal gives `1.2345678901234568e+29`) | all temporal and Decimal values | DOCUMENTED (`results.py:535-541`) |
| S7 | `to_arrow` of a mixed or nested list: the whole list becomes one Python-repr string, e.g. `"[1, 'a', None, True, 2.5, 1099511627776, -0.0]"` (`list_mixed`, `list_nested`) | 12 each | native fallback `columns.py:161-166`; JVM gives the same string; not documented |
| S8 | tuple and set come back as list; `np.float32`/`np.int64` scalar come back as Python float/int | 84 per value | by design (README of the probe) |
| S9 | `to_columns` and `to_dataframe` of scalars return numpy types (`numpy.int64`, `numpy.bool`) | informational | by design |

NaN in a list is NOT a shared loss: native keeps it, JVM loses it (B1).

## Fix first (three)

1. **A1, float64 ndarray to float32 on native named and record paths.** Silent loss of 9 digits in the most common numeric input of this library (embeddings as float64), one condition in `_default` (`dtype == float32` only), no engine involvement, and the JVM build and the native `insert_many` path already show the intended behaviour. Then decide the positional rule for both builds.
2. **S1, a dict alone as positional parameter binds NULL.** Silent data loss on both builds, with no error and no way for the user to see it; the fix is a check in `encode_params` and `_convert_args`, and one test. It also explains the 252 failing `CONTENT ?` cells, so the probe can then test that path for values.
3. **C2 together with C1, datetimes through `to_dataframe` and `to_json_list`.** Datetimes with microseconds are the second most common value; JVM `to_dataframe` drops microseconds silently (one contract change in `to_columns`/`to_dataframe`), and native `to_json_list` is one line to fix with integer arithmetic (`json_native`, `codec.py:367-373`). B1 (NaN as None on the JVM JSON route) is next, but needs a jar change.

A2 needs no work except one confirming re-run on a wheel built from main.
