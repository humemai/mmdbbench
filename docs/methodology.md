# Methodology

The [small pass](https://github.com/humemai/mmdbbench/issues/794) is in preparation. The [26.12.1 kit](../research/studies/small-pass-20261227/README.txt) records the setup with HumemDB 0.8.1. Register the fresh comparison separately before timing. Each result names the measured commit. See the [changelog](changelog.md), [decisions](decisions.md), and [published 26.12 protocol](https://github.com/humemai/mmdbbench/blob/30f235b0431d4f0316eb4c5ee7b173313e34fb36/docs/methodology.md#the-published-2612-run).

## The rules

1. Compare engines at the same client count within a lane, dataset size, and deployment class on the same tasks, data, and machine. The [fresh plan](multi-client.md) includes one, two, and four clients.
2. Check answers against the reference. A wrong answer gets no speed figure.
3. [Publish settings](decisions.md#the-author-sets-up-every-database-and-publishes-the-setup-2026-12-24), schemas, and queries before timing. Match indexes by effect wherever supported.
4. Verify [one resource budget](#memory-and-cores) per test. Use [bounded durability](next-design.md#66-durability-settings) with one strict check per write lane except vectors, which use bounded only. Disclose loss windows and mark engines that always sync as stricter.
5. Mix lanes in a permuted order. Report the median and range of three valid runs per cell and A/A copy. Keep wide spreads. [B1](preregistration-draft.md#when-two-cells-differ) requires disjoint ranges and a ratio of at least 1.3 to call a difference. This is a reporting convention, not a significance test or stopping rule.
6. Apply the same [limits](#time-limits) to every engine in a lane. Keep censored rows.
7. Report every engine's failures under the same [stopping rules](#when-to-stop). Investigate harness faults separately.
8. Pin [releases](licenses.md) and image digests ([ArcadeDB server](../experiments/arcadedb_build.py), [other engines](../experiments/COMPARATORS.md)). Record the version and applicable digest in each row. Never mix versions in a cell.
9. Drop each store's files from the page cache before queries. Redis serves from memory. In lifecycle tests only the cold reopen drops cache. Use the lane's registered warm-up.
10. Correct a setup error on the same release and retain the original result and explanation. A database fix requires a new release.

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

**Untimed setup.** A load or qualification step can start in a separate systemd scope. Set `MMDB_CELL_CORES` to the intended whole-core allowance. The new scope applies that quota and checks `cpu.max` before starting the database. Check the recorded `cpu_max` in the step file. A missing value gives no evidence of a separate limit. A Docker service still has its own budget.

**Existing queue.** The 26.12.1 kit and current mixed queue give the driver and each separate server two cores of CPU time apiece, with independent memory limits. Embedded engines share the driver allowance. The table and vector queues can [verify the driver](results-schema.md#shared-cgroup-accounting) alone.

**Fresh comparison.** Require the driver, clients, and services to share one [CPU quota per test](multi-client.md#independent-tests-on-ex63) and one memory limit with no swap ([#1112](https://github.com/humemai/mmdbbench/issues/1112)). Verify [cgroup limits](https://docs.kernel.org/admin-guide/cgroup-v2.html) and [placement](multi-client.md#one-budget-for-the-whole-test) at startup and after restart. Exclude deployments with independent allowances from equal-budget results.

**Parallelism.** Each two-core quota allows 20 ms per 10 ms period so a query can use parallel execution. Up to four tests share all eight performance cores, subject to memory and interference checks. Keep efficiency cores out of the pass. The quota limits CPU time, not thread count. [Audit worker pools](decisions.md#two-cores-of-cpu-time-per-worker-for-the-small-mixed-pass-2026-12-27) separately. Record the CPU features and use the published builds, including their [SIMD differences](https://github.com/humemai/mmdbbench/issues/887). Compile SQLite `vec1` with AVX2 and FMA.

**Memory.** The full cap of a test is 24 GiB at the small size and 48 GiB at the large size, [the same for every database](decisions.md#a-large-test-may-use-up-to-48-gib-2027-01-01). Start [fresh calibration](reproduce-next.md#mixed-parallel-pass-one-queue-over-several-lanes) in new lane directories with the final roster, quotas, and heap settings. For a learned peak, round 1.2 times the peak up to whole MiB, clamp to the full cap, and apply any engine startup floor. Without a peak use the full cap. The [queue](../experiments/shared_queue.py) adds the registered margin for admission. It enforces the resulting limit up to the full cap. Any excess margin reserves host memory only.

### JVM heap policy for new runs

[Set the maximum](../experiments/vendor_memory.py) to half the full cell budget, rounded down to whole MiB and capped at 26 GiB. A 24 GiB budget gives 12 GiB. Keep it fixed through load, calibration, and timing. Leave `-Xms` unset everywhere so the runtime chooses the initial heap. Verify effective flags and available heap readbacks. Measure native allocations, cache, and client memory separately from the heap limit.

This common ceiling leaves room outside the heap, following [Elastic's sizing guidance](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings). Omitting the initial size departs from Elastic's and [Neo4j's](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) fixed-heap advice. Include resize pauses in latency and report startup failures.

| Deployment | Settings to verify |
| --- | --- |
| ArcadeDB JVM | Embedded `heap_size`. The [server](../experiments/arcadedb_build.py) passes `-Xmx` in `JAVA_OPTS` and clears `ARCADEDB_OPTS_GC`. |
| ArcadeDB Native | The server and embedded isolate use the same `-Xmx` for their [managed heaps](https://www.graalvm.org/latest/reference-manual/native-image/optimizations-and-performance/MemoryManagement/). Before the first embedded open, the harness replaces inherited heap options in `ARCADEDB_NATIVE_ISOLATE_ARGS` with the registered settings. |
| Neo4j | Set only `server.memory.heap.max_size` for heap, including import. Use the pinned cache recommendation where available, otherwise a quarter of the budget. Lifecycle and Neo4j with Qdrant always use a quarter. Reserve the startup minimum, or the full budget with Qdrant. |
| Elasticsearch | Single node with only `-Xmx` in `ES_JAVA_OPTS`. Record initial and maximum sizes and the [resize warning](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks#heap-size) if logged. |

## Time limits

There are three limits, the same for every database: 300 s for one query or request, 1 hour for a small step, and 4 hours for a large step. A step is a load with its index build, a whole cell, or anything else that starts a database, the untimed preparation included. [How the limits are chosen](decisions.md#how-the-limits-are-chosen-and-the-larger-sizes-get-theirs-before-they-run-2026-12-20) gives the reasons and says how the answer check goes on after a limit. Vector and lifecycle loads also count toward the whole cell.

No client sends a failed request again, with one exception: a write is sent again after a reported write conflict that committed nothing, at most 200 times, in the timed multi-client trials, TPC-C (its two read-only transactions included), the key-value clients, and the SurrealDB loads ([decisions](decisions.md#numbers-for-the-comparison-with-1-2-and-4-clients-2027-01-01)). A lock wait or server time limit inside a request is 300 s, a served client waits 330 s for one reply, and a wait inside a step is never shorter than the step limit.

The table gives the **small size**, with the shorter limits inside a step. At [large size](https://github.com/humemai/mmdbbench/issues/174), the 3,600 s limits rise to 14,400 s. A query keeps 300 s.

| Step | Limit |
|---|---:|
| one load with its index build | 3,600 s |
| one whole cell | 3,600 s |
| any other step that starts a database, such as one start of the answer check | 3,600 s |
| one query or request, timed or in the untimed check | 300 s |
| one lifecycle life, inside the whole-cell limit | 3,300 s |
| one key-value timed run, and its warm-up | 60 s, 10 s |
| the timed part of the time series append | 60 s |
| an inserted text document becoming searchable | 30 s |
| waiting for a database server to start (not in the lifecycle lane's measured restarts) | 600 s |

## When to stop

- [Load](decisions.md#loads-are-measured-like-tests-2027-01-02) every database and dataset 3 times with nothing else on the host and publish the median with its spread. The first load over the time limit, or out of memory at the full cap, ends its loads. No load or untimed query check is repeated after a time limit. Vector tests load in their own runs.
- In the [timed queue](../experiments/shared_queue.py), stop that cell on a wrong answer, a limit breach, a recorded noncompletion, or exhaustion of the full memory cap. Keep the outcome without a speed figure. A wrong answer also stops the A/A counterpart. Score vector `changing_top10` separately.
- Keep errors and crashes. Three invalid attempts attributable to the cell mark it `broken` with reasons. After three completed top-up blocks in a row without a new valid run, stop retrying incomplete cells that have no attempt in flight. Report incomplete cells.
- Retry a memory failure below the full cap at the full cap. Replace documented interference, including foreign load above 0.5 busy core or host thermal throttling above 3% of wall time. A slow valid run counts. A calibration run, which only measures a memory peak, is not replaced for foreign load or heat; both are recorded.
- [Sustained vectors](streaming-vector.md#search-and-scoring) have a separate qualification rule. Stop a stream when its full-trace search p99 can no longer pass. The first valid failure ends that target's pair at that size and dataset. Do not apply this latency gate to other lanes.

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

The [26.12 instrument](https://github.com/humemai/mmdbbench/blob/30f235b0431d4f0316eb4c5ee7b173313e34fb36/docs/methodology.md#the-2026-11-instrument) describes the minimal HTTP client for served ArcadeDB. Its [cross-model declarations](https://github.com/humemai/mmdbbench/blob/30f235b0431d4f0316eb4c5ee7b173313e34fb36/docs/methodology.md#the-cross-model-transaction) define the `MODELS` vocabulary.

## Who makes this

We make HumemDB and contribute to ArcadeDB. Both are among the databases measured, and HumemDB was developed with the queries of this benchmark in view.

## Reading a result

Read each figure with its deployment class, durability, scale, version, and any censored queries. Row order is fixed by database. Results describe only these tasks and settings.
