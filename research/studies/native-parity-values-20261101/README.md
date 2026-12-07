# native-parity-values-20261101

Value round-trip probe for ArcadeData/arcadedb-python: store a wide set of Python values through every public write path, read them back through every public read path, on the native wheel and the JVM wheel, and report where the two builds disagree. Written against origin/main (e353330c5c wheels). Nothing here has been run yet.

## Files

- `probe.py <workdir>`: one fresh database under `<workdir>/db`, prints `VAL <cell> <json>` lines (plus `VAL backend`, `VAL info/*`, `PLAN n`, `DONE n`).
- `run.sh`: runs the probe on both wheels (sequentially, `uv run --no-project --python 3.12 ... python -I`), then `compare.py`. Writes `native.out`, `jvm.out`, `*.err`, `ids.diff`, `compare.out` here; work dirs go under `~/build-scratch/native-parity-values-20261101/`. Exit 0 only when both runs printed every cell id.
- `compare.py`: builds `compare.out`.

## Cell id

`<value>/<declared>/<write path>/<read path>`. The read path `write` is the write itself (`{"ok":true}` or the exception).

- Values (118): None, bool, ints (0, -1, 2**31-1, 2**31, 2**53+1, 2**63-1, -2**63, and 2**63, 2**64, -2**63-1 which both builds should refuse), floats (0.1, -0.0, 1e308, NaN, inf, -inf, 5e-324), numpy float32 and int64 scalars, Decimals (1.10, 30 digits, 1E+2, tiny negative), strings (non-BMP, NUL, empty, 1 MB, lone surrogate), bytes (empty, NUL, all 256, 1 MB), datetimes (naive, naive with microseconds, aware UTC, aware +09:00, before 1970, epoch, year 1, year 9999, year 9999 at +09:00), dates (2026, before 1970, year 1, year 9999), time, uuid, tuple, set, lists (empty, ints, mixed, with datetime/date/Decimal/bytes, nested, 100 doubles, 100 float32-exact), maps (empty, nested, with datetime/date/Decimal/bytes, int keys), numpy arrays (float32 of 0/3/7/8/768, float64 of 3/31/32/768, int64, int32), and `L_<x>` / `M_<x>` for 20 scalars inside a one-element list and a one-key map.
- Declared: `undecl` (schemaless) or the ArcadeDB type of property `v`: STRING, BOOLEAN, INTEGER, LONG, FLOAT, DOUBLE, DECIMAL, BINARY, DATETIME, DATETIME_MICROS, DATE, LIST, MAP, ARRAY_OF_FLOATS (the types that fit the value; one document type per declared type, `BUCKETS 1`, `k` indexed).
- Write paths: `sql_param` (`INSERT ... SET v = ?`), `sql_named` (`SET v = :v`), `sql_content` (`CONTENT ?` with a dict), `sql_content_named` (`CONTENT :row`), `insert_many` (one row), `insert_many3` (three rows of one shape: the native build sends such a chunk as columns), `record_api` (`new_document().set().save()`). A list, tuple or dict alone as the one `?` argument is wrapped in a list, as the docs say, else it is read as the parameter list or the named map.
- Read paths: `to_list`, `to_list_star` (`SELECT FROM`), `result_get` (iterate, `Result.get`), `first_get` (`first().get`), `to_dict`, `record_get` (`get_element().get`), `lookup_rid` (`lookup_by_rid`), `to_json_list`, `to_columns`, `to_dataframe`, `to_arrow`. A reader a build lacks prints `{"absent":...}`; `VAL info/readers` lists what each build has.
- The cell JSON holds the Python type name and a canonical value: `repr` for floats, `str` for Decimal and int, `isoformat` plus tzinfo type for datetimes, length and hash for long strings, bytes and lists, dtype and shape and hash for arrays. `eq` says the output description equals the input description (type and value), `eqv` says it equals by value only.

About 22,000 cells per build; expect minutes, not seconds (the 1 MB cells dominate).

## Reading compare.out

- `SAME <cell>` or `DIFF <cell> native=<json> jvm=<json>`. Two exceptions of the same class with different text count as SAME and are listed under `EXC-MSG-DIFF`.
- `SUMMARY` has the counts and DIFF tallies by value, write path and read path (start with the value with the most DIFFs).
- `BOTH-RAISE`: writes refused by both builds (shared refusal, not a parity issue).
- `INPUT-MISMATCH`: both builds returned something other than the input through an object reader. This is where a shared bug shows (a tuple that comes back a list is by design; an int that comes back a float, a lost microsecond or a Decimal that comes back a float is not). The `-COLUMNAR` section is the same for the readers that change types on purpose.
- A DIFF is a lead to verify (rerun that cell alone, on both JDKs if it involves the JVM build, and read the engine), not a verdict. The probe also checks nothing about which build is right.
