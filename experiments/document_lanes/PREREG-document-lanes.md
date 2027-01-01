# Pre-registration: the document lanes, small size, solo and parallel

Status: written before the first run of the harness on the study's data and before any timed row. Refs #118 (design, sections 3.3 and 3.4 of `docs/next-design.md`), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the table lanes' registrations (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

## 1. Question

For each cell of the two document lanes (document OLTP and document OLAP) on a seeded subset of OpenAlex works: what is its figure when it runs alone, and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass? Engines are compared inside a lane and only in the lane's own table. No figure of this study ranks a document lane against a table lane.

## 2. Data

- OpenAlex works, release `2026-10-14`, CC0 1.0, as published by the snapshot: one JSON object per line, no field dropped, explicit `null` values kept. The sample is the sampling kit's (a stable function of the work `id`: rank by `SHA-256(seed + id)`, the lowest ranks); the small size is its first K ranks and the insert set is the next ranks of the same pool. The kit's id list, file hashes and manifest are published with it.
- A data root has `load/` (the small size, loaded into every engine) and `insert/` (works that are not loaded, the source of D02, D03 and D06 inserts), and `inputs.json` with the bytes and SHA-256 of every file. `check-data` verifies it before any `prepare`, `load` or run; a difference stops the study before a row exists.
- Keys are the work `id` as a string in every engine.
- Parameters are drawn by `prepare` by one seeded program (seed 20261203) from the loaded works: a seeded reservoir per write cell for keys, and bindings from the values that match at least 20 works (a D07a predicate matches 10 to 30 works; a work counts once for a topic it lists twice), counted on the loaded works; `prepare` counts the matches of every drawn binding apart from the draw and stops when one is below its floor. The expected answer of every read binding is computed by plain Python over the same files (the oracle), never by another engine. The parameters, the expected answers and the original records of the touched keys are written to `params.json` and `golden.json.gz`, and their SHA-256 is recorded in the manifest before the first timed row.
- Sizes follow the design: the small size only in this study. K, the count of works loaded, is 500,000 (decided 2026-12-21 by the owner for faster iteration; it was 1,000,000 from 2026-12-07, and 500,000 is the default of `make-inputs --k` and of `DL_K`). The insert set is the next 12,000 ranks of the pool (the default of `--n-insert`). The measurement of record size and index overhead that design 3.3 asks for before the counts are fixed is not a condition of the small size any more.
- The synthetic works of `make-synth` and the smoke exist for the tests and the smoke only. A row of them is never data of the study.

## 3. Engines and settings

Same tuning rules for every engine, fixed here:

| Engine | Stores works as | Class | Settings |
|---|---|---|---|
| SQLite (the stock `sqlite3` of the Python build, JSON functions) | a `works(id, doc)` table, `doc` as JSON text | in-process | WAL; `synchronous=NORMAL` (class `bounded`, set explicitly; `FULL` at the check cell) |
| DuckDB 2.0.1 | `works(id, doc JSON)` | in-process | `memory_limit` 80 percent of the cell's budget; fsync at commit, not configurable (`stricter` by construction) |
| PostgreSQL 18 (container, image pinned by digest) | `works(id, doc jsonb)` | served | `shared_buffers` 25 percent and `effective_cache_size` 75 percent of the budget, the rest as shipped; `synchronous_commit=off` and `fsync=on` (class `bounded`, set explicitly; `synchronous_commit=on` at the check cell), `wal_writer_delay` at 200 ms read back |
| ArangoDB 3.12.14 (container, image `arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975`, `python-arango==8.3.8` over HTTP) | a collection `works`; the work `id` string kept as an attribute and a `_key` derived from it (`https://openalex.org/W123` becomes `W123`) | served | RocksDB; container memory cap = the cell's budget, and the server told the same number through `ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY` (its own proportions then apply, read back; `settings_ok` fails the run when the caches sum to more than the budget); `waitForSync=false` on the collection and `rocksdb.sync-interval` at its default of 100 ms (class `bounded`, set explicitly and read back; `waitForSync=true` at the check cell); persistent indexes created after the load, bulk load through `/_api/import` in batches of 2,000 |
| ArcadeDB embedded (pinned `arcadedb-jvm` release) | the document type `Work` | in-process | heap 75 percent of the budget; `txWalFlush=0` (class `bounded`; `1` at the check cell) set as a JVM argument at process start and read from the opened database |
| SurrealDB (container, image pinned by digest, v3.2.6; Python client `surrealdb[embedded]==3.0.0` over the WebSocket RPC) | a schemaless table `works`, the work `id` as the record key | served | memory: the cap of the container, from which the server sizes its own caches (nothing is set, the startup log is read back onto the row); RocksDB path option `sync=1s` (class `bounded`) and `sync=every` at the check cell, read back from the server's startup log (`Sync mode`, `Background write-ahead-log flushing`) |
| MongoDB 9.0.8 (container, image pinned by digest, `pymongo`) | the collection `works`, each work as the BSON of its record | served | single-node replica set; WiredTiger cache 50 percent of the budget minus 1 GB, set explicitly and read back; write concern `{w: 1, j: false}` and `--journalCommitInterval 100` (class `bounded`, set explicitly; `{w: 1, j: true}` at the check cell), both read back; loaded with `mongoimport`, indexes after the load (`index_plan()`, COMPARATORS.md) |
| CrateDB 6.4.7 (container, image pinned by digest, `crate==2.4.0` over the HTTP endpoint) | `works(id, doc, abstract_inverted_index)`: `doc` an `OBJECT(IGNORED)` with the queried columns declared, the inverted index a column of its own | served | heap a quarter of the budget (1 to 30.5 GB), processors = the cell's cpus, one shard per cpu of the cpus that run the load and no replica (recorded in the store at load and compared with the read-back table, since one store is opened by cells of other widths), all read back; `translog.durability=ASYNC` and `translog.sync_interval=1s` (class `bounded`, set explicitly; `REQUEST` at the check cell), read back; loaded with bulk arguments over HTTP, then `REFRESH TABLE` and `ANALYZE`; no index is created (CrateDB has none to create, the declared columns carry the engine's default; COMPARATORS.md) |

- The memory budget, the one durability class, `bounded` (D02 also runs once at `strict`, the check cell), and the read-back of every setting are those of the table lanes (`PREREG.md` section 3). The check cell is D02 at `strict` (solo, n=3, small size only, never in the parallel pass) for every engine that has a relaxed setting to compare with; DuckDB has none, has only the `bounded` cell of each write and carries the flag `stricter` (page text `stricter than the class`), and the stub engines have no check cell until their class is written. Every write row carries the class, the setting as read back, the loss window and the flag. The count of durability calls against commits is the untimed `durability` command: per class it reads the setting back and counts the calls per commit under `strace` for the in-process engines, well under one at `bounded` and at least one at `strict` (DuckDB, which is stricter than the class, is held to the strict rule); PostgreSQL and SurrealDB are served and are counted on the server side by `experiments/durability_audit`. A read-back that differs makes the cell `not run`.

Durability of each engine of the study, in the words of design 6.6 (generated from it, never typed):

<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->

| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |
|---|---|---|---|---|---|
| ArangoDB | `waitForSync=false` (collection), `rocksdb.sync-interval` at its default | 100 ms (`rocksdb.sync-interval`, read back) | yes | `waitForSync=true` | none |
| ArcadeDB (embedded and served) | `arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set | OS writeback, no time bound (the settings page lists no flush interval) | no | `txWalFlush=1`, data-only sync at every commit | none |
| CrateDB | `translog.durability='ASYNC'`, `translog.sync_interval='1s'` | 1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s | yes | translog `REQUEST` | none |
| DuckDB | none: no relaxed setting that is safe after a crash | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| Elasticsearch | `index.translog.durability=async`, `index.translog.sync_interval=1s` | 1 s (configured; the default is 5 s, the minimum 100 ms); the audit counted the 5 s interval, not 1 s | yes | `index.translog.durability=request` | none |
| MongoDB | write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100 | 100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file) | yes | `w=1, j=true` | none |
| PostgreSQL (all variants) | `synchronous_commit=off`, `fsync=on` | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |
| SQLite (also under sqlite-vec) | WAL, `synchronous=NORMAL` | until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate | no | WAL, `synchronous=FULL` | none |
| SurrealDB served | RocksDB path option `sync=1s` (a duration; `never` is the counted variant) | 1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit | yes | `sync=every` | none |

<!-- END GENERATED: durability rows -->

- Indexes: each engine gets the indexes its own vendor documents for the registered predicates, created after the load, and publishes them (`index_plan()` and the load record). A predicate an engine has no index form for is a scan, and the row says `scan`. No index is added or removed after results are seen. This is the rule of the design (3.3) and of #239.
- The PostgreSQL language of ArcadeDB does not exist yet, so ArcadeDB runs the forms of its own SQL on the document type. A form that fails on the pinned release is a result (section 4), not a defect of the study.
- Engines of the design's roster that this harness does not run (Couchbase) have a class that is a stub: every one of their cells is a row with outcome `not run` and the reason. Their cells are never filled in from documentation by this harness. DynamoDB and Cosmos DB are documentation-only (design 6.3).
- ArangoDB runs from its own class (`document_engine_arangodb.py`, a container of the pinned image and the `python-arango` client): one native form per cell (the document API, or AQL where the document API has no form), `bounded` as `waitForSync=false`, the check cell as `waitForSync=true`, and every setting in COMPARATORS.md.
- Elasticsearch runs from its own class (`document_engine_elasticsearch.py`, a container of the pinned image and the `elasticsearch` client): one native form per cell, `bounded` as `index.translog.durability=async` with `sync_interval=1s`, the check cell as `request`, and every setting in COMPARATORS.md ("Elasticsearch in the document lanes").
- CrateDB runs from its own class (`document_engine_cratedb.py`, a container of the pinned image and the `crate` client over HTTP): one native SQL form per cell over an object column, `bounded` as `translog.durability=ASYNC` with `sync_interval=1s`, the check cell as `REQUEST`, and every setting in COMPARATORS.md ("CrateDB in the document lanes").

## 4. Forms and outcomes

Every (engine, cell) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- Each engine lists its forms of a cell in a fixed order (`FORMS` in `document_engines.py`; the first is the engine's own native form, a later one is a named rewrite, for example a read-modify-write in the client). `qualify` runs once, untimed, on operations outside the timed set, and the first form with a right answer wins and is named in the row. A later form is outcome `rewrite`.
- A cell where no form works records the error text of every form that was tried. A syntax or unsupported-feature error from every form is `cannot express`; a form that ran and returned a different answer is `wrong`; any other error is `error`.
- The choice of forms is written to `forms_<engine>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- Capabilities are reported as `works`, `cannot` or `error` with the statement that was run, never timed: replace a whole document, a multi-statement transaction with rollback, distinct values of a nested field, a join-like lookup, time to live, built-in text search. Time to live is taken from the design's recorded finding and text search belongs to the text lane; both say so in their row.
- The statements and errors of every engine that shows a gap or an unfavourable figure are published with its figures (design 3.0, "What is published with a result"). *Changed 2026-12-24 ([#794](https://github.com/humemai/mmdbbench/issues/794)).*

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`. Reads have no durability class; writes run in the one class, `bounded`. The definitions are those of the design page (`document_cells.CELLS` holds them as data); the choices the page leaves open are listed in the pull request and marked in `CELLS`.

| cell | lane | what | operations per run | answer check |
|---|---|---|---|---|
| D01 | OLTP | read by key | 1000 | each document equals the loaded record |
| D02 | OLTP | insert one work | 1000 | read back by D01 equals the input |
| D03 | OLTP | insert a batch of 1000 works in one transaction | 10 batches | count of the ids and a checksum of the ids |
| D04a | OLTP | set `open_access.oa_status` and `cited_by_count` | 1000 | the whole document equals the oracle's |
| D04b | OLTP | set `authorships[i].is_corresponding` | 1000 | the whole document equals the oracle's |
| D05 | OLTP | append to `keywords`, add 1 to `cited_by_count` | 1000 | the whole document equals the oracle's |
| D06 | OLTP | upsert by key (half the keys exist) | 1000 | the whole document: listed fields set, others kept; absent keys created |
| D07a | OLTP | delete by filter on `publication_year`, `type`, `cited_by_count` | 20 predicates | matched count equals the oracle's, none of the matched works remain, the count of the others unchanged |
| D07b | OLTP | delete by key | 1000 | the work is gone, the count of the others unchanged |
| D20 | OLTP | set `open_access.oa_status` by a filter of the form of D07a (10 to 30 works, none shared with D07a) | 20 predicates | matched count equals the oracle's, every matched work read back, siblings unchanged |
| D21 | OLTP | replace a whole work by key, adding it if absent (half of the keys exist) | 1000 | the whole document: the fields the new version lacks are gone |
| D08 to D19 | OLAP | the twelve read queries of the design (D14 to D19 added on 2026-12-25, #993) | 5 bindings (1 for D12, D14, and D17) | the answer equals the oracle's |

- Before the timed operations, 10 percent of the number of operations (at least 1) run untimed on disjoint keys, as in the table lanes. Keys are distinct inside a cell. Each write cell runs on a fresh copy of the stored load.
- The answer of a write is the state: after the clock stops, every touched work is read back by key and compared, and the counts are compared (design 3.3).
- Clients: one, as in the first cut of the table lanes (decided 2026-12-07: the client counts of design 8.2, question 2 are registered for the key-value lane only, and no throughput figure of the document lanes at several clients is a result of this study).

## 6. What one run measures

A run is one fresh process (for PostgreSQL one fresh container on a fresh clone), pinned by `taskset` to its cpus, as in the table lanes.

- Clock: the call in to the answer as Python values; a JSON text returned by an engine is parsed inside the clock, for every engine. Open and connect are outside. Comparison with the oracle is outside.
- OLAP run: one cold execution of every binding (the answers are checked and the median is printed as `cold_ms`), then W=3 timed executions of every binding; the figure is the median over all timed executions. A cold execution above 60 s leaves one timed pass; one above the cap of 300 s is `over cap`, the run is stopped, and the lower bound is printed. The same for every engine.
- OLTP run: the figure is the median latency per operation with p95 and the throughput as operations over the timed wall time. D03's operation is one batch; documents per second is also printed.
- Decision metrics: OLAP `median_ms`; OLTP `median_ms` and `ops_per_s`.
- Covariates, the host-state record, foreign CPU and the `foreign_top` names are those of the table lanes.

## 7. Solo pass

n=5 data runs per cell on the solo cpus, repetition-major, engine order shuffled per repetition (seed 20261203), invalid runs topped up at most twice. Cells without a form are written as rows with their outcome and error.

## 8. Parallel pass

The pass is the third table pass's, run by the same code (`table_driver`, `table_core`, `table_analyze`) with the lane names set to `document_olap` and `document_oltp`:

- Two slots of 6 cpus, five neighbour classes (memory, disk, compute, heat, light) assigned from the solo runs, Latin squares of five rounds, anchors in every round, drift checks at the start and the end, fillers, the filler gap gate of 15 ms after round 1.
- n per side: 5 for the OLAP lane and 20 for the OLTP lane (four squares), decided by the interval, as the table lanes' registration.
- Constants: `W=3`, cap 300 s, `K_BOUND` 3.2, bound floor 0.03, NOT-DECIDABLE limit 0.10, `AA_BAND` 0.03, 10000 bootstrap resamples, seed 20261203, validity rules of section 10 of the table lanes' `PREREG.md` (90 percent presence, foreign CPU 0.5 core).
- Baseline: the cell alone on the same 6 cpus (anchor). The bound comes from the anchor spread of the pass. The solo column (12 cpus) is reported and carries no verdict.
- The A/A control that gates the pass is the anchors' later half over earlier half, pooled over all cells, over the document OLAP cells and over the document OLTP cells (`PREREG-pass-3.md` section 4). An unclean control marks every verdict `aa_unclean`; verdicts are not adjusted. The start and end checks are reported and do not gate.
- Verdicts, class rule and the rule that a cell may run beside another only if its verdict is PASS and its class is not FAIL are those of `PREREG.md` section 9 and `PREREG-pass-2.md` sections 3 and 6.

## 9. Answers (design 3.3, "How answers are compared")

Applied by the harness before any timing (at `qualify`) and again from every timed run's own answers: keys are strings; objects are unordered key sets and arrays are compared in order; integers exactly, an integer and a float of one value are equal, `avg` within a relative 1e-9; an absent field and a `null` are the same value in every compared answer (a rule of comparison, not a change to the data); text is compared byte for byte. A `wrong` cell gets a written harness audit before anything is published.

## 10. Not claimed

No figure here is a row of a run until its own registration says so. Nothing about sizes above the small size. A PASS says that the baseline figure was recovered within the bound beside a neighbour in this layout. A cell that runs as a scan on an engine says `scan`; nothing here says a scan is a defect of the engine or that another engine's index is free of cost. Cache state: a fresh process per run; the page cache is not dropped.

## 11. Decisions of the harness author, confirmed 2026-12-07

1. n per side is 5 for OLAP and 20 for OLTP, as the table lanes; the design page says n=5 for every cell.
2. The parameter and size constants that the design page leaves open are set as in section 5: 5 bindings per read cell, 1000 operations per OLTP cell, a batch of 1000 works. The list of open definitions is in the pull request.
3. D04 and D07 have two parameter sets each; they are cells of their own (D04a and D04b, D07a and D07b), so each has its own verdict.
4. K is 500,000 works from 2026-12-21 (section 2); the run of 2026-12-05 set `DL_K=1000000`.
5. ArangoDB and Elasticsearch are engines that run (a real class each), so they have settings rows and rows in the generated durability table of section 3.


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


## Amendment of 2026-12-18: every database starts from a dropped cache of its own files (Refs #799; added before any timed run of the next pass)

What changed: after the load, before the engine starts on a store, the files the cell works on (the cell's own copy of the loaded store) are dropped from the page cache with `posix_fadvise` DONTNEED, flushed file by file and never the whole host (rule T6 of the registration draft, `experiments/pagecache.py`). Files in a Docker volume are dropped from a helper container with the volume mounted. The row carries `cache_drop_outcome`, `cache_drop_pages_before`, `cache_drop_pages_after`, `cache_drop_bytes` and `cache_drop_restart_done`; a cell whose files did not leave, or sit on tmpfs or a container's own layer, has the outcome `cache drop failed` and runs no query. The restart is the engine process that starts after the drop; the restart and the drop are outside every timed window. Every cell works on its own copy of the loaded store, read-only cells included (they open the copy read-only), so a drop never reaches a neighbour and parallel cells do not share warm pages; the copy is removed with the cell's run directory. A cell whose engine records no drop of its files has the outcome `cache drop failed` (the engine is not wired yet), never a cold figure.

Why: cells run side by side on one host, so a host-wide drop would empty the neighbours' caches in the middle of their measurements. What stays: the published 26.12 rows and their data files.


## Amendment of 2026-12-22: versions as they are, the same work for every database, 3 or 5 runs (Refs #880; added before any timed row of this lane)

What changed. Section 3 and the table above name versions and a run count that the code no longer has, and an audit of the lane (#880) found work that was not the same for every database. No timed row of this lane exists yet, so nothing recorded is reinterpreted.

- **Versions** (the table of section 3 stays as the list of settings; where it names a version, this line replaces it): SQLite is the `sqlean.py` build of the SQLite inside the pinned HumemDB (`sqlite_pin.py`, 3.55.0), not the stock `sqlite3` of the Python build; PostgreSQL is 19.0 (image `postgres@sha256:3fb624f6...`), not 18; ArangoDB is 3.12.15 (`sha256:93c1d1d3...`), not 3.12.14; MongoDB is 9.0.9, not 9.0.8; SurrealDB is v4.1.5 (`sha256:e6be8b48...`; v4.1.4, `sha256:c53cdf22...`, until 2026-12-31; v4.1.0, `sha256:22a0c49a...`, until 2026-12-23), not v3.2.6, with the Python client `surrealdb[embedded]==3.0.0` unchanged. The lane's own wrapper pins the Python it runs on (`uv run --python 3.12`), which matters for the in-process databases. The pins of record are `COMPARATORS.md`.
- **Runs**: the "n=5 data runs per cell" of section 7 and the "5" of the parallel amendment read: 3 valid runs per cell, 5 when the first 3 spread by more than 5 percent (`shared_queue.py`: `NEEDED` 3, `NEEDED_SPREAD` 5, `SPREAD_LIMIT` 0.05, #689). A solo run of the check cell is 3.
- **One list of indexes** (`document_lanes/document_indexes.py`): for every database, the filter columns, then the sort column, then `id`, wherever the database can use it: `(type, publication_year, cited_by_count, id)` for D08 and D07a, `(cited_by_count, id)` for D09, `(open_access.oa_status, id, publication_year)` for D10, `(ids.doi, id)` for D13, `(topics[*].id, id)` for D11, `(publication_year)` for D16, `(publication_date)` for D18, and `(authorships[*].countries, authorships[*].is_corresponding, id)` for D15 (MongoDB, a GIN index in PostgreSQL, a `nested` mapping in Elasticsearch; every other database scans). A database that cannot build or use an entry says so in its load record (`indexes`), with the reason: PostgreSQL's GIN index for D11 cannot hold `id`; ArcadeDB has no index on a nested path, so D10, D11 and D13 are scans; SurrealDB's planner sorts the matches whatever the index holds and an `id` in the middle of the D10 entry loses its range access, so SurrealDB's entries are the list's without `id`. The plan of each query on each database is in the pull request of #880.
- **Inputs before the clock, answers after it**: every operation's arguments are reshaped by the harness before its first timed call (a copy of the document, a record id, a `_key`, the nulls kept, an escaped pattern, the choice of keys; `DocBase.prepare`), and the engine's reply is normalised after the clock stops (`DocBase.normalize`). Inside the clock stay the call, the encoding of a document or value into the text or wire form the database takes (a JSON text, a script, BSON, CBOR) and the decoding of the reply, the same for every engine.
- **Count before the first read**: the number of works before D06, D07a, D07b, D20, and D21 is the load's own record (`load.json`), for every database; no database is asked before the first read.
- **ArcadeDB server**: one HTTP request for a single auto-committed write (not `begin`, `command` and `commit`), a kept-alive connection (`lean_http`) in both lanes, D02 with the document as a parameter (`INSERT INTO Work CONTENT :d`, which the pinned 26.12.1 server accepts), and D03 as one `sqlscript` request of 1,000 inserts, the form of the lane's own load; the embedded class takes the document as a parameter and D03 as `insert_many` in one commit.
- **Durability of the loads**: SQLite loads at the class's own `synchronous` (`NORMAL` at `bounded`), in batches of 5,000 works and one transaction per batch, the same as HumemDB, so the difference of the two rows is HumemDB. PostgreSQL ends its load with `VACUUM (ANALYZE)` inside the load time.
- **The kit's list**: `run_ab.sh` loads and qualifies the list of databases that run (`DL_BACKENDS`), not a list of its own.
- **MongoDB D03** is `insert_many(ordered=False)`: not atomic, a failed batch can leave part of its works stored. Section 5 says "in one transaction"; for MongoDB the row says what it is (`form_note`).

Why: each item is a place where one database was timed on other work than another (a request count, a connection, an index, a conversion, a count), or a record that no longer said what ran.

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

### Amendment of 2026-12-22: read by key and change by key with 8 clients (Refs #898)

Two cells are added for every engine: `D01.8clients` and `D04a.8clients` (class `bounded`). Eight clients start at the same time, after each has warmed up on its own share of the operations. Each client then goes round its share until 10 s have passed (and at least once), because one pass over the list is shorter than the time eight clients take to start. Throughput is the completed operations over the wall clock from the first client's start to the last client's end. Latency is the service time of one operation, retries included. A write that the engine refuses because another client is writing is sent again inside the clock (at most 200 times, counted on the row as `write_retries`). Every distinct answer is checked after the clock. A client is a process where the engine lets several processes use one database, else a thread of the one application (`client_mode` on the row). The clients and the engine stay inside the cell's cores and memory limit. The existing one-client cells keep their ids, meaning, and figures. The code is `experiments/client_runner.py`. In a mixed pass the 8-client cells run in a second part, on bigger workers (`mixed_pass.py --part clients`, the kit label `mixed-par-clients`): one client has one fast core and eight clients have three, so a database is compared with other databases at 8 clients and never with its own 1-client row.

The keys of the change cell are disjoint between operations, so the final state must equal the oracle's for every key: an update that was lost shows as an old value.

## Amendment of 2026-12-22: memory, disk, and CPU numbers that mean the same for every kind of database (Refs #901; added before any timed run of the next pass)

A row carries two memory figures, read inside the cell process once per second from `memory.stat` of the client scope and of every container of the cell, added at the same tick (`experiments/memory_peak.py`, `Meter`): `mem_owned_mib`, the peak of anonymous plus shared memory (heaps, buffers, `shared_buffers`), and `mem_file_mib`, the peak of the file cache (mapped and read files), never added to the first. A Java heap counts as the memory the JVM touched, not the live size; a mapped file counts as file. The peaks start after the harness's own work (the copy of the store, its hashes, the start of the engine), and the last sample is taken before the engine closes. The limits and the queue still use the cgroup peak with the cache (`cgroup_peak_mib`, what the kernel enforces); it is not called memory on a page. The heap or buffer-pool setting stays in `settings`, with the rule that chose it. `min_limit_mib` is the learned peak the cell's limit came from. Disk is one number, `store_bytes`: the blocks allocated after a clean close of the build, by one helper for files and for container volumes (`store_apparent_bytes` keeps the length where an engine had one). CPU is `cpu_window_s` (client plus server over the timed parts only, marked right outside the timed loops), `cores_used` and `cpu_ms_per_op` per timed operation; a lane with no clean timed loop (key-value, lifecycle, the ingest cells) prints none; `cpu_s` and `server_cpu_s` remain whole-run covariates. Where this file promised other memory, disk, or CPU figures, only the above are measured.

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

- **Databases.** ArcadeDB 26.12.1 (Python wheels 26.12.1.post1) in four versions, ArangoDB 3.12.15, SurrealDB server 4.1.5 and embedded (Python SDK 3.0.0), and HumemDB 0.8.1. References: MongoDB 9.0.9, PostgreSQL 19.0, and SQLite 3.55.0. No other class named above runs.
- **Cores.** No run is pinned to cores of its own. Every run is placed on all performance cores, with a CPU quota (with a period of 10 milliseconds): 2 CPUs for a one-client cell (six side by side on the benchmark host). The 8-client cells run one at a time, with 6 CPUs for the clients and 6 for the server. This replaces the pinned workers and cpusets named above.
- **Runs.** One mixed pass over all lanes, permuted, with no solo pass. A cell gets 3 valid runs, or 5 when the first 3 differ by more than 5 percent. The figure of a cell is the median of those runs, printed with the smallest and the largest one. The run counts per side named above (5 or 20) are not used.
- **Comparing two figures.** Rule B1 of `docs/preregistration-draft.md`: the ranges do not overlap and the ratio is at least 1.3. The shared rules are in `docs/methodology.md`.

## Amendment of 2026-12-26: how the ArcadeDB server receives rows (Refs #1026; added before any timed run of the next pass)

The load and D03 send `BEGIN; INSERT INTO Work CONTENT :rows; COMMIT;` as one `sqlscript`, 1,000 documents bound as data per request, and reads go to `/query`. One request is one transaction. Before, each was a `sqlscript` of one `INSERT` per record. The answer is one small row, as before, not the inserted records. No query answer, limit, or data changes.

## Amendment of 2026-12-27 for the EX63 small pass (Refs #794, #1063, #1064, #1066)

For run 26.12.1, this amendment replaces the earlier client and worker counts before calibration and timing. Each test uses one client, whether the database runs in the client process or on a server. Up to four tests share the eight performance cores. Each client has a CPU quota of two cores. An embedded engine shares that allowance. A separate database server gets its own two-core allowance. The [run kit](../../research/studies/small-pass-20261227/README.txt) specifies the memory limits and the thread checks.

Before timing, [#1081](https://github.com/humemai/mmdbbench/issues/1081) supersedes all earlier repetition counts and spread triggers for this pass. Each cell and its A/A copy independently target three valid runs. Replace attempts invalidated by documented interference. Keep valid variability and report the median and range. Existing correctness and failure rules still apply.

For new runs, [#1104](https://github.com/humemai/mmdbbench/issues/1104) supersedes the earlier HumemDB pin with 0.10.0. The [registered 0.8.1 study](../../research/studies/small-pass-20261227/README.txt) retains its original inputs. Qualify the new release separately before timing.

For new runs, [#1102](https://github.com/humemai/mmdbbench/issues/1102) moves the HumemDB pin to 0.11.0, with vector indexes at 8 bits per dimension. Qualify the new release before timing.

## Amendment of 2026-12-28 for new runs

For new measurements, the [JVM heap policy](../../docs/methodology.md#jvm-heap-policy-for-new-runs) sets `-Xmx` to half the nominal per-cell budget rounded down to whole MiB, capped at 26 GiB. ArcadeDB uses this ceiling in embedded and served deployments, including the native builds for parity. The original amendment set `-Xms` for Elasticsearch alone. Earlier measurements retain their original settings. All other protocol settings stay in force.

## Amendment of 2026-12-29 for new runs

Under [#1153](https://github.com/humemai/mmdbbench/issues/1153), the harness omits `-Xms` for Elasticsearch too. Keep the same `-Xmx` and total budget. Record the single-node startup warning about possible heap resize pauses and include such pauses in measurements. Recalibrate before timing.

For fresh runs, apply the [updated package pins](../COMPARATORS.md#fresh-comparison). Earlier registrations keep their original versions.

## Amendment of 2026-12-31: 1, 2, and 4 clients, 10 s warm-up and 60 s (Refs #1065; added before any timed run of the next pass)

`D01`, `D04a` (class `bounded`), and every analytical query `D08` to `D19` run with 1, 2, and 4 clients (`D01.1clients`, `D01.2clients`, and so on), one client through the same driver as more, each with a warm-up of at least 10 s (and at least one pass of the client's share) and a measured window of 60 s. An analytical query with fewer bindings than clients repeats its bindings so that every client has one, and every distinct answer is checked against the expected result. These counts and this window replace those of the amendment of 2026-12-22 (8 clients, a warm-up of one pass, 10 s). `D01.1clients` and `D04a.1clients` replace the fixed-list cells `D01` and `D04a`. An analytical query keeps its cell of one query after another (cold time and latency) beside `.1clients`, which gives its throughput. The reasons are in `docs/decisions.md` (2026-12-31). No measured read starts after the window. In a mixed pass every cell whose name has a client count, 1 included, runs in `--part clients`, so that all counts have the same CPU quota (three physical cores for the clients and three for a server); the cell of one query after another runs in `--part one` (two cores).

## Amendment of 2027-01-01: two cores for a test with a client count (Refs #1065; added before any timed run for publication)

A test with 1, 2, or 4 clients has two physical cores of CPU time, and the database server and all of the test's clients share them. Four tests run at once on the eight performance cores of the benchmark host. This replaces every earlier statement of this registration about the cores of a test with a client count, or about how many run at once. A database whose server still has a container of its own is not planned or timed with a client count until it has moved into one container (#1112). For each client count the lane queues one A/A copy, of its shortest test with that count, permuted with the others. The workloads, the client counts, and the windows do not change.

## Amendment of 2027-01-01 for new runs: one retry limit, and the ArcadeDB heap

In the SurrealDB load, a write that the database reports as a conflict, with nothing committed, is sent again at most 200 times (before: 7); the wait grows by 0.5 s per retry up to 3.5 s. The deployment table above says `heap 75 percent of the budget` for ArcadeDB. That has not held for new runs since the amendment of 2026-12-28: the heap is half the budget, capped at 26 GiB.

## Amendment of 2027-01-01: MongoDB inside the test's one container (Refs #1112; added before any timed run that uses it)

`mongod` runs in one container with the harness, with one memory and CPU budget: a child of the driver in the pinned image, listening on the same port, with the version, server flags, write concern, journal commit interval and WiredTiger cache of the registration, and `mongoimport` runs beside it in the same container. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The container has the host's cgroup namespace, where `mongod` reads no memory limit, so the harness sets the defaults that `mongod` derives from memory to what they were under the server's own limit (`table_lanes/mongo_server.py`): `internalQueryMaxMemoryUsageBytesPerOperation`, `tcmallocMaxPerCPUCacheSize`, `planCacheSize` (given in MB, not as 5 percent), `spillWiredTigerCacheSizeMaxMB`, `maxIteratorsMemoryUsagePercentage`, and `queryMemoryLoadSheddingHighMarkPercent`. The last is a whole percentage of the host's memory, so its mark differs from the earlier one by up to half a percent of the host's memory. `hostInfo` reports the host's memory.

## Amendment of 2027-01-01: the SurrealDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

`surreal start` runs in one container with the harness, with one memory and CPU budget: a child of the driver in the pinned image, listening on the same port, with the version, server flags, RocksDB path `sync` option and `SURREAL_MEMORY_LIMIT` of the registration, now as the caller's user. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The server sizes its block cache and value log files from the memory limit of the container, which is now the test's limit: on 4.1.5 they are the same with the host's cgroup namespace as with one of the server's own (measured at 2 and 8 GiB).

## Amendment of 2027-01-01: the ArcadeDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

Both ArcadeDB server builds run in one container with the harness, with one memory and CPU budget: a child of the driver, listening on the same port, with the release, `bin/server.sh` and `JAVA_OPTS` or the native executable and its arguments, heap, query limits and `txWalFlush` of the registration, now as the caller's user. The container is the pinned server image with the glibc runtime of the harness's Python copied in (`experiments/Dockerfile.glibc`); the server's files are unchanged and it does not load those libraries. Two options name folders and nothing else: `arcadedb.server.databaseDirectory` (the data directory of the run) and `user.home` (the server's working folder, which holds a copy of the image's `config`). A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The heap, the page cache, the CPU count and the JVM's final flags are those of the server's own container (on 26.12.1, both builds, at 2 and 8 GiB; only the JVM's `SharedBaseAddress` differed).

## Amendment of 2027-01-01: the ArangoDB server inside the test's one container (Refs #1112; added before any timed run that uses it)

The ArangoDB server runs in one container with the harness, with one memory and CPU budget: a child of the driver, started by the pinned image's own entry point, with the release, the flags, the memory and core settings (`ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY`, `ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES`, `OMP_NUM_THREADS`, the thread pool flags), and the durability settings of the registration, now as the caller's user. The container is that image with the glibc runtime of the harness's Python copied in (`experiments/Dockerfile.glibc`); the server's files are unchanged and it does not load those libraries. An empty data directory gets its root user from the image's own initializer, as the entry point does, and the entry point's temporary server is not started. A store is a directory in the work folder instead of a Docker volume, saved by a clean stop after the load and copied and dropped from the page cache for each run; a store that an earlier harness loaded into a volume has to be loaded again. The rows' memory peak, CPU time and disk bytes are the whole test's, the driver included (`budget_shared`), and carry no `server_*` figure except the out-of-memory flag. The 477 options of `/_admin/options` are those of the server's own container at 2 and 8 GiB with 2 cores; only the two folder paths differed.

## Amendment of 2027-01-01: the HumemDB server joins the roster (Refs #1102; added before any timed run of the next pass)

`humemdb_server`, the HumemDB server, joins the roster of this lane (`small_pass.ROSTER`) right after HumemDB embedded, so the next pass runs it and shows it in a row of its own. It runs the cells of the embedded `humemdb` class, those with 1, 2, and 4 clients included. The client and the server are in the test's one container with one memory and CPU budget. The cells are added before any timed row of theirs. The sealed kit `small-pass-20261227` keeps its registered engines and does not run it.
