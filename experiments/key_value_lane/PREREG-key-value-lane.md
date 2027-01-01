# Pre-registration: the key-value lane, small size, solo and parallel

Status: written before the first run of the harness and before any timed row. Refs #118 (design, section 3.9 of `docs/next-design.md`, with 3.0 for the durability class and the load path, 6.1 for the roster and 6.6 for the durability settings), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the document lanes' registration (`experiments/document_lanes/PREREG-document-lanes.md`) and through it the table lanes' (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

The values that the design left open were decided on 2026-12-07 and are listed in section 11. They are parameters of the code, and the registration freezes them: a later change is a dated entry in `docs/decisions.md`.

## 1. Question

For each cell of the key-value lane (YCSB workloads A to F at a registered client count, in the durability class `bounded` where the workload writes, and once more at `strict` in a check cell): what is its latency and throughput when it runs alone, and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass? Engines are compared inside the lane and only in the lane's own table. In-process and served engines are separate deployment classes and are never merged (design 3.9). No figure of this study ranks the key-value lane against another lane, and none predicts a production cache (design 3.9, "Evidence").

## 2. Data

- YCSB release 0.17.0, workloads A to F with their mixes and distributions unchanged (design 3.9). 1,000,000 records at the CoreWorkload defaults: 10 fields of 100 bytes each, constant length, keys `user<hash>` with `insertorder=hashed` (the FNV-1a hash of the record number, as `Utils.fnvhash64`), field names `field0` to `field9`, `zeropadding=1`. The loader generates the records at run time, so there are no data files. The large size (the draft proposes 10,000,000 records) is not part of this study.
- Seed. YCSB 0.17.0 has no seed property: its generators use `ThreadLocalRandom`, so two YCSB runs do not repeat. This study records the request stream once and every engine replays that file (design 3.9, "Seed"). `make-inputs` writes one trace file per workload (`traces/A.kvt.gz` to `F.kvt.gz`) and `inputs.json` with the bytes and SHA-256 of each file. The generators follow the 0.17.0 sources (`CoreWorkload`, `ScrambledZipfianGenerator`, `ZipfianGenerator`, `SkewedLatestGenerator`, `AcknowledgedCounterGenerator`, `Utils.fnvhash64`), including the precomputed zeta of the scrambled Zipfian generator and the key range `insertstart + insertcount + expectednewkeys` of its constructor. The random draws come from the Python `random.Random` seeded with `20261203/<workload>`, so a trace is not byte equal to the stream of a YCSB run. The trace file is the artifact: its SHA-256 is recorded in `inputs.json` and in `params.json` before the first timed row, and a seed alone is not trusted to give the same file in another library version.
- A trace holds the warm-up and the timed operations, in order. The first 10 percent of the number of operations (at least 1) run untimed, as in the table lanes. The proportion of inserts that sizes the Zipfian key range (`expectednewkeys`) is taken from the whole trace length.
- Key names, field values and the check of a value are the data-integrity rules of YCSB (`dataintegrity=true`, section 9). `check-data` verifies the data root before any `prepare`, `load` or run; a difference stops the study before a row exists. `prepare` reads every trace back, checks it against the manifest and writes `params.json`: the trace hashes, the operation counts and the digest the loaded table must have (section 10).
- Operations on a key that was inserted in the same trace wait until that insert is acknowledged (the rule of `AcknowledgedCounterGenerator`), outside the clock, so a read of the latest keys never asks for a record that has not been written yet.
- The synthetic profiles `smoke` and `micro` exist for the tests and the smoke only. A row of them is never data of the study.

## 3. Engines and settings

Same tuning rules for every engine, fixed here:

| Engine | Stores records as | Class | Settings |
|---|---|---|---|
| SQLite (the stock `sqlite3` of the Python build) | one table `usertable(ycsb_key TEXT PRIMARY KEY, field0 ... field9 TEXT)`, the layout of the YCSB JDBC binding | in-process | WAL; `bounded`: `synchronous=NORMAL`, `strict` (check cell): `synchronous=FULL`, set explicitly by each client on its own connection and read back; autocommit |
| DuckDB 2.0.1 (when the package is installed) | the same table | in-process | `memory_limit` 80 percent of the cell's budget; fsync at commit, not configurable, so it is flagged `stricter` (strict by construction; design 3.0, 6.6) and has the `bounded` cells only; one cursor per client |
| HumemDB 0.8.1 (when the package is installed) | the same table, `WITHOUT ROWID`, through `humemdb.connect(path)` | in-process | `bounded`: `durability="relaxed"`, `strict`: `durability="strict"` (the library default); read back with `PRAGMA journal_mode` and `PRAGMA synchronous` (`wal`, NORMAL or FULL) on the connection that commits; one connection per client, the same SQL as SQLite. Its loss window is that of SQLite's WAL mode and is not read by the durability audit |
| Redis (an adapter; the server is the pinned image, 8.12.2 by digest, in a container of its own per run with the run's cpuset and memory and a private port, removed at close; `KV_REDIS_URL` names a server started by hand instead; skipped when neither docker with the image nor a server at that URL is there) | a hash per record and a sorted set of the keys with all scores 0, so that `ZRANGEBYLEX` is the ordered range read | served | `bounded`: `appendonly yes` with `appendfsync everysec`, `strict`: `appendfsync always` (design 6.6), set explicitly with `CONFIG SET` and read back (its default, `appendonly no` with RDB snapshots, is not timed); every run starts from a server emptied and loaded again inside `open`, outside the clock |
| ArcadeDB, embedded, two builds: `arcadedb` (native) and `arcadedb_jvm` (`arcadedb-jvm`), 26.12.1 | a document type `usertable` with a UNIQUE index on `ycsb_key` and ten string properties; SQL (`UPDATE ... WHERE ycsb_key = ?`, `INSERT`, `SELECT ... ORDER BY ycsb_key LIMIT`), gets by `lookup_by_key` with the SQL select as the second form; ArcadeDB's Redis `SET` and `GET` are memory only and are not the client path | in-process | `bounded`: `arcadedb.txWalFlush=0`, `strict`: `arcadedb.txWalFlush=1`, passed at process start (`ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, through the harness's `jvm_args`) and read back from the open database with `SELECT settings FROM schema:database`; where the open database does not show the class (it keeps the value it was loaded under), the harness runs `ALTER DATABASE`, closes and reopens it, reads back again, and the row says which (`durability_applied_by`); a read-back is never taken as proof, the sync count is (below). The clients are threads of one process (one process per database directory), so these are row sets of their own, never merged with the process-mode rows; a write that meets a concurrent change of the same record is retried, as the engine advises |
| ArcadeDB server (`arcadedb_server`), the image pinned by digest (`KV_ARCADEDB_IMAGE`) | the same document type, SQL over HTTP, one command one transaction | served | `bounded`: `-Darcadedb.txWalFlush=0`, `strict`: `-Darcadedb.txWalFlush=1`, in `JAVA_OPTS` of the container started for the run on a clone of the loaded volume, read back through the same `SELECT`, with the same close and open of the database where it does not show the class; one container per run |

- The durability class (`bounded`, and `strict` in the check cell only) and the read-back of every setting are those of the table lanes (`PREREG.md` section 3) and of design 6.6: each engine is configured to its `bounded` setting explicitly, never left at its default. Durability class: the next run's class is `bounded`, with a small `strict` check cell per write lane (design 3.0 and 6.6, #353, #354); where this file and the design differ, the design wins and this file is edited first. Every row carries `durability_class`, `durability_setting`, `durability_readback`, `loss_window` and `window_within_1s` (the 6.6 text of the engine, compared with the page by a test, or the engine's own entry for HumemDB), and `class_flag` where it applies; the page builds "Durability as configured" from them. A read-back that differs makes the cell `not run`. This study does not kill a process (that is the lifecycle lane).
- Indexes: each engine gets the index its own vendor documents for the registered access, created at the load, and publishes it (`index_plan()` and the load record). The only access paths are the key and, for workload E, the key order. No index is added or removed after results are seen. This is the rule of the design (3.0) and of #239.
- PostgreSQL runs as a container with the keyed table of the JDBC binding (`COLLATE "C"` key, `synchronous_commit` of the class as a server flag, read back by the engine and by every client). MongoDB runs as a standalone `mongod` container with the key as `_id`, the write concern of the class on the collection handle and the journal interval of design 6.6. SurrealDB runs as a container with the key as the record id of a schemaless table, and `sync` of its RocksDB path as the class. ArangoDB runs as a container with the key as `_key` of a collection, and the `waitForSync` property of the collection as the class (`rocksdb.sync-interval` at its default, read back). CrateDB runs as a container with the key as the primary key of a table, and `translog.durability` of the table as the class; its range read is a search that sees only what a refresh has made visible, so the insert is followed by `REFRESH TABLE` inside its clock (the documented way to make a record visible to a search), while a read or an update by key is realtime. Engines of the design's roster (6.1) that this harness does not run have classes that are stubs: every one of their cells is a row with outcome `not run` and the reason (none at present). Their cells are never filled in from documentation by this harness. An engine whose package or server is missing in the environment gets the same rows with that reason.
- The check of the class is a count of `fsync`, `fdatasync` and `msync` calls against commits in a short untimed pass of single-record updates (design 3.0): `key_value_cli.py sync-check`, which runs the program under `strace`, takes off the calls of opening the engine, and judges the rest: at `bounded` well under one call per commit (limit 0.25), at `strict` at least one, or fewer only when the row shows a group commit. It covers the in-process engines. The served engines (Redis, the ArcadeDB server) are checked by their read-back only, because the command does not attach the tracer to a server process; their rows say so.

## 4. Forms and outcomes

Every (engine, workload) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- A session has the five operations of YCSB: read, update, insert, scan and read-modify-write (a read, then an update of one field, two calls with no transaction around them, as `doTransactionReadModifyWrite`). Each engine lists its forms of an operation in a fixed order (`FORMS` in `key_value_engines.py`; the first is the engine's own native form, a later one is a named rewrite). `qualify` runs once, untimed, on records outside the timed trace, and the first form with a right answer wins and is named in the row. A later form is outcome `rewrite`.
- A workload is answered only if every operation of its mix has a form. An engine with no ordered range read gets `cannot express` for workload E, with what was tried (design 3.9, "Cannot run"). A syntax or unsupported-feature error from every form is `cannot express`; a form that ran and returned a different answer is `wrong`; any other error is `error`.
- The choice of forms is written to `forms_<engine>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- The statements and errors of every engine that shows a gap or an unfavourable figure are published with its figures (design 3.0, "What is published with a result"). *Changed 2026-12-24 ([#794](https://github.com/humemai/mmdbbench/issues/794)).*

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`, and the workload part carries the client count: `A.8clients` is workload A with 8 clients. The lane is `key_value`. Workload C only reads and has no durability class (`-`); the other five write and run in the one class, `bounded`, and workload A also runs once at `strict` (the check cell: `A` at the smallest client count, solo, n=3, not part of the parallel pass, named `engine/key_value/ycsb_small/A.1clients@strict` beside its `@bounded` twin; an engine flagged `stricter` has only the `bounded` cells). The mixes and distributions are those of the design table (`key_value_cells.CELLS` and `key_value_data.WORKLOADS` hold them; a test compares them with the page).

| cell | mix | distribution | operations per run | answer check |
|---|---|---|---|---|
| A | read 0.5, update 0.5 | zipfian | 1,000,000 | every read passes the integrity check; the table at the end is right |
| B | read 0.95, update 0.05 | zipfian | 1,000,000 | the same |
| C | read 1 | zipfian | 1,000,000 | every read passes the integrity check |
| D | read 0.95, insert 0.05 | latest | 1,000,000 | the same; the count is the loaded plus the inserted |
| E | scan 0.95, insert 0.05, scans of up to 100 records, uniform length | zipfian | 1,000,000 | every scan returns the right keys in key order and every record passes the integrity check; the table at the end is right |
| F | read 0.5, read-modify-write 0.5 | zipfian | 1,000,000 | the same as A |

- Operations per run is `operationcount`, the figure of this page's proposal (the stock workload files say 1,000); the warm-up comes in addition (section 2).
- Each cell runs on a fresh copy of the stored load, so no cell depends on the cells run before it. The design says the workloads run in the order A, B, C, F, D, E on one load, so that the inserts of D and E come last (the order of the YCSB wiki, to verify before the run). Here that order is the order of the cell list and of the solo pass, and the state is not carried from one cell to the next; see section 11.
- A scan reads the first N records whose key is at or above the start key, in the byte order of the key text, the order of the `user<hash>` strings (not the order of the record numbers).
- The answer of a write is the state: after the clock stops, the whole table is read back, the touched and sampled records are checked and the count is compared (design 3.9, "Answers").
- Clients: the registered counts are 1, 8 and 32 (decided 2026-12-07, the answer to design 8.2, question 2: 1 is the serial baseline, 8 and 32 are the two higher steps, the values of `CLIENT_COUNTS` in `key_value_cells.py`). The client mode is processes (decided; design 8.2, question 2): a client is a process started with the `spawn` method, with its own engine session (its own connection or socket), its own slice of the replayed trace (position i goes to client i modulo the count, in trace order), a start barrier after the sessions are open and a second barrier between the warm-up and the timed phase. The same mode runs the count of 1, so the counts differ in nothing else. A client keeps its latencies in its own array and the answers it got, and sends them to the run after the clock has stopped; the run merges the arrays and checks the answers (section 9) from what each client held. Threads are an opt-in (`--client-mode threads` or `KV_CLIENT_MODE=threads`) and are not used for registered numbers: with threads the harness holds the GIL between calls, so in a smoke on a tiny table (never a result) the throughput of SQLite fell sharply from 1 to 8 clients even on the read-only workload C, which is the hand-over of the GIL and not the engine. An engine that lets one process write to its store (DuckDB) cannot run several writing clients as processes: those cells end `cannot express` with that reason, and the read-only workload C runs with processes that open the file read-only. DuckDB also has a separate row set, `duckdb_threads` (decided), in which the clients are threads of one process, each with its own cursor of one database instance: that is how DuckDB is used in process, and DuckDB releases the GIL while a statement runs. Its rows carry `client_mode` threads and its own backend name, so they are never merged with the process-mode rows of `duckdb` and never ranked against them or against another engine's process-mode rows. The two row sets are listed apart:

| row set | backend | client mode | cells | compared with |
|---|---|---|---|---|
| registered | every engine except the embedded ArcadeDB builds, `duckdb` included | processes | every workload at every client count; DuckDB writing cells at 8 and 32 clients are `cannot express` (one writer process per file) | other engines in this row set |
| DuckDB threads | `duckdb_threads` | threads | every workload at every client count, writing cells included | itself (its own solo and parallel passes), nothing else |
| ArcadeDB embedded | `arcadedb`, `arcadedb_jvm` | threads | every workload at every client count, writing cells included | itself (each build its own solo and parallel passes), nothing else |

## 6. What one run measures

A run is one fresh process (for a served engine one fresh server state), pinned by `taskset` to its cpus, as in the table lanes.

- Clock: the call in to the answer as Python values, for every operation, one `perf_counter` pair. Open, connect, the building of a payload and the wait for an insert are outside the clock; the checks run after the clock has stopped, from the answers that each client held. A read-modify-write is timed as one operation, from the first call to the end of the second.
- Latency: the median, p95 and p99 over all timed operations, and the same per operation type (`per_op`). Throughput: timed operations over the longest active time of a client, where a client's active time is its span minus the time it spent outside the clock (payloads and waiting). Warm-up operations and timed operations are two phases with a barrier between them.
- Decision metrics: `median_ms` and `ops_per_s`, as the OLTP cells of the other lanes.
- A run has no cold execution and no cap per query. The cap of 300 s of the table lanes applies to one operation through the watchdog of the shared envelope.
- Covariates, the host-state record, foreign CPU and the `foreign_top` names are those of the table lanes. The row also carries the client count, the form, the load path of the store (`ingest_path`), the class flag (`stricter`) where it applies, and the hash of the trace.

## 7. Solo pass

n=5 data runs per cell on the solo cpus, repetition-major, engine order shuffled per repetition (seed 20261203), invalid runs topped up at most twice. Cells without a form are written as rows with their outcome and error.

## 8. Parallel pass

The pass is the table lanes' third pass, run by the same code (`table_driver`, `table_core`, `table_analyze`) with the lane name set to `kv`:

- Two slots of 6 cpus, five neighbour classes (memory, disk, compute, heat, light) assigned from the solo runs, Latin squares of five rounds, anchors in every round, drift checks at the start and the end, fillers, the filler gap gate of 15 ms after round 1.
- n per side: 20 (four squares) for every cell, decided by the interval, as the table lanes' registration for OLTP cells. The design page says n=5; see section 11.
- Constants: `W=3`, cap 300 s, `K_BOUND` 3.2, bound floor 0.03, NOT-DECIDABLE limit 0.10, `AA_BAND` 0.03, 10000 bootstrap resamples, seed 20261203, validity rules of section 10 of the table lanes' `PREREG.md` (90 percent presence, foreign CPU 0.5 core).
- Baseline: the cell alone on the same 6 cpus (anchor). The solo column (12 cpus) is reported and carries no verdict. A cell with several clients on 6 cpus is a narrower layout than the same cell alone on 12; the narrower cpu set is part of what is measured, as the design says.
- The A/A control that gates the pass is the anchors' later half over earlier half, pooled over all cells and over the lane's cells (`PREREG-pass-3.md` section 4). An unclean control marks every verdict `aa_unclean`; verdicts are not adjusted. The start and end checks are reported and do not gate.
- Verdicts, the class rule and the rule that a cell may run beside another only if its verdict is PASS and its class is not FAIL are those of `PREREG.md` section 9 and `PREREG-pass-2.md` sections 3 and 6.

## 9. Answers (design 3.9, "Answers")

Applied by the harness before any timing (at `qualify` and at `load`) and again from every timed run's own answers, outside the clock. The rule is YCSB's `dataintegrity=true`: every returned field is checked against the generator's template, and it needs constant field length, which the defaults give.

- The template of version 0 is `buildDeterministicValue` of 0.17.0: `<key>:<field>`, then `:<String.hashCode of the text so far>` appended until 100 characters, then cut. The code reproduces it, and a test compares keys and values with the output of the JDK on a line-by-line Java transcription of `Utils.fnvhash64` and `buildDeterministicValue` from the 0.17.0 sources. The YCSB jar itself was not run (to verify before the run: the same comparison against the released classes).
- One addition, and it is the only one: YCSB writes the same template on an update, so an update that was lost cannot be seen. Here an update writes version n, the template over the prefix `<key>:<field>:s<seed>v<n>`, where n is the position of the operation in the trace plus one. A value is a function of the seed, the key, the field and the version. A read must return a field that equals the template of the version it claims; a single client must also find exactly the version of the last write before that read, and several clients must find a version that the trace wrote to that field or the load value.
- At the end of a run the whole table is read in key order: the count is the loaded plus the inserted records, every inserted record and a seeded sample of 20,000 loaded records are checked in full, and every field that the trace wrote holds a version the trace wrote to it (exactly the last one for a single client; with several clients the order of two writes to one field is not fixed by the trace, so any written version is accepted, and a lost write is seen only when it is the only one to that field). The loaded records are checked in full once, at `load` and `integrity`, by their digest and the template, so a run does not repeat that cost for the records it never touches.
- Scans: the keys are ascending, none is below the start key, there are at most N, and the first and the last record of the result are checked in full (YCSB checks no scan; checking every record of a scan costs about 150 microseconds in Python, which at 1,000,000 operations is hours per run). A single client must also get exactly the keys the table holds at that point of the trace. Several clients must get at least as many keys as the loaded keys at or above the start key allow, since inserts are concurrent.
- A `wrong` cell gets a written harness audit before anything is published.

## 10. Load path (design 3.0)

Every engine loads by one path, the engine's documented bulk-load path, timed on its own and named on the row (`ingest_path`: SQLite, one transaction of batches of 5,000 with the `synchronous` of the class set explicitly; DuckDB, `COPY` from a CSV file; Redis, a pipeline of 1,000 records per execute; HumemDB, `executemany` batches of 5,000; embedded ArcadeDB, `insert_many(parallel=True)` batches of 5,000; the ArcadeDB server, HTTP `sqlscript` batches of 1,000 inserts). The engine is configured to its class and the setting is read back onto the row. There is no second, transactional load: the transactional write path is measured by the update, insert and read-modify-write cells of workloads A, B, D, E and F. Index build time is counted in the load. Before any timing the state that the load produces is checked: row count and an order-independent digest (the sum of a SHA-256 prefix of every row) must equal the digest that `prepare` computed from the generator. The runs read the bulk-loaded store.

## 11. Decisions of the harness author, confirmed 2026-12-07

1. n per side is 20 for every cell, as the table lanes' OLTP cells and the document lanes; the design page says n=5 generally. OLTP-like lanes run n=20 per side, decided by the interval, as decided for the table OLTP cells in `experiments/table_lanes/PREREG-pass-2.md` (decision 1, section 9 there), and the key-value lane follows that. With 1,000,000 operations per run, 20 runs per side is heavy, and the choice belongs to the registration.
2. Each cell runs on a fresh copy of the stored load, as in the other lanes, so that n=5 and parallel runs repeat. The design describes one load with the workloads in the order A, B, C, F, D, E. The difference is that E starts from the loaded records and not from the records that D inserted.
3. The client mode is processes (decided, section 5); threads are an opt-in that is not used for registered numbers, except in the DuckDB-only row set `duckdb_threads` and in the embedded ArcadeDB row sets `arcadedb` and `arcadedb_jvm` (one process per database directory), which are their own table in section 5 and is never merged with or ranked against the process-mode rows (decided). Client counts: 1, 8 and 32 (decided 2026-12-07, section 5).
4. The sync count of `sync-check` is built for the in-process engines (design 3.0, 8.3 item 20). For the served engines (how the tracer is taken for a server, 8.3 item 20) the class rests on the read-back, and a row says so.
5. Updates write versioned values (section 9), so a lost update is seen. YCSB writes the same value again.
6. The warm-up is 10 percent of the number of operations on top of `operationcount`, as the table lanes.
7. The key range of the Zipfian generator is `insertstart + insertcount + expectednewkeys`, as the 0.17.0 source has it, with its off-by-one kept: a key number one above the last record is drawn and redrawn, as YCSB does.
8. The zeta constant of the scrambled Zipfian generator is the one in the 0.17.0 source, 26.46902820178302. A test checks it against the sum of the series.
9. The Redis server is started by the adapter: one container of the pinned image per run (the digest of `experiments/COMPARATORS.md`), with the run's `--cpuset-cpus` and `--memory` and a private loopback port, removed when the run closes, so two runs side by side never share a server (every `open` flushes its server). `KV_REDIS_URL` overrides this for a server someone started by hand, which the adapter smoke workflow does. It is skipped when docker or the image is missing and no server answers at that URL.
10. How much of an answer is checked in the run (`VERIFY_EVERY` in `key_value_cells.py`): every read and every read-modify-write in full, as YCSB's `verifyRow`; scans by their keys and by their first and last record. The checks run after the clock stops, so they do not touch latency or throughput, but they lengthen every run (about 150 microseconds per record) and the answers of the reads are held in memory until then.
11. Workload order of the YCSB wiki, the large record count and the choice between the YCSB binding and our own driver for each engine are still *to verify before the run* (design 8.3, item 17). This harness is our own driver and replays a recorded trace; it does not run the YCSB tool.

## 12. Not claimed

No figure here is a row of a run until its own registration says so. Nothing about sizes above the small size, and nothing about production caches: YCSB has no key locality and no delete, and its mixes are designed (evidence designed) (design 3.9). A PASS says that the baseline figure was recovered within the bound beside a neighbour in this layout. Cache state: a fresh process per run; the page cache is not dropped.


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

## Amendment of 2026-12-18: a timed run has a time limit (Refs #788; added before any timed run of the next pass)

What changed: a timed run ends after 120 s of the timed phase or when its 1,000,000 operations are done, whichever comes first, and the warm-up ends after 20 s or when its operations (10 percent of the timed ones) are done, whichever comes first. The limits are `TIMED_LIMIT_S` and `WARM_LIMIT_S` in `key_value_cells.py`; `KV_TIMED_LIMIT_S` and `KV_WARM_LIMIT_S` change them for a smoke or a test only, and the row records the values that were used. Until now a run did all of its operations however slow the engine was: DuckDB did about 115 operations per second in workload A with one client, so that one run took 2.7 hours.

The rule:

- One deadline per phase, shared by every client: the clock reading of the first client let through the phase's barrier, plus the limit. Each client checks it before every operation and inside the wait for an insert that its operation depends on, in thread mode and in process mode. A client that reaches it stops between two operations; an operation in flight is never cut, and the cap of 300 s per operation and the stop of the peers after a client over the cap (#728) work as before.
- A client that stops at the deadline never leaves a peer waiting for an insert it did not make: every peer has the same deadline, and its wait ends at it. A timed operation that depends on an insert of the warm-up that was never acknowledged is skipped (counted in `skipped_ops`), not waited for.
- Throughput is the operations completed over the active span (the longest active time of a client, as before, outside the time spent waiting for an insert or keeping an answer). Latencies are those of completed operations only, never a wait for the deadline.
- The state check after the run counts only the acknowledged operations: the table must hold the loaded records plus the acknowledged inserts, and a field that was written holds a version that an acknowledged write made (exactly the last one for a single client). The answers that were kept are checked against the same operations.
- A row with fewer than 1,000 completed timed operations has no p99 (`p99_ms` is `null`, and so is the p99 of an operation kind with fewer than 1,000 samples of its own). A row with no completed timed operation has the outcome `not finished` and no metrics.
- Fields added to every row: `time_limit_s`, `warm_limit_s`, `ops_planned` (the timed operations of the trace), `ops_completed` (the timed operations completed, equal to `ops`), `ops_completed_per_client` (a list, in client order), `warm_ops_completed`, `ended_by` (`count` when every client did all of its timed operations, `limit` when a client stopped at the deadline), `warm_ended_by` (the same for the warm-up), and `skipped_ops`.

Why: the 26.12.1 pass showed that the slowest engine decides how long a key-value test takes, and the time is not information: a throughput and a latency over two minutes of operations say what they say over 1,000,000. The rule is the same for every engine, and a row says which of the two ended it, so a reader sees when a figure comes from a stopped run. No timed row of the next pass exists yet, so nothing recorded is reinterpreted; the published 26.12 rows ran every operation and keep their figures.

What does not change: the trace, the workloads, the client counts, the durability class, the integrity checks of the load, and the `keys` and answers rules above.

## Change for the next pass: SQLite has HumemDB's table layout, and the HumemDB version is the shared pin (Refs #788; no timed run has used it yet)

What changed: the SQLite class declared `usertable` with a text primary key as a rowid table. It now declares it `WITHOUT ROWID`, the layout of the HumemDB class, with the same key and no other index. The HumemDB class takes its version from `experiments/humemdb_pin.py`, which every HumemDB class of every lane uses, so the table above that names HumemDB 0.2.0 describes the 26.12 pass only.

Why: the SQLite row also measures the overhead of HumemDB, which runs on SQLite's file format, so the two share the table layout, the indexes, and the durability class. HumemDB documents `WITHOUT ROWID` for key-value tables.

What stays: the published rows of the 26.12 pass and their data files are unchanged and were made with the rowid layout for SQLite.


## Amendment of 2026-12-18: every database starts from a dropped cache of its own files (Refs #799; added before any timed run of the next pass)

What changed: after the load, before the engine starts on a store, the files the cell works on (the cell's own copy of the loaded store) are dropped from the page cache with `posix_fadvise` DONTNEED, flushed file by file and never the whole host (rule T6 of the registration draft, `experiments/pagecache.py`). Files in a Docker volume are dropped from a helper container with the volume mounted. The row carries `cache_drop_outcome`, `cache_drop_pages_before`, `cache_drop_pages_after`, `cache_drop_bytes` and `cache_drop_restart_done`; a cell whose files did not leave, or sit on tmpfs or a container's own layer, has the outcome `cache drop failed` and runs no query. The restart is the engine process that starts after the drop; the restart and the drop are outside every timed window. Key-value has no cold execution: its warm-up starts from the dropped cache. Every cell works on its own copy of the loaded store, read-only cells included (they open the copy read-only), so a drop never reaches a neighbour and parallel cells do not share warm pages; the copy is removed with the cell's run directory. A cell whose engine records no drop of its files has the outcome `cache drop failed` (the engine is not wired yet), never a cold figure.

Why: cells run side by side on one host, so a host-wide drop would empty the neighbours' caches in the middle of their measurements. What stays: the published 26.12 rows and their data files.

## Amendment of 2026-12-18: the timed design runs workloads A, C and E at 1 and 8 clients (Refs #788; added before any timed run of the next pass)

What changed: the default schedule of the lane is the workloads A (half reads, half updates), C (reads only) and E (short ranges) at 1 and 8 clients. B, D and F and the count of 32 clients leave the timed design. That is 6 cells per engine (the planner, `key_value_cells.cell_list`, gives 7 per engine with the strict check cell `A@strict`, against 19 before; DuckDB has no check cell: 6 against 18), plus the A/A copy, which stays what it was: workload A at 1 client. The code of all six workloads and any client count stays: `--workloads` and `--clients` of every command, and `KV_WORKLOADS` and `KV_CLIENTS` of `run_ab.sh`, take any set; only the defaults (`TIMED_WORKLOADS` and `CLIENT_COUNTS` in `key_value_cells.py`) changed. `ALL_CLIENT_COUNTS` keeps the three counts of the 26.12 pass.

Why: the lane is not the main subject of the benchmark, and with the time limit of 120 s per timed run it still needed about 56 of about 75 run-hours of the pass (181 cells, 543 runs, about 6 minutes each, of which 2 are timed; the rest is load, settle and checks). B and D are mixes between A and C (95 percent reads with 5 percent updates or inserts), and F is a read followed by an update, which A and C already show apart. 32 clients on the few cores of a cell measure the waiting line more than the database.

What the page can no longer say: it has no figure for the 95/5 read-update and read-insert mixes (B, D), none for the read-modify-write of F, and none for how an engine scales from 8 to 32 clients, so it cannot say where an engine's throughput stops growing between those counts. Statements about those mixes rest on A and C at the two counts, and are interpolation, not measurement.

What was read before: the 2026-12-18 amendments above, issue #788 (the time limit and the cost of the pass), and the cell counts of the planner.

What stays: the trace, the six workloads and their mixes, the durability classes, the strict check cell, the integrity checks, the time limit, and the published 26.12 rows and their data files, which ran all six workloads at 1, 8 and 32 clients and keep their figures.

## Amendment of 2026-12-22: Redis's memory and persistence wait, the ArcadeDB server's read endpoint, wall throughput, and what latency is (Refs #879; added before any timed run of the next pass)

What changes, in plain words:

- **Redis reports the server's memory** like the other served engines: the peak of its container, the out-of-memory flag, and the split. Before it, only the client's peak was recorded, and the memory limit of a timed run (1.2 times the calibration peak plus a margin) was set from the client alone, although the server holds the whole table and the copies of its forks. The Redis cells are calibrated again.
- **Redis starts the timed phase on an idle server.** After `CONFIG SET appendonly yes` the server rewrites its whole dataset in a forked child, and its stock `save` points can start a snapshot while it is filled. `open` now waits, untimed, until no append-only rewrite and no snapshot is running, none is scheduled, and the last rewrite succeeded (`aof_last_bgrewrite_status` is `ok`), as the persistence page of Redis says to. The `save` points stay at the image's stock, and the row records them (`redis_save_points`) and the seconds waited (`redis_persistence_wait_s`).
- **The ArcadeDB server reads through `/api/v1/query`.** Reads (the point read, the scan, the count and the check) go to the server's read endpoint, as in the time series lane; writes stay on `/api/v1/command`. Before it, reads went to `/api/v1/command`.
- **Wall throughput.** `ops_per_s` stays as it was: the operations over the longest active time of a client, where payload building, the wait for an insert and the keeping of an answer are outside. With 8 clients on 2 CPUs the time a client waits for a CPU in those parts is outside too, so the figure can be above what the clock on the wall saw. Every run now also records `timed_wall_s` (from the first client's first timed operation to the last client's last) and `ops_per_s_wall`.
- **Latency is service time in a closed loop.** Each client sends its next operation after the answer to the last, so `median_ms`, `p95_ms` and `p99_ms` are the time the engine took to answer and hold no queueing time. The throughput is what that many clients got through, not a rate the engine was offered. Every row says so in `latency_is`.

Why: the audit of 2026-12-22 found each of these. No figure was published from this code.

What stays: the trace, the workloads, the client counts, the classes, the check cell, the time limit, and every other engine.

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

## Amendment of 2026-12-22: the 8-client cells run on bigger workers (Refs #898; added before any timed run of the next pass)

In a mixed pass the 8-client cells run in a second part, on bigger workers (`mixed_pass.py --part clients`, the kit label `mixed-par-clients`): one client has one fast core and eight clients have three, so a database is compared with other databases at 8 clients and never with its own 1-client row. The cells, their ids, and how they are measured do not change. A worker of the second part has three physical cores (`experiments/worker_sets.py`, #934), and the same rule of 3 valid runs, 5 when they spread by more than 5 percent.

## Amendment of 2026-12-23: a calibration run that ended censored is finished (Refs #794; added before any timed run of the next pass)

A calibration run that ended with a censored outcome (over a limit, not finished, or out of memory at the lane cap) is a finished calibration, not a missing one, in every lane. Its saved peak is the memory it used; for a run out of memory at the cap, and for a run at the cap whose memory was not read (a served engine whose server went before its peak was read), it is the cap. `peaks_censored.json`, beside `peaks.json`, names the cell and the outcome. The cell is queued, its first timed run settles it (a `not finished` run too, as the amendment of 2026-12-22 says), and the result shows the outcome. A run that failed for another reason (a crash, a wrong answer, a setting that differs, foreign load) gives no peak, and `calibrate` stops and lists the cell, as before.

Why: a cell that is always over its limit stopped the calibration of the whole pass, and leaving it out by hand showed it as `not run`.

## Amendment of 2026-12-23: every untimed step that starts a database runs under the memory cap of a timed cell (Refs #794; added before any timed run of the next pass)

Each untimed step that starts a database (load with its index build, qualify, capabilities, integrity, durability, readback, txncheck, sync-check, sample-check, t02-apart) runs under one memory limit, the cap of a timed cell of the lane, the same figure for a served engine's container and for an embedded engine's process (a cgroup scope of the step, no swap, enforced by the kernel), so the heaps and caches derived from that figure are those of a timed cell; one of these steps killed at the limit is `out of memory`, and where no scope can be created the record of the step says that no limit was enforced. `check-data` and `prepare` start no database and have no limit.

## Amendment of 2026-12-23: a served engine cannot swap, as an embedded engine cannot (Refs #957, #794; added before any timed run of the next pass)

Every container of a served engine, in a timed cell and in an untimed step, has `--memory-swap` equal to `--memory`, the rule of the embedded engine's cgroup scope (`MemorySwapMax=0`), where before many could use as much swap again as memory on a host with swap; a server over its limit now ends `out of memory` where it could have swapped, and a row that records the server's memory records the swap limit in force as `server_swap_max_bytes` (bytes, -1 for no limit), the record of a load as `load_server_swap_max_bytes`.

## Amendment of 2026-12-24: the databases, versions, cores, and runs of the next small pass (Refs #794, #975; added before any timed run of the next pass)

Where an earlier section says otherwise, it describes an earlier pass.

- **Databases.** ArcadeDB 26.12.1 (Python wheels 26.12.1.post1) in four versions, ArangoDB 3.12.15, SurrealDB server 4.1.5 and embedded (Python SDK 3.0.0), and HumemDB 0.8.1. References: SQLite 3.55.0 and Redis 8.12.2. No other class named above runs.
- **Cores.** No run is pinned to cores of its own. Every run is placed on all performance cores, with a CPU quota (with a period of 10 milliseconds): 2 CPUs for a one-client cell (six side by side on the benchmark host). The 8-client cells run one at a time, with 6 CPUs for the clients and 6 for the server. This replaces the pinned workers and cpusets named above.
- **Runs.** One mixed pass over all lanes, permuted, with no solo pass. A cell gets 3 valid runs, or 5 when the first 3 differ by more than 5 percent. The figure of a cell is the median of those runs, printed with the smallest and the largest one. The run counts per side named above (5 or 20) are not used.
- **Comparing two figures.** Rule B1 of `docs/preregistration-draft.md`: the ranges do not overlap and the ratio is at least 1.3. The shared rules are in `docs/methodology.md`.
- **Section 3** named ArcadeDB 26.11.1, HumemDB 0.2.0, and Redis 8.12.0. The pins are now 26.12.1, 0.8.1, and 8.12.2, and the table says so, so the earlier note that the table names HumemDB 0.2.0 no longer holds.

## Amendment of 2026-12-25: the timed design runs all six workloads again (Refs #993; added before any timed run of the next pass)

What changed: the default schedule of the lane is the workloads A to F, in the order A, B, C, F, D, E, at 1 and 8 clients. This replaces the choice of workloads in the amendment of 2026-12-18; `TIMED_WORKLOADS` in `key_value_cells.py` holds all six. That is 12 cells per engine and the strict check cell `A@strict` (13; DuckDB has no check cell: 12), plus the A/A copy.

Why: the benchmark runs each model's standard suite whole, and three of six workloads are not YCSB.

What stays: the trace, the mixes and distributions of the 0.17.0 workload files, the client counts 1 and 8, the durability classes, the strict check cell, the integrity checks, the time limit, and the fresh copy of the stored load for every cell, so that the inserts of D and E change no other cell's data.

## Amendment of 2026-12-26: how the ArcadeDB server receives rows (Refs #1026; added before any timed run of the next pass)

The load of the server sends `BEGIN; INSERT ... CONTENT :rows; COMMIT;` as one `sqlscript`, 1,000 records bound as data per request. One request is one transaction. Before, each was a `sqlscript` of one `INSERT` per record. The answer is one small row, as before, not the inserted records. No query answer, limit, or data changes.

## Amendment of 2026-12-27 for the EX63 small pass (Refs #794, #1063, #1064, #1066)

For run 26.12.1, this amendment replaces the earlier client and worker counts before calibration and timing. Each test uses one client, whether the database runs in the client process or on a server. Up to four tests share the eight performance cores. Each client has a CPU quota of two cores. An embedded engine shares that allowance. A separate database server gets its own two-core allowance. The [run kit](../../research/studies/small-pass-20261227/README.txt) specifies the memory limits and the thread checks.

Before timing, [#1081](https://github.com/humemai/mmdbbench/issues/1081) supersedes all earlier repetition counts and spread triggers for this pass. Each cell and its A/A copy independently target three valid runs. Replace attempts invalidated by documented interference. Keep valid variability and report the median and range. Existing correctness and failure rules still apply.

For new runs, [#1104](https://github.com/humemai/mmdbbench/issues/1104) supersedes the earlier HumemDB pin with 0.10.0. The [registered 0.8.1 study](../../research/studies/small-pass-20261227/README.txt) retains its original inputs. Qualify the new release separately before timing.

## Amendment of 2026-12-28 for new runs

For new measurements, the [JVM heap policy](../../docs/methodology.md#jvm-heap-policy-for-new-runs) sets `-Xmx` to half the nominal per-cell budget rounded down to whole MiB, capped at 26 GiB. ArcadeDB uses this ceiling in embedded and served deployments, including the native builds for parity. The harness leaves `-Xms` unset. Earlier measurements retain their original settings. All other protocol settings stay in force.

## Amendment of 2026-12-31: 1, 2, and 4 clients (Refs #1065; added before any timed run of the next pass)

The default counts of the timed design are 1, 2, and 4 (before: 1 and 8). The workloads, the time limit of a phase, and the other rules do not change. In a mixed pass every cell whose name has a client count, 1 included, runs in `--part clients`, so that all counts have the same CPU quota (three physical cores for the clients and three for a server).

## Amendment of 2026-12-31: Redis inside the test's one container (Refs #1112; added before any timed run that uses it)

The Redis server runs in one container with the harness, with one budget: a child of the driver in the pinned Redis image, one per run, on a new data directory in the run's folder, listening on loopback and ended at close. This replaces the container per run of the earlier registration, and `KV_REDIS_URL` is removed: a server started by hand cannot share the budget. The rows' memory peak, CPU time and disk bytes are the container's, so they carry no `server_*` figure except the out-of-memory flag. The time-series lane starts its Redis the same way, and a store it loaded into a Docker volume has to be loaded again.

## Amendment of 2027-01-01: two cores for a test with a client count (Refs #1065; added before any timed run for publication)

A test with 1, 2, or 4 clients has two physical cores of CPU time, and the database server and all of the test's clients share them. Four tests run at once on the eight performance cores of the benchmark host. This replaces every earlier statement of this registration about the cores of a test with a client count, or about how many run at once. A database whose server still has a container of its own is not planned or timed with a client count until it has moved into one container (#1112). For each client count the lane queues one A/A copy, of its shortest test with that count, permuted with the others. The workloads, the client counts, and the windows do not change.

## Amendment of 2026-12-31: a timed run ends after 60 s (before any timed run that uses it)

A timed run ends after 60 s of the timed phase (before: 120 s) or when its operations are done, whichever comes first, and the warm-up ends after 10 s (before: 20 s) or when its operations are done. These are the window and warm-up of the other tests (`docs/decisions.md`, "How a multi-client trial is timed"). The operation counts, the check of the store against the operations that completed, and the rule that a row says which of the two ended a run do not change. The 120 s and 20 s had no source outside this benchmark.

## Amendment of 2027-01-01: one retry limit (before any timed run that uses it)

In every client of this lane, a write that the database reports as a conflict, with nothing committed, is sent again at most 200 times (before: 100 attempts inside the DuckDB, SurrealDB, and ArcadeDB clients).
