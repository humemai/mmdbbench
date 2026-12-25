# MMDBBench

MMDBBench is an open, independent benchmark of databases that serve several data models: tables, documents, graphs, vectors, text search, time series, and key-values. Multi-model databases and the single-model databases built for each model run the same tasks as peers, so a reader can see how each engine does on each task, however it is built. Tasks are written in SQL, Cypher, and each engine's native language, and run on x86 Linux. MMDBBench runs the same tasks on the same machine with published settings, records every result with the exact engine version
that produced it, and keeps the history, so a number can always be traced and a change can always be seen.

!!! note "Status"
    All databases are being measured again, as described in [The next design](next-design.md). Results of earlier runs are archived in the [releases](https://github.com/humemai/mmdbbench/releases) and under the DOI [10.5281/zenodo.23481288](https://doi.org/10.5281/zenodo.23481288). The code of run 26.12 and its table of rows are at the tag [`freeze-2026-12-07`](https://github.com/humemai/mmdbbench/tree/freeze-2026-12-07). The benchmark code is in [`experiments/`](https://github.com/humemai/mmdbbench/tree/main/experiments) of this repository, copied in steps from
    [humemai/arcadedb-embedded-python](https://github.com/humemai/arcadedb-embedded-python), which is archived; the benchmark lives here, and new work goes here. The Python bindings of ArcadeDB are developed in [ArcadeData/arcadedb-python](https://github.com/ArcadeData/arcadedb-python) (`uv add arcadedb`). The results are published on
    the [project page](https://humem.ai/research/mmdbbench); these documents describe how they are produced.

## Lanes

MMDBBench has twelve lanes: table OLTP, table OLAP, document OLTP, document OLAP, graph OLTP, graph OLAP, vector, text search, time series, key-value, cross-model and lifecycle. Each lane is one shape of data and one kind of workload, and the names of lanes, queries, sizes and directories are defined on [Names](naming.md). The design of each lane is in [The next design](next-design.md). The project page shows the 26.12 run under the lane names it was measured with.

Every engine is compared only in the lanes it is built for. An in-process engine and a server engine are different categories and are labelled as such.

## Which databases

The next timed pass runs 4 multi-model databases on all seven models (ArcadeDB, ArangoDB, SurrealDB, and HumemDB) and, for each model, the reference databases that are most popular for it. The list per model, the reasons, and the databases that are no longer run are in [The next design](next-design.md#61-roster-per-lane) and [Decisions](decisions.md#the-database-list-of-the-next-timed-pass-2026-12-18). The maintainer of this benchmark works on ArcadeDB and maintains HumemDB, and both are on the list for that reason. The project page keeps the 26.12 run with the engines it was measured with.

## What to keep in mind when reading the results

- **Who makes this.** The maintainer works on ArcadeDB and maintains HumemDB, two of the four multi-model databases. HumemDB was developed with the queries of this benchmark in view, so its speed on them says less about other queries than the speed of the others does.
- **Why these four.** Each of them handles all seven models in one database, in its default package, without extensions. PostgreSQL covers most models too, with extensions (pgvector, TimescaleDB), so it is a reference on the models where it is widely used, and the results show it beside the four.
- **The small size fits in memory.** Its results say how fast a database works on data it can hold, not how it behaves when the disk is the limit.
- **What is missing.** [What is tested, and what is not](coverage.md) lists every kind of work, with the open issue for each gap.

## Where to go next

- [Names](naming.md): the one scheme for lanes, sizes, queries and directories.
- [Methodology](methodology.md): the rules of the next run, with links to each lane's rule file, and the rules of the published run.
- [Licenses](licenses.md): the license of each database on the list, read at the pinned version, and whether it is permissive, copyleft or source-available.
- [Reproduce](reproduce-next.md): the data of every lane and the commands to run it.
- [Result rows](results-schema.md): what one published measurement contains.
- [SQL for relational users](sql-for-relational-users.md): the PostgreSQL-style SQL acceptance corpus and what it checks.
- [Reproduce the next run's data](reproduce-next.md): the URL, size, SHA-256 and licence of every dataset file of the next run's small size, and how to check your copy.
- [The next design](next-design.md): what the next run measures and why: lanes by data shape and workload, datasets, queries with their evidence, runs, and what waits for the new host.
- [Choosing representative queries](query-selection.md): research for the next version on what real workloads look like, how to choose queries without favouring any engine, and where each current query comes from.
- [Pre-registration (draft)](preregistration-draft.md): an older, larger plan with query lists, answer sets, thresholds, and rewrite rules; the next small pass runs only part of it.
- [What is tested, and what is not](coverage.md): every kind of work people expect of a database, for each part of the benchmark, with the open issue for what is missing.
- [Durability audit](durability-audit.md): for each engine, the strict and `bounded` settings and the durability system calls per commit, counted at its pinned version.
- [Decisions](decisions.md): why the method is what it is, with the date of each decision.
- [Contribute](contribute.md): corrections, new engines, new queries.
- [Changelog](changelog.md): changes to the protocol and corrected results.
