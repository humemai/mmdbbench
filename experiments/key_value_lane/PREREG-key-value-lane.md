# Pre-registration: the key-value lane, small size, solo and parallel

Status: written before the first run of the harness and before any timed row. Refs #118 (design, section 3.9 of `docs/next-design.md`, with 3.0 for the durability class and the load path, 6.1 for the roster and 6.6 for the durability settings), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the document lanes' registration (`experiments/document_lanes/PREREG-document-lanes.md`) and through it the table lanes' (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

Items marked PLACEHOLDER are values that the design leaves open. They are parameters of the code, not decisions, and they are listed again in section 11. The harness runs with any value; the registration freezes them.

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
| SQLite (the stock `sqlite3` of the Python build) | one table `usertable(ycsb_key TEXT PRIMARY KEY, field0 ... field9 TEXT)`, the layout of the YCSB JDBC binding | in-process | WAL; `synchronous=FULL` (strict), set explicitly; one connection per client, autocommit |
| DuckDB 2.0.1 (when the package is installed) | the same table | in-process | `memory_limit` 80 percent of the cell's budget; fsync at commit, not configurable, so it is flagged `stricter` (strict by construction; design 3.0, 6.6); one cursor per client |
| Redis (an adapter; skipped when no server answers at `KV_REDIS_URL`) | a hash per record and a sorted set of the keys with all scores 0, so that `ZRANGEBYLEX` is the ordered range read | served | strict: `appendonly yes` with `appendfsync always` (design 6.6), set explicitly with `CONFIG SET` and read back (its default, `appendonly no` with RDB snapshots, is not timed); every run starts from a server emptied and loaded again inside `open`, outside the clock |

- The durability class (`bounded`, and `strict` in the check cell only) and the read-back of every setting are those of the table lanes (`PREREG.md` section 3) and of design 6.6: each engine is configured to its `bounded` setting explicitly, never left at its default. Durability class: the next run's class is `bounded`, with a small `strict` check cell per write lane (design 3.0 and 6.6, #353). The engine rows of this file still name the `strict` settings of the earlier registration until the kit follows (#354); where they differ, the design wins and this file is edited first. A read-back that differs makes the cell `not run`. This study does not kill a process (that is the lifecycle lane).
- Indexes: each engine gets the index its own vendor documents for the registered access, created at the load, and publishes it (`index_plan()` and the load record). The only access paths are the key and, for workload E, the key order. No index is added or removed after results are seen. This is the rule of the design (3.0) and of #239.
- Engines of the design's roster (6.1) that this harness does not run (ArangoDB, ArcadeDB, CrateDB, MongoDB, PostgreSQL, SurrealDB) have classes that are stubs: every one of their cells is a row with outcome `not run` and the reason. Their cells are never filled in from documentation by this harness. An engine whose package or server is missing in the environment gets the same rows with that reason.
- The check that strict means one sync per commit (a count of `fsync` and `fdatasync` calls against commits in a short untimed pass, design 3.0) is not built in this harness yet. Until it is, a strict class is shown as read back from the engine and not as verified. PLACEHOLDER.

## 4. Forms and outcomes

Every (engine, workload) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- A session has the five operations of YCSB: read, update, insert, scan and read-modify-write (a read, then an update of one field, two calls with no transaction around them, as `doTransactionReadModifyWrite`). Each engine lists its forms of an operation in a fixed order (`FORMS` in `key_value_engines.py`; the first is the engine's own native form, a later one is a named rewrite). `qualify` runs once, untimed, on records outside the timed trace, and the first form with a right answer wins and is named in the row. A later form is outcome `rewrite`.
- A workload is answered only if every operation of its mix has a form. An engine with no ordered range read gets `cannot express` for workload E, with what was tried (design 3.9, "Cannot run"). A syntax or unsupported-feature error from every form is `cannot express`; a form that ran and returned a different answer is `wrong`; any other error is `error`.
- The choice of forms is written to `forms_<engine>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- Before any figure is published, the statements and errors of every engine that shows a gap or an unfavourable figure are shared with that engine's maintainers (design 3.0, "Before a result is published"). That step is outside this harness.

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`, and the workload part carries the client count: `A.8clients` is workload A with 8 clients. The lane is `key_value`. Workload C only reads and has no durability class (`-`); the other five write and run in the one class, `bounded`, and workload A also runs once at `strict` (the check cell). The mixes and distributions are those of the design table (`key_value_cells.CELLS` and `key_value_data.WORKLOADS` hold them; a test compares them with the page).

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
- Clients: the registered counts are 1, 8 and 32 (PLACEHOLDER: design 8.2, question 2 leaves the counts open). The client mode is processes (decided; design 8.2, question 2): a client is a process started with the `spawn` method, with its own engine session (its own connection or socket), its own slice of the replayed trace (position i goes to client i modulo the count, in trace order), a start barrier after the sessions are open and a second barrier between the warm-up and the timed phase. The same mode runs the count of 1, so the counts differ in nothing else. A client keeps its latencies in its own array and the answers it got, and sends them to the run after the clock has stopped; the run merges the arrays and checks the answers (section 9) from what each client held. Threads are an opt-in (`--client-mode threads` or `KV_CLIENT_MODE=threads`) and are not used for registered numbers: with threads the harness holds the GIL between calls, so in a smoke on a tiny table (never a result) the throughput of SQLite fell sharply from 1 to 8 clients even on the read-only workload C, which is the hand-over of the GIL and not the engine. An engine that lets one process write to its store (DuckDB) cannot run several writing clients as processes: those cells end `cannot express` with that reason, and the read-only workload C runs with processes that open the file read-only. DuckDB also has a separate row set, `duckdb_threads` (decided), in which the clients are threads of one process, each with its own cursor of one database instance: that is how DuckDB is used in process, and DuckDB releases the GIL while a statement runs. Its rows carry `client_mode` threads and its own backend name, so they are never merged with the process-mode rows of `duckdb` and never ranked against them or against another engine's process-mode rows. The two row sets are listed apart:

| row set | backend | client mode | cells | compared with |
|---|---|---|---|---|
| registered | every engine, `duckdb` included | processes | every workload at every client count; DuckDB writing cells at 8 and 32 clients are `cannot express` (one writer process per file) | other engines in this row set |
| DuckDB threads | `duckdb_threads` | threads | every workload at every client count, writing cells included | itself (its own solo and parallel passes), nothing else |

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

Every engine loads by one path, the engine's documented bulk-load path, timed on its own and named on the row (`ingest_path`: SQLite, one transaction of batches of 5,000 with `synchronous=FULL` set explicitly; DuckDB, `COPY` from a CSV file; Redis, a pipeline of 1,000 records per execute). The engine is configured `strict` and the setting is read back onto the row. There is no second, transactional load: the transactional write path is measured by the update, insert and read-modify-write cells of workloads A, B, D, E and F. Index build time is counted in the load. Before any timing the state that the load produces is checked: row count and an order-independent digest (the sum of a SHA-256 prefix of every row) must equal the digest that `prepare` computed from the generator. The runs read the bulk-loaded store.

## 11. Decisions of the harness author, and placeholders, to confirm before the freeze

1. n per side is 20 for every cell, as the table lanes' OLTP cells and the document lanes; the design page says n=5 generally. OLTP-like lanes run n=20 per side, decided by the interval, as decided for the table OLTP cells in `experiments/table_lanes/PREREG-pass-2.md` (decision 1, section 9 there), and the key-value lane follows that. With 1,000,000 operations per run, 20 runs per side is heavy, and the choice belongs to the registration.
2. Each cell runs on a fresh copy of the stored load, as in the other lanes, so that n=5 and parallel runs repeat. The design describes one load with the workloads in the order A, B, C, F, D, E. The difference is that E starts from the loaded records and not from the records that D inserted.
3. The client mode is processes (decided, section 5); threads are an opt-in that is not used for registered numbers, except in the DuckDB-only row set `duckdb_threads`, which is its own table in section 5 and is never merged with or ranked against the process-mode rows (decided). PLACEHOLDER: client counts 1, 8 and 32 (design 8.2, question 2).
4. PLACEHOLDER: the fsync count that backs the strict class (design 3.0, 8.3 item 20) is not built.
5. Updates write versioned values (section 9), so a lost update is seen. YCSB writes the same value again.
6. The warm-up is 10 percent of the number of operations on top of `operationcount`, as the table lanes.
7. The key range of the Zipfian generator is `insertstart + insertcount + expectednewkeys`, as the 0.17.0 source has it, with its off-by-one kept: a key number one above the last record is drawn and redrawn, as YCSB does.
8. The zeta constant of the scrambled Zipfian generator is the one in the 0.17.0 source, 26.46902820178302. A test checks it against the sum of the series.
9. The Redis adapter is written to the documented commands and is not exercised by the tests of this repository (no server there). It is skipped when no server answers.
10. How much of an answer is checked in the run (`VERIFY_EVERY` in `key_value_cells.py`): every read and every read-modify-write in full, as YCSB's `verifyRow`; scans by their keys and by their first and last record. The checks run after the clock stops, so they do not touch latency or throughput, but they lengthen every run (about 150 microseconds per record) and the answers of the reads are held in memory until then.
11. Workload order of the YCSB wiki, the large record count and the choice between the YCSB binding and our own driver for each engine are still *to verify before the run* (design 8.3, item 17). This harness is our own driver and replays a recorded trace; it does not run the YCSB tool.

## 12. Not claimed

No figure here is a row of a run until its own registration says so. Nothing about sizes above the small size, and nothing about production caches: YCSB has no key locality and no delete, and its mixes are designed (evidence designed) (design 3.9). A PASS says that the baseline figure was recovered within the bound beside a neighbour in this layout. Cache state: a fresh process per run; the page cache is not dropped.
