# Pre-registration of the next instrument (draft)

!!! warning "Draft for review"
    This is a draft, written on 2026-11-30 for [#118](https://github.com/humemai/mmdbbench/issues/118). It is not frozen, and no engine has run any query on it. It changes nothing in the `2026-11` instrument, the harness, the exporter, or the 26.12.1 results. An outside review was requested from the LDBC SNB task force in [ldbc_snb_docs discussion 255](https://github.com/ldbc/ldbc_snb_docs/discussions/255) (no reply on 2026-11-30). Every value marked *proposed* is ours and open to review. Tags as in [Choosing representative queries](query-selection.md): **verified** (read in the primary source for this document), **claim** (a project's statement about itself), **inference** (our reasoning).

## The answer

The next MMDBBench (#118) models its data as tables and compares full PostgreSQL-style SQL with `JOIN`, Cypher, vector search, and text search on them. This document fixes, before any run, what it measures:

- **Standard suites, whole and unchanged, wherever a specification and an answer set exist** (the owner's decision of 2026-11-30): TPC-H, TPC-C, YCSB, LDBC SNB Interactive v2, LDBC SNB BI, LSQB, the ANN-Benchmarks files, the Big-ANN 2023 tracks, BEIR, and TSBS. Each one runs every query its specification lists, with its own parameters, at a small and a large size (the Big-ANN filtered and out-of-distribution tracks define one size, see [Dense vectors](#dense-vectors)).
- **A written selection rule only for agent memory and cross-model queries**, where no suite exists. The candidates come from the code of five agent-memory frameworks at pinned commits (mem0, Graphiti, Letta, LangMem, Cognee), counted by a published script.
- **No favouring of any engine**: caps, budgets, and recall targets are fixed numbers or all engines' medians; one rewrite list for all; every (engine, query) pair is reported as one of the seven outcomes of [the method](query-selection.md#outcomes-per-engine-query).

The suites are not measurements of real traffic, and running them unchanged does not make them representative (see [the strongest case against](query-selection.md#the-strongest-case-against)). It makes them comparable with every other system that runs them, and it removes our own choice of queries, which is the point of the neutrality rules.

## Overview

| Data kind | Suite, version | Queries | Small | Large | Answers checked by |
|---|---|---|---|---|---|
| Relational analytics | TPC-H 3.0.1 | Q1 to Q22, RF1, RF2 | SF1 | SF10 | TPC answer set (SF1); two references (SF10) |
| Relational transactions | TPC-C 5.11.0 | 5 transactions, spec mix | 10 warehouses | 100 warehouses | consistency conditions 1 to 12 |
| Key-value | YCSB 0.17.0 | workloads A to F | 1M records | 10M records | `dataintegrity=true` |
| Graph transactions | LDBC SNB Interactive v2 | IC1 to IC13, IC14v2, IS1 to IS7, INS1 to INS8, DEL1 to DEL8 | SF1 | SF10 | cross-validated reference results |
| Graph analytics | LDBC SNB BI 1.0.3.1 | BI1 to BI20 (28 variants), batches | SF1 | SF10 | published SF10 file; cross-validation (SF1) |
| Graph analytics | LSQB | Q1 to Q9 | SF1 | SF10 | `expected-output.csv` |
| Dense vectors | ANN-Benchmarks | SIFT-128, DEEP-96 | SIFT 1M | DEEP 9.99M | shipped top-100 ground truth |
| Dense vectors | Big-ANN 2023 | filtered, OOD, streaming | streaming 1M | the track sizes | shipped ground truth |
| Sparse vectors | Big-ANN 2023 sparse | 6,980 dev queries | 1M | 8,841,823 | shipped ground truth |
| Full text | BEIR 2.2.0 | the 15 public datasets | 9 under 1M documents | 6 over 1M | qrels (nDCG@10) and a match check |
| Time series | TSBS | devops 15, iot 13 query types | 100 hosts or trucks | 1,000 | cross-validated reference results |
| Agent memory, cross-model | the rule below | 9 single and 7 cross-model candidates | per rule | per rule | exact by brute force per tenant (M1, M8, X5); match check (M7); not written yet for the other twelve |

Sizes in the table are *proposed* where the suite does not fix them (TPC-C, YCSB, TSBS); TPC-H's and LDBC's are valid scale factors of those suites (verified: TPC-H Clause 4.1.3.1 lists 1, 10, 30, and up; the LDBC repositories ship SF1 and SF10 data or parameters, see below). Every size follows the decision on #118 of 2026-11-21: every dataset has a small and a large size from the start. Three rows do not fit that sentence yet: the Big-ANN filtered and out-of-distribution tracks define one size (open decision 7), and for ANN-Benchmarks and BEIR the small and the large size are different datasets, not one dataset at two scales.

## Rules that hold for every suite

1. **The specification is the contract.** A query is answered when its result equals the suite's answer set (or the reference result below) under the suite's own precision rule. The text an engine runs is its own idiomatic language, written as an application developer would write it (LDBC spec 9.4.5; verified in [Choosing representative queries](query-selection.md#one-logical-query-across-languages)), with no join-order, index, or cardinality hints.
2. **Whole suites.** Every query a suite lists is run, on every engine, at both sizes (at the one size where a track defines only one, open decision 7). A query no engine finishes stays as a censored column. Nothing is removed after results are seen (N2).
3. **Parameters** come from the suite's own generator or published files, with the seed stated here. Each query runs with the same K parameter bindings on every engine (*proposed*: K = 30, LDBC BI's own count per variant, for every suite that does not fix one).
4. **Scheduling.** MMDBBench runs one client, serially, per cell (as the 2026 instrument). Where a suite defines a driver, a mix, keying and think times, or a measurement window (TPC-C, LDBC Interactive, BI's throughput test), we run its operations and parameters but not its schedule, and say so on every table. This is the main deviation from each suite, and the reason no result is a TPC or LDBC result (see [Licences and fair use](#licences-and-fair-use)).
5. **Outcomes.** Each (engine, query) pair is one of answered, rewrite, cannot express, error, wrong, over cap, or not run, with the display and ranking rules of [the method](query-selection.md#outcomes-per-engine-query). Coverage per engine is printed beside every table. No summary score and no count of wins. No cell is left blank: an engine that lacks a feature gets a row of `n/e` cells with what was tried, never a missing row or an empty cell.
6. **One arm per engine** in anything that ranks or bolds (N6). Other deployments of the same engine are context.
7. **Answer sets are published before the runs**, in the tagged release that freezes this document (decision 7 of the method: a tagged release with a Zenodo DOI). An answer set that a suite ships with its data under the data's own licence (the ANN-Benchmarks and Big-ANN 2023 ground truth, BEIR's relevance judgements) is not copied into the release: the release names its source URL and checksum. The reference results we produce ourselves are published in full.

Where a suite has a specification but no answer set (TPC-H at SF10, LDBC Interactive v2, TSBS), the reference result is produced before any timed run by two independent implementations that agree, and it is published with the release. Where the suite names reference implementations (LDBC: Neo4j Cypher and PostgreSQL SQL), those are the two. Where it names none (TPC-H, TSBS), the two are PostgreSQL and DuckDB (*proposed*), chosen because neither is maintained by us. Both run TPC-H's SQL text under R0. TSBS generates query text only for its own targets (`akumuli`, `cassandra`, `clickhouse`, `cratedb`, `influx`, `mongo`, `questdb`, `siridb`, `timescaledb`, `timestream`, `victoriametrics`; verified in `cmd/tsbs_generate_queries/databases` on 2026-12-01), and neither plain PostgreSQL nor DuckDB is one of them, so the two TSBS reference texts have to be written by us (the nearest generated text is TimescaleDB's) and are published with the release.

## Relational analytics: TPC-H 3.0.1

- **Queries.** Q1 to Q22 (Clause 2.4.1 to 2.4.22) and the refresh functions RF1 (insert, Clause 2.6) and RF2 (delete, Clause 2.7). Verified in the [specification](https://www.tpc.org/TPC_Documents_Current_Versions/pdf/TPC-H_v3.0.1.pdf): "the twenty-two decision support queries and the two database refresh functions" (Clause 2).
- **Data.** `dbgen` at SF1 (small) and SF10 (large). Refresh data from `dbgen -U`, as Clause 2.6.3 requires.
- **Parameters.** At SF1, the validation parameters of each query's sub-clause 4 (for example Q1: DELTA = 90; Q6: DATE = 1994-01-01, DISCOUNT = 0.06, QUANTITY = 24; verified). At both sizes, K further bindings from `qgen` with a published seed.
- **Answers.** At SF1 with the validation parameters, the TPC answer set (Appendix C, "available in machine-readable format only"; verified), compared under Clause 2.1.3.5: single values and counts exact, ratios within 1%, sums within 100, averages within 1% (verified). At SF10 and for the `qgen` bindings, the reference result of PostgreSQL and DuckDB under the same precision rule.
- **What changes from 2026.** The 2026 document analytics ran Q1, Q6, and three join-free queries of ours, chosen because ArcadeDB's SQL had no ad hoc join (shortfall 1 of [Neutrality](query-selection.md#where-todays-mmdbbench-falls-short)). Here all 22 run. An engine whose language cannot join records `cannot express` with the text tried, or answers through rewrite R1.

## Relational transactions: TPC-C 5.11.0

- **Transactions.** New-Order, Payment, Order-Status, Delivery, Stock-Level, in the minimum mix of Clause 5.2.3: Payment 43%, Order-Status, Delivery, and Stock-Level 4% each, New-Order the rest (verified).
- **Data.** The Clause 4.2 schema and cardinalities per warehouse (for example 30,000 customers, 100,000 stock rows; ITEM fixed at 100,000; verified). *Proposed*: 10 warehouses (small) and 100 (large).
- **Deviations.** No keying or think times (Clause 5.2.5 makes them mandatory for a TPC result; verified), one serial client, no terminal emulation, no tpmC. Every table names these.
- **Answers.** TPC-C has no answer set (verified: correctness is by consistency conditions and ACID tests). After every cell, the twelve consistency conditions of Clause 3.3.2 are checked; a cell that fails one is `wrong`.
- **Source.** A generator and transaction texts from [BenchBase](https://github.com/cmu-db/benchbase) (Apache-2.0; its `LICENSE` is the short notice; last commit 2025-12-13; verified), or our own from the specification. *Open*: which.

## Key-value: YCSB 0.17.0

- **Workloads.** A to F at tag `0.17.0` (commit `4b19340`; verified), with their mixes and distributions unchanged: A read 0.5 update 0.5; B read 0.95 update 0.05; C read 1; D read 0.95 insert 0.05, `latest`; E scan 0.95 insert 0.05, `maxscanlength=100`, uniform scan length; F read 0.5 read-modify-write 0.5; all others `zipfian` (verified in `workloads/workloada` to `workloadf`).
- **Records.** The CoreWorkload defaults: 10 fields of 100 bytes, constant length (verified, `CoreWorkload.java` lines 89 and 116).
- **Size.** The workload files set `recordcount=1000` and `operationcount=1000` (verified), which YCSB treats as parameters. *Proposed*: 1,000,000 records (small) and 10,000,000 (large), 1,000,000 operations per workload at both, load once, workloads in the order A, B, C, F, D, E (the order the YCSB wiki gives, so that D and E's inserts come last; claim, to be read before freeze).
- **Answers.** `dataintegrity=true`, which checks every returned field against the generator's template (verified, `CoreWorkload.java` lines 175 to 180; it requires constant field length, which the defaults give).

## Graph transactions: LDBC SNB Interactive v2

- **Operations.** The 21 reads and 16 updates of the repository's developer guide ([`ldbc_snb_interactive_v2_impls`](https://github.com/ldbc/ldbc_snb_interactive_v2_impls) at `cf9eb70`, 2026-10-26; verified): IC1 to IC13, IC14v2 (cheapest path, replacing v1's IC14), IS1 to IS7, INS1 to INS8, DEL1 to DEL8, as defined in the [specification](https://arxiv.org/abs/2001.02299) version 2.2.4, chapters 5 and 7.
- **Data and parameters.** SF1 (small) and SF10 (large), from the BI data sets' initial snapshots and the Interactive v2 update streams, with parameters produced by the repository's `paramgen` and the published factor tables (verified in the README; the exact SF list of the update streams was not read). We use the published files and never regenerate with another seed.
- **Answers.** The repository has no published expected results (verified). Its own workflow creates validation parameters with the Cypher reference and validates the PostgreSQL reference against them (`scripts/cross-validate-cypher-and-postgres.sh`; verified). We run that workflow at SF1 and SF10 before any timed run and publish the agreed file. Each engine then runs the driver's validation mode against it.
- **Mix.** Not run as a mix (rule 4). The v2 frequencies are printed beside the table so a reader can weight it. Note: audits of v2 were "not yet possible" in January 2024 and the council's page lists only v1 audits on 2026-11-30 (verified).

## Graph analytics: LDBC SNB BI and LSQB

**SNB BI** ([`ldbc_snb_bi`](https://github.com/ldbc/ldbc_snb_bi), release v1.0.3.1, main `47dd38b`; verified):

- **Queries.** BI1 to BI20 in the 28 variants the power test runs ("28 x 30 = 840" reads, spec 9.5.2), and the daily insert and delete batches (spec chapter 8; verified).
- **Data and parameters.** The pre-generated SF1 and SF10 data sets and the published parameter file (`ldbc-snb-bi-parameters-sf1-to-sf30000.zip`), 30 bindings per variant as the spec's power test uses (verified).
- **Run.** As the power test: one batch of writes, then every variant with its 30 bindings, serially. No throughput test.
- **Answers.** At SF10 the published validation file generated with Umbra (verified). At SF1 the repository's cross-validation between its Neo4j and Umbra implementations, run before the timed runs and published.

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
- **Answers.** TSBS has none; its `-print-responses` flag exists "so that you can compare across databases that the results are the same" (verified, README). The reference result is PostgreSQL's and DuckDB's agreed output on the generated queries, under LDBC's tolerance (counts exact, sums and averages to eight significant digits).
- **What changes from 2026.** The 2026 lane ran six operations, three of them adapted and one ours, on one fixed host and window. Here all 28 types run with TSBS's own random hosts and windows from the stated seed.

## Agent memory and cross-model

No suite exists. Memory benchmarks (LoCoMo, LongMemEval, MemoryAgentBench) score answers with an LLM judge and report no database operation (see [Agent memory](query-selection.md#agent-memory)). So the candidates come from what memory frameworks issue to their stores, read from their code.

### The rule

- **S1. Frameworks and pins.** mem0 v2.2.1 (`94c3fe9`), Graphiti v0.32.1 (`b22ae9e`), Letta 0.16.8 (`1131535`), Cognee v1.6.11 (`c78a56f`): the latest release tag of each on 2026-11-30. LangMem has no tag, so its main commit of 2026-11-16 (`4beb9c3`); its newest PyPI release, 0.0.30, is from 2025-10-27 (verified). Re-derived for every protocol version, never between runs.
- **S2. Files.** The modules behind each framework's public add and search calls and the store adapters they reach, listed in the script (`FILES`). Reading is text only: nothing is imported, installed, or run.
- **S3. Classes.** Each store call is mapped by a fixed pattern table (`PATTERNS`) to one or more engine-neutral classes: `vec_topk`, `fts`, `graph_expand`, `graph_project`, `scan`, `get`, `insert`, `upsert`, `update`, `delete` (store classes), or `fusion_app`, `rerank_app`, `bm25_app` (computed in the application), or `other` (a raw query whose text the script does not parse).
- **S4. Single-model candidates.** A store class is a candidate when at least two of the five frameworks issue it (`--min-frameworks 2`). Presence counts, not call sites, so that duplicated code (mem0's sync and async classes) does not weigh twice.
- **S5. Cross-model candidates.** Classes are grouped by model (vector, text, graph, record, write). A pair of models is a candidate when, in at least two frameworks, one call of some function issues both: its own call sites plus, transitively, those of the functions it calls in the files read.
- **S6. Order.** By the number of frameworks (descending), then call sites (descending), then the class id. A smaller budget takes a prefix.
- **S7. Parameters** from the frameworks' own defaults, read in the code (below), taking the median where several set one.

The threshold of S4 and S5 was set after the earlier reading for [Choosing representative queries](query-selection.md#agent-memory) had shown that only Graphiti and Cognee expand a graph, so it is not blind. At three of five, `graph_expand`, `scan`, and every graph pair drop out (the script prints that list with `--min-frameworks 3`). Decided on 2026-11-30: the threshold stays at two of five.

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

Each candidate becomes one query specification in LDBC's style (prose definition, parameters, result schema, total order, tolerance). The list, in rule order, with parameters from S7:

| Id | From candidate | Query | Parameters (source) |
|---|---|---|---|
| M1 | `vec_topk` | top-k by vector within one tenant | k = 10: median of mem0 20, Graphiti 10, LangMem 10, Cognee 5 |
| M2 | `get` | read memories by id (batch) | batch of 10 ids |
| M3 | `update` | update one memory's text and vector, and one edge's validity time | Graphiti's `expired_at` and `invalid_at` |
| M4 | `delete` | delete one memory and its history | |
| M5 | `insert` | batch insert of a turn's new memories and a history row | batch per turn as generated |
| M6 | `upsert` | write by key (insert or replace) | LangMem `put`, Graphiti `MERGE` by uuid |
| M7 | `fts` | BM25 top-k within one tenant | depth 60 (mem0's `max(4 x 10, 60)`, the only framework that fixes one) |
| M8 | `graph_expand` | neighbourhood of the top-k seeds, 1, 2, and 3 hops, within one tenant | 10 seeds (Cognee), depth up to 3 (Graphiti) |
| M9 | `scan` | the last N records of one session | N = 10 (mem0 `get_last_messages`) |
| X1 | record + write | read-before-write turn: point reads, then the turn's writes, in one transaction | M2 then M5 and M3 |
| X2 | text + vector | fused search: M1 and M7 at depth 60, fused by RRF, top 10 | RRF k = 60 (*proposed*; to be read from Graphiti's `rrf` before freeze) |
| X3 | vector + write | search-before-write: M1 against existing memories, then M5 or M3 | mem0 `add`, LangMem extraction |
| X4 | record + vector | vector search joined to record reads (history, messages) | |
| X5 | graph + vector | vector seeds, then M8 | Graphiti, Cognee |
| X6 | graph + write | write a turn's nodes and edges with their vectors in one transaction | Cognee `add_data_points`, Graphiti bulk |
| X7 | record + text | BM25 search joined to record reads | |

Fusion and reranking run in the framework, so X2 times the two store reads and leaves the fusion to the client, the same for every engine. An engine that can fuse in one call may do so under rewrite R7.

**Data.** *Decided on 2026-11-30.* The candidates need conversation records with vectors, tenants, and a graph: LongMemEval's `S` histories (MIT; [LongMemEval](https://github.com/xiaowu0162/LongMemEval)), one tenant per history, one record per turn, vectors computed once with a pinned open embedding model and published with their checksum, and a graph from the conversation's own structure (session to turn, and next-turn edges, as Graphiti's `HAS_EPISODE` and `NEXT_EPISODE` edges). Entity extraction needs an LLM and is out of the first version. Small and large sizes: a published prefix of the tenants and all of them.

**Answers.** Exact, per tenant: brute-force top-k for M1 and for the seeds of M8 and X5, set equality for M8, and BM25 through the match check of the text lane for M7. The answer checks of M2 to M6, M9, X1 to X4, X6, and X7 are not written yet. They must be before freeze, because under rule 1 no cell counts as answered without one.

## Caps, budgets, and recall targets

Under N5, no threshold refers to one engine.

- **C1. Cell cap**, fixed per size and equal for every engine (*proposed*: 7,200 s small, 21,600 s large; the 2026 `small` and `medium` tier caps, `runner.TIMEOUT_BY_SCALE`, verified). A cell over the cap is `>cap`. The 2026 cap rule's reference to "the slowest ArcadeDB arm's median" (PROTOCOL.md section 2, shortfall 3) is dropped.
- **C2. Query budget**: three times the median over all engines' median latency for that query and size, from the first repetition, times the iteration count, the 2026 budget rule (PROTOCOL.md section 2, `derive_budgets.py`). A budget whose engines are fewer than half the roster is withheld and replaced by a fixed 600 s (*proposed*).
- **C3. Censoring by size** applies to every engine alike: an engine over the cap at the small size of a query is shown censored at the large size without running. This holds only where the large size is the same data at a larger scale, not where the two sizes are different datasets or runbooks (ANN-Benchmarks, BEIR, the streaming track).
- **C4. Recall target**: recall@10 of at least 0.95 on every vector query (dense, filtered, OOD, streaming, sparse, M1, X2, X3, X4, X5), except where a track defines its own threshold, which is then used (to be read for each Big-ANN track before freeze). Each engine's search breadth is calibrated to the target on held-out queries from a published seed, inside its own cell. A row more than 0.02 below the target is `not reached`, printed with its best recall. `not reached` is not among the seven outcomes of rule 5, and a row between 0.93 and 0.95 is below the stated target but printed with its time: both are open decision 11.
- **C5. Repetitions**: n = 3 per cell at both sizes, solo, as decided on #118 (2026-11-21 and 2026-11-23). The decision of 2026-11-23 also sets canary cells at the start, the middle, and the end of the pass as drift control. Which cells they are, and the drift that invalidates a pass, are not written yet.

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

## What is out, and why

| Out | Why |
|---|---|
| TPC-DS 4.0.0 (99 queries) | valid result sizes start at 1 TB, SF1 is for qualification only (Clause 3.1.2 and 3.3.4; verified); one relational analytics suite per instrument; a candidate for later |
| TPC-E | not read for this draft; its brokerage transactions need application logic per engine beyond one maintainer's budget (inference) |
| LDBC Graphalytics | algorithms (BFS, PageRank, WCC, CDLP, LCC, SSSP), not queries; last release 2023-04-12 (verified) |
| LDBC FinBench | v0.2 is work in progress (verified in its README); revisit at a release |
| JOB, DSB, Redbench | optimizer stress tests or synthesised workloads, not suites with an answer set per engine family |
| YCSB production mixes (Cao 2020) | no specification or answer set; the owner's decision limits the selection rule to agent memory and cross-model |
| Document-shaped JSON lanes | no suite with a specification and answer set; under #118 the data is table-shaped, and a document store keeps one document per row |
| The 2026 hand-written queries | ours, not a suite; the 2026 rows stay as history and are not compared with the new host's rows (#118, 2026-11-23) |
| Lifecycle and restart | operational measurements, not queries; kept as declared measurements outside this list |
| VIBE, VectorDBBench, BigVectorBench | not read for this draft; VectorDBBench is vendor-sponsored; candidates for modern embedding sizes in a later version |
| The four non-public BEIR datasets | not downloadable |
| Entity extraction in the memory lane | needs an LLM in the data generation |

## Licences and fair use

| Source | Licence | What it requires of us |
|---|---|---|
| TPC-H, TPC-C | TPC EULA 2.2 for the tools (verified) | results "clearly identified as not being comparable to TPC Benchmark Results" (Clause 4.c); "Derived from" before the benchmark name, the disclaimer of Policies 6.20 Clause 8.1.5, every deviation noted, no TPC metric (QphH, tpmC) (verified) |
| YCSB | Apache-2.0 | attribution |
| LDBC SNB, BI, LSQB | code Apache-2.0, specification CC BY 4.0 (verified); no licence found for the generated data | attribution; the LDBC fair use page suggests "These are not LDBC Benchmark Results" (verified) |
| ANN-Benchmarks | MIT (code); no dataset licence stated (verified) | attribution; flag: SIFT (INRIA TEXMEX) and Deep1B (Yandex) terms not read |
| Big-ANN 2023 | MIT (code); YFCC CLIP and Text2Image CC BY 4.0; MS MARCO "Free NC", SPLADE CC BY-NC-SA; MS Turing "non-commercial research purposes only" (verified on the track page; the README's sparse row says CC BY 4.0 and disagrees) | attribution with the licence named; kept, downloaded from the source, never re-hosted (decided 2026-11-30, below) |
| BEIR | code Apache-2.0; per dataset in the paper's Appendix E (for example SciFact CC BY-NC 2.0, SCIDOCS GPL-3.0, TREC-COVID a licence agreement; verified) | attribution with the licence named; the NC and GPL sets kept, downloaded from the source, never re-hosted (decided 2026-11-30, below) |
| MS MARCO | "non-commercial research purposes only" (verified) | as above |
| TSBS | MIT | attribution |
| LongMemEval | MIT | attribution |
| mem0, Graphiti, Letta, Cognee; LangMem | Apache-2.0; MIT | none: we read their code and do not redistribute it |

**Non-commercial and GPL data, decided on 2026-11-30.** MS MARCO, MS Turing, SPLADE, SciFact, and SCIDOCS stay in the instrument, because MMDBBench is free public research and sells nothing. Every page that shows results on a dataset credits the dataset and names its licence, and every dataset is downloaded from its source: MMDBBench never re-hosts the data. This includes the ground truth that ships with a dataset (rule 7).

The statement for every page that shows these results (*proposed*): "These workloads are derived from TPC-H, TPC-C, YCSB, LDBC SNB, LSQB, ANN-Benchmarks, Big-ANN, BEIR, and TSBS. They are not comparable to published TPC results, these are not LDBC Benchmark Results, and the deviations from each specification are listed on this page."

## Open decisions

Decisions 1, 2, and 6 were made on 2026-11-30. Each of the others has a recommendation, and all are the owner's to make.

| # | Decision | Recommendation |
|---|---|---|
| 1 | the threshold of S4 and S5 | **decided 2026-11-30:** two of five |
| 2 | the memory lane's data | **decided 2026-11-30:** LongMemEval `S` (MIT), the graph from the conversation's own structure, no entity extraction in the first version |
| 3 | the TPC-C implementation | BenchBase's generator and texts, with its version pinned |
| 4 | the sizes marked *proposed* (TPC-C, YCSB, TSBS, BEIR split) | as drafted; fix them in the review |
| 5 | the reference implementations where a suite names none | PostgreSQL and DuckDB |
| 6 | the non-commercial and GPL data terms (MS MARCO, MS Turing, SPLADE, SciFact, SCIDOCS) | **decided 2026-11-30:** kept; each dataset and its licence credited on the page, downloaded from the source, never re-hosted ([Licences and fair use](#licences-and-fair-use)) |
| 7 | the filtered and OOD tracks, which have no small size | large size only, not a subset of our own |
| 8 | K bindings per query | 30 everywhere a suite does not fix it |
| 9 | the caps C1 and the fallback budget of C2 | as drafted |
| 10 | when to freeze | after the LDBC review and one vendor round, as a tagged release with a DOI |
| 11 | how `not reached` and a recall between 0.93 and 0.95 are counted (C4 against rule 5) | `not reached` counts as `over cap`: not answered, never bold; the measured recall is printed beside every vector latency |

## Not verified in this draft

- The exact SF list of the Interactive v2 update streams, and v2's expected results at SF1 (we produce them).
- The stored width of the sparse ground truth, the streaming track's average over checkpoints, and the recall thresholds of each Big-ANN track.
- Whether `text2image-1M` has published ground truth.
- The YCSB workload order (a claim of the YCSB wiki, not read).
- Graphiti's RRF constant.
- The answer checks of twelve of the sixteen memory queries, the canary cells, and the drift band of C5 (not written yet).
- The SIFT and Deep1B data terms, and a licence for LDBC's generated data.
- The call graph of S5 is name-based: a function name defined twice merges both bodies, and calls through other objects (`self.store.x`) are matched only by the pattern table, so the per-function classes in the TSV can be wider than one real call. Presence per framework (S4) does not depend on it.
