# MMDBBench

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23481288.svg)](https://doi.org/10.5281/zenodo.23481288)

An open, independent benchmark of databases that serve several data models: tables, documents, graphs, vectors, text search, time series, and key-values. Multi-model databases and the single-model databases built for each model run the same tasks as peers. The tasks run on the same x86 Linux machine with published settings and pinned versions, in SQL, Cypher, and native query languages, and the raw result rows are open, so anyone can check a result.

## Why

Agent memory is becoming an important workload. An agent keeps what it learns as facts and events (documents and tables), the relations between them (a graph), their meaning (vectors), their words (text), and their time. It asks one database to serve all of these at once, usually in many small collections that change on every turn: a few inserts, then a query right away, with other agents writing next to it. Most benchmarks measure one data model at a time, so the cost of putting them in one engine is not visible. MMDBBench measures multi-model and single-model databases on the same tasks across these models, and it states the settings, versions and hardware of every result.

- **Results:** <https://humem.ai/research/mmdbbench>
- **Documentation:** in this repository: [methodology and engine settings](docs/methodology.md), [resource figures and results schema](docs/results-schema.md), [how to reproduce](docs/reproduce-next.md), [how to contribute a correction](docs/contribute.md)

## Run it yourself

In the [dataset checks](experiments/tools/CHECKS.md), a CI hash warning means a file went unchecked. The local verifier requires every requested file by default. The SNB row counts always require every archive.

[docs/reproduce-next.md](docs/reproduce-next.md) has the datasets with their checksums and the commands of every lane. The [active harness](experiments/humemdb.env) uses HumemDB 0.10.0. If a watched query lacks an engine name, `read_engines` is null. The HTTP client can return a correct answer without that metadata. The earlier [small study](research/studies/small-pass-20261227/README.txt) specifies 0.8.1. Keep their results separate.

The [next vector study](docs/reproduce-vector.md) uses Cohere Wikipedia (768 dimensions, cosine) and SIFT (128 dimensions, L2) at 1 million and 10 million rows each. The [registered 26.12.1 study](research/studies/small-pass-20261227/README.txt) uses Caselaw and SIFT1M. The [10M streaming extension](docs/streaming-vector.md#preparing-the-10m-extension) starts with 10M live IDs and draws additions and edits from the first 30M source rows of each dataset.

The [sustained vector study](docs/streaming-vector.md) will run Streaming Vector Bench’s 1M growth and sliding-window tests at 500 mixed operations per second through database APIs on a shared pool of performance cores. The [SQLite reference](experiments/streaming_vector/README.md) checks the driver interface and which IDs a search returns after writes. It uses an exact scan and runs outside the timing study. The [1M protocol check](docs/streaming-vector.md#check-a-matched-1m-run) checks pacing and initial query timings. With a driver record and the replay helper, it also verifies completed operations, checkpoints, and early stops.

Use a [fresh vector store directory](docs/reproduce-vector.md) when changing HumemDB versions. The harness checks the recorded engine version before reusing a build.

The [26.12.1 checksum list](research/studies/small-pass-20261227/ANSWERS.sha256) records the expected answers, parameters, and workset used for the small run. For `golden.json.gz`, hash the uncompressed contents. A `params.json` checksum can differ even when the answers match. For example, the time series parameters include a hash of the input manifest, which records a local path.

During a mixed pass the driver checks running containers and their labels in one Docker snapshot. The cache and disk measurement helpers carry the same study label as the servers. Under Humem Ops the driver checks the exact job label instead, which also covers short-lived volume copies. A foreign container invalidates the attempt.

The [memory figures](docs/results-schema.md) add the client and server readings at each sample before taking the peak. Readings that start during setup are excluded even if they finish during the test. The scheduler uses a separate, conservative estimate for admission.

For equal-budget comparisons, the driver, all clients, and every service must share one CPU quota and one memory ceiling. The [live budget check](docs/multi-client.md#one-budget-for-the-whole-test) accepts a single container for the whole test and detects separate Docker allowances. Existing runs retain their original limits. The [table cell meter](docs/results-schema.md#shared-cgroup-accounting) can report one CPU total for a verified shared group. This option requires a launcher that verifies placement. The existing queue still uses separate limits. Each limit stops at the cell cap even when the queue reserves an additional memory margin.

Before opening the database, scoped cells in the table and vector queues [verify the driver's live limits](docs/results-schema.md#shared-cgroup-accounting). This check covers the driver only. Separate database containers still need a common parent before the result qualifies for an equal-budget comparison.

## Lanes

Run 26.12.1 uses one client per test. Up to four independent tests share the eight performance cores on EX63. Each client and each database server gets two cores of CPU time. Embedded databases share the client’s quota. This run measures latency and throughput at one client and does not measure how throughput scales with concurrent clients. The [run instructions](research/studies/small-pass-20261227/README.txt) describe the thread audit and memory calibration. See the [EX63 audit findings](docs/decisions.md#two-cores-of-cpu-time-per-worker-for-the-small-mixed-pass-2026-12-27) and the [separate multi-client study proposal](docs/multi-client.md).

For a [fresh mixed calibration](docs/reproduce-next.md#mixed-parallel-pass-one-queue-over-several-lanes), use `calibrate --fresh` after preparing new lane directories. Changing the pass ID alone can reuse earlier memory measurements. Rebuild the lane plans if the engine list or eligible workloads change. Omit `--fresh` when resuming the same calibration.

The [multi-client pilot](docs/multi-client.md#untimed-correctness-pilot) checks key-value reads and updates with one, two, and four clients, including separate HumemDB embedded and HTTP trials. The HTTP trial also verifies the store after a clean server restart.
The [single-container pilot](docs/multi-client.md#single-container-key-value-pilot) checks the combined CPU and memory limit on the host before exercising each store. It reads CPU usage once for the whole group, including short requests. The SurrealDB server check opens a WebSocket per client and verifies the store after a clean restart. Both pilots are untimed.

For new runs, each JVM database gets the [same maximum heap at the same memory budget](docs/methodology.md#jvm-heap-policy-for-new-runs). The harness leaves `-Xms` unset for all three JVM databases and for ArcadeDB Native. Elasticsearch warns that resizing the heap can cause pauses. The memory figures include costs outside the heap.

MMDBBench has twelve lanes. A lane is one shape of data and one kind of workload, and engines are compared only inside a lane, never across lanes. An engine appears only in the lanes it is built for. See [workload coverage](docs/coverage.md) for what the harness can run across studies.

| Lane | What it measures |
|---|---|
| table OLTP | point reads, inserts, updates, deletes, and small transactions on tables |
| table OLAP | scans, aggregates and joins over tables |
| document OLTP | read by key, insert, partial update, upsert, and delete on nested documents |
| document OLAP | filtered scans, range and nested filters, group and aggregate over documents |
| graph OLTP | neighbours, short paths, and reachability, and adding, changing, and deleting nodes and relationships |
| graph OLAP | pattern queries and grouped counts over a whole graph |
| vector | nearest-neighbour search over a whole collection, within one user, and with a filter, and searches while vectors change |
| text search | BM25 retrieval, Boolean queries, and hybrid search, and adding, changing, and deleting documents |
| time series | loading and queries over host metrics, and new readings added in small steps |
| key-value | point get, update, insert, and short scan |
| cross-model | vector search, graph hop and record read or write in one operation |
| lifecycle | growth, maintenance, clean restart and recovery after a kill |

OLTP means many small operations measured as latency and throughput. OLAP means few large queries measured as time to answer. Sizes are `small` and `large`. Query ids, evidence names and directory names follow [docs/naming.md](docs/naming.md), the one page that states the scheme. The design of every lane is in [docs/next-design.md](docs/next-design.md), and [docs/reproduce-next.md](docs/reproduce-next.md) tells you how to get every dataset of the small size and check it by SHA-256 (the manifest is `datasets/manifest.json`).

Each performance figure uses three valid repetitions. A wide range stays visible and never requests more runs. A completed cell does not run again to fill an idle worker. The 26.12.1 exporter checks the count for each completed cell shown on the page before ranking results. If a vector run misses the recall target, the page keeps the recall figures and omits the cell’s search speed.

## Which databases

The next timed pass runs 4 multi-model databases on all seven models (ArcadeDB, ArangoDB, SurrealDB, and HumemDB) and, for each model, the reference databases that are most popular for it (PostgreSQL, DuckDB, SQLite, MongoDB, Neo4j, LadybugDB, Qdrant, Elasticsearch, TimescaleDB, and Redis). The list per model, the reasons, and the databases that are no longer run are in [The next design](docs/next-design.md#61-roster-per-lane) and [Decisions](docs/decisions.md#the-database-list-of-the-next-timed-pass-2026-12-18). The maintainer of this benchmark works on ArcadeDB and maintains HumemDB, and both are on the list for that reason. There is one exception to all seven models: ArcadeDB is [not measured on tables](docs/decisions.md#arcadedb-is-not-measured-in-the-table-lane-2026-12-26). HumemDB was developed with the queries of this benchmark in view, so its speed on them says less about other queries than the speed of the others does. The small size fits in memory, so its results do not show how a database behaves when the disk is the limit.

## Status

The benchmark code is in [`experiments/`](experiments/): the lanes with their engine adapters, the page builder, the checks and the pins. It was copied in steps from
[humemai/arcadedb-embedded-python](https://github.com/humemai/arcadedb-embedded-python), which is now archived, and [experiments/PROVENANCE.md](experiments/PROVENANCE.md) names the origin commit of every copy. The benchmark lives in this repository, and new work and new issues go here. The frozen artifact of the SciPy 2026 paper on the Python bindings, `benchmarks/python-bindings`, stays in the archived repository, which remains the citation target of that paper. The Python bindings of ArcadeDB are developed in [ArcadeData/arcadedb-python](https://github.com/ArcadeData/arcadedb-python) (`uv add arcadedb`). The results are published on the project page above.
Small self-contained studies that run today live under `experiments/`, starting with the [SQL acceptance corpus](experiments/sql-corpus/README.md) and the [vector index crash and concurrency study](experiments/vector_crash/README.md).
Results of earlier runs are archived in the [releases](https://github.com/humemai/mmdbbench/releases) and under the DOI [10.5281/zenodo.23481288](https://doi.org/10.5281/zenodo.23481288). The code of run 26.12 and its table of rows are at the tag [`freeze-2026-12-07`](https://github.com/humemai/mmdbbench/tree/freeze-2026-12-07). Runs are named `YY.MM`, each run says whether it compares with earlier ones, and a run adds rows and never overwrites old ones. The design of the next run is in [docs/next-design.md](docs/next-design.md).

## Citing MMDBBench

Cite a release of this repository rather than the web page, because the page changes with every measurement. Each release is archived on Zenodo with its own DOI, and GitHub's "Cite this repository" button gives an APA and a BibTeX entry from [CITATION.cff](CITATION.cff).

The DOI for all versions is [10.5281/zenodo.23481288](https://doi.org/10.5281/zenodo.23481288); the Zenodo record lists the DOI of each release, for when the exact numbers matter.

```bibtex
@misc{kim2026mmdbbench,
  title     = {{MMDBBench}: an open benchmark of multi-model databases},
  author    = {Kim, Taewoon},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.23481288},
  url       = {https://github.com/humemai/mmdbbench},
}
```

## Contributing

If a setting we use for your engine differs from what you recommend, open an issue with the engine, the version, what differs and where your documentation says so; see
[Contribute](docs/contribute.md). A corrected configuration is re-run, and the earlier result stays visible in the [changelog](docs/changelog.md).

## License

Apache License 2.0, see [LICENSE](LICENSE).

## Concurrent clients

The [coverage table](docs/multi-client.md#concurrent-workload-coverage) shows which suites have concurrent operations and which have repeatable correctness checks. [Table analytics](https://github.com/humemai/mmdbbench/issues/1138) and table transactions qualify separately.

The [multi-client proposal and correctness pilot](docs/multi-client.md) map the small study's deployments and check shared-store reads and updates with SQLite, HumemDB, Redis, and SurrealDB embedded. SurrealDB threads share one database handle. PostgreSQL is a separate SQL control outside the kit’s key-value roster.

The [SQLite table pilot](docs/multi-client.md#sqlite-table-oltp) checks indexed reads and transactions with one, two, and four connections. It verifies both the order price and the customer balance after concurrent updates.

The [table analytics pilot](docs/multi-client.md#concurrent-table-analytics) runs all 22 TPC-H templates on a small shared fixture with distinct inputs per client. The HumemDB HTTP trial uploads the tables through the server and verifies that a different server process handles queries under the same budget. It checks SQLite, PostgreSQL, HumemDB embedded, and HumemDB HTTP against DuckDB. DuckDB also runs as a concurrency control. The [cold query check](docs/multi-client.md#single-client-cold-query) exercises the single-client executor in a fresh container on the stand-in or checked SF1 inputs.

Use `--store-parent` on a local SSD for a private writable table store outside the container overlay. The pilot checks the filesystem placement. It does not measure a cold start.

The [SQLite document pilot](docs/multi-client.md#sqlite-document-oltp) checks reads, nested edits, appends, and upserts. Each connection verifies the final documents after all writers finish.
