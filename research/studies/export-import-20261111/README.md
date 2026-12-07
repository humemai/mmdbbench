<!-- REMOVE WHEN: the study is reported on ArcadeData/arcadedb-python#369 (verdicts posted, upstream issues filed for every FAIL) and folded into DECISIONS / OPEN-ITEMS, or the study is dropped. PREPARED 2026-11-11: harness, rules and a 10,000-vertex smoke only. NOTHING ABOVE 10,000 VERTICES HAS RUN and nothing is on the queue (the parent adds the lines of section 6). -->
# Export and import of an ArcadeDB database: time, memory and exactness, native wheel and JVM wheel (untimed laptop study, prepared 2026-11-11)

Issue: ArcadeData/arcadedb-python#369. Recorded earlier problem: ArcadeData/arcadedb#8871 (infinite FLOAT and DOUBLE values and DECIMAL precision lost in export and import; closed). The rules of section 3 are the ones `score.py` implements. They were fixed in `score.py` before the first smoke run, and a rule change after the first run above 10,000 vertices is a new study with a new OUT directory and a new README section (DECISIONS #240 point 8). Every measured figure in this file (sections 6 to 8) was generated from `out-smoke/` by script, never typed.

## 1. Questions

1. How long and how much memory do `EXPORT DATABASE` and `IMPORT DATABASE` need per million records, for documents, for vertices with edges, and for vertices with a 768-dimension float32 vector property?
2. What does the export file cost on disk, compressed (as written) and plain (decompressed JSONL)?
3. Is the round trip exact: record counts per type, the content of every property of every record, the edges, the schema, and the special values (infinite and NaN floats, DECIMAL scale, dates, lists, embedded maps)?
4. How does it compare with loading the same data (`insert_many` for documents, `graph_batch` for vertices and edges), and with `BACKUP DATABASE` plus a restore?
5. Native wheel (`arcadedb`) or JVM wheel (`arcadedb-jvm`)?

## 2. Design

- Wheels, pinned by exact version: `arcadedb==26.11.1.post2` (native) and `arcadedb-jvm==26.11.1.post2`, started as `uv run --no-project --python 3.12 --with <wheel>==26.11.1.post2 python -I run.py PHASE ...` (see `PINS` for the sha256 of the two Linux x86-64 files on PyPI). The JVM wheel runs on the JDK 25 tree `$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25` (`JAVA_HOME`). Every row of `rows.jsonl` records the wheel version, the engine version the process reports (`SELECT version()`), the JDK, the Python version and the backend actually loaded (`backend_ok`). The two wheels are two families and are never pooled.
- Data: synthetic and deterministic from `--seed` (default 20261111), a pure function of (seed, row number, variant). Vertex type `Item` (documents: type `Doc`) with `p_id` (unique index), `p_str` (10 percent null, unicode, quotes, a NUL), `p_long` (including the extremes of a 64-bit integer), `p_bool` (with null), `p_float`, `p_double` (variant `mix`: NaN, +infinity, -infinity, -0.0, the maximum and the smallest subnormal every 41st and 43rd row; variant `fin`: the same slots with finite values), `p_dec` (DECIMAL with scale 0 to 12, 38-digit values, a trailing-zero value), `p_date`, `p_dtms` (DATETIME, milliseconds), `p_dtus` (DATETIME_MICROS), `p_list` (mixed, nested), `p_map` (embedded map, nested), and in shape `vec` also `p_vec` (ARRAY_OF_FLOATS, 768 dimensions). Edge type `Link`, 5 edges per vertex, with `e_k` (unique key) and `e_w`. Shapes: `doc` (N documents), `graph` (N vertices, 5N edges), `vec` (graph plus the vector). Variants: `mix` and `fin`. A cell is (wheel, size, shape, variant). Sizes planned: 10,000, 100,000, 1,000,000 vertices.
- Phases, each in its own fresh process (`run.py`, driven by `run_all.sh`): `expect` (generator to expected digest, no engine, once per cell), `gen` (create the source database and load it, timed: `insert_many` for `doc`, `graph_batch` with `create_vertices` and `new_edges` for the graph shapes), `digest` (read a database back, count and per-property digest, untimed), `export` (`EXPORT DATABASE file://NAME` with `--api sql`, and `db.export_database` with `--api py`, timed), `import` (`IMPORT DATABASE` of the sql export into a new database, timed), `backup` (`BACKUP DATABASE`, timed), `restore` (unzip of the backup with the stdlib `zipfile`, timed; this is Python only, not an engine call), `mutate` (negative control), `probe` (one tiny database per awkward value). Per repetition and cell: gen, digest src, export sql, export py, import, digest imp, backup, restore, digest rst; in repetition 1 also the two negative controls.
- Repetitions: 3 per cell. Host: the laptop first, untimed and directional, cores 12 to 15 under `nice -n 19` (the cpuset is applied by `run_all.sh` to every phase process), in a lane that no other job shares; the figures are directional either way. The mini only if a finding matters.
- Exactness check: after each phase that produces a database, a fresh process reads every record and computes, per type and property, an order-independent digest (sum modulo 2^128 of blake2b over type, property, record key, canonical value). Floats compare by bits except that all NaNs are one value (so -0.0 differs from 0.0), DECIMAL compares by sign, digits and scale, a date-time compares as a UTC wall-clock value, vectors compare as float32 bytes. A property that is missing counts as null. Up to 50,000 vertices a per-record hash file is kept too, so that a difference can be listed per record (count and up to 5 example keys). Above that size a difference is reported as the digest differing with the count unknown (`?`), and the cell is rerun at 50,000 vertices with the same seed to list records.
- The round trip is always judged against the source database that `gen` produced and closed, never against the generator. The generator is compared with the source database separately (R5), so a loader problem is not blamed on export or import.
- BACKUP: the engine forces `BACKUP DATABASE` into `arcadedb.server.backupDirectory` (ArcadeData/arcadedb#7863). `run_all.sh` sets that setting as an environment variable of that exact name (`env "arcadedb.server.backupDirectory=<rep dir>/backups"`) for every phase process, the engine's configuration reads the process environment, and the `backup` row proves it is in force: `backup_dir_in_force` is true only when the archive was written to `<setting>/<database name>/bk.zip`, and the phase fails loudly when no archive appears under the scratch folder. The smoke result of that check is in section 8; when it is true on both wheels, BACKUP is measured, and when it is not, the backup and restore phases fail and BACKUP is left out of the verdicts. Exports and archives are written only under the study's scratch folder (the rows carry the paths).
- Peak memory (R10) is the process's peak resident set, `VmHWM` read from `/proc/self/status` right after the timed call of that phase, in a process that only started, opened or created the database and made that call. The row field `hwm_phase` names the phase, and `hwm_open_mib` is the same counter right after the open (the baseline of interpreter, JVM or native library). For `gen` the counter is read after the close. The `restore` figure is the Python process that unzips, no engine is loaded.
- Settings: engine defaults, no config profile, durability as the bindings' calls default it (the `gen` figure includes `graph_batch` with its defaults, so it is not matched on durability with `import`). The JVM wheel takes its own default heap unless `HEAP` is set; the smoke used `HEAP=1g` for the JVM wheel (the native wheel has no such argument and runs with its default).
- numpy: the native wheel cannot read an ARRAY_OF_FLOATS property into a query result without numpy (`ModuleNotFoundError: No module named 'numpy'` in the first smoke), and numpy is not one of its dependencies. The untimed `digest` phases of both wheels therefore run with `--with numpy==2.5.4`; the measured phases never import numpy (the row field `numpy` says which).

## 3. Pre-registered rules (written before any run above 10,000 vertices)

A finding is one line `KIND RULE CELL TEXT` printed by `uv run --no-project --python 3.12 python -I score.py OUT_NATIVE OUT_JVM`, and its last line is a VERDICT: FAIL if any FAIL, else INVALID if any INVALID, else INCOMPLETE if any INCOMPLETE, else PASS.

- R1 Counts: after export and import, the record count of every type equals the source database's. Any difference is a FAIL listed per type.
- R2 Content: for every type and property, the digest, the non-null count and the null count equal the source database's. Any difference is a FAIL listed per type and property, as `k of N` records with up to 5 example keys. No tolerance: a float that differs in the last bit, a DECIMAL whose scale changed, a date-time that lost its microseconds, a list element that changed type, all fail. Nothing is rounded away.
- R3 Schema: the types, the property names and declared types, and the index definitions equal the source database's after the import. Any difference is a FAIL listed per type.
- R4 The 0 of N rule: every verdict line carries `k of N` records (never a percentage), and a PASS says `0 of N`. An export or import that raises is a FAIL with the exception text and the number of records present afterwards per type (`present afterwards: Item 3000 of 10000`), never a skipped cell and never the full set silently missing.
- R5 Load fidelity: the source database is compared with the generator. A difference is a FAIL labelled as a loader finding (a different component than export and import), listed per type and property.
- R6 Backup and restore: the restored database is compared with the source database by the same checks as R1 and R2. Any difference is a FAIL.
- R7 Negative controls: in repetition 1 of every cell a copy of the source database gets one property of one record changed (`prop`: `p_long` of `p_id` 3 plus 1) and, in a second copy, one record deleted (`cnt`: the `Link` with `e_k` 7, or the `Doc` with `p_id` 5). Each must be caught as exactly one difference in the mutated property or the mutated type's count. A control that is not caught is a FAIL and also makes the study INVALID: every PASS is void.
- R8 Repetitions: 3 per cell. Fewer is INCOMPLETE. The source databases of the repetitions must have identical digests, else FAIL (the load is not deterministic).
- R9 Time: the wall seconds of the timed engine call only (`time.perf_counter`), median, minimum and maximum over the repetitions, and seconds per million records (records = documents, or vertices plus edges). Information only, no threshold: the laptop is shared and the study is directional. The pure row-generation time (`expect` phase) is reported beside `gen` so that the load can be compared net of it.
- R10 Memory: peak `VmHWM` and the baseline after open, per phase, as defined in section 2. Information only.
- R11 Sizes: the export file as written (compressed), the plain JSONL (decompressed in a stream after the memory counter was read), their ratio, bytes per record, the database directories of source, import and restore, the backup archive. Information only.
- R12 Comparisons: import over load, export plus import over load, and export plus import over backup plus restore, by medians. Information only.
- R13 Native wheel against JVM wheel: ratio of medians per phase and cell, information only.
- R14 Valid runs: an exception in the timed engine call is a result (rule R4). An exception anywhere else (`where` is `harness`) makes the cell INVALID, and a missing phase row makes it INCOMPLETE. Failed runs stay on disk with their log; nothing is dropped.
- R15 Identity: every row of a wheel must carry the pinned wheel version `26.11.1.post2`, the same engine version string, and `backend_ok` true. Anything else is INVALID.
- R16 Probe: each awkward value (infinite, NaN, -0.0, the extremes, DECIMAL scales, a NUL, unicode, nested list and map, a vector, the date types) is exported and imported alone in its own one-record database, so that one failure cannot hide the others (the 8871 repro shape). Each case is a PASS, or a FAIL that names the stage (load, export, import, compare) and the error.

## 4. Result files

- `rows.jsonl`: one JSON line per phase process (and per probe case): phase, wheel, shape, variant, size, rep, `ok`, `where` and `error` when it failed, `wall_s`, `hwm_mib`, `hwm_open_mib`, `hwm_phase`, `rss_mib`, `file_bytes`, `plain_bytes`, `db_bytes`, the identity fields. The only input of `score.py` besides `digests/`.
- `digests/*.json` and `*.recs.gz`: the digest of each database read back (`exp-*` is the generator's), per type and property, with the schema; the recs files hold one hash per record and property (up to 50,000 vertices).
- `logs/*.out` and `*.err` (per OUT: `OUT/logs/`): the stdout and stderr of every phase process, the stderr holds the engine's own log. `host.txt`: date, machine, cpuset, load, wheel pins, JDK, sha256 of the three scripts. `score.txt`: the output of `score.py`.
- `PINS`, `SHA256SUMS` (refresh before editing a pinned file), `run.py`, `run_all.sh`, `score.py`, this README. `logs/` at the study root is for the queue output.

## 5. What is NOT measured

Durability or fsync behaviour (a clean close is not a crash; no kill test here), the server mode and the HTTP export or backup endpoints, `RESTORE` as an engine statement (the restore here is the stdlib unzip), GraphML, GraphSON and CSV export (the bindings bundle JSONL only), import into a non-empty database, an Arrow load (`insert_arrow` needs pyarrow, outside the stdlib plus the wheel), recall or speed of a vector index after the import (only the stored vector content is compared; no vector index is created), cold page cache (nothing is dropped from the cache, so reads come from memory), JDK 21, other platforms, concurrency, and the cost of the `digest` phases (untimed). A pass is a statement about this data, these two wheels, one platform, and sizes up to the largest one actually run.

## 6. Smoke run at 10,000 vertices (out-smoke/, generated)

Both wheels, 1 repetition, cells `doc:mix`, `graph:mix`, `vec:mix`, `nice -n 19` on cores 12 to 15, the two wheels side by side, `HEAP=1g` for the JVM wheel. Wall time of the whole smoke: 153 seconds. It is plumbing evidence, not data: one repetition, two processes sharing the four cores.

Identity rows: jvm: wheel 26.11.1.post2, engine 26.11.1 (build a3a5d124572608412aa187f9c4b290e071699473/1793826579842/main), jdk 25.0.5, python 3.12.13, backend_ok True; native: wheel 26.11.1.post2, engine 26.11.1 (build a3a5d124572608412aa187f9c4b290e071699473/1793826579842/main), jdk native-image, python 3.12.13, backend_ok True

| wheel | cell | phase | wall s | peak VmHWM MiB | VmHWM after open MiB |
|---|---|---|---:|---:|---:|
| native | doc:mix | gen | 0.979 | 150.0 | 98.2 |
| native | doc:mix | export:sql | 0.292 | 141.4 | 90.6 |
| native | doc:mix | export:py | 0.296 | 140.8 | 90.6 |
| native | doc:mix | import | 0.343 | 148.8 | 89.7 |
| native | doc:mix | backup | 0.034 | 108.8 | 90.7 |
| native | doc:mix | restore | 0.011 | 19.9 | 19.5 |
| native | graph:mix | gen | 0.891 | 199.1 | 100.1 |
| native | graph:mix | export:sql | 0.476 | 147.5 | 90.9 |
| native | graph:mix | export:py | 0.494 | 146.9 | 90.9 |
| native | graph:mix | import | 1.263 | 172.3 | 89.7 |
| native | graph:mix | backup | 0.073 | 112.2 | 90.9 |
| native | graph:mix | restore | 0.023 | 19.9 | 19.5 |
| native | vec:mix | gen | 7.231 | 634.9 | 100.2 |
| native | vec:mix | export:sql | 8.928 | 185.4 | 90.7 |
| native | vec:mix | export:py | 8.883 | 184.3 | 90.9 |
| native | vec:mix | import | 4.520 | 411.9 | 89.7 |
| native | vec:mix | backup | 0.557 | 113.3 | 90.8 |
| native | vec:mix | restore | 0.188 | 19.9 | 19.4 |
| jvm | doc:mix | gen | 2.051 | 259.7 | 166.1 |
| jvm | doc:mix | export:sql | 0.690 | 254.9 | 156.5 |
| jvm | doc:mix | export:py | 0.756 | 319.5 | 154.5 |
| jvm | doc:mix | import | 1.535 | 309.1 | 155.5 |
| jvm | doc:mix | backup | 0.094 | 170.0 | 151.2 |
| jvm | doc:mix | restore | 0.010 | 19.8 | 19.4 |
| jvm | graph:mix | gen | 3.008 | 387.1 | 169.3 |
| jvm | graph:mix | export:sql | 1.169 | 347.1 | 159.8 |
| jvm | graph:mix | export:py | 1.172 | 347.8 | 151.2 |
| jvm | graph:mix | import | 2.917 | 380.7 | 139.9 |
| jvm | graph:mix | backup | 0.117 | 173.8 | 153.6 |
| jvm | graph:mix | restore | 0.023 | 20.1 | 19.5 |
| jvm | vec:mix | gen | 5.327 | 866.6 | 165.8 |
| jvm | vec:mix | export:sql | 10.246 | 369.4 | 152.4 |
| jvm | vec:mix | export:py | 10.207 | 326.0 | 153.2 |
| jvm | vec:mix | import | 4.994 | 707.8 | 158.3 |
| jvm | vec:mix | backup | 0.636 | 173.6 | 152.3 |
| jvm | vec:mix | restore | 0.180 | 19.9 | 19.4 |

| wheel | shape | export file bytes (compressed) | plain JSONL bytes | plain / compressed | compressed bytes per record |
|---|---|---:|---:|---:|---:|
| native | doc | 1161218 | 5157335 | 4.44 | 116.1 |
| native | graph | 1789949 | 10249670 | 5.73 | 29.8 |
| native | vec | 38357996 | 95940229 | 2.50 | 639.3 |
| jvm | doc | 1139567 | 4068321 | 3.57 | 114.0 |
| jvm | graph | 1788372 | 10249293 | 5.73 | 29.8 |
| jvm | vec | 38350359 | 95940229 | 2.50 | 639.2 |

Probe: jvm: 27 of 27 cases round-trip exact; native: 27 of 27 cases round-trip exact

Negative controls: 12 of 12 controls caught (jvm/10000/doc/mix prop: Doc.p_long: 1 of 10000 e.g. 3; jvm/10000/doc/mix cnt: Doc count: 1 of 10000 e.g. 9999 vs 10000 records; jvm/10000/graph/mix prop: Item.p_long: 1 of 10000 e.g. 3; jvm/10000/graph/mix cnt: Link count: 1 of 50000 e.g. 49999 vs 50000 records; jvm/10000/vec/mix prop: Item.p_long: 1 of 10000 e.g. 3; jvm/10000/vec/mix cnt: Link count: 1 of 50000 e.g. 49999 vs 50000 records; native/10000/doc/mix prop: Doc.p_long: 1 of 10000 e.g. 3; native/10000/doc/mix cnt: Doc count: 1 of 10000 e.g. 9999 vs 10000 records; native/10000/graph/mix prop: Item.p_long: 1 of 10000 e.g. 3; native/10000/graph/mix cnt: Link count: 1 of 50000 e.g. 49999 vs 50000 records; native/10000/vec/mix prop: Item.p_long: 1 of 10000 e.g. 3; native/10000/vec/mix cnt: Link count: 1 of 50000 e.g. 49999 vs 50000 records)

`score.py` last line: `VERDICT export-import-20261111 out-smoke/native,out-smoke/jvm: PASS (PASS=90, FAIL=0, INVALID=0, INCOMPLETE=0, INFO=116)`

First smoke findings that changed the harness: the native wheel needs numpy to read a vector property (section 2); a probe directory left from an earlier run made the probe phase fail (`run_all.sh` now clears its own probe directory first); both were harness errors reported as INVALID (R14), not results.

## 7. Estimate and proposed queue lines (NOT added to MEASURE-QUEUE.txt)

Design figures, not measurements: the sums of the timed phases and the three digests of one repetition in the smoke were: native doc 6 s per repetition at 10,000 vertices, so about 1.0 min at 100,000 and 0.2 h at 1,000,000; native graph 13 s per repetition at 10,000 vertices, so about 2.2 min at 100,000 and 0.4 h at 1,000,000; native vec 42 s per repetition at 10,000 vertices, so about 7.1 min at 100,000 and 1.2 h at 1,000,000; jvm doc 11 s per repetition at 10,000 vertices, so about 1.8 min at 100,000 and 0.3 h at 1,000,000; jvm graph 21 s per repetition at 10,000 vertices, so about 3.5 min at 100,000 and 0.6 h at 1,000,000; jvm vec 46 s per repetition at 10,000 vertices, so about 7.6 min at 100,000 and 1.3 h at 1,000,000. Process start-up (13 phase processes per repetition) and the negative controls are not in these sums, and every cell runs 3 repetitions, in two variants (`fin` and `mix`) when the default cell list is used. Scaling is probably not linear, and the vector cells at 1,000,000 vertices may not fit the memory limit of the heavy lane (the native wheel's `gen` peak was the largest in the smoke), so run 100,000 first and read its memory before queueing the 1,000,000 vector cells (the `gen` and `import` peaks of the vector cell were the largest in the smoke table). D is `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111` (written out in full in the queue file). No `|` inside any command.

```text
eix-native-100k | 0 | 6 | 6 | 12-15 | bash D/run_all.sh native 100000 3 D/out-native-100000 > D/logs/native-100000.out 2>&1 | pins=D
eix-jvm-100k | 0 | 6 | 6 | 12-15 | env HEAP=4g bash D/run_all.sh jvm 100000 3 D/out-jvm-100000 > D/logs/jvm-100000.out 2>&1 | pins=D
eix-native-1m | 0 | 6 | 6 | 12-15 | env CELLS="doc:fin graph:fin graph:mix" bash D/run_all.sh native 1000000 3 D/out-native-1000000 > D/logs/native-1000000.out 2>&1 | pins=D
eix-jvm-1m | 0 | 6 | 6 | 12-15 | env HEAP=4g CELLS="doc:fin graph:fin graph:mix" bash D/run_all.sh jvm 1000000 3 D/out-jvm-1000000 > D/logs/jvm-1000000.out 2>&1 | pins=D
```

The two 1,000,000 lines should wait for the 100,000 lines (the parent picks the `after=` form the queue file uses). The cores `12-15` follow the smoke; adjust to CORES.md.

The same two lines at size 10000 (the first, cheap pair) come before the 100,000 pair. MEASURE 0 because the study is untimed and directional (the cores are not exclusive). After each pair: `uv run --no-project --python 3.12 python -I D/score.py D/out-native-100000 D/out-jvm-100000`. Disk: databases and archives live under `~/build-scratch/export-import-20261111` and are deleted per repetition (`KEEP=1` keeps them). On disk at one time, the sum of the source, import and restore databases, both export files and the backup archive of one `vec:mix` repetition was 236 MB (native) and 236 MB (JVM) at 10,000 vertices, so about 2.4 GB at 100,000 if it scales linearly.

## 8. Findings so far (smoke only, to be confirmed at size)

- Probe (R16): jvm: 27 of 27 cases round-trip exact; native: 27 of 27 cases round-trip exact.
- BACKUP directory in force (`backup_dir_in_force`): jvm: 3 of 3 backup rows true; native: 3 of 3 backup rows true, so BACKUP is measured in this study.
- native, export of the vector shape: 8.93 s for 10000 vertices (0.89 ms per vertex) against 0.48 s for the same vertices and edges without the vector, and 96 MB plain JSONL against 10 MB; import 4.52 s against 1.26 s.
- jvm, export of the vector shape: 10.25 s for 10000 vertices (1.02 ms per vertex) against 1.17 s for the same vertices and edges without the vector, and 96 MB plain JSONL against 10 MB; import 4.99 s against 2.92 s.
- The two export calls (`EXPORT DATABASE` and `db.export_database`) wrote files whose sizes differ by at most 11 bytes across the six cells (gzip header and timestamp), and `score.py` imports only the sql one.
- Native wheel, vector read: `SELECT` of a record with an ARRAY_OF_FLOATS property raised `ModuleNotFoundError: No module named 'numpy'` in a clean environment with only the wheel; numpy is not a dependency of the wheel. The same exception left engine WARNING lines from `ParallelTypeScan` (`Transaction not started on current thread`) in the stderr of that phase, written by the scan's producer threads after the result set was abandoned (first smoke only; the logs of that run were replaced by the second smoke).
- Every comparison of the smoke passed (verdict line above), including infinities and NaN in `mix` data and in the probe, which agrees with ArcadeData/arcadedb#8871 being closed in the engine build both wheels report.
- Same Python documents, different export text: the plain JSONL of the `doc` shape is 5157335 bytes when loaded through the native wheel and 4068321 bytes through the JVM wheel (1.27 times), at 10000 documents. The native wheel's records carry a per-record type-hint entry `"y"` for the list and the map (`"p_list":["LONG",null,null,["LONG","LONG","LONG"],null]`), the JVM wheel's records carry none, so `insert_many` stores the integers inside a list or map as LONG on one wheel and as INTEGER on the other. The values compare equal after the round trip (R1 to R3 pass), so this is a stored-type difference between the wheels, not a loss. The first record of each export is kept in `out-smoke/doc-export-first-record-native.txt` and `out-smoke/doc-export-first-record-jvm.txt` (a 1,000-document run of the same cell), and the `graph` shape shows a much smaller difference in size.
