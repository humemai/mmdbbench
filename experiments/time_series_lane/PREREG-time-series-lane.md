# Pre-registration: the time-series lane, small size, solo and parallel

Status: written before the first run of the harness on the study's data and before any timed row. Refs #118 (design, section 3.8 of `docs/next-design.md`, and 3.0 for the durability class and the load path), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the document lanes' registration (`experiments/document_lanes/PREREG-document-lanes.md`) and the table lanes' (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

## 1. Question

For each cell of the time-series lane (the 15 TSBS `devops` query types, and the load by the engine's bulk path) on TSBS data at the small size: what is its figure when it runs alone, and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass? Engines are compared inside the lane and only in the lane's own table. No figure of this study ranks the time-series lane against another lane.

## 2. Data

- The data is TSBS `devops` as InfluxDB line protocol, the nine measurements of the use case (`cpu`, `diskio`, `disk`, `kernel`, `mem`, `net`, `nginx`, `postgresl`, `redis`). The small size is 100 hosts (`--scale=100`), one day (`--timestamp-start=2026-01-01T00:00:00Z`, `--timestamp-end=2026-01-02T00:00:00Z`, end exclusive) at a 10 second interval (`--log-interval=10s`), generator seed 123: 864,000 points per measurement and 7,776,000 points in all (design 3.8). The period is stated here and is not carried over from the 26.12 lane.
- `generate` calls the real `tsbs_generate_data` when it is on `PATH` (or named by `TSBS_GEN`), with the full command line `--use-case=devops --seed=123 --scale=100 --timestamp-start=... --timestamp-end=... --log-interval=10s --format=influx`, and records the command line and the pinned commit of the binary that the caller states (`--tsbs-commit`; a real run without it stops, because the design pins the generator by commit). The commit is fixed at the freeze and is not chosen in this file.
- When the binary is not on `PATH`, `generate` writes a STAND-IN. It is not the TSBS generator. It has the same format and the same shape (nine measurements, the same tag and field names for `cpu`, one point per host, measurement and interval, a time-major stream, one stream per host so that a larger scale only adds hosts), and different numbers: the value processes are our own random walks, and the tag value lists and the field lists of the eight measurements other than `cpu` are written from memory of the TSBS source and are not yet compared with the pinned commit. A stand-in data root says `kind: standin` in `inputs.json` and in the `generator_kind` of every row, and no figure of a stand-in is data of the study. `shape-check` lists every difference between a real output and the stand-in's schema; the first real run reads that list.
- A data root has `load/` (one gzip file of line protocol) and `inputs.json`: the bytes and SHA-256 of every file, the generator record (kind, command line, seed, scale, period, interval, commit) and, per measurement, the row count and an order-independent row hash (the sum of the first 8 bytes of the SHA-256 of each canonical row, modulo 2^64), so that the order of the stream cannot matter. `check-data` verifies the files before any `prepare`, `load` or run, and `check-data --deep` re-reads the data and compares the row hashes; a difference stops the study before a row exists.
- Time is stored as epoch seconds. A timestamp that is not a whole second stops the load.
- Parameters are drawn by `prepare` by one seeded program (seed 20261203, one stream per query type, a stable function of the seed and the type) from the loaded data: hosts as `host_<i>`, a seeded choice of cpu readings in table order, and a window whose start is a multiple of the log interval after the start of the data and which ends inside the data. The expected answer of every binding is computed by plain Python over the same file (the oracle), never by another engine. The bindings, the expected answers (`golden.json.gz`) and their SHA-256 are written before the first timed row and recorded in the manifest of the run.
- TSBS's own `tsbs_generate_queries` writes gob files for its own targets, which Python cannot read, and no target of it is plain SQL for these engines. The bindings are therefore drawn by our program, with the shape of each TSBS query (the number of hosts, readings and hours of its id) and not the random draw of the Go program. This is a deviation from "TSBS's own random hosts and time windows" of the design, named here and in the pull request; it is the one place where the kit does not call the real tool.
- The small size only in this study. The count of hosts of the large size is fixed after one measurement of the memory of the slowest engine (design 3.8); this file does not fix it.

## 3. Engines and settings

Same tuning rules for every engine, fixed here:

| Engine | Stores the data as | Class | Settings |
|---|---|---|---|
| SQLite (the stock `sqlite3` of the Python build) | one table per measurement, tags as text, `time` as epoch seconds, readings as integer or real | in-process | WAL; `synchronous=NORMAL` at `bounded` and `synchronous=FULL` at the `strict` check cell, set explicitly and read back |
| DuckDB 2.0.1 | the same tables | in-process | `memory_limit` 80 percent of the cell's budget; fsync at commit, not configurable (no setting that loosens the commit, flagged `stricter`) |

- The memory budget and the read-back of every setting are those of the table lanes (`PREREG.md` section 3). A read-back that differs makes the cell `not run`.
- The layout is denormalised: the tag columns are inline in each table, where TSBS's PostgreSQL loader keeps them in a `tags` table joined by `tags_id`. None of the 15 queries reads a tag other than `hostname`.
- Indexes: the TSBS rule, on every measurement, `(hostname, time)` and `(time)` (`index_plan()` and the load record). No index is added or removed after results are seen. The queries that read all hosts (`double-groupby-*`, `high-cpu-all`, `lastpoint`, `groupby-orderby-limit`) scan their window or use the `(time)` index as the engine chooses.
- The SQL of the 15 types is written by us from the logical definitions and published (`print-queries`). TSBS generates text only for its own targets, and plain PostgreSQL, SQLite and DuckDB are not among them, so the nearest generated text (TimescaleDB's `time_bucket`) is not usable: a bucket is `time - time % width`. The same text runs on SQLite and DuckDB here and is the reference text for PostgreSQL (TimescaleDB has TSBS's own `time_bucket` statements as its first form: amendment of 2026-12-22).
- The reference answer of the design is the agreed output of two independent implementations, PostgreSQL and DuckDB. The two that run in-process with a Python client in this repository are SQLite and DuckDB, and this kit takes the agreement of those two with the oracle as the check until the PostgreSQL container adapter is written. PostgreSQL's cells are stubs until then.
- PostgreSQL runs as a container on plain tables with the same SQL, `COPY FROM STDIN` as its bulk path and `synchronous_commit` as its class; its sync calls are counted on the server side by the durability audit, so `qualify` records them as `not run` for it. TimescaleDB runs as the same server with the extension on hypertables (one per measurement, on `time`, chunks of 12 hours, no default index) and the statements TSBS generates for it as the first form of a query type and the same SQL text as the second (amendment of 2026-12-22), with the same bulk path and class; the load fails when a measurement is not reported as a hypertable. QuestDB runs as a container with its own SQL: a WAL table per measurement with a designated timestamp `ts` (partitioned by day) and the lane's epoch seconds in `time_s`, `SAMPLE BY` for the buckets, `LATEST ON` for `lastpoint`, InfluxDB line protocol over HTTP as the bulk path with a wait for the WAL apply inside the clock, and `cairo.commit.mode` as the class, read back from `SHOW PARAMETERS`. CrateDB runs as a container (the table lanes' pinned image and the `crate` client over HTTP) on plain tables with the lane's common SQL text, the client's bulk insert followed by `REFRESH TABLE` of every measurement as its bulk path (inside the clock; it has no `CREATE INDEX`, so no index step), and the translog as its class (`ASYNC` with a 1 s sync interval at `bounded`, `REQUEST` at `strict`), read back from `information_schema.tables`; its `cpu-max-all-1`, `cpu-max-all-8` and `high-cpu-all` are `cannot express` with the reason of the design (its generator exits with an error), written by `qualify` as forms, and the row says so. SurrealDB runs as two engines on plain `SCHEMALESS` tables (it has no time-series type), with SurrealQL as its own text: `time` is the epoch second, a bucket is `math::floor(time / w) * w`, the aggregates are `math::max` and `math::mean`, and the grouped, ordered and limited query is a subquery (core 2.3.10 sorts by the group key ascending after `GROUP BY` in the same statement). The bulk path is `INSERT INTO t $docs RETURN NONE` through the SDK (`surrealdb[embedded]==3.0.0`), 1,000 documents per statement, record id = row number. Embedded (`surrealdb_embedded`) is the SDK in the process on SurrealKV, core 4.0.0, with the two indexes defined before the load (a post-load `DEFINE INDEX` failed on that store at 6.0M rows on core 2.3.10, BUGS F41) and the `sync` option of the store path as its class (`1s` at `bounded`, `every` at `strict`), read back from the store path the adapter opened (the engine has no SurrealQL read-back). Server (`surrealdb_server`) is the table lanes' container (v3.2.6 by digest) over the WebSocket RPC, the two indexes built after the load with `DEFINE INDEX ... CONCURRENTLY` and polled until `ready` inside the clock, and the RocksDB path option `sync` as its class (`1s` at `bounded`, `every` at `strict`), read back from the startup log. `lastpoint` is a `rewrite` (`lastpoint_per_host`): SurrealQL has no join and no per-group pick of the newest row, so the hosts are read with `GROUP BY hostname` and the newest row of each is one statement on the `(hostname, time)` index. Every other query type is one SurrealQL statement. ArangoDB runs as a container (the table lanes' pinned image, 3.12.14, and `python-arango` over HTTP). It has no time-series type, so the lane runs on one plain collection per measurement in the database `timeseries`, a document per point, with AQL as its own text: `time` is the epoch second, a bucket is `d.time - (d.time % w)`, the aggregates are `MAX` and `AVERAGE` of `COLLECT ... AGGREGATE`, and `lastpoint` is a subquery per host that takes `SORT time DESC LIMIT 1` on the `(hostname, time)` persistent index. Every query type is one AQL statement, so none is `cannot express` and none is a `rewrite`. The bulk path is `POST /_api/import` through `import_bulk` (the endpoint `arangoimport` uses), 5,000 documents per call with every call's `created` count checked, and the two persistent indexes are built after the load, inside the clock. The class is the collection property `waitForSync` (`false` at `bounded`, `true` at `strict`) with `rocksdb.sync-interval` at its default, set explicitly on every collection (and on a clone of a loaded store) and read back from `properties()` of every collection and from `/_admin/options`. Every engine of the design's roster has a class that runs, so `STUBS` in `time_series_engines.py` is empty; an engine that loses its class again gets a stub whose every cell is a row with outcome `not run` and the reason, never filled in from documentation.
- MongoDB runs as the table lanes' pinned `mongod` 9.0.8 container, as a single-node replica set (`--replSet rs0`, one member, initiated at the start; multi-statement transactions need one, #547; every commit also writes an oplog entry, a cost the standalone server does not have), one time-series collection per measurement (`timeField` `ts`, `metaField` `tags`, granularity `seconds`), loaded by `mongoimport` of the pinned image (Extended JSON lines written before the clock) with the two lane indexes built after, inside the clock. Each of the 15 types is one aggregation pipeline (a bucket is `ts - ts % width` on the epoch milliseconds, `lastpoint` is `$group` with `$top`); none is `cannot express`. The class is write concern `{w: 1, j: false}` with `--journalCommitInterval 100` (`bounded`) or `{w: 1, j: true}` (`strict`), read back from the collection handle and `getParameter`. Its sync calls are counted by the durability audit, so `qualify` records them as `not run` for it.
- Redis runs as the pinned Redis 8.12.0 image (the module TimeSeries ships in it), one series key per tag set and reading (`<measurement>:<tags>:<field>`, LABELS for every tag), loaded with `TS.MADD` (no index step: the module indexes the labels), `maxmemory` at 90 percent of the cap with `noeviction`. The class is `appendonly yes` with `appendfsync everysec` (`bounded`) or `always` (`strict`), read back with `CONFIG GET`. 12 types are one `TS.MRANGE` or `TS.MREVRANGE` each. `high-cpu-1`, `high-cpu-all` and `lastpoint` return a row of several readings, and the module returns one series per reading and has no command that joins series: the first form of each (`sql`) states that, and the named rewrites are `mrange_then_fetch` (`TS.MRANGE` with `FILTER_BY_VALUE`, then `FILTER_BY_TS` for each other reading) and `mget_pivot` (`TS.MGET FILTER`, the readings of a host put in one row by the client). None is `cannot express`; both rewrites answered equal to the oracle in CI.
- ArcadeDB runs its native TIMESERIES type, embedded (`arcadedb-jvm`, bulk path `append_samples`) and served (the pinned image, `POST /api/v1/ts/<db>/write` line protocol): one type per measurement, shards and compaction at the engine defaults (no `SHARDS`, no `COMPACTION_INTERVAL`), no index step (the type has no `CREATE INDEX`), the class `arcadedb.txWalFlush` at process start. All 15 types are one ArcadeDB SQL statement each (`ts.timeBucket`; `lastpoint` with `ts.last`, since its SQL has no ad hoc `JOIN`), so none is `rewrite` or `cannot express`. The golden store waits for the engine's background compaction (bounded, outside the clock of the load) before it is closed.

### Durability class and load path (design 3.0)

- Every cell that writes runs in one class, `bounded` (no sync at commit, a background flush, the engine's loss window disclosed), configured explicitly for each engine from the `bounded` table of design 6.6 and never left at the engine's default; the ingest also runs once at `strict` in the check cell, `bulk-load@strict`: at the small size only, solo with n=3, never in the parallel pass, beside its `bounded` twin. An engine flagged `stricter` has only its one `bounded` cell. The settings of each engine are in the table below, generated from 6.6. The real setting is read back from the running engine onto the row (`durability_readback`), not the one asked for. An engine that is stricter than the class by construction is flagged `stricter` (`durability_flag`) and needs no change, and an engine that cannot reach the class is `class unreachable`, shown and not left out. The engine's own default is not timed.
- The load runs by one path. `bulk-load` is the engine's documented bulk path, run once, labelled with the path it used (`ingest_path`), with the engine configured `bounded` and the setting read back onto the row. The transactional write path is not a second load here: the lane has no insert query of TSBS to time. Index build time is counted in the load: the indexes are built after the data is in, inside the clock (`index_build_s` is its share).
- Before any timing, `qualify` loads the data by the bulk path into a fresh database and checks that the state is the manifest's: the row count and the row hash of every table. The read cells run on the bulk state and their rows say `load_path: bulk`.
- The check of the class (design 3.0) is a count of `fsync` and `fdatasync` calls against commits in a short untimed pass of single-row autocommit inserts through the engine's own connection, under `strace`: at `bounded` the calls per commit must be well under one, at `strict` at least one. `qualify` runs it for the engines that run in-process here (SQLite and DuckDB) and writes `durability_<engine>.json` with the setting read back at each class and the count; where no tracer runs the file says `not run` and why, and nothing is shown as checked. An engine flagged `stricter` (DuckDB) is held to the strict rule, because it has no other setting. The load itself commits once at its end, so the count is taken on the single-row pass and not on the load. The roster's engines that run in a server are stubs and have no count in this kit.

Durability of each engine of the roster, in the words of design 6.6. This lane's roster has no Elasticsearch. A cell that says `not verified` in 6.6 says so here and on the page. The ingest is one cell (`bulk-load`), so each engine has one `bounded` cell and, unless it is flagged `stricter`, one `strict` check cell.

<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->

| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |
|---|---|---|---|---|---|
| ArangoDB | `waitForSync=false` (collection), `rocksdb.sync-interval` at its default | 100 ms (`rocksdb.sync-interval`, read back) | yes | `waitForSync=true` | none |
| ArcadeDB (embedded and served) | `arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set | OS writeback, no time bound (the settings page lists no flush interval) | no | `txWalFlush=1`, data-only sync at every commit | none |
| CrateDB | `translog.durability='ASYNC'`, `translog.sync_interval='1s'` | 1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s | yes | translog `REQUEST` | none |
| DuckDB | none: no relaxed setting that is safe after a crash | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| MongoDB | write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100 | 100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file) | yes | `w=1, j=true` | none |
| PostgreSQL (all variants) | `synchronous_commit=off`, `fsync=on` | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |
| QuestDB | `cairo.commit.mode=nosync` (the vendor default; `async` is not counted) | OS writeback, no time bound (documented: the operating system writes the data to the disk later) | no | `cairo.commit.mode=sync` | none |
| Redis | `appendonly yes`, `appendfsync everysec` | 1 s (documented: 'you may lose 1 second of data') | yes | AOF `appendfsync always` | none |
| SQLite (also under sqlite-vec) | WAL, `synchronous=NORMAL` | until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate | no | WAL, `synchronous=FULL` | none |
| SurrealDB embedded | `sync=1s` on the store path (SurrealKV, SDK 3.0.0, core 4.0.0) | not verified (the `sync=<duration>` option of the 3.x and 4.x pages is a background flush at that interval; it was not counted for the embedded core) | not verified | `sync=every` on the store path | none |
| SurrealDB served | RocksDB path option `sync=1s` (a duration; `never` is the counted variant) | 1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit | yes | `sync=every` | none |
| TimescaleDB | `synchronous_commit=off`, as PostgreSQL | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |

<!-- END GENERATED: durability rows -->

## 4. Forms and outcomes

Every (engine, cell) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- Each engine lists its forms of a query in a fixed order (`FORMS` in `time_series_engines.py`; the default and first is `sql`, the engine's own form). `qualify` runs once, untimed, on the first binding of each type, and the first form with a right answer wins and is named in the row. A later form is outcome `rewrite`.
- A cell where no form works records the error text of every form that was tried. A syntax or unsupported-feature error from every form is `cannot express`; a form that ran and returned a different answer is `wrong`; any other error is `error`.
- The choice of forms is written to `forms_<engine>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- A load has no form: its check is the state of section 3.
- The statements and errors of every engine that shows a gap or an unfavourable figure are published with its figures (design 3.0, "What is published with a result"). *Changed 2026-12-24 ([#794](https://github.com/humemai/mmdbbench/issues/794)).*

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`. Query cells have no class; the load is the one write cell and is registered in the class `bounded` (and once at `strict` as the check cell), as described in section 3. The definitions are those of the design page (`time_series_data.QUERIES` and `time_series_cells.CELLS` hold them as data); the choices the page leaves open are listed in the pull request and marked in `CELLS`.

| cell | lane | what | per run | answer check |
|---|---|---|---|---|
| `single-groupby-1-1-1` | query | max of 1 reading per minute, 1 host, 1 hour | 5 bindings | rows in order |
| `single-groupby-1-1-12` | query | max of 1 reading per minute, 1 host, 12 hours | 5 bindings | rows in order |
| `single-groupby-1-8-1` | query | max of 1 reading per minute, 8 hosts, 1 hour | 5 bindings | rows in order |
| `single-groupby-5-1-1` | query | max of 5 readings per minute, 1 host, 1 hour | 5 bindings | rows in order |
| `single-groupby-5-1-12` | query | max of 5 readings per minute, 1 host, 12 hours | 5 bindings | rows in order |
| `single-groupby-5-8-1` | query | max of 5 readings per minute, 8 hosts, 1 hour | 5 bindings | rows in order |
| `cpu-max-all-1` | query | max of all 10 readings per hour, 1 host, 8 hours | 5 bindings | rows in order |
| `cpu-max-all-8` | query | max of all 10 readings per hour, 8 hosts, 8 hours | 5 bindings | rows in order |
| `double-groupby-1` | query | average of 1 reading per host and hour, all hosts, 24 hours | 5 bindings | rows by key |
| `double-groupby-5` | query | average of 5 readings per host and hour, all hosts, 24 hours | 5 bindings | rows by key |
| `double-groupby-all` | query | average of all 10 readings per host and hour, all hosts, 24 hours | 5 bindings | rows by key |
| `high-cpu-all` | query | readings with `usage_user` above 90, all hosts, 12 hours | 5 bindings | rows by key |
| `high-cpu-1` | query | readings with `usage_user` above 90, 1 host, 12 hours | 5 bindings | rows by key |
| `lastpoint` | query | the last reading of each host | 1 binding | rows by key |
| `groupby-orderby-limit` | query | the last 5 per-minute maxima of `usage_user` before a random end | 5 bindings | rows in order |
| `bulk-load` | ingest | the load through the documented bulk path | 1 load | counts and row hashes |

- The 15 types are TSBS's whole `devops` query set. The `iot` use case is not run. A downsample and a read while ingest runs are not added (design 3.8: the lane runs the suite unmodified).
- Answer columns: the bucket (epoch seconds) and the aggregates for the grouped types, `hostname`, `time` and the ten `cpu` readings for `high-cpu-*` and `lastpoint` (the tag columns other than `hostname` are not part of the answer; the design leaves this open).
- Clients: one. The client counts of the design are an open decision (8.2).

## 6. What one run measures

A run is one fresh process, pinned by `taskset` to its cpus, as in the table lanes.

- Clock of a query: the call in to the answer as Python values. Open and connect are outside. Comparison with the oracle is outside.
- Query run: one cold execution of every binding (the answers are checked and the median is printed as `cold_ms`), then W=3 timed executions of every binding; the figure is the median over all timed executions. A cold execution above 60 s leaves one timed pass; one above the cap of 300 s is `over cap`, the run is stopped, and the lower bound is printed. The same for every engine.
- Clock of a load: from the first insert (or the start of the bulk path) to the last index built, with the data already read and batched, the empty schema already created, and, for a bulk path that reads a file, that file already written (its time is printed as `bulk_prepare_s` and is not in the figure). The read of the line protocol is outside the clock, as in the 26.12 lane. A load above the cap of 3600 s is `over cap`, with the cap as its lower bound; the same cap for every engine. After the clock stops, the row count of every table is compared with the manifest's.
- Decision metrics: a query `median_ms`; a load `ingest_s`. `points_per_s` and `index_build_s` are printed beside it and decide nothing.
- Covariates, the host-state record, foreign CPU and the `foreign_top` names are those of the table lanes.

## 7. Solo pass

n=5 data runs per cell on the solo cpus, repetition-major, engine order shuffled per repetition (seed 20261203), invalid runs topped up at most twice. Cells without a form are written as rows with their outcome and error.

## 8. Parallel pass

The pass is the table lanes' third pass, run by the same code (`table_driver`, `table_core`, `table_analyze`) with the lane names set to `time_series_query` and `time_series_load` and no lane in the OLTP set, so every cell has n=5 per side, as the design says:

- Two slots of 6 cpus, five neighbour classes (memory, disk, compute, heat, light) assigned from the solo runs, Latin squares of five rounds, anchors in every round, drift checks at the start and the end, fillers, the filler gap gate of 15 ms after round 1.
- Constants: `W=3`, cap 300 s, `K_BOUND` 3.2, bound floor 0.03, NOT-DECIDABLE limit 0.10, `AA_BAND` 0.03, 10000 bootstrap resamples, seed 20261203, validity rules of section 10 of the table lanes' `PREREG.md` (90 percent presence, foreign CPU 0.5 core).
- Baseline: the cell alone on the same 6 cpus (anchor). The bound comes from the anchor spread of the pass. The solo column (12 cpus) is reported and carries no verdict.
- The A/A control that gates the pass is the anchors' later half over earlier half, pooled over all cells, over the query cells and over the ingest cells (`PREREG-pass-3.md` section 4). An unclean control marks every verdict `aa_unclean`; verdicts are not adjusted. The start and end checks are reported and do not gate.
- Verdicts, class rule and the rule that a cell may run beside another only if its verdict is PASS and its class is not FAIL are those of `PREREG.md` section 9 and `PREREG-pass-2.md` sections 3 and 6.

## 9. Answers (design 3.8, "Answers")

Applied by the harness before any timing (at `qualify`) and again from every timed run's own answers: integers and raw readings exactly; an integer and a float of one value are equal; sums and averages within a relative 1e-8 (eight significant digits, the tolerance of the graph lanes); times as epoch seconds; strings byte for byte; a boolean only equals a boolean. Rows of the `ordered` types are compared in order. Rows of the `set` types are sorted by their key columns (the bucket and the host for `double-groupby-*`, the host and the time for `high-cpu-*`, the host for `lastpoint`) on both sides and then compared one by one, so that an engine's collation or row order cannot decide. A `wrong` cell gets a written harness audit before anything is published.

## 10. Not claimed

No figure here is a row of a run until its own registration says so. Nothing about sizes above the small size. A PASS says that the baseline figure was recovered within the bound beside a neighbour in this layout. Nothing about engines that are stubs. No figure of a stand-in data root is a result. The time-series features of each engine at its pinned version (design 8.2, item 16) are not probed here. Cache state: a fresh process per run; the page cache is not dropped.

## 11. Decisions of the harness author, confirmed 2026-12-07

1. n per side is 5 for every cell (the design page says n=5 for every cell; the document lanes' 20 for their OLTP cells does not apply, because a load is one long run).
2. Bindings: 5 per query type (1 for `lastpoint`), as the document lanes' 5 per read cell; windows start on a multiple of the log interval; the readings of a query are a seeded choice of the 10 cpu readings.
3. The cap of a load is 3600 s for every engine at the small size and 14400 s at a large one; the cap of a query execution is the shared 300 s.
4. The bulk path of each engine is its documented one (SQLite: `executemany` in one transaction, because its Python client has no loader; DuckDB: `COPY` from a CSV file), and the file is read in batches of 10,000 points, TSBS's loader default. The engine is configured in its class before the load (`bounded`, and `strict` in the check cell).
5. The layout is denormalised, one table per measurement; indexes as in section 3.
6. The reference is the agreement of SQLite and DuckDB with the oracle, until a PostgreSQL adapter exists.
7. The tolerance for averages is a relative 1e-8, read from the design's "eight significant digits".

Confirmed on 2026-12-07 with the engine list of section 3: the engines that run are SQLite and DuckDB, and the engines named there as stubs are those of `STUBS` in `time_series_engines.py`.


## Amendment of 2026-12-08: one whole-host parallel pass, no solo reference, no anchors (Refs #195, #378; added before any row of it exists)

The owner decided on 2026-12-08 that the small size gets no solo passes. The parallel pass of this registration is therefore the measurement itself, as in `PREREG-vector-lane.md` section 12, and it replaces the anchors, the drift checks, the solo column, the two-slot pairing and the ratio-to-baseline verdicts of the sections above. What stands: the data, the cells, the settings, the durability classes and the check cell (which is not part of the pass).

- **Queue:** one shared queue (`experiments/shared_queue.py`) on six equal pinned workers (`0,1` `2,3` `4,5` `6,7` `8,9` `10,11`), one memory budget of 56 GB, a margin of 1024 MiB; every cell needs 5 valid runs (6 queued, the driver adds runs for cells that lack them); a run is valid only when all workers were busy for at least 90 percent of it.
- **Figure:** per cell, the mixed-load figure of its first 5 valid runs in queue order (geometric mean of each metric, mean and standard deviation of the run index). There is no PASS or FAIL per cell and no ratio to a solo figure.
- **A/A control:** the queued cell with the shortest wall time is queued twice, once under the id of its copy (`~aa`), permuted with all the others. The control is read with `vector_lane/verdict.py` (the same code as the vector lane): the ratio of the copy to the cell, the bound `max(3 percent, exp(3.2 s) - 1)` with the pooled standard deviation, PASS, FAIL, NOT-DECIDABLE or UNDECIDED. A FAIL says that two identical runs differ by more than the noise bound in this placement.
- **Memory:** the need of a cell is its measured solo peak where an earlier pass has one, otherwise a calibration run, as the kit says; every run has a cgroup limit equal to its need.

## Amendment of 2026-12-12: the busy rule is removed and top-up blocks have no fillers (Refs #378, #587; added before any row of this lane's parallel pass exists)

What changed: the Queue line above made a run valid only when all workers were busy for at least 90 percent of it, and the queue added filler runs of complete cells to keep the workers busy. Both are removed. A run is invalid only for a cause outside the harness: a crash or error, out of memory, or foreign load (a process or container that is not part of the pass). Throttle time stays a recorded covariate and voids nothing, as before. A top-up block is one run per short cell and nothing else, and the pass stops, with the cells reported short, after 3 blocks in a row without a new valid run of a short cell. The neighbours and the load of every run are still recorded and reported, and the A/A control compares two copies of one cell in the same queue.

Why: the busy rule is the harness's own doing. A top-up block with few runs cannot keep the host busy, so the rule voided 443 document runs of a pass for idle time that the harness itself caused. No parallel row of this lane exists yet, so nothing recorded is reinterpreted.


## Amendment of 2026-12-12 (throttle bound): runs throttled over 3 percent are invalid (Refs #378, #596; added 2026-12-12, before any timed parallel pass of this lane)

What changed (this replaces the sentence of the amendment above that throttle time voids nothing): a run of the parallel pass is invalid when the host's package throttle counter (`package_throttle_total_time_ms`) advanced by more than 3 percent of the run's wall time between its start and its end. The queue reads the counter itself at the start and the end of every run, so the figure is per run. The runs of a queue overlap, so the counter is shared by the runs in flight and the share is an upper bound for each of them. The invalid reason starts with `throttled`, never with `foreign`; a throttled run does not count toward breaking a cell, and it is topped up like any other invalid run. Where the host has no counter, nothing is voided and the run records no throttle time. Package temperature and throttle time are still recorded for every run.

Why: throttling is a cause outside the harness, and #378 lists it among the causes that make a run invalid, but no registration gave a bound. The 3 percent is read from the 163 timed runs with a recorded throttle time on the mini since 2026-12-01 (`lane-evidence.json`, `throttle_ms` over `sampled_s`): median 0.000 percent, 0.535 percent of the sampled time in all, 16 runs above 1 percent, 6 above 2 percent, 3 above 3 percent, maximum 5.08 percent. A bound of 1 percent is below the A/A noise of these passes, and on a hot day it would void groups of overlapping runs for an effect smaller than that noise, while 3 percent voids only the runs that were visibly slowed. These runs ran on one or two cores, so a whole-host pass may throttle more; the bound is registered before any timed parallel pass exists and is not tuned afterwards.

## Change for the next pass: SQLite has HumemDB's table layout (Refs #788; no timed run has used it yet)

What changed: the SQLite class of this lane declared each measurement as a rowid table with two indexes, `(hostname, time)` and `(time)`. It now declares the table as HumemDB's class does, with the primary key `(hostname, time)` and `WITHOUT ROWID`, and the one other index `(time)` created after the load. Both classes take the layout from one definition (`TsKeyedLayout` in `time_series_engines.py`), so they cannot differ. A measurement without the host tag stays a rowid table with the `(time)` index.

Why: the SQLite row also measures the overhead of HumemDB, which runs on SQLite's file format, so the two share the table layout, the indexes, and the durability class. HumemDB documents `WITHOUT ROWID` for time series. There is no extra arm.

What stays: the published rows of the 26.12 pass and their data files are unchanged and were made with the old rowid layout. The SQL texts of the queries are unchanged.


## Amendment of 2026-12-18: every database starts from a dropped cache of its own files (Refs #799; added before any timed run of the next pass)

What changed: after the load, before the engine starts on a store, the files the cell works on (the cell's own copy of the loaded store) are dropped from the page cache with `posix_fadvise` DONTNEED, flushed file by file and never the whole host (rule T6 of the registration draft, `experiments/pagecache.py`). Files in a Docker volume are dropped from a helper container with the volume mounted. The row carries `cache_drop_outcome`, `cache_drop_pages_before`, `cache_drop_pages_after`, `cache_drop_bytes` and `cache_drop_restart_done`; a cell whose files did not leave, or sit on tmpfs or a container's own layer, has the outcome `cache drop failed` and runs no query. The restart is the engine process that starts after the drop; the restart and the drop are outside every timed window. Every cell works on its own copy of the loaded store, read-only cells included (they open the copy read-only), so a drop never reaches a neighbour and parallel cells do not share warm pages; the copy is removed with the cell's run directory. A cell whose engine records no drop of its files has the outcome `cache drop failed` (the engine is not wired yet), never a cold figure.

Why: cells run side by side on one host, so a host-wide drop would empty the neighbours' caches in the middle of their measurements. What stays: the published 26.12 rows and their data files.

## Amendment of 2026-12-18: the timed engines are the time series row of #788 (Refs #788, #803; added before any timed run of the next pass)

What changed: `duckdb`, `postgresql`, `mongodb`, and `redis` leave the default list of timed engines in `run_ab.sh`. The timed engines are the multi-model databases (`arangodb`, `arcadedb_embedded`, `arcadedb_server`, `arcadedb_server_native`, `humemdb`, `surrealdb_embedded`, `surrealdb_server`) and the references SQLite and TimescaleDB. `humemdb` and `arcadedb_server_native` join the default list with this change. `arcadedb_embedded_native` is the fourth build of ArcadeDB and is not in this default: its wheel and `arcadedb-jvm` provide the same Python module, so it needs an environment of its own, which the kit of #794 has to give it. `duckdb` keeps one job: the untimed `load` and `qualify` phases, where it and SQLite must both give the expected answers.

Why: #788 fixes at most three references per model. TimescaleDB is PostgreSQL with its time series extension, so plain PostgreSQL adds no separate comparison; MongoDB and Redis are references of the document and key-value models; DuckDB is a reference of the table model.

What stays: the published 26.12 rows and their data files. The engines that left can still be run by name (`TS_BACKENDS`).

## Amendment of 2026-12-22: TimescaleDB runs the statements TSBS generates for it as its first form (Refs #879; added before any timed run of the next pass)

What changes, in plain words: the decision of 2026-12-20 (docs/decisions.md) is that every database answers in the language its vendor recommends for the model. TimescaleDB had the lane's common text, a bucket of `time - time % width` and a self-join for the last point. It now has two forms for each query type except the two high-CPU ones (whose TSBS statement is the common text):

1. **The statements TSBS writes for TimescaleDB** (`cmd/tsbs_generate_queries/databases/timescaledb/devops.go`, the variant with the tags in the `cpu` table): `time_bucket` for every bucket (the integer form, `time_bucket(60::bigint, "time")`, because `time` is the epoch second here and TSBS has a timestamp), the `cpu_avg` common table expression for the double group-by, and `SELECT DISTINCT ON (hostname) ... ORDER BY hostname, "time" DESC` for the last point. Where TSBS writes `SELECT *`, the select list is the lane's columns, so that every engine's answer has the same shape.
2. **The common text of the lane**, as before.

The first form that gives the oracle's answer is the one timed: the first is `answered`, the second `rewrite`. The other engines of the lane keep the common text, and the SQL of sections 3 and 4 above is read with this exception.

Why: TimescaleDB's own text lets its planner use the extension (the vendor documents SkipScan for `DISTINCT ON`); whether it is faster is for the measurement to show.

What stays: the data, the 15 query types and their oracle, the cells, the classes, and the memory rule (PostgreSQL's 25 and 75 percent, which TimescaleDB already had).

## Amendment of 2026-12-22: wrong answers, runs over the limit, check cells, helper containers and foreign load in the parallel pass (Refs #878; added before any timed run of the next pass)

What changed:

- A run whose answer is wrong is invalid for its own reason (`wrong answer`), and the cold answer and every timed repetition are checked, not the last repetition alone. The cell stops after 3 such runs and is in the result with the outcome `wrong` and no figure.
- A run over its time limit, not finished, or out of memory at the cell's full cap is a finished run, and the FIRST such run settles the cell (a hopeless cell would cost hours three times): no further run of the cell starts, in the pass or in a restart. A wrong answer is different: the cell stops after three of them. The result lists every scheduled cell with its outcome and the number of its runs per outcome. When one of the runs that are used (the first 3, or 5) is such a run, the cell shows that outcome and no figure, and the 3-or-5 spread rule does not apply to it. A cell the pass does not run (`cannot express`, `not run`) gets its row from the pass itself.
- A run that ends for memory below the cell's full cap is not one of the cell's own invalid runs: the cell is queued again at the full cap, for every engine alike. An end at the full cap is the outcome `out of memory`.
- A run whose own row says `valid: false` (a failed cache drop) is invalid for the reason the row gives.
- The `strict` check cell is a cell of the pass, like the others. Where this registration said it runs solo, n=3, and is never in the parallel pass, the owner's decision of 2026-12-22 replaces it: the kit has no solo step, so a check cell that is not in the pass never runs.
- The helper containers of the harness (the copy of a volume, the page-cache drop, a `chown`) run on the cell's own cpus with the cell's CPU quota. The foreign load of a run is read over its timed part, not over the whole run. The threshold is one for every lane: 0.5 busy core outside the cpus of the pass. (Where this registration said 0.5 core, nothing changes for it.)

Why: the first pass on this machinery has not run, and an audit (#878) found that a wrong answer was averaged into a figure with no mark, a cell over its limit vanished from the result, a cell with one slow run got a figure from its two fast runs, a failed cache drop was stored as valid, the check cells never ran, and the load of the harness's own helper containers could void the cell they served. A memory limit that is 1.2 times one calibration peak is a guess, so three kills by it must not remove a cell.

What stays: the registered cells, queries, repetitions, the 3-or-5 rule for cells that all answered, the throttle bound, and the published 26.12 rows and their data files.

### Amendment of 2026-12-22: calibration, restart and provenance (Refs #878)

This lane follows the amendment of the same date in `experiments/table_lanes/PREREG-pass-3.md`: one calibration queue over all lanes with the largest limits first, peaks written as each run ends, calibration wall times read by `plan`, a restart that repeats no finished run, and rows that carry the harness commit, the engine version and the image (a mix is refused).

## Amendment of 2026-12-22: memory, disk, and CPU numbers that mean the same for every kind of database (Refs #901; added before any timed run of the next pass)

A row carries two memory figures, read inside the cell process once per second from `memory.stat` of the client scope and of every container of the cell, added at the same tick (`experiments/memory_peak.py`, `Meter`): `mem_owned_mib`, the peak of anonymous plus shared memory (heaps, buffers, `shared_buffers`), and `mem_file_mib`, the peak of the file cache (mapped and read files), never added to the first. A Java heap counts as the memory the JVM touched, not the live size; a mapped file counts as file. The peaks start after the harness's own work (the copy of the store, its hashes, the start of the engine), and the last sample is taken before the engine closes. The limits and the queue still use the cgroup peak with the cache (`cgroup_peak_mib`, what the kernel enforces); it is not called memory on a page. The heap or buffer-pool setting stays in `settings`, with the rule that chose it. `min_limit_mib` is the learned peak the cell's limit came from. Disk is one number, `store_bytes`: the blocks allocated after a clean close of the build, by one helper for files and for container volumes (`store_apparent_bytes` keeps the length where an engine had one). CPU is `cpu_window_s` (client plus server over the timed parts only, marked right outside the timed loops), `cores_used` and `cpu_ms_per_op` per timed operation; a lane with no clean timed loop (key-value, lifecycle, the ingest cells) prints none; `cpu_s` and `server_cpu_s` remain whole-run covariates. Where this file promised other memory, disk, or CPU figures, only the above are measured.

## Amendment of 2026-12-22: the next readings are added in small transactions, the cell `append` (Refs #908, #794; added before any timed run of it)

This replaces two sentences: "The transactional write path is not a second load here: the lane has no insert query of TSBS to time." (section 3) and "the load is the one write cell" (section 5). The lane has a second write cell, `append`, with lane id `time_series_write`, because new measurements arrive all the time in small batches and the bulk load says nothing about that.

- **Data.** `append/` of the data root holds the next 1,020 time steps after the loaded day: the same generator, seed, and command line run for a longer period. The data step checks line by line that the longer run starts with the loaded file, and stops if it does not (checked for the pinned `tsbs_generate_data` at scale 100 on 2026-12-22). The file is in `inputs.json` with its size and SHA-256 and is the same for every engine. The loaded data, the bindings, and the expected answers do not change.
- **One operation** is one transaction with the readings of all hosts at one time step, for the nine measurements. One client. 20 steps of warm-up are not timed; then at most 1,000 steps or 120 s. The number of steps is the same at the small and the large size, and one step holds all hosts of that size, so a step gets bigger with the data, as in real use.
- **Store and class.** A fresh copy of the loaded store, like the other write cells, with the lane's tables and indexes. Class `bounded` only; no `strict` twin, because the load has one. Compaction and compression stay at the engine's defaults.
- **Row.** Median (the decision metric), 95th, and 99th percentile of one step, and points per second beside them, so that sizes can be read together.
- **Check, after the clock.** The row count of every table, and the newest point of each host in every table equals the last one added, compared by value. A failed check is `wrong` and the row carries no time.
- **Engines.** The ten of the pass (`TS_BACKENDS`); no other class is scheduled for the cell. Each uses the form its vendor documents for steady small writes:

| Engine | Form of one step |
|---|---|
| SQLite, HumemDB | one transaction, `executemany` INSERT per table |
| TimescaleDB | one transaction, one multi-row INSERT per table |
| ArangoDB | one stream transaction, the multi-document API per collection |
| SurrealDB (embedded and server) | one `BEGIN .. COMMIT` request, `INSERT INTO t $docs RETURN NONE` per table |
| ArcadeDB embedded (both builds) | `append_samples` on the async executor per measurement, then `wait_completion()` |
| ArcadeDB server (both builds) | one InfluxDB line protocol request |

ArcadeDB commits a time series append as it is appended, never as part of an enclosing transaction (its TIMESERIES documentation, "Appends and Transactions"), so a step is not atomic there; its rows say `append_atomic: false`.

## Amendment of 2026-12-23: a calibration run that ended censored is finished (Refs #794; added before any timed run of the next pass)

A calibration run that ended with a censored outcome (over a limit, not finished, or out of memory at the lane cap) is a finished calibration, not a missing one, in every lane. Its saved peak is the memory it used; for a run out of memory at the cap, and for a run at the cap whose memory was not read (a served engine whose server went before its peak was read), it is the cap. `peaks_censored.json`, beside `peaks.json`, names the cell and the outcome. The cell is queued, its first timed run settles it (a `not finished` run too, as the amendment of 2026-12-22 says), and the result shows the outcome. A run that failed for another reason (a crash, a wrong answer, a setting that differs, foreign load) gives no peak, and `calibrate` stops and lists the cell, as before.

Since 2027-01-01 ([#794](https://github.com/humemai/mmdbbench/issues/794)), foreign load (CPU or container) never voids a calibration run, which only measures a memory peak: it is recorded in `foreign_load`. Timed runs are voided for it as before.

Why: a cell that is always over its limit stopped the calibration of the whole pass, and leaving it out by hand showed it as `not run`.

## Amendment of 2026-12-23: every untimed step that starts a database runs under the memory cap of a timed cell (Refs #794; added before any timed run of the next pass)

Each untimed step that starts a database (load with its index build, qualify, capabilities, integrity, durability, readback, txncheck, sync-check, sample-check, t02-apart) runs under one memory limit, the cap of a timed cell of the lane, the same figure for a served engine's container and for an embedded engine's process (a cgroup scope of the step, no swap, enforced by the kernel), so the heaps and caches derived from that figure are those of a timed cell; one of these steps killed at the limit is `out of memory`, and where no scope can be created the record of the step says that no limit was enforced. `check-data` and `prepare` start no database and have no limit.

## Amendment of 2026-12-23: a served engine cannot swap, as an embedded engine cannot (Refs #957, #794; added before any timed run of the next pass)

Every container of a served engine, in a timed cell and in an untimed step, has `--memory-swap` equal to `--memory`, the rule of the embedded engine's cgroup scope (`MemorySwapMax=0`), where before many could use as much swap again as memory on a host with swap; a server over its limit now ends `out of memory` where it could have swapped, and a row that records the server's memory records the swap limit in force as `server_swap_max_bytes` (bytes, -1 for no limit), the record of a load as `load_server_swap_max_bytes`.

## Amendment of 2026-12-24: the databases, versions, cores, and runs of the next small pass (Refs #794, #975; added before any timed run of the next pass)

Where an earlier section says otherwise, it describes an earlier pass.

- **Databases.** ArcadeDB 26.12.1 (Python wheels 26.12.1.post1) in four versions, ArangoDB 3.12.15, SurrealDB server 4.1.5 and embedded (Python SDK 3.0.0), and HumemDB 0.8.1. References: SQLite 3.55.0 and TimescaleDB 2.32.3 on PostgreSQL 18.7. No other class named above has a timed cell. DuckDB is still loaded and queried once, untimed, because the expected answers are those that SQLite and DuckDB agree on.
- **Cores.** No run is pinned to cores of its own. Every run is placed on all performance cores, with a CPU quota (with a period of 10 milliseconds): 2 CPUs for a one-client cell (six side by side on the benchmark host). This replaces the pinned workers and cpusets named above.
- **Runs.** One mixed pass over all lanes, permuted, with no solo pass. A cell gets 3 valid runs, or 5 when the first 3 differ by more than 5 percent. The figure of a cell is the median of those runs, printed with the smallest and the largest one. The run counts per side named above (5 or 20) are not used.
- **Comparing two figures.** Rule B1 of `docs/preregistration-draft.md`: the ranges do not overlap and the ratio is at least 1.3. The shared rules are in `docs/methodology.md`.

## Amendment of 2026-12-26: DuckDB has timed cells (Refs #794; added before any timed run of the next pass)

What changed: DuckDB 2.0.1 joins the timed engines as a reference, beside SQLite and TimescaleDB. It runs the cells of every other engine: the 15 query types, `bulk-load`, and `append`. Schema, indexes, query text, and bulk path (`COPY` from a CSV file written before the clock) are those it used for the answer check. One `append` step is one transaction with one multi-row INSERT per table, the form its guide on inserts asks for. It syncs at every commit. Its setting that skips the sync, `fsync_mode=NONE`, may corrupt the file after a crash of the system (its own description), so it is not used, and its write cells are flagged `stricter` and it has no `strict` check cell.

The load: one `COPY` per table, each its own commit. The sentence "the load itself commits once at its end" (section 3) holds for SQLite and HumemDB only. The other engines commit as their documented bulk form does, which `ingest_path` names, and the note on the row now says so. This replaces "`duckdb` keeps one job" in the amendment of 2026-12-18 and the sentence on DuckDB in the amendment of 2026-12-24.

Why: HumemDB contains SQLite and DuckDB and chooses between them for each read, so both are shown beside it at the versions it contains.

What stays: every other engine, the data, the bindings, the expected answers, and the two engines that must agree on them.

## Amendment of 2026-12-27 for the EX63 small pass (Refs #794, #1063, #1064, #1066)

For run 26.12.1, this amendment replaces the earlier client and worker counts before calibration and timing. Each test uses one client, whether the database runs in the client process or on a server. Up to four tests share the eight performance cores. Each client has a CPU quota of two cores. An embedded engine shares that allowance. A separate database server gets its own two-core allowance. The [run kit](../../research/studies/small-pass-20261227/README.txt) specifies the memory limits and the thread checks.

Before timing, [#1081](https://github.com/humemai/mmdbbench/issues/1081) supersedes all earlier repetition counts and spread triggers for this pass. Each cell and its A/A copy independently target three valid runs. Replace attempts invalidated by documented interference. Keep valid variability and report the median and range. Existing correctness and failure rules still apply.

For new runs, [#1104](https://github.com/humemai/mmdbbench/issues/1104) supersedes the earlier HumemDB pin with 0.10.0. The [registered 0.8.1 study](../../research/studies/small-pass-20261227/README.txt) retains its original inputs. Qualify the new release separately before timing.

For new runs, [#1102](https://github.com/humemai/mmdbbench/issues/1102) moves the HumemDB pin to 0.11.0, with vector indexes at 8 bits per dimension. Qualify the new release before timing.

## Amendment of 2026-12-28 for new runs

For new measurements, the [JVM heap policy](../../docs/methodology.md#jvm-heap-policy-for-new-runs) sets `-Xmx` to half the nominal per-cell budget rounded down to whole MiB, capped at 26 GiB. ArcadeDB uses this ceiling in embedded and served deployments, including the native builds for parity. The harness leaves `-Xms` unset. Earlier measurements retain their original settings. All other protocol settings stay in force.

## Amendment of 2026-12-31: Redis inside the test's one container (Refs #1112; added before any timed run that uses it)

The Redis server runs in one container with the harness, with one budget: a child of the driver in the pinned Redis image. A store is a directory in the work folder, saved by a clean stop after the load, copied and dropped from the page cache for each run, instead of a Docker volume; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak is the container's (`cgroup_peak_mib`), and CPU time and disk bytes are read from its cgroup.

## Amendment of 2027-01-01: the append phase ends after 60 s (before any timed run that uses it)

The timed part of the cell `append` ends after 60 s (before: 120 s) or 1,000 steps, whichever comes first.

## Amendment of 2027-01-01: MongoDB inside the test's one container (Refs #1112; added before any timed run that uses it)

`mongod` runs in one container with the harness, with one memory and CPU budget: a child of the driver in the pinned image, listening on the same port, with the version, server flags, write concern, journal commit interval and WiredTiger cache of the registration, and `mongoimport` runs beside it in the same container. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The container has the host's cgroup namespace, where `mongod` reads no memory limit, so the harness sets the defaults that `mongod` derives from memory to what they were under the server's own limit (`table_lanes/mongo_server.py`): `internalQueryMaxMemoryUsageBytesPerOperation`, `tcmallocMaxPerCPUCacheSize`, `planCacheSize` (given in MB, not as 5 percent), `spillWiredTigerCacheSizeMaxMB`, `maxIteratorsMemoryUsagePercentage`, and `queryMemoryLoadSheddingHighMarkPercent`. The last is a whole percentage of the host's memory, so its mark differs from the earlier one by up to half a percent of the host's memory. `hostInfo` reports the host's memory.

## Amendment of 2027-01-01: the SurrealDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

`surreal start` runs in one container with the harness, with one memory and CPU budget: a child of the driver in the pinned image, listening on the same port, with the version, server flags, RocksDB path `sync` option and `SURREAL_MEMORY_LIMIT` of the registration, now as the caller's user. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The server sizes its block cache and value log files from the memory limit of the container, which is now the test's limit: on 4.1.5 they are the same with the host's cgroup namespace as with one of the server's own (measured at 2 and 8 GiB).

## Amendment of 2027-01-01: the ArcadeDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

Both ArcadeDB server builds run in one container with the harness, with one memory and CPU budget: a child of the driver, listening on the same port, with the release, `bin/server.sh` and `JAVA_OPTS` or the native executable and its arguments, heap, query limits and `txWalFlush` of the registration, now as the caller's user. The container is the pinned server image with the glibc runtime of the harness's Python copied in (`experiments/Dockerfile.glibc`); the server's files are unchanged and it does not load those libraries. Two options name folders and nothing else: `arcadedb.server.databaseDirectory` (the data directory of the run) and `user.home` (the server's working folder, which holds a copy of the image's `config`). A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The heap, the page cache, the CPU count and the JVM's final flags are those of the server's own container (on 26.12.1, both builds, at 2 and 8 GiB; only the JVM's `SharedBaseAddress` differed).

## Amendment of 2027-01-01: the ArangoDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

The ArangoDB server runs in one container with the harness, with one memory and CPU budget: a child of the driver, started by the pinned image's own entry point, with the release, the flags, the memory and core settings (`ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY`, `ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES`, `OMP_NUM_THREADS`, the thread pool flags), and the durability settings of the registration, now as the caller's user. The container is that image with the glibc runtime of the harness's Python copied in (`experiments/Dockerfile.glibc`); the server's files are unchanged and it does not load those libraries. An empty data directory gets its root user from the image's own initializer, as the entry point does, and the entry point's temporary server is not started. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The 477 options of `/_admin/options` are those of the server's own container at 2 and 8 GiB with 2 cores; only the two folder paths differed.

## Amendment of 2027-01-01: the TimescaleDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

TimescaleDB runs in one container with the harness, with one memory and CPU budget: a child of the driver, started by the pinned image's own entry point, with the release, the server flags, `/dev/shm` of 1 GiB and the durability settings of the registration, now as the caller's user and listening on the loopback address. The container is that image with the glibc runtime of the harness's Python copied in (`experiments/Dockerfile.glibc`); the server's files are unchanged and it does not load those libraries. The image's first start runs `timescaledb-tune`, which looks for the memory limit at the root of the cgroup tree and finds none in the shared container, so it is told the limit the server's own container had (`TS_TUNE_MEMORY`). With it, the 505 settings of `pg_settings` at 2 and 8 GiB with 2 cores are those of the server's own container, except the paths of the data directory and the listen address. A store is a directory in the work folder instead of a Docker volume, copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag.

## Amendment of 2027-01-01: the queries and the append also run with 1, 2, and 4 clients (Refs #1065; added before any timed run of the next pass)

Each of the 15 queries and the cell `append` also runs with 1, 2, and 4 clients (`lastpoint.1clients`, `append.4clients`, and so on). The cells without a client count stay as registered, and the load runs with no client count. The figure of a cell with a client count is its throughput.

A query cell has a warm-up of at least 10 s and a measured window of 60 s. Its bindings are dealt to the clients in turn, and a query with fewer bindings than clients repeats them. Every distinct answer is checked against the expected answer.

The append steps are dealt to the clients in turn, so each step is added exactly once and commits can finish out of time order. The warm-up is the same `append_warm` steps as with no client count, not a time. The timed part ends after 60 s or when the 1,000 steps are used up, whichever comes first, as the key-value test's fixed trace does. A step refused as a write conflict is sent again, up to 200 times. An ArcadeDB step is not one transaction, so it is never sent again. The state check is the registered one: the count of every table and the newest point of every host.

A served database is reached by one process per client, each with its own connection. Embedded ArcadeDB and embedded SurrealDB are open in one process, so their clients are threads. DuckDB reads with one process per client and appends with one thread and cursor per client. SQLite and embedded HumemDB take one process per client.

## Amendment of 2027-01-01: the HumemDB server joins the roster (Refs #1102; added before any timed run of the next pass)

`humemdb_server`, the HumemDB server, joins the roster of this lane (`small_pass.ROSTER`) right after HumemDB embedded, so the next pass runs it and shows it in a row of its own. It runs the cells of the embedded `humemdb` class. The client and the server are in the test's one container with one memory and CPU budget. The cells are added before any timed row of theirs. The sealed kit `small-pass-20261227` keeps its registered engines and does not run it.
