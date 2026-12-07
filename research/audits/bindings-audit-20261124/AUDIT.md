# ArcadeDB Python bindings against the notable Python database libraries (2026-11-24/25)

Private notes (no remote). Raw material: `raw/` (one file per research group, probes, result files), scripts next to this file. Every number below is generated from `raw/*.jsonl` or copied by script from a group file (`make_audit.py`), none is typed. Measurements are "laptop, noisy, not a claim": one hot laptop (Core Ultra, 98 C at times, load 7 to 10), Python 3.12 or 3.13, `nice -n 19`, 5 repeats, median. The laptop pin to cores 12-15 was not possible: a queue-guard hook blocks `taskset`, and I did not work around it (the runs are `nice` only).

Wheels under test: the `main` wheels of 2026-11-24 (JVM run 45412337018, native run 45400703997, `26.12.1.dev0`), Linux x86-64, unpacked in `$BUILD_SCRATCH/audit-20261124-wheels/`.

## 0. The answer

Is "a write outside a transaction raises `Transaction not begun`" the best practice? No. Of 23 libraries I ran or read, 15 commit a statement outside a transaction at once, 7 open a transaction on the first statement and need an explicit commit (and silently drop an uncommitted write at close), and 1 (LMDB) has no write call outside a transaction by design. Not one raises an error on a bare write. ArcadeDB's bindings are the only ones that refuse. The strict mode is a legitimate opt-in (`set_auto_transaction(False)`), but as the default it is the first thing a newcomer, or a model writing code from the quickstart, runs into.

Are the bindings as good as sqlite3, DuckDB, LadybugDB? On the first five minutes and on error quality, behind. On the model (documents, graph, vectors, time series over the same records, SQL, openCypher, vector search in one embedded library) there is nothing comparable among the 23. Details in sections 3 to 5.

What I did: filed the ranked gaps as issues (section 9), and opened one pull request that makes auto-transaction the default in both packages, with `set_auto_transaction(False)` as strict mode. Not merged.

## 1. What was run and what was read

| Group | Libraries | How |
|---|---|---|
| A, embedded | sqlite3 (3.12 and 3.13), apsw, DuckDB 2.0.1, LadybugDB 0.22.3, LanceDB, ChromaDB, SurrealDB embedded, pyoxigraph, rocksdict, LMDB | all ran (Kuzu: PyPI listing only, archived) |
| B, SQL clients | psycopg 3.3.9, asyncpg 0.32.0 (real PostgreSQL 16.2 from the `pgserver` wheel, Python 3.12); SQLAlchemy Core 2.0.58 and 2.1.9 (sqlite) | ran |
| B | python-oracledb, mysql-connector-python, PyMySQL, pyodbc | docs and source; a few offline runs; no server or driver |
| C, graph and NoSQL | falkordblite (embedded FalkorDB), redis-py (real redis-server), SurrealDB embedded, qdrant-client local mode | ran |
| C | neo4j driver, pymongo, weaviate-client | docs and source; neo4j and pymongo had no server (neo4j offline paths ran) |
| ArcadeDB | both wheels | ran (probes: `probe_semantics.py`, `probe_cost.py`, `probe_batch_ab.py`, `probe_server.py`, `probe_open.py`, tests of the PR) |

Per-cell tags `[ran]`, `[docs URL]`, `[source file]`, `[not verified]` are in `raw/group-A-embedded.md`, `raw/group-B-sql-clients.md`, `raw/group-C-graph-and-nosql.md`. "Not verified" lists: Oracle commit-with-nothing-open and `;` scripts, MySQL server rollback on disconnect, pyodbc errors after close, neo4j and pymongo against a server, Weaviate against a server, Qdrant server-mode atomicity, SurrealDB WebSocket transactions, LanceDB concurrent writers, rocksdict `with` and WriteBatch atomicity.

## 2. Transaction model, library by library

Legend: R ran, D docs, S source. "Bare write" = a write outside any explicit transaction.

| Library | Default | Bare write | Batch idiom | Block exit on exception | Newcomer first write | Verified |
|---|---|---|---|---|---|---|
| **ArcadeDB (today)** | refuse until begin | raises `Transaction not begun`, writes nothing | `with db.transaction():`, `begin()/commit()` | rolls back, re-raises | quickstart: `with db.transaction():`, then shows the error | R |
| sqlite3 | legacy implicit begin before INSERT/UPDATE/DELETE (3.12 `autocommit` attribute: `False` recommended, will become the default) | opens a transaction, lost at `close()` | `with conn:`, `commit()` | `with conn:` rolls back, never closes | INSERT then `con.commit()` | R, D |
| apsw | autocommit | at once | `with connection:` (savepoints when nested) | rolls back the block | `connection.execute("insert ...")` | R, D |
| DuckDB | autocommit | at once | `con.begin()/commit()`, SQL `BEGIN` | engine error aborts the transaction; `with duckdb.connect()` closes and discards | `con.execute("INSERT ...")` | R, D |
| LadybugDB | autocommit per query | at once | Cypher `BEGIN TRANSACTION`/`COMMIT`, one `UNWIND` | most engine errors end and roll back; next statement autocommits | `conn.execute("CREATE (...)")` | R, D |
| LanceDB | every write a new version | at once | one `add([...])` | failed call writes nothing | `create_table(...)` | R |
| ChromaDB | per call | at once | one `add(...)` | failed call writes nothing | `collection.add(...)` | R, D |
| SurrealDB (embedded) | per statement | at once; lazy `query()` sends nothing | `BEGIN;...;COMMIT;` text, `batch()` | `THROW` rolls back | `db.create(Table(...), {...})` | R, D |
| pyoxigraph | per call, repeatable read | at once | `store.extend(...)` | failed call writes nothing | `store.add(Quad(...))` | R, D |
| rocksdict | write-through with WAL | at once | `WriteBatch` | no block API | `db[k] = v` | R, D |
| LMDB | no write outside a transaction | n/a (`ReadonlyError` in a read tx) | `with env.begin(write=True)` | aborts | `with env.begin(write=True) as txn:` | R, D |
| psycopg 3 | implicit begin, even for SELECT | not visible to others, lost at close, no error | `with conn.transaction():`, `commit()` | rolls back (savepoint if already in a transaction) | INSERT then `conn.commit()` | R, D, S |
| asyncpg | autocommit | at once | `async with conn.transaction():` | rolls back | `await conn.execute("INSERT ...")` | R, D |
| SQLAlchemy Core 2.0 | autobegin on first execute | rolled back at release, no error | `engine.begin()`, `conn.commit()` | `engine.begin()` rolls back | `conn.commit()` shown | R, D |
| python-oracledb | implicit begin on DML | lost at close | `commit()`, `autocommit=True` | `with connection:` closes and rolls back, never commits | INSERT then `connection.commit()` | D, S |
| mysql-connector | autocommit off | not saved | `commit()`, `start_transaction()` | `with cnx:` closes only | `cnx.commit()` | D, S |
| PyMySQL | autocommit off | not saved | `begin()/commit()` | `with conn:` closes only | `connection.commit()` | D, S |
| pyodbc | autocommit off | lost, implicit rollback at close | `commit()`, `with cnxn:` | `with cnxn:` commits or rolls back; `with cursor:` does nothing on exception | INSERT then `cnxn.commit()`, with a bold warning | D, S |
| neo4j driver | `session.run` auto-commit | at once (commit guaranteed only once the result is consumed) | `begin_transaction()`, `execute_write(fn)` with retries, `execute_query` | rolls back, re-raises | `driver.execute_query("CREATE ...")` | D, S, R offline |
| FalkorDB | autocommit per query | at once | one atomic query, raw MULTI/EXEC (no rollback) | single query atomic | `graph.query(create)` | R |
| redis-py | per command | at once | `with r.pipeline() as p: ...; p.execute()` | exit only resets; queued commands dropped | `r.set('foo','bar')` | R |
| pymongo | acknowledged writes | at once | `start_session()` + `start_transaction()`, `with_transaction(cb)` | commit on clean exit, abort on exception (replica set needed) | `insert_one({...})` | D, S |
| Qdrant client | per call | at once | `upsert(points=[...])`, `upload_points` | no `with` support; local-mode bad batch stores nothing | `client.upsert(...)` | R |
| Weaviate client | per request | at once (not run) | `collection.batch.dynamic()` | exit flushes the queue even after an exception | `with questions.batch.dynamic() as batch:` | D, S |

## 3. Broad comparison: ArcadeDB against the five core libraries

| | ArcadeDB (jvm and native) | sqlite3 | DuckDB | LadybugDB | psycopg 3 | neo4j driver |
|---|---|---|---|---|---|---|
| Connection | `arcadedb.create_database(path)` raises if it exists, `open_database(path)` raises if it does not [R]; `with` closes [D quickstart]; no open-or-create | `connect(path)` creates or opens; `with conn` commits, does not close | `connect(path)` creates or opens; `with` closes | `Database(path)` + `Connection(db)` | `connect(conninfo)`; `with` commits and closes | `GraphDatabase.driver(uri, auth)`; `with driver`; sessions |
| Parameters | `?` positional (extra args) or one `dict` by name [D, R] | `?`, `:name`, `?1` [R] | `?`, `$1`, `$name` [R] | `$name` with a dict only [R] | `%s`, `%(name)s` [R] | `$name` kwargs or dict [D] |
| Result shape | lazy `ResultSet` of `Result` objects; `to_list()` dicts [R], `first()`, `to_arrow()` [R], `to_dataframe()`, `to_polars()`, `to_columns()` [S results.py] | tuples, `sqlite3.Row`; fetchone/many/all [R] | tuples; `fetchdf`, `to_arrow_table`, fetchnumpy [R] | iterator of lists, `rows_as_dict()`, `get_as_df/pl/arrow` [R] | tuples, `dict_row`, `namedtuple_row` [R] | `EagerResult` (records, summary, keys), `Record` is a tuple and Mapping [R, D] |
| PEP 249 | no cursor, no `apilevel`, `paramstyle`, `threadsafety` [S: no hit] | yes (2.0, threadsafety 3, qmark) [R] | yes (2.0, threadsafety 1; `InterfaceError` absent) [R] | no [R] | yes (2.0, threadsafety 2, pyformat) [R] | no [R] |
| Errors | one `ArcadeDBError`; text starts with a Java class name; no code; JVM build: no attribute, native: `java_chain`, `native` [R] | PEP 249 classes, messages name the rule, rarely the fix [R] | typed classes under PEP 249, `Did you mean ...?`, aborted-transaction text says ROLLBACK [R] | all `RuntimeError`; begin-twice text names the fix [R] | one class per SQLSTATE, `e.sqlstate`, server DETAIL and caret [R] | `Neo4jError` and `DriverError` trees [R] |
| Types | Python in/out; datetime, date, Decimal, bytes, numpy scalars; vectors as float arrays [D values-and-records, insert_many docstring; not re-run] | date/datetime adapters deprecated in 3.12; `Decimal` and list fail [R] | date, datetime, Decimal, list, fixed array (tuple), bytes round trip [R] | date, datetime, Decimal, list, float array (list), bytes round trip [R] | date, tz-aware datetime, Decimal, arrays, bytes, jsonb, UUID [R] | `neo4j.time.*`, Point, Vector, graph types [D] |
| Typing | no `py.typed`, no stubs in either wheel [R] | none in the stdlib dir [R] | `py.typed` [R] | `py.typed` [R] | `py.typed` [R] | `py.typed` [R] |
| Async | `arcadedb.aio.AsyncDatabase` (thread-pool facade), `AsyncExecutor` [S, R: test passes] | none [not verified beyond dir()] | none seen | `AsyncConnection` [R] | `AsyncConnection` [R] | `AsyncGraphDatabase` [R] |
| Thread safety | share one `Database`; a transaction belongs to its thread [D, R] | `check_same_thread`, threadsafety 3 [R] | threadsafety 1, `cursor()` per thread [R, D] | calls serialised with locks [R, S] | threadsafety 2 [R] | driver thread-safe, sessions not [D] |
| Wheel, Linux x86-64 | jvm 74.1 MB (bundled JRE), native 66.1 MB; 4 platforms each [R: file sizes] | stdlib | 24.9 MB | 10.0 MB | 0.22 MB pure + 3.9 MB binary | 0.39 MB |
| Import, open, first query | section 4 | section 4 | section 4 | section 4 | not measured | not measured |
| First five minutes | quickstart: `with db.transaction():` around the first write, and an error example [D] | `commit()` after INSERT [D] | INSERT, no commit text [D] | `CREATE`, no commit [D] | `commit()` after INSERT [D] | `execute_query("CREATE ...")` [D] |

## 4. Measurements (laptop, noisy, not a claim)

Fresh process, 5 repeats, median (range). Python 3.12, `nice -n 19`, numpy and pyarrow installed in the environment.

| | import `arcadedb` | create database | first query |
|---|---|---|---|
| jvm | 125 ms (122 to 221) | 319 ms (296 to 331) | 167.0 ms (162.3 to 186.3) |
| native | 127 ms (121 to 250) | 30 ms (28 to 31) | 5.7 ms (5.5 to 5.9) |

Other libraries, Python 3.13 (group A, `raw/group-A-embedded.md`; the per-row-commit arms there used N=500, the rest N=10,000):

| measurement | sqlite3 | duckdb | ladybug |
|---|---|---|---|
| import, in the child process (ms) | 2.4 (2.27 to 2.44) | 58.8 (53 to 59.7) | 38.3 (36.2 to 38.4) |
| whole `python -c "import X"` process (ms) | 12 (11.2 to 12.5) | 75.6 (70.4 to 77.9) | 55.3 (52 to 56) |
| bare interpreter start, `python -c pass` (ms) | 8.54 (8.22 to 8.87) | 9.82 (9.52 to 9.96) | 10.5 (10.2 to 11.7) |
| open + first `SELECT 1` / `RETURN 1` (ms) | 0.129 (0.126 to 0.155) | 15.2 (14.7 to 15.5) | 27.4 (27 to 30.9) |
| single-row inserts, each its own transaction, N=500 (rows/s) | 58.5 (56.9 to 58.9) | 177 (169 to 178) | 179 (164 to 191) |
| sqlite3 legacy mode, `commit()` after each row, N=500, 3 repeats (rows/s) | 51.7 (49.4 to 57.3) | n/a | n/a |
| same rows per-row `execute` in ONE transaction, N=10,000 (rows/s) | 378,650 (372,378 to 384,171) | 4,531 (4,379 to 4,742) | 57,007 (52,318 to 58,086) |
| sqlite3 `autocommit=True` + manual `BEGIN`/`COMMIT`, N=10,000 (rows/s) | 380,342 (376,219 to 478,106) | n/a | n/a |
| 100,000 rows to a list of tuples/lists (ms) | 36.6 (34.6 to 38.5) | 23.5 (21.1 to 24.5) | 69.4 (64.7 to 79.9) |
| 100,000 rows to a list of dicts (ms) | 59.5 (56.8 to 67.4) | 48.1 (47.1 to 56.6) | 100 (99.7 to 102) |
| 100,000 rows to an Arrow table (ms) | no Arrow method | 3.07 (1.72 to 18.9) | 13.6 (13.1 to 36.8) |
| duckdb Arrow through the DB-API result instead (ms) | n/a | 1.5 (1.34 to 2.57) | n/a |
| ladybug dicts built with `dict(zip(get_column_names(), row))` (ms) | n/a | n/a | 97.2 (88.7 to 104) |

ArcadeDB, rows per second, median of 5 (min to max). "one tx" = one `with db.transaction():` around all rows. "bare" = auto-transaction on, no transaction, one `INSERT ... SET id = ?, name = ?, score = ?` per row. The WAL flush level is set per arm (`db.set_wal_flush(...)`); the engine default is `no`.

| WAL flush, rows per arm | package | one tx | bare writes (auto) | `with db.transaction()` per row | one tx / bare |
|---|---|---|---|---|---|
| no, 10000 | jvm | 122,000 (43,600 to 165,000) | 46,000 (18,900 to 58,000) | 41,500 (37,000 to 44,100) | 2.7 |
| no, 10000 | native | 105,000 (74,700 to 107,000) | 23,200 (22,000 to 23,500) | 21,500 (21,400 to 21,800) | 4.5 |
| yes_nometadata, 2000 | jvm | 110,000 (79,600 to 129,000) | 194 (178 to 196) | 187 (177 to 196) | 566.5 |
| yes_nometadata, 2000 | native | 60,700 (57,400 to 86,500) | 183 (147 to 194) | 188 (136 to 194) | 331.4 |
| yes_full, 500 | jvm | 45,500 (35,100 to 55,100) | 174 (114 to 189) | 187 (110 to 191) | 261.9 |
| yes_full, 500 | native | 39,600 (33,100 to 40,900) | 190 (180 to 194) | 192 (186 to 194) | 208.9 |

Record API, one `new_document().set()...save()` per row:

| WAL flush, rows per arm | package | `save()` of a new document, one tx | `save()` bare (auto) | one tx / bare |
|---|---|---|---|---|
| no, 10000 | jvm | 104,000 | 46,600 | 2.2 |
| no, 10000 | native | 45,300 | 17,700 | 2.6 |
| yes_nometadata, 2000 | jvm | 59,900 | 181 | 331.4 |
| yes_nometadata, 2000 | native | 30,000 | 159 | 188.1 |
| yes_full, 500 | jvm | 38,100 | 187 | 203.7 |
| yes_full, 500 | native | 24,200 | 194 | 125.1 |

One SQL statement over 20,000 rows (JVM / native, ms, median of 5): `UPDATE t SET score = score + 1` bare 71 / 65 against inside one transaction 49 / 69. A statement is one commit, not one per record.

100,000-row result (JVM / native, ms, median of 5): list of dicts `to_list()` 121 / 132, Arrow `to_arrow()` 69 / 118. (sqlite3, DuckDB and LadybugDB in the group A table above.)

Batch calls with the engine flag off (today) against on (the PR), interleaved pairs, fresh database per run, ratio on/off below 1 = faster with the flag on, and a control pair (off against off) for the noise:

| package | arm | off, median s | on, median s | ratio on/off, median (range of 11 pairs) | control off/off, median (range) |
|---|---|---|---|---|---|
| jvm | insert_many_50000 | 0.0532 | 0.0537 | 1.01 (0.441 to 1.046) | 1.007 (0.971 to 1.224) |
| jvm | graph_batch_20000v_40000e | 0.1216 | 0.1198 | 0.97 (0.495 to 1.139) | 0.984 (0.811 to 1.22) |
| native | insert_many_50000 | 0.0794 | 0.0783 | 0.986 (0.808 to 1.042) | 0.998 (0.867 to 1.089) |
| native | graph_batch_20000v_40000e | 0.157 | 0.1553 | 1.004 (0.777 to 1.234) | 1.041 (0.948 to 1.108) |

Reading: with the default WAL level a bare write costs 3 to 5 times a row in one transaction; with a flush level that waits for the disk it is a few hundred times (one commit about 5 ms here, the same as a transaction around each row). `insert_many` and `graph_batch` do not change with the flag. For scale: sqlite3, DuckDB and LadybugDB flush at every commit, so their bare-write rate in the group A table is in the tens to low hundreds of rows per second; ArcadeDB's default rate is far above that because the engine does not flush the WAL at commit by default (a power loss can lose recent commits, durability page), and with a flush level on it lands in the same range as DuckDB and LadybugDB.

## 5. Agent fitness (the owner's goal: embedded multi-model memory for agents)

1. First write and first query in five minutes. Today: the quickstart's first write needs `with db.transaction():`, `create_database` fails on the second run, `open_database` fails on the first (no open-or-create, [R] `raw/open-probe.txt`), and `import arcadedb` is slow for an embedded library (`importlib.metadata` and, when installed, numpy; [R] `raw/importtime.txt`). sqlite3, DuckDB, LadybugDB, LanceDB open or create with one call and write with no transaction.
2. Errors a model can repair. [R] The JVM build's `ArcadeDBError` has no attribute; the text is `Command failed: com.arcadedb.exception.TransactionException: Transaction not begun`, no hint. DuckDB, psycopg and SQLAlchemy carry a class, a code, or a link. In the memory-task run (section 5.3) the first-try errors of DuckDB (2) and LadybugDB (3) came with texts, one of them an internal assertion; ArcadeDB's only first-try failure raised nothing and returned a wrong result.
3. One-call patterns, six memory tasks in four libraries (agent run, `raw/memory-tasks.md`, all asserts passed, both wheels, strict and auto):

| task | sqlite3 | duckdb | ladybug | ArcadeDB (strict, as shipped) | ArcadeDB-auto |
|---|---|---|---|---|---|
| T1 insert with links | 6 / 5 / commit / no (loop over entities, `executemany` for links) | 5 / 3 / no / no (`executemany`, insert, `executemany`; guard for empty mentions) | 9 / 2 / no / no (two statements; guard for empty mentions) | 10 / 6 / txn / no (3 entity upserts in a loop, vertex, 2 edge statements) | 9 / 6 / no / no |
| T2 upsert by key | 4 / 1 / commit / yes (`ON CONFLICT DO UPDATE`) | 3 / 1 / no / yes (`ON CONFLICT DO UPDATE`) | 6 / 1 / no / yes (`MATCH` owner, `MERGE ... ON CREATE SET ... ON MATCH SET`, `MERGE` link) | 6 / 2 / txn / no (`UPDATE ... UPSERT WHERE` with `ifnull`, then `CREATE EDGE ... IF NOT EXISTS`) | 5 / 2 / no / no |
| T3 5 latest as dicts | 2 / 1 / no / yes (`row_factory = sqlite3.Row`, `dict(r)`) | 3 / 1 / no / yes (dicts built from `cur.description`) | 3 / 1 / no / yes (`rows_as_dict()`) | 2 / 1 / no / yes (openCypher, `to_list()`) | 2 / 1 / no / yes |
| T4 3 nearest, importance >= 0.5 | 4 / 1 / no / no (SQL for the rows, numpy brute force for the ranking) | 3 / 1 / no / yes (`ORDER BY array_cosine_distance(...) LIMIT 3`, exact scan, no index) | 4 / 1 / no / yes (`array_cosine_similarity`, exact scan, no index) | 3 / 1 / no / yes (`vectorNeighbors(..., {where: 'importance >= 0.5'})` on an LSM_VECTOR index) | 3 / 1 / no / yes |
| T5 delete entity with dependents | 2 / 1 / commit / yes (`ON DELETE CASCADE`, needs `PRAGMA foreign_keys = ON` once per connection) | 3 / 3 / no / no (mentions, memories, entity, in that order, each its own commit) | 2 / 1 / no / yes (`OPTIONAL MATCH ... DETACH DELETE m, e`) | 3 / 2 / txn / no (delete memories via `in('ABOUT')`, delete entity) | 2 / 2 / no / no |
| T6 de-duplicate | 3 / 1 / commit / yes (`row_number() OVER (PARTITION BY text ORDER BY ts, key)`) | 4 / 2 / no / no (mentions first, then memories, same window query twice) | 3 / 1 / no / yes (self-join `MATCH (a:Memory), (b:Memory) WHERE ... WITH DISTINCT b DETACH DELETE b`) | 7 / 2 / txn / no (query, Python loop, `DELETE ... WHERE key IN :keys`) | 6 / 2 / no / no |
| total (T2 counted once) | 21 lines / 10 calls / 4 commits | 21 / 11 / 0 | 27 / 7 / 0 | 31 / 14 / 4 txn | 27 / 14 / 0 |

   What it says: ArcadeDB needs more calls for linked inserts (an entity upsert per name, the vertex, two edge statements) than LadybugDB's `MERGE`; filtered similarity is one statement with an index (`vectorNeighbors` with `where`), the best of the four; de-duplication needed a query, a loop and a delete after four single-statement forms did nothing or deleted every row. The bindings docs do not show `UPSERT`, `CREATE EDGE ... IF NOT EXISTS`, or deleting a vertex with its edges: the agent took them from the engine docs. This is the "docs page for agent memory" of #306 item 4.
4. Plain Python results: yes (`to_list()` dicts, `to_arrow()`, `to_dataframe()`, `to_polars()`); the cost is `to_list()` of 100,000 rows, behind sqlite3, DuckDB and LadybugDB in the table of section 4 (noisy, one run each).
5. Concurrency, durability, size, cold start. Several agents on one store: one process per database (embedded); share one `Database` between threads, a transaction per thread [D concurrency.adoc]. Durability after kill: the crash probes on the concurrency page; default WAL flush `no` loses recent commits only on power loss [D durability.adoc]. Install: jvm 74 MB wheel, native 66 MB, against 25 MB (DuckDB) and 10 MB (LadybugDB). Cold start: the table of section 4 (the native build creates a database in tens of milliseconds, the JVM build also starts the JVM).
6. Proposed pre-registered "Python API fitness" study (NOT run). Question: how often does a model that has never seen the library write working code for a memory task from the quickstart alone, and how many repair rounds does it need. Design: 30 memory tasks (the six of section 5.3 as seeds, plus upsert-many, time window, delete by age, link two memories, merge entities, count by kind, export, reopen and read back, and so on), four libraries (sqlite3, DuckDB, LadybugDB, ArcadeDB strict and ArcadeDB auto as two arms), the library's own quickstart as the only context, 5 samples per task and model, up to one repair round that shows the exception text, grading by an assert script on the resulting database. Primary outcome: share of tasks passing at the first attempt and after one repair; secondary: lines, calls, error texts. Models: `claude-sonnet-5-5` for the main arm, `claude-haiku-5-5` as a cheap floor, `claude-opus-5-5` for a ceiling. Pre-register the task list, prompts, graders and analysis before the first call. Token assumptions per attempt including one repair round: 72 attempts form the pilot, 16,000 input and 4,500 output tokens (an estimate to be replaced by `usage` from the pilot), prices from the table of the claude-api skill cached 2026-11-03:

| model | attempts | input tokens | output tokens | cost, USD |
|---|---|---|---|---|
| claude-opus-5-5 | 600 | 9.6 M | 2.7 M | 92 |
| claude-sonnet-5-5 | 600 | 9.6 M | 2.7 M | 46 |
| claude-haiku-5-5 | 600 | 9.6 M | 2.7 M | 2 |
| all three | 1800 | | | 141 |

   A pilot of 6 tasks, 4 libraries, 3 samples = 72 attempts on Sonnet 5.5 would cost about 5.5 USD (inside the 25 USD cap of the existing LLM arm). The full Sonnet 5.5 arm is about 46 USD, all three models about 141 USD: needs an explicit budget from the owner.

## 6. Break-risk analysis of flipping the default

### 6.1 Callers in the repos we control

- `ArcadeData/arcadedb-python` (checked at `origin/main` da89d87): src, tests, examples, docs. Every bare write raised before, so no working code depends on a bare write. What depends on the strict error: 9 tests (`test_transactions_behavior.py` 2, `test_values_and_records_behavior.py` 1, `test_graph_api.py` 1, `test_native_one_row_crossings.py` 3 that pin the crossing list of the strict path and 2 veto tests that pin it incidentally), 5 docs pages (quickstart, transactions, concurrency, asyncio, values-and-records) and the README, 3 docstrings (`core.py`, `aio.py`, `_native/records.py`). All updated in the PR. No example under `examples/` uses `set_auto_transaction` or the error.
- `mmdbbench` (harness and experiments), `tiervec`: no reference to `set_auto_transaction`, `auto_transaction` or `Transaction not begun` [R grep]. 13 experiment files and 6 files of `benchmarks/python-bindings` use `db.transaction()` or `begin()`: unchanged by the flip.
- `arcadedb-embedded-python/bindings/python` (the retiring old repo): has the same text and tests; not touched, and its bindings are not the package that this change ships in.
- The agent-memory workloads of #306: the issue is a plan, there is no workload code in the repo to grep; the six memory tasks of section 5.3 stand in, and they pass in strict and auto.

### 6.2 Edge cases, each run on both wheels (`probe_semantics.py`, `raw/semantics-*.txt`) and pinned by a test of the PR (`tests/test_auto_transaction_default.py` unless named)

| Case | Result with auto on | Test |
|---|---|---|
| bare write | commits at once, `is_transaction_active()` False, visible to other threads | `test_a_bare_write_commits_at_once_and_leaves_no_transaction` |
| explicit `begin()` then statements, then `rollback()` | not committed for you, rolled back | `test_an_explicit_begin_is_not_committed_for_you` |
| nested `with db.transaction()`, inner raises and is caught | inner undone, outer commits | `test_nested_blocks_keep_their_rules...` |
| failing multi-row statement (`INSERT ... VALUES (20),(21),(20)`) | whole statement undone, handle usable | `test_a_statement_that_fails_in_the_middle...` |
| SQLScript without `BEGIN` | each statement commits alone (first stays when the second fails) | `test_a_script_commits_each_statement_alone...` |
| SQLScript with `BEGIN; ...; COMMIT;` | all or nothing | same test |
| `query()` | opens no transaction; a write through it is refused (`QueryNotIdempotentException`) | `test_a_query_opens_no_transaction...` |
| `save()` of a new and an existing record, `delete()`, `new_edge().save()` | commit on their own on both builds | `test_save_and_delete_of_a_record_commit_on_their_own` |
| `insert_many`, `graph_batch` | own transactions, join or refuse the caller's as before; speed unchanged (section 4) | `test_insert_many_...`, `test_graph_batch_...` |
| other thread, no transaction, while main has one open | commits alone; main's rollback does not take it back | `test_a_thread_without_a_transaction_commits_alone...` |
| read-your-writes across a statement boundary | the next statement and other threads see it | first test |
| `commit()` with nothing open | still raises `Transaction not begun`; `rollback()` silent | `test_a_commit_with_nothing_open_still_raises...` |
| `run_in_transaction` | unchanged | `test_run_in_transaction_still_runs...` |
| asyncio facade `command` | commits | `test_the_asyncio_facade_commits_a_bare_command` |
| read-only database | write refused with the read-only error, not a transaction error | `test_a_read_only_database_still_refuses...` |
| embedded server database | default on, also `get_database` of the same name | `test_the_database_of_an_embedded_server...` |
| HTTP client of the embedded server | `INSERT` with no `begin` already worked with the flag off; unchanged [R `raw/server-probe-jvm.txt`] | probe only |
| reopen | the default is back on whatever the last run set (not stored) | `test_a_database_that_was_opened_again...` |
| strict mode | `set_auto_transaction(False)`: bare write raises, `save()` raises, nothing written | `test_in_strict_mode_...`, `test_transactions_behavior.py` |
| WAL flush | commit cost is the flush; same per-row cost with `with db.transaction()` per row (section 4) | docs table |
| engine `autoTransaction` flag | the bindings set it on every database they hand out; `isAutoTransaction()` reads it back on the JVM build [R]; the native build mirrors it | `test_auto_transaction_is_on_by_default...` |

### 6.3 Residual risks (not eliminated, written into the docs)

1. Code that used the error to catch a forgotten transaction now commits statement by statement. The same holds in DuckDB, asyncpg, LadybugDB, and strict mode brings the error back.
2. A loop of single writes pays one commit per row: 3 to 5 times slower with the default WAL level, hundreds of times with a flush level that waits for the disk (section 4). Same cost as `with db.transaction():` around each row, which strict-mode code already pays.
3. On the native build a bare `save()` of an existing record runs the stale-record check and the write as two statements, so the optimistic check does not cover both outside a transaction (the check is "in the caller's transaction" by its own docstring). Not tested for a lost update; the docs say to use a transaction when two writers may change one record. Needs a concurrent-writer test before 26.12.1 if the owner wants it pinned.
4. The flag is on the engine's shared database object, so for an embedded server it applies to its HTTP clients too; measured: no visible change (their commands already ran without `begin`).
5. A multi-statement SQLScript without `BEGIN` used to raise; now it commits per statement (documented).

## 7. Options

| | Break risk | Migration | First five minutes |
|---|---|---|---|
| (a) flip the default in the Python layer, strict mode = `set_auto_transaction(False)` | no working program breaks; tests and code that assert the error need `set_auto_transaction(False)`; section 6.3 | one call after opening | fixed |
| (b) keyword on `open_database`/`create_database`, default strict now, flip later | none now | a deprecation cycle and one more keyword | unchanged for one release |
| (c) keep the default, put the fix in the message and the quickstart | none | none | still fails once; a model repairs it from the hint |
| (d) `db.execute()` that autocommits | none | one more call to learn | `db.command` keeps failing |

Recommendation: (a), with the hint of (c) added to the strict-mode message later. Evidence: none of the 23 other libraries refuses a bare write; no working code breaks; both builds behave the same in every case of section 6.2; the one real cost (commit per row) is the same as today's idiom and is measured and documented.

## 8. Gaps, ranked by how much they hurt agent memory (ArcadeData/arcadedb-python)

| Rank | Gap | Issue | Evidence |
|---|---|---|---|
| 1 | A bare write raises: the first write of the quickstart fails | #478, PR #479 (not merged) | section 2 and 6 |
| 2 | No open-or-create: `create_database` fails on the second run, `open_database` on the first | #474 | `raw/open-probe.txt`; four libraries open or create in one call |
| 3 | Errors are one class with a Java text, no code, no hint, no subclass for a duplicate key or a conflict | #475 | section 3, `raw/open-probe.txt`; psycopg, DuckDB, SQLAlchemy |
| 4 | `import arcadedb` is slow and eager (`importlib.metadata`, numpy) | #477 | `raw/importtime.txt`, section 4 |
| 5 | No `py.typed`, no stubs | #476 | both wheels |
| comment | The docs have no recipes for upsert, `CREATE EDGE ... IF NOT EXISTS`, delete with edges, de-duplication, filtered similarity | comment on #306 (item 4) | section 5.3 |

Not filed, judgement: no PEP 249 (LadybugDB and neo4j have none either); wheel size (74 and 66 MB; #370 covers memory, #313 the JVM cold start); the DELETE-with-subquery dedupe that returned a wrong result (needs a reduced repro before anyone calls it an engine bug); no priority labels exist in the repo, so the issues carry a kind and an area only.

## 9. What to hold back from 26.12.1 (release about 2026-12-02)

- State at the end of the audit: #479 is open, not merged, all PR checks green (JVM linux/amd64 on Python 3.11 and 3.14; native parity linux-x86_64 on Python 3.11, 3.12 and 3.14; pre-commit, Bandit, docs build). Milestone 26.12.1 is set on #478 and #479; set it back to 27.1.1 if the two open items below are wanted first. The macOS and Windows legs did not run (a pull request runs Linux x86-64 only unless it carries `ci:full`; I did not add the label because the runner pool is shared). Local full suites on the final commit: JVM 4088 passed, native 4144 passed and 113 counted skips.
- Keep in 26.12.1 only the flip (#478) and only if both builds are green in the PR jobs of #479. It changes a default in a final release one week out, so I would also want a `26.12.1.devN` that carries it on PyPI for a few days before the final, and the release note line ("Writes outside a transaction commit on their own") in the notes. If any parity leg is red or the owner wants more time: 27.1.1.
- Before the flip ships: write the concurrent-writer test for a bare `save()` of an existing record on the native build (residual risk 3 of section 6.3). Not done here.
- Hold back: the strict-mode hint (#475, a design decision about the error type), typing (#476, count what a checker reports first), import time (#477, needs an interleaved A/B), open-or-create (#474, the name is open).
