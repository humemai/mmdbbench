<!-- REMOVE WHEN: the verdict is folded into the native bulk-insert decision (prototype built or dropped) and the design note is either implemented or rejected. No number here goes into public docs. -->
# How much of the native wheel's bulk-insert cost is the JSON text? (2026-10-25)

Question: the native wheel crosses from Python into the image as JSON text (`insert_many`: `json_bulk_dumps` -> `arcadedb_n_insert_rows`; the DataFrame path adds `.tolist()` first). What share of a bulk insert's wall time and of its allocation/copy volume is that text, and what would a binary transport (the JVM wheel's `FloatVectors` / columnar bridge, PR #496, `jpype-glue-ab-laptop-20261023`: 76-77% faster crossings) buy on the native side? UNTIMED and indicative: wall-clock splits and GC logs, one process per arm, no profiler, no image build.

## Rule (written before the first measurement, 2026-10-25)
Build the prototype only if JSON (serialize + parse, i.e. everything that exists only because the rows are text) is >= 25% of the bulk-insert wall time, or >= 25% of the allocated or copied bytes, on the mixed 1M-document load. Judged on the shape WITH the UNIQUE index on `id` (the shape of `scale_probe.py` and of the earlier GC studies, and the realistic one). The no-index shape is the upper bound of the share; if only it crosses 25% the verdict is "borderline, no prototype". The share is measured as the difference to the binary path on the same data where a binary path exists (`insert_columns`: numeric and vector columns), and as direct stage clocks otherwise.

Amendment, still before the full run (the 20k-row smoke runs only debugged the harness; no figure from them is used): native has no binary path for strings, so the JSON share of the mixed load is a range, not a point. Low end: the strings add only engine cost (in-image text cost taken from the numeric+vector arms); high end: everything the mixed JSON arm costs over the `insert_columns` arm is text. The rule is applied to the MIDPOINT of the range, on each of the three measures (wall time, in-image allocated GB, in-image copied GB) on the indexed shape; one measure at or above 25% fires it. Row building (`.tolist()`, dict build) exists because the input is rows of dicts, not because of JSON; it is reported beside the share and does not count toward it.

## Method
- Engines: the native dev1 wheel (`arcadedb_native`, extracted in `~/build-scratch/gc-split/nat`, library built from bindings commit 67e7d7ed14, `libarcadedb.so` exports both `arcadedb_n_insert_rows` (JSON) and `arcadedb_n_insert_cols` (binary: int64, float64, bool, float32 vectors; no strings)); the JVM wheels of `jpype-glue-arms-312` (cp312): `main` (JSON through `DocumentBatcher.insertManyJson`, JPype string conversion) and `branch` (= PR #496: vectors cross as one binary `float[]` matrix beside the JSON; `insert_columns` crosses typed arrays incl. `Object[]` strings). No native image built.
- Workload (`probe.py`): 1,000,000 documents of type `D`: `id` INTEGER, `grp` INTEGER, `val` DOUBLE, `cat` STRING (20 values), `txt` STRING (6-30 chars), `vec` ARRAY_OF_FLOATS (32 x float32, seed 7). Column sets: `mixed` (all), `numvec` (id, grp, val, vec), `num` (id, grp, val). With or without `CREATE INDEX ON D (id) UNIQUE` (`i1`/`i0`).
- Paths: `json` = `db.insert_many` on dict rows built the way `dataframe.py` builds them (`.tolist()` per column, `dict(zip(...))`, 100,000-row slices; `insert_many` itself chunks 10,000 rows, 10,000 per transaction); `cols` = one `db.insert_columns` call (native: one `arcadedb_n_insert_cols` crossing, JVM branch: typed arrays); `sql` = `INSERT INTO D SET ... :params` per row, 100,000 rows (its params are JSON too, so it is not a JSON-free path).
- Stage clocks (wrappers around the wheels' own functions, same process): Python-side `.tolist()`, dict build, `json_bulk_dumps` (type-check loop + `json.dumps`, split), UTF-8 encode of the payload, the whole `arcadedb_n_insert_rows` call (crossing + in-image parse + engine insert + reply), commit. The crossing alone is probed after the load: `arcadedb_n_insert_rows` with `[]` padded by whitespace to the average chunk size (strlen + copy into the image + whitespace scan). In-image parse cannot be isolated without an image build; it is obtained as the difference `json call - cols call` on identical numeric+vector data, which also contains the engine's per-row `set`/`save` differences (identical code in `BulkOps.insertRows` and `insertColumns`).
- GC: native `-Xmx8g -XX:+PrintGC -XX:+VerboseGC`; JVM wheels `-XX:+UseSerialGC -Xmx8g -Xlog:gc,gc+age=trace,gc+heap=debug` (Serial, as native; the JVM wheel's default is G1). `gcparse.py`: allocated GB = sum of (heap before a pause - heap after the previous one), copied GB = survivor-after + promoted per young collection (as `gc-survivors-20261023/native_copy.py`).
- Cores 8-13 through `quiet_build.sh` (`HEAVY_CPUS=8-13`). One run per arm unless a second pass is listed (`r2`); differences of a few percent are noise.

## Results
<!-- RESULTS:BEGIN (generated by finish.sh from out/ and packcost.json; do not edit by hand) -->
### Native wheel: wall-clock split per arm (seconds, 1M rows unless noted; mean of `n` runs)

`rows` = `.tolist()` + dict build; `serialize` = `json_bulk_dumps` (type-check loop + `json.dumps`, of which `dumps`); `utf8` = payload encode; `crossing call` = the whole entry-point call (crossing + in-image parse + engine insert + reply); `pack` = Python-side column packing of `insert_columns`; `commit` = commit crossings (inside `insert_many`). `other` = load - listed parts.

| arm | n | load s | rows/s | spread % | rows | serialize | dumps | utf8 | pack | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n-cols-num-i0 | 2 | 6.5 | 153182 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.03 | 6.5 | 0.00 | 0.0 | 28 | 0.2 | 1.3 | 0.4 | 269 | ok |
| n-cols-numvec-i0 | 2 | 5.3 | 190137 | 1 | 0.0 | 0.0 | 0.0 | 0.00 | 0.13 | 5.1 | 0.00 | 0.0 | 41 | 0.8 | 2.1 | 1.4 | 870 | ok |
| n-cols-numvec-i1 | 2 | 13.6 | 73584 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.14 | 13.5 | 0.00 | 0.0 | 165 | 3.5 | 9.0 | 3.6 | 903 | ok |
| n-json-mixed-i0 | 2 | 34.6 | 28921 | 0 | 2.5 | 14.2 | 11.1 | 0.09 | 0.00 | 17.1 | 0.28 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 960 | ok |
| n-json-mixed-i1 | 2 | 43.5 | 22991 | 0 | 2.5 | 14.2 | 11.1 | 0.10 | 0.00 | 19.3 | 7.01 | 0.4 | 296 | 6.4 | 15.2 | 5.6 | 985 | ok |
| n-json-num-i0 | 2 | 8.3 | 119958 | 0 | 0.4 | 0.6 | 0.5 | 0.01 | 0.00 | 7.1 | 0.15 | 0.1 | 32 | 0.3 | 1.5 | 0.4 | 235 | ok |
| n-json-numvec-i0 | 2 | 32.6 | 30668 | 0 | 2.1 | 13.9 | 10.9 | 0.08 | 0.00 | 15.7 | 0.44 | 0.3 | 156 | 2.6 | 8.1 | 2.7 | 752 | ok |
| n-json-numvec-i1 | 2 | 40.8 | 24517 | 1 | 2.1 | 13.8 | 10.8 | 0.08 | 0.00 | 17.9 | 6.56 | 0.3 | 294 | 5.4 | 14.8 | 4.9 | 792 | ok |
| n-probe-mixed-i0 | 2 | 3.5 | 28366 | 0 | 0.2 | 1.4 | 1.1 | 0.03 | 0.00 | 1.8 | 0.03 | 0.0 | 18 | 0.4 | 0.9 | 0.5 | 448 | ok |
| n-probe-numvec-i0 | 2 | 3.3 | 30442 | 0 | 0.2 | 1.4 | 1.1 | 0.03 | 0.00 | 1.6 | 0.02 | 0.0 | 18 | 0.3 | 0.9 | 0.4 | 404 | ok |
| n-sql-mixed-i0 | 2 | 4.9 | 20522 | 0 | 0.0 | 0.0 | 0.0 | 0.00 | 0.00 | 0.0 | 0.03 | 0.0 | 36 | 0.4 | 1.7 | 0.6 | 382 | ok |

### JVM wheels (Serial GC, `-Xmx8g`; same workload; `main` = JSON text, `branch` = PR #496: vectors binary beside the JSON, `insert_columns` typed arrays)

| arm | n | load s | rows/s | spread % | rows | serialize | split vectors | chunk call (Java side + bridge) | commit | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b-cols-mixed-i0 | 2 | 4.5 | 223913 | 1 | 0.0 | 0.0 | 0.0 | 4.5 | 0.00 | 45 | 1.1 | 2.6 | 1.0 | 1339 | ok |
| b-cols-mixed-i1 | 2 | 9.8 | 102300 | 3 | 0.0 | 0.0 | 0.0 | 9.8 | 0.00 | 166 | 2.9 | 9.1 | 2.7 | 2506 | ok |
| b-cols-numvec-i0 | 2 | 2.6 | 387753 | 5 | 0.0 | 0.0 | 0.0 | 2.6 | 0.00 | 16 | 0.4 | 2.1 | 0.5 | 931 | ok |
| b-json-mixed-i0 | 2 | 14.0 | 71344 | 1 | 2.5 | 1.1 | 1.4 | 10.2 | 1.01 | 70 | 1.9 | 3.9 | 1.5 | 1782 | ok |
| b-json-mixed-i1 | 2 | 20.7 | 48264 | 2 | 2.5 | 1.6 | 1.9 | 9.6 | 8.02 | 92 | 3.1 | 10.2 | 2.2 | 1277 | ok |
| b-json-numvec-i0 | 2 | 10.6 | 94180 | 3 | 2.1 | 0.9 | 1.3 | 7.7 | 0.50 | 57 | 1.4 | 3.2 | 1.1 | 1302 | ok |
| j-json-mixed-i0 | 2 | 39.1 | 25588 | 8 | 2.5 | 14.3 | 0.0 | 35.7 | 0.55 | 120 | 5.9 | 15.1 | 4.6 | 4125 | ok |
| j-json-mixed-i1 | 2 | 44.1 | 22665 | 2 | 2.5 | 14.4 | 0.0 | 35.7 | 5.45 | 112 | 5.8 | 21.8 | 4.4 | 1910 | ok |
| j-json-numvec-i0 | 2 | 41.2 | 24272 | 0 | 2.1 | 14.0 | 0.0 | 38.2 | 0.53 | 270 | 8.7 | 14.9 | 7.1 | 6082 | ok |

### Crossing alone (`[]` padded with whitespace to the average chunk; strlen + copy into the image + whitespace scan)

| payload | bytes per 10k-row chunk | ms per chunk | ms per 1M rows (100 chunks) |
|---|---|---|---|
| mixed | 7,665,460 | 8.3 | 834 |
| numvec | 7,206,577 | 7.8 | 785 |

### Python-side pieces, 1M rows, best of 2-3 (`packcost.py`, no database)

| piece | s |
|---|---|
| json_route_all_columns | 13.564 |
| json_route_numvec | 13.4 |
| json_route_strings_only | 0.47 |
| bin_numeric_tobytes | 0.018 |
| bin_vector_tobytes | 0.047 |
| bin_strings_ascii_join | 0.088 |
| bin_strings_utf8_perstring | 0.245 |

### The rule: JSON share on the mixed 1M-document load

JSON proper = serialize + utf8 encode (Python) + in-image text cost P. P is the crossing-call time of the JSON arm minus that of `insert_columns` on the same numeric+vector data (`cols` arm; both run the same `set`/`save` loop in `BulkOps`). Low bound: strings add only engine cost (P from numvec); high bound: all the extra time of the mixed arm over the `cols` arm is text (P = mixed JSON call - `cols` call). Allocation and copy are in-image heap only (the GC log cannot see Python).

| shape | wall s | serialize+utf8 s | P low s | P high s | JSON share of wall (low..high) | + row building (tolist, dict) | alloc GB | JSON alloc share (low..high) | copied GB | JSON copied share (low..high) |
|---|---|---|---|---|---|---|---|---|---|---|
| UNIQUE index on id | 43.5 | 14.3 | 4.4 | 5.8 | 43% .. 46% | +6% | 15.2 | 38% .. 41% | 5.6 | 22% .. 35% |
| no index | 34.6 | 14.3 | 10.6 | 12.0 | 72% .. 76% | +7% | 8.4 | 70% .. 75% | 3.3 | 40% .. 58% |

### Verdict (indexed shape, midpoint of the range)

| measure | JSON share (midpoint) | >= 25%? |
|---|---|---|
| wall | 45% | yes |
| alloc | 39% | yes |
| copied | 28% | yes |

**Rule: BUILD the prototype (wall, alloc, copied >= 25%).**

- Binary crossing, strings packed as ASCII blob + offsets: saves serialize+utf8 14.3 s + in-image text 5.1 s (midpoint; range 4.4..5.8) - packing 0.2 s = **19.2 s of 43.5 s (44%)**, load 43.5 -> 24.3 s (1.79x). With the caller handing columns instead of rows it also drops row building (2.5 s): 21.7 s (50%).

- Binary crossing, strings packed as per-string UTF-8: saves serialize+utf8 14.3 s + in-image text 5.1 s (midpoint; range 4.4..5.8) - packing 0.4 s = **19.0 s of 43.5 s (44%)**, load 43.5 -> 24.5 s (1.78x). With the caller handing columns instead of rows it also drops row building (2.5 s): 21.6 s (50%).
- In-image allocation: 15.2 GB -> about 9.2 GB; copied 5.6 GB -> about 4.0 GB (midpoint of the range; Python-side allocation not in these logs).
- Reference, JVM wheel, same data, indexed: JSON `main` 44.1 s; `branch` binary vectors 20.7 s; `branch` `insert_columns` 9.8 s (0.22x of main). Native JSON 43.5 s; native `insert_columns` is numeric+vector only (`n-cols-numvec-i1` 13.6 s vs `n-json-numvec-i1` 40.8 s).

<!-- RESULTS:END -->

## Design note: a binary crossing for the native C API (Step 2, no code yet)
Built only if the verdict above says BUILD; otherwise this stays the record of what was considered.

**Today.** `insert_many` -> `json_bulk_dumps` (a type-check loop over every value, then `json.dumps`) -> UTF-8 encode -> `arcadedb_n_insert_rows(h, type, text)` -> in the image `Chars` (strlen scan + copy into a per-thread `byte[]`) -> `Json.rows` parses one row at a time into one reused `HashMap` (a boxed `Long`/`Double`, a `String` per string, an `ArrayList<Double>` per vector) -> `doc.set` per property, `save()`. `arcadedb_n_insert_cols` is already binary but carries only int64, float64, bool and float32 vectors; `bulk.insert_columns_fast` returns `None` (JSON rows) for any other column, and the DataFrame path (`dataframe.py::_insert_documents_native`: `.tolist()`, `dict(zip(...))`, `insert_many`) never calls it.

**Proposal: extend the columnar entry, keep the header JSON.** `arcadedb_n_insert_cols` keeps its header text (one small JSON per call: row count, commit interval, and per column `[name, kind, dim]`), so old callers keep working. New in the header per column: `offset` and `bytes` of the column inside the buffer (8-byte aligned), a `nulls` offset (bit per row, absent = no nulls) and two new kinds:
- `s` UTF-8 string: `int32 offsets[n+1]` then the blob (the Arrow layout, so a pyarrow/pandas Arrow string column goes over without copying; from a `list[str]`: `"".join` plus offsets from `np.cumsum(map(len))` on the ASCII fast path, `str.encode` per string otherwise);
- `i` int32 and `e` float32 scalar (cheap, keeps `INTEGER`/`FLOAT` properties from widening); `q`, `d`, `b`, `f` (vector matrix) as today.
Python hands each numpy/Arrow buffer by pointer (a `long[]` of address+length pairs next to the header), not through `b"".join(...tobytes())`, so the 150-200 MB of a 1M-row load is not copied on the Python side; the call holds the arrays alive, the image reads and never keeps a pointer. Rows still go in transaction slices (`commit` interval, as `BulkOps.insertColumns` does).

**Image side (`BulkOps.insertColumns`).** Per-column readers over `CTypeConversion.asByteBuffer` views read row `i` directly (today each column is first copied into a heap `long[]`/`double[]`, 16 B per row of garbage). A string column builds one `String` per row (`new String(bytes, off, len, UTF_8)`, latin1 compact for ASCII): the same allocation the JSON path makes, so no saving there, but no text scan, no number parsing, no boxing, no `ArrayList<Double>` per vector and no `HashMap` per row. Documents are still `newDocument`/`set`/`save`, so the engine work is unchanged. Bounds are checked in the image (offsets monotonic and inside the blob, column ends inside `bufBytes`): a bad buffer is an exception, never a fault.

**What it touches.**
- `native-spike/.../ArcadeNative.java`: `insertCols` takes the column pointer array; `BulkOps.java`: the new kinds, null bits, the readers; `Json.java` untouched (still used for parameters and results). Needs a native-image rebuild of `libarcadedb.so`.
- `_native/lib.py` (signature), `_native/bulk.py` (`insert_columns_fast`: accept `list[str]`, Arrow/pandas string and nullable columns, pass pointers; keep returning `None` for types the buffer cannot carry: datetime, Decimal, nested, big ints, NaN rules as `json_bulk_dumps` enforces today), `_native/database.py` (`insert_columns` keeps the rows fallback), `dataframe.py` (`_insert_documents_native` calls `db.insert_columns` with the Arrow columns instead of `tolist` + dicts).
- `insert_many(dict rows)` stays JSON (a generator of arbitrary dicts); a later step could transpose a chunk of same-keyed rows into columns, but that costs Python time of its own and is not part of this design. `parallel=True` stays on the existing async path.
- Tests: for every column kind the stored values equal the JSON path's (ints at the int64 edges, NaN/inf, empty and non-ASCII strings, nulls, vectors), the failure messages match (`Failed to bulk-insert`), and the row-order/commit-interval behaviour of the current `insert_columns` holds.

**Expected gain**: the generated "Binary crossing" lines in the Verdict above (saved serialize + UTF-8 + in-image text time minus packing time, and the allocation/copy reduction), bounded by the Step 1 numbers; the floor is the engine's per-document work (the `n-cols-numvec` arms), and the JVM branch wheel's numbers are the reference for what a binary path reaches with strings included. Python-side garbage (row dicts, JSON text) is not in the GC logs and would go too.

**Limits of this study.** One workload (32-d vectors, ASCII strings), one machine, 1-2 runs per arm, indicative only: no number here is a speed claim or goes into public docs. The in-image text cost is a range because the native entry points offer no way to run the parser without the insert; narrowing it needs a native-image build with a parse-only entry (not built, per the brief).

## Step 3: the columnar prototype, same arms (untimed, 2026-10-25)
`c-rows-*` = `insert_many` of the same dict rows on the prototype wheel (`26.10.2.dev1+colstr`, bindings commit in the PR, library built from `native-spike` at 8a7d4b9f6b, `-march=compatibility`; chunks are transposed to columns and sent by address); `c-cols-*` = one `insert_columns` call with the numpy and `list[str]` columns; `c-json-*` = the same prototype image with `ARCADEDB_NATIVE_BULK=0` (the JSON path, a control for the image itself); `n-*` = the dev1 arms above. `pack` = transpose of dict rows plus the column layout in Python. Same harness, GC options and cores as the arms above; untimed and indicative, no speed claim.

| arm | n | load s | rows/s | spread % | rows (tolist, dict) | serialize+utf8 | pack (transpose, layout) | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n-json-mixed-i0 | 2 | 34.6 | 28921 | 0 | 2.5 | 14.3 | 0.00 | 17.1 | 0.28 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 960 | ok |
| c-json-mixed-i0 | 2 | 34.2 | 29230 | 0 | 2.6 | 14.1 | 0.00 | 16.9 | 0.27 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 963 | ok |
| c-rows-mixed-i0 | 2 | 10.0 | 99904 | 1 | 2.6 | 0.0 | 1.04 | 5.5 | 0.49 | 0.4 | 49 | 1.1 | 2.5 | 1.8 | 904 | ok |
| c-cols-mixed-i0 | 2 | 6.1 | 163304 | 0 | 0.0 | 0.0 | 0.10 | 6.0 | 0.00 | 0.0 | 49 | 1.1 | 2.5 | 1.8 | 771 | ok |
| n-json-mixed-i1 | 2 | 43.5 | 22991 | 0 | 2.5 | 14.3 | 0.00 | 19.3 | 7.01 | 0.4 | 296 | 6.4 | 15.2 | 5.6 | 985 | ok |
| c-json-mixed-i1 | 2 | 42.9 | 23286 | 1 | 2.5 | 14.2 | 0.00 | 19.0 | 6.83 | 0.4 | 300 | 6.1 | 15.2 | 5.7 | 988 | ok |
| c-rows-mixed-i1 | 2 | 19.0 | 52670 | 1 | 2.5 | 0.0 | 1.04 | 7.5 | 7.56 | 0.4 | 166 | 4.6 | 9.4 | 4.1 | 956 | ok |
| c-cols-mixed-i1 | 2 | 15.1 | 66380 | 2 | 0.0 | 0.0 | 0.10 | 15.0 | 0.00 | 0.0 | 169 | 4.4 | 9.4 | 4.0 | 816 | ok |
| n-cols-numvec-i1 | 2 | 13.6 | 73584 | 0 | 0.0 | 0.0 | 0.14 | 13.5 | 0.00 | 0.0 | 165 | 3.5 | 9.0 | 3.6 | 903 | ok |
| c-cols-numvec-i1 | 2 | 13.6 | 73671 | 0 | 0.0 | 0.0 | 0.00 | 13.6 | 0.00 | 0.0 | 177 | 3.9 | 9.0 | 3.8 | 590 | ok |

- c-rows-mixed-i0: 10.0 s against 34.6 s for the dev1 JSON arm (0.29x of dev1; 0.29x of the JSON control inside the prototype image, 34.2 s); in-image allocation 2.5 GB against 8.4 GB, copied 1.8 GB against 3.3 GB.
- c-cols-mixed-i0: 6.1 s against 34.6 s for the dev1 JSON arm (0.18x of dev1; 0.18x of the JSON control inside the prototype image, 34.2 s); in-image allocation 2.5 GB against 8.4 GB, copied 1.8 GB against 3.3 GB.
- c-rows-mixed-i1: 19.0 s against 43.5 s for the dev1 JSON arm (0.44x of dev1; 0.44x of the JSON control inside the prototype image, 42.9 s); in-image allocation 9.4 GB against 15.2 GB, copied 4.1 GB against 5.6 GB.
- c-cols-mixed-i1: 15.1 s against 43.5 s for the dev1 JSON arm (0.35x of dev1; 0.35x of the JSON control inside the prototype image, 42.9 s); in-image allocation 9.4 GB against 15.2 GB, copied 4.0 GB against 5.6 GB.

**Build and wheel.** Library: `native-spike` at 8a7d4b9f6b on branch `native-columnar-strings` (PR humemai/arcadedb-embedded-python#514), `preview-build.sh` with `XMX=14g` through `quiet_build` (`NEED_GB=19 JOB_MEM_GB=19`), output `~/build-scratch/native-lib/colstr/` (`preview image done: engine 26.10.2; march compatibility; PriorityForceInline picked up from native-image.properties (2 log lines); Finished generating 'libarcadedb' in 2m 4s.`); sha256 `0d0de264f5ccbb8b...` (`libarcadedb.so`), `323494d562c7a7b2...` (`libjvector-x86_64.so`). The build took about 2 minutes here (the first attempt failed after 15 s on a native-image analysis error, a `Pointer[]` array, fixed before the build below). Wheel `26.10.2.dev1+colstr`, sha256 `2543aa9243f49c555e10d6c40fe0b2d044bfda8c04d9be2798673f913b36d4b4`, extracted in `~/build-scratch/native-columnar-ab/x/B`.

**Reading (untimed, indicative).** The prototype image runs the JSON path as fast as dev1 (`c-json-*` against `n-json-*`: same load time, same allocation), so the image change itself costs nothing. Indexed shape: `insert_many` of the same dict rows 43.5 s -> 19.0 s, one `insert_columns` call 15.1 s; the floor is the engine's per-document work plus the commit with the UNIQUE index (`c-cols-numvec-i1` 13.6 s equals `n-cols-numvec-i1`; the commit column is the 7 s the index check costs in the `insert_many` arms and is the same in both paths). No-index shape: 34.6 s -> 10.0 s (`insert_many`) and 6.1 s (`insert_columns`). The binary path reaches the numeric+vector floor plus about 1.5 s for the two string columns; the in-image allocation falls from 15.2 GB to 9.4 GB and the copied volume from 5.6 GB to 4.0-4.1 GB (indexed). Python-side packing is 1.04 s per 1M rows for dict rows (transpose plus layout) and 0.10 s for columns, against 14.3 s of `json_bulk_dumps` + UTF-8. The timed check is the ab.py study `../native-columnar-ab-laptop-20261025` (prepared, not started).
