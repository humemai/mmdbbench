# The next MMDBBench: design

!!! note "Status"
    Design document for the next run of MMDBBench ([#118](https://github.com/humemai/mmdbbench/issues/118), page and run names in [#254](https://github.com/humemai/mmdbbench/issues/254), fairness in [#239](https://github.com/humemai/mmdbbench/issues/239)), written on 2026-12-02. It contains no code and promises no dates. Nothing in it has been timed: the figures about datasets are sizes and counts read from their sources, the document statements of four engines were run for correctness only ([section 6.3](#63-document-lanes-matrix)), and every statement we could not check is marked *to verify before the run* and collected in [section 8.3](#83-to-verify-before-the-run). It does not change the 26.12 run, the `2026-11` instrument, or the results page. The rules of the [pre-registration draft](preregistration-draft.md) stay the detail layer; where the two disagree, this page is the design and the draft is edited before the rules freeze.

## In short

The next MMDBBench groups its lanes by the shape of the data and the kind of workload, not by engine: table OLTP, table OLAP, document OLTP, document OLAP, graph, vector and agent memory, each its own section and never ranked against another. Every lane has a small and a large size built from pinned public datasets with checksums and seeded subsets. Queries are whole standard suites where a suite with a specification and an answer set exists, and a written selection rule where none does. Joins are in, nothing is removed after results are seen, and an engine that cannot run a query gets a cell that says so, with what was tried. Every cell runs twice, solo and in parallel at n=5, and the page shows both side by side with a verdict per cell. Runs are named `YY.MM`. The large sizes wait for the new benchmark host of February 2027.

## 1. What changes and what stays

| | 26.12 (as measured) | next run |
|---|---|---|
| Name on the page | run `26.12`, the `2026-11` instrument | a run named after its month, `YY.MM` (or `YY.MM.N` for a second run in a month); no design versions |
| Data model | documents and graphs from our own generators, SQL analytics on TPC-H-shaped documents | lanes by the shape of the data and the workload: table OLTP and OLAP, document OLTP and OLAP, graph, vector, agent memory |
| Queries | 46 timed operations, of which 19 are ours | whole standard suites; a selection rule only for agent memory and cross-model ([query selection](query-selection.md)) |
| Joins | the three extra document analytics were chosen to need no join | TPC-H's 22 queries run; a join an engine cannot express is a cell that says so |
| Exclusions | LSQB Q6 and Q9 left out at the full SF1 network | the list is fixed before the run; a query nobody finishes stays as a censored column |
| Datasets | synthetic generators plus SIFT and DEEP vectors | pinned public datasets, small and large from the start, seeded subsets with published checksums |
| Repetitions | solo, n=3 | every cell solo and in parallel at n=5, side by side |
| Host | one benchmark host | one new host from February 2027; the large size runs one cell at a time and alone |

What stays:

- The 26.12 run stays exactly as measured. Its table is not rewritten, recomputed, or mixed with the new rows. A run adds rows and never overwrites old ones (#254).
- A different host starts a new table. Rows of the old host stay as history with the old host named and are not compared with the new ones.
- Engines are compared inside a lane and only in the lanes they are built for. In-process and served engines are ranked apart, as in the [deployment classes](preregistration-draft.md#deployment-classes) of the draft.
- Every answer is checked before it is timed, every row carries its engine version and settings, and the raw rows are open.

The next run is not comparable with earlier runs, because the data model changed. The page says so in one sentence under the run's name and starts a new table.

## 2. Lanes by data shape and workload

A lane is a shape of data and a kind of workload, not an engine. Two reasons, decided on #118 on 2026-12-02: no engine is forced into a shape it was not built for, and a lane that mixes shapes could be tuned towards a multi-model engine such as ArcadeDB without anyone noticing, which is what #239 rules out. The cost is more lanes and the same data in two shapes.

There are seven lanes, each its own section of the page, and they are never ranked against each other: table OLTP, table OLAP, document OLTP, document OLAP, graph, vector, and agent memory. OLTP lanes measure point lookups, inserts, updates and small transactions, with concurrent clients, as latency and throughput. OLAP lanes measure scans, aggregates and joins, as time to answer. The two kinds answer different questions, so no table, score or chart combines them. A table lane and a document lane are not shown side by side on one page either.

| Lane | Workload and what is measured | Data (small / large) | Queries from |
|---|---|---|---|
| Table OLTP | point lookups, inserts, updates, small transactions, concurrent clients; latency and throughput | TPC-H tables SF1 / SF10 and TPC-C; OpenAlex flattened to tables | TPC-C, TPC-H refresh functions, logical queries over the OpenAlex tables |
| Table OLAP | scans, aggregates and joins of one to three tables; time to answer | TPC-H SF1 / SF10; OpenAlex flattened to tables | TPC-H Q1 to Q22 whole, logical queries over the OpenAlex tables |
| Document OLTP | read by key, insert, partial update of a nested value, upsert, delete; latency and throughput | OpenAlex works, seeded subset, about 1M / up to about 4M (3M if records average about 12 KB) | D01 to D03 and D08 to D11 |
| Document OLAP | filtered scans, range, nested and array filters, group and aggregate; time to answer | the same OpenAlex subset | D04 to D07, D12 and D13 |
| Graph | multi-hop and pattern queries | LDBC SNB and LSQB at SF1 / SF10 | LDBC SNB Interactive v2 and BI, LSQB, whole |
| Vector | nearest-neighbour search, with and without filters | Caselaw single-vector set (1,536 dimensions) and Cohere Wikipedia (768), 1M, 3M and the published large size | logical vector queries and the shared manifest of [tiervec#338](https://github.com/humemai/tiervec/issues/338) |
| Agent memory | records, vectors, text and a small graph, per tenant | LongMemEval `S` / `M`, 1,536 dimensions | 16 queries read from the code of memory frameworks |

The 26.12 rows already split this way. The `l1tpc` cells carry an `oltp` and an `olap` workload at the sizes `tpch1` and `tpch10`, and the page has separate documents tables (`docs_oltp`, `docs_olap`) and graph tables (`l2`, `l2olap`). The table lanes keep that split and the same two sizes, so a 26.12 row and a new row of the same lane are laid out the same way, even though the runs do not compare. The graph lane keeps its own two tables, Interactive (transactional) and BI with LSQB (analytical).

The table lanes and the document lanes run the same canonical OpenAlex data, produced by one program from the pinned source, in two shapes. Each shape is shown only in its own sections. SQL engines run tables natively and documents as JSON columns. Document engines run documents natively and tables as collections, with `$lookup` or an embedded copy, and the cell names the form. ArcadeDB runs both with its table-like and document types.

**One optional later view.** For the multi-model engines that run both shapes (ArcadeDB, PostgreSQL, SurrealDB, CrateDB), a later view may show "the same engine on the same data as tables and as documents", one engine at a time, to show what the shape does to that engine. It is not a ranking across engines, it is not part of the first run, and nothing in the lanes above depends on it.

**Parked: key-value and full text.** Both were candidates on #118 (comment of 2026-11-22). Neither runs in this design, and no row of either is planned. The reasons, in our reading:

- Full text starts from a small study on the ArcadeDB engine that is not finished. BM25 results depend on the analyzer (stop words alone change posting-list lengths), so one analyzer specification has to be written before engines can be compared. The usage evidence is also the thinnest of all lanes: the only query-log study we found is from 1998.
- Key-value has strong usage evidence (four production traces), but its operations (get, put, delete, short scan) already run as point operations in the OLTP lanes, and YCSB's flat records add no data shape of their own.
- Time series is neither parked nor in this design. The 26.12 rows stay as measured; whether the lane returns is open ([section 8.2](#82-open-questions)).

## 3. The lanes

### 3.0 What every lane shares

**Sizes are bounded by memory, not set to equal bytes across lanes.** Small is a size every engine handles easily, and large is the largest count whose data and indexes fit in 64 GB for every engine. TPC-H SF1 and SF10 and LDBC SF1 and SF10 are about 1 GB and 10 GB. The document lane is bigger in bytes, because OpenAlex works are fat: 1M works is about 6 to 12 GB and 4M works about 24 to 48 GB. The datasets are used as they are, with no field dropped. The vector lane takes the sizes of the published files and not a memory bound: 10,000,000 vectors at 768 dimensions are 30.72 GB of fp32 (10,000,000 x 768 x 4 bytes), and the whole Caselaw single-vector set, 7,414,023 vectors at 1,536 dimensions, is 45.55 GB (7,414,023 x 1,536 x 4 bytes). It is no longer the 58 GB exception, but the 1,536-dimension set with an index may still not fit in 64 GB for every engine; a cell where an engine does not fit says so (the index overhead per engine is not measured). The sizes freeze after one measurement of real record sizes and of the index overhead per engine.

**Evidence tiers.** How often a query occurs in real workloads is known well for some models and not at all for others. Each lane's query table says which kind of evidence stands behind each row, and a row is never presented as a measured share unless it is tier A.

| Tier | Meaning | Where it exists |
|---|---|---|
| A | measured production mix | relational analytics (Redset, Snowflake), key-value, social-graph read and write shares (TAO) |
| B | derived from code | what memory frameworks and their stores issue; framework defaults for vector search |
| C | survey or mention counts | graph user surveys, code-search and question-tag counts |
| D | designed mix | TPC-C, YCSB, TATP, sysbench, LDBC SNB, LSQB, TSBS, VectorDBBench |

A rank is only defensible inside a tier, so we rank per lane by the best tier available and show the others as corroboration. The sources are in [Choosing representative queries](query-selection.md).

**Determinism, for every dataset.**

1. Every source file has its URL, retrieval date, byte size and a SHA-256 that we compute at download. Where the host publishes a hash, we record it beside ours and fail on a mismatch. Cloud storage ETags are not content hashes and are not used as such.
2. Every generator has its name, exact version, full command line and seed. Output files are hashed, plus an order-independent row hash per table, so thread count cannot matter.
3. Every subset is drawn by a stated function of a stable id, not by file order: rank by `SHA-256(seed + id)` and take the lowest K, so nested sizes are prefixes. The id list is published with its checksum, because a seed alone can give a different result in another library version.
4. Every answer set comes from a named tool with a fixed tie-break, is checksummed, and is published before any timed run.
5. A source that can change under us is allowed only as a frozen derived file that we may legally re-host.

Non-commercial data is credited and downloaded from the source, never re-hosted (decided 2026-11-30). The datasets below were chosen so that most of them do not need that exception.

**Published files exactly, our own derivation only where none exists.** Where a benchmark publishes a standard file (data, queries, parameters, answers), we use it exactly as published. We derive our own data only where no such file exists, and every deviation is named in this table and on the page.

| Dataset | What we do to it | Why, and the check |
|---|---|---|
| OpenAlex works (document lanes) | a seeded subset by `SHA-256(seed + id)` rank; records kept as published | new data: no published benchmark file exists to compare with. The id list and file hashes are published |
| OpenAlex flattened to tables (table lanes) | a deterministic mapping from the same subset, by our own flattener | no published flat form exists. A load-time equivalence check ties it to the JSON and fails the build on a mismatch ([3.1](#31-table-oltp)) |
| TPC-H | the official `dbgen`, unmodified, at a pinned version | the specification's own generator; no deviation |
| Caselaw vectors, 1,536 dimensions | the published single-vector set, exactly: the first 1,000,000 base rows with `caselaw_gt_1M` for small, the whole 7,414,023 with `caselaw_gt` for large, the published queries. The 3,000,000 prefix is our own derivation, labelled, with its answers recomputed | published files and published ground truth exactly where they exist (decided on #118, 2026-12-02). No published 3M file exists. The attributes of the source (date, court) are used as they are |
| Cohere Wikipedia vectors, 768 dimensions | the published Big-ANN prefixes, exactly: the first 1,000,000 rows with `wikipedia-1M` and the first 10,000,000 rows with `wikipedia-10M`, and the 5,000 published queries. The 3,000,000 prefix is our own derivation, labelled, with its answers recomputed. Recall is judged by score with a tolerance of about 1e-4, not by id | no 1M or 10M base file is published: the sizes are prefixes of the 35,000,000-row base file. The published answers swap near-tied neighbours between sizes (13 of 5,000 queries differ between the 1M and 10M files, all by score differences of at most 9.5e-6), so an id match would cost recall that no engine can earn. Licence and row order are *to verify before the run* |
| Seeded permutation of the rows (optional extra arm) | the same sizes drawn through one seeded permutation, stored with its checksum, reported apart and labelled | not the headline: it is a dataset that nobody else has measured, and it breaks the prefix property that the published files rely on. It only checks for row-order effects |
| Null handling in the equality rule | absent and `null` are equal in every compared answer ([3.3](#33-document-oltp)) | a rule of comparison, not a change to the data: engines differ in what they store and return, and CrateDB returns explicit nulls |
| Filter attributes at 768 dimensions | synthetic attributes, labelled synthetic | the Cohere files carry no attributes. Caselaw's real attributes are never replaced |
| SIFT1M and the ann-benchmarks `deep-image-96-angular` file (9,990,000 base vectors; it is not Big-ANN's Deep 10M) | exactly as published: all queries (10,000), the rows as shipped with no L2 normalisation in our code (engines are given the angular, that is cosine, metric), and the published ground truth at the published sizes, 1,000,000 and 9,990,000. A smaller subset has no published answers and would be labelled as our derivation | for comparison with ann-benchmarks; no deviation |

**Before a result is published.** For every engine in the benchmark, not only ArcadeDB, a gap (`cannot`, `partial`), a failed statement or an unfavourable figure is shared with that engine's maintainers before the page shows it: the exact statement, the error, the engine version and the harness, sent through their own issue tracker, discussion forum or contact. They may correct a statement or confirm it. Their answer is noted on the page, and a statement that the maintainers show to be a wrong spelling is fixed before publication. All engines get the same tuning rules and the same treatment, which is the fairness rule of [#239](https://github.com/humemai/mmdbbench/issues/239).

**Outcomes.** Each (engine, query) pair ends in one of: answered, rewrite (a different form that returns the same answer, named in the cell), cannot express (the engine's documented language has no form; the cell shows what was tried and links the documentation of the pinned version), error, wrong, over cap, not run. Cells for an engine that lacks a feature are `n/e` with what was tried, never a missing row. Coverage is printed per lane and per deployment class and never summed across lanes. In the document study below, "works", "partial" and "cannot" map to answered, rewrite and cannot express.

**What "cannot run" means** differs by lane only in the reason: no join form in the language or no multi-statement transaction (table OLAP and OLTP), no way to update inside a nested value or to index a nested path (document OLTP and OLAP), a query that nobody finishes within the cap (graph, shown as `>cap`), a recall target that is not reached (vector, printed with the best recall), and no store-level call for an operation (memory). The lane sections say which applies.

### 3.1 Table OLTP

**Data.** One canonical dataset in table shape, shared with [3.2](#32-table-olap).

| | TPC-H 3.0.1 | OpenAlex flattened to tables |
|---|---|---|
| Source | specification and tools from the TPC; the data is generated, never downloaded | one seeded subset of the OpenAlex works snapshot (the same subset as the document lanes, [3.3](#33-document-oltp)) |
| Licence | the TPC EULA allows research use if results are "clearly identified as not being comparable to TPC Benchmark Results"; every TPC-H table says so | CC0 1.0 |
| Small / large | SF1 (8,661,245 rows across the eight tables, from Table 3 of the specification) / SF10 (about 86.6 million rows, about 10 GB, *to verify before the run*) | about 1M works / up to about 4M works (3M if records average about 12 KB) |
| Seed and checksums | the official TPC `dbgen` at a pinned version, with its command line; SHA-256 of the output files and order-independent row hashes per table | the same ranked subset as the document lanes; SHA-256 of every output file |
| Tables | the eight TPC-H tables | `works`, `work_authorships`, `work_topics`, `work_locations`, and the derived `institutions` and `topics` (a proposal) |

We use the official `dbgen` and not a reimplementation: a faster reimplementation exists but we could not check its claim of byte-identical output, and the documentation of another generator reportedly notes small differences from the specification (*to verify before the run*). A one to three table join on the OpenAlex tables is works, authorships and institutions.

The flattener is our own, written to a specification in the manifest and hashed. The OpenAlex project publishes example flatten scripts without a licence statement we could find, so we do not use them. An equivalence check runs at load and fails the build on a mismatch: the row count of each table equals the number of corresponding array elements summed over the documents, the sums of `cited_by_count` agree, and an order-independent hash of (work id, authorship position, author id) computed from the JSON equals the one computed from the table. It ties the two shapes to one canonical dataset; it does not compare lanes.

**Queries.** Transactions follow TPC-C as in the [draft](preregistration-draft.md#relational-transactions-tpc-c-5110) (New-Order, Payment, Order-Status, Delivery, Stock-Level), plus the TPC-H refresh functions RF1 (insert) and RF2 (delete). The 26.12 `oltp` cells run six operations on the TPC-H tables (new-order, payment, insert, read, update, delete), and the same operation classes continue. On the OpenAlex tables, four logical queries: point lookup by id, update one authorship row, insert into `work_topics`, and delete an entity from all tables in one transaction.

| # | Logical query | Evidence | Tier |
|---|---|---|---|
| 1 | point read by primary key | TATP, BenchBase and sysbench mixes; no production share | D |
| 2 | insert, single row and batch | Redset: `INSERT` 19.5%, `COPY` 7.4% | A |
| 3 | single-row update by key | TPC-C Payment (at least 43% of its mix), TATP `UpdateLocation` 14% | D |
| 4 | delete by key or predicate | Redset: `DELETE` 6.6% | A |
| 5 | multi-statement read-modify-write transaction | TPC-C (all five types); TAO write transactions are 0.0162% of its trace | D (existence), A (rare by share) |

Evidence: tier A (measured production mix) for rows 2 and 4; tier D (designed mix) for rows 1, 3 and 5. No production mix per statement type exists for OLTP.

**Clients.** An OLTP lane reports latency and throughput at fixed client counts, registered before the run. The draft's rule 4 (one serial client per cell) is changed accordingly before the rules freeze ([8.2](#82-open-questions)). Served and in-process engines stay in separate deployment classes.

**Who runs what.** SQL engines run the SQL text of the suite; document and multi-model engines run their own form, named in the cell (roster and forms in [section 6](#6-engines-and-how-each-is-queried)). **Answers.** TPC-C has no answer set, so after every cell the twelve consistency conditions of its Clause 3.3.2 are checked, and a cell that fails one is `wrong`. Writes on the OpenAlex tables are compared by state: the touched rows are read back and compared. **Cannot run.** An engine without multi-statement transactions gets `cannot express` for the transaction row, with the documentation of the pinned version.

### 3.2 Table OLAP

**Data.** The same TPC-H and OpenAlex tables as [3.1](#31-table-oltp), at the same small and large sizes.

**Queries.** TPC-H runs whole: Q1 to Q22, with the validation parameters at SF1 and `qgen` bindings under a published seed. On the OpenAlex tables, three logical queries: a filtered scan on `publication_year` and `type`, an aggregate by topic (`GROUP BY` on `primary_topic_id`), and a join of works, authorships and institutions with an aggregate. The 2026 documents analytics avoided joins because ArcadeDB's SQL has no ad hoc join; here they are in. The ranked classes say which TPC-H queries a reader should look at first (few joins first; Q2, Q9 and Q21 are the expensive tail).

| # | Logical query | Evidence | Tier |
|---|---|---|---|
| 1 | filtered scan, aggregate with `GROUP BY` and `ORDER BY`, over one table or one or two joins | Snowflake: `GROUP BY` 55%, `ORDER BY` 54%, join 46% (34% of joins have one or two); Redset: 0.48 hash joins per query | A |
| 2 | top-N: `ORDER BY ... LIMIT`, range scan | Snowflake: `ORDER BY` 54%, `LIMIT` 25% | A |
| 3 | aggregate over a range: `SUM`, `COUNT`, `DISTINCT` | sysbench `sum_ranges` and `distinct_ranges` | D |
| 4 | common table expression and window function | Snowflake: CTE 25%, window 11% | A |
| 5 | outer join and text-key join | Snowflake: outer joins 37% of joins, text join keys 46% | A |
| 6 | exact repeat of an earlier statement | Redset: in half of the clusters 80% of queries are exact repeats | A |
| 7 | join-heavy tail (TPC-H Q5 and Q9 style, 3 to 8 joins) | Redset: under 0.1% of queries run over an hour yet use about 25% of resources | A (cost), weak for count |

Evidence: tier A (measured production mix, relational analytics) for rows 1, 2 and 4 to 7; tier D (designed mix) for row 3. A repeated-parameter case for TPC-H Q1 and Q6 is a proposal for row 6, not a decision.

**Who runs what.** As in [3.1](#31-table-oltp). **Answers.** At SF1 with validation parameters, the TPC answer set under the specification's precision rule (counts exact, ratios within 1%). At SF10 and for the other bindings, the agreed result of two independent implementations, PostgreSQL and DuckDB. On the OpenAlex tables, the same two engines agree first. **Cannot run.** An engine whose language has no ad hoc join gets `cannot express` for the join queries, or `rewrite` where one of its forms returns the same answer (ArcadeDB's forms are in [6.2](#62-arcadedb-today)). A time to answer over the cap is `>cap`.

### 3.3 Document OLTP

**Dataset: OpenAlex works.** A seeded subset of the OpenAlex works snapshot, in JSON Lines, the real nested records. Source `s3://openalex/data/jsonl/works/` (anonymous access), release `2026-10-14`. CC0 1.0, so we may publish the derived subset. The release holds 464,765,485 works in 1,898 files, 675.3 GB gzipped. OpenAlex is run by a non-profit and publishes a manifest with record counts, but no content hashes.

| Item | Rule |
|---|---|
| Sample | one streaming pass over the snapshot that keeps the works with the lowest `SHA-256(seed + id)` ranks, so the sample is uniform over works and the sizes are nested prefixes. The source files are not kept. |
| Small / large | about 1M works / up to about 4M works (3M if records average about 12 KB), which is about 6 to 12 GB and 24 to 48 GB of raw JSON if a work averages 6 to 12 KB, so that data and indexes stay in memory on 64 GB. The counts are fixed after one measurement of record size and of index overhead per engine on the real subset, before any engine sees the data. |
| Checksums | SHA-256 of `manifest.json` and of every subset file, plus the published id list with its checksum |
| Records | kept as published: no field is dropped, and explicit `null` values are loaded as they are, not stripped. |
| Keys | the work `id` as a string, in every engine |

What a first look at a 4 MB slice of one daily partition shows (5,367 works; the slice is not a uniform sample, so these are a sketch, not the statistics of the subset): 51 top-level keys, nesting up to depth 6, an average of 6,285 bytes of JSON per work, and fields that are empty in many records (`abstract_inverted_index` in 88%, `counts_by_year` in 94%). Arrays include `authorships` (1.6 elements on average), `concepts` (3.5), `topics` (3.0) and `keywords` (4.2). The whole snapshot averages 1,453 gzipped bytes per record against 745 in the slice, which suggests about 12 KB of JSON per record; that is an estimate and is the reason sizes freeze only after a measurement on the real subset. We found no database benchmark built on OpenAlex (not searched exhaustively), so its pedigree is its licence, size and shape, not prior use.

**Queries.** D01 to D13 come from a study of the document operations that memory frameworks, the LangGraph store API, and YCSB issue, plus operations that define the document model. They are written as logical queries over OpenAlex fields, and split by workload: D01 to D03 and D08 to D11 are OLTP, D04 to D07, D12 and D13 are OLAP. Field names are the ones the snapshot uses; the exact names inside array elements are *to verify before the run*. Parameters (`K`, `U`, `T`, `Y`, and so on) are drawn by script from the loaded subset under a published seed, `K` bindings per query. Each engine builds the indexes its own vendor documents for these predicates and publishes them; an engine that cannot index a predicate runs a scan and the cell says so.

| Id | Query | Logical definition over OpenAlex fields | Answer compared as | Tier |
|---|---|---|---|---|
| D01 | read by key | the whole work with `id` K | one document, or empty | B, D |
| D02 | insert one | insert one new work, taken from outside the loaded subset in the permutation (a proposal) | state: read back by D01 equals the input | B, D |
| D03 | insert batch | insert 1,000 new works in one call or one transaction, as the engine's bulk form allows | state: count of the 1,000 ids and a checksum of their ids | B |
| D08 | partial update, nested and top-level | for key K set `open_access.oa_status` and `cited_by_count`, leaving siblings unchanged; second parameter set: set `authorships[i].is_corresponding` for one element | state: the whole document read back | B (top-level), D (nested) |
| D09 | array append and increment | for key K append one element to `keywords` and add 1 to `cited_by_count` in one update | state: the whole document read back | C |
| D10 | upsert by key | for a key that exists in half the cases, set `cited_by_count` and `type`, creating the work if absent | state: the whole document; listed fields set, others kept | B |
| D11 | delete by filter | delete the works matching a predicate on `publication_year`, `type` and `cited_by_count` chosen per size to match 10 to 30 works; second parameter set: delete by key | matched count, then state: none of the matched works remain, others unchanged | B |

Evidence: tier B (code of memory frameworks and the LangGraph store) for D01 to D03, D10, D11 and the top-level part of D08; tier C (code-search counts) for D09; tier D (designed, a defining feature of the document model) for the nested part of D08. No published production mix exists for documents.

Capability cells, reported as works or cannot with the statement and not timed: replace the whole document, a multi-statement transaction with rollback, and time to live. Transactions and time to live stay capability rows (decided on #118): time to live needs a long wait and a deadline, and neither is a per-query latency.

**Clients.** As in [3.1](#31-table-oltp): latency and throughput at registered client counts, in separate deployment classes.

**Who runs what.** Document engines run the native form. PostgreSQL, DuckDB and SQLite run documents as JSON columns and stay as baselines (decided on #118): an agent store really is built on PostgreSQL `jsonb`, and the lane then shows the cost of a document layer over a table engine. ArcadeDB uses its document type. Roster in [6.3](#63-document-lanes-matrix).

**How answers are compared** (applied by the harness before any timing):

- **Keys** are strings in every engine, compared as strings.
- **Objects** are compared as unordered key sets, since engines disagree on field order. **Arrays** are compared in order. Results of a filter without `ORDER BY` are compared after sorting by key; every list query here has a total order.
- **Numbers**: integers compare exactly, an integer and a float with the same value are equal, and `avg` is compared with a relative tolerance of 1e-9. Integers above 2^53 must not occur (*to verify before the run*).
- **Absent equals null everywhere in a compared answer** (projections, whole-document reads, aggregates over a field). The data is loaded as published, so explicit `null` values exist, and engines differ in what they store and return: MongoDB and SurrealDB omit a missing field, ArcadeDB and PostgreSQL return `null`, and CrateDB, whose columns are fixed by the table definition, returns an explicit `null` for every field a document does not have. The harness therefore maps an absent field and a `null` to the same value in every compared answer. This is a rule of comparison, not a change to the data, and it is why the rule exists. A missing or `null` field never matches an equality or range predicate. Group keys and distinct columns must never be optional, so `type` must be present and not `null` in every work (*to verify before the run*).
- **Empty arrays**: a work with an empty array is never matched by an array membership query, and `UNWIND` is not used in a timed query, because ArcadeDB emits a null row for an empty array.
- **Writes**: the answer is the state, not the acknowledgement. After a write the harness reads the touched documents back by key and compares each whole document and the matched count (not the modified count).
- **Text** is UTF-8, compared byte for byte.

**Cannot run.** The cell says `cannot express` and shows the documentation of the pinned version, or `rewrite` and the form (for example a nested update done by rewriting a sub-object). The cells for DynamoDB and Cosmos DB come from their documentation, not from runs ([6.3](#63-document-lanes-matrix)).

### 3.4 Document OLAP

**Data.** The same OpenAlex subset, rules and equality rules as [3.3](#33-document-oltp), at the same small and large sizes.

**Queries.** Time to answer for filtered scans, nested and array filters, and aggregates. Parameters, indexes and answer comparison are as in 3.3.

| Id | Query | Logical definition over OpenAlex fields | Answer compared as | Tier |
|---|---|---|---|---|
| D04 | equality filter, ranked | works with `type` T and `publication_year` Y, ordered by `cited_by_count` descending then id, first 20 | ordered list of ids | B |
| D05 | numeric range | works with `cited_by_count` from LO (included) to HI (excluded), ordered by id, first 100 | ordered list of ids | B |
| D06 | nested filter, nested projection | works with `open_access.oa_status` S and `publication_year` at least Y, ordered by id, first 100; return `id`, `oa_status` and `cited_by_count` | ordered list of three-field objects | D |
| D07 | array membership | works whose `topics` (or `concepts`; one is fixed at freeze) contain the identifier T, ordered by id, first 100 | ordered list of ids | D |
| D12 | group and aggregate | per `type`: count, `sum(cited_by_count)`, `avg(cited_by_count)`, ordered by `type` | ordered rows; count and sum exact, average within 1e-9 relative | C, D |
| D13 | prefix or regex filter | works whose DOI (inside `ids`) starts with a given prefix, anchored, ordered by id, first 100 | ordered list of ids | C |

Evidence: tier B for D04 and D05 (equality and range filters on top-level fields, issued by 2 of 5 frameworks); tier C for D12 and D13 (code-search counts, the only support for a prefix filter); tier D for D06 and D07 (designed, nested data and arrays define the document model). **This is the lane with the weakest usage evidence of the whole design**: no analytics workload on documents is published, and no row here is a measured share.

Three capabilities are reported as works or cannot with the statement and not timed: distinct values of a nested field, a join-like lookup (`$lookup`, link dereference, `FETCH`, `JOIN`), and built-in text search (text search belongs to the text lane if it returns).

**Who runs what.** As in 3.3. **Cannot run.** As in 3.3; a query that an engine runs only as a full scan is answered and says `scan` in the cell.

### 3.5 Graph lane

**Datasets**

| | LDBC SNB (Interactive v2, BI) | LSQB |
|---|---|---|
| Source | the pre-generated SF1 and SF10 data sets of the BI benchmark and the Interactive v2 update streams, with the published parameter files | the `ldbc/lsqb` download scripts, relational (merged foreign keys) and graph (projected foreign keys) forms |
| Licence | none stated on the data pages; code Apache-2.0, specification CC BY 4.0. We download from the source and never re-host. | none stated for the data; code Apache-2.0 |
| Small / large | SF1 / SF10 | SF1 / SF10 |
| Checksums | MD5 archives for the BI data are recorded beside our SHA-256; none are listed for Interactive v1 data, so ours are the only record | our SHA-256; `expected-output.csv` holds the counts per query |

The scale-factor name does not identify one dataset: two generator generations give different "SF10" data, so we pin by file name and checksum, not by the name. The node and edge counts at SF1 and SF10 are *to verify before the run*. The relational form of the same files feeds the table lane's join work, since a hop is a join on the knows table.

Changes from 2026: the synthetic graph generator stops being a headline dataset, and its rows stay as history under run 26.12; the lane stops projecting to persons and `KNOWS` only; LSQB Q6 and Q9 run at both sizes and show `>cap` where nobody finishes; the generator version and file hashes are pinned.

**Queries.** Whole suites: LDBC SNB Interactive v2 (IC1 to IC13, IC14v2, IS1 to IS7, INS1 to INS8, DEL1 to DEL8), SNB BI (BI1 to BI20 in 28 variants), and LSQB Q1 to Q9. The classes below say which ids matter most for readers.

| # | Logical query | Suite ids | Evidence | Tier |
|---|---|---|---|---|
| 1 | neighbour lookup: one node and its neighbours (1 hop) | IS1, IS3 | survey: neighbourhood queries in 57.3% of 89 users; TAO trace is 99.7% reads | C (existence), A (read share) |
| 2 | shortest path between two nodes | IC13, IC14v2 | survey: 48.3% | C |
| 3 | variable-length reachability | none; IC1 is the nearest | survey: 30.3%; 24% of Wikidata queries use property paths | C |
| 4 | subgraph pattern match (star, chain, triangle) | LSQB Q1 to Q9 | survey: 37.1%; most Wikidata queries are stars | C, D |
| 5 | 2 to 3 hop expansion with a property filter | IC1 | FinBench follows up to three hops; Graphiti up to depth 3 | D |
| 6 | aggregation over neighbours | BI, IC3 to IC9 | designed suites | D |
| 7 | insert node and edge, batch | INS1 to INS8 | TAO writes are 0.211% of requests; SNB v2 inserts about 20% of its operations | A (share varies 0.2% to 20%), D |
| 8 | delete node or edge | DEL1 to DEL8 | SNB v2 deletes 0.2% | D |

Evidence: tier C (survey counts) for the ranking of rows 1 to 4; tier A only for the read and write shares of one social graph (TAO); tier D (designed suites) for rows 5 to 8 and for the shapes of every suite. No log of real Cypher or Gremlin queries exists. Row 3 has no dedicated suite query: a bounded variable-length pattern is a proposal, not a decision ([8.2](#82-open-questions)).

**Who runs what.** Graph and multi-model engines run Cypher or their native graph language; SQL engines run the suite's SQL reference where one exists. **Answers.** LSQB: `expected-output.csv`. Interactive v2 has no published expected results, so we run the suite's own cross-validation of its Cypher and PostgreSQL references at SF1 and SF10 before any timed run and publish the agreed file; BI at SF10 uses the published validation file. **Cannot run.** A query that no engine finishes within the cap stays as a censored column (`>cap`) and is not removed.

### 3.6 Vector lane

**Datasets.** The two datasets are the ones [tiervec#321](https://github.com/humemai/tiervec/issues/321) gates on, so a tiervec figure and an engine figure here are read against the same vectors, queries and exact answers. One manifest holds the published file URLs, sizes and checksums, the published ground truth files and, for the 3 million size only, our own answers ([tiervec#338](https://github.com/humemai/tiervec/issues/338)).

| | Caselaw single-vector set, 1,536 dimensions | Cohere Wikipedia 22-12, 768 dimensions |
|---|---|---|
| Source | US court cases (COLD Cases), embedded with OpenAI `text-embedding-3-small`; the single-vector base file is 45,551,757,320 bytes. The multi-vector file (58,608,998,536 bytes, 9,533,846 chunk vectors in 8,262,175 documents) is not used: its published answers are Chamfer distances per document, not per vector | passages of English Wikipedia embedded with Cohere `multilingual-22-12`, inner product; the base file has 35,000,000 rows (107,520,000,008 bytes) and the published 1M and 10M sizes are its first rows |
| Licence | source text CC0 1.0; embeddings and auxiliary files CDLA-Permissive-2.0 | text CC BY-SA from Wikipedia; the licence of the embeddings is not confirmed: the Hugging Face card answered HTTP 401 on 2026-12-02, and apache-2.0 is reported second hand (*to verify before the run*) |
| Rows | 7,414,023 base vectors and 89,812 query vectors; k=100 answers by squared L2 for the first 100,000 rows, the first 1,000,000 rows and all rows | 5,000 query vectors; k=100 answers by negated inner product for the first 1M and 10M rows (and 100K and 35M) |
| Weak points | one domain; the set keeps the single-chunk documents only, so sibling chunks of one document are not expected in it (as its description says; not checked by us); the description says 1,532 dimensions while the file headers say 1,536; unit length is verified on 8,000 vectors only | the base vectors are not unit length (norms 12.3 to 16.7 on the first 20,202 rows, queries 0.74 to 0.95), so the metric is inner product and a cosine or L2 run is a different problem; no attribute columns; the row order against the Hugging Face dataset is unknown |

The rules (decided on #118, revised on 2026-12-02 after the published files were read): the sha256 of every source file is recorded at download (the Caselaw host publishes no checksum; the Wikipedia host sends an MD5, which is recorded too); published files and their published ground truth are used exactly, never replaced by a subset of ours: for 768 dimensions the first 1,000,000 and 10,000,000 rows of the 35,000,000-row base file with the 5,000 published queries and `wikipedia-1M` and `wikipedia-10M`, and for 1,536 dimensions the single-vector set with `caselaw_gt_1M`, `caselaw_gt` and the published queries (how many of the 89,812 queries a cell runs is decided with the query count, [8.2](#82-open-questions)). The 3 million size has no published file: it is the first 3,000,000 rows of the same base file, with exact answers recomputed by brute force with a named tool, a fixed tie-break (lowest id) and a checksum, and it is labelled as our derivation wherever it appears. Recomputing is cheap (an extrapolation from one laptop measurement, not run); comparability with other published results is why the headline rows use the published files. A seeded random permutation of the rows is an optional extra arm, labelled, reported apart and never the headline. One manifest and a script that downloads, checks every hash and fails on any difference ship with the benchmark. The small size is the published 1 million rows, and the large size is the published 10 million at 768 dimensions and the whole single-vector set at 1,536 dimensions; the two large sizes differ in count, because the published data offers no equal one. The classic SIFT (128 dimensions) and DEEP (96) rows stay, for comparison with ann-benchmarks.

| Size | 768 dimensions (fp32) | 1,536 dimensions (fp32) |
|---|---|---|
| small | 1,000,000 vectors, 3.07 GB, published | 1,000,000 vectors, 6.14 GB, published |
| medium (tiervec gate) | 3,000,000 vectors, 9.22 GB, our derivation | 3,000,000 vectors, 18.43 GB, our derivation |
| large | 10,000,000 vectors, 30.72 GB, published | 7,414,023 vectors, 45.55 GB, published (the whole set) |

The 1,536-dimension large set is 45.55 GB of fp32 before any index, so with an index it may not sit in memory on a 61 GB or 64 GB host for every engine. That is reported as it comes, and it is not a design aim any more: the sizes are the published ones.

**Filters.** For Caselaw, Big-ANN publishes filtered answers (`caselaw_gt_filtered`, with `_1M` and `_100K`), the query filters and per-vector metadata for the same sizes as the unfiltered answers (only the file sizes are read so far, not the content). We use them exactly at the small and large sizes. For the 3 million size and for every synthetic attribute we compute filtered exact answers ourselves, per size and per filter, with the same brute-force tool, and publish the filter list with its checksum. Three kinds of attribute:

- **Real, correlated (Caselaw).** Each vector takes its document's `date_filed`, `court_jurisdiction`, `court_type` and `court_full_name`. These filters correlate with the embedding, which is the hard and realistic case. At the published sizes we use Big-ANN's filters and answers as they are; for the 3 million size we reuse its public filter rules (equality on the court fields, a date range with a window that is wider for older dates (20 years before 1900, 10 years to 1950, 4 years after), one predicate in about a third of queries and two in the rest, three selectivity bands) under our seed, and add the zero-match case: an empty result is a correct answer.
- **Controlled selectivity, synthetic, labelled (both sets).** `share_key` is a seeded hash of the row id (SHA-256 of the seed and the id, read as a number in [0, 1)), uniform and uncorrelated with content and with the row order, so allowed shares of 0.5, 0.1, 0.01 and 0.001 (the shares tiervec#321 gates on) are a range on it and nested prefixes keep the shares up to sampling noise.
- **Tenant.** Caselaw's `court_full_name`, a real skewed grouping, for 1,536 dimensions. For 768 dimensions a seeded Zipf assignment to a stated number of tenants, labelled synthetic. Filtered search at 768 dimensions uses synthetic attributes because we could not read the Cohere card at the source and cannot prove its row order against the distributed file.

**Queries.** All run at k=10, the median of the memory frameworks (frameworks default to anywhere from 1 to 100). The recall target is 0.95 for every engine, and each engine searches at its own smallest breadth that reaches it, from fixed numbers and never from one engine's results (#239).

| # | Logical query | Evidence | Tier |
|---|---|---|---|
| 1 | top-10, unfiltered, at recall 0.95 | the base query of ann-benchmarks, Big-ANN and VectorDBBench | B, D |
| 2 | top-10 within one tenant | all five frameworks of the memory count scope every search | B |
| 3 | top-10 with a scalar filter at stated shares | filter operators in framework APIs; no selectivity distribution found | B |
| 4 | hybrid: vector top-k plus BM25 top-k, fused | mem0, Graphiti, Letta | B |
| 5 | insert a batch while queries run | every framework's add path; Big-ANN streaming | B |
| 6 | delete, then search again | four of five frameworks delete | B |
| 7 | fetch by id after search | cross-model class in 3 of 5 frameworks | B |
| 8 | the same cells at 768 and at 1,536 dimensions | VectorDBBench cases at 768 and 1,536 | D |

Evidence: tier B (framework code and defaults) for rows 1 to 7; tier D (designed cases) for row 8. No production study of filter share, selectivity, k or write rates exists. Row 4 needs text, which the vector files do not carry, so it runs in the memory lane as X2 and not here.

**Who runs what.** Dense-vector engines and multi-model engines run their native search; the filter form is the engine's own. **Cannot run.** A recall below the target is `not reached`, printed with the best recall reached, and is not shown as a fast time.

### 3.7 Agent memory lane

**Dataset: LongMemEval.** `S` is the small size and `M` the large size, both MIT, from one Hugging Face repository, both with a published SHA-256.

| | `S` | `M` |
|---|---|---|
| File | `longmemeval_s_cleaned.json`, 277,383,467 bytes | `longmemeval_m_cleaned.json`, 2,737,100,077 bytes (9.9 times `S`) |
| SHA-256 | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` | `9d79e5524794a2e6900a3aa9cb7d9152c5a3e8319c9a87c25494ba1eacee495f` |
| Tenants | 500 instances, one chat history each | 500 instances, about 500 sessions each |
| Volume | 44 to 57 sessions and 466 to 616 turns per tenant in the first 21 instances read; about 252,000 turns in total (an estimate) | about 2.5 million turns in total (an estimate) |

One tenant per history, one record per turn, a vector per turn at 1,536 dimensions from a pinned open embedding model (not chosen yet, [8.2](#82-open-questions)), computed once and published with its checksum, and a graph built from the conversation's own structure (session to turn, and next-turn edges). Entity extraction needs an LLM and is out of the first version (decided 2026-11-30). We use only the conversation structure, never the questions or answers, so the weaknesses of LLM-judge scoring do not enter. A session shared by two tenants is stored once per tenant, since tenants are isolated.

The large size is about tenant count and per-tenant volume, not memory pressure: `M` has about 5,000 turns per tenant (an estimate), so per-tenant queries stay far under a millisecond and the tables would rank round trips. The deployment classes and a null-operation row per engine in the draft are the answer to that, and the page says it under the table.

**Queries.** Nine single-model queries and seven cross-model ones, read from the code of mem0, Graphiti, Letta, LangMem and Cognee at pinned commits by a script, with a class counted when at least two of the five frameworks issue it (decided 2026-11-30). The full list with parameters is in the [draft](preregistration-draft.md#the-candidates-as-queries); the single-model ones are:

| Id | Logical query | Frameworks issuing it (of five) | Tier |
|---|---|---|---|
| M1 | top-k by vector within one tenant | 5 | B |
| M2 | read memories by id, in batch | 4 | B |
| M3 | update one memory's text and vector, and one edge's validity time | 4 | B |
| M4 | delete one memory and its history | 4 | B |
| M5 | batch insert of a turn's new memories and a history row | 3 | B |
| M6 | write by key (insert or replace) | 3 | B |
| M7 | BM25 top-k within one tenant | 3 | B |
| M8 | neighbourhood of the top-k seeds, up to 3 hops, within one tenant | 2 | B |
| M9 | the last N records of one session | 2 | B |

X1 to X7 combine two models in one call: read-before-write, fused text and vector search, search-before-write, vector search joined to record reads, graph expansion from vector seeds, a graph write with vectors in one transaction, and text search joined to record reads.

Evidence: tier B for every row (code of five frameworks at pinned commits). The threshold of two of five was set after a first reading had shown that only Graphiti and Cognee expand a graph, which is disclosed and decided; at three of five, M8, M9 and every graph pair drop out. Framework code moves fast, so the count is re-derived for every run and never between runs.

**Who runs what.** Multi-model engines and composed stacks (for example a vector store plus a graph store) run the queries; the form is the engine's own. **Answers.** Exact per tenant: brute-force top-k for M1 and for the seeds of M8 and X5, set equality for M8, and a match check for M7. The answer checks of the other twelve queries are not written yet and must be before the rules freeze, because no cell counts as answered without one. **Cannot run.** An operation with no store-level call in an engine is `cannot express`; fusion is computed in the client, the same for every engine.

## 4. The shared core of eight classes

The same eight logical classes recur across the lanes, which is why one N can be defended for every model. This is a map for the reader, not a table on the page: the first four classes are OLTP in the table and document lanes, the other four are OLAP, and the lanes stay separate sections. The first four exist in every lane, and they are also the operations where an in-process engine ranks ahead of a served one by the round trip alone, so those tables are split by deployment class.

| Class | Table (OLTP, then OLAP) | Document (OLTP, then OLAP) | Graph | Vector | Agent memory |
|---|---|---|---|---|---|
| get one record by key | primary-key read | D01 | IS1 point read | fetch by id | M2 (4 of 5) |
| insert one or a batch | `INSERT`, `COPY` | D02, D03 | INS1 to INS8 | insert batch | M5, M6 (3 of 5) |
| update one record by key | `UPDATE` by key | D08, D09 | property update | update a vector | M3 (4 of 5) |
| delete by key | `DELETE` | D11 | DEL1 to DEL8 | delete, then search | M4 (4 of 5) |
| filtered scan, then aggregate | TPC-H Q1, Q6 | D12 | LSQB aggregates | filtered top-k | n/a |
| top-k by score or order | `ORDER BY ... LIMIT` | D04 | top-k friends | vector top-k | M1 (5 of 5) |
| range scan by key or time | range, `BETWEEN` | D05 | n/a | n/a | M9 (2 of 5) |
| neighbour or join expansion | join of one to three tables | join-like lookup (capability) | 1 to 3 hops | fetch by id after search | M8 (2 of 5) |

## 5. Runs

**Names.** A run is a dated measurement named `YY.MM`, or `YY.MM.N` for a second run in the same month (the 26.12.1 numbers are run 26.12). Each figure carries its run name, engine version and host. A run says in one sentence what changed since the previous run and whether the two compare; the next run says "not comparable with earlier runs: the data model changed" and starts a new table. Reproduce steps and the changelog name the run.

**Rules before the run.** Each run has its own pre-registration, fixed before any row exists: queries, parameters, answer sets, settings per engine, caps, and the bound below. Datasets and their manifest stay fixed for as long as runs stay comparable. Numbers never move: an old figure is not recomputed under new rules. The registration is a tagged release with a Zenodo DOI, as in the draft.

**Solo and parallel, side by side.** Every cell runs solo and in parallel at n=5, and the page shows the two next to each other with a verdict per cell: "matches solo within its bound" or not. A solo pass and a parallel pass cost about three days of the benchmark host for the small sizes. The parallel mode is a native two-slot mode of the harness. Its method is the registration of [#195](https://github.com/humemai/mmdbbench/issues/195):

- **Two slots.** Two cells run at once, each on its own half of the performance cores. The narrower cpu set is part of what is measured.
- **Neighbour classes in a Latin square.** Cells are ranked by their solo runs into five classes (memory, disk, compute, heat, light). Over five rounds each cell has exactly one neighbour of each class, so no neighbour class is systematically paired with one engine. The order is seeded and published.
- **Anchors.** Each short cell also runs once alone in one slot. They separate the effect of the narrower cpu set from the effect of the neighbour.
- **Drift checks.** Short cells run alone at the start and at the end of the pass to show whether the host moved.
- **A per-cell bound.** The bound is `max(3 percent, exp(3.2 s) - 1)`, where `s` is the larger of the cell's own solo standard deviation of the log index and the median of that deviation over cells of the same workload family, fixed from the solo runs before the first parallel run.
- **A verdict per cell.** PASS when the 90 percent interval of the parallel to solo ratio lies inside the bound; FAIL when the 95 percent interval lies wholly outside it, or two runs ended at the cap; UNDECIDED when there are too few valid runs or the interval straddles; NOT-DECIDABLE when the bound itself is above 10 percent. A class passes only if no cell fails and at least 80 percent pass.

A PASS says the solo figure was recovered within the bound in this layout. It does not say a neighbour has no effect, and a figure taken in parallel is labelled as measured beside another cell. With three solo and five parallel runs the method separates large differences from small ones, not fine ones, and a shift between half the bound and twice the bound often ends UNDECIDED. The constants above are those of #195 and are re-fixed in each run's registration. The #195 pass itself was stopped after its first claim, before any verdict; no figure of it is a result.

**Large sizes** run solo, one cell at a time, with caps fixed per size and equal for every engine, and canary cells at the start, the middle and the end of the pass as drift control. Repetitions for the large sizes are not settled ([8.2](#82-open-questions)).

## 6. Engines and how each is queried

### 6.1 Roster per lane

The engines the repository already runs come first. The list is read from the rows of the 26.12 run; a new engine joins a lane only if its documentation claims the model.

| Lane | Engines already in the repository | Candidates later |
|---|---|---|
| Table OLTP and OLAP | PostgreSQL (plain and tuned), DuckDB, SQLite, CrateDB, ArcadeDB (embedded and server), MongoDB, SurrealDB (embedded and server), ArangoDB | HumemDB, once it has an installable release |
| Document OLTP and OLAP | ArcadeDB, MongoDB, SurrealDB, CrateDB, ArangoDB; PostgreSQL, DuckDB and SQLite as JSON baselines | Couchbase, Elasticsearch (or OpenSearch); DynamoDB and Cosmos DB listed as `cannot` from their documentation |
| Graph | ArcadeDB (embedded and server), Neo4j, Memgraph, LadybugDB, ArangoDB, SurrealDB, MongoDB, PostgreSQL with AGE, DuckDB with DuckPGQ | HumemDB |
| Vector | ArcadeDB (embedded and server), pgvector, Qdrant, DuckDB (VSS), LadybugDB, ArangoDB, MongoDB, Redis, SQLite (sqlite-vec) | Milvus; tiervec reads the same manifest, and whether it runs as an arm is not decided here |
| Agent memory | ArcadeDB, SurrealDB, DuckDB, MongoDB, ArangoDB, PostgreSQL with AGE, Memgraph, LadybugDB, and composed stacks (an embedded SQLite, Lance and LadybugDB stack; Qdrant with Neo4j) | HumemDB |

HumemDB (the embedded SQLite and DuckDB database with SQL and Cypher) joins once its first installable release exists, under the same rules as every other engine (#118, 2026-11-30). Engines we maintain follow the [rules of the draft](preregistration-draft.md#engines-we-maintain). Versions follow the repository's pins (for example MongoDB 9.0.8, SurrealDB v3.2.6, CrateDB 6.4.7 and ArangoDB 3.12.14), not the current documentation, and a documentation link moves to the pinned version when the roster freezes.

### 6.2 ArcadeDB today

Table-style queries on ArcadeDB, from a 180-statement probe we ran on the `26.12.1-SNAPSHOT` build (commit `5f31f6ceff`, correctness only, nothing timed). ArcadeDB SQL has no ad hoc `JOIN`: its grammar accepts one source per `FROM`, and `INNER JOIN`, `LEFT JOIN`, a comma-separated `FROM` and `EXISTS (...)` are syntax errors on this build. There is also no `HAVING`.

| Logical query | ArcadeDB form today |
|---|---|
| point lookup, filtered scan, range, `ORDER BY`, `LIMIT`, `GROUP BY`, `DISTINCT`, writes | plain SQL, with spelling differences (`SKIP` for `OFFSET`, `UPDATE ... RETURN AFTER` before `WHERE`) |
| `HAVING` | a sub-select in `FROM` and `WHERE` on its alias (a rewrite, exact) |
| join of 2 or 3 tables | four forms, each needing the relationship known at write time or a plain equality: a semi-join `IN (SELECT ...)` that returns the outer table's columns only; a correlated `LET` sub-select, a nested loop per outer row with list-wrapped results; record `LINK` properties, followed forward from the record that holds them; edges with `MATCH`, `TRAVERSE` or openCypher |
| multi-hop traversal | `TRAVERSE`, `MATCH` with a depth, openCypher variable-length patterns, on data stored as vertices and edges |
| join then aggregate | exact through link paths in `GROUP BY`, `MATCH` inside `FROM` then `GROUP BY` outside, openCypher, or a denormalised copy |
| vector top-k, with and without filter | `vectorNeighbors(...)` with filter option forms; a plain `WHERE` after the index returns fewer than k rows |

| Class of the probe | forms tried | ran without error | answer correct |
|---|---:|---:|---:|
| point lookup | 15 | 14 | 12 |
| filtered scan, range, `ORDER BY`, `LIMIT` | 12 | 12 | 11 |
| `GROUP BY`, `HAVING`, `DISTINCT` | 15 | 13 | 13 |
| join (1 to 3 tables) | 56 | 45 | 39 |
| multi-hop traversal | 20 | 17 | 16 |
| join then aggregate | 18 | 15 | 15 |
| vector top-k | 17 | 17 | 15 |
| writes | 27 | 27 | 27 |

Each join form needs the data written differently (links, edges, or a copy), so the data model becomes part of the result. The cell therefore names the form and the layout, or says `cannot express` for an ad hoc `JOIN ... ON`. The probe also found statements that run and are wrong, which is why every answer is checked: `UNWIND a, b` over two parallel lists returns the cross product, and a count sub-select without an alias returns null.

A separate PostgreSQL-style SQL language with `JOIN` exists as a prototype in a fork (`humemai/arcadedb`). It is not part of the ArcadeDB engine, it is a decision for the ArcadeDB maintainers, and it is not in the headline of this design. If it lands in a release, the join cells for ArcadeDB are repeated in a later run and the old rows stay.

### 6.3 Document lanes matrix

A study of 24 document operations on 12 engines (288 cells), one statement per cell, in each engine's own language. Check levels: **V** we ran the statement and its answer equals the expected one, **D** the syntax is in the documentation page we read, **K** from our knowledge of the documentation, not re-fetched. A K cell is a lead, not a verified statement, and every K and D cell is *to verify before the run*. Statements were run for ArcadeDB `26.12.1-SNAPSHOT` (`5f31f6ceff`), PostgreSQL 18.7, DuckDB 2.0.1 and SQLite 3.53.1 on a small example, and for MongoDB 9.0.8, SurrealDB v3.2.6, CrateDB 6.4.7 and ArangoDB 3.12.14 on the repository's pinned images, all 24 operations each, with the answer compared to an expected answer computed in Python. D01 to D12 ran as well, on 20,000 seeded documents, on these four engines and on PostgreSQL, SQLite and DuckDB (ArcadeDB was not run): every answer matched the expected one, and the only difference was CrateDB's explicit nulls (below). Nothing was timed, and 20,000 documents is a correctness size, not a benchmark size. We will publish the statements with the registration that freezes the lane.

| Engine, language | works | partial | cannot | V | D | K |
|---|---:|---:|---:|---:|---:|---:|
| ArcadeDB 26.12.1-SNAPSHOT, SQL | 20 | 3 | 1 | 24 | 0 | 0 |
| MongoDB 9.0.8, MQL | 23 | 1 | 0 | 24 | 0 | 0 |
| SurrealDB v3.2.6, SurrealQL | 23 | 0 | 1 | 24 | 0 | 0 |
| CrateDB 6.4.7, SQL | 21 | 1 | 2 | 24 | 0 | 0 |
| PostgreSQL 18.7, SQL and `jsonb` | 23 | 0 | 1 | 23 | 0 | 1 |
| DuckDB 2.0.1, SQL and `JSON` | 21 | 1 | 2 | 21 | 0 | 3 |
| SQLite 3.53.1, SQL and JSON functions | 22 | 1 | 1 | 10 | 0 | 14 |
| ArangoDB 3.12.14, AQL | 24 | 0 | 0 | 24 | 0 | 0 |
| Couchbase Server 8.0, SQL++ | 24 | 0 | 0 | 0 | 7 | 17 |
| Elasticsearch 8.19, REST and Query DSL | 21 | 2 | 1 | 0 | 0 | 24 |
| DynamoDB, PartiQL | 8 | 7 | 9 | 0 | 14 | 10 |
| Azure Cosmos DB for NoSQL | 20 | 3 | 1 | 0 | 8 | 16 |

A high "works" is not a verdict on an engine. For the four engines that were run, the versions are the repository's pins; the study had read the pages of MongoDB 8.0, SurrealDB 4.x, CrateDB 5.10 and ArangoDB 3.12, not the pinned versions. Couchbase, Elasticsearch, DynamoDB and Cosmos DB stay at the check levels D and K, from the documentation of the versions named in the table. In the four run engines, 92 of the 96 cells had the status the study claimed; the other four ran better than claimed (MongoDB text search, CrateDB replace the whole document, ArangoDB nested index and ArangoDB transaction), each with a limit named in its cell. CrateDB has 3 works cells with explicit nulls: insert many documents, replace the whole document, and upsert by key return `null` for fields the document does not have, which is equal to the expected answer under the null rule (absent equals null, [3.3](#33-document-oltp)), and the same holds for D10 on an absent key.

**Six corrections the run made to the study's statements:**

1. **MongoDB projection.** `find` with a dotted projection returns the nested shape (`meta.src.name`), not the flat one; the flat shape needs `aggregate` with `$project`.
2. **MongoDB transactions need a replica set.** On a standalone server the transaction statements fail (`This MongoDB deployment does not support retryable writes`), so the cell is `partial`: it works on a single-node replica set only.
3. **SurrealDB `ORDER BY`.** The ordered field must be in the select list; `SELECT id ... ORDER BY score` is a parse error, `SELECT id, score ... ORDER BY score` works.
4. **CrateDB and ArangoDB upsert must set every field.** The study's statements updated only `score`, so `user` was not set on an existing document. The `ON CONFLICT ... DO UPDATE SET` and the `UPSERT ... UPDATE` clauses both name every field.
5. **CrateDB indexes only in `CREATE TABLE`.** There is no `CREATE INDEX` (parse error); the index kind is chosen per column when the table is created, so the cell is `partial`.
6. **Setup that a statement needs before it runs.** SurrealDB's link field takes a record id (`UPDATE mem:1 SET ref = mem:3`), CrateDB's `ref_id` column is added with `ALTER TABLE`, CrateDB's full-text index is part of `CREATE TABLE`, ArangoDB's indexes and time to live run through `arangosh` and its transaction through the HTTP stream transaction API, and MongoDB's transaction uses a session handle, not the pseudo-code of the study. The cell names the form.

The cells that say `cannot`:

| Operation | Engine | What the documentation or the run shows |
|---|---|---|
| count, group and aggregate, distinct | DynamoDB | no aggregate function, `GROUP BY` or `DISTINCT` in the [documented `SELECT` syntax](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.select.html); counting is an API option (to verify against the PartiQL functions page) |
| replace the whole document | DynamoDB | `INSERT` fails on an existing key and `UPDATE` edits attributes; whole-item replace is the `PutItem` API ([insert](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.insert.html)) |
| delete by filter | DynamoDB, Cosmos DB | DynamoDB `DELETE` needs the full primary key ([delete](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.delete.html)); Cosmos DB queries for ids and deletes each item through the SDK |
| upsert by key | DynamoDB | `INSERT` fails if the key exists, `UPDATE` raises `ConditionalCheckFailedException` if no item matches ([update](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ql-reference.update.html)) |
| secondary index on a nested field or array element | DynamoDB; DuckDB 2.0.1 | DynamoDB keys must be top-level scalars ([GSI](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html)); DuckDB failed with a binder error on `json_extract_string` and `->>` in an index (run) |
| join-like lookup, text search | DynamoDB | no join and no text search in the documented syntax |
| multi-statement transaction with rollback | CrateDB 6.4.7, Elasticsearch 8.19 | CrateDB: `ROLLBACK` is a parse error (run); Elasticsearch: no multi-statement transaction documented |
| time to live | ArcadeDB, SurrealDB v3.2.6, CrateDB 6.4.7, PostgreSQL, DuckDB, SQLite | no built-in expiry; `ALTER TYPE ... CUSTOM ttl=60` in ArcadeDB only stores an attribute; SurrealDB `EXPIRE` and `TTL` and CrateDB `ttl` and `expire_after` are parse or property errors (run) |

Where each engine breaks a timed query:

- **D06, D07 (nested and array filter, document OLAP).** DynamoDB runs them only as full scans. SQLite and DuckDB need JSON table functions. PostgreSQL needs `?` or `@>` and a GIN index. ArcadeDB runs them as scans, because no index exists on a nested path or on an array of maps.
- **D08, D09 (partial update, document OLTP).** ArcadeDB cannot update `meta.src.name`-style paths with two or more dots in one statement and rewrites the sub-map; `UPDATE ... ADD`, `PUT` and `INCREMENT` are rejected on this build in favour of `SET` forms. PostgreSQL and DuckDB rewrite the whole value (`jsonb_set`, `json_set`), which changes what the write costs. MongoDB, SurrealDB, Couchbase, DynamoDB and Cosmos DB patch in place.
- **D10 (upsert, document OLTP).** ArcadeDB needs a unique index. DynamoDB PartiQL cannot. Cosmos DB and Couchbase replace the whole body.
- **D11 (delete by filter, document OLTP).** DynamoDB PartiQL and Cosmos DB have no statement.
- **D12 (aggregate, document OLAP).** DynamoDB PartiQL cannot. ArcadeDB has no `HAVING`, which is not used here.

ArcadeDB's document gaps on this build (nested `SET` with more than one dot, `ADD` and `PUT` and `INCREMENT`, `FETCHPLAN` in SQL, an index on a nested path) are not issues of this repository. Whether they are intended for the released 26.12.1 is *to verify before the run*; if they are, the nested-update cell is `rewrite` and the page says why under the table.

## 7. What waits for the new host of February 2027

From February 2027 the new host is the only benchmark host, so 2027 is a single-host year. No rows of this design are measured in 2026, and the date of the next run is not promised here.

- **Everything at the large size.** TPC-H SF10, OpenAlex at the large size, LDBC and LSQB SF10, LongMemEval `M`, and the published large vector sizes (10,000,000 at 768 dimensions and 7,414,023 at 1,536). Small sizes run first.
- **The large run's method:** one cell at a time and alone, caps fixed in advance and equal for every engine, canary cells at the start, the middle and the end of the pass.
- **Memory is not the reason.** The current host has 61 GB and the new one 64 GB. The large sizes are meant to fit, with their indexes, in memory on 64 GB (our reading of "large", [8.2](#82-open-questions)), and the table says so; nothing here measures larger-than-memory behaviour, except the 1,536-dimension large vector set, which with an index may exceed memory (45.55 GB of fp32 before the index). What the new host changes is CPU, storage and time.
- **Old rows stay history** with the old host named and are not compared with the new rows.
- **HumemDB** joins when its first installable release exists, under the same rules as every other engine.
- **The PostgreSQL-style SQL work** for ArcadeDB is a decision for its maintainers; if it lands, its join cells join a later run.

## 8. Risks and open questions

### 8.1 Risks

| Risk | What the design does about it |
|---|---|
| Round trips decide the ranking of point operations when in-process and served engines share a table | tables are split by deployment class, with a null-operation row per engine (draft, D1 to D4) |
| OpenAlex is the home ground of document engines by the lane's own definition | the same canonical data runs as tables in the table lanes, each shape shown only in its own sections; a later optional view per multi-model engine (the same engine on the same data as tables and as documents) shows the effect of the shape and is not a ranking across engines |
| OpenAlex releases change, the host publishes no content hashes, and a release may be withdrawn | one release is pinned, our own hashes are the only integrity record, and the derived subset is CC0 and published |
| Record size on the real subset is unknown (the slice read averages 6,285 bytes, the snapshot suggests about 12 KB) | sizes freeze after a measurement, before any engine runs |
| Evidence is thin for documents, graphs and vectors (tiers B to D) | every query table carries its tier line, and no row is shown as a measured share unless it is tier A |
| LongMemEval's large size is about volume, not memory pressure | stated under the table; a null-operation row per engine; synthetic tenant multipliers are not used unless pre-registered and labelled |
| Producing 1,536-dimension embeddings locally is expensive: the estimate on #321 for 10 million passages with a 1.8 billion parameter open model is 132 to 351 days on the benchmark host, from assumed speeds, not measurements | the model and the time for `M` (about a quarter of that count, an estimate of an estimate) are settled before the registration |
| Caselaw is one domain, Wikipedia's row order is unknown, and Cohere's licence is unconfirmed | disclosed under the table; no mixing of sets; Cohere is not used until its licence is read at the source |
| TPC and LDBC terms | TPC results are labelled not comparable to TPC Benchmark Results; LDBC data has no stated licence, so it is downloaded from the source and never re-hosted |
| A parallel verdict may be UNDECIDED for many cells | reported as such; a cell that does not pass stays solo and is labelled |
| Engines we maintain (ArcadeDB, HumemDB) | the draft's rules: one review issue per engine before the run, tagged releases only, rows published whatever they show, a difference needs non-overlapping runs and a ratio of at least 1.3 |
| Twelve of the sixteen memory queries have no answer check yet | they are written before the rules freeze; until then those cells cannot count as answered |
| The matrix cells for engines we did not run (Couchbase, Elasticsearch, DynamoDB, Cosmos DB) are from documentation | marked K or D; each is re-checked before the run |

### 8.2 Open questions

1. **How many queries per lane.** We show the top 5 to 8 classes per lane (5 for table OLTP, 7 for table OLAP, 8 for graph and vector, 9 plus 7 for memory) and 13 for documents, split into 7 OLTP and 6 OLAP queries. Is that the right N, or should every lane have the same?
2. **Concurrency in the OLTP lanes.** OLTP lanes measure concurrent clients, which changes the draft's rule 4 (one serial client per cell). Which client counts, and does an in-process engine run them with threads or processes?
3. **OLTP mixes for tables.** TPC-C stays as in the draft. Sysbench's default transaction and TATP are cheap designed mixes (tier D), 15 to 25 years old. Include them, or only TPC-C and YCSB?
4. **Frameworks in the memory count.** A-Mem and the LangGraph store both have small public store layers and support the existing ranking. Adding them reopens the pin set of the draft and the threshold arithmetic.
5. **The embedding model** for the memory lane at 1,536 dimensions, and whether `M` is affordable to embed.
6. **Graph reachability.** The ranked classes include variable-length reachability, which has no suite query. Write one, or leave the class covered by IC1?
7. **Time series.** Neither parked nor designed here. Keep the TSBS plan of the draft, park it, or redesign it with the same method?
8. **Repetitions at the large size.** The draft says n=3 per cell at both sizes; this design says n=5 for the small sizes, solo and parallel. What is n for large?
9. **The OpenAlex sizes**, about 1M and up to about 4M works (3M if records average about 12 KB; bounded by memory, see section 3.0), and the default for records that carry no `type`.
10. **tiervec as an arm.** It reads the same manifest. Does it also run as an engine, under the rules for engines we maintain?
11. **What "large" means.** We sized large to fit with indexes in memory on the 64 GB host, about 4 to 10 times the small size, because the two hosts differ by 3 GB. If large should exceed memory, the sizes change (SF30, 8M works).
12. **Later datasets.** TPC-DS (valid result sizes start at 1 TB, so only later), Wikidata as a second document dataset, an NYC taxi table as a one-table add-on (no licence statement on its page), and SF30 as a third size for TPC-H or LDBC.
13. **The optional per-engine view** (the same engine on the same data as tables and as documents: ArcadeDB, PostgreSQL, SurrealDB, CrateDB). Is it worth building after the first run, and does it show one engine at a time only?

### 8.3 To verify before the run

Every item below is a statement above that we could not check. The cells and sizes it touches stay marked until it is checked.

1. TPC-H SF10 row counts and size (linear scaling of the SF1 table, not read in the specification).
2. Whether generated TPC data may be re-hosted under the EULA (we publish checksums and the command, not the data).
3. The OpenAlex `2026-10-14` release stays downloadable after the next quarterly release; if not, the published subset is the source.
4. The record size of the real OpenAlex subset, and with it the sizes (about 1M and up to about 4M works, bounded by memory).
5. The field names and shapes inside the array elements (`authorships`, `topics`, `concepts`, `keywords`, `ids`), and whether D07 uses `topics` or `concepts`.
6. That `type` is present in every work, that no integer above 2^53 occurs, and how each engine stores and returns explicit nulls, inside arrays too.
7. That no database benchmark is built on OpenAlex (our search was not exhaustive).
8. LDBC node and edge counts at SF1 and SF10, and the LDBC Fair Use Policies page (linked, not read).
9. Cohere Wikipedia: the licence of its embeddings at the source (the card answered HTTP 401; apache-2.0 is reported second hand), the row order against the Hugging Face dataset and how the 35,000,000 rows were chosen from it, how its 5,000 queries were chosen, and whether the published answers are right beyond the first 20,202 base rows (their semantics, the negated inner product, and the prefix claim were checked on those rows only). Resolved on 2026-12-02: the published 1M and 10M answer files exist, no 10M base file exists (the sizes are prefixes of the 35M file), the 5,000 published queries are used and the second 5,000 are no longer needed.
10. Caselaw: unit length beyond the 8,000 vectors checked (all norms within 1e-6 of 1), the order of the base rows, whether the published answers are right beyond the headers and one id checked, whether near-ties occur in them, and no host checksum. Resolved on 2026-12-02: the 1,532 in the description is a typo (the file headers say 1,536), and the published per-vector answers belong to the 7,414,023-vector single-vector set, not to the 9,533,846-vector file, whose published answers are Chamfer distances per document.
11. The totals of turns in LongMemEval `S` and `M` (estimated from 21 instances and the file-size ratio), and the share of sessions repeated across tenants (14 of 1,032 session ids in a sample).
12. The embedding model for the memory lane and the time to embed `M`.
13. Every K and D cell that is left in the document matrix: Couchbase, Elasticsearch, DynamoDB and Cosmos DB, and the K cells left for PostgreSQL, DuckDB and SQLite, plus the SQLite transaction cell (the check was inconclusive) and the DynamoDB count cell. MongoDB, SurrealDB, CrateDB and ArangoDB were run on their pinned versions, so their cells and their pins are no longer in this list.
14. Whether the ArcadeDB document gaps on the snapshot are intended for the released 26.12.1.
15. Whether the documentation of the other TPC-H generators we considered really notes differences from the specification (we read it only as a search snippet).
16. The Big-ANN filter files of the Caselaw single-vector set (filtered answers, query filters, metadata) were seen by size only and their content is not read; the rules reused at 3 million are checked against the published description but not run.
