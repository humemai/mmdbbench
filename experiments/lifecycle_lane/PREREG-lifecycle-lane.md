# Pre-registration: the lifecycle lane, small size, growth, restart, kill and continue

Status: written before the first run of the harness and before any timed row. Refs #118 (design, section 3.11 of `docs/next-design.md`, with 3.0 for the durability class, 3.6 for the shared Caselaw manifest, 6.1 for the roster and 6.6 for the durability settings), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the key-value lane's registration (`experiments/key_value_lane/PREREG-key-value-lane.md`) and through it the table lanes' (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

Items marked PLACEHOLDER are values that the design leaves open or that need a measurement or a file that does not exist yet. They are parameters of the code, not decisions, and they are listed again in section 12. The harness runs with any value; the registration freezes them.

## 1. Question

For each engine in the one class, `bounded` (and the `kill` workload also at `strict`, the check cell): what does a long-lived store cost as it grows through ten steps of insert, update, delete, expire and maintain (load rate, size per live row, space after maintenance, drift of three fixed probes, recall drift where a vector model exists), what does a clean restart cost cold and warm, and what survives a SIGKILL of the process that holds the engine, judged by an acknowledgement log against a model of the exact live set, under the invariants INV1 to INV8? Engines are compared inside the lane and only in the lane's own table. No figure of this study ranks the lifecycle lane against another lane (design 3.11).

## 2. Data: `kind: standin`

- The real data are the Caselaw single-vector set of the shared manifest (design 3.6), as nested prefixes: small 1,000,000 rows and large 3,000,000 (our derivation, labelled). The real vectors are not downloaded by this harness. Until they are, the source is a seeded synthetic stand-in of the same shape: an integer case id, the four real attribute names (`court_full_name`, `court_jurisdiction`, `court_type`, `date_filed`) and a vector of a small dimension (16 by default; the real set has 1,536). `kind: standin` is written in `inputs.json`, in the header of every schedule file and on every row of every kind (cell rows, step rows, kill rows, series rows). A row of the stand-in is never a data row of the study. The sizes of the profiles `small` and `large` are 1,000,000 and 3,000,000 rows, as the design, and the profiles `smoke` and `micro` exist for the tests and the smoke only. PLACEHOLDER: the reader of the real manifest (`StandinSource` has the same interface; the real one is not written).
- A row is a function of (seed, id, version): the attributes and the vector come from `splitmix64` of the three, so the engine, the model and every check derive the same bytes without a file. Version 0 is the row as inserted. An update writes the next version: it redraws the court, jurisdiction and type from the seeded court table and redraws the vector; `date_filed` of a case never changes (it is the case's own date, and the expiry cutoff depends on it). The twelve courts are named `Standin Court 01` to `12` with a skewed share (1 over rank), so that nothing here is a real court.
- Seed 20261203, as every lane. The schedule file is the artifact, not the seed: `make-inputs` writes `schedule-growth.jsonl.gz` and `schedule-kill.jsonl.gz` with deterministic bytes (gzip with a zero timestamp, sorted keys) and `inputs.json` holds the bytes, the number of operations and the SHA-256 of each. `check-data` verifies them before any `prepare` or run.

## 3. The schedule

The churn of design 3.11 as data, drawn by `random.Random` seeded with `<seed>/lifecycle_lane/schedule` from the sorted live ids, so dict order cannot change it. One operation is one transaction, numbered from 0.

| kind | what | when |
|---|---|---|
| `insert` | the next ids of the manifest order, in batches of 100 (the batch size is part of this registration) | every step: 10 percent of N |
| `update` | one live row, a new version | every step: 2 percent of the live rows, after the inserts |
| `delete` | one live row by id | every step: 1 percent of the live rows, after the updates |
| `expire` | delete by `date_filed` cutoff; the cutoff is the date of the row at the 1 percent rank of the live set, so about 1 percent of the live rows go | steps 3, 6 and 9 |
| `maintain` | the engine's documented compaction command; `cannot` where none exists | after steps 5 and 10 |
| `checkpoint` | the engine's checkpoint (the vector index build where the engine has one) | only in the kill life, after every step |

- The mix 10 : 2 : 1 is a designed mix (evidence designed) and a parameter (`Params.mix`); the sensitivity pilot at 10 : 5 : 5 on two engines is the same code with `mix=(10, 5, 5)` and is reported as a sensitivity, not as a row.
- Timing: a seeded sample of 1,000 operations per kind per step (`timed_per_kind`) is marked timed, the rest are applied untimed in the same order, so the state is identical for every engine. `expire`, `maintain` and `checkpoint` are always timed. The timed unit of `insert` is a batch of 100 rows (decision 1).
- The kill life is the first three growth steps with `maintain` and `checkpoint` after every step, so that all five windows exist; it has no restart step (decision 7).

## 4. The model and the acknowledgement log

- The model replays the schedule and holds the exact live set and the version of every live row after every operation number: `after(k)` is the state after the first k operations. One forward pass records an order-independent digest and the count of write transactions after every k. A state read back from an engine is matched to a prefix by its digest and then compared exactly (a digest collision cannot pass). A test compares the model with an independent replay by plain dict at many operation numbers, forwards and backwards.
- The acknowledgement log is a side file opened `O_APPEND`. The harness process appends the operation number with one `os.write` on the descriptor, with no Python buffer, only after the worker returned success for the operation. After a restart it appends `R <p>`, the prefix the restart check found present. Nothing is synced: a process kill leaves the operating system's file cache intact, which is all the log needs. A test reads the file with no close or flush in between, and a test refuses an acknowledgement for an operation that the engine rejected.
- The count of operations that count as acknowledged for the next kill is the larger of the prefix that the last restart check found present and the highest acknowledgement written since, so that a loss is counted once (decision 9).
- Every write transaction also moves one unit between two ledger rows `a` and `b`. Their sum is constant (INV4), and `a` equals its base plus the count of write transactions of the present prefix, so a transaction that is present in the records and absent in the ledger, or the reverse, is seen (decision 2).

## 5. Kill and continue

The fault is SIGKILL, from outside, of the worker process that holds the embedded engine. The worker is a Python process (`lifecycle_worker.py`) that holds one engine and answers one JSON line per request; the harness process keeps the model and the log and is never killed. The harness kills only the pid of a worker it started, by `os.kill(pid, SIGKILL)` and a wait on that process. There are no internal fault points: the lane is black box (design 3.11).

- Five windows: a `batch insert`, an `update`, a `delete batch`, the `maintenance` command, and an `index build or checkpoint`. One life of the first three growth steps is killed at 10 seeded points, two per window (`plan_kills`; a window with fewer operations than its share gets them all and the shortfall is written on the row, never padded). The plan of the design is 5 lives at the small size (50 kills) and one life of 10 kills at the large size, per engine. The counts are sized by the host's time, not by statistics.
- A kill point is an operation number and a fraction in [0, 0.9) of the median duration of that kind of operation so far: the harness sends the operation, waits that long for the answer, and then sends SIGKILL. The kill lands `in flight` (the operation is unacknowledged and may or may not be present: INV8) or `after acknowledgement`; the row says which.
- After each restart the harness times the kill to the first answer, checks INV1 to INV8 and continues with the unacknowledged operations reissued: it resumes at the prefix it found present, so a lost acknowledged operation is reissued too (decision 9). A state that is not a prefix of the issued order ends the life with the failure on the row.
- The invariants are those of design 3.11. INV1: the engine opens with no manual step (an open that fails is `needs manual step`, a failure). INV2: the lost acknowledged count must be 0 to pass at `strict`; at `bounded` the lost operations must be the last ones before the kill and fit the engine's disclosed window, and the count is printed. INV3: what is present is a prefix of the issued order, a failure otherwise. INV4: no transaction partly present (a record whose parts disagree with its own version, a ledger that disagrees with the records, or an insert batch partly present), a failure otherwise. INV5: an id deleted and acknowledged does not come back, a failure otherwise. INV6: the vector index agrees with the records (a search returns only live ids and the recall over the present set stays at or above a floor fixed beforehand, 0.9, PLACEHOLDER); `does not apply` without a vector model. INV7: the native integrity check where there is one (SQLite: `PRAGMA integrity_check` and the count by each index), otherwise a full scan (DuckDB: count against distinct ids); `no check` otherwise. INV8: operations present but never acknowledged are counted and allowed.

**What a process kill cannot show.** A SIGKILL leaves the operating system's page cache intact, so data that reached `write()` survives even where no sync was made. The kill shows in-process buffering (a buffer not yet written, group commit, a journal interval, a Redis with snapshots only), atomicity and recovery. So a process kill cannot show the fsync difference: a test that kills the process cannot tell a synced commit from an unsynced one, so it cannot verify strict. The page says so beside every kill result, and the word it uses is never `durable`: a result reads `no loss in N kills` (or what was lost). Power loss is parked (design 3.11). The row of every kill cell carries this sentence (`process_kill_note`).

**Test doubles.** `lifecycle_engines.DOUBLES` holds four engines with a deliberate fault, named `double-buffered` (acknowledges a write still in a process buffer, flushed every 7 operations, although the class is strict; the test sets `LIFELANE_DOUBLE_FLUSH`), `double-gap` (an acknowledged update that is not applied), `double-resurrect` (an acknowledged delete that is not applied) and `double-torn` (half a batch committed, a wait, then the rest). They exist so that the tests can show that the oracle catches a lost acknowledged write, a gap, a return of a deleted id and a torn batch. A double is never a roster engine: every `double-` row says `engine_kind: test double` and the command line refuses one without `--allow-doubles`.

## 6. What one growth life measures

Per step (`run_growth`): the step's operations in order, then, in this order: the state is settled (a wait, PLACEHOLDER, 0 in the smoke), the size is read, the probes run, the whole state is read back and compared with the model (untimed), and at steps 5 and 10 the clean restart runs. The row of a step has `kind: standin`.

| Measurement | How |
|---|---|
| load rate per step | rows in the timed insert batches over their time in the engine |
| size | bytes of every file in the data directory after the step has settled (data, index and log), and per live row |
| space after maintenance | size before and after the maintenance command, and its time, with the name of the form |
| probes | point get by id over a seeded draw of live ids (200), a count by court over the five largest courts, and where a vector model exists the filtered top-10 of 100 held-out queries; each answer is checked against the model (a wrong answer makes the cell `wrong`) |
| vector recall drift | recall@10 against exact answers recomputed per step from the live set (squared L2, ties by the lowest id, a `court_type` filter); a deleted id that returns is `wrong`; `does not apply` without a vector model, with the reason on the row |
| clean restart (steps 5 and 10) | stop time; reopen time to the first answer warm (the page cache as the run left it) and cold (the data files dropped with `posix_fadvise` and the residency read back with `mincore`; cold is verified if at most 0.1 of the pages are resident, PLACEHOLDER); the answer (count, ledger, the versions of 20 ids) must equal the one before the stop |
| memory after restart | `RssAnon` and `RssFile` of the worker before the stop, after the first answer and at idle; heap after a forced collection for JVM engines (none runs here) |
| recovery after a kill | time from the kill to the first answer, whether a manual step was needed, the lost count, the torn count and the invariants |

Per-step series are reported, not one average: a step-10 figure and the ratio of step 10 to step 1 with a bootstrap interval over the runs (2,000 resamples, seed 20261203; one run has no interval), and the drift of every probe against step 1 of the same run. The tables are generated from the rows by `lifecycle_cli.py series` (`series.csv`, `measurements.md`) and never typed. One data directory on the same disk is used for every engine; the smoke runs in a temporary directory, which can be tmpfs, and then the cold column says `verified_cold: false`.

## 7. Engines and the durability class

Every cell runs in the one class of design 3.0, `bounded`, configured explicitly from the `bounded` table of 6.6, and the `kill` workload also at `strict` (the strict column of 6.6, the check cell). Durability class: the next run's class is `bounded`, with a small `strict` check cell per write lane (design 3.0 and 6.6, #353). The engine rows of this file still name the `strict` settings of the earlier registration until the kit follows (#354); where they differ, the design wins and this file is edited first. (A test compares the table in `lifecycle_engines.DURABILITY`, whose first column is the engine default, information and never timed, with the page, row by row). The real setting is read back from the running worker onto the row; a read-back that differs from strict makes the cell `not run`. `stricter` is written on the rows of an engine that syncs at every commit with no setting to turn that off (DuckDB, LadybugDB, Neo4j and Chroma); an engine that cannot reach strict gets the outcome `class unreachable` and a row (LanceDB); an engine whose settings are not read (Qdrant) gets the flag `settings not read`.

| Engine | Class here | Settings |
|---|---|---|
| SQLite (the stock `sqlite3` of the Python build) | in-process, runs | WAL; `synchronous=FULL` (strict, set explicitly); records and attributes only: the vector part is `does not apply` (SQLite without sqlite-vec) and the row says so |
| DuckDB (when the package is installed) | in-process, runs | fsync at commit with no setting to turn it off, so it is flagged `stricter`; maintenance is `CHECKPOINT`, which returns no space; no vector part (without the vss extension) |
| ArangoDB, ArcadeDB, Chroma, CrateDB, LadybugDB, LanceDB, Memgraph, MongoDB, Neo4j, PostgreSQL, Qdrant, Redis, SurrealDB (embedded and served) | stubs | every cell is a row with outcome `not run` and the reason, with the class flag of 6.6; never filled in from documentation |

- The check that strict means one sync per commit (a count of `fsync` and `fdatasync` calls against commits in a short untimed pass, design 3.0) is not built. Until it is, strict is shown as read back and not as verified. PLACEHOLDER.
- The engines are asked their own forms (native `UPDATE`, the engine's delete by predicate, its compaction and checkpoint commands) and the row names them (`forms`).
- Before any figure is published, the statements and errors of every engine that shows a gap or an unfavourable figure are shared with that engine's maintainers (design 3.0, "Before a result is published"). That step is outside this harness.

## 8. Cells and the passes

Cell ids are `backend/lifecycle/scale/workload@durability`; the lane is `lifecycle`; the workload is `growth` or `kill`; every cell runs in the one class, `bounded`, and the `kill` workload also at `strict`. The solo pass and the two-slot parallel pass are the table lanes' own code (`table_driver`, `table_core`, `table_analyze`, with the lane name set to `lifecycle`): n=5 solo, n=20 per side in the parallel pass (every cell is an OLTP cell for the pass code, as the other lanes), two slots, five neighbour classes, Latin squares, anchors, the A/A control, the verdict rules of `PREREG.md` section 9. Constants: `W=3`, cap 300 s, `K_BOUND` 3.2, bound floor 0.03, NOT-DECIDABLE limit 0.10, `AA_BAND` 0.03, 10000 bootstrap resamples, seed 20261203. The decision metrics of a growth cell are the median of the timed per-operation medians (`median_ms`) and the median load rate (`ops_per_s`); of a kill cell, the median recovery time (`median_ms`). A lifecycle cell is disk-bound and memory-bound, so its parallel verdict will often be UNDECIDED or FAIL, and it is printed as it comes (design 3.11). The cap of 300 s of the shared envelope applies to one operation of a growth life; a life of many operations is many such operations.

## 9. Ingest

The lane has no bulk path: the growth inserts are batches of 100 through the normal write path, in the strict class, as the design says ("insert ... in batches of 100"). The bulk-load path of design 3.0 belongs to the lanes that load a data set once; this lane's load is the growth.

## 10. Reuse

The shared pieces are imported: the shared helpers and constants (`table_core`: seed, hashing, manifest check, row append, statistics), the engine interface (`table_engines.Engine`, extended by `LifeHandle`), the run envelope (`table_cells.run_envelope`: covariates, open, settings read-back, errors as results, one row), and the passes. The 26.12 lifecycle code of the repository was read and not reused: `l5_lifecycle*.py` times open and close of ArcadeDB sessions and `l6_restart.py` and `e3_recovery.py` restart and kill a container or ArcadeDB's embedded engine under their own harness, with no model and no acknowledgement log; none of them is a black-box kill of a worker with an oracle, and they stay as they are.

## 11. What the tests show

Fast and offline: the parameters against the design page; the schedule (seeded, same bytes, the mix, the sample, the cutoff); the model against an independent replay; the log; each invariant on a constructed state; real SIGKILLs of workers that hold SQLite at 10 seeded points in strict with no loss, a deliberately lossy test double (a simulated unflushed buffer that acknowledges early) whose lost count and lost suffix the oracle reports and for which INV2 fails, a gap (INV3), a returned deleted id (INV5) and a torn batch (INV4); the growth life and every measurement column; the durability table against 6.6; the series; the shared passes; this file against the code.

## 12. Decisions of the harness author, and placeholders, to confirm before the freeze

1. An operation is one transaction. An insert is a batch of 100 rows, so the timed sample of insert is 1,000 batches, and the load rate is the rows of the timed batches over their time. The design says "1,000 single-row operations per kind"; an insert of one row is not one of the design's batches.
2. The two-row ledger of INV4 moves one unit in every write transaction (insert, update, delete, expire) and is part of the timed transaction for every engine alike.
3. An update redraws the court attributes and the vector and keeps `date_filed`; the version counter is the model's.
4. The expiry cutoff is the date at the 1 percent rank of the live set at that point of the schedule; ties on a date may remove fewer rows.
5. The probe set has a fixed definition (200 point gets, five courts, 100 held-out queries with a `court_type` filter) and its ids are drawn per step by the same seeded function from the live set at the end of that step, because a fixed list would be mostly deleted by step 10. The queries are the same at every step.
6. The recall target of 0.95 with the smallest breadth that reaches it is the vector lane's rule; its tuning is not built here. The vector path of the worker and the probes (exact answers, recall, a returned deleted id) is tested with a stand-in worker and with the pure checkers; no engine of this harness has a vector model yet. PLACEHOLDER: an engine with a vector model (SQLite with sqlite-vec, DuckDB with vss) and its search breadth.
7. The kill life maintains and checkpoints after every step so that the windows 4 and 5 exist in the first three steps; the design runs `maintain` after steps 5 and 10 only. The growth life follows the design.
8. The delay of a kill is a seeded fraction of the median duration of that kind of operation so far (0.002 s before one is known), so the kill is inside the operation or just after its acknowledgement. Both are valid points and the row says which.
9. After a restart whose check found the prefix p present, the life resumes at p. A lost acknowledged operation is reissued by the harness so that the model stays the truth, and the next kill counts as acknowledged only the larger of p and the later acknowledgements. A state that is no prefix ends the life.
10. Single writer, one worker per life, one JSON line per operation. The round trip is outside the clock: the worker times the engine call only and builds the payload before the timer starts.
11. Cold is `posix_fadvise` plus a residency read by `mincore`; the threshold 0.1 is a PLACEHOLDER. Warm runs first and cold second, and the engine stays in the cold state for the steps that follow.
12. Size is the bytes of all files of the data directory, including the log, after the settle wait (a PLACEHOLDER, 0 here; the study sets it from a measurement).
13. The strict fsync count (design 3.0, 8.3) is not built. PLACEHOLDER.
14. The reader of the real Caselaw manifest, the real sizes of the kill plan per engine and the number of lives (5 at small, 1 at large) are parameters, and the 3,000,000 prefix is our derivation as in the vector lane. PLACEHOLDER.
15. Interval method of the series: bootstrap of the median over the runs, 2,000 resamples; the series is not a verdict.
16. n per side in the parallel pass is 20 as the other lanes; the design page says n=5. The choice belongs to the registration.

## 13. Not claimed

No figure here is a row of a run until its own registration says so, and no row of the stand-in is ever a result. Nothing about sizes above the small size, nothing about replication, power loss, backup, upgrade or native expiry (parked, design 3.11), and nothing about the fsync difference: a process kill cannot show it, and a pass says `no loss in N kills` for the kills that were made.
