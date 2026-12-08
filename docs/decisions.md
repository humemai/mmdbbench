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
- Document lanes: K = 1,000,000 works (the run of 2026-12-05 used `DL_K=1000000`); one client; ArangoDB and Elasticsearch are engines that run, with their settings rows and rows in the generated durability table; Couchbase is the one stub.
- Lifecycle: the first pass runs on the labelled stand-in data (`kind: standin`) and its rows are never presented as figures on the Caselaw vectors; a pass on the real vectors is another study with its own registration. Settle wait 0 s, cold means at most 0.1 of the pages resident (the fraction is on the row), recall floor 0.9, 10 kills per life with 5 lives at the small size and 1 at the large size, the sync count is not part of the registration, and no vector arm (sqlite-vec, vss) is registered.
- Text search: 20 terms per decile, 100 bindings per class for T03 to T07, a sample of 10 whole sets per class, `share_key` as this lane's own integer form (first 8 hex digits of SHA-256 of the seed and the id, modulo 100) with a bound of 10, 1,000 inserted passages in batches of 100, 200 T09 operations, a load cap of 3,600 s, one client, no `trec_eval` cross-check, no statement text per row, and T08 only when the data root holds the converted BGE-base-en-v1.5 vectors (768 dimensions, read from the model's own files).
- Time series: the seven decisions and the stub list were read against the code and stand.

The parts of these files that describe the two-slot pairing are not changed by this entry: #378 replaces the pairing, and each lane gets a dated amendment in the pull request that schedules its parallel pass.

## Cross-model writes run in `bounded` with one `strict` check cell (2026-12-08)

Design 3.10 said CM06 to CM09 run in `strict`, while 3.0 and the decision of 2026-12-04 ("One middle-ground durability class, `bounded`") say every write cell runs in `bounded`, with one small `strict` check cell per write lane. The cross-model lane follows 3.0: CM06 to CM09 run in `bounded`, and CM06 (the lane's smallest write operation) runs once more at `strict`, solo, n=3, named `engine/cross_model_write/caselaw_small/CM06@strict`. The sentence of 3.10 is corrected and the open item 1 of the PREREG (section 11) is closed. The reason is the one of 2026-12-04: a second class for four cells would make this lane the only one measured differently, and the check cell already shows what waiting for the disk costs. An engine with no relaxed setting is flagged `stricter` and has only the one cell. This is a dated change to a frozen registration: no timed row of the lane exists yet.

## Vector lane: five arms join the schedule, LadybugDB degree and inner product settled (2026-12-08)

The registration of the vector lane (`experiments/vector_lane/PREREG-vector-lane.md`, section 11) moves Qdrant, Redis, MongoDB, ArangoDB and LadybugDB from the adapter-only list into the schedule, so the small solo pass covers all ten arms. They were smoked on every pull request first, and no row of any of them exists, so the amendment comes before the data it affects.

- LadybugDB degree: `mu` 60 and `ml` 120, written on every row of the arm. At the defaults (30 and 60) the recall on the 10,000-vector stand-in stayed under the 0.95 floor at every `efs` of the ladder; the arm is `not reached` by a degree that no reader would call tuning. The dense lane's degree rule is not used because it counts in another engine's units. The arm is never described as run at the engine's defaults, and the degree is not raised if it is still `not reached`.
- Inner product: LadybugDB is `cannot express` for the `wiki768` cell. The `vector` extension lists `dotproduct` without a definition and, in 0.23.1, ranks by the dot product itself (0 of the top 10 against numpy), so no row is made by a transform of the query. The LadybugDB maintainers hear this before it is published as a gap.
- Constants (decided here as implementation details): the five arms keep the ladder, target and tolerances of the first five; none has a store copy, so each builds and measures in one claim.

## Vector lane: one whole-host parallel study, no solo passes (2026-12-08)

The small size of the vector lane gets no solo passes. The serial solo pass took days per pass, so the parallel pass is the measurement itself: every cell runs until it has 5 valid runs (a cell that fails on its own 3 times is reported broken) on equal pinned workers that cover the host, several cells at once, in a seeded permutation that gives each cell different neighbours, and an A/A control (one cell against a copy of itself, in the same permutation) is the validity check. Noise is recorded (neighbours, throttle time, package temperature, memory peak, cores) and reported, not prevented. A run is invalid only by the registered rules (a crash, wrong results, out of memory, workers not all busy, foreign load), and a run still going after 7,200 s is stopped as `did not finish`. Memory needs are learned by a calibration block (each cell once at the lane cap, never data) and the timed queue uses 1.2 times the learned peak. Registered as section 12 of `PREREG-vector-lane.md`; the 12 solo rows that finished before the decision stay as recorded and are not used.
