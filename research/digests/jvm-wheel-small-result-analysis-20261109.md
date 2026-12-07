# Why the JVM wheel is slower on small results and uses more peak RSS (read-only analysis, 2026-11-09)

Scope: static reading of code and of the existing study files. Nothing was run, built or timed. Every statement is marked READ (seen in code or in a study file, with file:line) or HYPOTHESIS (not yet tested). Figures quoted from the study are quoted as the study printed them, not re-derived.

Tree read: `ArcadeData/arcadedb-python` at tag `26.11.1` = `2f28a32` (clone `$REPOS/humemai/arcadedb-python`, read with `git show 2f28a328be:path`; line numbers below are of that revision). Correction to the brief: the study folder's own `ab2/wheel.txt`, `ab2/arms.txt` and `ab2/ab-score.md` header say the wheels measured were the RELEASE wheels `arcadedb_jvm-26.11.1` and `arcadedb-26.11.1` (bindings `2f28a328be`, engine `a3a5d12457`), not `e60a748617`. `e60a748617` is an ancestor, 136 commits before the tag (READ: `git log`). Read path since the tag: `git diff 26.11.1 origin/main` touches `results.py` and `core.py` only for facets (+154 lines); `first()`, `iter_json_batches()`, `jvm.py`, and every file under `src/java` are unchanged (READ).

Short names: R = `src/arcadedb/results.py`, C = `src/arcadedb/core.py`, J = `src/arcadedb/jvm.py`, B = `src/java/com/arcadedb/python/`, S = study folder `.notes/bench/repros/result-transport-ab-laptop-20261026/`.

## 0. What the figure measures, and what it leaves out

READ, `S/rt_ab.py`:

- One fresh process per (width, arm). The timed work per cell is `db.query("sql", "SELECT <cols> FROM D LIMIT n")` plus the read path until the caller has the result; `gc.collect()` runs before the clock starts (rt_ab.py, the `while True:` loop) and the result is freed after it stops.
- A figure is the median of calls 1.. (call 0 is dropped). Calls per cell: 12 if call 0 took under 20 ms, so 11 timed calls at 1k.
- Excluded: JVM start, JPype import, `open_database`, the library imports, the five 20-row digest reads (`to_list`, `to_json_list`, `iter_dicts`, `to_columns`, `to_arrow`: one call each, before the loop), and call 0 of each cell.
- Order inside a process: label loop outside, path loop inside, paths in `PATHS` order filtered by the run. Narrow ran 7 paths (`paths=7` in `S/ab2/ab/narrow.B.5.txt`): `first`, `to_json_list`, `iter_json_batches`, `to_columns`, `to_arrow`, `to_dataframe`, `to_polars`. So `first` at 1k is the FIRST timed cell in the process, and the 1k cells run before any 100k or 1M cell.
- `peak_rss_mib` is NOT the peak of the whole timed phase, contrary to the docstring: `reset_hwm()` (clear_refs 5) runs before every cell (rt_ab.py, the `calls, reps, i = [], 1, 0; reset_hwm()` line), and `peak = vm("VmHWM")` is read after the last cell, so it is the high-water mark since the start of the last cell, `to_polars` at 1M. READ evidence: in `S/ab2/ab/narrow.B.5.txt` the per-cell `rss_to_json_list_1M` is 1106 MiB while `peak_rss_mib` is 824 MiB; native run 5 has per-cell maxima of 670 MiB and `peak_rss_mib` 670. So the 1.24 reported for narrow is the ratio of last-cell high-water marks, not of run peaks. From run 5 alone the per-cell maxima give 1106 / 670 (one run, not a figure to quote). This matters for the RSS question below.

READ, `S/ab2/ab-score.md` ("narrow: median wall in ms", native then JVM, 1k column, in run order): `first` 0.75 | 3.60, `to_json_list` 2.33 | 13.40, `iter_json_batches` 1.84 | 6.98, `to_columns` 2.49 | 4.15, `to_arrow` 2.39 | 3.27, `to_dataframe` 2.54 | 3.05, `to_polars` 2.59 | 1.99. Two things stand out and both point away from the per-call boundary cost:

1. `to_json_list` and `iter_json_batches` call the same `RowBatcher.nextJsonBatch` with the same query shape at 1k (R:581-636 calls R:638-686), and the JVM figure drops from 13.40 to 6.98 between them; the native figure moves 2.33 to 1.84.
2. The JVM column falls monotonically through the run (3.60, 13.40, 6.98, 4.15, 3.27, 3.05, 1.99) and ends below native at `to_polars`. At 100k and 1M the same `first` is 0.48 and 0.44 ms on the JVM (row `first`, columns 100k and 1M), against 3.60 at 1k, with an identical crossing count (section 1).

Also READ: the JVM 1k penalty is not width-independent. `first` 1k native | JVM in ms: narrow 0.75 | 3.60, wide 7.40 | 4.41 (JVM faster), vec128 1.88 | 3.91, vec768 7.29 | 2.70 (JVM faster; run 5 raw files `S/ab2/ab/vec768.A.5.txt` and `.B.5.txt`). `iter_json_batches` 1k: narrow 1.84 | 6.98, wide 26.25 | 31.51, vec128 5.66 | 48.15. The vec128 JSON gap persists at 100k and 1M (796 | 3255, 8827 | 29650): that is a separate finding (the JVM bridge writes `float[]` as JSON text, section 3 item F7), not a small-result effect.

## 1. Call by call, 1k rows, JVM wheel

Cost classes: A = Python-to-Java call (JPype overload resolution plus argument conversion plus wrapper creation for the return value); E = Java-side engine or bridge work; S = bulk string conversion (`JString` to `str`, a copy proportional to size); P = pure Python or C-json work. "Crossing" means class A.

### 1a. `db.query(...)` (common to every path)

| step | where | class | READ |
|---|---|---|---|
| `_check_not_closed()` | C:418, C:2437-2440 | P | one attribute test |
| `clear_pending_interrupt()` | C:421, callbacks.py:92-94 | P | one thread-local store |
| `self._java_db.query(language, command)` | C:432 | A + E | 1 crossing, two str arguments converted to `java.lang.String`, overloaded `Database.query` (a parameterless call, so no bridge glue: `_through_bridge` is used only when `args` is non-empty, C:423-430). E here is parse and plan of the SQL text (a new text per distinct LIMIT), cursor creation; with `queryParallelScan` default true (engine `GlobalConfiguration.java:1104`, `ParallelTypeScan.isAllowed` at `ParallelTypeScan.java:237`) a type scan may start producer threads |
| `ResultSet(java_result, self)` | C:433, R:343-347 | P | four attribute stores |

### 1b. `rs.first()` then `r.get("id")` (the study's `fn_first`)

| step | where | class | READ |
|---|---|---|---|
| `_bridge_class("RowAccess")` | R:1211, R:114-137 | P | dict hit after the first call |
| `row_access.firstAndClose(rs)` | R:1215, B:RowAccess.java:70-80 | A + E | 1 crossing: `hasNext()`, `next()` and `close()` in one call; the wrapper for the returned `Result` is created by JPype |
| `Result(java_row, db)` | R:1223, R:1287-1290 | P | |
| `r.get("id")` -> `get_raw` -> `_check_open` | R:1344-1364, R:1366-1383, R:1292-1298 | P | `_needs_database()` (a crossing, `isElement()`) runs only when the database is closed (short circuit at R:1294), so 0 crossings |
| `row_access.propertyOrNull(row, "id")` | R:1380 | A + E | 1 crossing (`hasProperty` and `getProperty` in one) |
| `convert_java_to_python(value)` | R:1363, type_conversion.py:250-287 | P | dict lookup on `type(value)`, then `int(JLong)`: a JPype numeric cast, no Java method call |

Total for the study's `first` cell: 3 crossings (`query`, `firstAndClose`, `propertyOrNull`), all class A + E, plus 1 Python-only wrapper. `first()` itself is 2 crossings.

### 1c. `rs.iter_json_batches()` at 1k rows (batch 10,000 rows, so one batch)

| step | where | class | READ |
|---|---|---|---|
| `_bridge_class("RowBatcher")` | R:656 | P | |
| `_readable()` | R:668, R:352-375 | P | |
| `row_batcher.nextJsonBatch(rs, 10000)` | R:673, B:RowBatcher.java:143-157 | A + E | 1 crossing. Java side per row: `rs.hasNext()`, `rs.next()`, `row.getPropertyNames()` (a Set), a new `JSONObject`, per property `row.getProperty` plus `keepNonFinite` (a chain of `instanceof` tests, RowBatcher.java:59-126) plus `JSONObject.put`, then `obj.toString()` appended to a `StringBuilder` (RowBatcher.java:172-184). The batch is short (1000 < 10000), so `closeDrained(rs)` runs inside the same call (RowBatcher.java:154-155, 164-170) |
| `str(java_batch)` | R:676 | S | JPype `JString` to `str`, one copy of the whole batch text |
| `_loads_nonfinite(text)` | R:61-72 | P | two substring scans for the tag (`"\\u0001" in text or _TYPED_TAG in text`) then C `json.loads` |
| `len(batch) < size` then `_drained()` | R:677-685, R:381-391 | P | no close crossing, no second batch call |

Total: 2 crossings (`query`, `nextJsonBatch`) and one bulk string conversion. The crossing count is independent of the row count here. The cost at 1k is Java-side work (class E) plus a fixed 2-crossing overhead.

### 1d. Other read paths, for the count of crossings per row (READ)

| path | crossings | where |
|---|---|---|
| `for r in rs` (`__next__`) | 1 per row (`ReaderCalls.nextOrNull`) plus 1 per `r.get(col)` (`propertyOrNull`) | R:393-410, R:1380 |
| `r.to_dict()` | 1 (`ReaderCalls.rowJson`) plus 1 array element read for the JSON text, plus one more for the side array only when the text holds the tag (`"\\u0001" not in text` skips it) | R:1494-1499, R:95-106 |
| `rs.iter_dicts()` | 1 per row (`TypedRows.nextRows(rs, 1)`) plus 2 array reads (`java_batch[0]`, `java_batch[1]`) | R:531-543 |
| `rs.to_list()` | 1 per `_TYPED_BATCH_ROWS` = 1000 rows (R:29) plus 2 array reads per batch; one hook call per tagged value (kind "x" crosses back through `side[payload]`) | R:442-450, R:476-505, R:75-92 |
| `rs.to_json_list()` | as `iter_json_batches`, plus `rows.extend` | R:633-636 |
| `rs.to_arrow()` / `to_columns()` | 1 per 25,000-row batch (`ColumnBatcher`, packed little-endian buffers plus a null bitmap) | R:956-1002 (docstring) |
| `rs.count()` | 1 (`RowAccess.countAndClose`) | R:1185-1193 |

Bulk conversion is already used for: the JSON string per batch (`RowBatcher`), the typed JSON plus `Object[]` side array (`TypedRows`), the columnar byte buffers (`ColumnBatcher`), and the `first`/`count` single-crossing forms. Per-value access remains in: `Result.get()` (one crossing per value), the hook for kind "x" and "r" tagged values (R:86-90), and the `__next__` row loop.

Conclusion (READ plus arithmetic on the tables above): the earlier JPype study's finding (engine at parity, Python materialization the cost) was acted on for the large-result paths; for a 1k read through `iter_json_batches` or `first` the bindings now cross the boundary 2 to 3 times in total. Whatever makes the JVM wheel 3.8x to 4.9x slower on the narrow 1k cells is therefore not the number of crossings.

## 2. Most likely causes, ranked, with the cheapest experiment each

### Cause 1 (HYPOTHESIS, strongest): JIT and class warm-up of the Java read path in a short measured window

Why it ranks first: (a) the 1k cell is the first timed work in the process and 11 timed calls are too few for the engine's SQL executor and the bridge to leave the interpreter and C1 tiers (HotSpot compiles after hundreds to thousands of invocations; a native image has no such phase); (b) the READ pair in section 0 (`to_json_list` 13.40 then `iter_json_batches` 6.98 ms, same Java call) and the JVM column's monotone fall to below native; (c) `first` is 3.60 ms at 1k and 0.48 ms at 100k with identical crossings; (d) the wheel adds no flag that shortens warm-up (READ, J:800-932: no `-XX:TieredStopAtLevel`, no `-XX:CICompilerCount`, no `-Xshare`, no AOT unless `ARCADEDB_AOT=1`, J:636-652 and aot.py:1-30); (e) precedent in this campaign: DECISIONS #157 (`repros/perf-commit-20261004/`) found most of a 2.8x ArcadeDB commit gap was the JVM warm-up inside the first 1,000 operations. The study ran on cores 6 and 7 only (`S/ab2/arms.txt`: "cpus 6,7"), so the JIT compiler threads, G1 workers and the producer threads of a parallel scan share two cores with the main thread (HYPOTHESIS: that makes warm-up more costly than on the mini).

Cheapest confirmation (one script, one process per variant, section 4): record the time of every call 0..299 of `first_1k` and `iter_json_batches_1k` from process start and print the decay; expect a visible fall over the first dozens to hundreds of calls if this is right. Control: run the same cells in reverse label order (1M, 100k, 1k) and 1k twice. Then `-XX:TieredStopAtLevel=1` (C1 only, shortest warm-up) and `ARCADEDB_AOT=1` after one training run (JEP 515 profiles). If the 1k figure still sits at its current multiple after call 300 and with C1 only, the cause is elsewhere.

What this would mean for the claim: the JVM wheel costs more on the first few hundred small operations of a process, a real cost for short scripts, but it is a start-up cost and not a steady-state boundary cost. Also READ: at 1k and wide widths the JVM is not slower (`first` wide 7.40 | 4.41 ms).

### Cause 2 (HYPOTHESIS): no CDS archive in the bundled JRE, and compressed jimage and jars, so class loading and metaspace cost more

READ: the wheel's JRE has `lib/modules` (19,228,795 bytes), `lib/server/libjvm.so`, `jvm.cfg` and `release` and NO `.jsa` file (`unzip -l arcadedb_jvm-26.11.1-...whl | grep -i jsa` matched nothing); it is built by `jlink --compress zip-9 --strip-debug` with no CDS option (Dockerfile.build:148-156); `-Xshare` is never set (J:800-932). So JDK classes load from a compressed jimage on every start and their metadata is private to the process instead of mapped from a shared archive. READ, rt_ab.py output: the idle footprint after open (`rss_pre_mib`, before any timed work) is 255 vs 192 MiB narrow, 248 vs 194 wide, 272 vs 218 vec128, 412 vs 346 vec768 (JVM arm vs native arm, run 5 of `S/ab2/ab/*.A.5.txt` and `*.B.5.txt`): a constant +54 to +66 MiB whatever the data. HYPOTHESIS: most of that constant is runtime fixed cost (libjvm, metaspace, code cache, GC structures, no shared class data); class loading also lands in call 0 and in the 5 digest reads, but loading continues into the timed window for classes first touched by each new path.

Cheapest confirmation: with NMT (`-XX:NativeMemoryTracking=summary`, read through the in-process DiagnosticCommand MBean, section 4) read the Class, Metaspace, Code, GC and Thread rows right after `open_database` and compare with the 63 MiB gap; run once with `-Xlog:class+load` counting classes loaded from "jrt:/" versus "shared objects file"; run once with `ARCADEDB_AOT=1` (trained) and read `rss_pre` and the 1k decay again.

### Cause 3 (HYPOTHESIS): order and plan confounds inside the study itself

(a) `first_1k` is the first timed cell, so it carries the largest warm-up share by construction; the 1k column of the JVM arm is not independent of its position (section 0). (b) Each LIMIT value is a distinct SQL text, so call 0 of every cell parses and plans a new statement, but only call 0 is dropped; any per-text caching or learning effect that needs more than one call stays in the median. (c) The engine's parallel scan (default on) prefetches up to 1,024 records per bucket (`GlobalConfiguration.java` `QUERY_BATCH_MAX_BYTES` text) and uses producer threads; with two pinned cores that may cost more on the JVM than on the native image, and `ParallelTypeScan.isAllowed` has no LIMIT test (READ), so the planner treats 1k and 100k alike.

Cheapest confirmation: the reverse-order run from cause 1, plus one run with `-Darcadedb.queryParallelScan=false` added through `ARCADEDB_JVM_ARGS` (J:812-816; the setting is `arcadedb.queryParallelScan`, scope DATABASE, so check that a JVM property reaches it, otherwise set it on the database) comparing `first_1k`.

### Cause 4 (HYPOTHESIS): Java-side serialization work per row, which is cold code in the 1k window

READ: `RowBatcher.appendRow` builds a `JSONObject` per row, calls `getPropertyNames()`, then `keepNonFinite` per value and `JSONObject.put` per value (RowBatcher.java:172-184, 59-126); the native build returns a different, binary reply. At 1k rows with 4 columns that is 1000 rows and 4000 values through code the JIT has seen only a few times. This is the same effect as cause 1 applied to the heaviest bridge method, and it does not explain `first` (which has no serialization).

Cheapest confirmation: a Java-side split inside the one crossing is not available without engine or bridge changes, so use `-XX:+PrintCompilation` (or `-Xlog:jit+compilation=debug`) and count compiles of `RowBatcher.*` and `JSONObject.*` in the first 1k-cell window; if they are interpreted for most of it, the figure is warm-up, not algorithm.

### Cause 5 (HYPOTHESIS, for the RSS part): G1 heap behaviour, not the maximum heap fraction

READ: both arms report the same maximum heap (`heap_max_mib` 15544 JVM vs 15539 native, same files), so the cap is identical and cannot by itself explain a gap. READ: the JVM arm runs G1 with `-XX:MaxRAMPercentage=50` and no `-Xms` (J:45, J:903-904, `S/ab2/wheel.txt`: "JVM bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1; native explicit -Xmx15539m ... Serial GC, no -Xms"). READ: the per-cell high-water marks after the first 100k cells show the JVM keeping far more resident memory in cells that hold no result: `rss_first_1M` 619 vs 237 MiB, `rss_iter_json_batches_1M` 800 vs 287 MiB (the streaming path keeps one batch). A cell starts its high-water mark at the current RSS, so those numbers are what the process still holds from earlier cells. HYPOTHESIS: G1 grew young and old regions during the earlier cells and does not return them (G1 uncommits only after a full or periodic collection), while the Serial GC of the native image stays small.

Cheapest confirmation: `-Xlog:gc*:file=<scratch>/gc.log` plus `Runtime.totalMemory()/freeMemory()` and `/proc/self/smaps_rollup` after each cell, and one run with `-XX:+UseSerialGC`, one with `-Xmx1g`, one with `-XX:G1PeriodicGCInterval=1000 -XX:+G1PeriodicGCInvokesConcurrent`: the ones that move `rss_iter_json_batches_1M` show which lever matters.

## 3. Candidate fixes, ranked by expected gain and risk

"post1" = can ship in 26.11.1.post1 (same engine commit `a3a5d1245`, wheels only). All are untested; gains are expectations from the hypotheses above.

| rank | fix | where | scope | post1 | expected gain | risk |
|---|---|---|---|---|---|---|
| F1 | Turn the JDK AOT cache (class loading and linking plus JEP 515 method profiles) on by default, or document it as the recipe for short scripts and make `start_jvm` train it on first use | aot.py:1-60 (opt-in, JDK 25 only, per-user cache, lock file), J:527 and J:636-652 (flags added only when enabled), J:419-430 docstring | bindings only | Yes as a default flip or as docs; a default flip changes start behaviour of every JVM-wheel process | addresses causes 1, 2, 3 at once if the decay experiment confirms; also lowers `rss_pre` if class metadata sharing works | first process per machine trains and writes at exit; cache invalidation by jar mtime; a flip changes every timed JVM row of the campaign, so for 26.11.1.post1 ship as documented opt-in first and default later |
| F2 | Ship a default CDS archive in the bundled JRE | Dockerfile.build:148-156 (add a dump step after jlink, or jlink's generate-cds-archive plugin if `jlink --list-plugins` in the build image shows it); the dump must use the same `-XX:+UseCompactObjectHeaders` as J:893-894 or the JVM ignores the archive | bindings only (build) | Yes (wheels rebuilt from the same jars; wheel is 68.3 MB, limit 100 MB, `verify_wheel_size.py`) | startup and class-load cost down; part of the constant +54 to +66 MiB idle RSS if the metadata becomes shared file pages | archive tied to exact JRE and flag set, silently unused on any mismatch (check with `-Xshare:on` and `-Xlog:cds` in smoke); +about 10 to 15 MB on disk (HYPOTHESIS on size) |
| F3 | Lower the default heap fraction (50) or change the GC for the embedded case | J:45 (`_DEFAULT_MAX_RAM_PERCENTAGE = 50`), J:903-904 | bindings only | Not recommended for post1: it changes the default of every JVM-wheel measurement | RSS effect of the fraction alone: little for the small-result gap (cap is equal in both arms, G1 grows by demand); the useful levers are G1 shrink and young sizing (`-XX:G1PeriodicGCInterval`, `-XX:MaxHeapFreeRatio`, `-XX:G1MaxNewSizePercent`) or `-XX:+UseSerialGC` | a lower cap makes large scans fail earlier (the JVM wheel wins on big columnar reads); a GC change alters throughput on the heavy lanes; test with `ab.py`, 3+ runs per arm, then decide |
| F4 | `-XX:TieredStopAtLevel=1` as a documented option for short scripts, not a default | J:800-932 (`ARCADEDB_JVM_ARGS`, J:812) | docs or bindings | Docs yes | shorter warm-up, lower peak throughput (C2 off) | a default would slow the long heavy workloads where the JVM wheel is ahead; keep opt-in |
| F5 | Make the study's RSS figure honest before acting on it: take the maximum of per-cell `rss_*` (or stop resetting the mark) | `S/rt_ab.py` reset_hwm in the cell loop, the docstring line "peak_rss_mib covers the whole timed phase" | harness | n/a | the 1.24 might become about 1.6 (run 5 per-cell maxima 1106 vs 670, one run) | none; a pinned file: refresh `SHA256SUMS` (memory: "Pinned file edit -> refresh SHA256SUMS") |
| F6 | Cut Java-side work per row: write the typed values straight into the `StringBuilder` instead of one `JSONObject` per row, skip `keepNonFinite` for Long and String | B:RowBatcher.java:172-184, 59-126 | bridge jar (bindings, no engine change) | Technically yes, but it changes the encoder the temporal tests pin (`test_temporal_writers_agree.py`, RowBatcher.java:15-29 comment) | smaller if cause 1 holds (the work is the same cold code); larger on steady-state wide JSON | encoding drift (dates, big dates, NaN tags); needs the full test suite; not for post1 |
| F7 | Vector columns in `iter_json_batches`: send `float[]` through the binary tail instead of JSON text | B:RowBatcher.java (`float[]` goes through `JSONObject.put`), R:638-686 | bindings only | No (new transport) | explains the vec128 3.7x to 8.5x JSON gaps at 100k, 1M and 1k (not the narrow small-result gap) | format change; separate issue |
| F8 | Engine: nothing identified | | | | | |

Engine change needed for any of F1 to F7: none identified. The two engine-side facts that matter are knobs, not defects: `queryParallelScan` default true and the 1,024-record prefetch per bucket (cause 3), neither a reason to change the engine before the decay experiment.

Whether the RSS gap is heap sizing or something else (HYPOTHESIS, from the numbers read): two parts. (1) A constant idle gap of +54 to +66 MiB at `rss_pre` in all four widths, independent of data and of the heap cap: runtime fixed cost (JRE without a shared class archive, metaspace, code cache, GC structures), the F1/F2 territory. (2) Growth over the run: retained resident memory after the 100k cells (`rss_first_1M` 619 vs 237 MiB), which is G1 sizing and non-return, not the maximum fraction (caps equal). A smaller `MaxRAMPercentage` would bound only a run whose working set approaches the cap; it would not shrink what G1 keeps below it. Also READ: the sign flips on vec128 (`peak_rss_mib` native 7770 vs JVM 4044 in run 5), so "JVM uses more peak memory" is true only on the narrow and vec768-at-1k shapes and is partly an artefact of the per-cell mark (F5).

## 4. Minimal profile plan for the untimed lane (script outline, not written into the repo)

Constraints: untimed lane only, cores 8-11, nothing on cores 6 and 7, one process at a time, no `taskset`: pin from inside Python with `os.sched_setaffinity(0, {8, 9})` as the first statement before any import of `arcadedb`, so the JVM threads inherit it (use `{8, 9}` to mimic the study's two-CPU shape, then `{8, 9, 10, 11}` as a second variant). Nothing produced here is a speed claim; the output is shapes (decay curves, counts, memory rows).

Interpreter and wheel, per the standing rule: `uv run --no-project --with <wheel> --with numpy --with pyarrow --with pandas --with polars python -I probe.py ...`. `-I` ignores `PYTHONPATH`, so the wheel must come in through `--with` (JVM wheel path: `S/ab2/wheel.txt`, files under `~/build-scratch/result-transport-ab-pair-release-26.11.1/wheels/`). Database: a copy of the narrow template (`S/ab2/arms.txt` lists the template hashes; `S/run_one.sh` shows how `RT_DB` is copied). Before it goes anywhere: `compile(src, name, "exec")`, then `uv run --with pyflakes python -m pyflakes probe.py`, then a smoke at `RT_COUNTS=1000,1000,1000` and 20 calls.

Outline of `probe.py` (arguments: variant name, N calls, output directory in the scratchpad):

1. `os.sched_setaffinity(0, cores)`; read `ARCADEDB_JVM_ARGS` from the environment (J:812) so each variant is one env value; import `arcadedb`; `open_database(RT_DB)`.
2. Per-call decay: for cell in (`first` at 1000, `iter_json_batches` at 1000): for i in range(N=300): `gc.collect()`; `t=perf_counter()`; run the same body as `rt_ab.fn_first` / `fn_iter_json_batches`; append `(i, dt)`; no call dropped. Print one CSV. Run each cell as the FIRST work in its own process (fresh JVM), and once after the 100k and 1M cells (order control).
3. Crossing counter (no timing): `sys.monitoring` tool id, event `CALL`, callback records the callable's `type(...).__module__ == "_jpype"` and also `str` calls whose first argument is a `JString`; counts per operation, reset around each operation; expected from section 1: `first` 3 crossings (2 for `first()` alone), `iter_json_batches` 2 crossings and 1 `JString` conversion. A mismatch means section 1 is wrong. (`cProfile` does not see JPype method objects as calls, so it is not the counter; run it only to split Python-side time: `json.loads`, `str`, `_loads_nonfinite` against the rest, over 200 warm calls.)
4. JIT: variant with `-Xlog:jit+compilation=debug:file=<scratch>/jit.log` (or `-XX:+PrintCompilation`), count compile events whose name starts with `com.arcadedb.python.RowBatcher`, `com.arcadedb.serializer.json.JSONObject` and `com.arcadedb.query.sql.executor` inside call windows 0-10, 10-50, 50-300.
5. Variants (one fresh process each, same N, same cores): V0 default; V1 `-XX:TieredStopAtLevel=1`; V2 `-XX:+UseSerialGC`; V3 `ARCADEDB_AOT=1` run twice (first run trains and exits normally, second uses; read `jvm` debug log for the cache path, aot.py:1-30); V4 `-Darcadedb.queryParallelScan=false` (check it takes effect); V5 `-Xshare:off` to see whether any shared data existed (expect no change if no archive).
6. Memory rows after open, after the 1k cells, after the 100k cells, after `iter_json_batches` at 1M, and again after a forced collection: `/proc/self/smaps_rollup` (Rss, Pss_Anon, Pss_File), `Runtime.totalMemory/freeMemory` through `jpype.JClass("java.lang.Runtime").getRuntime()`, `jpype.JClass("java.lang.System").gc()` as a harness-only step (record before and after), and NMT with `-XX:NativeMemoryTracking=summary` read in-process through the DiagnosticCommand MBean (`ManagementFactory.getPlatformMBeanServer().invoke(ObjectName("com.sun.management:type=DiagnosticCommand"), "vmNativeMemory", [["summary"]], ["[Ljava.lang.String;"])`; `jdk.management` is in the bundled JRE, `release` file module list, so the MBean should exist; the JRE has no `jcmd` binary of its own). Also `-Xlog:gc*:file=<scratch>/gc-<variant>.log`. The anon-share and client/server split come from the smaps rows (memory rule: check them first).
7. Report: per variant, the decay (median of calls 0-9, 10-49, 50-299), the three counters, and the memory table. Decision rule written before the run (as DECISIONS #240 asks): if V0's late-window median at 1k is within the A/A noise of the native arm's, the small-result penalty is warm-up and F1/F2 are the fixes; if not, cause 3 or 4 stays open. Anything that looks like a gain then goes to `ab.py --noise` on the timed lane before any claim.

Memory guard for the lane: narrow only; skip wide, vec128 and vec768 1M cells (their JVM RSS reached 4 to 8 GiB in the study).

## 5. Report line (for the caller)

Top causes: (1) JIT and class warm-up of the Java read path inside an 11-call window, with the 1k cell first in the process (HYPOTHESIS, supported by the study's own run-order data); (2) no CDS archive and compressed jimage in the bundled JRE, a constant +54 to +66 MiB idle RSS and class-load cost; (3) G1 retaining heap after earlier cells while equal caps rule out the MaxRAMPercentage fraction, and a study artefact: `peak_rss_mib` is the last cell's high-water mark. Top fixes: F1 AOT cache default or recipe (aot.py:1-60, J:527), F2 default CDS archive (Dockerfile.build:148-156), F3 G1 shrink or Serial GC experiment (J:45, J:903-904), all bindings-only; none needs an engine change.
