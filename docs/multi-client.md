# How databases handle concurrent clients

The [fresh comparison](https://github.com/humemai/mmdbbench/issues/1065) measures how throughput, response times, and failures change as more clients use the same store. Run one, two, and four clients on every eligible workload and deployment at the small size first. Include transactional and analytical workloads across all models. Repeat the same matrix at large. Report an outcome or a reason for every entry, including unsupported operations and missing adapters. Keep setup, recovery checks, and the [ordered vector stream](streaming-vector.md) separate.

Register a fresh baseline with the same total CPU and memory as the concurrent tests. The [26.12.1 kit](../research/studies/small-pass-20261227/README.txt) only runs one client and uses separate server allowances.

## Independent tests on EX63

Each test has its own store. Four independent tests can each have four clients. All clients and services in a test [share its budget](#one-budget-for-the-whole-test).

- Small uses two cores of CPU time per test and four parallel slots on the eight performance cores.
- Large first tries the same allocation. If individual combinations exceed memory, run fewer tests at the same quota. If calibration finds no safe four-test combination, qualify four cores per test and two slots for the entire large comparison ([#174](https://github.com/humemai/mmdbbench/issues/174)). Repeat the thread, memory, and interference checks at that quota before timing. A change in CPU budget prevents attributing a difference between sizes to data volume alone.

Choose the allocation before scoring, independently of engine speed. At each size, measure whole-test memory peaks with the actual data and indexes. Include a memory-heavy test alongside lighter tests in the pilot. The [mixed queue](../experiments/shared_queue.py) takes the first pending test in seeded order that fits and has no other repetition running. Admit only combinations whose budgets fit with headroom and whose duplicate control runs meet the preregistered interference tolerance. Leave slots empty when necessary. Record actual overlap and capacity failures. Never lower the client count or give a single engine extra CPU to fill a slot.

## Which databases to test

Start with every deployment in the [small study configuration](../research/studies/small-pass-20261227/config.env). Run each workload below on each listed deployment for its model. Keep the four ArcadeDB builds separate (embedded JVM, embedded native, server JVM, and server native), and both SurrealDB deployments separate. The common group includes these six deployments, ArangoDB, and HumemDB. A listed deployment is a candidate, not a claim that every operation works.

| Model | Candidates | Workloads |
| --- | --- | --- |
| Tables | ArangoDB, both SurrealDB deployments, HumemDB, SQLite, PostgreSQL, DuckDB | Separate transactional and analytical tests |
| Documents | Common group, SQLite, MongoDB, PostgreSQL | Separate transactional and analytical tests |
| Graphs | Common group, Neo4j, LadybugDB | Separate interactive and analytical tests. Run every ArcadeDB deployment with and without its graph analytical view in the graph, LSQB, and SNB BI reads. |
| Vectors | Common group, SQLite vec1, Qdrant, pgvector | Search and update visibility |
| Text search | Common group, SQLite FTS5, Elasticsearch | Search and update visibility |
| Time series | Common group, SQLite, DuckDB, TimescaleDB | Queries and appends |
| Key-value | Common group, SQLite, Redis | Reads and writes |
| Cross-model | Common group, PostgreSQL, and the composed Qdrant, Neo4j, and SQLite stack | End-to-end operations |
| Lifecycle | Common group, PostgreSQL, SQLite | Sustained changes and a separate recovery check |

Compare engines within a workload and deployment class. For each combination, record whether the operation is supported, unsupported by the engine, missing from the adapter, or inapplicable to the workload. Record the reason. Keep timeouts, errors, and wrong answers visible. The [coverage table](coverage.md) describes the harness as it exists today.

## What clients do

Use the same datasets, query forms, and correctness checks as the [lane definitions](next-design.md#3-the-lanes). Start with independent reads on a fixed snapshot. Where writes apply, also test disjoint write keys and a common hot set separately. Give each client its own seeded stream. Do not mix the following workloads in one score.

| Lane | Concurrent reads | Writes or reason to omit them | Check |
| --- | --- | --- | --- |
| Table OLTP | Look up rows by key | Run the transaction mix and read-modify-write separately | Committed balances, row counts, and lost updates |
| Table OLAP | Run TPC-H queries with distinct bindings | Read-only analytical suite | Compare each answer with its reference |
| Document OLTP | Fetch by key | Update nested fields and upsert | Verify versions and unchanged fields |
| Document OLAP | Filter and aggregate | Read-only analytical suite | Compare grouped results with the snapshot |
| Graph OLTP | Run interactive traversals | Insert nodes and edges | Check endpoints and committed paths |
| Graph OLAP | Run BI and LSQB queries | Read-only analytical suites | Verify counts and result sets |
| Vector | Search with fixed recall target | Add and replace vectors in a separate mixed workload | Measure recall on a frozen snapshot, then check visibility of known IDs after writes |
| Text search | Search the same judged sample | Add and update documents in a separate mixed workload | Score the snapshot and time visibility of unique tokens separately |
| Time series | Query overlapping time windows | Append timestamped batches | Check counts and aggregates through a committed watermark |
| Key-value | Read uniform and hot keys | Update and read-modify-write | Compare committed values with the operation log |
| Cross-model | Search, traverse, and fetch a document | Insert linked records while readers query | Check linked IDs, partial commits, and visibility across stores |
| Lifecycle | Read while writers change records | Insert, update, and delete during steady state | Compare acknowledged writes with recovered state in a separate fault test |

Load, index creation, startup, restart, and recovery happen once per store. Time them separately. A recovery test can interrupt concurrent writers, but restart time is a property of the store. A stack uses one logical client per end-to-end request stream, including all calls to its components. Count a completed request once.

For vectors, first reproduce the [single-client stream](streaming-vector.md). Report concurrent tests separately and compute exact answers at a committed snapshot shared by all clients.

## What counts as one client

**One rule for every suite.** Each client is its own process with its own connection wherever the database allows it: every server, and every embedded engine that lets several processes open the same files. Clients are threads of one process only where the engine forces it (one process may open the store), each with its own connection or cursor where the library has one. Every row of a several-client test records which of the two it used (`client_mode`), and the results page shows it, since Python threads share one interpreter lock and that can hold a threaded engine back. Every database gets the same client counts and rules. A database that still cannot run a count after this setup keeps that count's outcome and reason on its row.

The timed tests choose per engine class (`client_mode`): embedded ArcadeDB and embedded SurrealDB run threads, DuckDB runs processes for reads and threads for writes, and the other engines of the table, document, and text lanes run processes.

A client issues one logical request, waits for its outcome, and then sends the next. Use a start barrier and independent connections to **one shared store**. Prepare the connections before the measurement window. Instrument the driver to confirm overlapping requests and flag a saturated driver.

- **Server.** Each client owns a session with the same server instance. Keep the connection open. Record connection pool limits.
- **Embedded.** Use separate processes where the engine supports several of them on the same store. Else use a thread with its own supported connection or session. If the engine requires a shared database handle, share that handle and keep transaction state private. Check whether the language runtime serializes calls.
- **Single writer.** For example, two SQLite writers open independent connections to the same file. Include waiting for the writer lock in latency. Do not put an extra lock in the harness to hide contention. Record busy responses and failed commits. Where the engine cannot accept the requested clients, report the limitation.

## Single-container key-value pilot

Run [the pilot](../experiments/shared_pilot.py) as a non-root user on x86-64 Linux with a local systemd Docker daemon and cgroup v2. Each trial starts with a fresh store. Driver threads and server share two CPUs of time and 2 GiB in this example. The host checks process placement and limits before the trial. A restart check requires the same driver and a new server, identified by PID and start time. Require exit status zero and keep the JSON lines with their `budget_checks`.

Use uv-managed CPython 3.13. Have the [pinned server images](../experiments/key_value_lane/key_value_engines.py) and `python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` available locally. The launcher mounts the runtime, Python packages, and harness read-only and never pulls images.

```sh
set -e
for engine in sqlite redis humemdb humemdb_http surrealdb_embedded surrealdb postgresql arangodb
do
    MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with humemdb==0.13.0 --with redis==8.2.1 --with 'surrealdb[embedded]==3.0.0' --with 'psycopg[binary]==3.3.11' --with python-arango==8.4.0 python -I experiments/shared_pilot.py "$engine"
done
```

Each row’s `shared_cpu` records the change in the group’s `cpu.stat` from just before the trial to just after it. This includes client connections, initial and final snapshot checks, operations, and any background work in the container during the trial. It excludes the initial load and restart checks. The group’s `usage_usec` includes the driver and all server processes. Adding process CPU would count their work twice. The row also records `nr_periods`, `nr_throttled`, and `throttled_usec`. Missing counters, a changed group, or a decrease in a counter abort the check. These diagnostics cannot identify either process’s share or establish a per-query cost.

The ArangoDB and SurrealDB servers run only in the shared pilot. Both verify the snapshot after a clean restart. Use `--store-parent DIR` for a private store on local disk. The launcher removes it after removing the container.

- `surrealdb` opens one WebSocket per client and checks the one-second RocksDB sync interval in the log.
- `arangodb` opens an HTTP session per client without retries. It checks `waitForSync=false` and the 100 ms RocksDB sync interval. Only the Python driver uses the read-only glibc libraries copied temporarily from the pinned Python image. The server uses its own libraries.

By default the launcher uses the current CPU affinity and runs one, two, and four clients. Set `MMDB_HELPER_CPUS` to the common CPU list when testing a particular core type. Use `--clients 1` for a short check. PostgreSQL is a separate control. SurrealDB embedded shares one SDK handle. Check `peak_in_flight` for overlapping requests. This pilot does not time the workload, test crash recovery, or change the registered studies.

### ArcadeDB key-value checks

Run each embedded build in its own environment. The threads share one database handle. On the servers each thread owns an HTTP session. The pilot disables application retries and request replay. The ordinary key-value workload keeps its existing retry policy.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb-jvm==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_jvm
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server_native
```

A client stops at its first error. A conflict fails that trial and the command exits nonzero after the remaining fresh stores. Each client writes a different field even when targeting the same key. This lets the pilot check the state implied by acknowledged writes both before and after reopening the database or restarting the server. A matching snapshot after a conflict does not turn it into a pass. For a write with an unknown outcome, such as a lost reply, both snapshot comparisons are indeterminate (`null`). Keep `conflicts`, `unfinished`, and the two snapshot checks with the trace.

## One budget for the whole test

Use one CPU quota and one memory ceiling for the driver, all clients, and every database service together, at every client count. Linux schedules the processes within that budget. Either side can use spare capacity. Adding a connection or a service must not increase the allowance. Apply this rule to every database and workload in an equal-budget comparison.

Before timing, run [the budget check](../experiments/cell_budget.py) on the Linux host after opening the database and after each restart. Supply the planned CPU list, core count, memory in MiB, and path of the dedicated `mmdb-*.scope` or `mmdb-*.slice` relative to the cgroup v2 root, with a leading slash. Get host PIDs from the launcher. Count processes, so four client threads in one driver need one `--client`. For an embedded database use `--servers 0` and omit `--server`. For a stack, repeat `--server` for every service process. Set both counts from the deployment plan.

If the driver and every service run in one container on a systemd Docker host, pass `/system.slice/docker-<ID>.scope` as the parent. Use the full 64-character ID returned at launch. Supply the process IDs as seen on the host. A process ID from inside the container can refer to an unrelated process on the host. A server in a second container under a matching quota fails the check.

```sh
uv run --no-project python -I experiments/cell_budget.py --parent "$CELL_GROUP" --cpus "$CPU_LIST" --cores "$CORES" --memory-mib "$MEMORY_MIB" --clients 1 --client "$DRIVER_PID" --servers 1 --server "$SERVER_PID"
```

Save the JSON and require exit status zero. The check reads the declared process leaders twice, verifies their CPU masks and group membership, and checks the parent quota and period, memory ceiling, and disabled swap. It rejects a lower CPU rate, memory ceiling, or memory throttling threshold along the cgroup path. It cannot discover omitted services, guarantee exclusive use, or monitor changes between checks. The launcher must track the complete deployment, keep other tests out, and measure the shared group once.

This is a standalone diagnostic. PostgreSQL in every single-client lane that runs it (the vector lane's pgvector among them), Redis in the key-value, time-series, and lifecycle lanes, TimescaleDB in the time-series lane, Qdrant in the lifecycle and vector lanes, Elasticsearch in the document and text lanes, MongoDB in every lane that runs it, the SurrealDB server and both ArcadeDB server builds in every single-client lane that runs them except the vector lane, and Neo4j (alone or in the composed stack) and ArangoDB in every single-client lane that runs them except the vector lane, run the driver and the server in [one container](../experiments/one_container.py) with one budget, and each run checks it. The other Docker launches of the single-client lanes still give the driver and each container independent limits. Keep those tests out of equal-budget comparisons until [#1112](https://github.com/humemai/mmdbbench/issues/1112) has moved them. The untimed correctness pilot below can still exercise these deployments.

The interpreter is the host's, mounted into the database's image, so it must run on that image's C library. Start the harness with uv's managed Python (`UV_PYTHON_PREFERENCE=only-managed`, or `uv run --managed-python`); a distribution's or a CI runner's Python can fail to start in an older image.

The one container is the database's own pinned image (for an ArcadeDB, ArangoDB, or TimescaleDB server, an image built from it with a glibc runtime for the harness's Python, [`Dockerfile.glibc`](../experiments/Dockerfile.glibc)). The uv-managed Python, its environment, the harness, and the work and data folders are mounted at their host paths, and the server is a child of the driver. Its limit is the one an embedded database's scope gets, with no swap. A store is a directory in the work folder, copied and dropped from the page cache for each run. A store that an earlier harness loaded into a Docker volume has to be loaded again. The row's `cgroup_peak_mib` covers the whole test, so it has no `server_*` figures, and its CPU time and disk bytes are `scope_cpu_s`, `scope_io_read_mib`, and `scope_io_write_mib`, read from the container's own cgroup.

Each row of the single-client lanes says which case it is in `budget_shared`. It is `true` only when the driver’s scope passed the check before the database opened and again after, and no database process runs outside that scope. That covers embedded databases and a server that the driver starts inside its own scope. It is `false` for a database in one or more Docker containers, and for a run that did not reach the second check. Compare rows as equal-budget only when both say `true`.

## Trial and reporting

1. Re-run the one-client baseline with the same driver, data snapshot, durability settings, cache procedure, CPU quota, and memory cap as each concurrent test. Keep the total resources of the test fixed as clients increase. Restore a fresh copy of the starting store before each repetition.
2. Pilot each workload at one, two, and four clients. Check for driver bottlenecks, observed overlap, and memory pressure across all deployment classes. Register these counts, workload mixes, hot-set size, warm-up, measured duration, and sample requirements before timing. The counts, warm-up, duration, and repetitions are [decided](decisions.md#how-a-multi-client-trial-is-timed-2026-12-31). A count that only one engine can sustain still needs an outcome for the others.
3. For the pilot, apply the same deadline to each logical operation as at one client. Use no harness retries in the pilot. The timed trial sends a write again only after a reported write conflict, and counts it ([decisions](decisions.md#how-a-multi-client-trial-is-timed-2026-12-31)). Count engine retries where observable. Record time spent waiting, conflicts, busy responses, timeouts, and unknown commit outcomes. Reconcile uncertain commits against the log before scoring. Validate snapshot answers against the reference and concurrent writes against the engine's declared isolation and durability guarantees. Use synchronized checkpoints for final-state comparisons. Report visibility lag separately from incorrect answers.
4. Count successful operations completed per second and report p50, p95, and p99 end-to-end latency by operation, with sample counts. Include wait time. Report attempted, successful, failed, and unfinished requests separately, including requests still outstanding at the window boundary. Drain them for the correctness check. Suppress performance figures for incorrect results.
5. Use the same seeded order as the single-client study. Collect three valid repetitions per cell at each client count, including the baseline. Replace attempts invalidated by documented interference. Keep the full observed range. Compare each count with its own one-client baseline. Report memory, CPU time, and quota throttling alongside throughput. Publish the exact client model, limits, and coverage exceptions with the results.

A read that started inside the 60 s window runs to its end and counts, the rate is over the time to the last completion, and the row records how many finished after the window (`ops_after_window`). The figure of a timed client test is its throughput: latency (median, p95, and p99 from 1,000 operations) and the number of operations are published beside it and take no part in the spread rule or the A/A control. A timed run of every client count of one test gets the memory limit learned from the test with the most clients: only that one is calibrated, and the smaller counts take its peak and wall time.

The timed runner (`experiments/mixed_pass.py --part clients`) runs the graph reads `G01` to `G09`, LSQB, and the SNB Interactive reads with 1, 2, and 4 clients ([registration](../experiments/graph_lanes/PREREG-graph-lanes.md)). It runs SNB BI, the graph writes `G10` to `G14`, and the SNB Interactive updates the same way; a write is sent once on a fresh copy of the store, so its window ends when its operations are used up. It runs the time-series queries and appends the same way ([registration](../experiments/time_series_lane/PREREG-time-series-lane.md)). It runs the TPC-H queries the same way ([registration](../experiments/table_lanes/PREREG-pass-3.md)); the TPC-H update sets run with no client count yet. It also runs the vector searches, unfiltered and within a scope ([registration](../experiments/vector_lane/PREREG-vector-lane.md)); the vector writes stay a one-client test. It runs the cross-model reads the same way ([registration](../experiments/cross_model_lane/PREREG-cross-model-lane.md)); the cross-model writes run with no client count yet. The checks below are untimed.

### LSQB and SNB reads on the other graph databases

`shared_pilot.py --graph --graph-suite lsqb`, `snb`, or `snb-bi` checks ArcadeDB (both embedded builds and both servers), ArangoDB, both SurrealDB deployments, and Neo4j with the driver and the database in [one container](#single-container-key-value-pilot). The four ArcadeDB deployments without the graph analytical view run LSQB and SNB BI, not SNB Interactive. Each client count gets a fresh store, loaded by the graph lane’s own loader on the generated stand-in (LSQB smoke, SNB micro) and checked by the lane’s record counts. Answers are compared with LSQB’s reference counts or the lane’s SQLite reference.

Each binding is first sent once by one client. A query that fails there is listed in `single_client_failures`, the trial fails, and the concurrent part runs the remaining queries. Each client then runs every remaining binding, starting at a different one, and stops at its first failure. Every client reads all records before its requests, and again after them if every request succeeded. The pilot reads them again on a new connection and after reopening or restarting. No failed request is sent again, except for the embedded ArcadeDB `BI15` transaction described below.

Some BI texts write while they run. ArangoDB’s `BI15` stores the weights of its dates in the `weight15` collection, and Neo4j’s official `BI15` projects a GDS graph named `bi15`. Clients cannot share either name, so the first client keeps it and each other client gets its own (`weight15_1`, `bi15_1`, and so on). The record check leaves the collections out (`not_compared`). ArcadeDB writes and deletes `BI15_WEIGHT` edges in one transaction, and concurrent transactions can conflict on the pages they change. The ArcadeDB server reruns such an auto-committed request itself (`arcadedb.txRetries`, 3 by default). `BI15` on embedded ArcadeDB is the one exception to the pilots’ rule of no harness retries, which stays for every write workload: the conflict comes from our own rewrite, which writes temporary edges in a read query, and retrying a write conflict is part of a workload ([decisions](decisions.md)). The pilot reruns that transaction up to 100 times and counts the reruns in the row’s `conflict_retries`; the server’s own reruns are not counted. The three micro bindings of `BI15` share one date window, so this check cannot tell whether a transaction saw another’s weights. Neo4j gets APOC Core and GDS from its image, and builds the `BI19` and `BI20` projections at every server start.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with neo4j==6.4.1 python -I experiments/shared_pilot.py neo4j --graph --graph-suite snb-bi
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with numpy==2.6.0 --with arcadedb-jvm==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded --graph --graph-suite lsqb
```

The other databases take `python-arango==8.4.0`, `requests==2.34.2` (ArcadeDB servers), `arcadedb==26.12.1.post1` (`arcadedb_embedded_native`), `surrealdb[embedded]==3.0.0`, or `surrealdb==3.0.0`. These checks do not run updates, qualify the full datasets, or produce LDBC benchmark results.

## Concurrent workload coverage

Each row counts deployments in one suite of the [roster](../experiments/small_pass.py), which is the sealed [small study](../research/studies/small-pass-20261227/config.env) the HumemDB server, and the other ArcadeDB arms without the graph analytical view. A database can appear in several rows. **Any concurrent path** means the harness can issue at least one operation in that suite from multiple clients. **Pilot** counts deployments with a repeatable, untimed correctness check in this repository. Neither column counts passed queries or qualified deployments.

| Lane | Suite | Deployments | Any concurrent path | Pilot |
| --- | --- | ---: | ---: | ---: |
| `table` | OLTP | 8 | 8 | 7 |
| `table` | OLAP | 8 | 8 | 7 |
| `document` | OLTP | 12 | 12 | 11 |
| `document` | OLAP | 12 | 12 | 11 |
| `kv` | YCSB | 11 | 11 | 10 |
| `lifecycle` | steady state | 11 | 10 | 10 |
| `ts` | time series | 12 | 12 | 11 |
| `text` | search | 11 | 11 | 10 |
| `graph` | OLTP | 15 | 15 | 14 |
| `graph` | OLAP | 15 | 15 | 14 |
| `graph_lsqb` | LSQB | 15 | 15 | 14 |
| `graph_snb` | SNB interactive | 11 | 11 | 10 |
| `graph_snb_bi` | SNB BI | 15 | 15 | 14 |
| `cross_model` | linked | 11 | 11 | 10 |
| `vector` | vector | 12 | 12 | 11 |
| Total | | 179 | 178 | 164 |

The table analytics row counts the [stand-in and SF1 checks](#concurrent-table-analytics) for SQLite, PostgreSQL, HumemDB embedded, and DuckDB, and the [stand-in checks](#native-table-requests) for ArangoDB and both SurrealDB deployments. `humemdb_server` has no pilot. Its lane's own cells run it with 1, 2, and 4 clients, except in the lifecycle lane, which has no cells with a client count. The separate HumemDB HTTP checks and the PostgreSQL key-value pilot do not use the lane's server class and are not counted.

Regenerate the table from the repository root with the first command. The second prints each deployment’s operations, restrictions, and missing paths. Update the table when the inventory changes. The test in [test_multi_client.py](../experiments/test_multi_client.py) compares it with the generated rows.

```sh
uv run --no-project --with numpy==2.6.0 python -I experiments/multi_client.py coverage
uv run --no-project --with numpy==2.6.0 python -I experiments/multi_client.py matrix
```

Follow [concurrent workloads](https://github.com/humemai/mmdbbench/issues/1065), [HumemDB server qualification](https://github.com/humemai/mmdbbench/issues/1102), and [shared resource limits](https://github.com/humemai/mmdbbench/issues/1112) separately. A concurrent adapter still needs correct answers, verified total limits, and a matched one-client baseline before timing.

## Untimed correctness pilot

Run these commands from the repository root. The matrix reads the lane registries and the small-pass roster. Each pilot prints one JSON record per workload and client count. The pilots keep their tiny, untimed fixtures in private temporary directories under `/tmp`. Setup failures stop the pilot before a trial record is available. The Redis and PostgreSQL pilots need a local Docker daemon without user namespace remapping and the images pinned by `KVRedis.IMAGE` and `KVPostgres.IMAGE`. Both use private Unix sockets. Run the PostgreSQL pilot as a non-root user with libpq connection variables unset. The pilot refuses inherited connection options, even empty ones, before starting the private server.

```sh
uv run --no-project --with numpy==2.6.0 python -I experiments/multi_client.py matrix
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client.py sqlite
. experiments/humemdb.env
systemd-run --user --scope -p MemoryMax=2G -p MemorySwapMax=0 -p CPUQuota=200% -p CPUQuotaPeriodSec=10ms nice -n15 uv run --no-project --with "humemdb==$HUMEMDB_VERSION" python -I experiments/multi_client.py humemdb
systemd-run --user --scope -p MemoryMax=2G -p MemorySwapMax=0 -p CPUQuota=200% -p CPUQuotaPeriodSec=10ms nice -n15 uv run --no-project --with "humemdb==$HUMEMDB_VERSION" python -I experiments/multi_client.py humemdb_http
uv run --no-project --with redis==8.2.1 python -I experiments/multi_client.py redis
uv run --no-project --with 'surrealdb[embedded]==3.0.0' python -I experiments/multi_client.py surrealdb_embedded
uv run --no-project --with 'psycopg[binary]==3.3.11' python -I experiments/multi_client.py postgresql
MMDB_TEST_PRIVATE_PG=1 uv run --no-project --with pytest --with 'psycopg[binary]==3.3.11' python -m pytest -q experiments/test_multi_client.py -k postgres_independent
```

The matrix covers every deployment in the 12 kit lanes. It splits table, document, and base graph into OLTP and OLAP and keeps LSQB, SNB Interactive, and SNB BI separate. `path present` means the concurrent harness has a route for the listed operations. `missing` means the suite lacks that route. The `missing_concurrent_path` field also lists gaps within a suite. Read-only suites mark writes as inapplicable. The client model describes the existing adapter default. A restriction can rule out a client model, such as separate writer processes for embedded ArcadeDB, without excluding the deployment. The `pilot` field names the checks available here. Other combinations remain unverified.

The first executable checks use the key-value lane's micro data, session APIs, and versioned values. Each count and workload gets a fresh store of 100 rows. Each client has its own thread. Except for SurrealDB embedded, each thread owns a connection. SQLite and HumemDB each use a shared WAL database with `synchronous=NORMAL`. HumemDB opens a separate connection per thread in one process. Its existing process-based key-value workload is a different client model. Redis uses a private server with append-only persistence, `appendfsync=everysec`, and one connection per client pool. The server runs without networking, with 256 MiB and the host job's CPU allocation or one CPU by default. It serves a Unix socket in the trial directory. The driver names the container before starting it and stops it on exit, including an interrupt during startup. The pilot waits for a successful `PING` and checks that Redis client IDs remain stable.

The `humemdb_http` pilot uses the same locally loaded fixture as embedded. It requires Linux and the `setpriv` command from util-linux. The harness launches the pinned server on a loopback port and sets a parent-death signal so that the server stops if the driver dies. The Linux commands above use a systemd user scope to give each HumemDB pilot two CPUs of time and 2 GiB in total, with swap disabled. The HTTP server and clients share that allowance. The Python script alone inherits the caller’s limits. Each worker keeps one HTTP connection object, checks the reported WAL and synchronous settings, and closes it explicitly. After a successful trial the harness restarts the server and checks every row again. This checks a clean restart only. The pilot is separate from the registered matrix and does not qualify server-side loads, crash recovery, or timing.

SurrealDB embedded holds one SurrealKV store open with `sync=1s`. Its Python SDK does not provide independent embedded sessions. Each thread sends its own queries through the shared handle. The pilot counts one connection, reports the client count separately, and bypasses the key-value adapter's conflict retries. A conflict fails that stream on the first attempt. The synchronous SDK can serialize calls even when the driver reports overlap.

PostgreSQL is an additional SQL control outside the small kit’s key-value roster. Its pilot does not count toward the matrix or qualify other PostgreSQL workloads. It uses the key-value schema and one autocommit connection per client. The pilot checks distinct backend process IDs and reads back the bounded settings on each connection (`synchronous_commit=off`, `fsync=on`, and `wal_writer_delay=200ms`). It has the same container limits and network isolation as Redis. The separate lock test holds a row update open until another session reaches its 300 s statement timeout. After rolling back the blocker, it checks that four clients can update different fields of that row.

Each client checks the initial snapshot before the start barrier, issues 16 operations, and checks all rows after the final barrier if every call succeeded on time. An incomplete stream can leave an uncertain commit, so the trial fails and skips the full-plan comparison. `final_snapshots_verified` counts matching final snapshots. The final barrier allows time for the slowest client to finish its entire stream. Reads use a separate seeded sample per client. Disjoint updates use different keys. Hot updates target one row, with a different field per writer so every writer's final version must survive. This tests shared state and partial updates. Same-field races, transactional read-modify-write, and crash recovery require separate checks.

A query that never returns cannot be ended from inside its process. Each pilot process therefore announces every request and state check to a [watcher process](../experiments/pilot_limit.py). A vector check, which sends one search per probe, announces each of its queries, so each has the limit on its own. If one is still out 40 s after its limit, the watcher writes a record with `over_limit`, kills the pilot and its processes, and the run fails. The rest of that run is not sent. The wait lets a server end the query, or a served client give up, and report it first.

The driver makes no retries. Every request has the 300 s query limit: SQLite busy waits, PostgreSQL statements, and the HumemDB server use it, a served client waits 330 s for one reply, and calls that finish past 300 s are flagged. HumemDB can wait for its shared writer outside the SQLite busy handler. The deadline check records late completions and does not interrupt an in-flight call. A failed operation stops that stream. Failed, unfinished, busy, timeout, and late counts are visible together with errors and checkpoint failures. A failed check gives a nonzero exit status. `peak_in_flight` counts overlapping request intervals in the driver. It includes waiting and scheduling, so it cannot establish simultaneous execution inside the engine. A single client can finish before the next starts even after a barrier.

This pilot produces correctness and overlap records only. The driver uses threads even where the existing harness defaults to processes. The pilot does not measure saturation, resource pressure, throughput, or latency distributions. The full trial still needs the workload-specific oracles, fixed total resource limits, and registration above.

### Concurrent graph and vector reads

These untimed checks use one, two, and four independent connections to one store per trial. Each connection checks the complete fixture before and after the reads. Writes, HTTP, and full-size runs need separate verification.

```sh
uv run --no-project --with humemdb==0.13.0 python -I experiments/multi_client_graph.py
uv run --no-project --with ladybug==0.24.1 python -I experiments/multi_client_graph.py --backend ladybugdb
uv run --no-project --with humemdb==0.13.0 --with numpy==2.6.0 python -I experiments/multi_client_vector.py
uv run --no-project --with apsw==3.55.0.0 --with numpy==2.6.0 python -I experiments/multi_client_vector.py --backend sqlite_vec1
```

#### Neo4j and SurrealDB graph reads

`shared_pilot.py --graph` runs G01 through G09 on the same fixture with the driver and the database in [one container](#single-container-key-value-pilot). Each query count and client count gets a fresh store, loaded by the graph lane’s own loader and indexes. Neo4j opens one driver with a single pooled connection per client, with the lane’s 1 GiB heap and 512 MiB page cache for a 2 GiB budget. The served SurrealDB opens one WebSocket per client. Embedded SurrealDB shares one SDK handle, so calls can serialize.

Each query is sent in the first form that the lane declares for it, with no fallback to a later form, and the row records the form. Every client compares all nodes and edges before and after its reads. The pilot checks them again on a new connection and after a clean reopen or server restart. Neo4j and served SurrealDB need their lane images available locally.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with neo4j==6.4.1 python -I experiments/shared_pilot.py neo4j --graph
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'surrealdb[embedded]==3.0.0' python -I experiments/shared_pilot.py surrealdb_embedded --graph
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with surrealdb==3.0.0 python -I experiments/shared_pilot.py surrealdb_server --graph
```

The base graph check uses the graph lane’s micro dataset. For G01 through G05, each client issues one query with a distinct starting vertex. In a separate analytical trial, each client runs all four queries from G06 through G09. These queries take no parameters, so each client starts at a different query and wraps around. The report records each client’s planned order. The driver checks every answer against the graph reference implementation.

Add `--suite lsqb` to either graph command to run LSQB Q1 through Q9 in rotating order on the generated smoke graph. The driver checks every count against the fixture reference and compares sorted node and edge rows, including duplicate edges. LadybugDB uses the lane’s Cypher queries with a combined Message table. HumemDB uses `cypher_per_pair`, which translates the patterns to its separate relationship tables and sums the counts. The report names the form. This checks the translation on a fixture. It does not qualify the full LSQB dataset or SNB.

The vector check builds an L2 index over 128 synthetic vectors. Each client issues 16 distinct queries. The pilot checks IDs against exhaustive distances and rejects any result with more hits for another query than for the intended one. HumemDB, pgvector, and Qdrant use the static lane’s mean recall@10 target of 0.95. SQLite vec1 uses its flat index and must return every exact neighbor. The [streaming study](streaming-vector.md) has its own protocol.

#### ArcadeDB and ArangoDB graph reads

The four ArcadeDB deployments, each with and without its graph analytical view, and ArangoDB run the same G01 through G09 cells with the same client streams, in the [single-container setup](#single-container-key-value-pilot). The lane’s own loader and indexes build each store. As in the [LSQB and SNB checks](#lsqb-and-snb-reads-on-the-other-graph-databases), each query is first sent once by one client, and the records are read before the requests, after them, and after a reopen or restart.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with numpy==2.6.0 --with arcadedb-jvm==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded --graph
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with python-arango==8.4.0 python -I experiments/shared_pilot.py arangodb --graph
```

#### ArcadeDB, SurrealDB, and ArangoDB vector reads and writes

`shared_pilot.py --vector` runs the same reads and the add, replace, and delete trials on the four ArcadeDB deployments, both SurrealDB deployments, and ArangoDB, loaded and indexed by the vector lane’s adapters and written in the lane’s forms. The ArcadeDB index on `vid`, which the lane’s writes need, is made once with the store. Embedded clients share one handle, and each client of a server has its own connection. A write conflict is recorded and not retried. The search breadth is 128 (`efSearch` and `ef`) for ArcadeDB and SurrealDB. ArangoDB probes every list of its index, so its search is exact.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with numpy==2.6.0 --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server --vector
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with numpy==2.6.0 --with 'surrealdb[embedded]==3.0.0' python -I experiments/shared_pilot.py surrealdb_embedded --vector
```

#### pgvector and Qdrant

The server checks run in the [single-container setup](#single-container-key-value-pilot), with the pinned pgvector and Qdrant images present locally. Each client count runs the reads and then add, replace, and delete, each on a fresh server.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' --with pgvector==0.5.1 --with numpy==2.6.0 python -I experiments/shared_pilot.py pgvector
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with qdrant-client==1.21.0 --with numpy==2.6.0 python -I experiments/shared_pilot.py qdrant
```

pgvector uses the lane’s server settings, loader, and HNSW index with the default `ef_search`. The planner would scan a table of 128 rows, so each client turns `enable_seqscan` off and checks that the plan uses the index. Qdrant uses the lane’s collection with its default settings. A collection this small stays under the indexing threshold, so Qdrant searches it exactly (`indexed_vectors_count` is zero). This check does not exercise its HNSW graph. Each Qdrant client uses one gRPC channel over its own TCP connection.

After a trial whose requests all succeed, the server is stopped cleanly and started again on the same files. The pilot then compares every ID and vector and repeats the index probes. A read trial also repeats every planned query under the same rules. A failed trial does not stop the remaining ones, and the command exits nonzero.

### Vector visibility after writes

Append `--changes` to either embedded vector command above. The server commands already include the writes. Each operation starts with a fresh index. Each client adds, replaces, or deletes one distinct ID. Every connection searches all affected locations before writes and again after all clients finish. A fresh connection repeats the final check after the others close.

The check compares IDs and vector bytes with the planned snapshot and recomputes exact neighbors at each checkpoint. It rejects short, duplicate, or non-live results, missing first-place self matches, and a replaced ID ranked first at its old location when outside the exact top ten. Each connection uses the same recall targets on 16 probes per snapshot, filling the remaining slots with independent queries. An incomplete write plan skips the reopen check (`null`). These probes test visibility after acknowledgment. They do not measure visibility while writes are in flight.

The vec1 command downloads and verifies the pinned SQLite source and needs a C compiler. It opens connections one at a time to avoid competing WAL setup calls. Each thread then searches through its own connection after the shared start signal.

### SNB Interactive reads

Each client runs the complex reads `IC1` through `IC14` and the short reads `IS1` through `IS7` on a shared generated micro graph. The SQLite reference supplies answers for the loaded state. HumemDB uses the lane’s SQL traversal for `IC14`. LadybugDB uses a separate connection per thread to one read-only database.

```sh
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/multi_client_snb_reads.py --backend humemdb --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with ladybug==0.24.1 python -I experiments/multi_client_snb_reads.py --backend ladybugdb --clients 1 2 4
```

Both SNB pilots check node IDs and directed edge endpoints by type, including repeated edges, before and after the reads and after reopening. They do not check every property, run updates, or produce LDBC benchmark results.

The examples assume a separate two-CPU quota. `MMDB_CELL_CORES` sets LadybugDB’s worker pool size, recorded in `worker_pool_threads`. Without this hint, LadybugDB uses every CPU in the affinity mask to size its pool. The HumemDB adapter leaves thread management to the engine and records `null`.

### SNB BI reads

Each connection checks all three micro bindings per included query against SQLite. `BI15` is left out on both engines: HumemDB writes its weights before it searches, and the LadybugDB adapter cannot execute its graph procedure call. The pilot lists these requests in `excluded_queries` before counting attempts. A pass covers only the listed `forms`. Any failure within that set fails the check.

```sh
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/multi_client_snb_reads.py --suite bi --backend humemdb --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with ladybug==0.24.1 python -I experiments/multi_client_snb_reads.py --suite bi --backend ladybugdb --clients 1 2 4
```

HumemDB runs `BI1`, `BI4`, `BI13`, and `BI16` in SQL. Both prepare weight relationships for `BI19` and `BI20` during load. Those extra relationships are outside the source snapshot check.

The `reference_rows` field gives the expected row count for each binding. On this fixture all answers are empty for `BI16`, `BI17`, and `BI20`. Those checks can catch unexpected rows but cannot detect missing rows.

Run `--suite bi-positive` separately to check for missing rows. It reuses the graph fixture and picks a tag and day with matching messages for `BI16`, a tag with a match at zero delta for `BI17`, and a reachable employee for `BI20`. Setup fails if any selected reference answer is empty. These extra bindings stay outside the standard draw and its counts.

```sh
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/multi_client_snb_reads.py --suite bi-positive --backend humemdb --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --with sqlean.py==3.55.0 --with ladybug==0.24.1 python -I experiments/multi_client_snb_reads.py --suite bi-positive --backend ladybugdb --clients 1 2 4
```

### Lifecycle reads during writes

The [lifecycle pilot](../experiments/multi_client_lifecycle.py) runs the first two steps of the seeded smoke schedule on SQLite and HumemDB embedded. The first step populates a shared store. In the second, clients take turns applying one insert batch, update, or delete per round. Each other connection reads an affected ID and must see its value before or after that operation, including absence. Statements can serialize. The trace records request order and peak overlap.

After each round, every client checks all records and both ledger balances against the same committed prefix. A new connection checks the final state. This tests visibility under bounded durability (WAL with `synchronous=NORMAL`). Crash recovery needs a separate test.

Append `--writers` to either command to give every client one write in each round. The total write count stays fixed. The driver groups consecutive operations and rejects a round if two writes touch the same case ID. All transactions still update the same ledger. Any commit order must give the same records and balances at the barrier. A busy response fails the trial without a retry. Overlap includes time waiting for the single writer.

```sh
uv run --no-project --python 3.13 --with numpy==2.6.0 --with sqlean.py==3.55.0 python -I experiments/multi_client_lifecycle.py --backend sqlite --clients 1 2 4
uv run --no-project --python 3.13 --with numpy==2.6.0 --with humemdb==0.13.0 python -I experiments/multi_client_lifecycle.py --backend humemdb --clients 1 2 4
```

The PostgreSQL reference uses the same schedule with a private server and a separate connection per client. The host checks that the driver, server, and each connection process share the same CPU and memory limits before releasing the connection. Each trial has a fresh store. A final connection verifies the committed state on the same live server. This checks visibility across sessions without restarting PostgreSQL.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --lifecycle steady --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --lifecycle writers --clients 1 2 4
```

#### ArcadeDB, ArangoDB and SurrealDB

[The same two checks](../experiments/multi_client_lifecycle_deployments.py) run on ArcadeDB embedded and served (JVM and native), ArangoDB, and SurrealDB embedded and served, inside the shared container, with the plans and reference states of the pilot above and the lane's own schema, operations and reads. Embedded clients are threads on one handle. A server write is one request: an `sqlscript` for ArcadeDB, one AQL query for ArangoDB, one SurrealQL transaction for SurrealDB. A write conflict is recorded as `outcome: conflict` in the trace and never retried. The ledger moves of one round all change the same two records, so a database with optimistic concurrency can refuse all but one of them, and such a trial stops there with `ok: false`. A successful trial is read on a new connection and again after the database is reopened (`reopened_verified`, embedded) or the server restarted (`restart_verified`).

```bash
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with numpy==2.6.0 --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb --lifecycle steady --clients 1 2 4
```

The database keys and their extra packages are `arcadedb_embedded` (`arcadedb-jvm==26.12.1.post1`), `arcadedb_embedded_native` (`arcadedb==26.12.1.post1`), `arcadedb` and `arcadedb_server_native` (`requests==2.34.2`), `arangodb` (`python-arango==8.4.0`), `surrealdb_embedded` (`surrealdb[embedded]==3.0.0`) and `surrealdb_served` (`surrealdb==3.0.0`). `--lifecycle writers` runs the competing writers.

### Time-series queries and appends

SQLite and HumemDB use separate connections to the same store. DuckDB uses one cursor per thread in a single process, with a shared worker pool and the lane’s memory setting for a 2 GiB cell. The pilot closes the database before reopening the file to check the final state. For reads, clients start at different positions in the query list and check every answer against the generated reference. For writes, clients divide the append steps among themselves. Each step adds a disjoint batch. If every call succeeds, all connections check the final table digests and a fresh connection checks them again after reopening. The `reopened_verified` field is `null` if the trial stops short or the database fails to close. It is `false` if the reopen check runs and fails.

```sh
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client_ts.py --backend sqlite --clients 1 2 4
uv run --no-project --with humemdb==0.13.0 python -I experiments/multi_client_ts.py --backend humemdb --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with duckdb==2.0.1 python -I experiments/multi_client_ts.py --backend duckdb --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'surrealdb[embedded]==3.0.0' python -I experiments/multi_client_ts.py --backend surrealdb_embedded --clients 1 2 4
```

Embedded SurrealDB uses one SDK handle for all client threads. Calls can serialize. In both SurrealDB deployments, the pilot’s `lastpoint_correlated` query selects the latest reading for each host in one statement. The single-client lane’s separate requests per host can span an append. The state check scans every record because appended rows can have generated IDs outside the numeric range used during loading.

Embedded ArcadeDB runs each build in its own process. Client threads share one database handle. Both builds check the heap arguments and `txWalFlush` on creation and reopen. The native check reads the isolate arguments supplied by the harness. A disjoint append uses `append_samples` for each measurement and waits for completion. The engine can commit measurements separately, so the pilot rejects `--ordered` and `--windows`, which require an atomic step across tables.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb-jvm==26.12.1.post1 --with numpy==2.6.0 python -I experiments/multi_client_ts.py --backend arcadedb_embedded --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb==26.12.1.post1 --with numpy==2.6.0 python -I experiments/multi_client_ts.py --backend arcadedb_embedded_native --clients 1 2 4
```

Served ArcadeDB uses one persistent HTTP session per client without replaying requests on a dropped connection. Each client reads fixed windows or appends disjoint timestamps using the line protocol. The driver and server share one Docker budget. The pilot checks the heap arguments, `txWalFlush`, and the private database directory before and after restart. It also records the reported heap ceiling, which can be below `-Xmx` on a one-CPU JVM. As with the embedded builds, use `read` or `append` only.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server --time-series read --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server_native --time-series append --clients 1 2 4
```

The default append check allows out-of-order commits. For engines with atomic steps, add `--ordered` to run the ordered check alone. At each timestamp one client appends a batch and the writer rotates. The other clients each read all table counts in one statement. The counts must match either the previous or the new state (`before` or `after` in the trace). Once the requests finish, every client checks all table digests against the committed data up to that timestamp before the next batch can start. The trace marks each successful check with `checkpoint_verified`. If a table digest differs, `checkpoint_mismatch` records the expected and observed row count and hash for each affected table. The mismatch fails the trial even if a separate check after reopening succeeds.

Use `--windows` instead of `--ordered` to run the query suite as each batch arrives. The queries keep the seeded hosts and metrics and move each window to include the new timestamp. Each reader runs all query types in order. A statement may see the previous state or the new one. Once an answer uniquely identifies the new state, later statements must also match it. The trace labels an answer that matches both states as `same`.

After each commit, every connection checks the queries against the new state. A fresh connection repeats the final check. The trace counts one suite as one request and reports each query's result inside it. The clients start each round together. This does not guarantee overlap inside the engine. A single client checks its own writes. Neither check measures visibility delay under continuous ingestion.

For served SurrealDB, ArangoDB, and TimescaleDB, use the [single-container setup](#single-container-key-value-pilot) with the pinned images. Run each of `read`, `append`, `ordered`, and `windows` separately.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with surrealdb==3.0.0 python -I experiments/shared_pilot.py surrealdb_server --time-series windows --clients 1 2 4
```

Each SurrealDB client opens its own WebSocket to the same server. The pilot reports conflicts without retrying. It checks the shared budget and the one-second RocksDB sync interval on both starts, then verifies the final state after a clean restart.

ArangoDB and TimescaleDB also need the pinned Python image. Use the ArangoDB image only for evaluation under its licence.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with python-arango==8.4.0 python -I experiments/shared_pilot.py arangodb --time-series windows --clients 1 2 4
```

ArangoDB uses one HTTP client per thread. Each append step runs in one stream transaction across all affected collections. Each reader checks all collection counts in one AQL statement. The pilot checks the bounded sync settings and the shared CPU and memory limits before and after a clean restart.

For TimescaleDB, check the final state through a fresh connection to the running server.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py timescaledb --time-series windows --clients 1 2 4
```

Each client count starts a private server and loads the same generated input into hypertables. Each thread uses its own Unix socket connection. The host checks the shared budget for the driver, server, and each connection, including the loader and final verifier. Queries use the lane’s first form. Here `reopened_verified` checks a new connection to the same running server. It does not test recovery after a restart.

### Concurrent table analytics

#### All 22 templates

Use the DuckDB SF 0.01 stand-in or the [SF1 inputs below](#single-client-cold-query) for untimed correctness checks. Results are not comparable to TPC Benchmark Results. Use the [single-container setup](#single-container-key-value-pilot) and a local build of the [TPC-H 3.0.1 tools](reproduce-next.md). Set `KIT` to the directory containing the Oracle-output `qgen`, `dists.dss`, and `queries/`. Keep generated queries and answers local.

Use the existing stand-in’s eight `.tbl` files. To create them if absent, run `uv run --no-project --with duckdb==2.0.1 python experiments/table_lanes/table_cli.py standin-data --data-root "$HOME/datasets/tpch-standin-001"` in a new directory. The following commands take the table directory and create a fresh answer file. Point `tables` at the existing directory if it is elsewhere.

```sh
set -e
tables="$HOME/datasets/tpch-standin-001/data"
answers="$HOME/datasets/tpch-standin-001-streams.json"
MMDB_CELL_CORES=1 uv run --no-project --python 3.13 --managed-python --with duckdb==2.0.1 python -I experiments/tpch_streams.py "$KIT" "$tables" "$answers"
for engine in sqlite humemdb humemdb_http duckdb
do
    MMDB_CELL_CORES=1 uv run --no-project --python 3.13 --managed-python --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/shared_pilot.py "$engine" --tpch-streams "$tables" "$answers"
done
MMDB_CELL_CORES=1 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --tpch-streams "$tables" "$answers"
```

PostgreSQL uses the pinned server image and a private Unix socket inside the same container as the clients. The table adapter loads the read-only files from `/data`, builds the indexes, runs `VACUUM (ANALYZE)`, and checkpoints. Each client checks the bounded durability and memory settings on its own connection. This local socket check excludes TCP transport costs.

[Preparation](../experiments/tpch_streams.py) invokes `qgen -s 0.01` separately for each query and client so the Q11 fraction matches the fixture scale. Seeds 1 through 4 give distinct parameters except where the generator repeats a binding (Q6 and Q13) or the answer is null (Q17). For those queries use the first four distinct bindings that give non-null answers. For Q18 the first client uses the validation parameters because the generated thresholds exceed every order on the stand-in. That client should get rows and the others should get empty answers. DuckDB generates a reference per binding. The harness pins the hashes of the tables, parsed queries, and complete answer file. Use the checked inputs unchanged.

For either table pilot, pass `--store-parent "$HOME/build-scratch"` to put the stores on a local SSD. Use an existing directory on a filesystem that supports page-cache eviction. The launcher creates a fresh private directory per container and mounts it at `/store`. Each trial gets a separate subdirectory. The launcher removes its directory after container removal. This placement check alone does not establish a cold start.

Each trial builds a fresh store and indexes. For the full set of templates, the HumemDB HTTP driver creates tables over loopback, sends CSV batches through `import_file`, checks each batch count, builds the indexes, and runs `ANALYZE`. It uses the embedded loader’s batch size. The driver checks WAL and synchronous mode during load and on the query connections. It stops the loader server and starts a query server on the same store. The host verifies the shared budget for each server in order. The `budget_checks` array records both checks. The `shared_cpu` window excludes import and restart. Rows with `load_path` set to `http_import_file` distinguish this trial from the earlier embedded load.

The stand-in uses the default HTTP setup limits. At SF1 a separate process enforces one 3,600-second limit for the entire load, including index builds. The stream report records the limit as `load_cap_s`. The HTTP loader server and SDK also use this limit per request. A single index build can use the remaining load time. The separate query server and its clients keep the 300-second deadline. A load that exceeds its limit stops the pilot before any query runs.

The query phase uses the same client count rules for every deployment. One, two, or four threads start together. Each uses one connection or DuckDB cursor for Q1 through Q22 in order. A client starts its next request when the current one succeeds. Q15 uses a separate view name per client. The driver checks the table counts and looks for leaked views before and after the stream. The stand-in keeps the 300 s pilot deadline and the shared container limit at every count.

The `queries` list gives each template’s SQL form, reference row counts, outcomes in client order, and peak overlapping calls to that template. A failed client leaves its remaining requests unfinished. The overall peak across templates can be higher. These counts include waits and answer checking. DuckDB is a control for concurrency against its own serial answers. [Qualification on the benchmark data and remaining deployments](https://github.com/humemai/mmdbbench/issues/1138) is separate.

#### Native table requests

For ArangoDB and both SurrealDB deployments, add `--native-draws "$answers.draws"` to the `tpch_streams.py` preparation command. Use new output paths. The same `qgen` invocation produces the SQL and its parameters. The answer file stays unchanged. Keep both files local.

The [native adapters](../experiments/table_lanes/table_stream_queries.py) check the SQL, parameter sequence, and translated requests separately. On the stand-in, three clients return no rows for Q18. Comparing those answers alone would miss a request sent with another client’s threshold.

The [native pilot](../experiments/multi_client_tpch_native.py) runs the same 22 templates at one, two, and four clients on the stand-in, with the table lane’s loader and indexes. Each command runs in the [single-container setup](#single-container-key-value-pilot):

```sh
set -e
tables="$HOME/datasets/tpch-standin-001/data"
answers="$HOME/datasets/tpch-standin-001-streams.json"
run() {
    MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with "$1" python -I experiments/shared_pilot.py "$2" --tpch-streams "$tables" "$answers" --native-draws "$answers.draws" --store-parent "$HOME/build-scratch"
}
run 'surrealdb[embedded]==3.0.0' surrealdb_embedded
run surrealdb==3.0.0 surrealdb
run python-arango==8.4.0 arangodb
```

The server deployments use one connection per client. Embedded SurrealDB clients are threads that share one SDK handle. Each client count loads a fresh store. The pilot checks each table’s row count on every connection, and hashes every stored row, record keys included, before the streams, afterwards on a new connection, and again after a server restart or an embedded reopen. A request that passes the five-second deadline counts as failed, and that client sends nothing more, so its later templates are not checked in that trial. The pilot covers the stand-in only. These checks do not qualify a deployment for timing.

#### Single-client cold query

Use the checked stand-in tables and answers above or prepare the SF1 pair below. Both checks accept either scale. Mount the directory containing the actual table files. Absolute file links to paths outside the mount break inside Docker. For SF1, use the eight files from the TPC-H 3.0.1 generator and the same `KIT` as above. Choose a new output file. Preparation uses one DuckDB thread and a 3 GiB engine budget. The query check keeps the same 2 GiB container limit at both scales.

```sh
tables="$HOME/datasets/tpch-official-3.0.1/data"
answers="$HOME/build-scratch/tpch-sf1-streams.json"
TMPDIR="$HOME/build-scratch" MMDB_CELL_CORES=1 uv run --no-project --python 3.13 --managed-python --with duckdb==2.0.1 python -I experiments/tpch_streams.py "$KIT" "$tables" "$answers" --sf1
```

SF1 uses `qgen -s 1` with the same seed schedule. Preparation checks separate hashes for the data, SQL, and answer bundle at each scale. The cold check verifies the tables against the bundle before loading and records the bundle digest in its output. The queries use the first stream’s parameters and DuckDB references. These checks do not replace qualification on the validation queries or produce TPC Benchmark Results.

The first SF1 Q16 answer exceeds the HumemDB HTTP server’s default row limit. For every SF1 cold check, the query server uses one row more than the longest reference across the four streams. The report records this as `http_row_limit`. The client still checks the entire answer. The server’s byte limit and the stand-in settings stay unchanged.

Pick a template from 1 through 22. For example, this checks Q15.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/shared_pilot.py humemdb_http --tpch-streams "$tables" "$answers" --clients 1 --store-parent "$HOME/build-scratch" --cold-query 15
```

The check supports `sqlite`, `duckdb`, `humemdb`, `humemdb_http`, and `postgresql`. Each invocation loads a fresh store. The HTTP loader imports through the server and checkpoints the WAL before shutdown. The host checks both the loader and the replacement query server. The table executor copies the store, evicts the copy’s file pages, verifies zero resident pages before open, and checks cold and repeated answers against DuckDB. Opening the database can bring pages back into memory.

For PostgreSQL, use the same tables and answers with the pinned image already present.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --tpch-streams "$tables" "$answers" --clients 1 --store-parent "$HOME/build-scratch" --cold-query 15
```

For concurrent queries on any of these deployments, omit `--cold-query 15` and use `--clients 1 2 4`. Each count gets a fresh store. Each connection runs a distinct stream against that store. PostgreSQL uses a private Unix socket. The output identifies the verified answer bundle and the request limit in `deadline_s`.

The stream driver checks elapsed time through answer validation when the call returns. The threshold is 300 seconds at every client count. It does not interrupt an embedded call. PostgreSQL applies the limit per statement and HumemDB HTTP per request, so a multi-statement Q15 can finish late even if every statement succeeds. The SF1 HTTP query server uses the same row ceiling as the cold check. SQLite lock waits have the same 300 s limit. A failure stops that stream. These checks do not qualify a deployment for timing.

Both PostgreSQL table pilots verify the scheduled 1 GiB `/dev/shm` capacity and record it in `shm_bytes`. It counts against the same container limit when used. Each entry in `budget_checks` covers the driver, postmaster, and one connection process before use. For streams, expect a loader, one connection per client, and a final snapshot connection, all with the same postmaster. Only the host approval messages are serialized. The cold check uses loopback TCP inside the container and opens a private copy even for Q15, which creates and drops a view. The scheduled Docker deployment still gives the driver and server separate limits.

The table executor limits each cold or repeated query to 300 seconds, including all its statements. The HTTP query server and client use the same limit per request. Setup is separate. The executor checks every answer against the reference and accepts a different order within ties. The order-sensitive digest is diagnostic only. The `tpch_cold` row records the shared CPU and memory checks and allocated bytes of the query copy after close. This last number excludes the original store and does not measure peak disk use. The fixture checks correctness and accounting only. Keep it separate from scored runs.

#### Focused Q15 and Q17 checks

Use the [single-container setup](#single-container-key-value-pilot) with the original TPC-H 3.0.1 validation query directory. Only the queries are mounted, read-only. The pilot checks the parsed Q15 and Q17 statements against their digests before substituting the fixture parameters.

```sh
set -e
for engine in sqlite humemdb humemdb_http
do
    MMDB_CELL_CORES=1 uv run --no-project --python 3.13 --managed-python --with sqlean.py==3.55.0 --with humemdb==0.13.0 python -I experiments/shared_pilot.py "$engine" --tpch-dir "$HOME/datasets/tpch-official-3.0.1/queries-validation"
done
```

Each trial starts from the same small synthetic fixture in a fresh WAL database. Each client owns a connection and makes one logical request after a common barrier. The HTTP trial loads locally and sends queries over loopback. The host checks one combined budget before each trial. The example uses one CPU of time and 2 GiB for an untimed check. It uses the same 300 s pilot deadline and failure counters as the key-value pilot.

- Q15 varies the January quarter by client and uses the table lane’s date rewrite. Each client creates, queries, and drops its own named view in the shared catalog. This includes schema writes that can serialize. A final check looks for leaked views even after a failed request.
- Q17 varies the brand. Each part has two quantities, 1 and 19. Only the first qualifies, so each client must return a distinct non-null sum divided by seven.

The driver checks the answers derived from the fixture with the table lane’s comparator and verifies the underlying rows. Overlapping calls include lock waits.

### SQLite table OLTP

```sh
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client_sql.py
```

The table pilot uses the same driver and the table lane’s `point_read` and `read_modify_write` statements. Each workload starts with a fresh WAL file containing 100 orders and 50 customers. One, two, or four threads each open their own connection with `synchronous=NORMAL` and a 300 s busy timeout. Each client makes 16 requests. Reads use a seeded sample of order keys and check every returned row. Writers either use separate sets of 16 orders per client or all update order zero.

Each transaction takes the writer lock with `BEGIN IMMEDIATE`, looks up the customer by order key, adds one to the order price, and subtracts one from the customer balance. The driver compares every order and customer against the expected state after all requests succeed. Separate tests hold the writer lock to check that each blocked client stops at its first busy response and reject the second update to check rollback of the first. The small fixture covers these two table operations.

### Transaction mix

The [transaction pilot](../experiments/multi_client_tpcc.py) runs the table lane’s five TPC-C-derived transactions at one, two, and four clients. SQLite and HumemDB use separate processes. DuckDB threads use separate cursors. SurrealDB threads share an embedded handle.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --with sqlean.py==3.55.0 --with numpy==2.6.0 python -I experiments/multi_client_tpcc.py --backend sqlite
```

Replace `sqlean.py==3.55.0` and `sqlite` with `humemdb==0.13.0` and `humemdb`, `duckdb==2.0.1` and `duckdb`, or `'surrealdb[embedded]==3.0.0'` and `surrealdb_embedded`. Each count gets a fresh copy of the same load. The [smoke test](../experiments/test_table_tpcc.py) uses one warehouse, 20 warm-up transactions, and 200 more. Add `--warehouses 2 --full` for cross-warehouse requests and the [lane’s full stream](../experiments/table_lanes/table_tpcc.py) of 500 warm-up and 10,000 main transactions. Both fixtures are untimed and smaller than the study sizes.

The driver checks every position and expected rollback, then reopens the store to check consistency. Overlap describes client intervals including waits. It does not establish parallel execution inside the engine.

For both embedded and served transaction pilots, each transaction gets **one attempt** by default. A recognized conflict counts as a failed transaction. The client continues with the next transaction, and any failure fails the trial even if the final state is consistent. `conflicts` counts driver-visible refusals, including the last refusal when the driver gives up. It excludes waiting or retries internal to the engine. Totals include warm-up, and per-type counts cover the main stream. `failed_before_rollback` counts planned rollbacks that failed on a conflict.

For a separate diagnostic, add `--lane-retries` to use the table lane’s limit of 200 retries (201 attempts). Keep these results separate from the default, including earlier pilots that reported `max_tries=50`. The table lane uses the same limit (changed 2027-01-01 from 50 attempts).

For PostgreSQL, the [shared pilot](../experiments/shared_pilot.py) loads the same generated tables into a fresh private server for each client count. Each client thread has its own Unix socket connection and runs serializable transactions. The host checks the driver, server, loader connection, every client backend, and the final verification connection against one CPU and memory limit. A new connection checks committed state on the same server. This does not test recovery after a restart.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --tpcc-warehouses 1 --store-parent "$HOME/build-scratch"
```

Use the [single-container setup](#single-container-key-value-pilot) and follow the [non-root and libpq requirements](#untimed-correctness-pilot). The default transaction count matches the embedded smoke test. Use `--tpcc-warehouses 2 --tpcc-full` for the longer check. The private server pilot’s 300 s statement timeout applies to clients and verification. The bulk loader disables it for setup.

ArangoDB and served SurrealDB run the same transaction mix in the [shared pilot](../experiments/shared_pilot.py), with [one private server per client count](../experiments/multi_client_tpcc_documents.py), the lane's loader and indexes, and one connection per client. Each client holds its transaction open across requests, as the lane does: a stream transaction in ArangoDB and a client-side transaction in SurrealDB. Embedded SurrealDB sends each transaction as one query instead. The consistency conditions are checked on a new connection and again after a server restart.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with python-arango==8.4.0 --with numpy==2.6.0 python -I experiments/shared_pilot.py arangodb --tpcc-warehouses 1 --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with surrealdb==3.0.0 --with numpy==2.6.0 python -I experiments/shared_pilot.py surrealdb --tpcc-warehouses 1 --store-parent "$HOME/build-scratch" --clients 1 2 4
```

### Text search

The existing `T02` adapter uses separate processes. This pilot gives each thread its own connection to the same store. Each client runs the aligned queries `T01` through `T07` on a shared synthetic corpus. The pilot checks the returned IDs and counts against the reference and compares the full set of matches for each query. It checks the stored documents again after reopening. The SQLite and HumemDB adapters use SQLite FTS5 in this configuration. The pilot does not score ranking quality or cover vendor analyzers or hybrid retrieval.

Add `--changes` to either command for separate insert, update, and delete trials (`T09` through `T11`). Each client writes one distinct document on a fresh shared store. Before the writes and after all acknowledgments, every connection checks the full match sets for the affected old terms and new markers against the stored text. The pilot also checks every document and its ID mapping, then repeats the final checks after reopening. An incomplete write plan skips the reopen check. This tests committed snapshots and does not measure indexing delay.

```sh
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client_text_reads.py --backend sqlite --clients 1 2 4
uv run --no-project --with humemdb==0.13.0 python -I experiments/multi_client_text_reads.py --backend humemdb --clients 1 2 4
```

Both SurrealDB deployments and ArangoDB run the same reads and writes through the [shared pilot](../experiments/shared_pilot.py), with the text lane's aligned analyzer, indexes, and statements. SurrealDB has no phrase or prefix operator, so `T04` and `T07` use the lane's labelled rewrites. Its embedded clients share one SDK handle. Served clients have their own connections. SurrealDB writes are searchable at commit. An ArangoDB view applies writes at its next commit, so each match-set check first runs the lane's `OPTIONS {waitForSync: true}` query and does not measure that delay. A failed write stays failed, and the live and reopened stores must still hold exactly the acknowledged writes. Served engines restart before the last check.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'surrealdb[embedded]==3.0.0' python -I experiments/shared_pilot.py surrealdb_embedded --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with surrealdb==3.0.0 python -I experiments/shared_pilot.py surrealdb --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with python-arango==8.4.0 python -I experiments/shared_pilot.py arangodb --text --store-parent "$HOME/build-scratch" --clients 1 2 4
```

The four ArcadeDB deployments and Elasticsearch run the same checks in the [shared pilot](../experiments/shared_pilot.py), through [these stores](../experiments/multi_client_text_engines.py). Embedded clients are threads on one database handle. Server clients have their own connections, and each server restarts before the last check. ArcadeDB writes are searchable at commit. Elasticsearch writes are searchable after a refresh, so each state check refreshes the index first and does not measure that delay.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb-jvm==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded_native --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server_native --text --store-parent "$HOME/build-scratch" --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with elasticsearch==9.6.2 python -I experiments/shared_pilot.py elasticsearch --text --store-parent "$HOME/build-scratch" --clients 1 2 4
```

### Cross-model reads

The [HumemDB pilot](../experiments/multi_client_cross_model.py) gives each client a separate connection to the same 240 synthetic records, vectors, and citation graph. Each client runs all three bindings of CM01 to CM04, CM11, and CM12 in a rotated order. The driver checks every table against the generated input before and after the reads, then verifies it again on a new connection.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --with humemdb==0.13.0 --with numpy==2.6.0 python -I experiments/multi_client_cross_model.py --clients 1 2 4
```

The [lane grader](../experiments/cross_model_lane/cross_model_cells.py) checks the returned IDs and the rows linked to them. CM11 ranks the reachable set exactly. Each client must meet the lane’s mean recall floor of 0.95 for each operation separately, at 100 neighbors for CM12 and 10 otherwise. This checks only the first query form on a fixed snapshot. It does not tune the index, try the CM02 fallback, or exercise concurrent writes.

### Linked inserts, updates, and deletes

Add `--changes` to the cross-model command to check the write path separately. Each client inserts two papers with vectors and citations (CM08). The second cites the first. The client reads the first paper and its references, increments its view count, and changes its validity flag from zero to one (CM06). It then deletes the first paper before the second to expose dangling incoming citations (CM09). The pilot draws from successive generator seeds when it needs more than the three inserts in the smoke fixture.

In the first trial all clients write to their own IDs. With two or four clients, another trial rotates the writer while the other connections check their own unchanged IDs. After each round every connection compares all three tables with the expected state before anyone continues. After reopening, CM01 and CM03 look for stale IDs using the deleted vectors as queries. These checks cover committed states and reads of other IDs during writes.

### Overlapping updates and rollbacks

Run the [cross-model command](#cross-model-reads) with either flag on a fresh fixture.

- `--operation CM07` runs each binding on every connection. Each transaction increments the view counts of the hits and their cited papers. The driver checks recall per client and uses the returned IDs and the fixture’s edges to compute the expected increments, including overlaps.
- `--operation CM10` runs the lane’s rollback test once per client on disjoint IDs. Each call injects 40 failures between the record and vector writes, then commits one complete pair as a control. The request deadline covers the entire call. This checks transaction rollback, not recovery after a crash.

After the calls finish, every connection checks all three tables. A fresh connection repeats the check on reopen.

### Linked operations on the other deployments

[The other nine deployments](../experiments/multi_client_cross_model_native.py) of the lane run the same reads, linked changes, CM07, and CM10 inside [the shared container](#one-budget-for-the-whole-test): ArcadeDB embedded and served (JVM and native), ArangoDB, SurrealDB embedded and served, PostgreSQL with pgvector, and the Qdrant, Neo4j, and SQLite stack. Fixture, streams, and expected states are the HumemDB pilot’s. Loaders, statements, and the choice of search effort are the lane’s. Each client has its own connection, except that embedded databases share one handle. Served databases are restarted before the last check, embedded ones reopened. In the stack, Qdrant and Neo4j are two server processes of one container, built from [pinned images](../experiments/Dockerfile.composed), and SQLite runs in the driver.

Run one mode at a time, with `--cross-model read`, `changes`, `CM07`, or `CM10` and the packages of that database:

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with numpy==2.6.0 --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --cross-model read
```

The packages are `arcadedb-jvm==26.12.1.post1` or `arcadedb==26.12.1.post1` (embedded JVM or native), `requests==2.34.2` (ArcadeDB served), `python-arango==8.4.0`, `surrealdb[embedded]==3.0.0` (both SurrealDB deployments), and, for the stack, `qdrant-client==1.21.0`, `neo4j==6.4.1`, and `sqlean.py==3.55.0`. The stack needs its image first: `uv run --no-project python -I experiments/composed_image.py build`.

Three things differ from the lane’s single-client forms. ArangoDB sends CM07 as one AQL query, since the lane’s stream transaction holds its keys across several requests. One CM07 call before the clients start runs the form, and its increments are part of the initial state. There is no fallback to the update alone. The stack starts CM06 with `BEGIN IMMEDIATE`, because a deferred SQLite transaction that reads and then writes fails when another client commits in between.

Conflicts are recorded and never retried. The stack’s CM10 fails by design of the stack: the three stores share no transaction, so the injected failure leaves a record without its vector. This fails the trial, as does a CM07 or CM09 conflict.

### Document analytics

The SQLite and HumemDB pilots run `D08` through `D19` on a shared store of synthetic works. Each client uses an independent connection, starts at a different point in the query list, and checks every result against the Python reference. The driver also checks the documents on every connection and after reopening. These trials cover reads on a fixed snapshot.

```sh
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client_document_reads.py --backend sqlite --clients 1 2 4
uv run --no-project --with humemdb==0.13.0 python -I experiments/multi_client_document_reads.py --backend humemdb --clients 1 2 4
```

The other nine deployments run the same reads in the shared pilot's container, with `--analytics` added to the [document commands](#document-oltp) below. Each trial loads a fresh store with the lane's loader and indexes, computes the reference answers from the input files, and compares every stored document before and after the reads and again after a restart or reopen. These databases do not return the input text, so documents are compared by the lane's rule: an absent field equals a null one, and an integer equals a float of the same value.

### Document OLTP

```sh
uv run --no-project --with sqlean.py==3.55.0 python -I experiments/multi_client_document.py --backend sqlite
uv run --no-project --with humemdb==0.13.0 python -I experiments/multi_client_document.py --backend humemdb
```

The pilot uses each engine’s document loader, indexes, and operations. Both store the JSON in SQLite. The driver checks the bundled SQLite version before each load and the engine version on each connection. Each case starts with a fresh WAL store of 256 synthetic works and 32 additional keys reserved for inserts. The first work has four authors so each writer can modify a separate array position. One, two, or four threads each open an independent connection with `synchronous=NORMAL` and a 300 s busy timeout. Each client issues 16 requests without retries.

- `D01` reads a seeded sample of keys and checks each returned document.
- `D04a` updates access status and citation count on disjoint works. `D04b` changes the corresponding-author flag on disjoint works or on one shared work, with one author per client.
- `D05` appends a unique keyword and increments the citation count in one statement, on disjoint works or one shared work. The check preserves the original keyword order and each client’s append order while allowing interleaving across clients.
- `D06` upserts disjoint keys. Each client updates eight existing works and inserts eight new ones.

Each client compares every key and full JSON document with the expected state before and after the requests. Both engines have a test for unintended field deletion. A separate SQLite test checks that each blocked writer stops on its first busy response. Same-field write races and the other document writes require separate checks.

PostgreSQL and MongoDB run the same cases inside the shared pilot's container, so the driver and the server share two CPUs and 2 GiB. PostgreSQL uses the lane's table, `COPY` load, indexes, and statements on a private Unix socket, with the lane's memory flags and `synchronous_commit=off`. MongoDB uses the lane's `mongoimport` load, indexes, and operations on a single-node replica set with `w=1`, `j=false`, and a 100 ms journal commit interval. Each client has one connection and reads these settings back. The MongoDB client has `retryWrites`, `retryReads`, and overload retries off.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'psycopg[binary]==3.3.11' python -I experiments/shared_pilot.py postgresql --document --clients 1 2 4
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with pymongo==4.20.3 python -I experiments/shared_pilot.py mongodb --document --clients 1 2 4
```

The pilot checks the server and client versions, keeps a failed case, and exits nonzero after the others. A new connection compares every document with the state implied by the acknowledged writes, then again after a clean server restart. `MMDB_TEST_DOCUMENT_SERVERS=1` adds these runs to `experiments/test_multi_client_server_document.py`, which needs Docker and the pinned images.

#### ArcadeDB and ArangoDB

ArangoDB and both ArcadeDB builds, embedded and served, run the same cases in the shared pilot's container. ArangoDB uses the lane's import, indexes, and operations with `waitForSync=false`. ArcadeDB uses the lane's loader and operations with `txWalFlush=0`. Embedded client threads share one open database, because one process may open it. Documents are compared by the rule above.

ArcadeDB 26.12.1 does not parse the lane's first `D04b` statement, so the pilot uses the lane's second form, as the single-client lane would: the client reads the work and writes the whole `authorships` array back. The read and the write are one transaction at [`REPEATABLE_READ`](https://github.com/ArcadeData/arcadedb/blob/26.12.1/engine/src/main/java/com/arcadedb/database/Database.java#L45-L68), since at the default `READ_COMMITTED` the write can overwrite a change committed after the read; a write conflict is recorded and not retried. In 26.12.1 this does not stop every lost update: when an index lookup overlaps another commit, a later write can still overwrite an acknowledged one. This is a known bug, [ArcadeData/arcadedb#14558](https://github.com/ArcadeData/arcadedb/issues/14558), fixed for 27.1.1. The harness does not work around it, so on 26.12.1 it counts as ArcadeDB's behavior. The row records the form in `settings.write_forms`.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with python-arango==8.4.0 python -I experiments/shared_pilot.py arangodb --document
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb-jvm==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded --document
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with arcadedb==26.12.1.post1 python -I experiments/shared_pilot.py arcadedb_embedded_native --document
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server --document
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with requests==2.34.2 python -I experiments/shared_pilot.py arcadedb_server_native --document
```

#### SurrealDB

Both SurrealDB deployments run the same cases in the [single-container setup](#single-container-key-value-pilot). Embedded client threads share one SDK handle, so calls can serialize. Each client of the server opens its own WebSocket.

```sh
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with 'surrealdb[embedded]==3.0.0' python -I experiments/shared_pilot.py surrealdb_embedded --document
MMDB_CELL_CORES=2 uv run --no-project --python 3.13 --managed-python --with surrealdb==3.0.0 python -I experiments/shared_pilot.py surrealdb --document
```

The pilot loads a fresh store for each case with the lane’s insert statement and indexes. It checks the SDK and engine versions and the one-second sync setting on every open. Each write is sent once. A client stops at its first error, and a conflict fails that trial without ending the run. The command exits nonzero after the remaining cases. A new observer then compares every document with the state implied by the acknowledged writes, both before and after reopening the store or restarting the server. For a write with an unknown outcome, both comparisons are `null`. `scanned_rows` records the number of documents each full scan returned, in completion order, so a short reply can be told apart from a wrong document.
