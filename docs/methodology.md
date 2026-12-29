# Methodology

This page is the entry point to the rules of the next run, the next small pass ([#794](https://github.com/humemai/mmdbbench/issues/794)). It states the shared rules and links to where the detail is. Every result row names the commit of this repository that it was measured with, and that commit holds the code. The rules are these pages as they stood on `main` before the first timed row, at the commit that the [changelog](changelog.md) names; a later change has a date in [Decisions](decisions.md). The GitHub release with a DOI follows with the results ([decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)). The earlier 26.12 run followed earlier rules, kept [below](#the-published-2612-run).

## The rules

1. **Same task, same data, same machine.** Every database in a lane answers the same queries over the same data on the same dedicated machine.
2. **Answers are checked.** Each answer is checked against the expected one. A fast wrong answer is a failure, not a result.
3. **Settings are public.** Every setting, schema, index, and query text comes from public documentation, public answers of the developers, or source code, and is published before the first timed run. No maker of a database is asked to check them, before or after publication, and no outside review is requested ([decision](decisions.md#the-author-sets-up-every-database-and-publishes-the-setup-2026-12-24)). An index added for one database is added, in its equivalent form, for every database that has one.
4. **Equal resources.** The same memory cap and the same CPU quota for every database ([below](#memory-and-cores)). Every write runs in one durability class, `bounded`, with one `strict` check cell per write lane. The vector lane is the exception: its adds, replacements, and deletes run in `bounded` only. A database with no relaxed setting syncs at every commit and is marked `stricter than the class`. It is comparable, not identical: each setting is disclosed with its loss window, and no page says the databases are equal in durability ([durability settings](next-design.md#66-durability-settings)).
5. **Repetitions.** All lanes run in one mixed pass, in a permuted order, with no solo pass. A cell is one database doing one operation. Each cell and each A/A copy gets three valid runs. Replace attempts invalidated by documented interference. Keep all valid runs, however far apart. Failures still follow the outcome rules. The figure of a cell is the median of those runs, printed with the smallest and the largest one. The geometric mean in the result files serves internal checks only and is not printed. Two figures differ only by [rule B1](preregistration-draft.md#when-two-cells-differ): their ranges do not overlap and their ratio is at least 1.3.
6. **Limits.** Every load, index build, query, and check has a time limit and a memory limit, written in the code and the same for every database ([below](#time-limits)). A cell past a limit keeps its row and shows its outcome.
7. **Failures are results.** Out of memory, over a limit, an error, or a wrong answer is the result of the cell, for every database, HumemDB and ArcadeDB included. A fault of the harness is ours, and is never shown as a result of a database. One wrong answer, or one failed consistency check, in a timed run ends the cell as `wrong`: no figure, and no further run of it.
8. **Versions are exact.** Every database runs a tagged public release, pinned in the code, and every row records the version and, for containers, the image digest. A cell never mixes versions. [Licenses](licenses.md) lists the version of each database on the list, and [COMPARATORS.md](https://github.com/humemai/mmdbbench/blob/main/experiments/COMPARATORS.md) the image digests, except those of the ArcadeDB 26.12.1 server, which are in [arcadedb_build.py](https://github.com/humemai/mmdbbench/blob/main/experiments/arcadedb_build.py). The two native builds of ArcadeDB 26.12.1 are not the same inside: the native server image computes vector distances without SIMD instructions, by upstream's choice, and the native Python wheel computes them with SIMD ([#887](https://github.com/humemai/mmdbbench/issues/887)).
9. **Warm-up is declared.** Each database starts its queries with its own files dropped from the page cache. In the lifecycle lane only the cold reopen does so: its warm reopen, the recovery after a kill, and the queries after each growth step run on the cache as the run left it. Redis serves its data from memory. Each lane's rule file says which executions are warm-up and which are timed.
10. **Mistakes are corrected in the open.** A mistake found later is corrected by a dated change, by the same rule for every database. An error in a setup is fixed and the cell is rerun on the same release. The earlier result and the reason go into the [changelog](changelog.md), and old rows stay visible. A fix inside a database counts only as a new tagged release. A change of a rule is dated in [Decisions](decisions.md).

## Money and dates

In the table lanes each database stores a column in the type its own documentation gives for that kind of value: an exact decimal for money and a date type for dates where it has one. A database without them uses its closest type. The row of a cell that ran records the types (`stored_types`), and the answers are checked the same way for every database ([#1001](https://github.com/humemai/mmdbbench/issues/1001)). ArcadeDB is not measured in the table lanes ([Decisions](decisions.md#arcadedb-is-not-measured-in-the-table-lane-2026-12-26)).

| Database | Money | TPC-H dates | TPC-C time stamps | Vendor page |
|---|---|---|---|---|
| PostgreSQL, DuckDB | `DECIMAL(15,2)` | `DATE` | `TIMESTAMP` | [PostgreSQL](https://www.postgresql.org/docs/current/datatype-numeric.html), [DuckDB](https://duckdb.org/docs/stable/sql/data_types/numeric) |
| MongoDB | `Decimal128` | BSON `date` | BSON `date` | [monetary data](https://www.mongodb.com/docs/manual/tutorial/model-monetary-data/), [BSON types](https://www.mongodb.com/docs/manual/reference/bson-types/#date) |
| SurrealDB | `decimal` | `date` | `datetime` | [numbers](https://surrealdb.com/docs/surrealql/datamodel/numbers), [dates and times](https://surrealdb.com/docs/reference/query-language/language-primitives/data-types/dates-and-times) |
| SQLite, HumemDB | `REAL` (no decimal type) | `TEXT` (no date type) | `TEXT` | [datatypes](https://www.sqlite.org/datatype3.html) |
| ArangoDB | double (no decimal type) | ISO text (no date type) | ISO text | [data types](https://docs.arangodb.com/stable/concepts/data-structure/documents/) |

## Memory and cores

- No run is pinned to cores of its own. A job asks only for a core type. All runs are placed on all performance cores, and each has a CPU quota with a 10 ms period ([decision](decisions.md#a-cell-is-not-pinned-to-cores-of-its-own-2026-12-24)). Efficiency cores stay idle.
- Run 26.12.1 uses one client per test for both embedded and server databases. Four workers share all eight performance cores on EX63. The memory budget may allow fewer workers to run together.
- Each client and each database server gets two cores of CPU time. Embedded databases share the client quota. The separate thread audit uses concurrent requests to exercise worker pools. Its queries contribute no measured rows.
- Every database in a lane has the same full memory cap. A timed run gets 1.2 times its calibrated peak plus a fixed margin, never more than the full cap. The queue still charges the host for the [margin](https://github.com/humemai/mmdbbench/issues/1154) above the cap. The process cannot use that excess. If a run ends for memory below the full cap, it runs again at the full cap. Reaching the full cap on the first attempt counts as a full-cap attempt, even if the margin brought it there. A served database has no swap, as an embedded one has none.
- Set the maximum heap from the full registered cap using the [common JVM rule](#jvm-heap-policy-for-new-runs). Keep that ceiling through calibration, loading, and measurement.
- Every database runs the package or image that its makers publish, with the processor instructions that this build picks by itself. No build is changed to use more or fewer of them. The one exception is the SQLite extension `vec1`, which we compile from its source, with AVX2 and FMA. The benchmark host has AVX2 and no AVX-512, so a database with AVX-512 code runs its AVX2 code here, and could rank differently on a processor with AVX-512. The run's `env.txt` names the processor and its instruction sets.

### JVM heap policy for new runs

[Change #1118](https://github.com/humemai/mmdbbench/issues/1118) applies to fresh comparisons. For a given memory budget, use one maximum heap regardless of the database, deployment, or client count. [The harness](../experiments/vendor_memory.py) takes half of the full cell budget, rounds down to whole MiB, and caps the result at 26 GiB. A 24 GiB budget gives every JVM a 12 GiB ceiling. This uses [Elastic's published limits](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings) as a common upper bound. Native buffers, thread stacks, filesystem cache, and the client also need memory. The formula is a benchmark choice, not a claim that each product performs best at this size.

| Deployment | Maximum | Initial heap |
| --- | --- | --- |
| ArcadeDB JVM | Embedded bindings receive `heap_size`. The [server launcher](../experiments/arcadedb_build.py) passes `-Xmx` in `JAVA_OPTS` and clears `ARCADEDB_OPTS_GC`. The image's percentage setting does not determine the maximum when the explicit flag is present. | Omit `-Xms`. |
| Neo4j | Set `server.memory.heap.max_size`, including for the graph import. Charge the startup minimum for heap, page cache, and native memory to the queue. | Omit `server.memory.heap.initial_size`. This intentionally differs from the [vendor's fixed-heap recommendation](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/). |
| Elasticsearch | Pass the same maximum through `ES_JAVA_OPTS`. | Omit `-Xms` in single-node mode. Record the initial heap and any resize warning. |

For fresh comparisons, [#1153](https://github.com/humemai/mmdbbench/issues/1153) removes the Elasticsearch exception to #1118. The harness lets each runtime choose the initial heap and never passes `-Xms0`. ArcadeDB Native has a [managed heap](https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/MemoryManagement/) even without a JVM. Its server command and embedded isolate receive the same `-Xmx` ceiling. Keep the non-Java engines' memory rules unchanged.

This deliberately differs from [Elastic's equal minimum and maximum rule](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings). The pinned single-node server starts with only `-Xmx` and [warns about resize pauses](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks#heap-size). Include those pauses in latency. If a configuration refuses to start, record the failure. The document and text launchers check the heap arguments and record the initial and maximum sizes reported by the running node. The warning field says whether the startup log tail contained the warning and is null if the log was unavailable.

Start calibration in a fresh work directory. A new run name alone can still reuse the previous directory's `peaks.json`. Keep previous fixed-heap results and calibration separate.

Before timing, check the running process arguments and available heap readbacks against the requested settings. Keep the process and container memory measurements separate from the heap ceiling. Check the combined client and server budget independently under [#1112](https://github.com/humemai/mmdbbench/issues/1112). A matching heap alone cannot establish equal total resources.

For standalone Neo4j, use the page cache from the pinned recommendation table where available. Use a quarter of the cell budget for other sizes and lifecycle tests. For the shared Neo4j and Qdrant container, also use a quarter for Neo4j's page cache and reserve the full cell budget. At 24 GiB, the 12 GiB heap and 6 GiB cache leave 6 GiB for Qdrant and other allocations, the same headroom as with the previous 8 GiB heap and 10 GiB cache. This is a budget calculation. Check actual usage during calibration.

Recalibrate affected cells under the new flags. Do not pool older runs or reuse their admission estimates. The earlier vector configuration used three quarters of the budget for ArcadeDB, rounded down to whole GiB with a 1 GiB minimum. Earlier Neo4j runs used fixed initial heaps. Preserve those configurations with their original results. Explicit vector `--heap` overrides are for diagnostics and historical replays.

## Time limits

These are the limits of the small size. The same figure holds for every database.

| Step | Limit |
|---|---:|
| one load with its index build | 3,600 s |
| one whole cell | 3,600 s |
| one query, timed or in the untimed check | 300 s |
| one lifecycle life, inside the whole-cell limit | 3,300 s |
| one key-value timed run, and its warm-up | 120 s, 20 s |
| one graph point or write cell: its warm-up, its timed part | 600 s, 1,800 s |
| the timed part of the time series append | 120 s |
| an inserted text document becoming searchable | 30 s |
| waiting for a database server to start (not in the lifecycle lane's measured restarts) | 600 s |

A load or a query check that passed its limit while other jobs shared the machine is repeated once with all fast cores to itself, and the second outcome counts. This is a separate step of the run's job script, after all loads and before the first timed run ([decision](decisions.md#a-limit-passed-beside-other-jobs-is-tried-once-more-2026-12-24)). The limits of the large size are on [#174](https://github.com/humemai/mmdbbench/issues/174).

## The lanes and their rule files

Each rule file starts from the lane's first registration and adds dated amendments. The newest amendment holds.

| Lane | Rule file |
|---|---|
| table OLTP and OLAP | [PREREG-pass-3.md](https://github.com/humemai/mmdbbench/blob/main/experiments/table_lanes/PREREG-pass-3.md), which builds on [pass 1](https://github.com/humemai/mmdbbench/blob/main/experiments/table_lanes/PREREG-pass-1.md) and [pass 2](https://github.com/humemai/mmdbbench/blob/main/experiments/table_lanes/PREREG-pass-2.md) |
| document OLTP and OLAP | [PREREG-document-lanes.md](https://github.com/humemai/mmdbbench/blob/main/experiments/document_lanes/PREREG-document-lanes.md) |
| graph OLTP and OLAP | [PREREG-graph-lanes.md](https://github.com/humemai/mmdbbench/blob/main/experiments/graph_lanes/PREREG-graph-lanes.md) |
| vector | [PREREG-vector-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/vector_lane/PREREG-vector-lane.md) |
| text search | [PREREG-text-search-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/text_search_lane/PREREG-text-search-lane.md) |
| time series | [PREREG-time-series-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/time_series_lane/PREREG-time-series-lane.md) |
| key-value | [PREREG-key-value-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/key_value_lane/PREREG-key-value-lane.md) |
| cross-model | [PREREG-cross-model-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/cross_model_lane/PREREG-cross-model-lane.md) |
| lifecycle | [PREREG-lifecycle-lane.md](https://github.com/humemai/mmdbbench/blob/main/experiments/lifecycle_lane/PREREG-lifecycle-lane.md) |

The table lanes also run the five TPC-C transactions, on 10 warehouses. The databases of each lane are in [The next design, 6.1](next-design.md#61-roster-per-lane), and what is tested in [coverage](coverage.md). Embedded and server databases are ranked apart ([deployment classes](preregistration-draft.md#deployment-classes)). The rules for [the databases we maintain](preregistration-draft.md#engines-we-maintain) also hold.

## Who makes this

We make HumemDB and contribute to ArcadeDB. Both are among the databases measured, and HumemDB was developed with the queries of this benchmark in view.

## Reading a result

Rows in every table follow one order: the multi-model databases (ArcadeDB, ArangoDB, SurrealDB, HumemDB), then PostgreSQL or TimescaleDB, then the other reference databases. The order says nothing about speed.

A bar or a number is only meaningful with its footnotes: the category (in-process or server), the durability class, the scale, the version, and whether any query in the cell was censored.
The results page carries all of these next to every number.

## What this benchmark does not claim

It does not rank databases in general. It measures the tasks listed in each lane on the stated machine and settings. A different workload, scale or tuning can change the order, which is why
the settings are published.

## The published 26.12 run

The rules in this part describe the earlier run 26.12, and not the next run, except where a rule above links here. Results of earlier runs are archived in the [releases](https://github.com/humemai/mmdbbench/releases) and under the DOI [10.5281/zenodo.23481288](https://doi.org/10.5281/zenodo.23481288). The code of run 26.12 and its table of rows are at the tag [`freeze-2026-12-07`](https://github.com/humemai/mmdbbench/tree/freeze-2026-12-07). Its tables list the engines alphabetically, with the builds of one engine together (native, then JVM). The note under a table that names a failure also names the engine version of that run, which can be older than the version on the engine's other rows. That run differed from the rules above: each cell was run three times, in whole passes of one repetition each (the four ArcadeDB arms included); the median was printed with the minimum and maximum, and no difference below about 1.3 times was claimed; every database got the same memory cap and CPU set inside a lane, and both a relaxed and a strict durability class were measured where the database had them. A query budget was enforced by the database where it could stop a query, and otherwise checked between iterations. ArcadeDB ran the 26.11.1 release in four arms: embedded and served, each on the JVM and as the native build. A development build of ArcadeDB is pinned by upstream commit, because its build line reads the same version for every commit.

### The 2026-11 instrument

The protocol version of the 26.12 run is `2026-11`, and every row is stamped with the instrument that measured it. There is one method and no switch for another: the harness refuses
to run a cell under any other instrument value. These choices are part of the instrument and are the same for every cell:

- **A warm-up before the sparse search.** Every sparse engine runs 1,000 untimed searches on queries that are not in the timed set, so a query or result cache cannot flatter an engine.
- **The CPU idle state is held for each timed cell**, at the lowest latency target, so a single-client time under a millisecond does not include a core waking up. A cell that cannot take the hold still runs, and the row says so.
- **The dense lane indexes the vector id** on every engine that would otherwise scan for the record it deletes, so the delete column compares indexed lookups.
- **Each JVM engine runs the memory settings its vendor documents.** The memory cap is the same for every engine in a cell. The heap inside it is not one Java rule for all: ArcadeDB, embedded and served, sets only `-Xmx` (the tier heap) and leaves the initial heap unset; Neo4j and Elasticsearch pin the initial heap to the maximum, as their documentation recommends, and take the heap their vendors' rules give for the cap. The [table below](#jvm-and-memory-settings-per-engine) lists the setting, the vendor's sentence and what the memory column shows for each engine.
- **Milvus runs as its vendor ships it.** Milvus 3.0.3 runs as the vendor's Docker Compose standalone: Milvus, etcd and MinIO as three containers, every image pinned by digest. Data goes in by Milvus's bulk import, not by insert batches. Storage V2, Milvus's default, is the headline; Storage V3 is a switch used only for a sensitivity run, and every row records the mode it ran in. Details are in [Milvus](#milvus).
- **Served ArcadeDB is measured through the benchmark's own minimal HTTP client** (`lean_http.py`, one persistent `http.client` connection), while the other engines are measured through their vendors' Python clients, so client weight differs between the served engines. Bulk loads and transactions use the same client.
- **Large results are read on each engine's documented bulk path** (Arrow for embedded ArcadeDB and DuckDB), with the plain-Python read timed beside it. Small results do not move. The typed read must return the same answer as the plain read, or the cell ends.
- **Memory, disk and IO are read at the end of every phase** of a cell (load, index build, warm-up, queries, and idle), between two timed sections and never inside one. The headline memory is the memory the cell's containers own, the same kernel counter for every engine, summed over every container of a multi-container deployment; the heap figures of JVM engines are context and are not compared across engines. Disk and IO are read the same way for every engine.
- **The dense lane compares engines at matched recall.** After the build, the lane runs one timed pass per search-beam value on the same index (`ef` of 50, 100, 200 and 400 for the HNSW engines; ArangoDB's `nProbe` at 0.5, 1, 2 and 4 times its calibrated value). The headline is the lowest median latency among the passes whose recall@10 reaches 0.95, with the beam that won it. An engine that never reaches 0.95 is printed as `not reached` with its best recall, never as a slower or lower-recall number. Engines with no beam setting run one pass.
- **Product-quantization (PQ) arms are off for now.** They run beside the full-precision and int8 arms only when enabled, with the same setting for every engine that offers it: 32 subspaces of 256 centroids, and a re-rank of the stored vectors where the engine can do one. They stay off until the measured ArcadeDB release carries the upstream PQ fixes (ArcadeData/arcadedb#10516 to #10519), because before them ArcadeDB's SQL search ignores a PQ index and would measure exact search under a PQ label.

The harness documents these choices in [PROTOCOL.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PROTOCOL.md) and
[FAIRNESS.md](https://github.com/humemai/mmdbbench/blob/main/experiments/FAIRNESS.md).
The 2026-10 instrument was a development version and is retired: nothing is measured with it again, and no result from it is published.

### JVM and memory settings per engine

Every engine runs the memory configuration its own vendor recommends, and every engine gets the same memory cap. A pinned initial heap (`-Xms` equal to `-Xmx`) makes the JVM commit the whole heap at start, so the kernel's memory counters read toward the cap whatever the engine needs. That is the cost of the vendor's recommended setup, and it is reported as such. The heap figures of a JVM engine (used after a full collection, committed) are recorded on the row beside the headline as context and are not compared across engines.

| Engine | Heap setting the harness passes | Initial heap | Vendor source | What the memory column shows |
|---|---|---|---|---|
| ArcadeDB embedded | `-Xmx` of the tier heap, through the bindings' `heap_size` | not pinned | The Python bindings' documented practice; ArcadeDB's maintainers advise no `-Xms` in a container with a fixed memory budget (ArcadeData/arcadedb#9167, arcadedb-docs "JVM settings in a fixed memory budget"). | demand, up to `-Xmx` |
| ArcadeDB served | `ARCADEDB_OPTS_MEMORY=-Xmx{heap}`, the tier heap | not pinned | The same guidance, so embedded and served ArcadeDB run one JVM configuration and the comparison isolates transport. | demand, up to `-Xmx` |
| Elasticsearch | `ES_JAVA_OPTS=-Xms{heap} -Xmx{heap}`; the heap is the smaller of the tier heap, 50% of the cap and 26 GiB | pinned | [Elasticsearch advanced configuration](https://www.elastic.co/guide/en/elasticsearch/reference/current/advanced-configuration.html): "The minimum and maximum values must be the same." and "Set `Xms` and `Xmx` to no more than 50% of the total memory available to each Elasticsearch node." | reads toward the cap |
| Neo4j | `server.memory.heap.initial_size` = `server.memory.heap.max_size`, the heap that `neo4j-admin server memory-recommendation` prints for the cap (next table) | pinned | [Neo4j memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/): "It is recommended to set these two parameters to the same value to avoid unwanted full garbage collection pauses." | reads toward the cap |
| QuestDB | none: the image's own defaults | the image's | The [QuestDB configuration page](https://questdb.com/docs/configuration/) has no JVM heap recommendation, so the harness sets none. | the image's own JVM behaviour; the row records the tier heap although no heap reaches the server |

An unpinned heap is no cure for the headline either: a JVM that has grown stays grown unless the collector returns the pages, which is why the used-after-collection figure sits beside it.

#### Neo4j heap and page cache

Neo4j's manual says: "Use the neo4j-admin server memory-recommendation command to get an initial recommendation." The harness runs that command from the pinned Neo4j image for each memory cap in the benchmark's tier table, on an empty data directory, and uses what it prints as the heap (initial equal to maximum) and the page cache. The tool's raw output is kept in the harness repository and a test holds the table in the code equal to it.

| Memory cap | Heap | Page cache |
|---|---|---|
| 8g | 3600m | 2g |
| 12g | 4600m | 4g |
| 16g | 5g | 7g |
| 24g | 8g | 10g |
| 28g | 10g | 11g |
| 32g | 12g | 12g |
| 36g | 13800m | 14g |
| 48g | 18g | 20g |

The tool also prints `-XX:+ExitOnOutOfMemoryError`; the harness does not set it. The tool computes the page cache for an empty data directory, so it does not account for the size of the loaded database.

#### Elasticsearch heap

Elastic recommends a heap of no more than 50% of the node's memory and below the threshold for compressed object pointers: "The exact threshold varies but 26GB is safe on most systems and can be as large as 30GB on some systems." The harness takes the smaller of the tier heap, 50% of the cap and 26 GiB, with the initial and maximum heap equal. The rule can only lower a heap; on a tier whose heap is already at most half the cap and under 26 GiB it changes nothing.

#### ArcadeDB page cache

`arcadedb.maxPageRAM` is not set, so the engine's default applies, a quarter of `-Xmx`, on both deployments.

#### Milvus

- **Deployment.** Milvus 3.0.3 as in the vendor's `milvus-standalone-docker-compose.yaml`: Milvus, etcd (v3.5.25) and MinIO (`milvusdb/minio`, RELEASE.2024-12-18T13-15-44Z) as three containers, each pinned by its amd64 manifest digest (Milvus `812cb91a`, etcd `dc2bdc58`, MinIO `34c8e2f5`; the row records the full digests). The runner starts the three containers itself, in the cell's CPU set and network, and removes them after the cell; it does not call `docker compose`. The client is pymilvus 3.0.2 with the `bulk_writer` extra. Every setting not named here is the compose default, and no configuration file is mounted. The dense arms raise `dataCoord.segment.sealProportion` from 0.12 to 0.5 through an environment variable, so a 10M ingest lands in the merged segment layout directly.
- **Storage mode.** Storage V2, Milvus's default, is the headline. Storage V3 (`common.storage.useLoonFFI=true`) is one switch for a sensitivity run, written to its own results file, and every row records the mode it ran in.
- **Ingest.** Milvus's bulk import: Parquet written through `RemoteBulkWriter` into Milvus's own MinIO, then one import job. File preparation, upload and the job are all inside the ingest time and are also recorded apart. The sparse and the dense lane use the same path, as pgvector uses `COPY` and Elasticsearch its bulk helper.
- **Before any timed search.** The runner waits until every segment is Flushed, the index is Finished with nothing pending, and the loaded segments hold every row. The seal wait, the index wait and the load are each timed on their own and recorded on the row.
- **What a search returns.** Ids and distances only: no output fields, no vector field and no filter. The row records the output fields and the filter, both empty.
- **Memory.** The three containers share the cell's one memory cap, as every other engine's server side has it. etcd takes 512m and MinIO 1g out of the cap, the Milvus container gets the rest, and the split is recorded on the row. The row's memory, CPU, I/O and disk figures are the three containers added together.
- **Index parameters.** HNSW `M` 16, `efConstruction` 100 and `ef` 100, the HNSW_SQ SQ8 arm, and the sparse inverted index are unchanged. Equal `ef` is not equal recall, so every row carries recall@10 beside latency, and the dense lane's beam sweep reports latency at matched recall.

### The cross-model transaction

The cross-model lane runs one operation per transaction: a vector search, a one-hop graph expansion from the best hit, and a record update. The record update raises a counter (`views`) on each product the operation touched. That record is a document, a table row, or a node's properties, depending on the engine, so the step is called a record update and not a document update. The operation and the checked answer are the same for every row.

The engines do not get to the three models the same way. Each row of the cross-model tables carries the line below as its `models` field, read from the engine's adapter in the harness (`MODELS` in `experiments/e2_hybrid.py`):

| Engine | Vector search | Graph | Record |
|---|---|---|---|
| ArangoDB | `built in` | `built in` | `document` |
| ArcadeDB (embedded and server) | `built in` | `built in` | `document` |
| DuckDB | `extension (vss)` | `extension (DuckPGQ)` | `table row` |
| LadybugDB | `extension (vector)` | `built in` | `node properties` |
| Memgraph | `built in` | `built in` | `node properties` |
| MongoDB | `separate process (mongot)` | `none (the hop is a $lookup join)` | `document` |
| Neo4j | `built in` | `built in` | `node properties` |
| PostgreSQL + pgvector + AGE | `extension (pgvector)` | `extension (AGE)` | `table row` |
| Qdrant + Neo4j | `separate product (Qdrant)` | `separate product (Neo4j)` | `node properties` |
| SQLite + LanceDB + LadybugDB | `separate product (LanceDB)` | `separate product (LadybugDB)` | `table row` |
| SurrealDB (embedded and server) | `built in` | `built in` | `document` |

`built in` means the engine has it without anything added. `extension` is an extension loaded into the engine. `separate process` is a second process beside the server (MongoDB Search). `separate product` is another database, joined by glue code with no transaction across the products. `node properties` means the record is the properties of a graph node. `document` means the record is a document; in ArcadeDB, ArangoDB and SurrealDB that document is the graph node itself (these engines store a node as a document), not a second copy in a separate document store. These rows stay on the table because the measured operation is the same; the line says what each engine provides.
