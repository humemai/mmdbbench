# Pre-registration: the vector lane, small size

Refs #118, #195, #265. This file is committed before any code of the harness. Every rule below is fixed before any row of the lane exists. A later change is a new commit that says what changed and why, made before the data it affects runs.

## 1. Data: published files exactly

| Dataset id | Base | Queries | Ground truth | Metric of the published scores |
|---|---|---|---|---|
| `wiki768` | first 1,000,000 rows of the 35,000,000-row Cohere Wikipedia base file (768 dimensions, fp32) | the 5,000 published queries | `wikipedia-1M`, 100 neighbours per query | inner product (the file stores the negated inner product; the vectors are not unit length) |
| `caselaw1536` | first 1,000,000 rows of the Caselaw single-vector base file (1,536 dimensions, fp32) | the first 5,000 of the 89,812 published queries | `caselaw_gt_1M`, 100 neighbours per query | squared L2 (the vectors are unit length) |
| `sift1m` (comparison) | the 1,000,000 SIFT1M base vectors (128 dimensions) as shipped in the ann-benchmarks file | all 10,000 queries | the published neighbours and distances of that file | L2 (not squared) |
| `deep96` (comparison, large only) | the 9,990,000 base vectors of the ann-benchmarks `deep-image-96-angular` file, as shipped, no normalisation in our code | all 10,000 queries | the published neighbours and distances | angular, 1 minus cosine |

- The two prefix base files are not header-patched: the header says 35,000,000 or 7,414,023 rows and the file holds 1,000,000. The reader takes the row count from the file size (`(bytes - 8) / (4 * dimension)`) and never from the header, and it fails if the file size and the requested prefix disagree.
- Every file is checked against the manifest of the shared vector data (size in bytes and SHA-256) before a run. A mismatch stops the run. The run's manifest names each file with its size and checksum.
- The Caselaw query count (5,000 of 89,812) is the first 5,000 published queries, in file order. This is a count decision, not a data change, and it is the same for every engine. The Wikipedia, SIFT and Deep counts are the whole published sets.
- `deep96` has no small size: its published file is 9,990,000 vectors. The harness reads it and the schedule of this pass leaves it out.

## 2. Query and scoring

- Top-10, unfiltered, one query at a time from one client thread, `k = 10`.
- Recall@10 by score. For query `q`, the threshold is the published score of its 10th neighbour plus a tolerance. A returned id counts as a hit when its exact score, computed by the harness in float64 from the stored base row and the query, is at or below the threshold. A repeated id counts once. A missing or out-of-range id is a miss. Scores are in the published convention (smaller is better: negated inner product, squared L2, L2, 1 minus cosine).
- Tolerance, absolute: `wiki768` 1e-4 (the published answers swap near-tied neighbours between sizes by up to 9.5e-6 and the recomputed scores differ from the stored ones by up to 1.8e-5); `caselaw1536` 1e-5 (recomputed differences were at most 1.2e-7); `sift1m` and `deep96` 1e-3 (the ann-benchmarks epsilon).
- Recall target: 0.95 for every engine and dataset.

## 3. Index build and the one tuning knob family

- Every engine builds its index with its documented defaults and nothing else: no build parameter is set by the harness except what the engine requires (dimensions, metric). Resource fitting is not tuning and is the same rule for all engines: the memory setting that the engine documents for bulk builds is sized from the cell's memory cap (PostgreSQL `shared_buffers` 25 percent, `maintenance_work_mem` 50 percent and `effective_cache_size` 75 percent of the cap, DuckDB `memory_limit` 80 percent, ArcadeDB JVM heap 16 GiB), and the thread count is the number of cpus of the cell's slot. The container's `/dev/shm` (`--shm-size`) is sized as `maintenance_work_mem` plus 1 GiB, because the parallel HNSW build of pgvector takes a shared memory segment of `maintenance_work_mem` there; this is part of resource fitting, not a build parameter. (Added after the first solo repetition of the pgvector cells failed with `DiskFull: could not resize shared memory segment` at the default 64 MB `/dev/shm`; no pgvector row had been measured, so no data this affects exists.)
- The one tuning knob family is the search breadth: `hnsw.ef_search` for pgvector, `hnsw_ef_search` for DuckDB `vss`, and the `efSearch` argument of `vectorNeighbors` for ArcadeDB. An engine with no breadth knob (SQLite `sqlite-vec` is an exact scan) runs once, its recall is read as measured, and the cell says why there is no breadth. An exact-scan arm times a fixed random subset of 200 queries for every dataset (the same rule for all datasets and all exact-scan arms): the 200 are drawn from the cell's queries by the registered seed 20261203 and the dataset id, kept in file order, and are the same in every repetition, mode and slot; the warm pass is the first 20 of them, the timed pass all 200, and the row records `query_subset`. Its recall is read as measured on the subset (1.0 for an exact scan, up to ties). Amendment, written before any row of this arm exists: no `sqlite_vec` row was ever measured (the first solo repetition of the Caselaw cell was stopped after 80 minutes without writing a row, because a full pass of 5,000 queries over 1,000,000 rows of 1,536 dimensions takes hours for each of the 9 runs of the cell).
- The ladder of breadths is fixed here and never derived from one engine's results: 10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96, 128, 160, 192, 256, 320, 384, 512, 640, 768, 1000.
- Operating point: the engine's own smallest breadth on the ladder at which recall@10 is at least 0.95 over the cell's queries. The calibration is one untimed pass per breadth, from the bottom of the ladder up, stopping at the first that reaches the target. If none does, the outcome is `not reached`, printed with the best recall and the breadth that gave it, and the cell is not shown as a speed.
- The calibration runs in the first solo repetition of a cell. Its operating point is stored with the row and used by every other repetition of that cell, solo and parallel, so that a verdict compares the same work. Every repetition measures its own recall at that breadth and records it; a repetition below the target is flagged and stays a result.

## 4. Engines of the first cut

| Arm | Engine | Notes |
|---|---|---|
| `arcadedb_native` | ArcadeDB embedded, native build, JVector index | the `arcadedb` Python wheel; the row records `engine_backend` read from the module |
| `arcadedb_jvm` | ArcadeDB embedded, JVM build, JVector index | the `arcadedb-jvm` wheel; the row records the JVM arguments and Java version read from the running JVM |
| `duckdb_vss` | DuckDB 2.0.1 with the `vss` extension, HNSW | |
| `sqlite_vec` | SQLite with `sqlite-vec` (`vec0`), exact scan | offers L2 and cosine only: inner product is `cannot express`, so `wiki768` is not run for it. No `vec1` arm exists in the repository, so it is not in this cut |
| `pgvector` | PostgreSQL 18 with pgvector 0.8.7, HNSW, container pinned by digest | |
| `qdrant` | Qdrant 1.20.2 (container pinned by digest), HNSW | added by section 11; `hnsw_ef` is the breadth |
| `redis` | Redis 8.12.0 (container pinned by digest), HNSW index of the search module | added by section 11; `ef_runtime` is the breadth |
| `mongodb` | MongoDB 9.0.8 with mongot 1.79.1 (image built from pinned digests), vector search index | added by section 11; `numCandidates` is the breadth |
| `arangodb` | ArangoDB 3.12.14 (container pinned by digest), vector index | added by section 11; `nProbe` is the breadth |
| `ladybugdb` | LadybugDB 0.23.1 embedded, `vector` extension (two-layer HNSW) | added by section 11; `efs` is the breadth; offers L2 and cosine only |
| `tiervec` | extension point | no installable release is read here; the class exists, raises `NotInstalled`, and is not scheduled |

The metric of each cell is the dataset's own metric when the engine offers it: ArcadeDB `DOT_PRODUCT`, `EUCLIDEAN` and `COSINE`, DuckDB `ip`, `l2sq` and `cosine`, pgvector `vector_ip_ops`, `vector_l2_ops` and `vector_cosine_ops`. A different metric is a different problem and is never substituted. For `sift1m` the engines get the L2 metric, and for `deep96` the cosine metric.

## 5. Passes

- **Solo reference:** 3 repetitions per cell, one cell at a time, on cpus 0 to 11 of the benchmark host (the union of the two slots), nothing else running.
- **Parallel pass:** 5 data runs per cell, two cells at once, in slot A (cpus 0 to 5) and slot B (cpus 6 to 11). The cell that ends first runs again and again until the other ends, so the neighbour is present for the whole run; those repeats are never data.
- **Schedule:** fixed by script from a seed (20261203) before any run. The cells are shuffled by the seed and paired by the circle method of a round-robin tournament, so in each of the 5 rounds every cell has exactly one neighbour, no pair repeats, and over the rounds a cell meets 5 different neighbours. An odd count gets a stand-in neighbour for one cell per round (a cell that is not read in that pair). Slots alternate by round with a seeded start, so every cell has 2 or 3 of its 5 runs in each slot.
- **Anchors:** each cell runs once alone in one slot, half in A and half in B, to separate the effect of the narrower cpu set from the effect of the neighbour.
- **Memory cap:** each cell has 24 GiB (a container gets `--memory 24g`), so two cells fit in 48 GiB.
- **Start gate:** both cells of a pair start after one temperature gate (package at most 70 C, wait at most 900 s), as the solo reruns do.

## 6. Figure and verdict

- A run's decision metrics: the median per-query latency at the operating point, the throughput (queries over the wall time of the timed pass), and the load time (ingest plus index build). One untimed warm pass over all queries (the first 20 of the subset for an exact-scan arm, section 3) precedes the timed pass.
- A run's index is the mean over the decision metrics of the logarithm of the value, with the sign turned for the throughput. The cell's ratio is the exponential of the mean index of its 5 data runs minus the mean index of its 3 solo runs. Above 1 is slower in parallel. Intervals are Welch t intervals.
- Bound of a cell: `B = max(3 percent, exp(3.2 s) - 1)`, where `s` is the larger of the cell's own solo standard deviation of the index and the median of that deviation over the cells of the same engine. The same formula gives each metric its own bound. The constant 3.2 and the 3 percent floor are the values of the two-slot study of #195.

| Verdict | Rule, read in this order |
|---|---|
| NOT-TIMED | the cell's outcome is `not reached`, `cannot express` or an error: there is no speed to compare |
| NOT-DECIDABLE | B is above 10 percent |
| FAIL | the 95 percent interval of the ratio lies wholly outside `1/(1+B)` to `1+B`, or that of one metric lies wholly outside the metric's bound |
| UNDECIDED | fewer than 4 valid data runs, or fewer than 3 valid solo runs |
| PASS | the 90 percent interval of the ratio lies inside `1/(1+B)` to `1+B` |
| UNDECIDED | anything else |

- An engine arm is FAIL when at least 20 percent of its PASS, FAIL and UNDECIDED cells are FAIL, PASS when none is FAIL and at least 80 percent are PASS, and UNDECIDED otherwise. A cell may run in parallel only if its own verdict is PASS and its engine is not FAIL.
- There is no interim verdict, and nothing in this study goes on the page.

## 7. Validity

A data, anchor or solo run is invalid and is not read when any of these holds: the cell reported an error or wrote no row; it did not run on its slot's cpus; in a pair, the other slot had a cell running for less than 90 percent of the run, or the two started more than 5 s apart; a container that the study did not start was running; the mean load on the cpus outside both slots was above 1.0 busy core. An invalid run is repeated in the same slot with the same neighbour, at most twice. A solo run is repeated in the same way, in schedule order (the `topup1` and `topup2` phases): a scheduled cell and repetition without a valid row, and with fewer than three rows, runs again. A cell whose first repetition was invalid has no stored operating point, so its repetition 1 is repeated first and calibrates. Throttle time and temperature void nothing: they are recorded for every run (package temperature, throttle counts, busy cores of the own slot, the other slot and the rest, lowest available memory, bytes read and written) and no verdict reads them.

## 8. Rows

One row per repetition, in the repository's result-row schema (`docs/results-schema.md`): `backend`, `lane` (`vectors`), `scale` (`small`), `workload`, `rep`, `engine_version` (and the image digest for a container), `mem_cap`, `error`, plus the fields of this lane: dataset, metric, count, dimension, `k`, target, tolerance, breadth kind and value, recall@10, outcome, latency percentiles, throughput, ingest and index seconds, mode (`solo`, `anchor` or `parallel`), slot, pair id and neighbour.

## 9. Durability class and load path (design 3.0 and 6.6)

- The cell of this lane is a search, which commits nothing, so its `durability_class` is `-`. Its initial load is the engine's documented bulk path and takes no class of its own: each engine is opened in the class `bounded` (the default of the next run), with the setting of design 6.6 set explicitly where the engine starts or opens and never left at the engine's default, and the setting is READ BACK from the running engine before anything is timed. A read-back that differs from what the class asks makes the row an error. The row says what ran: `durability_class_engine`, the setting asked in the words of 6.6 (`durability_setting`), the setting read back (`durability_readback`), the loss window and whether it is within 1 s (`loss_window`, `loss_window_fits_1s`), the engine's row of 6.6 (`durability_design_row`) and the flag (`durability_flag`: `stricter` or `class unreachable`).
- ArcadeDB, native and JVM build: `-Darcadedb.txWalFlush=0` passed when the engine starts (the `jvm_args` of the `arcadedb-jvm` wheel, which the native build turns into `ARCADEDB_NATIVE_ISOLATE_ARGS`), read back with `SELECT settings FROM schema:database` after the database exists. The flag is set at the start, so no `ALTER DATABASE` is involved; a read-back right after an `ALTER` would not be proof (6.6). DuckDB: no relaxed setting exists, so the one cell runs at its only setting and is flagged `stricter`; the row carries the `duckdb_settings()` entries for the write-ahead log, sync and checkpoint. sqlite-vec: WAL and `synchronous=NORMAL`, read back with `PRAGMA journal_mode` and `PRAGMA synchronous`. pgvector: `-c synchronous_commit=off -c fsync=on` on the server's command line, read back with `current_setting`.
- The `strict` setting of each engine is in the table below and is the setting of the class `strict` (`Config(durability="strict")`): `txWalFlush=1`, `synchronous=FULL`, `synchronous_commit=on`. This cut has no write cell to run in it. The insert and delete cells of the lane (rows 5 and 6 of the table of design 3.6) are not built, so there is no `bounded` write cell and no `strict` check cell (the check cell of this lane is the insert); both come with those cells. Until then the class applies to the load, and a page built from this lane's rows has no "What strict costs" table for it.
- The count of `fsync` and `fdatasync` calls against commits (design 3.0) is not built for this lane: the load is a bulk path with few commits, so a count per commit says nothing about it. The counts of 6.6 for the same settings come from the durability audit.
- Milvus has no row in 6.6 and is not in this cut; it gets a row when the registration of its lane freezes (design 8.3, item 20). Chroma and LanceDB have no adapter and are in the table with the words of 6.6 for the day their adapters are written. Qdrant, Redis, MongoDB, ArangoDB and LadybugDB have adapters that the adapter smoke runs on tiny synthetic data against brute-force answers; section 11 puts them in the schedule.

Durability of each engine of the vector roster that has a row in design 6.6, in its words. The class is comparable, not identical.

<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->

| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |
|---|---|---|---|---|---|
| ArangoDB | `waitForSync=false` (collection), `rocksdb.sync-interval` at its default | 100 ms (`rocksdb.sync-interval`, read back) | yes | `waitForSync=true` | none |
| ArcadeDB (embedded and served) | `arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set | OS writeback, no time bound (the settings page lists no flush interval) | no | `txWalFlush=1`, data-only sync at every commit | none |
| Chroma | none: no relaxed setting exposed | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| DuckDB | none: no relaxed setting | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| LadybugDB | none: no relaxed setting found | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| LanceDB | none: class unreachable, to be confirmed with its maintainers | not verified (no sync at commit was counted; no documented background flush) | not verified | none: one cell only | class unreachable |
| MongoDB | write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100 | 100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file) | yes | `w=1, j=true` | none |
| PostgreSQL (all variants) | `synchronous_commit=off`, `fsync=on` | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |
| Qdrant | none: no relaxed setting found | none: about one sync per upsert | not applicable | none: one cell only | stricter than the class |
| Redis | `appendonly yes`, `appendfsync everysec` | 1 s (documented: 'you may lose 1 second of data') | yes | AOF `appendfsync always` | none |
| SQLite (also under sqlite-vec) | WAL, `synchronous=NORMAL` | until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate | no | WAL, `synchronous=FULL` | none |

<!-- END GENERATED: durability rows -->

## 10. Build and measure in separate claims (Refs #326; added after the solo and top-up passes of #265, before any pass that uses it)

What changes: where the load and the index build run, never what is timed. The measured quantities of sections 2, 3 and 6 are unchanged and are computed by the same code. Rows of a monolithic run and rows of a measure run are not mixed in one verdict without the check below.

- The build phase (`OUT=build` of the study folder, a `bulk` claim, untimed) loads each cell's vectors by the engine's bulk path, builds the index at the engine's defaults, closes the engine and writes `store.json`: the arm, dataset, vector count, dimension, metric, engine version and class, the SHA-256 of the logical state (the dimension, metric and count, then every vector as little-endian float32 in id order), the SHA-256 of the stored bytes, and the seconds of the load, the index build and the whole build.
- A measure run (every timed claim, when `VECLANE_STORES` is set) copies the store to a fresh path, checks the copy against the recorded SHA-256 of the stored bytes, checks the data in hand against the recorded logical SHA-256, and checks that the engine reads back the recorded number of vectors. Any difference is an error row with the reason, never a rebuild. It then calibrates (repetition 1), warms up, times the pass and scores recall as before. Its row says `store_phase` `measure`, carries `ingest_s`, `index_s` and `build_s` as the build recorded them (they are not measured in the claim), and both hashes. A monolithic row says `store_phase` `single`.
- Both kinds of row carry `answers_sha256`, the SHA-256 of the returned ids of every query. The check that a measure run on a copy equals a monolithic run is that the two `answers_sha256` agree for the same cell, dataset and breadth; `experiments/test_vector_lane_store.py` holds it for a stand-in engine and for `sqlite-vec`.
- Copy by engine: SQLite (`sqlite-vec`) and DuckDB (`vss`, with its persisted HNSW index) copy one file after a clean close, ArcadeDB (native and JVM) copies its database directory after a clean close. PostgreSQL with pgvector is served: its copy would be a snapshot of the container's data volume (a `pg_dump` restore rebuilds the HNSW index, which is a second build), which is not built, so its cells keep building and measuring in one claim and the build phase lists them with that reason.
- The parallel pass copies the store of a cell at the start of each of its runs, while a neighbour in the other worker may already be in its timed pass; the copy reads and writes the disk beside the neighbour's search. `store_copy_s` and the I/O covariates of the row record it, and a run whose neighbour copied during its timed window is read as a cell with that covariate, not hidden. Registering the copies before the parallel pass starts is a change for the next run.

## 11. Five arms join the schedule (Refs #331; added 2026-12-08, before any row of these arms exists)

What changes: the schedule of sections 4 and 5 gets five arms, `qdrant`, `redis`, `mongodb`, `arangodb` and `ladybugdb`, which the adapter smoke has run on every pull request since #432, #433, #434, #452 and #454. The `UNSCHEDULED` tuple of `engines.py` is removed and `SCHEDULED` lists all ten arms. Nothing about data, scoring, the ladder or the verdict changes, and no row of any of the five exists. The cells follow the same rule as before: every small dataset whose metric the arm offers, so Qdrant, Redis, MongoDB and ArangoDB have the `wiki768` (inner product), `caselaw1536` (L2) and `sift1m` (L2) cells, and LadybugDB has the last two. The small schedule has 28 cells. The recall rule of section 2 reads exact scores that the harness computes from the stored rows, so the unit of the distance that an engine returns changes nothing.

- Index build: each of the five builds with its documented defaults and nothing else (section 3), with one exception, LadybugDB. At its defaults (`mu` 30, `ml` 60) the recall on the 10,000-vector stand-in stays under the 0.95 floor at every `efs` up to 1000, so the arm would be `not reached` by a degree that is not a tuning choice. The arm sets `mu` 60 and `ml` 120 (twice the defaults), the same for every dataset and repetition, chosen on the stand-in before any real row, and writes both on the row (`ladybug_mu`, `ladybug_ml`). This is a build parameter that the harness sets: it is said here and on the row, and the row is never described as run at the engine's defaults. The degree rule of the dense lane is not used, because it counts in another engine's units. If the arm is still `not reached` at this degree, the outcome stays `not reached` and the degree is not raised.
- Inner product: LadybugDB is `cannot express` for `wiki768`. Its `vector` extension lists `dotproduct` without a definition, and in 0.23.1 its distance is the dot product itself, so the nearest are the lowest dot products (0 of the top 10 by similarity against numpy). `l2` and `cosine` match numpy. No transform of the query is made to get an inner product, and the `wiki768` cell has no LadybugDB row. The LadybugDB maintainers hear this before it is published as a gap (the same courtesy as for every engine).
- Durability: each arm is opened in the class `bounded` with the setting of section 9 asked and read back, with the flags of the table in section 9.
- Memory and stores: containers get `--memory 24g` as in section 5. None of the five has a store copy (`COPY_KIND` is None), so each builds and measures in one claim, like pgvector, and the build phase of section 10 lists them with that reason.
- The parallel pass of the five arms follows the shared queue of #378 as for the first five, and a cell runs in parallel only when its verdict allows it (section 6).
