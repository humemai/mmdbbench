# Durability audit: the `strict` and `bounded` classes, engine by engine

The benchmark registers one durability class for every cell that writes, `bounded` (no sync at commit, a background flush), and keeps `strict` (an acknowledged commit is on stable storage before the acknowledgement) as a check cell ([the design](next-design.md), section 3.0). The audit was written when `strict` was the one class, so its tables are laid out by the strict setting; its relaxed variants are the counts behind the `bounded` settings of section 6.6, and the loss windows of that section are read from these result files and from the vendor pages. The `kill -9` tests of `kill_tests/` (`kill9.py`) are a second small audit: they show whether an acknowledged commit survives the death of the database process alone. The embedded ArcadeDB rows come from the `arcadedb-embedded` wheel of the time, which is deprecated: the packages are `arcadedb` and `arcadedb-jvm`. For ArcadeDB, `ALTER DATABASE arcadedb.txWalFlush N` reads back at once but the open embedded database keeps its old syncing until it is closed and reopened (300 commits: 0 to 1 `fdatasync` before the reopen, 304 to 305 after, in a strace-verified probe of 2026-12-04), so the setting is given as a JVM argument at process start and a read-back alone is not proof: the `fdatasync` count against commits is read with it. The class is configured explicitly for each engine, and the setting each engine really runs is read back from it. The table of settings in section 6.6 of the design came from reading settings. This page adds a count: for each engine at its pinned version, 1,000 single-row autocommit inserts from one writer, and the number of durability system calls per commit.

**This is a counting audit, not a timing.** No latency is recorded anywhere in it. The engine runs under `strace`, which slows every system call, on a laptop that its owner uses.

## What `strict` means here

For one writer doing single-row transactions, every acknowledged commit has been synced (`fsync`, `fdatasync`, `msync` with `MS_SYNC`, or a write to a file opened with `O_DSYNC` or `O_SYNC`) before the call returns. The evidence is the number of such calls per commit while the inserts run:

| Calls per commit | Reading |
|---|---|
| about 1 or more | strict by count. The file that is synced must be the log of the engine (the table names the file with the most calls) |
| near 0 | no sync at commit: the setting did not take effect, or it is not a strict configuration |
| between 0 and 1 with one writer | grouping or a delay. It must be explained on the row, or the row is not strict |

A ratio above 1 means the engine syncs more than one file per commit (a log and a checkpoint file, a journal and a directory). It does not mean the engine is stricter in the sense of the class, and it is not a performance statement.

## Method

- **Where the engines run.** Each served engine runs natively as the invoking user, with no root and no `sudo`. The pinned image (the digest of `experiments/runner.py` and `experiments/COMPARATORS.md`) is extracted once with `docker create` and `docker export`, and the engine starts inside a `bwrap` user namespace on the host network, under `strace -f` of the same user. The container runtime never runs the engine, so there is no root-owned process to trace. Embedded engines run as a Python process under the same `strace`. The host allowed this: `kernel.yama.ptrace_scope` is 1 (a process may trace its own descendants) and the Docker daemon is not rootless, so a container started with `docker run` would not have been traceable without root.
- **What is counted.** `fsync`, `fdatasync`, `sync_file_range`, `msync`, `syncfs`, `sync`, and every `write` family call on a file that was opened with `O_DSYNC` or `O_SYNC`. Calls are counted at their start, so a call that `strace` prints in two lines counts once.
- **Three windows per run.** An idle window of 3 seconds before the inserts (the background rate of the engine with no commits), the 1,000 inserts (after 20 warm-up inserts), and 2 seconds after the last commit (syncs that a delay pushed past the end). The window times come from the client's wall clock and `strace -ttt`.
- **The write.** One row per statement, autocommit, one connection, about 50 bytes of payload. For a vector engine the row is a 4 or 8 dimension vector. For a server engine, the client is a Python process under `uv run` with the engine's own driver where one is pinned, and plain HTTP where the engine has an HTTP API.
- **Read-back.** Every row carries the value read from the running engine (see the table). Where the engine has no read-back for the setting, the table says so.
- **Host rules.** Everything ran under `nice -n 10` on cores 4 to 11, one engine at a time. Data directories are on disk under `~/build-scratch`, never on tmpfs (the script refuses a tmpfs data directory).

The audit is reproduced with `uv run python audit.py run <engine>` in `experiments/durability_audit/`. The raw JSON of every run is in `experiments/durability_audit/results/`, and the tables below are generated from those files by `report.py`.

## Results

<!-- BEGIN GENERATED: measured table -->

### Strict setting per engine

| Engine | Strict setting | How it is set | Read-back | Calls per commit, strict variant | Calls per commit, vendor default | Flag | Documentation |
|---|---|---|---|---|---|---|---|
| arangodb | collection property `waitForSync=true` | set per collection at creation (`POST /_api/collection`), or per request `?waitForSync=true` | `GET /_api/collection/<c>/properties`; `GET /_admin/options` for `rocksdb.sync-interval` | 1.005 (strict) | 0.020 (default) | reachable | read this run (HTTP API page; its default is not stated there, the read-back gives `false`) |
| arcadedb_embedded | JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`) | JVM argument at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`); `ALTER DATABASE arcadedb.txWalFlush N` reads back at once but the open database does not change its syncing until it is closed and reopened | `SELECT settings FROM schema:database` (key `arcadedb.txWalFlush`, with its default 0 and description), read after a reopen and paired with the `fdatasync` count against commits: a read-back alone is not proof | 1.000 (txWalFlush_1) | 0.000 (txWalFlush_0) | reachable | the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back |
| arcadedb_server | JVM property `arcadedb.txWalFlush=1` (flush without metadata, `fdatasync`) or `2` (full flush, `fsync`) | `-Darcadedb.txWalFlush=1` in `JAVA_OPTS` of the server at start | `SELECT settings FROM schema:database` over the HTTP command endpoint | 1.000 (txWalFlush_1) | 0.000 (txWalFlush_0) | reachable | the settings page fetched this run did not cover it; the engine's own description text comes back with the read-back |
| cratedb | table setting `translog.durability='REQUEST'` | `CREATE TABLE ... WITH ("translog.durability"='REQUEST')` or `ALTER TABLE ... SET (...)` | `SELECT settings['translog'] FROM information_schema.tables` | 4.000 (request) | same as strict or not applicable | reachable (REQUEST is the default) | read this run |
| duckdb | none exists | not configurable | `SELECT name, value FROM duckdb_settings()` shows no sync setting | 1.000 (default) | same as strict or not applicable | stricter by construction | not read this run; the settings table was read back |
| elasticsearch | index setting `index.translog.durability=request` | index settings at creation or `PUT /<index>/_settings` | `GET /<index>/_settings?include_defaults=true&flat_settings=true` | 3.189 (request) | same as strict or not applicable | reachable (request is the default) | read this run |
| lancedb | none exists | not configurable | none | 0.000 (default) | same as strict or not applicable | class unreachable | search only: no page states whether the local writer syncs |
| ladybug | none found | not configurable | `CALL current_setting(...)` has no sync setting (see the JSON) | 1.000 (default) | same as strict or not applicable | stricter by construction | not read this run |
| memgraph | flag `--storage-wal-file-flush-every-n-tx=1` | command-line flag or the config file | `SHOW CONFIG` | 1.000 (strict) | 0.000 (default) | reachable | read this run |
| mongodb | write concern `{w: 1, j: true}` (or `w: majority` with `writeConcernMajorityJournalDefault: true`) | client write concern on each operation or the connection string | `db.adminCommand({getDefaultRWConcern: 1})`, `rs.conf().writeConcernMajorityJournalDefault`, `serverStatus().wiredTiger.log` | 1.000 (j_true) | 1.000 (default_rwc) | reachable | read this run |
| neo4j | none found in `SHOW SETTINGS` | not configurable | `SHOW SETTINGS` (no key about flush) | 1.000 (default) | same as strict or not applicable | see the measured row | read this run (the transaction-log page does not state when the log is forced) |
| postgresql | `synchronous_commit=on` with `fsync=on` | `postgresql.conf` or `-c` flag; per session `SET` | `SELECT current_setting('synchronous_commit')` | 1.000 (strict) | 0.001 (relaxed) | reachable (on is the default; the relaxed class is off) | not read this run; the read-back was taken |
| qdrant | none found (`wal_config` sets only capacity) | `wait=true` on the upsert is the strongest acknowledgement | `GET /collections/<c>` shows `wal_config` | 1.081 (default) | same as strict or not applicable | no relax setting found | page read this run does not cover fsync |
| questdb | server property `cairo.commit.mode=sync` | `server.conf` or env `QDB_CAIRO_COMMIT_MODE` | `SELECT * FROM (SHOW PARAMETERS)` | 21.164 (sync) | 0.000 (nosync) | reachable | documentation host unreachable this run (DNS failure) |
| redis | `appendonly yes` with `appendfsync always` | config file or `--appendonly yes --appendfsync always` | `CONFIG GET appendfsync`, `INFO persistence` | 1.000 (aof_always) | 0.000 (default) | reachable | read this run |
| sqlite | `PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL` | per connection | `PRAGMA journal_mode; PRAGMA synchronous` | 1.003 (strict) | 4.000 (library_default) | reachable | not read this run; the PRAGMA read-back was taken |
| sqlite_vec | the same two PRAGMAs on the connection that loads sqlite-vec | per connection | `PRAGMA synchronous` | 1.015 (strict) | same as strict or not applicable | reachable | not read this run |
| surrealdb_embedded | environment variable `SURREAL_SYNC_DATA=true` | environment before the datastore opens | none (environment only) | 1.000 (sync_data) | 0.000 (default) | reachable | the 3.x CLI page read this run documents `?sync=every` on the path, not this variable (this is SDK 2.0.0, core 2.3.10) |
| surrealdb_server | datastore path option `sync=every` | `surreal start rocksdb:/data/db?sync=every` | the server's startup log | 1.018 (sync_every) | 1.023 (default) | reachable | read this run |
| timescaledb | `synchronous_commit=on` (PostgreSQL's; a hypertable adds none) | as PostgreSQL | `SELECT current_setting('synchronous_commit')` | 1.000 (strict) | same as strict or not applicable | reachable | not read this run |
| chroma | none exposed | not configurable | none | 8.008 (default) | same as strict or not applicable | stricter by construction | not read this run |

### Every measured variant

| Engine | Version | Variant | Class | Deployment | Calls per commit | Per call type | File with most calls | Reading |
|---|---|---|---|---|---|---|---|---|
| arangodb | 3.12.14 | default | default | server | 0.020 | fdatasync 20 | `/var/lib/arangodbN/engine-rocksdb/journals/N.log` 20 | none: no durability call at commit (background 0.001, after last commit 4) |
| arangodb | 3.12.14 | strict | strict | server | 1.005 | fdatasync 1003, fsync 2 | `/var/lib/arangodbN` 1 | at least one per commit (background 0.008, after last commit 2) |
| arcadedb_embedded | arcadedb-embedded 26.8.1 (the PyPI wheel, JVM in process) | txWalFlush_0 | relaxed | embedded | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| arcadedb_embedded | arcadedb-embedded 26.8.1 (the PyPI wheel, JVM in process) | txWalFlush_1 | strict | embedded | 1.000 | fdatasync 1000 | `<scratch>/arcadedb_embedded/data/d/txlog_N.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| arcadedb_embedded | arcadedb-embedded 26.8.1 (the PyPI wheel, JVM in process) | txWalFlush_2 | strict | embedded | 1.000 | fsync 1000 | `<scratch>/arcadedb_embedded/data/d/txlog_N.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| arcadedb_server | 26.8.1 | txWalFlush_0 | relaxed | server | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| arcadedb_server | 26.8.1 | txWalFlush_1 | strict | server | 1.000 | fdatasync 1000 | `/home/arcadedb/databases/d/txlog_N.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| arcadedb_server | 26.8.1 | txWalFlush_2 | strict | server | 1.000 | fsync 1000 | `/home/arcadedb/databases/d/txlog_N.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| chroma | 1.5.9 | default | strict | embedded | 8.008 | fsync 8008 | `<scratch>/chroma/data` 2002 | at least one per commit (background 0.000, after last commit 0) |
| cratedb | 6.4.7 (the amd64 manifest of crate:6.4.7; COMPARATORS.md lists e7bded34 as 6.4.7, which carries 6.4.6) | async | relaxed | server | 0.002 | fdatasync 2 | `/data/db/nodes/N/indices/NDcsGPBRNSoWJpKNvNiQ/N/translog/translog-N.tlog` 1 | none: no durability call at commit (background 0.000, after last commit 0) |
| cratedb | 6.4.7 (the amd64 manifest of crate:6.4.7; COMPARATORS.md lists e7bded34 as 6.4.7, which carries 6.4.6) | request | strict | server | 4.000 | fdatasync 4000 | `/data/db/nodes/N/indices/LQiTCOcCQNOVDrNXTDPOIA/N/translog/translog-N.tlog` 2000 | at least one per commit (background 0.000, after last commit 0) |
| duckdb | 2.0.1 | default | strict | embedded | 1.000 | fdatasync 1000 | `<scratch>/duckdb/data/t.duckdb.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| elasticsearch | 9.5.4 | async | relaxed | server | 0.122 | fdatasync 8, fsync 114 | `/esdata/_state` 14 | fewer than one per commit: grouping or a delay (explain) (background 0.000, after last commit 0) |
| elasticsearch | 9.5.4 | request | strict | server | 3.189 | fdatasync 3012, fsync 177 | `/esdata/_state` 20 | at least one per commit (background 0.000, after last commit 0) |
| ladybug | 0.23.1 | default | strict | embedded | 1.000 | fdatasync 1000 | `<scratch>/ladybug/data/lbdb.wal` 1000 | at least one per commit (background 0.000, after last commit 0) |
| lancedb | 0.39.0 | default | strict | embedded | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| memgraph | 3.14.0 | default | default | server | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| memgraph | 3.14.0 | strict | strict | server | 1.000 | fsync 1000 | `/var/lib/memgraph/wal/N_current` 1000 | at least one per commit (background 0.000, after last commit 0) |
| mongodb | 9.0.8 | default_rwc | default | server | 1.000 | fdatasync 1000 | `/data/db/journal/WiredTigerLog.N` 1000 | at least one per commit (background 0.000, after last commit 0) |
| mongodb | 9.0.8 | j_false | relaxed | server | 0.001 | fdatasync 1 | `/data/db/journal/WiredTigerLog.N` 1 | none: no durability call at commit (background 0.000, after last commit 1) |
| mongodb | 9.0.8 | j_true | strict | server | 1.000 | fdatasync 1000 | `/data/db/journal/WiredTigerLog.N` 1000 | at least one per commit (background 0.000, after last commit 0) |
| neo4j | 2026.10.2 community | default | strict | server | 1.000 | fdatasync 1000 | `/data/transactions/neoNj/neostore.transaction.db.N` 1000 | at least one per commit (background 0.000, after last commit 0) |
| postgresql | 18.7 | relaxed | relaxed | server | 0.001 | fdatasync 1 | `/data/db/pg_wal/N` 1 | none: no durability call at commit (background 0.000, after last commit 2) |
| postgresql | 18.7 | strict | strict | server | 1.000 | fdatasync 1000 | `/data/db/pg_wal/N` 1000 | at least one per commit (background 0.000, after last commit 0) |
| qdrant | 1.20.2 | default | strict | server | 1.081 | fsync 65, msync 1016 | `/data/storage/collections/c/N` 16 | at least one per commit (background 0.000, after last commit 0) |
| questdb | 10.0.1 | nosync | default | server | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| questdb | 10.0.1 | sync | strict | server | 21.164 | msync 21164 | `?` 21164 | at least one per commit (background 0.000, after last commit 46) |
| redis | 8.12.0 | aof_always | strict | server | 1.000 | fdatasync 1000 | `/data/appendonlydir/appendonly.aof.N.incr.aof` 1000 | at least one per commit (background 0.000, after last commit 0) |
| redis | 8.12.0 | aof_everysec | relaxed | server | 0.001 | fdatasync 1 | `/data/appendonlydir/appendonly.aof.N.incr.aof` 1 | none: no durability call at commit (background 0.000, after last commit 1) |
| redis | 8.12.0 | default | default | server | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| sqlite | the sqlite3 library of the uv Python 3.12 (see the readback) | library_default | default | embedded | 4.000 | fsync 4000 | `<scratch>/sqlite/data` 1000 | at least one per commit (background 0.000, after last commit 0) |
| sqlite | the sqlite3 library of the uv Python 3.12 (see the readback) | relaxed | relaxed | embedded | 0.003 | fsync 3 | `<scratch>/sqlite/data/t.db` 1 | none: no durability call at commit (background 0.000, after last commit 0) |
| sqlite | the sqlite3 library of the uv Python 3.12 (see the readback) | strict | strict | embedded | 1.003 | fsync 1003 | `<scratch>/sqlite/data/t.db` 1 | at least one per commit (background 0.000, after last commit 0) |
| sqlite | the sqlite3 library of the uv Python 3.12 (see the readback) | wal_extra | strict | embedded | 1.003 | fsync 1003 | `<scratch>/sqlite/data/t.db` 1 | at least one per commit (background 0.000, after last commit 0) |
| sqlite_vec | sqlite-vec 0.1.9 | relaxed | relaxed | embedded | 0.015 | fsync 15 | `<scratch>/sqlite_vec/data/t.db` 5 | none: no durability call at commit (background 0.000, after last commit 0) |
| sqlite_vec | sqlite-vec 0.1.9 | strict | strict | embedded | 1.015 | fsync 1015 | `<scratch>/sqlite_vec/data/t.db` 5 | at least one per commit (background 0.000, after last commit 0) |
| surrealdb_embedded | SDK 2.0.0 (core 2.3.10), SurrealKV | default | default | embedded | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| surrealdb_embedded | SDK 2.0.0 (core 2.3.10), SurrealKV | sync_data | strict | embedded | 1.000 | fsync 1000 | `<scratch>/surrealdb_embedded/data/skv/clog/N.clog` 1000 | at least one per commit (background 0.000, after last commit 0) |
| surrealdb_server | 3.2.6 (RocksDB) | default | default | server | 1.023 | fdatasync 1023 | `/data/db/N.log` 1023 | at least one per commit (background 0.013, after last commit 0) |
| surrealdb_server | 3.2.6 (RocksDB) | sync_every | strict | server | 1.018 | fdatasync 1018 | `/data/db/N.log` 1018 | at least one per commit (background 0.013, after last commit 1) |
| surrealdb_server | 3.2.6 (RocksDB) | sync_never | relaxed | server | 0.000 | none | none | none: no durability call at commit (background 0.000, after last commit 0) |
| timescaledb | 2.31.0 on PostgreSQL 18 | relaxed | relaxed | server | 0.001 | fdatasync 1 | `/data/db/pg_wal/N` 1 | none: no durability call at commit (background 0.000, after last commit 2) |
| timescaledb | 2.31.0 on PostgreSQL 18 | strict | strict | server | 1.000 | fdatasync 1000 | `/data/db/pg_wal/N` 1000 | at least one per commit (background 0.000, after last commit 0) |

<!-- END GENERATED: measured table -->

## Notes per engine

Counts are per commit for the variant named, from `results/`. The synced file is the one with the most calls in the insert window.

**PostgreSQL and TimescaleDB.** `synchronous_commit=on` gives one `fdatasync` of the WAL segment per commit (`wal_sync_method` reads `fdatasync`). `off` leaves the WAL writer to sync in the background (about 1 call per 1,000 commits). A TimescaleDB hypertable adds no setting of its own: it follows the same `synchronous_commit`.

**MongoDB.** `{w: 1, j: true}` gives one `fdatasync` of the WiredTiger journal per commit, and the engine's own counter agrees (`log sync operations` rose by 1,020 for 1,020 commits, against 3 with `j: false`). With no write concern given, a single-node replica set uses `w: majority`, and `writeConcernMajorityJournalDefault` is `true`, so the default is strict too (1.0). The benchmark's relaxed class has to ask for `j: false` explicitly. A standalone `mongod` (not a replica set) was not run, so its default is not measured.

**ArangoDB.** `waitForSync=true` on the collection gives one `fdatasync` of the RocksDB WAL per commit (1.005; the extra calls are two `fsync` of a directory and a disk-usage file at the start). The default (`false`) syncs on a background interval of 100 ms (`rocksdb.sync-interval`, read back), which shows as 0.02 calls per commit.

**ArcadeDB.** `arcadedb.txWalFlush=1` gives one `fdatasync` of the transaction log (`txlog_N.wal`) per commit, `2` gives one `fsync`, and `0` gives none. The same count holds for the embedded engine (the Python wheel) and the server. The value comes back from the engine: `SELECT settings FROM schema:database` returns the key `arcadedb.txWalFlush` with its value, default (0) and description, on both deployments. The note in the design that no read-back exists for the served engine is out of date for this version.

**CrateDB.** `translog.durability='REQUEST'` is the default and gives 4 `fdatasync` calls per insert: two of the translog file and two of its checkpoint file (`translog.ckp`), counted per file in the JSON. Why two of each was not investigated. `ASYNC` with a 5 s interval gives 0.002. The pin: the runs use `crate@sha256:978bd9be...`, the amd64 manifest of `crate:6.4.7`, and the read-back says `6.4.7`. The audit first reported that `experiments/COMPARATORS.md` listed `e7bded34...` as 6.4.7 and `978bd9be...` as 6.4.6. That was a misreading: the pin tables of that file, `runner.py` and `pin_sources.json` already list `978bd9be...` as 6.4.7 and `e7bded34...` as 6.4.6, and only the comparator row was ambiguous (it named `e7bded34...` first). Checked on 2026-12-04: `978bd9be...` has the image label `org.opencontainers.image.version=6.4.7` and `crate-server-6.4.7.jar`, and `e7bded34...` has the label `6.4.6` and `crate-server-6.4.6.jar`. The row of that file is reworded, and the two digests are not swapped. The `version` cell of the table above repeats the audit's first remark and is kept as recorded in the result files.

**Elasticsearch.** `index.translog.durability=request` (the default) gives per insert one `fdatasync` of the translog and two of its checkpoint (3.189 per commit, with a few background `fsync` of `_state` and index files). `async` with `sync_interval=5s` gives 8 translog `fdatasync` for 1,000 inserts; its 0.122 ratio is background `fsync` of cluster-state and index files (114 calls), not commits, so the translog itself is at about 0.008 per commit. OpenSearch is not measured (see below).

**QuestDB.** `cairo.commit.mode=sync` gives about 21 `msync` calls per insert on a WAL table (the calls have no file descriptor, so the file column shows `?`); the default `nosync` gives none. The count is high because the engine maps many column and WAL files, so the ratio says "synced", not "one sync". All 1,020 rows were counted afterwards.

**Redis.** `appendonly yes` with `appendfsync always` gives one `fdatasync` of the AOF increment file per command. `everysec` gives 0.001, and the default (no AOF, RDB snapshots) gives none. With one client, `always` has no group to share a sync with.

**SQLite and sqlite-vec.** `journal_mode=WAL` with `synchronous=FULL` gives one `fsync` of the WAL per commit (1.003; sqlite-vec 1.015, with 10 more WAL syncs and 5 database syncs in the window than commits, not investigated). `EXTRA` has the same count. `NORMAL` syncs only at checkpoints (0.003). The library default (rollback journal, `synchronous=FULL`) syncs 4 times per commit (the journal twice, the database once and the directory once). The ratio does not depend on sqlite-vec's `vec0` table type.

**DuckDB and LadybugDB.** One `fdatasync` of the write-ahead log per commit, with no setting to turn it off found in the read-back (`duckdb_settings()`, `CALL current_setting(...)`).

**Chroma.** Each `add` syncs 8 times: SQLite's rollback journal (`journal_mode` reads `delete`) is synced 4 times, the database 2 times and the directory 2 times. The `synchronous` level is a per-connection pragma and cannot be read from outside the process, so the count is the only evidence.

**LanceDB.** No durability call at all in 1,000 single-row appends and the 2 seconds after them, and no setting was found. The engine's own source comments describe a commit as writing a manifest file and renaming it, and this count shows no sync call around it. It rests on one count and on a search that found no page on local syncing, so it is `class unreachable` for the benchmark's local runs, to be confirmed with the maintainers before a page says so.

**SurrealDB.** The served engine (3.2.6, RocksDB) syncs at every commit by default (1.023 per commit), and `?sync=every` on the datastore path is the same (1.018); `?sync=never` gives none. The server prints its mode at startup (`Sync mode: every transaction commit` or `never`), which is the read-back. The embedded engine (SDK 2.0.0, core 2.3.10, SurrealKV) syncs only with `SURREAL_SYNC_DATA=true` (1.0 `fsync` of the `clog` file) and not by default (0), as the repository's earlier trace said.

**Memgraph.** `--storage-wal-file-flush-every-n-tx=1` gives one `fsync` of the current WAL file per commit. The default (100,000 transactions) gives none in 1,000 commits. `SHOW CONFIG` is the read-back.

**Neo4j.** One `fdatasync` of the transaction log (`neostore.transaction.db.N`) per commit, with no setting in `SHOW SETTINGS` that controls it (the keys with `tx_log`, `checkpoint`, `sync` or `flush` are in the JSON, and none is about flushing at commit).

**Qdrant.** 1.081 per commit: about one `msync(MS_SYNC)` per upsert with `wait=true` (about 200 bytes each, which looks like the write-ahead log record) and a few dozen `fsync` of segment and `atomicwrite` files in the collection directory from background flushes (`flush_interval_sec` reads 5). No setting that relaxes it was found, and the documentation page read does not cover fsync, so the row says "strict by count, no setting found".

## What the table of 6.6 needs, from this audit

- **Rows to add:** Elasticsearch (`request`), QuestDB (`cairo.commit.mode=sync`), TimescaleDB (as PostgreSQL), Qdrant (strict by count, no setting found). Done in section 6.6 of the design.
- **CrateDB:** strict is 4 syncs per commit, not 1. That is still strict.
- **ArcadeDB:** the read-back exists (`SELECT settings FROM schema:database`).
- **MongoDB:** the default write concern of a single-node replica set is journaled, so only the relaxed class needs an explicit `j: false`.
- **SurrealDB served:** the 3.2.6 default is `every`; the relaxed class needs `?sync=never` explicitly.
- **LanceDB:** `class unreachable` holds (0 calls).
- **Chroma, DuckDB, LadybugDB, Neo4j:** `stricter by construction` holds (count of 8, 1, 1, 1 per commit).
- **CrateDB pin:** no swap needed. `978bd9be...` is 6.4.7 and `e7bded34...` is 6.4.6 (see the CrateDB note above); only the wording of one row of `COMPARATORS.md` was ambiguous.

## Not measured

- **OpenSearch.** No pin exists in the repository, so it was not run. Its documented translog settings (`index.translog.durability`, `index.translog.sync_interval`) have the same names as Elasticsearch's, but the OpenSearch documentation was not read for this audit. Run `audit.py` with an image pin added to `engines.py` to measure it.
- **Standalone MongoDB, SQLite in the benchmark image's older library, and engines with a second deployment form** (for example ArangoDB with `--rocksdb.sync-interval 0`) were not run.
- **HumemDB and tiervec** are not in the audit (no installable release; the rules for engines we maintain apply when they join).
- **Concurrent writers** were not run, so group commit is not tested for any engine.


## Honest limits

- **Counting is not proving.** A sync call is requested, and whether the device honoured the flush is outside this audit. A process kill does not show the difference either ([3.11 of the design](next-design.md)): the page cache survives a kill.
- **One writer only.** Group commit among concurrent writers is not tested. A ratio below 1 with one writer is the only case that this audit calls grouping.
- **`strace` slows the engine.** A background thread that syncs on a timer (for example every 100 ms) may fit more or fewer times in the window than it would untraced. The idle and the after windows show that rate, and no result depends on it.
- **No `io_uring` and no direct I/O.** A sync made through `io_uring`, and the effect of `O_DIRECT`, are not visible to this tracer. No engine of the table showed a pattern that suggests either, but an engine that used them would read as `none`.
- **Versions.** Server engines run the pinned image. Embedded engines run the pinned Python package, on the Python 3.12 that `uv` provides. The SQLite library is the one of that interpreter, and the repository's benchmark image has an older one (3.46.1). The pins are the repository's at the date of the audit; where a pin and its image disagree the row says so.
- **Documentation.** The documentation column of the table says which vendor pages were read for this audit. Entries that say "not read this run" rest on the read-back and on the count only.
- **No effect on other cells.** This audit changes no harness and no result row.
