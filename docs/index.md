# MMDBBench

MMDBBench is an open benchmark of multi-model databases: databases that serve tables, time series, documents, graphs, key-values, and vectors from one storage engine. Specialist databases built for a single model run the same tasks as per-model baselines, so a reader can see what one engine gives up or gains against the engine built for that job. Tasks are written in SQL, Cypher, and each engine's native language, and run on x86 Linux. MMDBBench runs the same tasks on the same machine with published settings, records every result with the exact engine version
that produced it, and keeps the history, so a number can always be traced and a change can always be seen.

!!! note "Status"
    The project page shows the 26.12 run as measured, with the protocol version `2026-11`; runs are named `YY.MM`. The next run is a redesign, described in [The next design](next-design.md). The benchmark code is in [`experiments/`](https://github.com/humemai/mmdbbench/tree/main/experiments) of this repository, copied in steps from
    [humemai/arcadedb-embedded-python](https://github.com/humemai/arcadedb-embedded-python), which is archived; the benchmark lives here, and new work goes here. The Python bindings of ArcadeDB are developed in [ArcadeData/arcadedb-python](https://github.com/ArcadeData/arcadedb-python) (`uv add arcadedb`). The live results are on
    the [project page](https://humem.ai/research/mmdbbench); these documents describe how they are produced.

## Lanes

The lanes of the 26.12 run. The next run groups its lanes by the shape of the data and the workload (table OLTP, table OLAP, document OLTP, document OLAP, graph, vector, agent memory, text search, time series, key-value, cross-model, lifecycle); see [The next design](next-design.md).

| lane | what it measures |
|---|---|
| Tables | documents and SQL analytics |
| Graphs | interactive queries and analytical queries over a social graph |
| Vectors | dense and sparse similarity search |
| Time series | ingestion and the usual monitoring queries |
| Cross-model | queries that combine more than one data model in one transaction |
| Lifecycle | durability, restarts and the cost of staying consistent |

Every engine is compared only in the lanes it is built for. An in-process engine and a server engine are different categories and are labelled as such.

## Where to go next

- [Methodology](methodology.md): the rules every run follows.
- [Engines](engines.md): what we run for each engine, and how to tell us it is wrong (generated from the 2026-11 rows; not generated yet).
- [Reproduce](reproduce.md): how to repeat a result on your own hardware.
- [Result rows](results-schema.md): what one published measurement contains.
- [SQL for relational users](sql-for-relational-users.md): the PostgreSQL-style SQL acceptance corpus and what it checks.
- [Related work](related-work.md): the academic multi-model benchmarks and how MMDBBench differs.
- [Reproduce the next run's data](reproduce-next.md): the URL, size, SHA-256 and licence of every dataset file of the next run's small size, and how to check your copy.
- [The next design](next-design.md): what the next run measures and why: lanes by data shape and workload, datasets, queries with their evidence tier, runs, and what waits for the new host.
- [Choosing representative queries](query-selection.md): research for the next version on what real workloads look like, how to choose queries without favouring any engine, and where each current query comes from.
- [Pre-registration (draft)](preregistration-draft.md): the exact query list, answer sets, thresholds, and rewrite rules proposed for the next version, for review before any engine runs.
- [Contribute](contribute.md): corrections, new engines, new queries.
- [Changelog](changelog.md): changes to the protocol.
