# How databases handle concurrent clients

Design proposal for [#1065](https://github.com/humemai/mmdbbench/issues/1065). The question is how throughput, response times, and failures change as more clients use the same database with the same CPU and memory. Run 26.12.1 has one client per test. Its independent tests can overlap, but they use separate stores. This study needs its own baseline and registration.

## Which databases to test

Start with every deployment in the [small study configuration](../research/studies/small-pass-20261227/config.env). Run each workload below on each listed deployment for its model. Keep the four ArcadeDB builds separate (embedded JVM, embedded native, server JVM, and server native), and both SurrealDB deployments separate. The common group includes these six deployments, ArangoDB, and HumemDB. A listed deployment is a candidate, not a claim that every operation works.

| Model | Candidates | Workloads |
| --- | --- | --- |
| Tables | ArangoDB, both SurrealDB deployments, HumemDB, SQLite, PostgreSQL, DuckDB | Separate transactional and analytical tests |
| Documents | Common group, SQLite, MongoDB, PostgreSQL | Separate transactional and analytical tests |
| Graphs | Common group, Neo4j, LadybugDB | Separate interactive and analytical tests. Include embedded JVM ArcadeDB without its graph analytical view where the graph and LSQB schedules include that variant. |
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

## What counts as one client

A client issues one logical request, waits for its outcome, and then sends the next. Use a start barrier and independent connections to **one shared store**. Prepare the connections before the measurement window. Instrument the driver to confirm overlapping requests and flag a saturated driver.

- **Server.** Each client owns a session with the same server instance. Keep the connection open. Record connection pool limits.
- **Embedded.** Use a thread with its own supported connection or session. If the engine requires a shared database handle, share that handle and keep transaction state private. Use separate processes only where the engine supports that access to the same store. Record the execution model and check whether the language runtime serializes calls.
- **Single writer.** For example, two SQLite writers open independent connections to the same file. Include waiting for the writer lock in latency. Do not put an extra lock in the harness to hide contention. Record busy responses and failed commits. Where the engine cannot accept the requested clients, report the limitation.

## Trial and reporting

1. Re-run the one-client baseline with the same driver, data snapshot, durability settings, cache procedure, CPU quota, and memory cap as each concurrent test. Keep the total resources of the test fixed as clients increase. Restore a fresh copy of the starting store before each repetition.
2. Start the pilot at one, two, and four clients. Check for driver bottlenecks, observed overlap, and memory pressure across all deployment classes. Register the final common client counts, workload mixes, hot-set size, warm-up, measured duration, and sample requirements before timing. A count that only one engine can sustain still needs an outcome for the others.
3. For the pilot, apply the same deadline to each logical operation as at one client. Use no harness retries. Count engine retries where observable. Record time spent waiting, conflicts, busy responses, timeouts, and unknown commit outcomes. Reconcile uncertain commits against the log before scoring. Validate snapshot answers against the reference and concurrent writes against the engine's declared isolation and durability guarantees. Use synchronized checkpoints for final-state comparisons. Report visibility lag separately from incorrect answers.
4. Count successful operations completed per second and report p50, p95, and p99 end-to-end latency by operation, with sample counts. Include wait time. Report attempted, successful, failed, and unfinished requests separately, including requests still outstanding at the window boundary. Drain them for the correctness check. Suppress performance figures for incorrect results.
5. Use the same seeded order and repetition rule as the single-client study. Compare each count with its own one-client baseline. Report memory, CPU time, and quota throttling alongside throughput. Publish the exact client model, limits, and coverage exceptions with the results.
