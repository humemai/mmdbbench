# AUDIT: the documents lane's ingest (docs_oltp), ArcadeDB embedded, 2026-10-04

Hunt directory: `.notes/bench/repros/perf-docs-ingest-20261004/`. Laptop only, cores 4-5, one container or one Python process at a time, databases under `~/build-scratch/perf-docs/`. Every number below is from a file in `out/` (balanced power profile, 06:23Z to 07:15Z, each file stamped with `powerprofilesctl get`; `out/summary-balanced.txt` has every median and spread). The first pass, taken in the power-saver profile before the 06:19Z switch, is kept in `out/power-saver/` as a record and is not cited; it agreed in direction (pin 23k rows/s against main 210k on the typed Java path) but its absolute numbers were about 2x slower and one file straddles the switch. Laptop numbers are ratios, never record numbers.

## 1. What is published, and from which payload

`memo_bottlenecks.py --triage` reads `results/web_benchmarks.json`, the LIVE page, whose ArcadeDB rows are the September engine `8d6af9475` (instrument 2026-09, `runs_paper.csv`): there ArcadeDB embedded ingests 41,107 documents/s at tpch1, ingest total 150.9 s. Those are the brief's numbers, and they are not the October pin's.

The October pin `417314c18` is in `results/web_benchmarks_next.json` (source `runs_paper_oct.csv`, instrument 2026-10), docs_oltp:

| scale | ArcadeDB embedded docs/s | ingest total s (ingest + index) | triage median comparator | gap | rank |
|---|---|---|---|---|---|
| tpch1 (6.0M line items) | 46,789 | 132.5 (126.3 + 6.1) | MongoDB 98,356 (upper median of 7) | 2.1x | 6 of 8 |
| tpch10 (60.0M) | 48,109 | 1,288.5 (1,227.2 + 59.8) | PostgreSQL 223,744 (upper median of 6) | 4.7x | 6 of 7 |

The triage's "median" is `vals[len(vals) // 2]` (`memo_bottlenecks.py:485-486`), the upper median: at tpch10 the midpoint of the two middle comparators (MongoDB 100,935, PostgreSQL 223,744) would be 162,340, a 3.4x gap. Index s at tpch10: 59.84 against PostgreSQL's 11.94 (5.0x). Peak memory at tpch10 is 17.99 GiB; it is not part of this hunt (see benchmark-memory-confounds).

The row (`runs_paper_oct.csv`, `l1tpc_arcadedb_embedded_oltp_tpch1_r1` and its siblings): `engine_commit` 417314c18, `bench_host` mini, `cpuset` 0-11, `heap` 8g, `mem_cap` 16g, `durability` "txWalFlush=0 (engine default): no flush at commit" at relaxed, no config profile set (the runner sets none; the engine's `arcadedb.profile` default is "default", `GlobalConfiguration.java:74-75` at 417314c18). `ingest documents/s` is `(n_lineitem + n_part) / build_s` (`export_web.py:1492`), so it includes the Part load and the index build; `ingest s` is `build_s` minus the index DDL (`bench_common.index_split`, 323-334).

CPU of one tpch1 relaxed oltp cell (same CSV): ArcadeDB embedded used 148.5 s of CPU for a 129.6 s build plus the transactions (one process, about one core of the twelve); SQLite 28.3 s; PostgreSQL 28.9 s client + 8.3 s server; MongoDB 45.5 + 27.8; ArangoDB 41.0 + 57.8; ArcadeDB server 37.8 client + 179.9 server.

## 2. Side by side: what each adapter does inside the timer (`benchmarks/experiments/l1_tpc.py` at `5a6db49afe`; the file's last change is `dda7b37d31`, 2026-09-21 17:57Z, before the first October tpch1 cell at 2026-09-22 15:57Z)

The timer is `build()` whole (`l1_tpc.py:1399-1402`; `connect()` is outside it): every engine's timer includes reading the SF parquet (`LineItems`, 308-358, 122,880-row batches), building its own rows, the Part load, all DDL, and the indexes it builds.

| engine | client feed per row | write call and batch | durability (relaxed) | index inside `build()` | who does the work |
|---|---|---|---|---|---|
| ArcadeDB embedded (`ArcadeTPC.build`, 979-1041) | `li.records()`: pandas `itertuples` namedtuples (354-358), then a 9-key dict with `int()`/`float()`/`str()` per value (1020-1028) | `db.insert_many("LineItem", 10,000 rows, commit_every=10,000)` (1029-1032): `json.dumps` of the batch (bindings `core.py:288`), one JPype call, Gson parse into `JSONArray`, then `newDocument` + `isNull`/`get`/`set` per key + `save`, commit every 10,000 (`DocumentBatcher.java:36-66, 134-137`) | `-Darcadedb.txWalFlush=0` passed explicitly (`bench_common.py:251-262`), WAL on, read back | `CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE` after the load (1040-1041) | one thread; LineItem has the default one bucket (981); no async executor, so `parallelLevel` does not apply |
| SQLite (`SQLiteTPC.build`, 481-508) | `li.rows()`: plain tuples (349-352) | `executemany` 50,000 + commit (489-497) | WAL, `synchronous=NORMAL` | none (measured to hurt Q6, BUGS F98) | one thread |
| PostgreSQL (`PostgresTPC.build`, 851-882) | `li.rows()` | one `COPY ... FROM STDIN`, `write_row` per tuple (857-859) | server `synchronous_commit=off` | `CREATE INDEX li_shipdate` + `ANALYZE` (879-881) | client + one backend |
| MongoDB (`MongoTPC.build`, 607-628) | `li.rows()` + `dict(zip(LI_COLS, t))` (611-612) | `insert_many(50,000, ordered=False)` (613-616) | `w=1, j=false` | three indexes after the load (620-623) | client + server |
| ArangoDB (`ArangoTPC.build`, 1255-1291) | `li.rows()` + `dict(zip(...))` (1266-1267) | `import_bulk` 50,000 (1268-1271) | collection default on the bulk-loaded collections | none on `l_shipdate` (measured to hurt) | client + server |
| DuckDB (`DuckTPC.build`, 388-408) | `li.frames()` only, no per-row Python (341-347) | `register` + CTAS / `INSERT ... SELECT` per 122,880-row frame (393-399) | engine default | one, on an empty table | DuckDB's pool, sized to the cpuset |

Matched by effect: every engine pays the parquet read and the Part load inside the same timer; every engine commits in batches (no per-row commit); every engine is at its relaxed durability; indexes are built after the load wherever the engine builds one. Not matched: the batch sizes are each engine's own (10,000 for ArcadeDB, 50,000 for SQLite, MongoDB and ArangoDB, one COPY stream for PostgreSQL, 122,880-row frames for DuckDB); ArcadeDB's client path does the most per-row work (a namedtuple, nine conversions, a dict, `json.dumps`, then a Gson parse and a key-by-key copy in Java), DuckDB the least (none), and the other four sit between (a plain tuple, plus a dict for MongoDB and ArangoDB). ArcadeDB is the only engine here loading on one thread into one bucket while its maintainers recommend a parallel path for this load (#8478, answered 2026-09-28: `async().createRecord` on `BUCKETS = k x (cores - 1)`); that path is prepared on `repin-prep` and marked NOT adopted in CAMPAIGN item 10 because 3 buckets made the lane's analytics 17-47% slower on the laptop.

What a maintainer would use for this load: the upstream docs name the async API and batch transactions for writes and "one bucket for each CPU core" for massive inserts (`performance-tuning.adoc:132-137`, `basics.adoc:125` in arcadedb-docs at `dd1e4abaaa`); the bindings' own guide names `insert_many()` as the default and `parallel=True` on a multi-bucket type as the faster form (`bindings/python/docs/guide/import.md:46-48`); `IMPORT DATABASE` and `import_documents` are explicitly not the recommended default from Python (same page, 40-42, 61-62); `GraphBatch` is for graphs. So the lane runs the bindings' documented default, not their documented fast path, and not the maintainers' #8478 answer.

## 3. Where ArcadeDB's time goes (laptop, balanced, cores 4-5)

### 3a. The engine, pin against newest main, in Java (`src/DocIngestCost.java`, 1,000,000 LineItem-shaped documents generated before any timer, one fresh database per arm and rep, warm-up pass discarded, `-Xms2g -Xmx2g`, p50 of 3 with the range)

| arm (what is timed) | pin 417314c18, JDK 25 | main ce107d0424, JDK 25 | ratio | pin, JDK 21 | main, JDK 21 | ratio |
|---|---|---|---|---|---|---|
| typed: `newDocument` + 9 `set` + `save`, commit every 10,000 | 21.58 s [21.17-21.66] | 2.35 s [2.28-2.65] | 9.2x | 21.95 [21.53-21.99] | 2.28 [2.24-3.01] | 9.6x |
| json: the bindings' bridge (`JSONArray` parse, `isNull`/`get`/`set` per key) | 23.24 [23.04-23.76] | 4.50 [4.36-4.53] | 5.2x | 24.12 [23.82-24.22] | 4.24 [4.18-4.31] | 5.7x |
| `CREATE INDEX ON LineItem (l_shipdate) NOTUNIQUE` after the typed load | 1.59 [1.52-1.83] | 1.45 [1.43-1.48] | 1.1x | 1.58 [1.54-1.85] | 1.51 [1.47-1.56] | 1.05x |

Files: `out/cost-{oct,ce10}-jdk{25,21}.txt`. The ce10 jar set is stamped `94c00264bb` (the head of #9157, which `ce107d0424` merges; `git diff 94c00264bb ce107d0424 -- engine/src/main` touches no file on this path).

Which commit: built from `git archive` with `build-engine.sh` (engine jar swapped into a copy of lib-ce10), typed / json p50 of 3: `aeb3a745f6` (main just before #8677) 22.10 / 23.93 s on JDK 25 and 22.10 / 23.94 s on JDK 21; `62124466c9` (its first commit, the parent being `aeb3a745f6`) 2.30 / 4.12 s and 2.24 / 4.08 s (`out/bisect-*.txt`): 9.6x and 9.9x on the typed path from that one commit. It is "fix(#8664,#8660,#8286): ... keep reusing freed bucket pages", merged in #8677 on 2026-09-29, i.e. the fix of our own #8660.

Mechanism, from JFR on the timed loop only (`out/jfr-oct-typed-jdk25-hot.txt`, 2,392 main-thread samples, `--stack-depth 64`): at the pin 88.4% of the samples are under `LocalBucket.findAvailableSpace` -> `findAvailableSpaceFromStatistics` (87.9%) -> `getAvailableSpaceInPage` (74.1%), with `getFreeSpaceInPage` 55.1% self, `sortByPageIdAscending` 9.7% self and `TransactionContext.getPage` 17.1% inclusive. At the pin, `updatePageStatistics` drops a page under the 10% threshold from the free-space map only once the map holds `MAX_PAGES_GATHER_STATS` (100) entries (`LocalBucket.java:6164-6166` and 189-192 at 417314c18), and every allocation snapshots, sorts and re-measures the listed pages (`findAvailableSpaceFromStatistics`, 5967-6053, the sort at 5992). `62124466c9` removes a page under the threshold at once (its `LocalBucket.java:6545-6548`, whose comment reads "keeping it until the map fills up leaves the map full of pages that cannot take a record, which nothing then removes"). On main the same loop has `findAvailableSpace` at 18.7% inclusive (`getFreeSpaceInPage` 12.8% self) and serialization at 24.5% (`out/jfr-ce10-typed-jdk25-hot.txt`, 257 samples).

Controls on main, JDK 25 (same file): schema-less type 1.86 s against 2.35 typed (declared-type conversion and validation about 20%), WAL off 2.21 (WAL about 6%), commit every 1,000 2.26 and every 100,000 3.24 (flat to 10,000, then +38%), building the documents without saving 0.68, async `createRecord` on one bucket at the 2-core parallel level of 1 2.92. On the pin the p50 of every arm that saves is within 21.0-24.1 s on both JDKs (WAL, schema and JSON are all small beside the allocator).

The comparator under the same Java harness (`src/DocIngestSqlite.java`, same generator and seed, sqlite-jdbc 3.46.1.3, WAL + `synchronous=NORMAL`, `executeBatch` + commit every 10,000): 1.57 s [1.55-1.66] on JDK 25 and 1.62 [1.62-1.99] on JDK 21, and `CREATE INDEX` on `l_shipdate` 0.66 / 0.65 s (`out/sqlite-jdk*.txt`). So on main ArcadeDB's single-thread typed load is 1.5x SQLite's on the same rows and its index build 2.2x (1.8-1.9x against `DocIndexCost`'s 1.18 / 1.22 s, `out/index-ce10-jdk*.txt`); at the pin the load was 13.7x.

### 3b. The lane's own Python path, pin engine against a fixed engine

`src/py_split.py` replicates `ArcadeTPC.build`'s LineItem loop verbatim on the first 2,000,000 rows of the real SF1 parquet. The pin arm runs a copy of the installed package with only `arcadedb-engine-26.10.1-SNAPSHOT.jar` replaced by 417314c18's; the fixed arm is the venv wheel (engine `b22b5e9954`, which contains `62124466c9`); the engine each process loaded is printed from `Constants.getBuildNumber()`. Interleaved, one process per rep (`out/py_lane_pin_vs_fixed.txt`): pin 67.04 s [63.11-68.64], of which `insert_many` 56.36; fixed 22.22 s [19.63-22.88], `insert_many` 11.74. The lane path is 3.0x faster with the fix; the engine part 4.8x.

### 3c. With the fix, where the lane path's time goes (`out/py_split-b22b5e9954.txt`, `out/py_feed-b22b5e9954.txt`, 2,000,000 rows, p50 of 3)

| piece | seconds | share of the 18.71 s lane path |
|---|---|---|
| parquet -> pandas -> `itertuples` plain tuples (the floor PostgreSQL and SQLite also pay) | 7.02 | 38% |
| namedtuples + the adapter's dict instead (feed total 8.52-8.75) | +1.5 to +1.7 | 8-9% |
| `json.dumps` of each batch | 2.2 | 12% |
| JPype call + Gson parse of the payload | 2.2-2.5 | 12-13% |
| rest of `insert_many`: key-by-key copy, `save`, commits (insert_many 9.84 minus dumps and parse) | about 5.4 | about 29% |

The engine's own work, the Java typed path, is 2.35 s per 1,000,000 rows, so about 4.7 s of the 18.71 s (25%); the bridge (dict, `json.dumps`, parse, key-by-key copy) is about another third, and the feed every non-DuckDB engine pays is the largest single piece.

Load variants on the same rows and engine (`out/py_feed-b22b5e9954.txt`): the lane's path (`load_today`) 18.42 s [17.92-19.86]; tuples + `dict(zip())` as MongoDB is fed, same `insert_many` 18.01 (-2%); a pandas `to_json` payload straight into `DocumentBatcher.insertManyJson` 16.47 (-11%); a columnar prototype, each column crossing JPype as one Java array and the rows built Java-side with typed values (`src/perfdocs/ColumnBatcher.java`, `load_cols`) 8.21 [8.07-9.18] (2.24x); the lane's SQLite path on the same rows and cores 9.58 [9.13-9.79]. Every load arm stored the same `sum(l_extendedprice)` and `sum(l_orderkey)` and the full count. In Java, copying a parsed row with `toMap()` or `fromJSON()` instead of `isNull`/`get` saves 5% (`out/jsonfill-ce10-jdk*.txt`: 3.22-3.28 s against 3.40, typed 1.81, parse alone 0.84).

## 4. The brief's questions, in order

1. What the timer includes. For ArcadeDB: the parquet read, the namedtuple feed, the dict, `json.dumps`, the JPype call, the Gson parse, the document copy, `save` and a commit every 10,000 at `txWalFlush=0` with the WAL on, the Part load, all DDL (the `Part`, `OrderNew` and `Crud` UNIQUE indexes are created before their loads), and the `l_shipdate` index build (which is also split out as `index s`). No async executor, one bucket, so `parallelLevel` does not enter. The others' timers include the same parquet read, their own feed and their own bulk call (section 2). The Python-and-JPype share: with a fixed engine about three quarters of the lane's ArcadeDB time is client side (feed 38-47%, bridge about a third); with the pin's engine the engine dominated (56.4 of 67.0 s inside `insert_many` on the laptop, and 88% of the Java loop's samples in the allocator).
2. The ingest path a maintainer would use: `insert_many(parallel=True)` on a type created with `BUCKETS` = a multiple of the async parallel level (bindings guide and #8478), not the sequential default the lane runs. Its laptop evidence (CAMPAIGN item 10: the lane 1.6x on `c44f6604e8`; Java 2.5x at 8 buckets on the snapshot image #8478 used, pulled 2026-09-27 and 2.7x at 3 buckets on `c44f6604e8`) was taken on engines without `62124466c9` (`git merge-base --is-ancestor 62124466c9 c44f6604e8` fails; that image predates the 2026-09-29 merge), so it measured mostly the allocator cost being split across buckets, each with its own free-space map; after the fix the engine is about 25% of the lane's path, which caps what parallel writers can save on this harness. This cannot be measured on 2 cores (the parallel level is 1 there); see draft 2.
3. An engine cost a Java repro isolates: yes at the pin, the free-space allocator (section 3a), 9.2x to 9.9x on the lane's write shape, and it is already fixed on main by `62124466c9` (#8677). Per the coordinator's rule no upstream issue is drafted for it. What is left on main is smaller and was not drafted (SUMMARY: the residual 18.7% in `findAvailableSpace`, the +38% at 100,000-record transactions, the index build at 1.8-2.2x SQLite's, unchanged since the pin).

## 5. Verdict

The published October gap (4.7x the triage median at tpch10) is mostly an ENGINE cost that newest main already removed: the October pin `417314c18` predates `62124466c9`, which makes the lane's single-thread write path 9.2x-9.9x faster in Java and the lane's own Python path 3.0x faster on the laptop. What remains after the fix is mostly OUR HARNESS AND BINDINGS: about three quarters of the fixed path's time is client side, a third of it the JSON bridge that only ArcadeDB pays; a columnar bridge measured 2.24x on the fixed engine (draft 1). Configuration (the #8478 parallel path) is the smaller lever after the fix and its evidence must be re-taken (draft 2).

Arithmetic for mini, labeled as such (not a measurement): at the pin the laptop's lane-path ratio to SQLite's lane path is 7.0x (67.04 / 9.58) where mini's published tpch1 ratio is 4.6x (126.3 / 27.5 ingest s), so the laptop overstates the pin's allocator cost by about 1.5x; on the fixed engine the laptop ratio is 1.9x (18.42 / 9.58). If mini's fixed-engine ratio lands between 1.3x and 1.9x of SQLite's 27.5 s, ArcadeDB's tpch1 ingest would be 36-53 s against 126.3 s today. Only the re-pin cell on mini can say.

## 6. Limits

Laptop, 2 cores: no parallel-path measurement, and absolute times are not mini's. The Java repro's rows are synthetic (the lane's nine typed properties, LineItem-shaped like the #8478 repro's, generated before the timers), the Python probes use the real SF1 parquet. The pin's Python arm swaps only the engine jar into the 2026-10-03 wheel's package copy (the other jars and the bridge are `b22b5e9954`'s), so it is the pin's engine, not the October wheel byte for byte. JFR on main has few samples (257 typed, 425 json, 110 index): its shares are approximate.

Run conditions not recorded at the time: host memory pressure (`/proc/pressure/memory`, `pswpin`) was not stamped on any of these runs (the rule came later; `run.sh` now stamps both and gives containers `--memory-swap` equal to `-m`), and the containers ran without `--memory-swap`. The last measurement ended 07:14:52Z, before the validity hunt on the L2-sharing cores 6-7 started (about 07:25Z), so none overlaps it.
