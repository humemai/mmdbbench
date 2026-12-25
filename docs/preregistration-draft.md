# Pre-registration of the next instrument (draft)

!!! note "Read this first"
    This is an older, larger plan, written on 2026-11-30. The next small pass does not run all of it: for example, its table lanes run no TPC-C, and many suites and databases here are not in it. The rules of the next run are on [Methodology](methodology.md), which links to each lane's rule file and to the few parts of this page that still hold. Where this page says otherwise, Methodology and the lane rule files hold.

!!! warning "Draft"
    This is a draft, written on 2026-11-30 for [#118](https://github.com/humemai/mmdbbench/issues/118). It is not frozen, and no engine has run any query on it. It changes nothing in the `2026-11` instrument, the harness, the exporter, or the 26.12.1 results. An outside review was requested from the LDBC SNB task force in [ldbc_snb_docs discussion 255](https://github.com/ldbc/ldbc_snb_docs/discussions/255) (no reply on 2026-11-30). On 2026-12-01 the three changes that [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) ranks first were added: [deployment classes](#deployment-classes), [what a cell measures](#what-a-cell-measures) with a [settings appendix](#appendix-settings-per-engine), and [engines we maintain](#engines-we-maintain) with a rule for [when two cells differ](#when-two-cells-differ); each addition carries its date. Every value marked *proposed* is ours. The rules are frozen before the first timed row without waiting for an outside review (2026-12-24). Tags as in [Choosing representative queries](query-selection.md): **verified** (read in the primary source for this document), **claim** (a project's statement about itself), **inference** (our reasoning).

## The answer

The next MMDBBench (#118) models its data as tables and compares full PostgreSQL-style SQL with `JOIN`, Cypher, vector search, and text search on them. This document fixes, before any run, what it measures:

- **Standard suites, whole and unchanged, wherever a specification and an answer set exist** (the owner's decision of 2026-11-30): TPC-H, TPC-C, YCSB, LDBC SNB Interactive v1, LDBC SNB BI, LSQB, the ANN-Benchmarks files, the Big-ANN 2023 tracks, BEIR, and TSBS. Each one runs every query its specification lists, with its own parameters, at a small and a large size (the Big-ANN filtered and out-of-distribution tracks define one size, see [Dense vectors](#dense-vectors)).
- **A written selection rule only for cross-model queries**, where no suite exists. The candidates come from the code of five agent-memory frameworks at pinned commits (mem0, Graphiti, Letta, LangMem, Cognee), counted by a published script.
- **No favouring of any engine**: caps, budgets, and recall targets are fixed numbers or all engines' medians; one rewrite list for all; every (engine, query) pair is reported as one of the seven outcomes of [the method](query-selection.md#outcomes-per-engine-query).
- **One way of measuring, and a written rule for a difference** (added 2026-12-01, from the review on #118): in-process and served engines are ranked apart ([Deployment classes](#deployment-classes)), the measured quantity and every engine setting are fixed here ([What a cell measures](#what-a-cell-measures)), and a difference is claimed only under [a fixed rule](#when-two-cells-differ), the same for the engines we maintain ([Engines we maintain](#engines-we-maintain)).

The suites are not measurements of real traffic, and running them unchanged does not make them representative (see [the strongest case against](query-selection.md#the-strongest-case-against)). It makes them comparable with every other system that runs them, and it removes our own choice of queries, which is the point of the neutrality rules.

## Overview

| Data kind | Suite, version | Queries | Small | Large | Answers checked by |
|---|---|---|---|---|---|
| Relational analytics | TPC-H 3.0.1 | Q1 to Q22, RF1, RF2 | SF1 | SF10 | TPC answer set (SF1); two references (SF10) |
| Relational transactions | TPC-C 5.11.0 | 5 transactions, spec mix | 10 warehouses | 100 warehouses | consistency conditions 1 to 12 |
| Key-value | YCSB 0.17.0 | workloads A to F | 1M records | 10M records | `dataintegrity=true` |
| Graph transactions | LDBC SNB Interactive v1 | IC1 to IC14, IS1 to IS7, INS1 to INS8 | SF1 | SF10 | cross-validated reference results |
| Graph analytics | LDBC SNB BI 1.0.3.1 | BI1 to BI20 (28 variants), batches | SF1 | SF10 | published SF10 file; cross-validation (SF1) |
| Graph analytics | LSQB | Q1 to Q9 | SF1 | SF10 | `expected-output.csv` |
| Dense vectors | ANN-Benchmarks | SIFT-128, DEEP-96 | SIFT 1M | DEEP 9.99M | shipped top-100 ground truth |
| Dense vectors | Big-ANN 2023 | filtered, OOD, streaming | streaming 1M | the track sizes | shipped ground truth |
| Sparse vectors | Big-ANN 2023 sparse | 6,980 dev queries | 1M | 8,841,823 | shipped ground truth |
| Full text | BEIR 2.2.0 | the 15 public datasets | 9 under 1M documents | 6 over 1M | qrels (nDCG@10) and a match check |
| Time series | TSBS | devops 15, iot 13 query types | 100 hosts or trucks | 1,000 | cross-validated reference results |
| Cross-model | the rule below | 7 cross-model candidates | per rule | per rule | exact by brute force for the vector step (text and vector, vector and write, graph and vector); not written yet for the rest |

Sizes in the table are *proposed* where the suite does not fix them (TPC-C, YCSB, TSBS); TPC-H's and LDBC's are valid scale factors of those suites (verified: TPC-H Clause 4.1.3.1 lists 1, 10, 30, and up; the LDBC repositories ship SF1 and SF10 data or parameters, see below). Every size follows the decision on #118 of 2026-11-21: every dataset has a small and a large size from the start. Three rows do not fit that sentence yet: the Big-ANN filtered and out-of-distribution tracks define one size (open decision 7), and for ANN-Benchmarks and BEIR the small and the large size are different datasets, not one dataset at two scales.

## Rules that hold for every suite

1. **The specification is the contract.** A query is answered when its result equals the suite's answer set (or the reference result below) under the suite's own precision rule. The text an engine runs is its own idiomatic language, written as an application developer would write it (LDBC spec 9.4.5; verified in [Choosing representative queries](query-selection.md#one-logical-query-across-languages)), with no join-order, index, or cardinality hints.
2. **Whole suites.** Every query a suite lists is run, on every engine, at both sizes (at the one size where a track defines only one, open decision 7). A query no engine finishes stays as a censored column. Nothing is removed after results are seen (N2).
3. **Parameters** come from the suite's own generator or published files, with the seed stated here. Each query runs with the same K parameter bindings on every engine (*proposed*: K = 30, LDBC BI's own count per variant, for every suite that does not fix one).
4. **Scheduling.** MMDBBench runs one client, serially, per cell (as the 2026 instrument). Where a suite defines a driver, a mix, keying and think times, or a measurement window (TPC-C, LDBC Interactive, BI's throughput test), we run its operations and parameters but not its schedule, and say so on every table. This is the main deviation from each suite, and the reason no result is a TPC or LDBC result (see [Licences and fair use](#licences-and-fair-use)).
5. **Outcomes.** Each (engine, query) pair is one of answered, rewrite, cannot express, error, wrong, over cap, or not run, with the display and ranking rules of [the method](query-selection.md#outcomes-per-engine-query). Coverage per engine is printed beside every table. No summary score and no count of wins. No cell is left blank: an engine that lacks a feature gets a row of `n/e` cells with what was tried, never a missing row or an empty cell. *Added 2026-12-01, from the review on #118:* coverage is counted, and the best value marked, inside each deployment class (D2, D3), and ties are marked together (B2).
6. **One arm per engine in each deployment class** in anything that ranks or bolds ([D3](#deployment-classes)). Other arms of the same engine are context. *Changed 2026-12-01, from the review on #118:* this rule said "one arm per engine" (N6 of the method), which did not say which arm ranks and put in-process and served arms in one ranking.
7. **Answer sets are fixed before the runs.** The code that makes them and the [checksum of every file that the run makes](https://github.com/humemai/mmdbbench/blob/main/research/studies/small-pass-20261218/ANSWERS.sha256) are in this repository before the first timed row, and the files come with the release (decision 7 of the method asked for a tagged release with a Zenodo DOI before the runs; *changed on 2026-12-24*: [decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)). An answer set that a suite ships with its data under the data's own licence (the ANN-Benchmarks and Big-ANN 2023 ground truth, BEIR's relevance judgements) is not copied into the release: the release names its source URL and checksum. The reference results we produce ourselves are published in full. Some answers have no file, because published code computes them during a check ([which ones, and where all answers of run 26.12.1 come from](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)).

Where a suite has a specification but no answer set (TPC-H at SF10, LDBC Interactive v1, TSBS), the reference result is produced before any timed run by two independent implementations that agree. Its checksum is published before the runs, and the file with the release. This is the design; run 26.12.1 computes the graph and TSBS answers with its own Python programs instead ([decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)). Where the suite names reference implementations (LDBC: Neo4j Cypher and PostgreSQL SQL), those are the two. Where it names none (TPC-H, TSBS), the two are PostgreSQL and DuckDB (*proposed*), chosen because neither is maintained by us. Both run TPC-H's SQL text under R0. TSBS generates query text only for its own targets (`akumuli`, `cassandra`, `clickhouse`, `cratedb`, `influx`, `mongo`, `questdb`, `siridb`, `timescaledb`, `timestream`, `victoriametrics`; verified in `cmd/tsbs_generate_queries/databases` on 2026-12-01), and neither plain PostgreSQL nor DuckDB is one of them, so the two TSBS reference texts have to be written by us (the nearest generated text is TimescaleDB's). The query texts of the run are in the folder of the time series lane before the runs.

## Deployment classes

*Added 2026-12-01, from [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) (threat 1).* With one serial client and no think time (rule 4), a served engine pays a round trip on every operation that an in-process call does not pay: tens of microseconds over loopback against about one in process. On point operations (YCSB, the TPC-C transactions, IS1 to IS7) that is 10 to 50 times and decides the order; on TPC-H and BI it is under 1 percent (the review's estimates, inference). Without these rules the point-operation tables rank the round trip, in favour of the engines we maintain, which both have an in-process arm.

- **D1. Two classes.** *In-process*: the engine is a library in the client's process (for example ArcadeDB embedded, DuckDB, SQLite, HumemDB, LadybugDB). *Served*: the client talks to a server process on the same host over a network connection (in the 2026 harness, a server container on the cell's network that shares the cell's cpuset, PROTOCOL.md section 3). A composed stack is served when any of its parts is. Why: the two classes price different work, and only the class says which.
- **D2. Separate tables or groups.** Every results table shows the two classes as separate tables or as clearly separated groups, every row names its class, and coverage (rule 5) is counted per class. The split holds for every table, the ones where the round trip is small included. Why: no table then needs a judgment about whether it is bound by the round trip.
- **D3. Best only inside a class, one ranked arm per engine and class.** A best value (B2) is marked only among the rows of one class. An engine that ships both forms ranks twice: its embedded arm in-process and its server arm served (ArcadeDB, SurrealDB), named in its [appendix](#appendix-settings-per-engine) row before freeze. Where an engine has more than one arm in one class (ArcadeDB's native and JVM builds), which one ranks is open decision 13; the others are context and never marked best in a table with other databases. The collapsed tables that hold only the versions of ArcadeDB compare those versions with each other, and mark the best of them. Why: rule 6 said one arm per engine but not which, and a reader must know which row carries the engine's rank.
- **D4. Null operation.** In each class, every engine also times a null operation: the cheapest request its client can send and get an answer to (for example `SELECT 1` or `RETURN 1`, named per engine in the appendix), through the same client (open decision 12), connection, and clock as its queries. It is published beside the class's rows, one value per engine. Why: a reader can then see how much of a point operation is transport and client, and how much is the engine's own work.

## What a cell measures

*Added 2026-12-01, from [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) (threats 2 and 3).* A cell is one arm of one engine, on one suite, at one size, in one repetition. This section fixes what its number is. Before it, the draft fixed the queries but not the warm-up, the iterations, the statistic, the cache state, or what "result out" means, and C2 used an iteration count defined nowhere; each of these can move one engine's number by 2 to 10 times (the review's estimate, inference). [PROTOCOL.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PROTOCOL.md) holds for this instrument wherever this document does not change it, and each change is named where it is made. Its rules that name a 2026 lane, tier, host, or cpuset carry over in kind and take the new host's values at its qualification.

- **T1. Clock.** All latency is end to end, query in to result out. The clock starts right before the client call that hands the query text and its parameters to the engine (the driver call for a served engine, the library call for an in-process one). It stops when every row of the result has been fetched into client values: the whole result materialized in the client process through the driver's documented fetch path. A cursor, iterator, or lazy result that has not been drained does not stop the clock (open decision 16 holds the one choice left). Connecting and opening the database happen once per cell, before the first query and outside the clock. Why: a lazy cursor that is not drained hides most of the cost of a large result.
- **T2. Answer from the timed execution.** The answer digest of PROTOCOL.md section 2 is taken from the timed execution's own rows and computed after its clock stops. Why: a digest of another execution would not show that the timed one answered.
- **T3. Warm-up.** Before a query's timed runs, one untimed pass over warm-up bindings: K more bindings from the suite's generator with a second published seed, disjoint from the timed ones. Where a suite has a fixed binding set or no parameters (LDBC's published parameter files, LSQB), the pass runs the timed bindings themselves. The vector and text lanes warm up on held-out queries, as C4 and the 2026 sparse warm-up do (PROTOCOL.md section 7). *Proposed*, open decision 14. Why: a JVM engine timed without warm-up runs partly interpreted (2 to 10 times, the review's estimate), and a binding answered once can come back from a cache on its second run (PROTOCOL.md section 2 asks for warm queries disjoint from cold ones).
- **T4. Iterations.** Each query runs K timed bindings (rule 3) times W timed runs per binding, fixed per suite in the table below before any run, never per engine, and never after a time has been seen (PROTOCOL.md section 2, F4). K x W is the iteration count of C2. A query whose budget cannot buy five iterations is abandoned after its cold execution, as PROTOCOL.md section 2 already says. Why: a count chosen after seeing a time is a choice that moves the number.
- **T5. Statistic.** A binding's value is the median of its W runs; a query's value in one repetition is the median over its K bindings; the printed cell is the median of its n repetitions (C5), with their range beside it (B1). A p99 is printed only where one repetition holds at least 1,000 timed samples. The cold numbers of PROTOCOL.md section 2 (`cold_first_query_ms`, and `cold_<q>_ms`, here the first execution of the query in the cell, which is its first warm-up execution) are printed beside the warm value and never mixed into it. This replaces section 2's warm median over every iteration after the first (`warm_<q>_p50_ms`). Why: one statistic, named in advance, for every engine.
- **T6. Cache state at the start.** After the load and the engine's settle step (PROTOCOL.md section 2), the engine is stopped and started again (a server restarted, an in-process database closed and opened by a new client process), and the database's own files, and only those, are dropped from the page cache between the stop and the start, so that every engine starts its queries from its own files. Then come the cold execution, the warm-up, and the timed runs (key-value has no cold execution: its warm-up starts from the dropped cache). The drop is `pagecache.evict` (`posix_fadvise` DONTNEED on each file, flushed file by file, never the whole host) and it is proved by `mincore`: pages before and after go on the row (`cache_drop_pages_before`, `cache_drop_pages_after`, `cache_drop_bytes`, `cache_drop_restart_done`), and a cell whose files did not leave gets the outcome `cache drop failed` and reports no figure. A copy of a loaded store that a cell works on is dropped after it is written, before the engine starts on it. Files in a Docker volume are dropped from a helper container with the volume mounted; tmpfs and a container's own layer are refused. The restart and the drop are outside every timed window. *Decided 2026-12-18* (decision 15). Why: cold against warm is several times for an engine that reads its index from disk and nothing for one that keeps it in memory, and what a load leaves in memory differs by engine; and the next pass runs several cells side by side on one host, so a host-wide drop would empty the cache of the neighbours in the middle of their measurements.
- **T7. Run order.** Inside a cell: load, settle, restart (T6), then the queries in the order the suite's specification lists them, each with its warm-up and then its timed runs, and the writes where the suite places them (BI: one batch of writes first, and YCSB's workload order, both as in their sections below). Each repetition is a cell of its own with its own load (one build per repetition, PROTOCOL.md section 2, F4). Across cells: repetition 1 of every cell of a size, then repetition 2, then repetition 3, as the 2026-11 pass ran (PROTOCOL.md section 1). The order of engines inside a repetition is part of threat 9 ([still open](#still-open-from-the-review)). Why: an order fixed in advance cannot be chosen to suit an engine.
- **T8. Settings read back.** Every engine runs as shipped, or with a setting changed by a written rule in one of the four categories of PROTOCOL.md section 7, and durability is made comparable (not identical) by one class, `bounded`, set explicitly for every timed write, with a small `strict` check cell per write lane, with the initial load by the engine's bulk-load path ([the design](next-design.md#30-what-every-lane-shares)). Each engine's settings are listed in the [appendix](#appendix-settings-per-engine), frozen with this document. Every value is read back from the running engine into each result row, and a cell whose read-back differs from the appendix is `not run`, with the reason. This extends the heap check of PROTOCOL.md section 2 (a heap that disagrees with the request fails the cell) and the override registry of section 7 to every setting in the appendix. Why: configuration moves joins by 2 to 10 times and single-row writes by 10 to 100 times (the review's estimates, inference), and a setting the row does not show cannot be checked.
- **T9. First repetition.** Repetition 1 stays in the cell like any other: no run is dropped, replaced or reported alone because of its position. The printed value is the median (T5), so one slow first repetition does not move it, and every repetition's value is in the row. A cell where repetition 1 is more than twice the median of the later repetitions carries the mark "first repetition slower" with the ratio, computed by `experiments/first_rep_check.py` from the rows, the same for every engine. Why: dropping repetition 1 is a choice made after seeing the number, and the mark costs nothing. On the 1,450 cell-metrics of the 2026-11 rows with repetitions 1 to 3, 34 (2.3 percent) pass the threshold, spread over 12 of 45 backends, so no one engine or lane explains them. The cause of a marked cell is a separate question ([#273](https://github.com/humemai/mmdbbench/issues/273)); if an engine setting is found to be the cause, the setting rule of PROTOCOL.md section 7 applies to every engine.

Iterations per suite (*proposed*, open decision 17):

| Suite or query | Timed bindings or operations (K) | Runs per binding (W) | Samples per repetition |
|---|---|---|---|
| TPC-H Q1 to Q22; SNB Interactive IC1 to IC14, IS1 to IS7; SNB BI variants; TSBS query types | 30 per query (rule 3; BI's own count per variant) | 1 | 30 |
| LSQB Q1 to Q9 | 1 (the queries take no parameters) | 5 | 5 |
| TPC-C | 10,000 transactions in the minimum mix | 1 | about 400 to 4,500 per transaction type |
| YCSB A to F | the workload's 1,000,000 operations | 1 | 1,000,000 per workload |
| Writes from a suite's update data (TPC-H RF1 and RF2, SNB INS1 to INS8, BI batches) | 30 refresh pairs; 30 of each update, in the stream's order; the power test's one batch | 1 | 30, or 1 for the batch |
| Dense, sparse, and full-text queries | every test or dev query of the set, or the track's runbook | 1 | the query set (for example 10,000 for SIFT) |
| Cross-model, the seven queries | 1,000 per query, from a published seed | 1 | 1,000 |
| Null operation (D4) | 1,000 | 1 | 1,000 |

## Relational analytics: TPC-H 3.0.1

- **Queries.** Q1 to Q22 (Clause 2.4.1 to 2.4.22) and the refresh functions RF1 (insert, Clause 2.6) and RF2 (delete, Clause 2.7). Verified in the [specification](https://www.tpc.org/TPC_Documents_Current_Versions/pdf/TPC-H_v3.0.1.pdf): "the twenty-two decision support queries and the two database refresh functions" (Clause 2).
- **Data.** `dbgen` at SF1 (small) and SF10 (large). Refresh data from `dbgen -U`, as Clause 2.6.3 requires.
- **Parameters.** At SF1, the validation parameters of each query's sub-clause 4 (for example Q1: DELTA = 90; Q6: DATE = 1994-01-01, DISCOUNT = 0.06, QUANTITY = 24; verified). At both sizes, K further bindings from `qgen` with a published seed.
- **Answers.** At SF1 with the validation parameters, the TPC answer set (Appendix C, "available in machine-readable format only"; verified), compared under Clause 2.1.3.5: single values and counts exact, ratios within 1%, sums within 100, averages within 1% (verified). At SF10 and for the `qgen` bindings, the reference result of PostgreSQL and DuckDB under the same precision rule (not used in run 26.12.1, which is SF1 with the validation parameters).
- **What changes from 2026.** The 2026 document analytics ran Q1, Q6, and three join-free queries of ours, chosen because ArcadeDB's SQL had no ad hoc join (shortfall 1 of [Neutrality](query-selection.md#where-todays-mmdbbench-falls-short)). Here all 22 run. An engine whose language cannot join records `cannot express` with the text tried, or answers through rewrite R1.

## Relational transactions: TPC-C 5.11.0

- **Transactions.** New-Order, Payment, Order-Status, Delivery, Stock-Level, in the minimum mix of Clause 5.2.3: Payment 43%, Order-Status, Delivery, and Stock-Level 4% each, New-Order the rest (verified).
- **Data.** The Clause 4.2 schema and cardinalities per warehouse (for example 30,000 customers, 100,000 stock rows; ITEM fixed at 100,000; verified). *Proposed*: 10 warehouses (small) and 100 (large). The data is generated by our own seeded generator, written from the specification: it is ours, not TPC-certified and not BenchBase. The seed and the SHA-256 of every output file are published in the manifest (`datasets/manifest.json`), and the data is never re-hosted.
- **Deviations.** No keying or think times (Clause 5.2.5 makes them mandatory for a TPC result; verified), one serial client, no terminal emulation, no tpmC. Every table names these.
- **Answers.** TPC-C has no answer set (verified: correctness is by consistency conditions and ACID tests). The twelve consistency conditions of Clause 3.3.2 are the integrity check of the generated data and are checked again after every cell; a cell that fails one is `wrong`.
- **Source.** Our own generator and our own transaction driver, both written from the specification (decided 2026-12-05, [Decisions](decisions.md)). BenchBase is not used: its loader stamps four columns with `System.currentTimeMillis()` and its loader threads share a static `RandomGenerator(0)`, so it cannot give a published checksum without a patch, and a patched copy is no longer unmodified. The driver (parameter streams, the mix, the run constant C_RUN) lives in `experiments/table_lanes`, and the load constant C_LOAD is recorded in the manifest.

## Key-value: YCSB 0.17.0

- **Workloads.** A to F at tag `0.17.0` (commit `4b19340`; verified), with their mixes and distributions unchanged: A read 0.5 update 0.5; B read 0.95 update 0.05; C read 1; D read 0.95 insert 0.05, `latest`; E scan 0.95 insert 0.05, `maxscanlength=100`, uniform scan length; F read 0.5 read-modify-write 0.5; all others `zipfian` (verified in `workloads/workloada` to `workloadf`).
- **Records.** The CoreWorkload defaults: 10 fields of 100 bytes, constant length (verified, `CoreWorkload.java` lines 89 and 116).
- **Size.** The workload files set `recordcount=1000` and `operationcount=1000` (verified), which YCSB treats as parameters. *Proposed*: 1,000,000 records (small) and 10,000,000 (large), 1,000,000 operations per workload at both, load once, workloads in the order A, B, C, F, D, E (the order the YCSB wiki gives, so that D and E's inserts come last; claim, to be read before freeze).
- **Answers.** `dataintegrity=true`, which checks every returned field against the generator's template (verified, `CoreWorkload.java` lines 175 to 180; it requires constant field length, which the defaults give).

## Graph transactions: LDBC SNB Interactive v1

- **Operations.** The 14 complex reads, 7 short reads and 8 inserts of Interactive v1: IC1 to IC14, IS1 to IS7, INS1 to INS8, as defined in the [specification](https://arxiv.org/abs/2001.02299) version 2.2.4, chapters 6 and 7 (verified in [Choosing representative queries](query-selection.md#graph)). Interactive v1 has no deletes.
- **Data and parameters.** SF1 (small) and SF10 (large), from the pre-generated Interactive v1 data sets with their published update streams and published substitution parameters (decided 2026-12-05, [Decisions](decisions.md)). Interactive v2 is not used: its substitution parameters are not published pre-generated (they need `paramgen` from the v2 driver), and its own README says audited runs are currently possible only with Interactive v1.x. No parameter generator is built. We use the published files and never regenerate with another seed.
- **Answers.** Two independent implementations (the Cypher and PostgreSQL references, as in the rule above) are cross-checked at SF1 and SF10 before any timed run. This is the design; run 26.12.1 computes the answers with a Python program ([decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)). Their checksum is published before the runs, and the file with the release. The Interactive v1 validation parameters are downloaded with the other files ([Reproduce the next run's data](reproduce-next.md)).
- **Mix.** Not run as a mix (rule 4). The v1 frequencies of the specification are printed beside the table so a reader can weight it. The council's audit page lists audited v1 results (verified on 2026-11-30).

## Graph analytics: LDBC SNB BI and LSQB

**SNB BI** ([`ldbc_snb_bi`](https://github.com/ldbc/ldbc_snb_bi), release v1.0.3.1, main `47dd38b`; verified):

- **Queries.** BI1 to BI20 in the 28 variants the power test runs ("28 x 30 = 840" reads, spec 9.5.2), and the daily insert and delete batches (spec chapter 8; verified).
- **Data and parameters.** The pre-generated SF1 and SF10 data sets and the published parameter file (`ldbc-snb-bi-parameters-sf1-to-sf30000.zip`), 30 bindings per variant as the spec's power test uses (verified).
- **Run.** As the power test: one batch of writes, then every variant with its 30 bindings, serially. No throughput test.
- **Answers.** At SF10 the published validation file generated with Umbra (verified). At SF1 the repository's cross-validation between its Neo4j and Umbra implementations, run before the timed runs. This is the design; where the answers of run 26.12.1 come from is in [the decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24).

**LSQB** ([`lsqb`](https://github.com/ldbc/lsqb) at `3e455f6`, 2026-10-14; verified):

- **Queries.** Q1 to Q9, LSQB's canonical Cypher and SQL texts unchanged (only the alias may differ).
- **Answers.** `expected-output/expected-output.csv`, which holds the count per query for SF 0.1 to 1000 (verified; for example SF1 Q1 221,636,419 and SF10 Q1 3,113,376,721).
- **What changes from 2026.** Q6 and Q9 were excluded at the full SF1 network in 2026 (shortfall 2). Here they run at both sizes and show `>cap` where they do not finish.

## Dense vectors

**ANN-Benchmarks** ([`ann-benchmarks`](https://github.com/erikbern/ann-benchmarks) main `2e081ad`; verified):

- `sift-128-euclidean` (small): 1,000,000 train, 10,000 test, 128 dimensions.
- `deep-image-96-angular` (large): 9,990,000 train, 10,000 test, 96 dimensions, a 10M subset of Deep1B.
- Both ship the top-100 neighbours; we score recall@10 on all 10,000 test queries.

**Big-ANN 2023 tracks** ([`big-ann-benchmarks`](https://github.com/harsha-simhadri/big-ann-benchmarks) main `ec58203`, 2026-10-30; verified in `benchmark/datasets.py` and `neurips23/README.md`):

| Track | Dataset | Size | Queries | Size slot |
|---|---|---|---|---|
| Filtered | `yfcc-10M` (CLIP, 192 dimensions, uint8, one or two tags per query from 200,386) | 10M | 100,000 | large only: the track defines no subset |
| Out of distribution | `text2image-10M` (200 dimensions, inner product) | 10M | 100,000 | large; `text2image-1M` small only if its ground truth is published (not read) |
| Streaming | `simple_runbook.yaml` on `msturing-1M` (small), `final_runbook.yaml` on `msturing-30M-clustered` (large) | per runbook | per dataset | both |

Recall is the track's own: k = 10 (`default_count()`), with distance ties counted within 1e-6 (`compute_recall_with_distance_ties`; verified). The streaming track's average over checkpoints was not located in the code and must be read before freeze.

## Sparse vectors: Big-ANN 2023 sparse

- `sparse-1M` (small) and `sparse-full`, 8,841,823 documents (large): MS MARCO passages encoded with SPLADE, inner product (verified in `SparseDataset`).
- **All 6,980 dev queries** (verified, `nq = 6980`). The 2026 lane ran 1,000 of them (`SCALE_QUERIES` in `experiments/bigann_sparse.py`; verified), which this draft changes to the whole set.
- Ground truth: the track's `.dev.gt` files, k = 10 (the loader asserts `k <= 10`; the stored width was not read).

## Full text: BEIR

- **Datasets.** Every BEIR dataset that is publicly downloadable: 14 of the 18 zero-shot datasets and MS MARCO (verified in the [README](https://github.com/beir-cellar/beir) and the [paper](https://arxiv.org/abs/2104.08663), Table 1). BioASQ, Signal-1M, TREC-NEWS, and Robust04 are not public and are out.
- **Sizes**, by one fixed rule (*proposed*): corpus under 1,000,000 documents is small, otherwise large.

| Small (corpus) | Large (corpus) |
|---|---|
| NFCorpus 3,633; SciFact 5,183; ArguAna 8,674; SCIDOCS 25,657; FiQA-2018 57,638; TREC-COVID 171,332; Touché-2020 382,545; CQADupStack 457,199; Quora 522,931 | NQ 2,681,468; DBPedia 4,635,922; HotpotQA 5,233,329; FEVER 5,416,568; Climate-FEVER 5,416,593; MS MARCO 8,841,823 |

- **Queries.** Every test query of each dataset (MS MARCO: the 6,980 dev queries), top 10, BM25 in each engine's documented full-text facility, title and text indexed as the engine's documentation describes for multi-field documents.
- **Answers.** BEIR's qrels give relevance, not a single right list, and BM25 differs by analyzer. Two checks: (1) a match check, exact: every returned id contains at least one query term after the engine's declared analyzer; (2) nDCG@10 against the qrels, printed beside the latency. BEIR's own BM25 figures (Anserini, k1 = 0.9, b = 0.4; verified in the paper) are printed as context, never as a threshold.

## Time series: TSBS

- **Use cases and queries.** `devops` with its 15 query types (`single-groupby-1-1-1`, `single-groupby-1-1-12`, `single-groupby-1-8-1`, `single-groupby-5-1-1`, `single-groupby-5-1-12`, `single-groupby-5-8-1`, `cpu-max-all-1`, `cpu-max-all-8`, `double-groupby-1`, `double-groupby-5`, `double-groupby-all`, `high-cpu-all`, `high-cpu-1`, `lastpoint`, `groupby-orderby-limit`) and `iot` with its 13 (`last-loc`, `single-last-loc`, `low-fuel`, `high-load`, `stationary-trucks`, `long-driving-sessions`, `long-daily-sessions`, `avg-vs-projected-fuel-consumption`, `avg-daily-driving-duration`, `avg-daily-driving-session`, `avg-load`, `daily-activity`, `breakdown-frequency`). Verified in the README's Appendix I and `cmd/tsbs_generate_queries` at master `c08b6b9` (2026-11-17); the `iot` registry has `single-last-loc`, which the README table omits.
- **Data.** The generator's defaults: one day from 2016-01-01T00:00:00Z at a 10 s interval (verified, `generator.go`). *Proposed*: `--scale` 100 (small) and 1,000 (large), and `--seed 123` for data and queries (seed 0 means the current time, so a seed must be stated; verified).
- **Answers.** TSBS has none; its `-print-responses` flag exists "so that you can compare across databases that the results are the same" (verified, README). The design was PostgreSQL's and DuckDB's agreed output on the generated queries; run 26.12.1 computes the reference with a Python program and checks SQLite and DuckDB against it. Both use LDBC's tolerance (counts exact, sums and averages to eight significant digits).
- **What changes from 2026.** The 2026 lane ran six operations, three of them adapted and one ours, on one fixed host and window. Here all 28 types run with TSBS's own random hosts and windows from the stated seed.

## Cross-model

No suite exists. Memory benchmarks (LoCoMo, LongMemEval, MemoryAgentBench) score answers with an LLM judge and report no database operation (see [Memory frameworks](query-selection.md#memory-frameworks-as-a-source)). So the candidates come from what memory frameworks issue to their stores, read from their code.

### The rule

- **S1. Frameworks and pins.** mem0 v2.2.1 (`94c3fe9`), Graphiti v0.32.1 (`b22ae9e`), Letta 0.16.8 (`1131535`), Cognee v1.6.11 (`c78a56f`): the latest release tag of each on 2026-11-30. LangMem has no tag, so its main commit of 2026-11-16 (`4beb9c3`); its newest PyPI release, 0.0.30, is from 2025-10-27 (verified). Re-derived for every protocol version, never between runs.
- **S2. Files.** The modules behind each framework's public add and search calls and the store adapters they reach, listed in the script (`FILES`). Reading is text only: nothing is imported, installed, or run.
- **S3. Classes.** Each store call is mapped by a fixed pattern table (`PATTERNS`) to one or more engine-neutral classes: `vec_topk`, `fts`, `graph_expand`, `graph_project`, `scan`, `get`, `insert`, `upsert`, `update`, `delete` (store classes), or `fusion_app`, `rerank_app`, `bm25_app` (computed in the application), or `other` (a raw query whose text the script does not parse).
- **S4. Single-model candidates.** A store class is a candidate when at least two of the five frameworks issue it (`--min-frameworks 2`). Presence counts, not call sites, so that duplicated code (mem0's sync and async classes) does not weigh twice.
- **S5. Cross-model candidates.** Classes are grouped by model (vector, text, graph, record, write). A pair of models is a candidate when, in at least two frameworks, one call of some function issues both: its own call sites plus, transitively, those of the functions it calls in the files read.
- **S6. Order.** By the number of frameworks (descending), then call sites (descending), then the class id. A smaller budget takes a prefix.
- **S7. Parameters** from the frameworks' own defaults, read in the code (below), taking the median where several set one.

The threshold of S4 and S5 was set after the earlier reading for [Choosing representative queries](query-selection.md#memory-frameworks-as-a-source) had shown that only Graphiti and Cognee expand a graph, so it is not blind. At three of five, `graph_expand`, `scan`, and every graph pair drop out (the script prints that list with `--min-frameworks 3`). Decided on 2026-11-30: the threshold stays at two of five.

### The count

The script is [`count_memory_ops.py`](preregistration/count_memory_ops.py). It writes [`memory-ops.tsv`](preregistration/memory-ops.tsv) (every call site with its line) and [`memory-ops-functions.tsv`](preregistration/memory-ops-functions.tsv) (the classes one call of each function issues). The tables below are its Markdown output, checked against this page by `--check`:

```sh
cd docs/preregistration
uv run --no-project python -I count_memory_ops.py --cache /path/to/cache \
  --tsv memory-ops.tsv --functions-tsv memory-ops-functions.tsv --check ../preregistration-draft.md
```

<!-- memory-ops:start -->

| Class | Kind | mem0 | Graphiti | Letta | LangMem | Cognee | Frameworks |
|---|---|---|---|---|---|---|---|
| `vec_topk` | store, vector | 5 | 8 | 9 | 7 | 3 | 5 |
| `fts` | store, text | 1 | 9 | 3 | 0 | 0 | 3 |
| `graph_expand` | store, graph | 0 | 10 | 0 | 0 | 1 | 2 |
| `graph_project` | store, graph | 0 | 0 | 0 | 0 | 2 | 1 |
| `scan` | store, record | 7 | 4 | 0 | 0 | 0 | 2 |
| `get` | store, record | 4 | 20 | 5 | 2 | 0 | 4 |
| `insert` | store, write | 14 | 0 | 9 | 0 | 10 | 3 |
| `upsert` | store, write | 0 | 16 | 4 | 7 | 0 | 3 |
| `update` | store, write | 4 | 5 | 15 | 0 | 5 | 4 |
| `delete` | store, write | 2 | 3 | 9 | 5 | 0 | 4 |
| `fusion_app` | app, - | 2 | 10 | 0 | 0 | 0 | 2 |
| `rerank_app` | app, - | 1 | 12 | 0 | 0 | 0 | 2 |
| `bm25_app` | app, - | 0 | 0 | 0 | 0 | 1 | 1 |
| `other` | other, - | 0 | 40 | 101 | 0 | 2 | 3 |

Single-model candidates (store classes issued by at least 2 of 5 frameworks), in rule order:

1. `vec_topk`: 5 frameworks (mem0, Graphiti, Letta, LangMem, Cognee), 32 call sites
2. `get`: 4 frameworks (mem0, Graphiti, Letta, LangMem), 31 call sites
3. `update`: 4 frameworks (mem0, Graphiti, Letta, Cognee), 29 call sites
4. `delete`: 4 frameworks (mem0, Graphiti, Letta, LangMem), 19 call sites
5. `insert`: 3 frameworks (mem0, Letta, Cognee), 33 call sites
6. `upsert`: 3 frameworks (Graphiti, Letta, LangMem), 27 call sites
7. `fts`: 3 frameworks (mem0, Graphiti, Letta), 13 call sites
8. `graph_expand`: 2 frameworks (Graphiti, Cognee), 11 call sites
9. `scan`: 2 frameworks (mem0, Graphiti), 11 call sites

Cross-model candidates (two models issued in one function by at least 2 frameworks), in rule order:

1. record + write: 3 frameworks (functions: mem0 10, Graphiti 9, Letta 3)
2. text + vector: 3 frameworks (functions: mem0 2, Graphiti 14, Letta 4)
3. vector + write: 3 frameworks (functions: mem0 6, Graphiti 6, LangMem 3)
4. record + vector: 3 frameworks (functions: mem0 6, Graphiti 6, Letta 1)
5. graph + vector: 2 frameworks (functions: Graphiti 12, Cognee 2)
6. graph + write: 2 frameworks (functions: Graphiti 7, Cognee 3)
7. record + text: 2 frameworks (functions: Graphiti 6, Letta 1)

Store classes below the threshold: `graph_project`.

<!-- memory-ops:end -->

What the counts show (verified in the files at the pins, line numbers in the TSV):

- Every framework issues a vector top-k, and every one scopes it to a tenant: mem0 by `user_id`, `agent_id`, or `run_id`; Graphiti by `group_ids`; Letta by agent; LangMem by namespace. Cognee keeps one database per dataset (inference from its `*DatasetDatabaseHandler` adapters).
- BM25 in the store, fused with the vector search, is issued by three: mem0 (`vector_store.keyword_search` beside `vector_store.search`, both at depth `max(4 x limit, 60)`, fused in `score_and_rank`), Graphiti (full-text and cosine per search, fused by RRF, its default reranker), and Letta (Turbopuffer's `search_mode="hybrid"` when enabled). Cognee's BM25 retriever scores chunks in Python (`BM25ChunksRetriever`), so it is application-side.
- A graph expansion is issued by two: Graphiti (`edge_bfs_search` and `node_bfs_search`, `MAX_SEARCH_DEPTH = 3`) and Cognee (`project_neighborhood_from_db` when `neighborhood_depth` is set; by default it projects the graph, `graph_project`). mem0 v2.2.1 has no graph store calls: graph memory left its open-source package.
- Writes read first: mem0's `add` searches the top 10 existing memories and the last 10 messages before it inserts; Graphiti resolves extracted nodes and edges by search before it upserts and invalidates old edges (`expired_at`, `invalid_at`); LangMem's extraction searches its namespace before `put`.

### The candidates, as queries

The seven cross-model candidates become seven queries, named by their class, each one query specification in LDBC's style (prose definition, parameters, result schema, total order, tolerance). The single-model store classes counted above are the building blocks of these calls and are not timed on their own. The list, in rule order, with parameters from S7:

| From candidate | Query | Parameters (source) |
|---|---|---|
| record + write | read-before-write turn: read memories by id (a batch of 10), then the turn's writes, in one transaction: a batch insert of the turn's new memories and a history row, and an update of one memory's text and vector and of one edge's validity time | batch of 10 ids; batch per turn as generated; Graphiti's `expired_at` and `invalid_at` |
| text + vector | fused search: a vector top-k and a BM25 top-k at depth 60, fused by RRF, top 10 | k = 10: median of mem0 20, Graphiti 10, LangMem 10, Cognee 5; depth 60 (mem0's `max(4 x 10, 60)`, the only framework that fixes one); RRF k = 60 (*proposed*; to be read from Graphiti's `rrf` before freeze) |
| vector + write | search-before-write: a vector top-k against existing memories, then a batch insert or an update | mem0 `add`, LangMem extraction |
| record + vector | vector search joined to record reads (history, messages) | |
| graph + vector | vector seeds, then the neighbourhood of the seeds, 1, 2, and 3 hops | 10 seeds (Cognee), depth up to 3 (Graphiti) |
| graph + write | write a turn's nodes and edges with their vectors in one transaction | Cognee `add_data_points`, Graphiti bulk |
| record + text | BM25 search joined to record reads | |

Fusion and reranking run in the framework, so the text and vector query times the two store reads and leaves the fusion to the client, the same for every engine. An engine that can fuse in one call may do so under rewrite R7.

**Data.** The data of the cross-model queries is the corpus of the cross-model lane ([the design](next-design.md#310-cross-model-lane)).

**Answers.** Exact: brute-force top-k for the vector step of the text and vector, vector and write, and graph and vector queries, and set equality for the hop of the graph and vector query. The answer checks of the other queries are not written yet. They must be before freeze, because under rule 1 no cell counts as answered without one.

## Caps, budgets, and recall targets

Under N5, no threshold refers to one engine.

- **C1. Cell cap**, fixed per size and equal for every engine (*proposed*: 7,200 s small, 21,600 s large; the 2026 `small` and `medium` tier caps, `runner.TIMEOUT_BY_SCALE`, verified). A cell over the cap is `>cap`. The 2026 cap rule's reference to "the slowest ArcadeDB arm's median" (PROTOCOL.md section 2, shortfall 3) is dropped.
- **C2. Query budget**: three times the median over all engines' median latency for that query and size, from the first repetition, times the iteration count (K x W of [T4](#what-a-cell-measures); *added 2026-12-01, from the review on #118*, which found the count defined nowhere), the 2026 budget rule (PROTOCOL.md section 2, `derive_budgets.py`). A budget whose engines are fewer than half the roster is withheld and replaced by a fixed 600 s (*proposed*).
- **C3. Censoring by size** applies to every engine alike: an engine over the cap at the small size of a query is shown censored at the large size without running. This holds only where the large size is the same data at a larger scale, not where the two sizes are different datasets or runbooks (ANN-Benchmarks, BEIR, the streaming track).
- **C4. Recall target**: recall@10 of at least 0.95 on every vector query (dense, filtered, OOD, streaming, sparse, and the cross-model queries with a vector step), except where a track defines its own threshold, which is then used (to be read for each Big-ANN track before freeze). Each engine's search breadth is calibrated to the target on held-out queries from a published seed, inside its own cell. A row more than 0.02 below the target is `not reached`, printed with its best recall. `not reached` is not among the seven outcomes of rule 5, and a row between 0.93 and 0.95 is below the stated target but printed with its time: both are open decision 11.
- **C5. Repetitions**: 3 valid repetitions per cell in the one parallel pass, 5 when a cell's first 3 spread by more than 5 percent (the spread is the largest over the smallest, minus 1, of the run's figure: the one value per run the queue records, the run index the lane's analysis uses) (decided 2026-12-14, [docs/decisions.md](decisions.md); it replaces the n = 5 of #118, 2026-12-02, after the 26.12.1 passes showed 3 runs give the 5-run figure for most cells). The 2026-11 pass used n = 3 solo, as decided on #118 on 2026-11-21 and 2026-11-23, and its rows keep it. The same rule holds at the large size, which runs in the same parallel pass as the small size; there the small size runs in whole rounds while the large cells run, at least 3 and the same number for every small cell, and each table prints the n of its size (decided 2026-12-21, [docs/decisions.md](decisions.md)). The decision of 2026-11-23 also sets canary cells at the start, the middle, and the end of the pass as drift control. Which cells they are, and the drift that invalidates a pass, are not written yet.

On C4: the 2026-11 `e2` target is already a fixed 0.95 ("SUPERSEDED 2026-10-25" in `experiments/e2_hybrid.py`; verified). What still refers to one engine is the search breadth, shortfall 4 of [Choosing representative queries](query-selection.md#where-todays-mmdbbench-falls-short): every graph-index arm searches at the `ef` where ArcadeDB embedded reaches 0.95. C4 calibrates each engine's own breadth instead.

## Rewrite rules

A rewrite is allowed only from this list, for every engine, and the cell carries the rule's id (N4).

| Id | Rule | Source |
|---|---|---|
| R0 | the suite's own allowed changes: TPC-H's minor query modifications (Clause 2.2.3.3, items a to q, for example date syntax, aliases, outer-join syntax) and approved variants (Appendix B: Q8, Q12, Q13, Q14, Q15); LDBC's "any language" with the specification as contract | TPC-H 3.0.1, LDBC spec 2.2.4 (verified) |
| R1 | a join written with the language's documented join construct (`$lookup`, an AQL `FOR ... FILTER`, a SurrealQL subquery) | the method |
| R2 | an undirected pattern as the union of both directions | the method |
| R3 | relationship isomorphism as vertex inequality in a simple graph | the method |
| R4 | LIMIT with ties resolved by the specification's total order | the method |
| R5 | date arithmetic through the documented function | the method |
| R6 | parameter binding and literal syntax of the engine's driver | *proposed* |
| R7 | a client-side computation the specification places in the application (rank fusion, reranking) done by the engine in one call, when its result equals the client's | *proposed* |

A rewrite not on the list makes the cell `cannot express`, with the text tried. Rules are added only between protocol versions.

## Engines we maintain

*Added 2026-12-01, from [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) (threat 7).* We maintain the Python bindings of ArcadeDB and a fork of its engine (every ArcadeDB arm counts here), and HumemDB, which is developed after the query list was fixed and with the list in view. *Added 2026-12-18 ([#788](https://github.com/humemai/mmdbbench/issues/788)): the database list of the next timed pass has 4 multi-model databases, ArcadeDB and HumemDB among them, and nine reference databases (see [the next design, 6.1](next-design.md#61-roster-per-lane)). The maintainer works on ArcadeDB and maintains HumemDB, and both are on the list for that reason; E1 to E5 apply to them as before.* This section does not reopen N7: the page carries no conflict-of-interest statement. *Changed 2026-12-18 ([#788](https://github.com/humemai/mmdbbench/issues/788)): the page does state who works on ArcadeDB and maintains HumemDB ([Methodology](methodology.md#who-makes-this)).* Procedure carries the interest instead, the same for every engine, so that it is written before any run what is published when our engines lose ([B1](#when-two-cells-differ) says what losing is).

- **E1. One way to set up every engine.** The author sets up every engine from its public documentation and, where that says nothing, from public answers of its developers or from its source code, and before its first timed run the whole setup is published in this repository: schema, indexes, query texts with their rewrite ids, client, and settings, with the reason for each setting that differs from the default. The same holds for ArcadeDB and HumemDB. Why: a reader can then check every setup, ours like any other. *Changed 2026-12-24 ([#794](https://github.com/humemai/mmdbbench/issues/794)), before any timed row: this was a review issue per engine.*
- **E2. No extra time for our own engines.** A failing cell (`err`, `wrong`, `>cap`, `OOM`) is published as it stands, for every engine, ours included. A fault of the harness or an error in a setup, found by us or reported by a reader, is corrected and the cell is rerun on the same release, by the same rule for every engine; the change is logged with the earlier result and the reason in the [changelog](changelog.md), and the earlier rows stay in the archive; an engine fix counts only as a new release (E3). Why: we would otherwise have more time to fix our own engines than anyone else has. *Changed 2026-12-24 ([#794](https://github.com/humemai/mmdbbench/issues/794)), before any timed row: this was a fix window of 30 days for every engine.*
- **E3. Tagged releases only.** Every engine runs a tagged public release, its version read back into every row (PROTOCOL.md section 6). No dev build, snapshot, or commit pin is run: for this instrument this drops the admission of a commit-pinned dev build in PROTOCOL.md section 1. A new release, ours included, reruns every cell of that engine, because a table holds one release line per engine (PROTOCOL.md section 1); the old rows stay in the archive. Why: a build only we can install is one a reader cannot rerun.
- **E4. No withdrawal.** Once a row has run, it is never withdrawn, from the instrument or from a lane. Why: withdrawing a row after seeing its number is selection.
- **E5. Rows published whatever they show.** Every row is published at the first landing after its pass, on the releases that the pass ran, with its outcome, `n/e`, `err`, `wrong`, and `>cap` included. Why: this fixes in advance what is published when HumemDB or ArcadeDB loses.

## When two cells differ

*Added 2026-12-01, from [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) (threat 8).* With n = 3 (the 2026-11 pass, exactly 3 repetitions; the next run has 3 valid repetitions, 5 when the first 3 spread by more than 5 percent, C5), about 170 query columns, and two sizes, many single best values would be noise. Medians of three carry no rank test (the smallest two-sided Mann-Whitney p at 3 against 3 is 0.1, PROTOCOL.md section 1), so the rule is one a reader can check from the printed ranges.

- **B1. Difference.** Two cells of one column and one class differ only when their ranges over the repetitions of C5 do not overlap and the ratio of their medians, before rounding for print, is at least 1.3. Every cell prints its range beside its value. Why: PROTOCOL.md section 1 already holds back a claim under about 1.3 times at n = 3; this makes that bar a rule for every cell.
- **B2. Ties marked together.** In each column and class, the best cell and every cell that does not differ from it under B1 are marked together. This replaces the single bold best value of the method ([Outcomes per (engine, query)](query-selection.md#outcomes-per-engine-query)), whose other conditions stay: only answered and rewritten cells, and only in a column with no `not run`. A quality score between 0 and 1 (recall, nDCG) is printed and never marked, because nearly every database would tie under a ratio of 1.3. Why: one bold cell among ties claims a lead the data does not show.
- **B3. Prose from the rows.** Every sentence on the page that compares engines is generated by script from the rows under B1; none is typed, and a comparison B1 does not support is not written. This goes further than PROTOCOL.md section 4, which pins typed numbers in prose to a table cell (`page_check.PROSE`). Why: a typed sentence can say more than its table.

## What is out, and why

| Out | Why |
|---|---|
| TPC-DS 4.0.0 (99 queries) | valid result sizes start at 1 TB, SF1 is for qualification only (Clause 3.1.2 and 3.3.4; verified); one relational analytics suite per instrument; a candidate for later |
| TPC-E | not read for this draft; its brokerage transactions need application logic per engine beyond one maintainer's budget (inference) |
| LDBC Graphalytics | algorithms (BFS, PageRank, WCC, CDLP, LCC, SSSP), not queries; last release 2023-04-12 (verified) |
| LDBC FinBench | v0.2 is work in progress (verified in its README); revisit at a release |
| JOB, DSB, Redbench | optimizer stress tests or synthesised workloads, not suites with an answer set per engine family |
| YCSB production mixes (Cao 2020) | no specification or answer set; the owner's decision limits the selection rule to cross-model queries |
| Document-shaped JSON lanes | no suite with a specification and answer set; under #118 the data is table-shaped, and a document store keeps one document per row |
| The 2026 hand-written queries | ours, not a suite; the 2026 rows stay as history and are not compared with the new host's rows (#118, 2026-11-23) |
| Lifecycle and restart | operational measurements, not queries; kept as declared measurements outside this list |
| VIBE, VectorDBBench, BigVectorBench | not read for this draft; VectorDBBench is vendor-sponsored; candidates for modern embedding sizes in a later version |
| The four non-public BEIR datasets | not downloadable |

## Licences and fair use

| Source | Licence | What it requires of us |
|---|---|---|
| TPC-H | TPC EULA 2.2 for the tools (verified) | results "clearly identified as not being comparable to TPC Benchmark Results" (Clause 4.c); "Derived from" before the benchmark name, the disclaimer of Policies 6.20 Clause 8.1.5, every deviation noted, no TPC metric (QphH, tpmC) (verified) |
| TPC-C | the specification only: no TPC tool is used, and the generator and the driver are ours | the same labelling as TPC-H: results "clearly identified as not being comparable to TPC Benchmark Results", "Derived from" before the benchmark name, every deviation noted, no TPC metric (tpmC); the page says the data and driver are ours and not TPC-certified |
| YCSB | Apache-2.0 | attribution |
| LDBC SNB, BI, LSQB | code Apache-2.0, specification CC BY 4.0 (verified); no licence found for the generated data | attribution; the LDBC fair use page suggests "These are not LDBC Benchmark Results" (verified) |
| ANN-Benchmarks | MIT (code); no dataset licence stated (verified) | attribution; flag: SIFT (INRIA TEXMEX) and Deep1B (Yandex) terms not read |
| Big-ANN 2023 | MIT (code); YFCC CLIP and Text2Image CC BY 4.0; MS MARCO "Free NC", SPLADE CC BY-NC-SA; MS Turing "non-commercial research purposes only" (verified on the track page; the README's sparse row says CC BY 4.0 and disagrees) | attribution with the licence named; kept, downloaded from the source, never re-hosted (decided 2026-11-30, below) |
| BEIR | code Apache-2.0; per dataset in the paper's Appendix E (for example SciFact CC BY-NC 2.0, SCIDOCS GPL-3.0, TREC-COVID a licence agreement; verified) | attribution with the licence named; the NC and GPL sets kept, downloaded from the source, never re-hosted (decided 2026-11-30, below) |
| MS MARCO | "non-commercial research purposes only" (verified) | as above |
| TSBS | MIT | attribution |
| mem0, Graphiti, Letta, Cognee; LangMem | Apache-2.0; MIT | none: we read their code and do not redistribute it |

**Non-commercial and GPL data, decided on 2026-11-30.** MS MARCO, MS Turing, SPLADE, SciFact, and SCIDOCS stay in the instrument, because MMDBBench is free public research and sells nothing. Every page that shows results on a dataset credits the dataset and names its licence, and every dataset is downloaded from its source: MMDBBench never re-hosts the data. This includes the ground truth that ships with a dataset (rule 7).

The statement for every page that shows these results (*proposed*): "These workloads are derived from TPC-H, TPC-C, YCSB, LDBC SNB, LSQB, ANN-Benchmarks, Big-ANN, BEIR, and TSBS. They are not comparable to published TPC results, these are not LDBC Benchmark Results, and the deviations from each specification are listed on this page."

## Open decisions

Decisions 1 and 6 were made on 2026-11-30, and each row decided later says so with its date. Each of the others has a recommendation, and all are the owner's to make. Decisions 12 to 21 were added on 2026-12-01 with the review's first three changes, for the choices in them that the review leaves open or that are the owner's.

| # | Decision | Recommendation |
|---|---|---|
| 1 | the threshold of S4 and S5 | **decided 2026-11-30:** two of five |
| 2 | the data of the cross-model queries | the corpus of the cross-model lane, [the Caselaw vectors with the CourtListener citation map](next-design.md#310-cross-model-lane) |
| 3 | the TPC-C implementation | **decided 2026-12-05:** our own seeded generator and driver, written from the specification, with the twelve consistency conditions as the integrity check and a published seed and per-file SHA-256 ([TPC-C](#relational-transactions-tpc-c-5110)) |
| 4 | the sizes marked *proposed* (TPC-C, YCSB, TSBS, BEIR split) | as drafted; fixed in the registration of each lane before its first timed row |
| 5 | the reference implementations where a suite names none | PostgreSQL and DuckDB |
| 6 | the non-commercial and GPL data terms (MS MARCO, MS Turing, SPLADE, SciFact, SCIDOCS) | **decided 2026-11-30:** kept; each dataset and its licence credited on the page, downloaded from the source, never re-hosted ([Licences and fair use](#licences-and-fair-use)) |
| 7 | the filtered and OOD tracks, which have no small size | large size only, not a subset of our own |
| 8 | K bindings per query | 30 everywhere a suite does not fix it |
| 9 | the caps C1 and the fallback budget of C2 | as drafted |
| 10 | when to freeze | **decided 2026-12-24:** before the first timed row of the pass, without waiting for an outside review, as the state of `main` at that time, which the [changelog](changelog.md) names; the release with a DOI follows with the results ([decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)) |
| 11 | how `not reached` and a recall between 0.93 and 0.95 are counted (C4 against rule 5) | `not reached` counts as `over cap`: not answered, never bold; the measured recall is printed beside every vector latency |
| 12 | the client of each served engine (D4; shortfall 5 of the method) | the vendor's documented client for every served engine as the headline, and the same client for the null operation; ArcadeDB's minimal HTTP client of 2026 (PROTOCOL.md section 7) only as context |
| 13 | the ranked arm where an engine has more than one arm in one class (D3: ArcadeDB's native and JVM builds) | the build of the vendor's default install for that form: in-process the `arcadedb` wheel, the native build ("the default install" in PAGE-SPEC.md); served the server image's plain tag, the JVM build (inference from the tags: `-native` is the variant) |
| 14 | warm-up bindings (T3): disjoint from the timed ones, or one pass over the timed bindings themselves as the review proposed | disjoint wherever the suite's generator can make more (TPC-H `qgen`, YCSB, TSBS, the held-out vector and text queries), the timed bindings only where the set is fixed; PROTOCOL.md section 2 already asks for warm queries disjoint from cold ones |
| 15 | the cache state at the start of a cell (T6) | **decided 2026-12-18:** restart after the load and drop only the database's own files from the page cache, proved by `mincore`, for every engine; not the host's cache, because cells run side by side and a host-wide drop would cool the neighbours; no root helper needed |
| 16 | "result out" (T1): the driver's documented fetch path, fully materialized, or conversion to Python built-in types inside the clock for every engine | the documented path, fully materialized, with the plain row-by-row path timed beside it where the two differ, as the 2026 time-series lane does (PROTOCOL.md section 7) |
| 17 | the iteration counts of T4 | as drafted; fixed in the registration of each lane before its first timed row |
| 18 | the length of the fix window (E2) | **dropped 2026-12-24:** there is no fix window |
| 19 | a mark for cells bound by the client (D4) | mark a cell `client-bound` where the engine's null operation is over 20 percent of its latency (the review's threshold) |
| 20 | the settings of the engines we maintain (T8, threat 3): only the defaults of a tagged release, as the review proposed, or the written rules every engine gets | the defaults, plus only the resource fitting every engine of its class gets (a JVM needs a heap size: PROTOCOL.md section 7, category 1); no other override |
| 21 | claims in prose under 2 times (the review: n of 5 or more; under 1.3 times, n of 10 or more with an interval), and whether the paper and the README follow B1 to B3 | keep n = 3 (C5, decided) and make no claim that B1 does not support; the paper and the README follow B1 to B3, so that no summary appears there that the page refuses |

## Still open from the review

*Added 2026-12-01.* [The review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) ranks twelve threats. Threats 1, 2, 3, 7, and 8 are taken above, in part; the rest wait for later, each with its edit in the comment:

- **1, the part not taken:** a sentence on every transactional table that it measures single-stream latency and nothing about concurrency, or one pre-registered run at fixed client counts.
- **4.** Query texts, types, and indexes, all written by us: an index rule per suite, a type map per engine, the source of every text, and a written audit of any outlier cell.
- **5.** No roster rule, and coverage that works as a score: a dated roster rule per data kind; coverage per lane, never summed.
- **6.** Budgets that depend on the roster (C2), and what a censored cell hides: budgets from a pilot on the frozen roster without our arms in the median; a `>budget` cell printed as a lower bound.
- **7, the part not taken:** an outside review of the setup of ArcadeDB and HumemDB (dropped on 2026-12-24, E1); DuckDB is not an independent reference for HumemDB, whose analytics run on it; the harness, texts, configurations, and raw per-execution files ship with the release.
- **8, the part not taken:** open decision 21.
- **9.** One host: engine order inside a repetition shuffled with a published seed, a drift band for the canary cells (C5), kernel and firmware frozen and read back, versions pinned at a stated date, and a line that the large size fits in memory.
- **10.** Answer checks that can pass a wrong answer: each reference checked at SF1 against the suite's answer set, a third implementation in another language family where one exists, and one BM25 analyzer specification for BEIR.
- **11.** The cross-model classes' inputs: a dated rule that picks the five frameworks, coverage with and without the five candidates that exist only at threshold two, and the unparsed `other` share per framework.
- **12.** Data that moves or that a company may not use: source, retrieval date, SHA-256, size, and licence per file; a source that disappears makes its cells `not run`; lanes on non-commercial data marked; engine licences read for clauses on publishing benchmark results.
- **Still inconsistent** (the review's second list): C5 does not name the host and sizes of 2027 (decided: small sizes only until the new host of February 2027, one host for the year); the text and vector query's depth 60 against the mem0 default of 20 for its vector step (which gives 80); YCSB's single load against a reload before workload E (unverified); "two independent implementations" against PROTOCOL.md section 2's caution about engines that share a SQL dialect.

## Not verified in this draft

- The exact SF list of the Interactive v1 update streams, and the expected results of Interactive v1 at SF1 and SF10 (we produce them).
- The stored width of the sparse ground truth, the streaming track's average over checkpoints, and the recall thresholds of each Big-ANN track.
- Whether `text2image-1M` has published ground truth.
- The YCSB workload order (a claim of the YCSB wiki, not read).
- Graphiti's RRF constant.
- The order each suite's specification gives for its queries and writes (T7), to be read per suite before freeze.
- The sizes behind D1, T3, and T8 (10 to 50 times, 2 to 10 times, 10 to 100 times) are the review's estimates from reasoning, not measurements.
- The answer checks of the cross-model queries other than the vector step and the hop, the canary cells, and the drift band of C5 (not written yet).
- The SIFT and Deep1B data terms, and a licence for LDBC's generated data.
- The call graph of S5 is name-based: a function name defined twice merges both bodies, and calls through other objects (`self.store.x`) are matched only by the pattern table, so the per-function classes in the TSV can be wider than one real call. Presence per framework (S4) does not depend on it.

## Appendix: settings per engine

*Added 2026-12-01, from [the review on #118](https://github.com/humemai/mmdbbench/issues/118#issuecomment-7300937562) (threat 3).* One table per engine arm, frozen with this document and read back into every row (T8). The tables are filled for each engine on the frozen roster (the roster rule is threat 5, [still open](#still-open-from-the-review)), starting from the fitted settings PROTOCOL.md section 7 already holds for the engines of 2026. Each table has these fields:

| Field | What it holds |
|---|---|
| Arm and class | the engine, the arm, its deployment class (D1), and whether it is the ranked arm of its class (D3) |
| Release | the tagged release (E3) and how its version is read back (PROTOCOL.md section 6) |
| Client | the client library and its pinned version, and the connection it opens (open decision 12) |
| Null operation | the request D4 times |
| Settings | every setting that differs from the release's default: its name, its value or formula (for example a fraction of the cell's memory cap), its category in PROTOCOL.md section 7, the vendor's documentation (link and quoted sentence), and the row field it is read back into |
| Durability | the setting and value for the `bounded` class and its loss window, the `strict` setting of the check cell, the engine's default for information, and how the settings are read back; or that the engine has no setting, with its own commit behaviour (PROTOCOL.md section 2) |

Host settings are listed once, beside the engine tables: the idle-state hold, the CPU governor and turbo, and the pre-cell temperature gate, as fixed values for the new host at its qualification. They are stored on every row, as the 2026 rows store them (PROTOCOL.md sections 2 and 7). Why: a host setting that differs between two passes is invisible otherwise.
