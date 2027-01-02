# Decisions

Why the method is what it is. The [Methodology](methodology.md) page states the rules; this page records the reasoning behind some of them, with the date each was decided. Newest decisions go at the end. A decision that a later one replaces stays here with a note.

## Median with the range, not the mean (2026-08-13)

Every cell reports the median of its repetitions with the minimum and maximum beside it, and never a mean or a standard deviation. Repetitions are right-skewed: a garbage-collection pause or a cold page cache can only make a run slower, so a mean lets one bad run move the published number, while the median resists it and the range keeps the spread visible. Inside one repetition a metric may be a mean over many comparable operations (mean latency per query); the median is then taken across the repetition-level values. A table that exists to show tail latency takes the median of each repetition's p50 and p99, because a mean would hide the tail. See [Methodology](methodology.md), rule 5.

## No fallback to the results of another version (2026-09-08)

A table generator that cannot find the results of the version it is pinned to stops and names the missing file. It never reads the file of an older version instead. A fallback looks like a safety net but hides the gap: a table can show a number from an older version where the current one is missing, and nobody sees it. Results of older versions are kept apart from the current ones, so no reader or generator picks them up by accident. See [Methodology](methodology.md), rule 8.

## Equivalent queries must return equivalent answers (2026-09-14)

Every timed query whose answer is deterministic records a canonical digest of that answer on its result row, and a gate refuses a table in which engines disagree at the same scale. Canonical means order-insensitive unless the query defines an order, with floats rounded to a fixed precision before hashing; a small readable sample is kept beside the digest, so a disagreement can be read and not only detected. A query an engine cannot express is declared absent in that engine's adapter and named by the gate, never silently skipped. A benchmark that never checks the answer measures how fast an engine can be wrong, and an adapter that silently drops a filter, a join condition or a group would show up as a lead instead of a bug. The vector lanes keep recall against ground truth, which is the stronger check for an approximate index. See [Methodology](methodology.md), rule 2.

## A censored cell keeps its row and prints its outcome (2026-09-21)

An engine that cannot finish a cell keeps its row in the table, and the cell prints the outcome: a time bound such as `>2 h` when it ran past the cap, out of memory, connection lost, an unclassified error, or a withheld wrong answer. A censored cell is a measured lower bound, not a missing value, so it stays where the comparison is; a row that disappears reads as an untested engine. A dash is kept for an operation the engine cannot express. Two rules matter more than the marks. A failure of the harness never gets an engine's mark: when the cause cannot be classified it is treated as ours, and the cell is excluded, not marked. A cell skipped because it was expected to be slow is published as its bound or as "not attempted", never left blank, because a blank would turn an engine's limit into a neutral gap. See [Methodology](methodology.md), rule 6.

## Index configuration is matched by effect (2026-09-22)

Which engines have an index is not enough to judge fairness, because an index can be missing where it would help and present where it does not. Each engine's index configuration is therefore measured: the same query is timed with the index created and dropped around the same data, per engine, and each engine gets the indexes its queries benefit from. The time to build every index is published beside the ingest figures. See [Methodology](methodology.md), rule 3.

## Security findings go to a private channel (2026-10-04)

A security finding about an engine is reported through the project's private channel (a private security advisory, or the contact its security policy names), never in a public issue or discussion. The finding is reproduced first on the newest release, and affected versions are stated only as far as they were tested. One report covers one defect and carries a plain description, the reproduction and its output, a likely cause and a suggested direction, and no exploit chain. An unpublished advisory is never mentioned in a public issue, comment, pull request or results page.

## Index parity (2026-10-08)

An index added to one engine's setup is added, in its equivalent form, for every engine that has the concept, or it is not added. Before such a change lands, the loaders of the other engines are checked for what they already build for that workload (primary keys, unique constraints, secondary indexes): if they already index the key, the change removes a handicap; if none do, it goes to every engine that supports it or to none. Index build time is counted in the ingest figures and never excluded, the set of indexes per engine is disclosed, and an engine without the concept is named as such. See [Methodology](methodology.md), rule 3.

## A failure is a result unless it is ours (2026-10-20)

A failed cell is a result, recorded and shown, when the cell's time cap or the tier's memory cap ended it, or when the engine refused the task for a reason any user of that engine would also hit. It is repaired, and is not a result, in two cases only: the failure is ours (a harness defect, a name clash, a dead container network), or an engine's own default refuses the task outright and its vendor documents the setting that lifts it. A repair adds rows: the failure at default settings stays visible beside the rerun with its reason, and the setting is read back onto the row and declared. Equal resources do not move, so no other engine is rerun. Every pass's failures are triaged before a repair is queued, and the rule is the same for every engine. See [Methodology](methodology.md), rule 7.

## The next run has no agent memory lane, and its table lanes run TPC data only (2026-12-04)

The next run has eleven lanes (twelve from the entry below, which splits the graph lane). The agent memory lane is dropped because it benchmarks an application workload, not a data model, and MMDBBench measures data models. Its data (LongMemEval) and its 16 queries leave the design; the memory frameworks stay as the source of the cross-model classes. The table lanes run TPC-H (analytics and refresh) and TPC-C (transactions) and do not also run OpenAlex flattened to tables, so the table lanes and the document lanes share no dataset. The flattener (`experiments/tablelanes/openalex`) stays in the repository, parked and not part of the first pass, to be revisited if a cross-model comparison on shared data is wanted. See [The next design](next-design.md) and [#306](https://github.com/humemai/mmdbbench/issues/306).

## Contiguous document ids and two graph lanes (2026-12-04)

The document query ids are renumbered so that each lane is contiguous: document OLTP is D01 to D07 and document OLAP is D08 to D13 (old D08 to D11 became D04 to D07, old D04 to D07 became D08 to D11, and D01 to D03, D12 and D13 did not move). The ids were one list that was split by workload and never renumbered; nothing was timed, so no result carries an old id.

The graph lane is split like the table and document lanes: graph OLTP is LDBC SNB Interactive v2 (IC, IS, INS, DEL), and graph OLAP is SNB BI and LSQB, as the 26.12 tables `l2` and `l2olap` already were. The next run therefore has twelve lanes, not the eleven that the entry above and the text of [#307](https://github.com/humemai/mmdbbench/pull/307) say. *The suite of graph OLTP was replaced on 2026-12-05 by the last entry of this page: Interactive v1, without DEL.*

## One load path (2026-12-04)

The initial load of every lane uses one path, the engine's documented bulk-load path, named on the row. The transactional write path is measured by the insert queries of the OLTP lanes, so the transactional load cells that only doubled the load are removed, and so is the rule that two ingest modes are reported apart.

## One middle-ground durability class, `bounded` (2026-12-04)

Every cell that measures a write runs in one registered class, `bounded`: no sync on the commit path, the engine or the operating system flushes in the background, with a flush interval of 1 s or less wherever the engine has one. A machine or operating system death may lose the commits since the last background flush, never more, and never corrupts. The reason: strict made single-row OLTP a disk benchmark (99 rows a second for SQLite in WAL mode at `synchronous=FULL`, against about 16,000 at `NORMAL`, one row per commit, on one laptop), and the owner asked for good settings for every engine, not too slow and not too compromising. Only the engines that can express a bounded-loss level are compared on it.

The class is comparable, not identical. It can never be apples to apples, so each engine's setting is chosen per engine, disclosed with its loss window in section 6.6 of [The next design](next-design.md#66-durability-settings), and read back onto the row, and no page may say that the engines are equal in durability. The loss windows differ (600 ms for PostgreSQL, 100 ms for MongoDB, 1 s for Redis, CrateDB and Elasticsearch once configured, a checkpoint for SQLite, a transaction count for Memgraph, operating system writeback with no time bound for ArcadeDB and QuestDB); the page shows the window and whether it is within 1 s, and the column is a disclosure, not a gate.

Engines with no relaxed setting (DuckDB, LadybugDB, Neo4j, Chroma and Qdrant) stay at their only setting, which syncs at every commit, and are flagged `stricter than the class` on every row, shown beside the others and never compared as equals. LanceDB stays `class unreachable`, to be confirmed with its maintainers. `strict` is kept as a check cell: one small cell per write lane family, run solo at the small size beside its `@bounded` twin, so that a page can show what waiting for the disk costs. The check of the class stays: the `fsync` count against commits. In the lifecycle lane, invariant INV2 is per class: at `strict` the lost count must be 0, at `bounded` the lost operations must fit the engine's disclosed window and the count is printed. The kits follow in [#354](https://github.com/humemai/mmdbbench/issues/354); this entry is [#353](https://github.com/humemai/mmdbbench/issues/353).

## One naming scheme for the next run (2026-12-04)

A reader who has never seen the project should understand every name in the next run, so the names were cut hard, with no aliases (nothing of the next run has been timed or published). [Names](naming.md) states the scheme. What changed:

- Lane ids in rows are the lane names with underscores: `tables_olap`, `tables_oltp`, `docs_oltp`, `docs_olap`, `kv` and `vectors` became `table_olap`, `table_oltp`, `document_oltp`, `document_olap`, `key_value` and `vector`; `text_query`, `text_load` and `text_write` became `text_search_query`, `text_search_load` and `text_search_write`; `ts_query` and `ts_ingest` became `time_series_query` and `time_series_load`.
- Kit directories spell the lane out: `tablelanes`, `doclanes`, `kvlane`, `lifelane`, `textlane`, `tslane` and `veclane` became `table_lanes`, `document_lanes`, `key_value_lane`, `lifecycle_lane`, `text_search_lane`, `time_series_lane` and `vector_lane`, with their modules, registrations (`PREREG-<lane>.md`) and tests renamed to match. The table passes `parallel-v2` and `parallel-v3` became `pass-2` and `pass-3`, and the first registration `PREREG.md` became `PREREG-pass-1.md`.
- The ids of our own queries are sequential inside a lane and cannot be mistaken for a suite id or an evidence level: text search `Q1` to `Q9` became `T01` to `T09`, cross-model `C1` to `C9` and the atomicity trial `T1` became `CM01` to `CM10`, and the lifecycle invariants `L1` to `L8` became `INV1` to `INV8`. The seven cross-model classes `X1` to `X7` lost their ids and are named by the models they join. The form codes `1`, `T`, `S` and `X` of a cross-model cell became `one`, `txn`, `glue` and `cannot`. In query tables the readable name comes first and the id second.
- The evidence levels `A`, `B`, `C` and `D`, which collided with the ids `D01` and `C1`, became `measured`, `code`, `survey` and `designed`.
- Sizes: the `scale` of a row is `<dataset>_<size>` (`tpch_sf1` became `tpch_small`, `beir_nq` became `beir_nq_small`, `beir_hotpotqa` became `beir_hotpotqa_large`), the test profile `tiny` became `smoke`, the bulk-load cells of text search and time series are both `bulk-load`, and the key-value cells `A.c8` became `A.8clients`. In the table lanes `rf1`, `rf2` and `rmw_txn` became `tpch_rf1`, `tpch_rf2` and `read_modify_write`.

The 26.12 instrument and its published pages keep the names they were measured under. The prefixes of the kits' environment variables (`TL_`, `DL_`, `KV_`, `LL_`, `TX_`, `TS_`) are unchanged, because some are shared with the 26.12 instrument.

## TPC-C data and loader are our own (2026-12-05)

The data of the TPC-C transactions is generated by our own seeded program, written from the TPC-C specification. It is labelled as ours: not TPC-certified and not BenchBase. The twelve consistency conditions of Clause 3.3.2 are the integrity check, run on the generated data and after every cell, and the manifest publishes the seed and the SHA-256 of every output file. BenchBase is not used because its loader stamps four columns with `System.currentTimeMillis()` and its loader threads share a static `RandomGenerator(0)`, so it cannot give a published checksum without a patch, and a patched copy is no longer unmodified. The TPC-C transaction driver (the parameter streams, the mix and the run constant C_RUN, with the load constant C_LOAD recorded in the manifest) is ours as well and lives in `experiments/table_lanes`. See [The next design, section 3.1](next-design.md#31-table-oltp) and the [pre-registration draft](preregistration-draft.md#relational-transactions-tpc-c-5110).

## Graph OLTP runs LDBC SNB Interactive v1 (2026-12-05)

Graph OLTP runs LDBC SNB Interactive v1 with its published substitution parameters and update streams: IC1 to IC14, IS1 to IS7 and INS1 to INS8. Interactive v2 is not used: its substitution parameters are not published pre-generated (they need `paramgen` from the v2 driver), and its own README says audited runs are currently possible only with Interactive v1.x. No parameter generator is built. Interactive v1 has no deletes, so graph OLTP times no delete. The BI workload and LSQB are unchanged. See [The next design, section 3.5](next-design.md#35-graph-lanes) and the [pre-registration draft](preregistration-draft.md#graph-transactions-ldbc-snb-interactive-v1).

## The registrations are frozen; a later change needs a dated entry (2026-12-07)

Every PREREG file of the lanes now has 0 `PLACEHOLDER` and 0 `UNVERIFIED` (`experiments/tools/prereg_markers.py --freeze` passes, and the check on every pull request keeps the counts from rising). From the freeze commit on, a change to a registration (cells, client counts, classes, caps, exclusion list, expected answers, or any constant a PREREG file states) needs a dated entry in this file that names the file, the old value, the new value and why, and a change after the first timed row of a pass makes it another study. The tag of the freeze commit is cut by the owner.

What was decided on 2026-12-07, each also in the PREREG file of its lane:

- Key-value: client counts 1, 8 and 32, in process mode (the answer to design 8.2, question 2).
- Document lanes: K = 500,000 works from 2026-12-21 (the run of 2026-12-05 used `DL_K=1000000`); one client; ArangoDB and Elasticsearch are engines that run, with their settings rows and rows in the generated durability table; Couchbase is the one stub.
- Lifecycle: the first pass runs on the labelled stand-in data (`kind: standin`) and its rows are never presented as figures on the Caselaw vectors; a pass on the real vectors is another study with its own registration. Settle wait 0 s, cold means at most 0.1 of the pages resident (the fraction is on the row), recall floor 0.9, 10 kills per life with 5 lives at the small size and 1 at the large size, the sync count is not part of the registration, and no vector arm (sqlite-vec, vss) is registered.
- Text search: 20 terms per decile, 100 bindings per class for T03 to T07, a sample of 10 whole sets per class, `share_key` as this lane's own integer form (first 8 hex digits of SHA-256 of the seed and the id, modulo 100) with a bound of 10, 1,000 inserted passages in batches of 100, 200 T09 operations, a load cap of 3,600 s, one client, no `trec_eval` cross-check, no statement text per row, and T08 only when the data root holds the converted BGE-base-en-v1.5 vectors (768 dimensions, read from the model's own files).
- Time series: the seven decisions and the stub list were read against the code and stand.

The parts of these files that describe the two-slot pairing are not changed by this entry: #378 replaces the pairing, and each lane gets a dated amendment in the pull request that schedules its parallel pass.

## Cross-model writes run in `bounded` with one `strict` check cell (2026-12-08)

Design 3.10 said CM06 to CM09 run in `strict`, while 3.0 and the decision of 2026-12-04 ("One middle-ground durability class, `bounded`") say every write cell runs in `bounded`, with one small `strict` check cell per write lane. The cross-model lane follows 3.0: CM06 to CM09 run in `bounded`, and CM06 (the lane's smallest write operation) runs once more at `strict`, solo, n=3, named `engine/cross_model_write/caselaw_small/CM06@strict`. The sentence of 3.10 is corrected and the open item 1 of the PREREG (section 11) is closed. The reason is the one of 2026-12-04: a second class for four cells would make this lane the only one measured differently, and the check cell already shows what waiting for the disk costs. An engine with no relaxed setting is flagged `stricter` and has only the one cell. This is a dated change to a frozen registration: no timed row of the lane exists yet.

## Vector lane: five arms join the schedule, LadybugDB degree and inner product settled (2026-12-08)

The registration of the vector lane (`experiments/vector_lane/PREREG-vector-lane.md`, section 11) moves Qdrant, Redis, MongoDB, ArangoDB and LadybugDB from the adapter-only list into the schedule, so the small solo pass covers all ten arms. They were smoked on every pull request first, and no row of any of them exists, so the amendment comes before the data it affects.

- LadybugDB degree: `mu` 60 and `ml` 120, written on every row of the arm. At the defaults (30 and 60) the recall on the 10,000-vector stand-in stayed under the 0.95 floor at every `efs` of the ladder; the arm is `not reached` by a degree that no reader would call tuning. The dense lane's degree rule is not used because it counts in another engine's units. The arm is never described as run at the engine's defaults, and the degree is not raised if it is still `not reached`.
- Inner product: LadybugDB is `cannot express` for the `wiki768` cell. The `vector` extension lists `dotproduct` without a definition and, in 0.23.1 and 0.24.0 (checked on both, 2000 random vectors, 0 of the top 10 against numpy and 6 of the lowest ten), ranks by the dot product itself (0 of the top 10 against numpy), so no row is made by a transform of the query. The LadybugDB maintainers hear this before it is published as a gap.
- Constants (decided here as implementation details): the five arms keep the ladder, target and tolerances of the first five; none has a store copy, so each builds and measures in one claim.

## Runs throttled over 3 percent of their wall time are invalid (2026-12-12)

Before, throttle time was a recorded covariate that voided nothing. Now the shared queue reads the host's package throttle counter at the start and at the end of every run and voids a run whose throttled time is above 3 percent of its wall time (`experiments/shared_queue.py`, `THROTTLE_MAX_SHARE`; reason starts `throttled`, never breaks a cell, topped up like any other invalid run). The counter is host-wide, so overlapping runs share it and the share is an upper bound for each. Registered before any timed parallel pass in dated amendments of `PREREG-document-lanes.md`, `PREREG-key-value-lane.md`, `PREREG-lifecycle-lane.md`, `PREREG-text-search-lane.md`, `PREREG-time-series-lane.md`, `PREREG-pass-3.md` (table) and section 14 of `PREREG-vector-lane.md` (#596, #378). Why 3 percent: of the 163 timed runs with a recorded throttle time on the mini since 2026-12-01 the median is 0.000 percent, all runs together 0.535 percent, 16 runs are above 1 percent and 3 above 3 percent; a 1 percent bound is below the A/A noise of these passes and would void groups of overlapping runs on hot days.

## Vector lane: one whole-host parallel study, no solo passes (2026-12-08)

The small size of the vector lane gets no solo passes. The serial solo pass took days per pass, so the parallel pass is the measurement itself: every cell runs until it has 5 valid runs (a cell that fails on its own 3 times is reported broken) on equal pinned workers that cover the host, several cells at once, in a seeded permutation that gives each cell different neighbours, and an A/A control (one cell against a copy of itself, in the same permutation) is the validity check. Noise is recorded (neighbours, throttle time, package temperature, memory peak, cores) and reported, not prevented. A run is invalid only by the registered rules (a crash, wrong results, out of memory, foreign load; throttle time is recorded and voids nothing), and a run still going after 7,200 s is stopped as `did not finish`. Amended 2026-12-12 (#378, `experiments/vector_lane/PREREG-vector-lane.md` section 13): the old rule that a run is invalid unless all workers were busy for at least 90 percent of it is removed, because the harness itself decides how busy the workers are (it voided 443 document runs), and top-up blocks have no filler runs; the pass stops, with the cells reported short, after 3 top-up blocks in a row without a new valid run of a short cell; the busy share is recorded and never a rule. The same amendment, dated 2026-12-12, is added to `experiments/document_lanes/PREREG-document-lanes.md`, `experiments/key_value_lane/PREREG-key-value-lane.md`, `experiments/lifecycle_lane/PREREG-lifecycle-lane.md`, `experiments/text_search_lane/PREREG-text-search-lane.md`, `experiments/time_series_lane/PREREG-time-series-lane.md` and `experiments/table_lanes/PREREG-pass-3.md`. Memory needs are learned by a calibration block (each cell once at the lane cap, never data) and the timed queue uses 1.2 times the learned peak. Registered as section 12 of `PREREG-vector-lane.md`; the 12 solo rows that finished before the decision stay as recorded and are not used.

## Eleven open questions of the next design are settled (2026-12-08)

The design questions left in section 8.2 of [The next design](next-design.md) are answered so the redesign can move. Queries per lane stay as drafted (5 table OLTP, 7 table OLAP, 8 graph, 8 vector, 13 documents split 7 and 6, suites whole where they exist). The OLTP lanes run 1, 4 and 16 clients per cell, with in-process engines running their clients as processes. Table OLTP runs TPC-C and YCSB only: Sysbench and TATP are cheap designed mixes 15 to 25 years old and add cells without a new access pattern. No frameworks join the cross-model count now (A-Mem and the LangGraph store can come later as labelled arms). Graph reachability gets no query of our own and stays covered by the suite's IC1. The newer lanes keep their drafted sizes (TSBS 1,000 hosts, YCSB 10,000,000 records, lifecycle 50 kills small and 10 large, "no loss in N kills"). There are no solo passes: the large sizes use the same method as the small ones, a permuted parallel pass topped up to 5 valid repetitions per cell, with the worker count set by the memory of the large cells on the new host (fewer workers, never solo). OpenAlex is about 1M works small and, large, the largest count whose data and indexes fit in 64 GB for every engine, measured on the new host; a record with no `type` loads as published (null). tiervec runs as an arm under the rules for engines we maintain, from its first installable release. "Large" fits in memory on the 64 GB host, and a size beyond memory is a later third size. TPC-DS, Wikidata, the NYC taxi table and SF30 come later. The key-value lane keeps the client counts 1, 8 and 32 it was given on 2026-12-07.

## ArcadeDB in the table lane: SQL as documented, and what it cannot say (2026-12-08)

**Replaced on 2026-12-26** by [ArcadeDB is not measured in the table lane](#arcadedb-is-not-measured-in-the-table-lane-2026-12-26).

The table lane runs ArcadeDB in two classes, `arcadedb_embedded` (the `arcadedb-jvm` wheel in the process) and `arcadedb_server` (the pinned container, SQL over HTTP). Both send the lane's SQL text through the same rewrite rules as every SQL engine (`interval-precision`, `fold-date-arith`, `fold-literal-arith`) and use the engine's documented SQL only, with no workaround setting. The 22 TPC-H queries are checked against the oracle on the SF 0.01 stand-in: Q1 and Q6 (one table, no join) answer as `rewrite`; the other 20 need an ad hoc `JOIN`, `HAVING`, a comma-separated `FROM` or `EXISTS`, which the SQL grammar of the pinned version rejects with a syntax error (design 6.2; vendor documentation at https://docs.arcadedb.com/). They are `cannot express` and the row keeps the engine's own error text. A query that can be written with record links, edges or a semi-join `IN (SELECT ...)` needs the data stored differently, so it is a separate layout and a separate row, not a rewrite of this one. Class `bounded` is `txWalFlush=0` and the check cell is `txWalFlush=1`, read back from `schema:database` after the start (a JVM argument for the embedded class, `JAVA_OPTS` for the server), one process per class.

## MongoDB runs as a single-node replica set in the table, graph, text-search and time-series lanes (2026-12-08)

The MongoDB classes that share the table lane's start (`table_engine_mongodb.py`: table `mongodb`, graph `mongodb`, text search `mongodb_text`, time series `mongodb`) start `mongod` with `--replSet rs0` and initiate one member, where they ran standalone before. MongoDB refuses a multi-statement transaction on a standalone server, and the transactional cells (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) must run in one real transaction per engine (#547), so the table class now runs them in one session transaction with a rollback on failure. The cost is an oplog write on every commit, which the standalone server did not pay; the graph, text-search and time-series cells do not use a transaction, so their rows carry the replica set only as a deployment fact. The registrations of the graph, text-search and time-series lanes and `reproduce.md` say so. Rows that ran before this date ran standalone and are not pooled with rows after it. The key-value lane starts its own standalone server and is not changed.

## Timed runs of a pass use the performance cores; the efficiency cores take other work (2026-12-12)

**Partly replaced on 2026-12-20:** the efficiency cores no longer do untimed work beside a timed pass, on any host. See "The efficiency cores stay idle while a pass is timed (2026-12-20)" below. The rest of this decision stands.

On a host with two core types, every timed run of a pass is pinned to the performance cores, and the efficiency cores take other work: untimed work (setup, loads, data generation, builds and correctness suites), or a timed comparison whose arms all run on efficiency cores, such as an A/B study that reports the ratio of its arms. No cell of a pass runs on them, so there is no second pass on the efficiency cores. The rule is one core type per comparison. A cell whose runs land on both core types has two speeds, so its runs must stay on one type. Databases are deployed on server processors whose cores are all of one kind, and the performance cores are the closer match. A pass on the efficiency cores would give every cell a second set of figures, with its own repetitions and rules, for a class of hardware nobody deploys a database on. The efficiency cores are not left idle, because the untimed work of a campaign keeps them busy. They share the cache and the memory bandwidth with the performance cores; every run records its neighbours, and the A/A copy of the pass measures that noise as for any neighbour. Beside a registered pass, that work runs only as far as the lane's registration allows: the parallel passes of the document, table, key-value, lifecycle, time-series and text-search lanes record a job on the efficiency cores as a co-runner (amendment of 2026-12-09 on [#378](https://github.com/humemai/mmdbbench/issues/378)), while the vector lane voids a run with more than 1.0 busy core outside its workers, so beside the vector pass the efficiency cores carry at most light work until [#622](https://github.com/humemai/mmdbbench/issues/622) is decided. On a host whose cores are all of one kind, the workers cover every core, and no worker spans two core groups. This replaces the efficiency-core pass proposed on 2026-12-11 for the rented host ([#588](https://github.com/humemai/mmdbbench/issues/588)). The registrations already put the workers on the performance cores, so none of them changes ([#618](https://github.com/humemai/mmdbbench/issues/618)). Measured on 2026-12-12 with the rule fixed before each run ([#378](https://github.com/humemai/mmdbbench/issues/378)): on the laptop, untimed work on the efficiency cores did not slow timed cells on the performance cores, so it runs beside a timed pass there. On the mini the rule failed: in unthrottled blocks the ratio was 0.9992, but 3 of 5 loaded blocks were voided by thermal throttling (against 1 of 7 quiet blocks), so on the mini a timed pass claims the whole host and its efficiency cores stay idle during it; untimed work runs between passes. The answer is per host, and a new host is measured before work runs beside its timed passes.

## Vector lane: SQLite's own vec1 joins the schedule as `sqlite_vec1` (2026-12-13)

`experiments/vector_lane/PREREG-vector-lane.md` gets section 15 (humemai/mmdbbench#635), before any row of the arm exists. Registration constants that change:

- Arms in `SCHEDULED` (`engines.py`) and in the arm table of section 4: old ten (no `vec1` arm, the text said "No `vec1` arm exists in the repository"), new eleven with `sqlite_vec1`. Reason: SQLite's own vector search, which HumemDB uses, was missing from the lane.
- Cells of the small schedule: old 28, new 30 (`sqlite_vec1` on `caselaw1536` and `sift1m`; `wiki768` is `cannot express` because `vec1` has no dot product). Queue cells with the control copy: old 29, new 31.
- Pin: `vec1` 0.8 from `ext/vec1/vec1.c` of SQLite 3.54.1 (`sqlite-src-3540100.zip`, SHA-256 `387e7f6c...`, file `a38c6227...`), run in `apsw` 3.54.1.0. Reason: `vec1` must run in the SQLite library of its own release, and the client image's is 3.46.1. Moved to SQLite 3.55.0 (`apsw` 3.55.0.0) with HumemDB 0.6.0 (#1017).
- Index: flat only. The IVF mode is not registered because the documented `vec1_train()` defaults give no approximate index and a useful model needs values with no documented default.
- Not changed: the lifecycle lane (it registers no vector arm for sqlite-vec either), data, scoring, the ladder and the verdict. The close of both SQLite arms now checkpoints the WAL and refuses when the checkpoint did not complete; it runs after the last timed query, so no measured quantity changes.

## A mixed parallel pass merges the lanes' schedules and keeps rows per lane (2026-12-13)

One shared queue over several modalities (humemai/mmdbbench#588) is built in `experiments/mixed_pass.py` from the schedules the lanes already write, with these choices that the issue left open:

- A queue cell is `<lane>|<cell id>`, so two lanes never share a cell. Each run starts and finishes through its own lane's harness (its child command, its work folder, its `judge`), and its row goes to that lane's `rows.jsonl` with a `modality` column. The analysis of a lane is unchanged; the alternative of one rows file for all lanes would have touched every analyzer.
- The modality term of the neighbour score is the sum over (cell, neighbour modality) of the squared predicted overlap, added to the pair and class terms. The classes of two lanes are kept apart by a lane prefix.
- Pass identity: the rows of a mixed pass carry its id (`mixed_pass`: its lanes and run names, or `--pass-id`). Resume (`have_valid`) and `table_analyze.verdicts` read only the rows of their own pass; the per-lane pass reads the rows that have no id. `mixed_pass.py analyze` sets the id and calls each lane's own `analyze`.
- Environment: the children use the driver's Python, so the driver needs the union of the lanes' `--with` packages (`mixed_pass.py deps`, read from the wrappers); `deps` and `parallel` refuse on a pin conflict or a missing package, with the fix named.
- Label: the lifecycle lane's served containers carry `mmdb.table_lanes=1` like every other lane's (a hard cut; it had `mmdb.lifecycle=1`), so the driver's foreign-container check does not void them.
- All lanes must carry the same schedule seed (the queue takes it), or the run names one.
- The vector and graph lanes join in humemai/mmdbbench#648 (below).

## The vector and graph lanes join the mixed pass (2026-12-13)

Humemai/mmdbbench#648, after #588. Choices that the issue left open, none of which changes what a cell measures:

- Graph was a table-driver lane that still carried the two-slot arguments of the old pass (`--slot-a`, `--slot-b`, `--rounds`), which `driver.parallel_pass` no longer takes. It now has the shared queue's `--workers`, `--budget-gb`, `--margin-mb`, `--peak-fallback-gb` and `--no-cgroup` like the key-value and time series lanes, and a `parallel_lane`.
- The vector lane keeps its own harness (its schedule, `arm/dataset` cells, child `python -m vector_lane cell`, rows and `verdict`). `mixed_pass.VectorLane` gives it the methods of `Lane` (calibrate, items, hooks, valid runs of a restart); the run hooks are the ones its own pass uses (`queue_run.queue_hooks`, split out of `run_queue_phase`). A cell's need is 1.2 times its learned peak, never above the cap, as before; a cell above the whole budget still stops the start.
- Its rows get `modality` and `mixed_pass` from the child's environment (`VECLANE_MODALITY`, `VECLANE_MIXED_PASS`), so a restart counts only the rows of its pass.
- Its containers also carry the table lanes' study label `mmdb.table_lanes=1`, as the lifecycle lane's do, so the table driver does not count them as foreign containers and void table runs beside them. They have no run label, so the table driver never sweeps them.
- Not decided here: the vector lane has no solo wall time, so the queue predicts the same duration for each of its cells (as its own queue does). Only the order's balance depends on it, not a run. A wall time from its calibration block would be a separate change. (2026-12-23, #794: that change is made. A vector cell's wall time is the start to end of its calibration run, and it counts in the hour estimate.)
- A row of the vector lane and the queue record of its run are joined by an execution id (`exec_id`, new at every start, given to the child as `VECLANE_EXEC`), not by the job id: two passes in one folder, or a restart, give one job id to different runs. A child that writes no row is a failed attempt, never credited with an earlier row. Rows and records from before the id (neither has it) are joined by job id, so earlier folders stay readable. Records also carry `mixed_pass`, and the verdict reads one pass (`--pass-id`; standalone: those with none). On HDF5 sets a smoke prefix gets answers recomputed on the prefix (`bruteforce-smoke`), as the Big-ANN sets do.

## A cell needs 3 valid runs, 5 when its first 3 spread; workers are pairs of performance-core threads (2026-12-14)

The fixed sample size in [#1081](https://github.com/humemai/mmdbbench/issues/1081) supersedes this repetition rule.

Changed 2026-12-24: a cell is no longer pinned to cores of its own, see the last entry about that.

From the next run on (the first mixed pass), every cell of a parallel pass runs until it has 3 valid runs. When those 3 runs spread by more than 5 percent (largest over smallest, minus 1), the cell gets 2 more, 5 in all. The figure of a cell stays what the parallel analysis computes over its valid runs (the geometric mean of each metric), and the A/A copy of each modality follows the same rule; under this rule the A/A verdict reads a copy with at least 3 valid runs (a schedule with the old rule keeps its minimum of 4), so a copy that stops at 3 still gets a verdict. The per-lane passes of 26.12.1 already run (table and time series) keep the 5 runs they were registered with; the rest of 26.12.1 follows this rule in its mixed pass (the entry below).

Measured on the two passes of 26.12.1 that had finished (table and time series, mini, `metrics.median_ms` of the valid parallel rows, cells with at least 5 runs), comparing the geometric mean of a cell's first 3 runs with that of its first 5: within 0.6 percent for the typical cell in both passes, within 4.5 percent (table, 87 cells) and 4.1 percent (time series, 75 cells) for 90 percent of cells, and more than 5 percent away for 7 and 5 cells (at most 87 and 12 percent; the 87 percent cell, DuckDB `q15`, ran 349 to 491 ms in its first 3 runs and 81 and 93 ms in the next 2, so its first 3 already spread by 40 percent and the rule gives it 5). The median coefficient of variation of 5 runs is 0.019 in both. So 3 runs give the figure that 5 give for most cells, and the spread rule sends the noisy few to 5. It saves up to 40 percent of the timed runs (less the top-ups).

A run is one worker: two hardware threads of performance cores (one core and its hyperthread on the mini, two cores where there is no hyperthreading). The number of workers of a host is its performance-core threads divided by two (6 on the mini); memory, not the worker count, decides how many runs go at once.

## Run 26.12.1 finishes as one mixed pass over every modality (2026-12-14)

The owner decided on 2026-12-14 that run 26.12.1 does not finish lane by lane: the passes not yet run (document, key-value, lifecycle, vector, graph, cross-model) and the one in progress (text search) give way to one mixed pass over every modality of the run, table and time series included, so every figure of the run comes from the same pass. It runs on the mini with 6 workers of two performance-core threads (cores 0 to 11, the efficiency cores idle), memory deciding how many runs go at once, and every cell runs until it has 3 valid runs, 5 when its first 3 spread by more than 5 percent (the entry above). The rows of the per-lane table and time-series passes stay as recorded and are not the run's figures. The kit (`mixed-small-mini-20261214`) reuses the stores, data roots, qualifications and calibration peaks already made at this run's pins where each lane's rules allow; its README holds the rules before any run.

The order of the pass is the shared queue's: every cell queued for its runs plus a spare, 300 seeded shuffles, each simulated on the workers with the cells' predicted durations and scored by the squared overlap time per pair of cells, per cell and workload class, and per cell and modality; the lowest score is kept, and each modality's A/A copy measures the noise of the result. The balance is checked on the queue that runs: the pass first runs its calibration block alone, so every cell has a peak; the plan is then built again from those peaks and its balance checked (how evenly each modality meets the others, and the most and least met pairs); only then do the timed runs start, and their calibration step finds every peak already measured. If the balance is uneven, the search gets more shuffles or a local swap step first.

## Run 26.12.1's mixed pass stays on the mini; later timed passes move to a host that does not throttle (2026-12-17)

The owner decided on 2026-12-17 that the mixed pass of run 26.12.1 runs on the mini, where its stores, peaks and earlier passes were measured, and that the timed passes of later runs go to a host that holds a sustained all-core load without heat throttling (ex63 now, the new mini once it is qualified).

The reason is a measurement of humem-ops#1064 (`capconf-mini-1`): under a 10-minute all-core load the mini throttles from heat with turbo off, at 89 to 92 C, for 0 to 62 percent of each run. The mixed pass loads the 12 performance-core threads for hours, so some of its runs may throttle. Its validity rule already marks a throttled run invalid and runs the cell again, so the figures of 26.12.1 stay valid and the pass only takes longer. Moving it would start it over on another host, because rows from two hosts are never compared, and ex63 is busy with the tiervec release gates first.

## A lifecycle cell has a time budget; past it the cell is `not finished` (2026-12-17)

One LanceDB growth cell (`bounded`) held the mini for 11.8 h of the lifecycle pass `lifecycle-vec-2612-20261215@par` while the other 22 calibration cells were done within hours (#740). No single operation was past the 300 s cap of one execution: each of the 35,650 operations took a few seconds, and the cost of an operation grew with the life, so the cap never fired.

Every lifecycle cell, a growth life or a kill life, now has a time budget of 2 h, counted from the start of the cell's body (`CELL_BUDGET_S` in `lifecycle_cells.py`; the variable `LIFECYCLE_CELL_BUDGET_S` changes it for a kit or a test). The check runs between two operations, so an operation in flight is never cut (it has its own bound, `OP_TIMEOUT_S`). A cell past the budget ends with outcome `not finished`, a valid row with no metrics, the text `not finished within 2 h: reached step S of 10, operation N of M` (a kill life says the operation and the kills made), and, for a growth life, the steps it completed. It is a result for the lane, a time bound like `over cap`, never a failure of the harness and never a blank. Its peak memory is still read for the calibration, as a lower bound.

*Note of 2027-01-01: the budget in the code is 3,300 s, inside the 3,600 s limit of a whole cell, not 2 h.*

The budget decides nothing about the engine's adapter. Whether the LanceDB adapter follows LanceDB's guidance for many small writes, and a courtesy message to its maintainers before any figure is published, stay with #740.

## Every cell has a CPU quota equal to its cores (2026-12-17)

Changed 2026-12-24: a cell is no longer pinned to cores of its own, see the last entry about that.

A cell is pinned to its cores (`taskset`, `--cpuset-cpus`) and also gets a CPU quota equal to the number of those cores (`CPUQuota=<cores>00%` on the systemd scope, `--cpus=<cores>` on every container). The pin says where the cell runs, the quota says how much CPU time it may use, and engines read one of the two: DuckDB 2.0.1 under `taskset -c 0-1` alone started 16 threads on a 16-CPU laptop and 2 with `CPUQuota=200%` (humemai/mmdbbench#754). One uniform signal for every engine beats a per-engine rule, and an engine that reads neither signal gets its documented pool setting from the cell's cores, declared on its rows.

The audit of 2026-12-17 started each engine as a cell starts it, pinned to 2 CPUs with the 2-core quota (FAIRNESS F6, `experiments/audit_cell_cores.py`). Memgraph (three pools), LadybugDB (`threads`) and ArangoDB (`server.maximal-threads`, `server.io-threads`) sized from the host's 20 CPUs despite pin plus quota, so each is set from the cell's cores and read back onto its rows; the other engines reported cell-sized pools or fixed defaults. Every result row carries `cell_cores` and `cell_cpu_quota_pct`. No engine is judged by this: the table lists what each reports. Published rows are not changed; the python-bindings DuckDB rows are disclosed in that folder's README.

## The database list of the next timed pass (2026-12-18)

This replaces the decision of 2026-12-12 that no engine is dropped (every engine of the 26.12 run, each lane's candidates, and the arms added since stayed on the schedule). It is decided on [#788](https://github.com/humemai/mmdbbench/issues/788) for the next timed pass; the published 26.12 rows and their engine names do not change.

The reason is the share of the tests. In the 26.12.1 pass, DuckDB, SQLite, and PostgreSQL took 48 percent of the 641 small-size tests (vector not counted), while ArcadeDB had no text search or time series cells, and ArangoDB and SurrealDB ran documents and graphs only. A benchmark of multi-model databases should give most of its tests to multi-model databases, and compare each model against the databases people most often use for that model.

**Multi-model databases, on all seven models:** ArcadeDB, ArangoDB, SurrealDB, HumemDB.

**Reference databases, chosen because they are popular for that model:**

| Model | References |
|---|---|
| Table | PostgreSQL, DuckDB, SQLite |
| Document | MongoDB, PostgreSQL, SQLite |
| Graph | Neo4j, LadybugDB |
| Vector | Qdrant, PostgreSQL with pgvector, SQLite (`vec1`) |
| Text search | Elasticsearch, SQLite (FTS5) |
| Time series | TimescaleDB, SQLite |
| Key-value | Redis, SQLite |

That is 4 multi-model databases and 9 references: PostgreSQL (with pgvector and TimescaleDB), DuckDB, SQLite, MongoDB, Neo4j, LadybugDB, Qdrant, Elasticsearch, and Redis. SQLite runs on every model except graph, as the plain embedded database that the others can be read against; it has no graph language, so a graph test would only measure plain joins.

**No longer run in the next timed pass:** CrateDB, Memgraph, DuckPGQ, Apache AGE, `sqlite-vec`, Chroma, LanceDB, QuestDB, and DuckDB outside the table tests. Their adapters stay in the repository, and their published rows stay as they are. (Note of 2026-12-25: [#803](https://github.com/humemai/mmdbbench/issues/803) has since removed them from the lane kits on `main`.)

**Cross-model and lifecycle.** These two are lanes, not models. The four multi-model databases run in both. Cross-model adds PostgreSQL with pgvector and a stack of Qdrant, Neo4j, and SQLite, and lifecycle adds PostgreSQL and SQLite.

**Rules.** One setup per database, model, and form. ArcadeDB and SurrealDB run in both forms, embedded and server; every other database runs in one. A row says whether a database used a built-in type for the model or a plain table or collection. What a database cannot do is shown as `cannot express`, never left out.

**Setups agreed on #788 (2026-12-18).** Embedded and server databases are ranked apart, and every embedded database is called from Python. ArcadeDB runs in four versions, (server, embedded) times (JVM, native); the main results show embedded native and server JVM, and all four are in a table of their own. The SQLite row is the measure of HumemDB's overhead. The licenses of the 13 databases are on [Licenses](licenses.md).

**Conflict of interest.** The maintainer of this benchmark works on ArcadeDB and maintains HumemDB, and both are on the list for that reason. The procedure for engines we maintain stays as in [the draft](preregistration-draft.md#engines-we-maintain).

## Key-value tests have a time limit (2026-12-18)

Every key-value test used to run its 1,000,000 operations however slow the database was: DuckDB did about 115 operations per second in workload A with one client, so that one test took 2.7 hours. From the next timed pass, a timed run ends after 120 s of the timed phase or when its 1,000,000 operations are done, whichever comes first, and the warm-up after 20 s or its operations (60 s and 10 s since 2026-12-31). One deadline is shared by all clients, and the row reports the throughput and latency of the operations that were completed, the operations completed per client and in total, and whether the limit or the operation count ended the run. A row with fewer than 1,000 completed operations has no p99. The state check after the run counts only the operations that were acknowledged. The rule is registered in `experiments/key_value_lane/PREREG-key-value-lane.md` (amendment of 2026-12-18) before any timed run of the pass, and it is [#788](https://github.com/humemai/mmdbbench/issues/788). The published 26.12 rows ran every operation and keep their figures.

## The timed key-value design is workloads A, C and E at 1 and 8 clients (2026-12-18)

The choice of workloads was replaced on 2026-12-25 (see "All six YCSB workloads run again" below). The client counts stand.

With the limit of 2 minutes per timed run, the key-value lane still needed about 56 of about 75 run-hours of the next pass, and it is not the main subject of the benchmark. From the next timed pass the timed design runs the workloads A (half updates), C (reads only) and E (short ranges) at 1 and 8 clients: 6 cells per engine, 7 with the strict check cell, against 19 before, plus the A/A copy (A with 1 client). B and D are mixes between A and C, F is a read followed by an update that A and C already show apart, and 32 clients on the few cores of a cell measure the waiting line more than the database. What the page can no longer say: nothing about the 95/5 read-update and read-insert mixes, the read-modify-write of F, or how an engine scales from 8 to 32 clients. All six workloads and every client count stay available by option (`--workloads`, `--clients`); only the default schedule changed. The rule is registered in `experiments/key_value_lane/PREREG-key-value-lane.md` (amendment of 2026-12-18) before any timed run of the pass, and it is part of [#788](https://github.com/humemai/mmdbbench/issues/788). The published 26.12 rows ran all six workloads at 1, 8 and 32 clients and keep their figures.

## SQLite shares HumemDB's table layout for time series and key-value (2026-12-18)

From the next timed pass, the SQLite class of the time series and key-value lanes declares its tables as the HumemDB class does: keyed by the primary key and `WITHOUT ROWID`, with the same secondary index. Before, SQLite used ordinary tables with separate indexes. HumemDB runs on SQLite, so the SQLite row shows what HumemDB adds on top, and that reading holds only when the two share the layout, the indexes, and the durability class. There is no extra SQLite arm, and the published 26.12 rows keep the layout they were measured with. Decided on [#788](https://github.com/humemai/mmdbbench/issues/788).

## Every database starts its queries from a dropped cache of its own files (2026-12-18)

From the next timed pass, after the load and the settle step every database is stopped, its own files are dropped from the page cache, and it is started again before its first query. The draft asked for the whole host's cache to be dropped. The next pass runs several cells side by side on one host, so a host-wide drop would empty the cache of the neighbours in the middle of their measurements; dropping a database's own files leaves them alone and needs no root. The drop is proved by counting the resident pages of the files before and after (`mincore`), the row records both counts, and a cell whose files did not leave reports no figure (outcome `cache drop failed`). The first execution stays the cold one, the timed runs after it are the figure, and key-value, which has no cold execution, warms up from the dropped cache. Every cell works on its own copy of the loaded store, read-only cells included, so a drop never reaches a neighbour and parallel cells do not share warm pages. The drop goes between the stop and the start: a page that a running process holds mapped does not leave. The registrations of the table, document, graph, key-value, time-series, text-search and cross-model lanes carry the amendment. Registered in the registration draft (T6, decision 15) and in the lanes' registrations, and it is [#799](https://github.com/humemai/mmdbbench/issues/799). The published 26.12 rows and their data files do not change.

## The vector test restarts every database and drops its own files before the first query (2026-12-18)

Rule T6 ([#799](https://github.com/humemai/mmdbbench/issues/799)) now holds for the vector test too ([#804](https://github.com/humemai/mmdbbench/issues/804)). After the build and the settle step, every served arm (pgvector, Qdrant, ArangoDB, SurrealDB server, ArcadeDB server) is stopped, the files of its named data volume are dropped from the page cache and counted before and after, and it starts again before the first query; an embedded arm that builds and measures in one claim is closed, dropped and reopened the same way. The row records the pages and the outcome, and a database that does not come back with its rows fails loudly. Registered in `experiments/vector_lane/PREREG-vector-lane.md`. The published 26.12 rows do not change. Qdrant comes back from a restart with its optimizer paused unless its log was flushed first ([#810](https://github.com/humemai/mmdbbench/pull/810)), so its cell restarts it once or more before the measured restart, starts the optimizer if needed and compares the state; that time is in the build step (`restart_settle_s` on the row), not in the queries, and the optimizer never runs after the cache drop.

## The vector test runs on `caselaw1536` (cosine) and `sift1m` (L2); `wiki768` leaves the timed design (2026-12-18)

The vector test should run on every database of #788, and `wiki768` does not: its published answers use inner product, which SurrealDB, SQLite `vec1` and HumemDB 0.3.0 do not offer. Switching it to cosine would change the problem: its vectors are not unit length (base 12.3 to 16.8, queries 0.74 to 0.95) and inner product and cosine share only 18% of their top 10, so the published answers would no longer apply. From the next timed pass the cells are every arm by `caselaw1536` (main test, asked with cosine) and `sift1m` (second test, for comparison with other benchmarks, asked with L2), so the pass covers both distances; every arm offers both, so no cell is empty. The `caselaw1536` vectors are unit length (to 1.5e-7), so its published answers, squared L2, are also the cosine answers: on 200 random queries the exact cosine top 10 over all 1,000,000 vectors is the published set in 200 of 200 (ties by score change nothing). Recall is still read from the returned ids, scored by the harness against the published squared L2 scores, never from a distance an engine reports. Each cell reads the distance of the index back from the engine before the first query and writes it on the row (`index_metric_readback`); a mismatch is an error. The rows of `caselaw1536` of this pass are cosine and the published 26.12 rows are L2: they are a different test and are not put beside each other as the same one. Registered in `experiments/vector_lane/PREREG-vector-lane.md` before any run; it is [#800](https://github.com/humemai/mmdbbench/issues/800). The published 26.12 rows and their data files do not change.

## The vector test runs six arms and its control moves to `sqlite_vec1/sift1m` (2026-12-18)

`sqlite_vec` (`vec0`), `duckdb_vss`, `redis`, `mongodb` and `ladybugdb` are no longer arms of the vector test: #788 lists Qdrant, PostgreSQL with pgvector and SQLite with `vec1` as the vector references, next to the four multi-model databases, and Redis, MongoDB and LadybugDB are references for other models. The scheduled arms are `arcadedb_native`, `arcadedb_jvm`, `sqlite_vec1`, `pgvector`, `qdrant` and `arangodb` (12 cells). The A/A control was `duckdb_vss/sift1m`; it is now `sqlite_vec1/sift1m`, the in-process exact scan with no search breadth to calibrate. Registered in `experiments/vector_lane/PREREG-vector-lane.md` before any run, as part of [#803](https://github.com/humemai/mmdbbench/issues/803). Published rows, tables and the text that explains them do not change.

## The timed time series engines are the row of #788; DuckDB only checks answers (2026-12-18)

The time series lane times `arangodb`, `arcadedb_embedded`, `arcadedb_server`, `arcadedb_server_native`, `humemdb`, `surrealdb_embedded`, `surrealdb_server`, SQLite, and TimescaleDB. `arcadedb_embedded_native` is the fourth build of ArcadeDB and is not in this default: its wheel and `arcadedb-jvm` provide the same Python module, so it needs an environment of its own, which the kit of [#794](https://github.com/humemai/mmdbbench/issues/794) has to give it. PostgreSQL, MongoDB, Redis, and DuckDB leave the default list, as [#788](https://github.com/humemai/mmdbbench/issues/788) names them as references of other models. DuckDB stays in the untimed `load` and `qualify` phases: two engines that share no code, SQLite and DuckDB, must both give the expected answers before anything is timed. Registered in `experiments/time_series_lane/PREREG-time-series-lane.md`, as part of [#803](https://github.com/humemai/mmdbbench/issues/803). Published rows do not change.

## The lifecycle lane runs ArcadeDB in its four versions (2026-12-18)

The lifecycle lane had one ArcadeDB, the server on the JVM image. It now has all four of [#788](https://github.com/humemai/mmdbbench/issues/788): `arcadedb` (the server on the JVM image, the name of the published rows), `arcadedb_server_native`, `arcadedb_embedded` and `arcadedb_embedded_native`, so the lane has 10 of the 10 databases of its list (the four multi-model databases, with ArcadeDB in four versions, plus PostgreSQL and SQLite). The four share one SQL text and one write transaction and differ in the transport only. `arcadedb_embedded_native` cannot share a Python environment with `arcadedb-jvm` (the same import name), so a kit that runs it gives it an environment of its own. Registered in `experiments/lifecycle_lane/PREREG-lifecycle-lane.md`.

## The vector test runs all four multi-model databases: eleven arms (2026-12-18)

The five arms that had a class and a smoke job but were not scheduled join the vector test: `arcadedb_server` and `arcadedb_server_native` (the other two of ArcadeDB's four versions), `surrealdb` and `surrealdb_server`, and `humemdb`. With the six that were there, the test runs ArcadeDB in four versions, ArangoDB, SurrealDB embedded and as a server, and HumemDB, next to SQLite with `vec1`, PostgreSQL with pgvector and Qdrant, as [#788](https://github.com/humemai/mmdbbench/issues/788) lists. That is 11 arms by two datasets (`caselaw1536` with cosine, `sift1m` with L2), 22 cells and 23 in the queue with the copy of the control. HumemDB, like `sqlite_vec1`, is an exact scan with no search breadth; the others calibrate their own breadth to the recall target of the registration. Registered in `experiments/vector_lane/PREREG-vector-lane.md` before any row of these arms exists. Published rows do not change.

## The E-core test (eload_ab) is amended before any valid data exists (2026-12-19)

The first timed run of `experiments/eload_ab` (humemai/mmdbbench#742) could not give a verdict and none of its numbers is used. Changed in `experiments/eload_ab/PREREG.md` (section 6): the arm B load, from one build loop (E cores busy 19 to 41%, rule 50%) to three staggered build loops with a warm-up that ends only when the E cores are measured busy (60% in 10 one-second windows, else the claim stops); the harness flags, from `--allow-foreign` in the smoke only to `--allow-foreign` in both arms and the smoke, with the kit's own checks in its place (arm B E cores at least 50% busy, arm A at most 5%, at most 0.25 cores of outside CPU on the P cores in either arm); the text cell, from `T02` on BEIR NQ (about an hour a run) to `T03` on the Cohere text set (well under 3 minutes); and new limits (a cell run over 900 s is killed and the claim stops, a first block that fails for a reason that repeats stops the claim). The bars of the verdict are unchanged.

## Every load has a limit of 1 h, and every untimed check of the queries has 300 s per query, both enforced from outside (2026-12-19)

On 2026-12-19 embedded SurrealDB ran one table query for 107 minutes in an untimed check, until it was stopped by hand ([#845](https://github.com/humemai/mmdbbench/pull/845)): the engine holds Python's interpreter for a whole call, so a timer thread of the same process never runs. The steps that had no limit are now bounded, and a second process enforces each limit ([#846](https://github.com/humemai/mmdbbench/issues/846)).

- One load with its index build has 3,600 s at the small size, the same for every database in every lane (text search had it since 2026-12-07). A load that passes it is stopped, its server container and volumes are removed, its partial store is deleted, and one record, `load_over_cap_<engine>.json` in the work folder, says `over cap` with the limit. The queries of that database in that lane are then `over cap` for the load: the solo or parallel pass writes one static row per cell with that outcome, and the analysis names the load, so nothing is silently missing. A store counts as loaded only when it has its `load.json`, which is written last. The limits are one table by size (`LOAD_CAP_S_BY_SIZE` in `experiments/time_limits.py`); a size that is not in it has no limit. The large size has 14,400 s since 2026-12-31 ([below](#how-the-limits-are-chosen-and-the-larger-sizes-get-theirs-before-they-run-2026-12-20)).
- The untimed check (`qualify`) of every lane has 300 s per query (`core.CAP_S`). A query that passes it is recorded as `over cap` in the lane's forms file, which is replaced in one step, and the check goes on with the next query. The graph lane keeps its own older mechanism for the same limit. Since 2026-12-31 each start of the check also has the step limit of its size ([below](#how-the-limits-are-chosen-and-the-larger-sizes-get-theirs-before-they-run-2026-12-20)).
- A limit that is only a timer thread of the process that works cannot be relied on for an embedded database, so the work runs in a child process and the parent, which opens no database, ends it when its deadline is past (`run_supervised`).

The limits change nothing that is timed, no query and no setting of a database. The load of ArcadeDB's native server with the documents took 7,775 s on a busy machine; it is repeated on a quiet one before the limit is applied to that result.

## The SurrealDB server gives its queries half of the cell's memory budget (2026-12-19)

In the untimed table check the SurrealDB server (4.1.0) refused Q3 and Q5 with "The query was not executed due to the memory threshold being reached", in a container of 24 GB. The cause is a default: from 4.0.0 all queries of a server together may hold `SURREAL_MEMORY_LIMIT` in sorts, groups, and joins before they spill to disk, and a query whose values cannot spill fails above it. Unset, it is 2 GiB whatever the container has ([vendor's page](https://surrealdb.com/docs/surrealdb/cli/env)).

- Every engine uses the same memory budget in the proportion its vendor recommends (PostgreSQL 25 percent shared buffers, DuckDB 80 percent, ArcadeDB 75 percent heap). SurrealDB's page names no share of a machine's memory. It sets this limit to half of the memory threshold when a threshold is given, so the harness sets it to half of the cell's budget, in every lane, for the server.
- The server's memory threshold itself stays off, as the server ships.
- The embedded package (3.0.0) has the same limit and the same default of 2 GiB (corrected 2026-12-24; this line said it has none). It ignores `SURREAL_MEMORY_LIMIT`, because it builds its datastore with an empty configuration. The core inside it reads `SURREAL_MEMORY_THRESHOLD` from the process environment and takes half of it as the limit, so the harness sets the threshold to the cell's budget before the store opens, in every lane folder. The package tracks no allocations, so the threshold itself refuses nothing there.
- The scripts of the earlier campaign at the top of `experiments/` set neither variable.
- The lifecycle lane's kill cells started their in-process worker without the cell's memory cap (found in review), so the embedded ArcadeDB ran there without its heap of 75 percent of the cap too. Every start and restart of the worker now gets it. No timed row exists.
- The queries of the server that were refused or passed the time limit are checked again before anything is timed. No timed row exists.

*Note of 2027-01-01: the ArcadeDB heap of 75 percent named above no longer holds for new runs. It is half the budget, capped at 26 GiB ([JVM heap policy](methodology.md#jvm-heap-policy-for-new-runs)).*

## Every listed database answers every query of its models, and a flaw is reported to its project (2026-12-20)

**One exception since 2026-12-26:** [ArcadeDB is not measured in the table lane](#arcadedb-is-not-measured-in-the-table-lane-2026-12-26).

The benchmark compares how fast databases give the same answer, so a missing query has to mean that the database cannot do it, not that the benchmark did not write it ([#851](https://github.com/humemai/mmdbbench/issues/851)).

- Every database of the list ([#788](https://github.com/humemai/mmdbbench/issues/788)), multi-model or reference, answers every query of the models it is listed for, in the language its vendor recommends for that model. The query text may differ between databases. The answer may not: it is checked against the same reference answer, and a rewrite is named in its cell.
- `cannot express` stays only where the documented language of the pinned version has no way to do it.
- Every database gets equivalent index support, chosen by measurement, and the row says what was built and how long it took (rule F14 of [FAIRNESS.md](https://github.com/humemai/mmdbbench/blob/main/experiments/FAIRNESS.md)).
- A flaw found in a database is reported to its project, so that it can be fixed. Before that it is reproduced on the newest release without this harness, and the project's existing issues are searched. The report says that it was found while building MMDBBench, and that its author works on ArcadeDB and maintains HumemDB. A missing feature is not a flaw.

## How the limits are chosen, and the larger sizes get theirs before they run (2026-12-20)

There are three limits, the same for every database, on every machine, and for any number of cores:

| Limit | What it bounds |
|---|---|
| 300 s | one query or request, timed or in the untimed check |
| 1 hour (3,600 s) | a small step: a load with its index build, a whole cell, and every other step that starts a database |
| 4 hours (14,400 s) | a large step: the same kinds at the large size |

They hold for every step that starts a database, the untimed preparation included, and each one is enforced from outside the process that does the work (2026-12-31, [#174](https://github.com/humemai/mmdbbench/issues/174)). A step over its limit is ended with everything it started.

The untimed answer check (`qualify`) has no limit on the whole check, because a database that misses many queries would lose the fast ones after them. Each start of the check's process has the step limit of its size. When a start passes it, the process and its per-run server are ended, the answers on file are kept, and a new process goes on with the queries that are not on file. When a start that was ended this way put no new query on file, the check stops and writes one record. The queries with no answer on file are then shown as `over cap`, as for a store that could not be opened.

A limit is there to end a run that hangs or is hopeless. It is not there to wait for every database. The rule for the load uses a median, so one very slow database cannot stretch it: however slow that database is, the median moves by one place in the order at most.

- **Load with its index build:** five times the median load of all databases, for the data model whose median is the slowest, rounded to whole hours. One limit per size, the same for every database and every model that loads its store once. A build that was stopped by a temporary limit counts as slower than every finished one. If half or more of the builds of a model were stopped, its median is unknown: the temporary limit is raised and those builds run again.
- **One query:** 300 s at every size that has a limit today. It is a fixed choice: a person would not wait longer for one answer. [LSQB](https://github.com/ldbc/lsqb/blob/main/duckdb/client.py) stops a query at 300 s too.
- **Vector:** the same two limits as every lane, apart from each other and enforced from outside the run (2026-12-22, #881): the load with its index build (3,600 s at the small size) and the whole cell (3,600 s), the load being part of the cell. A cell that passes either ends as `over cap` at its first such run, and is not run again (#866, #869). The former limit of 7,200 s for a whole run, and the three tries of a run that hit it, are gone; the driver keeps only a last resort for a run that outlived its own supervisor, which ends the same way.
- **Lifecycle:** the load is part of the cell, so it counts against the limit of the whole cell (3,600 s at the small size).
- A run over its limit is shown as `over cap` (in the vector rows: `did not finish`), which is a result.

**The small size has 1 hour.** The 73 loads recorded for the next small pass, made while other work ran on the machine, cover the table, document, graph, text search, time series, and key-value models (no vector load is recorded yet; their first untimed builds show, before the timed pass, which vector builds are over the limit of 3,600 s, and the limit does not move for them). Documents have the slowest median, 14.3 minutes, so five times it is 72 minutes, which rounds to one hour. 72 of the 73 loads are under the limit. The one over it is ArcadeDB's native server with the documents (7,775 s); it is repeated on a quiet machine ([#846](https://github.com/humemai/mmdbbench/issues/846)), and the limit does not move for it. The ten small cross-model loads of 2026-12-27 on the EX63 all finished, in 161 s to 2,712 s with a median of 928 s. Five times that median is 77 minutes, which also rounds to one hour.

One hour is also a published limit. The [LDBC Graphalytics paper](https://www.vldb.org/pvldb/vol9/p1317-iosup.pdf) (Iosup et al., PVLDB 9(13), 2016) says: "Graphalytics defines a service-level agreement (SLA): generate the output for a given algorithm and dataset with a makespan of up to 1 hour. A job breaks this SLA, and thus does not complete successfully, if its makespan exceeds 1 hour or if it crashes". Its hour includes loading the graph and does not include converting the data beforehand. Our load limit also includes the index build.

**The large size has 4 hours (2026-12-31, [#174](https://github.com/humemai/mmdbbench/issues/174)):** 14,400 s for one load with its index build, for a whole cell, and for every other step that starts a database, for every database and every data model. One query keeps 300 s.

- **Why not ten times the small limits.** That was the figure from 2026-12-21 (36,000 s). A few hopeless loads could then hold a host for most of a day, and the large data is only up to about ten times the small data. In the small runs on file (tables, documents, cross-model, and lifecycle), every test takes under 10 minutes, so even ten times that is under 2 hours. A key-value test has its own limit of 2 minutes.
- **The step it follows.** The [Graphalytics specification v1.0.5](https://arxiv.org/pdf/2011.15028), Table 3.1, gives S 15 minutes, M 30 minutes, L 1 hour, XL 2 hours, and 2XL and larger 3 hours. From S to L is about ten times the data and four times the time. Four hours is our extension of that step from our 1 hour, not a number that they publish, and their limits grow more slowly above XL.
- **What others do.** The [DuckDB Labs benchmark](https://github.com/duckdblabs/db-benchmark/blob/main/_control/timeout.csv) gives ten times the rows two to three times the time. [LSQB](https://github.com/ldbc/lsqb/blob/main/duckdb/client.py) stops a query at 300 s. Vector benchmarks are more generous, because they publish one build per index: 2 hours per run by default in [ann-benchmarks](https://github.com/erikbern/ann-benchmarks/blob/main/ann_benchmarks/main.py), 12 hours per build in [Big ANN 2023](https://github.com/harsha-simhadri/big-ann-benchmarks/blob/main/neurips23/README.md), and 24 hours or more in [VectorDBBench](https://github.com/zilliztech/VectorDBBench/blob/main/vectordb_bench/__init__.py).
- **What was known when it was set.** No large load had finished and no large row existed. Untimed loads of SIFT 10M had been running for about an hour under the old limit, and their progress suggested that the slowest ones (ArcadeDB and embedded SurrealDB) would need more than 4 hours. The limit follows from the reasons above and is the same for every database. A load that passes it is shown as `over cap`. Where an untimed load was left to finish, its time is reported next to that.
- The figures are in one file, `experiments/time_limits.py`. An adapter waits longer than any of them for its own calls, so a slow load ends as `over cap` and never as an error of the adapter.

**The same rules inside a step, for every database (2026-12-31, [#174](https://github.com/humemai/mmdbbench/issues/174)).**

- One query or request has 300 s. Server-side time limits and lock waits are set to 300 s where a lower default would end a request first. Qdrant is one such server: by default it ends a search after 60 s, so every Qdrant server the harness starts gets `QDRANT__STORAGE__PERFORMANCE__SEARCH_TIMEOUT_SEC=300`. MongoDB ends a transaction after 60 s and waits 5 ms for a lock inside one, so every MongoDB server gets `transactionLifetimeLimitSeconds=300` and `maxTransactionLockRequestTimeoutMillis=300000`. ArcadeDB waits 5 s for a commit or explicit lock, 60 s for one while it builds an index, and 30 s in its query queue, so every ArcadeDB start, server or embedded, sets `commitLockTimeout`, `explicitLockTimeout`, `index.buildCommitLockTimeout`, and `queryQueueTimeout` to 300000 ms. Elasticsearch answers with a part of the result when a shard fails, so every Elasticsearch server gets `search.default_allow_partial_results=false`, and such a request fails. ArcadeDB's server cuts an answer at 20,000 rows unless told otherwise, and every HTTP client of it rejects a cut answer. A served client waits 330 s for one reply, so that the limit fires first.
- A wait inside a step is never shorter than the step limit. This covers index builds, a green cluster or collection, and time series compaction. A wait that ends without the state it waits for is an error.
- The first answer after a kill in the lifecycle lane has 300 s.
- No client sends a failed request again. Automatic retries of the Redis, MongoDB, ArangoDB, SurrealDB, and ArcadeDB clients are off. A SurrealDB call that finds its connection dropped fails, the next call opens a new connection, and the row counts the reconnects. Retrying a write conflict is a different thing: it is part of a workload and stays.
- MongoDB drivers still send a failed `commitTransaction` or `abortTransaction` once more. Their specification does not let a client turn that off.

## The efficiency cores stay idle while a pass is timed (2026-12-20)

This replaces the part of the decision of 2026-12-12 that lets the efficiency cores do untimed work beside timed runs of a pass. The test of [#742](https://github.com/humemai/mmdbbench/issues/742) (`experiments/eload_ab`, registered before the run) compared cells on the performance cores of the mini with idle efficiency cores and with a build running on them:

| Cell | E-cores idle, 2 runs | E-cores loaded, 2 runs | Change | Allowed change |
|---|---:|---:|---:|---:|
| document, SQLite, `D09` | 37.26 s and 14.09 s | 14.58 s and 14.45 s | -43.5% | 90.2% |
| graph, DuckDB, `G06` | 580.1 ms and 589.1 ms | 716.6 ms and 717.9 ms | +22.7% | 2.0% |
| key-value, SQLite, workload C, 1 client | 160.14 s and 141.09 s | 142.19 s and 141.22 s | -5.9% | 12.6% |
| table, SQLite, `q01` | 72.79 s and 61.04 s | 65.14 s and 65.27 s | -2.6% | 17.6% |
| time series, DuckDB, `single-groupby-1-1-12` | 86.0 ms and 84.0 ms | 96.6 ms and 99.5 ms | +15.3% | 2.4% |

Two of the five cells that could be judged got slower by more than the allowed change, and the rule needs every cell to pass. No run throttled, so heat is not the cause. The other three passes say little: their first run with idle E-cores was slower than the second, by up to 2.6 times, which makes the allowed change very wide. The text search cell has no valid block, because other programs used more of the P-cores than the rule allows.

Loads, builds, data generation, and correctness suites therefore run before or after a timed pass, not beside it. A pass still has no cells on the efficiency cores. A timed comparison whose arms all run on efficiency cores is allowed when no pass is timed on that host. The result is from one host with two core types and says nothing about a host whose cores are all of one kind.

## ArcadeDB answers the 22 table queries in its own SQL over record links (2026-12-20)

**Replaced on 2026-12-26** by [ArcadeDB is not measured in the table lane](#arcadedb-is-not-measured-in-the-table-lane-2026-12-26).

This stands next to the decision of 2026-12-08 on the table lane's ArcadeDB classes, which left 20 of the 22 queries `cannot express`. That entry stays as written: it describes the standard SQL text, which answers 2 of the 22 (Q1 and Q6) in ArcadeDB, and it is still true of that text. [#851](https://github.com/humemai/mmdbbench/issues/851) adds a second form for the other 20, in the way ArcadeDB recommends for references between records.

- The load of the table lane stores each TPC-H foreign key a second time as a record link (`LINK OF` properties: orders to customer; lineitem to orders, part, supplier, and partsupp; partsupp to part and supplier; customer and supplier to nation; nation to region). The plain key columns and the indexes stay. Parents are loaded first, and a child row carries the record id of each parent, read back by the parent's unique key after the parent table is stored. The load time and the stored size of the row include the links, and the row names the layout (`layout` and `links` in the load record).
- The 20 queries are hand-written ArcadeDB SQL in `experiments/table_lanes/table_arcadedb_queries.py`: dotted link paths in projections, `WHERE`, and `GROUP BY`; a sub-select in `FROM` with a `WHERE` on its alias for `HAVING`; `IN (SELECT ...)` for semi-joins; `LET` for a scalar over the whole set; a correlated sub-select on an indexed column for the rest. The four versions (embedded and server, JVM and native) share the text. Nothing is joined in Python.
- The lane tries its standard forms first and `sql-links` last. The first form whose answer equals the oracle's is kept, so a wrong answer is never accepted, and the row names the form. On the SF 0.01 stand-in all 22 queries answer in each of the four versions.
- The row says that the load stores links. A sentence under the table says that the standard SQL text alone answers 2 of 22.
- A write cell that inserts a row (`insert`, `tpch_rf1`) stores its links too: the statement finds each parent by its unique key. An application that keeps links has to do the same, so ArcadeDB's write figures carry the cost of the layout that its queries use.
- No timed run has used this form yet, and no published figure or row changes.

## Text search is timed on a fixed sample of 200 judged questions, and a whole query cell has a limit of 1 h (2026-12-20)

One T02 cell took about 10 hours (3,452 judged questions, 17,260 searches: a warm-up pass, three timed passes and one untimed top-100 pass, at about 2 s each), so the timed small pass of 24 hours, every cell three times, could not finish ([#857](https://github.com/humemai/mmdbbench/issues/857)). In the calibration, the T02 cells of six engine configurations were stopped after 5.1 to 9.4 hours and held all six worker places.

- T02 and T08 are timed on one fixed sample of 200 judged questions, drawn once with the seed of the study, identical for every engine, configuration, pass and repetition, and the same for both classes. Its identity (a SHA-256 of the question ids) is on every row. A dataset with fewer judged questions uses all of them. Three passes still give 600 timed searches for a run.
- nDCG@10, recall@100, the untimed top-100 pass and the run file use the same 200. The scores say "of 200 judged questions", never "of every judged question". One untimed comparison of the sample's scores with the scores of all questions, on one fast engine, goes on the page (`text_search_cli.py sample-check`).
- A whole query cell of the text search lane has 3,600 s at the small size, equal for every engine, enforced from outside the process that runs it. It extends the mechanism of the limits of one query and of a load (the cap file and the driver that ends the run, its descendants and its server): one more entry in the same file, one more step in the same driver. A cell over it is `over cap` with `cap_scope: cell`, a result like the other time bounds and not a fault. The vector and lifecycle lanes keep their 7,200 s per cell. The large sizes have no figure yet; it comes with [#174](https://github.com/humemai/mmdbbench/issues/174).

Registered in `experiments/text_search_lane/PREREG-text-search-lane.md` (amendment of 2026-12-20) before any timed run uses it.

## Internal passes run the small size; a published run puts both sizes in one pass, and the small size repeats while the large cells run (2026-12-21)

For EX63, see the [separate large-study proposal](#proposed-cpu-allocation-for-large-tests-on-ex63-2026-12-27). The current small study runs by itself.

The owner decided on 2026-12-21 how the two sizes are run. Work for the project itself (checking a fix, tuning a lane, finding a regression) runs the small size only, and its rows are never a run's figures. A published run puts both sizes in one permuted parallel pass, so the figures of each size, and the ratio of one engine's large figure to its small one, come from the same window on the same host.

- Every cell of both sizes runs on the same number of cores, set per host; memory decides how many cells run at once.
- The large cells are queued first, and the small cells fill the free workers for the whole pass, so cells of both sizes run beside each other from the start to the end.

The fixed sample size in [#1081](https://github.com/humemai/mmdbbench/issues/1081) supersedes both repetition rules below.

- The large size keeps C5: 3 valid repetitions, 5 when the first 3 spread by more than 5 percent.
- The small size runs in whole rounds: a round is every small cell once, in a new permutation. Rounds keep starting while large cells run, and a round starts only when its estimate ends before the last large cell is expected to end. Every small cell gets every round, at least 3, and C5's spread rule still adds runs to a cell whose first 3 spread by more than 5 percent. Each table prints the n of its size.
- A small figure is computed over all its valid runs, by the same rule as any cell (the geometric mean of each metric over its valid runs).

Why: a large pass takes several times as long as a small one. Run apart, the two sizes would be measured on different days, and the comparison of one engine across sizes would include the host's state. Run together with the same n, the small cells would end in the first hours and the rest of the pass would be large cells only. Whole rounds of small cells keep the host full, keep both sizes beside each other throughout, and give every small cell the same n.

## The engine classes of the lifecycle, key-value, and time series lanes (2026-12-22)

An audit of the engine classes before the first pass on them ([#879](https://github.com/humemai/mmdbbench/issues/879)) found faults that would have made a number wrong or missing. The rules below are decided; the registrations of the three lanes carry the dated amendments.

- Every served engine's client waits 330 seconds for one reply, above the 300 second query limit plus the grace. An operation that passes the query limit is `over cap`, never `error`.
- A recovery or restart time contains only the database's own work: from the start of the database's own process (a served engine: the container's own start time, `State.StartedAt`), or of the open call when it runs inside the worker (an embedded engine), to the first answer. The harness's probes, compactions, and checksums are asked once, when the life is created. The Docker commands are a field of their own. A kill is dated by the container's own end time.
- Every PostgreSQL-based class gets the vendor's memory rule: 25 percent shared buffers, 75 percent effective cache size.
- Redis reports the server's memory like the other served engines, and the timed phase starts only when no append-only rewrite and no snapshot is running. Its `save` points stay at stock and are recorded.
- TimescaleDB's first form is what TSBS generates for it; the common text is the second form.
- The key-value lane records wall throughput next to the active-time figure, and its latency is service time in a closed loop.

## A pass reports every scheduled cell with its outcome, and a bad run is invalid for its own reason or censored, never averaged (2026-12-22)

The owner decided on 2026-12-22, from the audit of #878, what the parallel pass does with the runs that are not plain answers. A wrong answer makes the run invalid for its own reason: the cold answer and every timed repetition are checked, the cell stops after three such runs, and it is in the result with the outcome `wrong` and no figure (in the lifecycle lane a wrong answer is the finding, so the row stays valid and carries no timing figure). A run over its limit, not finished, or out of memory at the cell's full cap is a finished run, and the first such run settles the cell: no further run of it starts, in the pass, in a restart, in any lane (a wrong answer stays at three runs); the result lists every scheduled cell with its outcome and its number of runs per outcome, and when one of the runs that are used is censored the cell shows that outcome and no figure. The 3-or-5 spread rule then does not apply. A cell the pass does not run (`cannot express`) gets its static row from the pass itself, since the kit has no solo step.

The memory limit of a timed run is 1.2 times one calibration peak, a guess. The first end for memory below the cell's full cap puts the cell back in the queue at the full cap, for every engine alike, and is not one of the cell's own invalid runs; an end at the full cap is the outcome `out of memory`. The `strict` check cells go into the pass like other cells (they replace the solo n=3 of the older registrations, which no kit ran). Helper containers of the harness run on the cell's cpus with its quota, and foreign load is read over the timed part with one threshold of 0.5 busy core for every lane (the vector lane read 1.0 over the whole run, setup and copy included). A run whose own row says it is invalid (a failed cache drop) keeps that reason. A cell broken by three runs invalid for their own reason shows its outcome (`broken`, or `wrong`) and the reasons, and no number, even when one of its runs was valid. In the vector lane a run under recall 0.95 gives no speed and `not reached` is a finished run; the minimum and mean recall stay on the figure.

Registered in the amendments of 2026-12-22 of every lane's `PREREG` file. These rules replace three older ones: "the check cell runs solo, n=3, never in the parallel pass", "out of memory makes a run invalid" and "over cap breaks the cell after three runs" (vector lane), and the vector lane's 1.0 core.

## Calibration is one queue, a restart repeats nothing, and a row says what made it (2026-12-22)

Calibration used to run lane by lane, each lane alone on the budget, with a peak written only when its block ended; its wall times were thrown away; a restart started every job again; and nothing on a row said which build wrote it. Now calibration is one queue over all lanes with the largest limits first, in two steps (a first limit, then the cap for the cells that reached 95 percent of it or failed). The vector lane has the same two steps (8 GiB first) and charges a served cell for client and server. Peaks are saved as each run ends. The wall times of calibration runs feed the plan (balance, control cell, classes). A restart skips finished runs. Every row carries the harness commit, engine version and image, and a resume or analysis over a mix is refused with a message that says what to do. The commit is the env `MMDB_HARNESS_COMMIT` (the small-pass kit sets it from `HARNESS_SHA` in every phase) or HEAD of the harness's own root (the folder that holds `experiments/`, never a parent folder); a timed data run with no known commit is refused at its start (a smoke run is not). A cell that has no peak after the first step runs again at its cap, in every lane. An engine's stated smallest memory limit (`memory_floor_mb`) is applied where the queue computes a cell's need, in calibration and in the timed pass, not only when the run starts. No engine setting changes.

## Memory, disk, and CPU mean the same for every kind of database (2026-12-22)

The lanes of the next pass reported `memory.peak` of the client scope plus the container as the memory of a run: it counts the file cache, so an engine that reads 1 GB looks like one that holds 1 GB, a copy of the store costs twice its size, a JVM is its heap setting, and a copy made inside the client's scope charged embedded engines but not servers. A row now has two memory figures from one sampler (`Meter`, once per second): owned (anonymous plus shared memory, client and containers added at one tick) and file cache (apart, never added). The harness's own work is before the window the peaks cover, and the last sample is before the close. The limits, the queue, and the calibration still use the cgroup peak with the cache, because the kernel enforces that; only what is reported as memory changed, and the two names are never mixed. Disk is one number: allocated blocks after a clean close, one helper for files and volumes (not the apparent length, which counts a preallocated log in full). CPU is client plus server over the timed parts only, with cores used: the clocks are read right outside the loop whose wall time is the reported metric (not over the whole body, which holds state scans, warm-up and read-backs), pairs add up, per operation means per timed operation, and the client is read from its scope's `cpu.stat` (children included) when the marked parts are on average at least 0.1 s long, else from `getrusage` (the scope's counter moves only at scheduler ticks), `cpu_source` says which. A lane without a clean window (key-value, lifecycle, ingest cells) prints no CPU figure. Heap or buffer-pool settings stay beside the memory figure with the rule that chose them. Not changed: the sampler runs in the cell process (it costs about 41 microseconds per reading, once per second), the figures of the old harness stay what they were, and promises of a server's memory after a restart or the heap after a forced collection are withdrawn in `docs/next-design.md`.

## The graph lane writes (2026-12-22)

Every cell of the graph lanes read. Graph OLTP now also adds a message with its relationships, upserts a person, changes a property of a person and of a friendship, removes a friendship, and removes a person with everything that hangs on it, one transaction per operation, at `bounded`, with one `strict` check cell for the lane, and the state is read back and compared with the expected graph. The inserts and deletes are in the shape of LDBC SNB Interactive v2 and are not LDBC operations. This replaces the sentence of the entry of 2026-12-05 that graph OLTP times no delete. ArcadeDB's write cells run without the Graph Analytical View, which `UPDATE MODE OFF` does not keep current. Rules: `experiments/graph_lanes/PREREG-graph-lanes.md`, amendment of 2026-12-22 (#896).

## The text lane changes and deletes documents, and every engine finds a document by an index on its id (2026-12-22)

A text index can be good at inserts and still return a deleted document or the old words of a changed one, so the lane now times changing the text of a document and deleting one, and shows no time when a search does not show the change ([#897](https://github.com/humemai/mmdbbench/issues/897)). An operation by id needs an index on the id, or it times a scan of the collection. ArcadeDB and the FTS5 arms (SQLite, HumemDB aligned) had none, so their loads now build one, counted in the load time, and their inserts keep it up to date. Searching again after many changes is not part of this.

## The time series lane times appends in small batches (2026-12-22)

The lane loaded in bulk and then only read, while real collectors add readings all the time. The new cell `append` (#908) adds the next time steps of the same TSBS run, one transaction per step with all hosts, at most 1,000 steps or 120 s, on a copy of the loaded store, in each vendor's documented form for steady small writes. The step count is the same at both sizes, so a step grows with the number of hosts. No late data, no options, and no queries beside the writes. Registered in the amendment of 2026-12-22 of `PREREG-time-series-lane.md`.

## Eight clients in the table, document, and text lanes (2026-12-22)

The design said 1, 4, and 16 clients for the query lanes and it was not built. The next pass runs 1 and 8 clients on a few short operations: point read and read-modify-write (table), read by key and change by key (document), and one short search (text: `T02` on NQ, a judged question as the OR of its words, because the BEIR sets have no single-term class; `T01` on the Cohere set). Vector search and a graph read are not in this change: the vector lane has one row per engine and dataset and builds its index inside that run, so an eight-client search has to share the build without changing the memory figures of the one-client row, and the graph engines need their own client sessions. The rules are registered in the three lanes' PREREG files (amendments of 2026-12-22). Part of [#898](https://github.com/humemai/mmdbbench/issues/898).

A worker of the mixed pass is two threads of one fast core. Eight clients and a server on one core cannot show what a server gains from many cores, and the test would favour embedded databases, one of which I maintain. So every 8-client cell, the three key-value ones included, runs in a second, short part of the pass: the same queue a second time over only those cells, on bigger workers of three fast cores each (who picks the cores: the entry of 2026-12-23 below). The first part runs every one-client cell as before. The same 3 runs, 5 when spread. The peak calibration stays one run per cell. One client has one fast core and eight clients have three, so a database is compared with other databases at 8 clients and never with its own 1-client row. The A/A copy of a lane is always a one-client cell, so the second part has no copy of its own. The CPU figure of an 8-client cell of the table, document, and text lanes covers one window, from the common start to the last client's end, read from the cell scope's `cpu.stat` (which holds the client processes) plus the containers; the 8-client key-value cells have no CPU figure, like the one-client ones.

## A lane is called OLTP only when it adds, changes, and deletes (2026-12-22)

A lane that only reads single records was called OLTP before, which promised more than it measured. From the next run on, a lane is OLTP only when it times adds, changes, and deletes, each in its own transaction, with the state checked afterwards. [What is tested](coverage.md) lists every kind of work per part of the benchmark, with the file that does it or the open issue, and a check in CI fails when the list and the code differ ([#900](https://github.com/humemai/mmdbbench/issues/900)). A kind of work that is not tested stays on that page as not tested. The published run 26.12 keeps its lane names and its text.

## A lifecycle loss older than a time window is reported, not called wrong (2026-12-22)

At `bounded`, a kill may lose the last operations before it. The lane failed a kill whose oldest lost write was older than the engine's documented window plus 100 ms, and MongoDB failed that way once on a slow shared CI runner ([#915](https://github.com/humemai/mmdbbench/issues/915)). A flush interval is how often a flush starts, not a promise of a maximum age, because the flush takes time, so one slow flush would have called a database `wrong`. From the next run, a clean prefix older than a time window, but not older than ten times that window, keeps the cell answered, and the row, the verdict, and the printed tables show the oldest lost age with the flag `older than its documented window`. A loss older than ten times the window, a state that is not a prefix, a torn operation, a returned deleted row, any loss at `strict`, and any loss of an engine with no window stay `wrong`. A count window (Memgraph) is judged as before, because a slow host does not stretch a number of transactions. Rows recorded before the amendment keep their judgement. The amendment is in the lane's preregistration.

## NQ runs every text query type that needs no judgments (2026-12-22)

[#916](https://github.com/humemai/mmdbbench/issues/916). The pass schedules one text data set, NQ, and NQ had only the multi-term OR (`T02`) and the hybrid search (`T08`). The single term, AND, phrase, exact total, filter, and prefix types belonged to the Cohere text, which no kit schedules, so the pass would have had no figure for them. These types need no relevance judgments: their queries are drawn from the passages and their answers are checked against sets that our own program computes. So NQ runs them, in the aligned configuration only, with the numbers of bindings of the registration. No second data set and no second load is needed. The amendment of the same date in `experiments/text_search_lane/PREREG-text-search-lane.md` has the rules.

## The hybrid text search uses 250,000 passages of NQ at the small size (2026-12-22)

[#887](https://github.com/humemai/mmdbbench/issues/887). The hybrid class (`T08`, BM25 and vectors in one search) stays, because it is a main reason to pick a multi-model database. Loading all 2,681,468 NQ passages with their vectors did not finish within 1 hour on the first two databases tried. So the small size of `T08` is a fixed part of NQ: every judged passage and others drawn once with the seed of the study, 250,000 in total. The questions and the published vectors are the same, and every relevant passage stays in, so nDCG@10 and recall stay valid. The figures compare databases with each other, not with published results on the full set. The full set is the large size of `T08`. The other text query types keep the full NQ text. The amendment of the same date in `experiments/text_search_lane/PREREG-text-search-lane.md` has the rules.

## Text search: one word rule, AND and filter queries that match enough, and whole sets checked once (2026-12-22)

[#922](https://github.com/humemai/mmdbbench/issues/922). On the real NQ passages a few correct answers would have been called `wrong`, because a few rare characters were split differently by the benchmark's rule and by some indexes. So the rule now lowercases one character at a time, and every database whose own analyzer splits differently (SQLite, HumemDB, and SurrealDB) indexes the benchmark's own list of words in the aligned configuration, as ArcadeDB and ArangoDB already did. The vendor configuration keeps each database's own tokenizer. The AND query and the filtered query matched 1 and 3 passages at the median, which hardly tests anything, so each of their bindings now matches at least 20 and holds no stop word (`of`, `the`). The comparison of whole match sets moved from every timed run to `qualify`, which runs once per database, because on NQ it took over 10 minutes per run. The timed runs still check every count and every top 10. The amendment of the same date in `experiments/text_search_lane/PREREG-text-search-lane.md` has the rules.

## The workers of a pass follow from the cores of the job (2026-12-23)

Changed 2026-12-24: a cell is no longer pinned to cores of its own, see the last entry about that.

[#934](https://github.com/humemai/mmdbbench/issues/934). Nobody types the cores of a worker. A worker is whole physical cores with all their hardware threads, one core for a one-client cell and three for an 8-client cell, taken from the cores the job was given (`HUMEM_HOST_CPUS`, else the process affinity) by `experiments/worker_sets.py`. All workers use one kind of core, as Linux lists them (`cpu_core`, `cpu_atom`): the performance cores when the job holds any. What does not fill a worker, the other kind, and a core of which only some threads were given stay idle, and the output names them. The pass refuses to start when too few whole cores are left. `QUEUE_WORKERS`, `QUEUE_WORKERS_CLIENTS`, `--workers`, and the small-pass kit's `WORKER_CPUS` are removed, with no override.

## A limit passed beside other jobs is tried once more (2026-12-24)

[#794](https://github.com/humemai/mmdbbench/issues/794#issuecomment-8019123338). The untimed loads and query checks run beside other jobs, which makes them slower, and a limit should judge the database and not its neighbours. So a load or a query check that passed its limit on a shared machine is repeated once with all fast cores to itself, and the second outcome counts, for every database and every lane. The limits stay. A step that ended inside its limit is not repeated, because neighbours can only have made it slower. The first outcome stays on file beside the second. The repeats run after all loads and before the first timed step, and no timed row existed when this was decided.

## Every database server gets ten minutes to start (2026-12-24)

[#794](https://github.com/humemai/mmdbbench/issues/794). The harness waited between 60 and 300 seconds for a server to answer after its container started, and the wait differed between databases. In an untimed load on a shared disk, PostgreSQL's first start took 122 seconds against a wait of 120, so the load failed although nothing was wrong with it. All servers of the lanes now get the same 600 seconds, except in the lifecycle lane, where the wait after a kill is part of what is measured and stays as it was. It is a bound for a server that never answers, not a result, and the limits of a load, a query, and a cell stay as they are.

## The author sets up every database and publishes the setup (2026-12-24)

[#794](https://github.com/humemai/mmdbbench/issues/794). The draft rules had a review issue per database before its first timed run, and a fix window of 30 days before publication. Both are dropped, and the rules are frozen before the first timed row without waiting for an outside review. As in other benchmark papers, the author sets up every database from its public documentation and, where that says nothing, from public answers of its developers (for example in its issue tracker) or from its source code, and every setting, schema, index, and query text is published, so anyone can check them. What the fix window protected stays in another form: a failing cell is published as it stands for every database, HumemDB and ArcadeDB included, and a fix in a database counts only as a new tagged release. An error in a setup is corrected for any database by the same rule, and the cell is rerun on the same release; the changelog keeps the earlier result and the reason. The step that shared gaps and unfavourable figures with the maintainers before publication is dropped as well, also where an older entry on this page names it (LadybugDB and LanceDB). The code that joins the databases of the composed stacks is published and no longer shown to a maintainer of each product before the run. A durability class that rests on one count, as LanceDB's does, is published as unconfirmed. No timed row existed when this was decided. The changed rules are E1, E2, E5, and decisions 10 and 18 in [the preregistration](preregistration-draft.md#engines-we-maintain).

## A cell is not pinned to cores of its own (2026-12-24)

[#975](https://github.com/humemai/mmdbbench/issues/975). The owner's rule: a job asks for a core type and a number of cores, never for chosen cores, and that holds inside a pass too. So a worker of the shared queue is now a slot. The number of slots and the share of each still follow from the cores of the job (the entry of 2026-12-23): one physical core with its threads for a one-client cell, three for an 8-client cell, one kind of core only. Every slot is placed on all usable cores of that kind, and its share is a CPU quota. This replaces the pinning in the entries of 2026-12-14 and 2026-12-17.

The queue gives the share to the cell in `MMDB_CELL_CORES`, in calibration runs and timed runs alike. Every quota and every pool setting that the harness derives from the cores of a cell reads it. An engine that sizes its pools itself has to read the quota; an engine that reads only the affinity of its process now sees all cores of the placement.

What guards it:

- The quota period is 10 ms instead of 100 ms, so a held-back cell waits some milliseconds. The period is fixed and the same for every engine, in every scope and container of a timed or calibration cell.
- Every result row of a lane that marks its timed part records what the quota did there: `cpu_nr_periods`, `cpu_nr_throttled`, and `cpu_throttled_ms`, summed over the client scope and the server containers. A cell without a readable cgroup records none.
- Every such row also records `cpu_cores_used_mean`, the CPU seconds of client and server over the timed part divided by its wall time, and `mixed_pass.py analyze` lists the runs that used more than the share. It is information and never makes a run invalid. The key-value lane now marks its timed part, after the warm-up of its clients, so its rows have these fields and a CPU figure. This replaces the sentence of 2026-12-22 that the 8-client key-value cells have none. Lifecycle and ingest cells mark no timed part and record none.
- The thread audit (`experiments/audit_cell_cores.py`) has to run again with a placement wider than the quota before the first timed run. The audit of 2026-12-17 ran every engine pinned, so it does not show what an engine does now.

The client processes of a served cell and each of its server containers have a quota of the share each. Pinned, they had to share the same cpus. There is no common quota, because one over a scope of a user and a container of the Docker daemon needs root. So the server of a served cell is allowed what an embedded engine is allowed, as when an application runs beside a database. A one-client cell waits for its server, so the two together stay near one share. Eight clients and their server are busy at once, so the 8-client part has as many slots as two shares fit into the placement, at least one: on 12 cpus one cell runs at a time, its clients on a quota of 6 and its server on a quota of 6. That part has no neighbours and nothing to balance. A mixed pass started without `--part` refuses 8-client cells beside one-client cells. A lane's own pass does not, so run 8-client cells there only as a smoke test.

Changed 2027-01-01: a test with a client count now has one quota of two cores for the server and all clients, and four run at once. See [the entry of that day](#tests-with-a-client-count-two-cores-each-four-at-once-2027-01-01).

The other known cost: two one-client cells can run on the two threads of one core for a moment. The changing neighbours and the 3 to 5 runs of a cell cover this.

How each engine of the pass sizes itself when it is placed on more cpus than its share (thread audit, share 2, on placements of 4 and 12 cpus). The audit is `experiments/audit_cell_cores.py --share` and is repeated on the benchmark host before the calibration.

| How it sizes itself | Engines |
| --- | --- |
| Follows the quota | ArcadeDB in all four forms, Neo4j, Elasticsearch, Qdrant |
| Set by the harness from the share | DuckDB, LadybugDB, ArangoDB (server cores, thread pools, and `OMP_NUM_THREADS`) |
| Fixed number | PostgreSQL (defaults), SurrealDB (16-thread pool), Redis (one I/O thread, its default; its search workers follow the host, but no lane of the pass uses its search), SQLite and HumemDB (one thread) |
| Sees all cpus of the placement | MongoDB (no setting for it, its thread count did not change with the placement), TimescaleDB (writes its settings when the store is first created, so they come from the load and are the same for every run) |

ArangoDB started 8 more threads on 12 cpus than on 4 until `OMP_NUM_THREADS` was set to the share, in every lane. Two pools still have the size of the host at every placement, and had it while cells were pinned: the V8 workers of ArangoDB (one thread fewer than the host has) and the `prefetch` threads of MongoDB. The quota holds both.

No timed row existed when this was decided.

## The printed figure is the median, and the geometric mean stays inside the checks (2026-12-24)

[#794](https://github.com/humemai/mmdbbench/issues/794). Two entries above speak of the geometric mean as "the figure of a cell" (2026-12-14 and 2026-12-21), while the entry of 2026-08-13 and the page code print the median. This settles it for every lane: the page prints the median of the valid runs (3, or 5) with the lowest and the highest run, and the comparison rule B1 reads those medians before they are rounded for print. The analysis also computes the geometric mean, for the A/A control and the run index only. The rule for how many runs a cell needs does not change. No timed row of the next pass existed when this was written.

## One release with the code, the rules, and the results (2026-12-24)

[#794](https://github.com/humemai/mmdbbench/issues/794). The drafts asked for a tagged release with a DOI before the first timed row, and a second release with the results. Run 26.12.1 gets one release, after the runs, with the code, the rules, and the results together, so that one version and one DOI stand for the whole run. What the earlier release was for stays: the rules, the setup, the scripts, and the [checksums of the expected answers](https://github.com/humemai/mmdbbench/blob/main/research/studies/small-pass-20261227/ANSWERS.sha256) are on `main` before the first timed row, every row names the commit it was measured with, and the history of this repository is public. A Zenodo DOI is a dated copy outside GitHub, and before the runs there is none. No timed row existed when this was decided.

Where the expected answers of run 26.12.1 come from, in one place, because older text describes plans that this run does not use (two databases that agree, for the graph and the time series lanes): TPC-H uses the answer files of the official tools (their checksums are in `inputs_small.json` of the table lanes). Those files print averages and ratios rounded, so for these columns DuckDB's answer at full precision, itself checked against the official file, is the reference for the other databases (in this run DuckDB passed all 22 queries). The vector lane uses the published nearest neighbours of its datasets. In every other lane a Python program in the folder of the lane computes them from the data files, and no database is the reference. Some answers have no file, because the published code computes them during a check, for example those of the tenant and filtered vector searches, the vector side of the text lane, and the lifecycle lane. The code of a lane counts where an older page, or an older section of its `PREREG` file, says something else.

## A graph-first query and a group over 100 neighbours, cross-model (2026-12-25)

[#993](https://github.com/humemai/mmdbbench/issues/993). CM01 to CM04 all start with a vector search and then follow the graph. CM11 goes the other way: the graph picks the cases within 2 citation hops of a given case, and the vector ranks them. The candidate set is small, so every database ranks it exactly. Every returned id must be in that set, and at each rank its inner product must be within 1e-5 of the expected one, so only equal or almost equal cases may swap or replace each other.

CM12 takes the 100 nearest cases, follows one citation hop out of them, and counts the distinct cited cases by court. It walks its own search effort ladder against the exact top-100 instead of taking the effort of CM01, because an effort that reaches 0.95 at 10 says little about recall at 100. The floor is the same, and no rung under 100 is tried where the effort is a candidate list.

## Two document writes: update by filter and replace by key (2026-12-25)

[#993](https://github.com/humemai/mmdbbench/issues/993). The document writes had partial updates, an upsert that keeps the other fields, and deletes. They had no update of many works by a filter and no replacement of a whole document, which agent libraries issue. D20 sets one field on 10 to 30 works that a filter matches, and D21 replaces a whole work by key, adding it if it is absent, so fields that the new version lacks must be gone. Both are in the class `bounded` like the other writes. The untimed capability cell for replacing a document stays.

## Six document analytics queries of our own (2026-12-25)

[#993](https://github.com/humemai/mmdbbench/issues/993). The document analytics list had filters, a range, a nested filter, membership, one group, and a prefix. It had no unnesting, no two conditions on one array element, no join, no distinct count, no date bucket, and no plain count. No published suite could be used for them ([what was looked at](query-selection.md#published-document-and-multi-model-suites-we-do-not-use)), so D14 to D19 are our own. Each has exactly one right answer: every order ends in a column that cannot tie. Expected answers come from the lane's plain Python over the source files, and a second reading in the tests checks them. Each database answers in its own language; a database with no join reads the referenced works by key or with a sub-query, which is its join. A top-N-per-group query was considered and left out, because no source we read supports it.


## All six YCSB workloads run again (2026-12-25)

The next design says each model runs its standard benchmark whole, and A, C, and E alone are not YCSB. From the next small pass the key-value lane runs A to F, the workloads of YCSB 0.17.0 with their shares and distributions, at 1 and 8 clients. This replaces the choice of workloads of 2026-12-18; the client counts, the time limit, and the strict check cell stay. Every cell still runs on its own copy of the stored load, so the inserts of D and E change no other workload's data. The cost is 6 more cells per database: for the 10 rows of the lane, 130 cells instead of 70, and at 3 runs of about 6 minutes each (the figure of the 2026-12-18 amendment) about 39 run-hours instead of 21. Decided on [#993](https://github.com/humemai/mmdbbench/issues/993).

## The large size of YCSB: 10,000,000 records proposed (2026-12-25)

This is a proposal, not a pinned size. The rule is the largest count whose data and indexes fit in 64 GB for every database, and the repository holds no size on disk or in memory of the 1,000,000-record load for each database: the released raw rows (`bench-2026-11-15`) have no key-value rows, `experiments/results/runs_paper.csv` and `web_benchmarks.json` have none either, and the one figure found, a cgroup peak of 4.0 GiB for SQLite in workload C (`experiments/eload_ab/PREREG.md`), is one database and includes the file cache and the harness's clients. The proposed 10,000,000 records are about 10 GB of field data, ten times the small size as in the other lanes, and the count the next design and the draft already name. To check or raise it, the pass needs, for every database at 1,000,000 records, `store_bytes`, `mem_owned_mib`, and `mem_file_mib` of its key-value rows. The memory of the harness's clients has to be read at the same time, because the trace and the expected keys grow with the record count. Refs [#993](https://github.com/humemai/mmdbbench/issues/993), [#174](https://github.com/humemai/mmdbbench/issues/174).

## Nothing is kept only for an old run or an old database (2026-12-25)

[#803](https://github.com/humemai/mmdbbench/issues/803). There is no need to stay compatible with an earlier run. The repository holds what the runs from now on use. The settings, pins, and tests of the databases that no longer run are removed, which replaces the sentence of 2026-12-18 that their adapters stay. Finished studies, the kits of finished passes, and unused code of the earlier harness are removed too. They are in the history of `main` at commit [`a407ee24`](https://github.com/humemai/mmdbbench/tree/a407ee24). The releases, the tags, and the DOI do not change.

## Money and dates in each database's own type (2026-12-25)

The table lanes store money in an exact decimal and dates in a date type wherever the database has one, and in its closest type where it has none. Money as a floating-point number and dates as text are not how a user of MongoDB, SurrealDB, or ArcadeDB would set up these tables, and a float constant is not equal to the decimal it looks like. See [Methodology](methodology.md#money-and-dates) and [#1001](https://github.com/humemai/mmdbbench/issues/1001).

## The kit of the small-size run loads every store itself (2026-12-25)

The stores of the earlier work folder could be reused only where the engine's version, the input data, and the lane's load code and schema were unchanged. That holds for some engines of the key-value, time series, text search, and cross-model lanes, not for the table, document, or graph lanes, and not for HumemDB, SQLite, or vec1. The kit loads everything again under one harness commit: adopting part of the stores would save about half a day of untimed loading and would need records checked by hand and code used once. The LSQB, LDBC SNB Interactive v1, and LDBC SNB BI suites are extra lanes of the mixed pass, each with its own data root and work folder, because a suite is the graph lane on another schema and data.

## One wrong answer ends a cell (2026-12-25)

A wrong answer or a failed consistency check in a timed run is the database's own behaviour, not noise, so repeating the run until three answer right would hide it. The first such run ends the cell as `wrong`, with no figure, on the same path as a run over its limit.

## The run is split over two hosts, by lane (2026-12-25)

The graph lanes and their suites run on one host and every other lane on another, which halves the wall time of the run. Databases are compared only inside a lane and each lane runs whole on one host, so no comparison crosses hosts.

## The run is on one host (2026-12-26)

Every published figure of the small-size run comes from one machine: an Intel Core Ultra 7 265 (8 fast and 12 slow cores, no hyper-threading) with 62 GB of memory. All lanes and suites run there in one queue, so a reader needs one description of the hardware and no rule about which lanes may be compared. This replaces the split over two hosts of 2026-12-25. The run takes longer: the timed part is estimated at about 45 hours, under the limit of 48.

## ArcadeDB is not measured in the table lane (2026-12-26)

ArcadeDB's SQL is used here for documents. It has no join between two tables that were not linked in advance, so 2 of the 22 TPC-H queries run as published and the other 20 would need links stored at load time and a rewrite by hand. The benchmark therefore shows no table result for ArcadeDB.

- TPC-H and TPC-C are not measured for ArcadeDB, in any of its four versions. A results page shows its cells of the table lanes as `not measured`, with this reason under each table.
- This replaces the entries of 2026-12-08 and 2026-12-20 about ArcadeDB in the table lane, and it is the one exception to the rule of 2026-12-20 that every listed database answers every query of its models.
- ArcadeDB stays in every other lane: documents, graphs, vectors, text search, time series, key-value, cross-model, and lifecycle.
- The ArcadeDB classes of the table lanes, the links that their load stored, and the queries over those links are removed from the code. No timed run had used them, and no published figure changes.

## The vector lane has two datasets, each small and large (2026-12-26)

The design had grown to several vector sets. It now has two, and the same two at both sizes:

| Dataset | Small | Large |
|---|---|---|
| Caselaw, 1,536 dimensions, cosine | 1,000,000 vectors | 7,414,023 vectors, the whole set |
| SIFT, 128 dimensions, L2 | 1,000,000 vectors (SIFT1M) | 10,000,000 vectors (the first rows of BIGANN) |

- The Cohere Wikipedia vectors (768 dimensions) leave the design at every size. Their published answers use the inner product, which SurrealDB, SQLite `vec1`, and HumemDB do not offer, and the licence of the embeddings could not be confirmed. The Cohere text of the text search lane is not affected.
- The 3,000,000 Caselaw vectors of the vector lane and the ann-benchmarks Deep file leave it too.
- Nothing changes for the small-size run: it already had these two small sets.

## The small-size run measures HumemDB 0.8.0 (2026-12-26)

HumemDB 0.8.0 was released before the first timed run, and every database runs its latest release. It replaces 0.7.0. What changes for the benchmark is the vector search: a graph index (DiskANN) in place of an exact scan. The vector, cross-model, and text search lanes say so in an amendment of the same day.

## The small-size run measures HumemDB 0.8.1 (2026-12-26)

HumemDB 0.8.1 was released before the first timed run, so it replaces 0.8.0 under the same rule: every database runs its latest release. What changes for the benchmark is the filtered vector search, which 0.8.1 answers from its index, also over a join. Its recall is measured like that of the other indexes, and the exact form runs when the recall is too low. Its statements are the forms that its documentation shows. HumemDB is made by the authors of this benchmark, and its release followed trial runs of these lanes; no timed run had been made.

## DuckDB is a timed reference in the time series lane (2026-12-26)

HumemDB keeps its data in SQLite and answers some heavy reads from a DuckDB copy. A reader who wants to know what that gains, and what it costs, needs plain SQLite and plain DuckDB beside it, at the versions that HumemDB contains (SQLite 3.55.0 and DuckDB 2.0.1). The table lanes had both. The time series lane had SQLite, and DuckDB only checked its answers.

- DuckDB now has timed cells in the time series lane: the 15 queries, the bulk load, and the append. Its tables, indexes, and query text are the ones that already checked the answers.
- It keeps its default, a sync to disk at every commit, so its write cells are flagged `stricter than the class`, as in the table lanes. DuckDB 2.0.1 has a setting that skips the sync (`fsync_mode=NONE`), but its own description warns that a crash of the system may then corrupt the file. The class `bounded` allows the loss of the last writes, not a corrupt file. Earlier text that says DuckDB has no such setting is corrected.
- The list of 2026-12-18 had DuckDB in the table tests only. Time series is now the one other lane with it, and has three references, the most that list allows for a model.
- The other lanes stay as they are. The document lane has its three references, and the graph lanes have no plain SQL database.

## Two cores of CPU time per worker for the small mixed pass (2026-12-27)

[The small run](https://github.com/humemai/mmdbbench/issues/794) uses one client per test across all data models. Each worker in `mixed_pass.py --part one` gets a quota of two physical cores so a single query can use parallel execution. On EX63 this permits four workers across eight performance cores. The memory budget may admit fewer. Linux schedules every worker across the whole performance core set, as in [#975](https://github.com/humemai/mmdbbench/issues/975). The client and each server container have separate quotas. An embedded engine shares its client's quota.

The audit checks the database thread pools with the same quota on a subset and on all performance cores. A pool that uses the machine's processor count can need an explicit setting. Total thread counts also include background work and sleeping threads. Calibration measures memory under the same quota used for timing. No calibration or timed rows from a different allocation enter the pass. The data loads, index builds, and answer checks have their own allocations and remain valid.

The EX63 thread audit ran 52 probes under a two-core quota, first with two performance cores visible and then with all eight visible. Every probe completed queries without errors. LadybugDB chose 20 query threads by default and 2 with the harness setting in both placements. The ArangoDB settings kept its worker counts stable across placements within the audit tolerance. A separate read of the loaded TimescaleDB store’s `postgresql.conf` showed limits of 8 parallel workers across the server and 4 per gather operation. These are ceilings. Neither a pool limit nor the total number of threads tells how many threads competed for CPU time. The audit uses short diagnostic queries and cannot establish correctness for the benchmark workloads.

## Proposed CPU allocation for large tests on EX63 (2026-12-27)

The [fresh comparison](multi-client.md#independent-tests-on-ex63) now tests the small allocation at large first. The original proposal below describes the fallback.

[The large study](https://github.com/humemai/mmdbbench/issues/174) would use four cores of CPU time per test and at most two tests at once. This revises the assumption of 2026-12-08 that multiple large tests always run together. On EX63 it also replaces the combined pass, equal quotas, and repeated rounds of small cells described on 2026-12-21. Before timing, register a tolerance for differences between duplicate A/A controls under load ([#174](https://github.com/humemai/mmdbbench/issues/174)). The tolerance is still open. Admit two tests together only if their memory budgets fit and the pilot meets the tolerance. Otherwise admit one test at a time in the same mixed queue. There is no separate solo pass. Check thread pools and measure memory again under the large quota before timing. A comparison between the two sizes would change both CPU allocation and dataset size.

## Cohere Wikipedia and SIFT for the next vector study (2026-12-27)

[Issue #1070](https://github.com/humemai/mmdbbench/issues/1070) supersedes the vector dataset choice of December 26 for future runs. Use 1M and 10M rows each of Cohere Wikipedia (768 dimensions, cosine) and SIFT (128 dimensions, L2). Exact cosine answers for each prefix remove the earlier dependency on inner product. SIFT1M and BIGANN are separate samples. The pinned small study keeps Caselaw and SIFT1M. The cross-model citation join still needs Caselaw.

## Three valid repetitions per cell (2026-12-27)

[Issue #1081](https://github.com/humemai/mmdbbench/issues/1081) amends the mixed pass after partial calibration and before timing. A slow valid run is evidence of variability. Letting it trigger two more runs changes the sample size according to the observed result. Both sizes and both client counts use three valid runs per cell, independently for each A/A copy. A complete cell never runs again to fill an idle slot. Replace attempts invalidated by documented interference and keep the reason. Existing correctness, resource failure, and stopping rules still apply. Report the median and range. Earlier results retain the rule saved with each study.

## HumemDB for the fresh comparison

The [active harness](../experiments/humemdb.env) uses HumemDB 0.10.0 for all lanes ([#1104](https://github.com/humemai/mmdbbench/issues/1104)). This supersedes earlier lane version choices for new runs. The [registered study](../research/studies/small-pass-20261227/README.txt) retains 0.8.1. Keep its stores, qualification records, and calibration peaks separate from the new deployment. Before timing, check the matching SQLite version and compile options, rebuild the affected stores, and repeat qualification and calibration.

The embedded adapter uses the file API. [HTTP qualification](https://github.com/humemai/mmdbbench/issues/1102) needs separate checks for sessions, atomicity, and the total resources used by the client and server. An embedded result cannot stand in for a server result.

## Comparing deployments under one budget (2026-12-29)

The separate quotas in the earlier [thread audit](#two-cores-of-cpu-time-per-worker-for-the-small-mixed-pass-2026-12-27) let a server and driver together consume more than an embedded test. Summing usage cannot prevent that. For [equal-budget results](methodology.md#memory-and-cores), require one verified ceiling across the entire deployment ([#1112](https://github.com/humemai/mmdbbench/issues/1112)). Keep the original runs under their original limits.

## How a multi-client trial is timed (2026-12-31)

For [#1065](https://github.com/humemai/mmdbbench/issues/1065). Each trial with 1, 2, or 4 clients has a warm-up of at least 10 s (and at least one pass over each client's operations), then 60 s of measurement, and is run three times. The 60 s are one window for all clients: a read that has not started when they end is not started. This is the same for every database and every test but the key-value test (below). Every test, the key-value test included, has the same total CPU and memory at every client count. It replaces the 10 s window and the 8 clients of the earlier table, document, and text search registrations, the 1 and 8 clients of the key-value test, and the 1, 4, and 16 clients of the transaction test. The code still measures the old way until the change for #1065 is merged, and no multi-client figure is timed for publication before that.

**The one exception: the key-value test.** It runs with 1, 2, and 4 clients on its own fixed request trace: the warm-up is 10% as many operations as the timed part and ends after at most 10 s, and the timed part ends when its operations are done or after 60 s, whichever comes first: the warm-up and window of the other tests (changed 2026-12-31 from 20 s and 120 s, which had no source outside this benchmark). It replays a fixed list and checks the database against that list, so its length is a number of operations. That is how [YCSB](https://github.com/brianfrankcooper/YCSB/blob/master/core/src/main/java/site/ycsb/Client.java) usually runs: by its `operationcount` property, with the time limit `maxexecutiontime` off unless it is set.

**Write tests fill the window where they can.** An insert is sent again with a new id, and a change with the other of two values. A delete, or an added relationship between two things that exist, cannot be sent again without becoming another operation: those tests get the longest list the data has, and the row says `ops_used_up` when it ran out before 60 s. For the graph tests the [graph registration](../experiments/graph_lanes/PREREG-graph-lanes.md) names each one. The time series append still ends after 1,000 steps.

There is no common standard for the lengths of the other tests. We follow one peer-reviewed precedent for a comparison of databases, Gaffney et al., [SQLite: Past, Present, and Future](https://www.vldb.org/pvldb/vol15/p3535-gaffney.pdf) (PVLDB 15, 2022), which compares SQLite with DuckDB: "Each experimental trial consists of a 10 second warmup period followed by a 60 second evaluation period." It also reports the mean of three trials. The [sample configurations of BenchBase](https://github.com/cmu-db/benchbase/blob/main/config/postgres/sample_tpcc_config.xml) use 60 s too. Others differ, and a reader should know it:

| Source | Measured time |
|---|---|
| [TPC-C 5.11](https://www.tpc.org/TPC_Documents_Current_Versions/pdf/tpc-c_v5.11.0.pdf) | at least 120 minutes, in steady state |
| [LDBC SNB Interactive](https://arxiv.org/pdf/2001.02299) | 2 hours, after 30 to 35 minutes of warm-up |
| [pgbench documentation](https://www.postgresql.org/docs/current/pgbench.html) | "at least a few minutes" |
| [VectorDBBench](https://github.com/zilliztech/VectorDBBench/blob/main/vectordb_bench/__init__.py) | 30 s per client count by default |
| [sysbench](https://github.com/akopytov/sysbench/blob/master/README.md) | 10 s by default |

A 60 s window can miss work that a database does rarely, such as a checkpoint or a compaction, above all while it takes writes. The figures describe the measured minute, not a steady state over hours.

**Write conflicts.** There is no shared standard either: pgbench does not retry a serialization or deadlock error by default, and [BenchBase](https://github.com/cmu-db/benchbase/blob/main/src/main/java/com/oltpbenchmark/DBWorkload.java) makes at most 3 attempts by default. This harness sends a write again inside the clock only when the database reports a write conflict and nothing of the operation was committed, at most 200 times, and counts the retries on the row. A write whose outcome is unknown, such as one whose answer was lost, is not sent again, and neither is a write across several stores that failed after one of them had committed. ArangoDB can refuse a write to a document that another transaction holds after a wait far shorter than our 300 s, and its message says "timeout waiting to lock key". That is a write conflict, not one of the limits of this benchmark.

## The timed part of a small run has no limit on its length (2026-12-31)

The rules of the single-client kit limited its timed part to 48 hours on the host, with tests or versions cut until it fitted ([#794](https://github.com/humemai/mmdbbench/issues/794)). That limit is removed, and the [comparison with 1, 2, and 4 clients](multi-client.md) ([#1065](https://github.com/humemai/mmdbbench/issues/1065)) has none either. Its read trials, the 1-client trials included, are about 220 hours (tests × 3 runs × 70 s, counted, not measured), and about 300 or more with the write tests. With four tests at once that is about 55 and 77 hours on the host. The harness runs four such tests at once since 2027-01-01 (below). No test, database, or version is cut to make a run shorter. The limits on a single query, load, and test do not change.

## Tests with a client count: two cores each, four at once (2027-01-01)

For [#1065](https://github.com/humemai/mmdbbench/issues/1065). A test with 1, 2, or 4 clients runs like a single-client test: two physical cores of CPU time, four tests at once on the eight performance cores of the benchmark host, at both sizes. The database server and all clients of the test share those two cores ([#1112](https://github.com/humemai/mmdbbench/issues/1112)). This replaces three cores for the clients and three for a server, one test at a time. A served database whose server still has a container of its own would get the two cores twice, so the harness refuses to plan or time its tests with a client count until it has moved. [How databases handle concurrent clients](multi-client.md#independent-tests-on-ex63) says what a large test that does not fit gets. Because four such tests now run beside each other, every lane queues one A/A copy for each client count, chosen like the copy of the one-client tests (the shortest test with that count). No multi-client figure had been timed for publication.

## Numbers for the comparison with 1, 2, and 4 clients (2027-01-01)

Changed, before any timed run that uses them:

- A write that the database reports as a conflict, with nothing committed, is sent again at most 200 times everywhere; in TPC-C that holds for any of its transactions, the two read-only ones included. TPC-C used 50 attempts, the key-value clients 100, and the SurrealDB loads 8. The wait between the retries of a SurrealDB load still grows by 0.5 s per retry, now up to 3.5 s.
- The timed part of the time series append ends after 60 s (was 120 s) or 1,000 steps.
- The graph tests no longer have budgets for their phases (600 s and 1,800 s for point and write cells, 1,200 s and 1,500 s for SNB BI). Only the limit of a whole test ends them, 1 hour small and 4 hours large, as `over cap`.

Kept, with the reason:

| Number | Reason |
|---|---|
| An analytical query is timed 3 times after 1 cold run | These queries are slow, and each test also has 3 separate runs. A query whose cold run takes more than 60 s is timed once. |
| A small test may use up to 24 GiB | Nobody recorded a reason when it was set. It stays because the EX63 has 62 GB, so two of the heaviest tests still run side by side, and most tests use about 2 GiB. |
| A timed run books 1.2 times its measured peak | Our own margin. The 1, 2, and 4 client counts of one test are all booked with the largest peak among them. A run that ends for memory below the full limit is run again at the full limit, and that run does not count as one of the test's invalid runs. |
| 1, 2, and 4 clients | Doubling, up to twice the 2 cores of a test. |

## HumemDB 0.12.0 (2027-01-01)

The [active harness](../experiments/humemdb.env) uses HumemDB 0.12.0, embedded and server ([#1301](https://github.com/humemai/mmdbbench/issues/1301)). One exception: the LDBC SNB Interactive and BI graph suites stay on 0.11.0. Their schema gives a node two labels (`Post` and `Comment` are also `Message`) and one relationship type several pairs of labels. In 0.11.0 `CREATE PROPERTY GRAPH` declared that over the tables. 0.12.0 removed the statement, and its two other mappings (`CREATE NODE TABLE` and `CREATE REL TABLE`, or inference from keys) give a table one label and a type one pair, so Python and the server cannot declare the schema. Rows of those suites name 0.11.0.

## HumemDB 0.11.0 (2027-01-01)

The [active harness](../experiments/humemdb.env) uses HumemDB 0.11.0 for all lanes ([#1102](https://github.com/humemai/mmdbbench/issues/1102)): every database runs its latest release. SQLite stays at 3.55.0. Vector indexes keep 8 bits per dimension, the default, which the adapters now set explicitly; the 1, 2, and 4 bit codes are experimental and are not measured. The registered study keeps 0.8.1. Before timing, rebuild the stores and repeat qualification and calibration.

HumemDB is also measured as a server (`humemdb serve` over loopback HTTP, backend `humemdb_server`), with client and server in one container and one budget. It is a deployment of its own: an embedded result does not stand in for it. Every single-client lane that runs HumemDB has it, except the vector lane. It joins the roster when the next study is registered; the registered small pass keeps its cells.

## The HumemDB server joins the roster (2027-01-01)

`humemdb_server` follows HumemDB embedded in every lane of the roster, the vector tests included ([#1102](https://github.com/humemai/mmdbbench/issues/1102)). This replaces the sentences above that leave out the vector tests and put off the roster. No timed row of the next pass exists yet. The sealed kit `small-pass-20261227` keeps its registered engines.

## ArcadeDB's graph analytics run with and without its view (2027-01-01)

The graph, LSQB, and SNB BI reads of ArcadeDB run with the Graph Analytical View on and off, in all four builds ([#1346](https://github.com/humemai/mmdbbench/issues/1346)). This replaces the rule of 2026-12-22 that the small pass runs one cell without the view, embedded JVM, to stay short ([#794](https://github.com/humemai/mmdbbench/issues/794)): the limit on the length of the timed part was removed on 2026-12-31. Writes and SNB Interactive keep their one arm, because the view does not follow writes. The build time of the view and the memory ArcadeDB reports for it are shown beside load time and peak memory. No timed row of the next pass exists yet. The sealed kit `small-pass-20261227` keeps its registered engines.

## A large test may use up to 48 GiB (2027-01-01)

For [#174](https://github.com/humemai/mmdbbench/issues/174). A large test may use up to 48 GiB of memory, the database and its clients together, the same for every database. A small test stays at 24 GiB. The 10,000,000 Cohere vectors of 768 numbers each take about 29 GiB at 32 bits before any index, so 24 GiB cannot hold them, and the 64 GB benchmark host cannot give one test much more than 48 GiB and still run. A test books 1.2 times its measured peak, never more than its 48 GiB cap, and the queue adds its margin ([memory rule](methodology.md#memory-and-cores)). So tests that need little still run four at once, and a test that needs close to 48 GiB runs alone or beside very small ones. Under the [heap rule](methodology.md#jvm-heap-policy-for-new-runs), a 48 GiB budget gives a Java server 24 GiB of heap.

## One set of vector index settings (2027-01-01)

Every database of every test with a vector index (the vector, hybrid text, cross-model, and lifecycle tests, and the composed stack) builds its index with 32-bit vectors and no codes, at most 32 links per vector on the bottom layer, and build effort 100. Search effort is tuned per database to the recall target ([#1315](https://github.com/humemai/mmdbbench/issues/1315), table in [the vector rules](../experiments/vector_lane/PREREG-vector-lane.md)). With each product's defaults, the rows compared settings as much as databases.

## HumemDB 0.13.0, SNB included (2027-01-02)

The [active harness](../experiments/humemdb.env) uses HumemDB 0.13.0 in every lane, embedded and server ([#1301](https://github.com/humemai/mmdbbench/issues/1301)). This ends the exception that kept the LDBC SNB Interactive and BI graph suites on 0.11.0. Since 0.13.0 one relationship type can join several pairs of labels (`CREATE REL TABLE` with several `FROM ... TO`), and a pattern can name one of several labels. A node still has one label, so the SNB schema declares `Post` and `Comment`, and a query that says `Message` is written `(n:Post|Comment)`. `Organisation` is written as the label that its side of the relationship uses. A cell whose text changed only in this way is reported as a rewrite. A store built by an older release is loaded again.

## No client tests for a test that already failed (2027-01-02)

For [#1351](https://github.com/humemai/mmdbbench/issues/1351). When the test without a client count of a database ends over its time limit, out of memory, or with a wrong answer, the same test with 1, 2, and 4 clients is not run. Those three tests are recorded as failed the same way, and the page says they were not run. An error, a void run, or a broken test is not such a result: the client tests still run then. The part with client counts runs after the part without, so the result is known by then. Calibration is not data and is not skipped.

The same holds up the client counts: when the 1-client test fails in one of these three ways, 2 and 4 are not run, and when the 2-client test fails, 4 is not run. This includes the key-value tests, the write tests, and TPC-C. To make it certain, a test starts with 2 clients only when all its runs with 1 client are done, and with 4 only when those with 2 are done; the order of the queue is otherwise unchanged. A run that ended at a booked memory limit below the full one is run again and passes nothing on.

## What failed at the small size is not run at the large size (2027-01-02)

Set before any timed row. A database that fails at the small size on time or memory (a load with its index build, or a test) is not run on that at the large size. The rule is the same for every database, ArcadeDB and HumemDB included. The page shows it as failed at the small size and not run at the large size, and never leaves it out. It holds for the same database version on the same kind of host: a new version or another machine gets a new try. There is no exception, and no extra load attempt at the large size. The failure is reported to the database's authors; the reports are drafted after the small results. There is no large kit yet, so no code applies this rule so far.

## Calibration runs only the largest client count (2027-01-02)

For [#1351](https://github.com/humemai/mmdbbench/issues/1351). Of the tests with 1, 2, and 4 clients of one test, the calibration (never data) runs only the one with 4. The other two take its peak memory and wall time. The timed queue already booked all three with the largest of their peaks, and a run that ends for memory below the full limit is still run again at the full limit, so a smaller count is not ended by a limit that the larger one taught. No time limit comes from a calibration. A test whose 4-client run is left out of the pass (`--allow-missing`) calibrates the 2-client one instead.

## Loads are measured like tests (2027-01-02)

For [#1352](https://github.com/humemai/mmdbbench/issues/1352). The published load time and load memory came from one load made during preparation, beside other jobs, and a load that passed its limit there was repeated once with every fast core, which no other load got. Now every database loads every dataset 3 times on the booked host with nothing else running, through the queue of the tests: two physical cores each, up to four at once, memory booked so that the sum fits. The published figure is the median of the 3, with the smallest and the largest. This replaces [the one more try in isolation](#a-limit-passed-beside-other-jobs-is-tried-once-more-2026-12-24), for loads and for query checks alike.

A load books 1.2 times its measured peak once one load of it ran, and the full limit before that, or 1.2 times the peak of a rehearsal where the run's kit gives one. That figure only sizes the booking. A load that ends below the full limit for anything but time runs again at the full limit and does not count. The first load over 1 hour (4 hours large), or out of memory at the full limit, ends the loads of that database and dataset, and its tests show that outcome. The store of the last load is the one the tests copy. The answer checks stay untimed and run once. The vector tests already load in each of their runs, and lifecycle has no load of its own. The [kit of the next small run](../research/studies/small-pass-20270102/) has the label `loads` for this.

## Vector tests with a client count search a copy of one built store (2027-01-02)

A vector run built its own index, including the runs with 1, 2, and 4 clients ([#1351](https://github.com/humemai/mmdbbench/issues/1351)). Load time, build time, and build memory are results, so the test without a client count still loads and builds inside each of its runs. The tests with a client count measure throughput on the same data, index, and search setting, so they now search a copy of one store per database and dataset (`vector_lane build`, then `--store-root`). Each run still starts cold on its own copy.

A served database's store is its server's data directory, copied after a clean stop, as the other lanes copy theirs. Its build runs in the same one container as its cells, with the same memory limit and CPU quota. The builds run on the booked host with nothing else running, one at a time on two physical cores, under the 1 hour and memory limits of the other loads, because a build over either one is final and decides whether the tests with a client count run. Qdrant is first brought to the state that survives a restart, and the copy must come back in that state.

A row of a run on a copy keeps the build's times under `store_build` and has no `ingest_s`, `index_s`, `build_s`, or load memory of its own.

## The search effort within a scope is chosen on 1,000 queries (2027-01-02)

A database chooses its search effort at a recall of 0.955 on queries that are never timed, and gets no speed figure when the timed queries then measure under 0.95. The tenant and filtered searches chose on 200 queries, too few for a margin of 0.005. They now choose on 1,000. The unfiltered search already chose on 1,000 (Cohere) or 2,000 (SIFT) of its queries. A run with a cut query count (`--n-queries 1250`) chooses on 250, and is not a benchmark run. Target and ladder are unchanged.
