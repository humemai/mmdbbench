# Choosing representative queries

!!! note "Status"
    Research for the next MMDBBench ([#118](https://github.com/humemai/mmdbbench/issues/118)), written on 2026-11-30. It decides nothing. It changes nothing in the `2026-11` instrument, the harness, the exporter, or the 26.12.1 results. The design that applies it is [The next design](next-design.md). Every fact is dated. Each claim carries one of three tags: **verified** (read in the primary source for this document, with the section named), **claim** (a project's or vendor's statement about itself), or **inference** (our reasoning).

## The answer

Partly. MMDBBench's query tables time 46 operations (the lifecycle and restart tables aside). Of these, 15 come unchanged from a standard suite, 12 are adapted from one, and 19 are our own ([Part 3](#part-3-what-mmdbbench-runs-today)). The standard suites are themselves design points, not measurements: YCSB's authors say they did not model a particular application, and LDBC sets its query frequencies so that each query type takes about the same time.

Published measurements of real traffic exist for relational analytics, key-value stores, and time series. For documents, property graphs, and vector search we found no public production query log. For those models, "representative" can only mean "taken from the standard suites and covering their documented choke points".

Where measurements exist, they differ from what MMDBBench runs:

- Real analytical queries are short, mostly join-free or with few joins, often exact repeats, and about half of all statements write.
- Real monitoring queries read the last day.
- In the agent-memory frameworks we read, vector searches are scoped to one user, agent, or group, and most are fused with a BM25 search.

MMDBBench's document analytics avoid joins by construction, because ArcadeDB's SQL has no ad hoc join. Its vector searches are unfiltered, on data of 96 and 128 dimensions. Its graph lane has no path query.

[Part 2](#part-2-a-selection-method) proposes a method:

- Take candidate queries only from outside sources: standard suites, published workload statistics, choke-point lists, and the code of memory frameworks at a pinned commit.
- Select by a written deterministic rule that gives an ordered list.
- Define each query by a specification whose result is the contract.
- Publish the list and its rules before any engine runs.
- Report every (engine, query) pair as one of seven outcomes, so that a missing query never helps an engine.

The rules that keep the design neutral, and the places where today's MMDBBench falls short of them, are in [Neutrality](#neutrality).

For the next MMDBBench (#118, designed in [The next design](next-design.md)), the evidence points to two rules. Where a suite with a specification and an answer set exists, run the whole suite unchanged. Use the selection rule only where no suite exists: cross-model queries. That is a recommendation; the decisions are listed in [What this changes](#what-this-changes).

## Comparison by model

| Model | Production evidence | Start from | Today S / A / O | Largest gap |
|---|---|---|---|---|
| Relational analytics | strong: Redshift, Snowflake, SQLShare, Tableau | TPC-H (22), Redbench | 2 / 0 / 3 | joins, writes, repeats |
| Document transactions | weak: no runtime study of MongoDB | TPC-C, YCSB A to F | 0 / 2 / 4 | YCSB mixes, key skew |
| Key-value | strong: Facebook and Twitter traces | YCSB, production mixes | no lane | all of it |
| Graph | moderate: survey, SPARQL logs, one FinBench ratio | LDBC SNB, LSQB, Graphalytics | 9 / 5 / 7 | paths, dates, messages |
| Dense vectors | weak: lab benchmarks only | Big-ANN tracks, VIBE | 1 / 2 / 0 | filters, modern sizes |
| Sparse vectors | weak | Big-ANN 2023 sparse | 1 / 0 / 0 | none for search |
| Full text | relevance sets, no load data | BEIR, Lucene task types | no lane | all of it |
| Time series | moderate: Gorilla, Monarch | TSBS, TSM-Bench | 2 / 3 / 1 | recency, concurrent ingest |
| Cross-model | framework code; benchmarks score answers | mem0, Graphiti, Letta | 0 / 0 / 4 | tenant filter, BM25 fusion |

S is standard and unchanged, A is adapted from a standard, and O is ours. The graph row adds the transactional table (`l2`) and the analytics table (`l2olap`). The cross-model row is the cross-model table (`e2`).

## Part 1: what real workloads look like

### Relational and analytical

**The TPC suites.** The current versions are TPC-H 3.0.1, TPC-DS 4.0.0, TPC-C 5.11.0, and TPC-E 1.14.0 ([TPC, current specifications](https://www.tpc.org/tpc_documents_current_versions/current_specifications5.asp), read 2026-11-30; verified).

- TPC-C fixes its mix: Payment at least 43%, Order-Status, Delivery, and Stock-Level at least 4% each, and New-Order the rest, about 45% (Clause 5.2.3; verified).
- TPC-H checks each query against a published answer set on a qualification database, with default substitution parameters (Clause 2; verified).
- "TPC-H Analyzed" (Boncz, Neumann, and Erling, TPCTC 2013) lists 28 choke points in six groups. We read this in a summary, not in the paper.

**Fleet studies.** These are the strongest evidence for any model.

[Redset](https://www.vldb.org/pvldb/vol17/p3694-saxena.pdf) (van Renen et al., "Why TPC Is Not Enough", PVLDB 17(11), 2024) analyses the Amazon Redshift fleet. Its [dataset](https://github.com/amazon-science/redset) is public (CC BY-NC 4.0): per-query metadata from 200 provisioned and 200 serverless clusters over three months of 2024, without SQL text. Verified in Tables 2, 4, and 5:

| Measure | Fleet | TPC-H | TPC-DS |
|---|---|---|---|
| SELECT, share of statements | 48.9% | 75.9% | 79.2% |
| SELECT, share of runtime | 28.6% | 91.6% | 86.7% |
| hash joins per query | 0.48 | 2.54 | 5.46 |
| scans per query | 2.03 | 4.00 | 9.17 |
| scans with no predicate | 20.9% | 51.1% | 35.7% |

Further Redset findings (verified):

- INSERT is 19.5% of statements, COPY 7.4%, DELETE 6.6%, and UPDATE 3.8%.
- 86.9% of queries finish under one second; no TPC-H query does.
- In half of the clusters, 80% of queries exactly repeat an earlier one (Section 4.4).
- Fewer than 0.1% of queries run longer than an hour, but they use about 25% of the resources (Section 3.4).
- The authors' summary: "TPC-DS only represents the tail end of analytical workloads" (Section 1).

[The Snowflake BI study](https://www.vldb.org/pvldb/vol18/p5126-bress.pdf) ("Workload Insights From The Snowflake Data Cloud", PVLDB 18(12), 2025) covers 667M queries from BI tools, with ETL excluded. Verified in Tables 1, 7, and 8 and Figures 6 and 10:

- GROUP BY appears in 55% of queries, ORDER BY in 54%, JOIN in 46%, LIMIT and CTE in 25% each, and window functions in 11%.
- Of the queries with a join, 34% have one or two joins, against 9% in TPC-DS.
- Outer joins are 37% of joins, against 3% in TPC-DS. Text join keys are 46%, against 17%.
- 70% of queries produce fewer than 1,000 groups, while 45% of TPC-DS queries produce more than a million.
- Flag: the study is vendor-run and releases no data. Its abstract says two weeks, while Section 2.1 says seven days.

Smaller studies:

- [SQLShare](https://homes.cs.washington.edu/~billhowe/publications/pdfs/jain2016sqlshare.pdf) (Jain et al., SIGMOD 2016) holds 24,275 hand-written science queries. They average 2.31 tables, and 96% are distinct strings. The SDSS log of 7M queries, by contrast, reduces to 686 plan templates (Section 6.2; verified). Repetition therefore depends on who writes the queries: dashboards repeat, people exploring do not.
- [Get Real](https://cs.cit.tum.de/fileadmin/w00cfj/dis/papers/getreal.pdf) (Vogelsgesang et al., Tableau, DBTest 2018) analysed about 250k queries. 97.8% scan a table, 80.7% group, and 4.5% have an inner join; 48.8% of values are strings (Table 2; verified).

**Benchmarks that claim more realism.**

- [JOB](https://www.vldb.org/pvldb/vol9/p204-leis.pdf) (Leis et al., PVLDB 9(3), 2015) has 113 queries with 3 to 16 joins, 8 on average (Section 2.2; verified). It is an optimizer stress test. Against the fleet averages above, it is not representative (inference).
- [DSB](https://www.vldb.org/pvldb/vol14/p3376-ding.pdf) (PVLDB 14(13), 2021) adds skew and correlation to TPC-DS.
- [Redbench v2](https://arxiv.org/abs/2511.13059) (PVLDB 19(1), 2026) builds workloads from Redset by matching trace entries to TPC and JOB templates. It shows that replaying a fixed list round-robin gives caching speedups of at most 1.08x, against more than 3x on the synthesised workload (Table 4; verified): a fixed list misses the repetition that real workloads have.
- A DBTest 2026 paper ([Georgoulakis Misegiannis et al.](https://db.in.tum.de/~georgoulakis/papers/dbtest26-final.pdf)) adds that telemetry does not identify query structure, so synthesis "remains challenging at the query level" (Section 3; verified).

**Transactional (OLTP) workloads.** We found no published production mix per transaction type. [Rehrmann et al.](https://doi.org/10.14778/3401960.3401967) (PVLDB 13(10), 2020) cite three findings (secondary: we read the citation, not the original works):

- 89% of 7,383 open-source projects issue at most ten distinct statements.
- Two thirds of an SAP ERP workload is ten prepared statements.
- Reads are 70% to 90% of OLTP.

**Inference for selection.** The most common real analytical query is a short, repeated aggregation with GROUP BY and ORDER BY over one table or a few joins, often filtered on a string. The expensive tail is rare but dominates cost. TPC-H covers the tail. A selection should cover both, and include writes.

### Documents

**YCSB.** The [YCSB paper](https://www2.cs.duke.edu/courses/fall13/compsci590.4/838-CloudPapers/ycsb.pdf) (Cooper et al., SoCC 2010) defines workloads A to E in Table 2. Workload F is defined only in the [repository's workload files](https://github.com/brianfrankcooper/YCSB/tree/master/workloads). Verified:

| Workload | Mix | Key choice |
|---|---|---|
| A | read 50, update 50 | zipfian |
| B | read 95, update 5 | zipfian |
| C | read 100 | zipfian |
| D | read 95, insert 5 | latest |
| E | scan 95, insert 5 | zipfian start, scans up to 100 |
| F | read 50, read-modify-write 50 | zipfian |

Records have ten fields of 100 bytes each. The authors write: "We did not attempt to exactly model a particular application" (Section 4; verified). The mixes are design points, not measurements.

**MongoDB and other document stores.** We found no published fleet statistics on how often MongoDB serves `_id` reads, secondary-index finds, or aggregations. MongoDB offers per-deployment tools, `$queryStats` and [Query Shape Insights](https://www.mongodb.com/docs/atlas/query-shape-insights/) (claim).

- [Cherry et al.](https://csnagy.github.io/research/pdfs/2022/Cherry2022-preprint.pdf) (SANER 2022) found 19,093 database access sites in 307 JavaScript projects, a median of 19 per project (Table I; verified). These are call sites in code, not runtime frequencies.
- [JSONBench](https://clickhouse.com/blog/json-bench-clickhouse-vs-mongodb-elasticsearch-duckdb-postgresql) (ClickHouse, 2025) is analytics only and vendor-run.

**In users' words.** A YCSB issue says the "time has come to move from simplistic workloads to more realistic ones" ([#264](https://github.com/brianfrankcooper/YCSB/issues/264)). A MongoDB research post (2026-08-11) calls such benchmarks "some past person's guess about what a representative workload looks like" ([MongoDB Research](https://www.mongodb.com/company/research/distributed-systems-research-group/lets-not-waste-time-on-excessive-benchmarking); vendor blog).

**Inference.** For documents there are no measured shares, so a query list can be standard-derived (YCSB mixes for single operations, TPC-C for transactions) and cannot be measurement-weighted.

### Key-value

Three peer-reviewed production studies:

- [Cao et al.](https://www.usenix.org/conference/fast20/presentation/cao-zhichao) (FAST 2020) traced RocksDB at Facebook (verified in Sections 1, 4.1, and 4.2):
  - ZippyDB's mix is Get 78%, Put 13%, Delete 6%, and Iterator 3%. UP2X is 92.53% Merge, which is read-modify-write.
  - In ZippyDB, about 1% of the keys take about half of all Gets. More than 60% of UDB iterators read one key.
  - Against the real traces, YCSB "causes at least 500% more read-bytes and delivers only 17% of the cache hits", because it has no key-space locality.
- [Atikoglu et al.](https://doi.org/10.1145/2254756.2254766) (SIGMETRICS 2012) report a GET to SET ratio of 30:1 in Facebook's Memcached. We verified this in the abstract only.
- [Yang et al.](https://www.usenix.org/conference/osdi20/presentation/yang) (OSDI 2020) studied 153 Twitter cache clusters (verified):
  - More than 35% of the clusters are write-heavy, with over 30% writes.
  - Key popularity is close to Zipfian.
  - Object sizes run from a few bytes to tens of kilobytes.
  - A [dataset](https://github.com/twitter/cache-trace) of 54 clusters is open.

**Inference.** No single ratio represents key-value workloads. A selection should take a few published mixes, with skew and key locality, rather than one mix.

### Graph

**LDBC SNB.** The [specification](https://arxiv.org/abs/2001.02299) is at version 2.2.4 (2024-09-07). It is a technical report, not peer reviewed. Verified in chapters 6 and 7:

- Interactive v1 has 14 complex reads (IC), 7 short reads (IS), and 8 inserts. It has no deletes and no property updates.
- Interactive v2 adds 8 deletes and replaces IC14 with a cheapest-path query. Its mix is about 8% complex reads, 72% short reads, 20% inserts, and 0.2% deletes.
- The specification said in January 2024 that v2 could not yet be audited.
- The frequencies are set so that "each query type is expected to take the same amount of time" (Section 7.2). In v1 this means about one complex read per 2.74 updates at SF1 (inference, computed from Table 6.1).
- The [audit page](https://ldbcouncil.org/benchmarks/snb/interactive/) lists 12 audited v1 results from 2020 to 2026, and no v2 result.
- The BI workload ([Szárnyas et al., PVLDB 16(4), 2022](https://doi.org/10.14778/3574245.3574270)) has 20 queries, which must be written in a domain-specific language, with daily insert and delete batches.

**Other LDBC and related suites.**

- [LDBC Graphalytics](https://www.vldb.org/pvldb/vol9/p1317-iosup.pdf) (PVLDB 9(13), 2016) chose six algorithms (BFS, PageRank, WCC, CDLP, LCC, and SSSP) from surveys of 124 and 44 research articles (Section 2.2; verified). That measures what papers study, not what users run.
- [LDBC FinBench](https://www.vldb.org/pvldb/vol18/p3007-qi.pdf) (PVLDB 18, 2025) is the only LDBC workload with a production figure (Section 4.3; verified). It profiled a read-to-write ratio of 20:1 in a real financial graph, which is 4.8% writes. Its simple reads stay within two hops. Its complex reads follow paths of up to three hops inside time windows.
- [LSQB](https://github.com/ldbc/lsqb) (GRADES-NDA 2021) states its goal as testing the optimizer and the execution engine. It makes no claim to represent real workloads.

**Real graph workloads.**

- [Sahu et al.](https://arxiv.org/abs/1709.03188) (PVLDB 11(4), 2017; VLDB Journal 2020) surveyed 89 users (Table 10; verified; the percentages are computed):

  | Computation | Share of users |
  |---|---|
  | connected components | 61.8% |
  | neighbourhood queries | 57.3% |
  | shortest paths | 48.3% |
  | subgraph matching | 37.1% |
  | reachability | 30.3% |

- [Bonifati, Martens, and Timm](https://arxiv.org/abs/1708.00363) (VLDB Journal 2020) analysed SPARQL logs: 56.45% of queries use at most one triple pattern and 99.32% use at most twelve. The overwhelming majority are acyclic (verified).
- In the [Wikidata logs](https://perso.liris.cnrs.fr/angela.bonifati/pubs/p127-bonifati.pdf) (WWW 2019), 24.03% of queries use property paths, which is variable-length navigation. 85% of organic queries and 98% of robotic queries are stars (verified).
- We found no study of real Cypher or Gremlin query logs, and no measured hop distribution for GraphRAG or agent knowledge graphs.

**In users' words.** "The only way to get usable benchmark data is to run your own workloads" ([Hacker News, 2023](https://news.ycombinator.com/item?id=34342371)).

**LDBC choke points.** The specification (Appendix A) lists 39 choke points in nine groups. The coverage column is our mapping (inference).

| Group | Choke points | Covered today by |
|---|---|---|
| 1 aggregation | 1.1 to 1.4 | 1.2, 1.3: the analytics with groups and top ten |
| 2 joins | 2.1 to 2.6 | 2.1, 2.3: hop reads; 2.5: triangle count, LSQB Q3 |
| 3 data access locality | 3.1 to 3.3 | 3.3: hop reads |
| 4 expressions | 4.1 to 4.3 | none |
| 5 sub-queries | 5.1 to 5.3 | 5.1: LSQB Q8 and Q9, as anti-joins |
| 6 reuse and concurrency | 6.1 | none |
| 7 paths | 7.1 to 7.8 | none |
| 8 language features | 8.1 to 8.6 | 8.1: LSQB Q8 and Q9; 8.2: degree distribution |
| 9 updates | 9.1 to 9.5 | 9.1, 9.2: insert; 9.3, 9.5: detach delete |

**Inference.** In real graph logs, small star-shaped lookups dominate by count. Variable-length paths are a quarter of Wikidata's queries and are used by half of the surveyed users. Writes are 5% (FinBench) to 20% (SNB v2) of operations. MMDBBench has no path query and no date filter. Its property update has no LDBC counterpart.

### Vectors

**The standard benchmarks.**

- [ANN-Benchmarks](https://arxiv.org/abs/1807.05614) (Information Systems, 2020) measures in-memory, unfiltered, single-threaded search on datasets of 25 to 960 dimensions. Its SIFT and DEEP files are the ones MMDBBench uses. An open issue says that a "single-threaded benchmark is unlikely to project their true potential" ([#568](https://github.com/erikbern/ann-benchmarks/issues/568)).
- [Big-ANN 2023](https://arxiv.org/abs/2409.17424) added four tracks, all with k = 10 on 8 vCPU and 16 GB (verified):
  - Filtered: 10M YFCC CLIP vectors; each query carries one or two tags from a vocabulary of 200,386.
  - Sparse: MS MARCO encoded with SPLADE, 8.8M vectors and 6,980 queries.
  - Out of distribution: text queries against image vectors.
  - Streaming: an index that starts empty, driven by a runbook. Its [final runbook](https://github.com/harsha-simhadri/big-ann-benchmarks/blob/main/neurips23/runbooks/final_runbook.yaml) has 320 insert, 320 delete, and 640 search steps, as we counted them. A summary of the paper gave a different ratio, and we have not reconciled the two. The organisers found a caching bug in the streaming recall, and the ranking changed after the fix.
- The paper calls filtered search "natural and pervasive", but gives no production share and no selectivity distribution.

**Newer claims of realism.**

- [VectorDBBench](https://github.com/zilliztech/VectorDBBench) is sponsored by Zilliz, the company behind Milvus (vendor flag). Its cases use 768, 1,024, and 1,536 dimensions, filter rates of 1% and 99%, streaming at 500 rows per second, and multi-tenant search ([`cases.py`](https://github.com/zilliztech/VectorDBBench/blob/main/vectordb_bench/backend/cases.py); verified).
- [VIBE](https://arxiv.org/abs/2505.17810) (2025 to 2026) uses modern embeddings, and 8 of its 19 datasets are out of distribution. Its authors write that "existing benchmarks no longer represent modern ANN applications".
- [BigVectorBench](https://github.com/BenchCouncil/BigVectorBench) (PVLDB 2025) adds compound queries: filter, multi-vector, and multi-modal.
- [Iff et al.](https://arxiv.org/abs/2507.21989) (2025) compare filtered search on 4,096-dimension embeddings. They find that pre-filtering wins at low selectivity.

**What we did not find.** No public study of production vector query logs: no share of filtered queries, no selectivity distribution, no insert and delete rates.

**Inference.** The 2026 dense lane runs the classic standard: SIFT and DEEP, top ten, unfiltered. Modern embeddings have 768 to 4,096 dimensions. The filter is the norm in agent memory (see below).

### Full text

- [BEIR](https://arxiv.org/abs/2104.08663) (NeurIPS 2021 Datasets and Benchmarks) and [MS MARCO](https://arxiv.org/abs/1611.09268) are relevance benchmarks.
  - MS MARCO's questions are "sampled from Bing's search query logs". Its dev set of 6,980 queries is the same query set as the Big-ANN sparse track.
  - The [TREC 2019 Deep Learning](https://arxiv.org/abs/2003.07820) tasks have 43 judged test queries each.
  - None of them defines arrival rate, concurrency, or updates (inference from what they contain).
- On the systems side:
  - [search-benchmark-game](https://github.com/quickwit-oss/search-benchmark-game) takes AOL-log queries and runs each one as an intersection, a union, and a phrase, counting or returning the top ten with caches off (verified). It is run by the tantivy authors (vendor-adjacent).
  - [Lucene's nightly benchmark](https://github.com/mikemccand/luceneutil) groups its tasks into term, phrase, boolean, fuzzy and prefix, range, sort and facet, filtered, and vector (verified).

**Inference.** Query text can come from MS MARCO and BEIR, operation types from the Lucene categories, and the hybrid BM25 plus vector search from the memory frameworks.

### Time series

**TSBS.** [TSBS](https://github.com/timescale/tsbs) defines its queries in its README and in code (verified):

- In the devops code, double-groupby and high-cpu cover 12 hours and cpu-max-all covers 8 hours.
- lastpoint is "the last reading for each host".
- groupby-orderby-limit takes the last five minute-buckets before a random end time.

TSBS gives no reason for its choice of queries. It has no paper, is vendor-run, and has had four commits since the start of 2023, two of them in November 2026.

**Production evidence.**

- [TSM-Bench](https://www.vldb.org/pvldb/vol16/p3363-khelifati.pdf) (PVLDB 16(11), 2023) took six requirements from practitioners: range fetch, threshold, prediction statistics, downsampling, interpolation, and similarity (Section 3; verified).
- [Gorilla](https://www.vldb.org/pvldb/vol8/p1816-teller.pdf) (PVLDB 8(12), 2015): "at least 85% of all queries" read data from the past 26 hours. Reads are a couple of orders of magnitude rarer than writes and come mostly from dashboards and alerting (Section 1; verified).
- [Monarch](https://www.vldb.org/pvldb/vol13/p3181-adams.pdf) (PVLDB 13(12), 2020): the median query reads one series and the 99.9th percentile reads 12,500. Standing queries are a large share (Section 7.2.1; verified).

**Inference.** By count, recent single-series queries dominate. By cost, all-host aggregations dominate. Ingest runs at the same time as queries, and TSBS does not test that.

### Memory frameworks as a source

MMDBBench has no agent memory lane. The code of memory frameworks is a source of evidence for the cross-model classes and for the filter and fusion rows of the vector and text lanes.

**The benchmarks.** [LoCoMo](https://arxiv.org/abs/2402.17753) (ACL 2024), [LongMemEval](https://github.com/xiaowu0162/LongMemEval) (ICLR 2025), and [MemoryAgentBench](https://github.com/HUST-AI-HYZ/MemoryAgentBench) score answer quality with an LLM judge. None of them reports a database operation.

The vendors' LoCoMo numbers are disputed. Mem0's [paper](https://arxiv.org/abs/2504.19413) scored Zep at 65.99%. Zep [answered](https://www.getzep.com/blog/lies-damn-lies-statistics-is-mem0-really-sota-in-agent-memory/) with 84%, then corrected itself to 75.14% after a scoring error was found ([zep-papers#5](https://github.com/getzep/zep-papers/issues/5)). An outside re-scoring is open ([mem0#7235](https://github.com/mem0ai/mem0/issues/7235)). This is a credibility flag on every number from either vendor.

**What the frameworks issue.** We read the code at pinned versions, read only. The rows are verified at the files named; the totals are inference.

| Framework, version | Write per turn | Read per query |
|---|---|---|
| [mem0](https://github.com/mem0ai/mem0) main `cae3d8c` (2.2.1) | 1 tenant-filtered vector search (top 10), batch insert of new memories, scan of up to 10,000 entity rows, entity search batch, entity updates, history write | filtered vector top max(4 x limit, 60), filtered BM25 at the same depth, up to 8 entity searches (top 500), fusion in the application |
| [Graphiti](https://github.com/getzep/graphiti) main `343a7bb` (release 0.32.1) | read the last 3 episodes, 1 group-scoped cosine search per extracted node, 2 hybrid edge searches (BM25 plus cosine, RRF) per extracted fact, invalidation of old edges by update, 1 bulk write transaction | edge BM25 plus cosine with RRF, limit 10, group-scoped; optional BFS of 1 to 3 hops |
| [Letta](https://github.com/letta-ai/letta) 0.16.8 | batch message insert, optional embedding insert, memory-block update | hybrid vector plus BM25 with tag and date filters, or a pgvector ORDER BY ... LIMIT |
| [LangMem](https://github.com/langchain-ai/langmem) (main, 2026-11-30) | store put or delete | store search, limit 10 |
| [Cognee](https://github.com/topoteretes/cognee) (main, 2026-11-30) | not read | 5 vector searches (top 100), the neighbourhood of 10 seeds, top 5 triplets |

The files read:

- mem0: `mem0/memory/main.py`.
- Graphiti: `graphiti_core/graphiti.py`, `utils/maintenance/node_operations.py`, `utils/maintenance/edge_operations.py`, `search/search_utils.py`.
- Letta: `services/tool_executor/core_tool_executor.py`, `services/message_manager.py`.
- LangMem: `src/langmem/knowledge/tools.py`, `extraction.py`.
- Cognee: `modules/retrieval/utils/brute_force_triplet_search.py`.

The frameworks change fast. mem0 removed graph memory from its open-source package and no longer issues updates or deletes of memories. Letta moved its source to `letta-code`.

**Inference.** The representative memory read is:

1. a tenant-filtered vector top-k, with a wider candidate set,
2. fused with a BM25 search,
3. then a graph expansion of 1 to 3 hops.

The representative write reads before it writes, batches its inserts, and updates edge properties for time validity.

## Part 2: a selection method

### Where candidates come from

In order of precedence:

1. A query from a standard suite with a specification and an answer set, unchanged.
2. A standard query adapted under a written rule.
3. A query derived from published workload statistics, or from the code of a memory framework at a pinned commit.
4. Our own query, only for a stratum that has no candidate. It is labelled as ours.

No candidate comes from an engine's results or from what an engine does well.

### Features and weights per model

Each candidate is described by features that do not depend on any engine. The share each stratum gets comes from a published source.

| Model | Features | Weights from |
|---|---|---|
| Relational | statement type, joins, tables, group-by, order and limit, predicate kind, result size | Redset metadata, Snowflake 2025 tables |
| Documents, key-value | operation, key distribution, record size, scan length, transaction size | YCSB A to F, Cao 2020, Yang 2020 |
| Graph | hops, shape (star, chain, cycle), variable-length path, aggregation, date filter, write kind | Sahu Table 10, SPARQL and Wikidata logs, FinBench, SNB v2 mix |
| Vector | filter and its selectivity, k, dimensions, in or out of distribution, concurrent writes | Big-ANN tracks, VectorDBBench cases, framework code |
| Full text | term, boolean, phrase, top-k with count, filtered, hybrid | Lucene tasks, search-benchmark-game, framework code |
| Time series | window age, series fan-in, aggregation, threshold, downsampling, concurrent ingest | Gorilla, Monarch, TSBS, TSM-Bench |
| Cross-model | the operation sequence of one turn | framework code at pinned commits |

The choke points of the matching standard (the LDBC list above, the TPC-H choke points) are a coverage requirement on top of the weights.

### The rule

1. **Fix N per model before reading the candidates.** Use the same N for every model, so that no model gets more weight. N comes from the time budget.
2. **Build the candidate pool.** Tag every candidate with its features, the choke points it covers, its source, and its status.
3. **Cut the feature space into strata** at the granularity the published statistics give, for example the join-count bins of the Snowflake study. A stratum's weight is its published share by count. Where the source also gives the share of runtime, as Redset does, report both.
4. **Order the list greedily.** At each step, take the candidate that adds the most uncovered weight: its stratum's share not yet represented, plus a fixed bonus for each choke point not yet covered. Break ties in this order:
   - source precedence: standard, then adapted, then derived;
   - the suite's own query number;
   - a published seed.

   This is weighted greedy set cover. [Chaudhuri et al.](https://doi.org/10.1145/564691.564747) (SIGMOD 2002) cast workload compression as k-median clustering. [Phansalkar et al.](https://doi.org/10.1145/1250662.1250713) (ISCA 2007) chose SPEC CPU subsets by clustering features that do not depend on the machine. Here the features come from published statistics, never from engine timings.
5. **Stop at N.** The list is ordered, so a smaller budget takes a prefix and nothing is re-chosen after a run.
6. **Generate the parameters** with the suite's own generator (LDBC's parameter curation, TPC's qgen) and a published seed. Run each query with K distinct values. Where the evidence says repeats dominate (Redset: 80% exact repeats in half of the clusters), also run a declared repeated-parameter case.
7. **Publish before the first timed row**, in this repository, the pool, the features, the weights with their sources, the rule, the seed, the list, and the [checksums of the expected answers that the run makes](https://github.com/humemai/mmdbbench/blob/main/research/studies/small-pass-20261227/ANSWERS.sha256). The answers themselves come in the tagged release with a DOI, together with the results (*changed on 2026-12-24*, [decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)).
8. **Control changes.** A change is a new protocol version, and the rows measured under the old list stay. No query is removed after results are seen. A size exclusion follows a rule written in advance and applies to every engine.

### One logical query across languages

Each query has a specification in LDBC's style:

- a definition in prose;
- the parameters and how they are generated;
- the schema of the result;
- a total order with tie-breaking keys;
- a numeric tolerance. LDBC's tolerance: counts exact, sums and averages to eight significant digits, centralities within 1% (spec 9.3.1; verified);
- the semantic choices, such as direction and walk semantics;
- a reference implementation in two independent languages. SQL and Cypher both exist for LDBC.

The result on the validation dataset is the contract: an implementation is correct if it returns that result.

LDBC also restricts how implementations are written (spec 9.4.5 and 9.5.5.3; verified):

- a read query must be one that "could plausibly be written by an application developer";
- it may carry no join-order, index, or cardinality hints;
- BI forbids query-specific stored procedures.

Each engine runs its own idiomatic language, with the indexes its vendor documents.

MMDBBench already has most of the machinery ([PROTOCOL.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PROTOCOL.md), section 2): answer digests, numeric declarations per query and never per engine, exact counts, total orders for every LIMIT, and one undirected rule for every graph dialect. What is missing:

- a written specification per query, outside the code;
- expected results on a validation dataset, with their checksums published before the runs and the files with the release ([changed on 2026-12-24](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24));
- a second, independent reference implementation.

### Rewrite rules fixed in advance

Some engines can answer a query only after a rewrite. A rewrite is allowed only if it is on a list fixed before the runs, and the list applies to every engine. Examples:

- **R1:** a join written with the language's documented join construct (`$lookup`, an AQL `FOR ... FILTER`, a SurrealQL subquery).
- **R2:** an undirected pattern written as the union of both directions.
- **R3:** relationship isomorphism written as vertex inequality in a simple graph. The harness already does this for FalkorDB and LadybugDB (`REPEATS_RELATIONSHIPS` in [l2_graph.py](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/l2_graph.py)).
- **R4:** LIMIT with ties resolved by the specification's total order.
- **R5:** date arithmetic through the documented function.

Every rewritten cell carries the id of its rule. A rewrite that is not on the list makes the cell "cannot be expressed", and the attempt is recorded. Rules are added only between protocol versions.

### Outcomes per (engine, query)

| Outcome | Meaning | Cell shows | In counts and rankings |
|---|---|---|---|
| answered | matches the specification's result | the number | ranked |
| rewrite | answered through a listed rule | the number, marked with the rule | ranked, marked |
| cannot express | the language lacks the construct | `n/e`, a note with what was tried | not answered |
| error | the engine refused or failed | `err` and the error text | not answered |
| wrong | the answer differs from the specification | `wd`, no time | not answered, never fast |
| over cap | over the time budget or the memory cap | `>2 h`, `>budget`, `OOM` | a bound at the cap |
| not run | the harness did not run it | `not run` and the reason | no engine mark |

How aggregates and rankings treat these outcomes:

- **Coverage** is printed beside every comparison: for each engine, the number of the N queries answered, rewrites included.
- **Summaries.** None is published today, and we recommend keeping it that way. If one is ever published, it is computed over the queries that every compared engine answered and printed with the coverage. A second view gives every query that was not answered the cap's value, so a missing query costs as much as the slowest allowed answer and can never make an engine look better.
- **Bold best value.** It is chosen only among answered and rewritten cells, and only in a column where every engine has an outcome other than "not run".
- **Wrong answers** are never timed and never ranked.
- **No counts of "wins"** per engine are published.

### How the page shows absences today, and what changes

**Today** ([PAGE-SPEC.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PAGE-SPEC.md), [PROTOCOL.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PROTOCOL.md)):

- A cell that ran and did not finish prints its outcome:
  - `>2 h` and the other caps;
  - `OOM`, the same for every engine;
  - `lost`;
  - `err`;
  - `wd`, a withheld wrong answer;
  - `re-run`, measured before a fix to our harness.
- A harness failure never gets an engine mark.
- An engine is left off a table only when its documentation and an exact error show that it cannot express the query, and a sentence under the table cites both.
- `equivalence_check` refuses a table where an engine skipped an operation without declaring it.
- A query excluded at one size is declared for every engine (`TIER_EXCLUDED`).
- The dense table prints `not reached` with the best recall, instead of a faster number at lower recall.
- No mean, median, or geometric mean across queries is published.
- The best value per column and size is bold.

**What changes:**

1. Add `rewrite` as an outcome, with the rule list. Today a rewrite such as the vertex-inequality form is a comment in the code, not a mark on the page.
2. Keep the documentation citation and the exact error for "cannot express", and add the query text that was tried.
3. Record absences per query, not per engine. Today an engine with no sparse index (ArangoDB, MongoDB, SurrealDB) has no row on the sparse table. In the new design it has a row of `n/e` cells, so the absence is visible where a reader looks for the number.
4. Print coverage per engine beside each table.
5. Bold a column only where its outcomes are complete.

## Neutrality

HumemAI maintains the Python bindings of ArcadeDB and a fork of the ArcadeDB engine, and the people who write MMDBBench's queries know ArcadeDB best. The design must not let that knowledge shape the result, for ArcadeDB or for any other engine.

### Rules (proposal)

- **N1. Outside sources only.** Queries and weights come from standard suites, published workload logs and statistics, choke-point lists, and framework code at pinned commits. They never come from what an engine does well or badly.
- **N2. Fixed before the run.** The list and its rules are published before any engine runs. Nothing is removed after results are seen. A query that no engine finishes stays, as a censored column.
- **N3. Same setup and effort.** Each engine gets its vendor's documented setup, indexes, and idiomatic query, with the same effort and the same rules. A log per engine records what was tuned and how long it took.
- **N4. One rewrite list** for all engines, fixed in advance.
- **N5. Neutral thresholds.** Caps, budgets, and recall targets are fixed numbers, or come from all engines' medians. They never come from one engine's rows.
- **N6. One arm per engine** in anything that ranks or bolds. Other deployments of the same engine are context.
- **N7. A conflict-of-interest statement** on the results page and in the documentation. *Dropped on 2026-11-30 (the owner's decision): the page carries no such statement. The method disclosures stay, such as the sentences under each table that say which choices favour ArcadeDB.*
- **N8. An outside review** of the list, the specifications, and the rules before the list is frozen. *Dropped on 2026-12-24: the list is frozen before the first timed row without waiting for one ([decision](decisions.md#the-author-sets-up-every-database-and-publishes-the-setup-2026-12-24)).*

### Where the protocol already chose against flattering the engines HumemAI maintains

- **Index decisions** are measured per engine. An index is added only where it helps that engine (the `l_shipdate` index, PROTOCOL.md section 7).
- **Elasticsearch's pruning** is disabled because, on this corpus, "the default's bias ran in our favor" (PROTOCOL.md section 7).
- **The dense table** headlines latency at matched recall and never prints a faster number at lower recall.
- **Strict durability** is published beside relaxed durability, and PROTOCOL.md says the framing "cuts against us as much as for us" (section 3).
- **Budgets** come from the median engine, never the slowest.
- **Numeric answer declarations** are per query, "never per engine".
- **The cross-model table** keeps engines without a document model, because dropping them "would flatter ArcadeDB by exclusion" ([#47](https://github.com/humemai/mmdbbench/issues/47)).

### Where today's MMDBBench falls short

| # | Shortfall | Where | Fix under the rules |
|---|---|---|---|
| 1 | The three extra document analytics were chosen so that every engine answers without a join, because ArcadeDB's SQL has no ad hoc join | [l1_tpc.py](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/l1_tpc.py) docstring | run TPC-H's 22; ArcadeDB's join queries become `n/e` or a listed rewrite (N1) |
| 2 | LSQB Q6 and Q9 were excluded at the full SF1 network after ArcadeDB's own first touch was measured, with the remark that dropping them "brings eight engines home, including both of ours" | `TIER_EXCLUDED` in [graph_common.py](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/graph_common.py) | keep every listed query and show `>cap` (N2) |
| 3 | The cap rule's reference includes the slowest ArcadeDB arm, "so no ArcadeDB arm is censored by the rule" | PROTOCOL.md section 2 | a cap from the median engine or a fixed number (N5) |
| 4 | The cross-model recall target is a fixed 0.95, but the search breadth (ef) that every engine not tuned inside the cell searches at is the smallest at which ArcadeDB's embedded arm reaches it, from an untimed sweep of ArcadeDB alone, so an engine that reaches the target sooner searches wider than it needs to | `SEARCH_EF` in [e2_hybrid.py](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/e2_hybrid.py) | each engine's own smallest breadth that reaches the fixed target (N5) |
| 5 | Served ArcadeDB is measured through the benchmark's own minimal HTTP client, with the vendor driver as a twin. The others use their vendors' clients | [26.12 instrument](https://github.com/humemai/mmdbbench/blob/30f235b0431d4f0316eb4c5ee7b173313e34fb36/docs/methodology.md#the-2026-11-instrument) | the vendor client for every engine as the headline, or a minimal client for all (N3) |
| 6 | ArcadeDB has four arms per table, and the page bolds the best value per column | [PAGE-SPEC.md](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/PAGE-SPEC.md) | one arm per engine for bold and ranking (N6) |
| 7 | The cross-model and lifecycle operations are ours, designed around the category ArcadeDB belongs to (the e2 docstring calls it "the thesis experiment") | `e2_hybrid.py`, `l5_lifecycle.py` | derive the memory workload from framework code (N1) |
| 8 | No conflict-of-interest statement on the page or in the documentation | README, `docs/` | none: N7 was dropped on 2026-11-30, and the method disclosures stay |
| 9 | The effort spent per engine is not recorded; the queries were tuned by people who know ArcadeDB's planner | for example the LSQB text note in `graph_common.py` | a tuning log per engine (N3) |

On item 9: the LSQB node-inequality text is LSQB's own canonical text, and restoring it sped Neo4j up as well. That case is fine. Our point is that no record would show the case where it is not.

### A draft statement for the page

"HumemAI, which runs MMDBBench, maintains the Python bindings of ArcadeDB and a fork of its engine. To limit the effect of that interest, the queries come only from published sources, the list and its rules are published before any engine runs, every engine runs its vendor's documented setup, and every vendor may correct its configuration." *Not used: N7 was dropped on 2026-11-30, so this statement goes on no page.*

### Who could review

*Not used: since 2026-12-24 the rules are frozen without an outside review ([decision](decisions.md#the-author-sets-up-every-database-and-publishes-the-setup-2026-12-24)). The candidates that were listed, by area:*

- the LDBC SNB task force, for the graph specifications and the LDBC fair-use wording;
- the authors of "Fair Benchmarking Considered Difficult" (CWI), for the method;
- the Redset and Redbench authors, for the relational weights;
- the Big-ANN organisers, for the vector tracks;
- the TSM-Bench authors, for time series;
- each vendor, for its own configuration and query text.

## Part 3: what MMDBBench runs today

Status: **S** is standard and unchanged in meaning (only an alias or the projection differs), **A** is adapted from a standard (same shape, changed definition), and **O** is ours (no outside source).

### Documents, transactions (`docs_oltp`)

| Operation | Status | Source, and what differs |
|---|---|---|
| new-order | A | TPC-C New-Order, reduced to one part read, one order insert, and one stock update; TPC-C's order has many lines and touches the warehouse, district, and customer |
| payment | A | TPC-C Payment, reduced to reading an order, marking it paid, and inserting a payment row |
| insert | O | a YCSB operation, run as 1,000 in a row rather than in a YCSB mix |
| read | O | a point read by key, as in YCSB |
| update | O | one field, as in YCSB |
| delete | O | YCSB has no delete |

Missing: the YCSB mixes A to F with their key distributions, and TPC-C's other three transactions (Order-Status, Delivery, Stock-Level).

### Documents, analytics (`docs_olap`)

| Operation | Status | Source, and what differs |
|---|---|---|
| Q1 | S | TPC-H Q1 with its validation parameter (90 days) |
| Q6 | S | TPC-H Q6 with its validation date range |
| top parts | O | chosen to need no join |
| ship mode | O | chosen to need no join |
| by month | O | chosen to need no join |

Missing: TPC-H's other 20 queries (all of them join), writes mixed into the analytics, repeated parameters, and string predicates.

### Graph, transactions (`l2`)

| Operation | Status | Source, and what differs |
|---|---|---|
| point | A | LDBC IS1 (profile of a person), with fewer fields |
| 1-hop | A | LDBC IS3 (friends of a person); here a count and an average age |
| 2-hop | O | no LDBC query counts distinct friends of friends |
| 3-hop filtered | A | the shape of LDBC IC1 (friends within three hops, filtered); here exactly three hops, an age filter, and a count |
| insert | A | LDBC INS1 (add person) and INS8 (add friendship) in one transaction |
| update | O | SNB has no property update |
| delete | A | LDBC Interactive v2 DEL1 (remove person) |

Missing:

- IC2 to IC14, and IS2 and IS4 to IS7, which read the message half;
- the shortest paths (IC13, IC14);
- date filters;
- a mix with LDBC's frequencies.

### Graph, analytics (`l2olap`)

| Operation | Status | Source, and what differs |
|---|---|---|
| average friend age, friends in same city, most friends, degree distribution, triangle count | O | hand-written; five operations |
| LSQB Q1 to Q9 | S | LSQB's canonical Cypher with only the alias changed; Q6 and Q9 do not run at the full SF1 network, declared for every engine; nine operations |

Missing: the BI queries, Graphalytics' six algorithms, and FinBench's time-window paths.

### Dense vectors (`l3d`)

| Operation | Status | Source, and what differs |
|---|---|---|
| search at matched recall | S | ANN-Benchmarks' SIFT (1M, 128 dimensions) and DEEP (9.99M, 96 dimensions) files with their ground truth, top ten |
| insert, then search | A | the idea of Big-ANN's streaming track, run as one delete and re-insert of records drawn from the ground truth at 1M, not as its runbook |
| delete, then search | A | as above |

Missing:

- filtered search;
- embeddings of 768 to 1,536 dimensions;
- out-of-distribution queries;
- a streaming runbook;
- a per-tenant filter.

### Sparse vectors (`l3s`)

| Operation | Status | Source, and what differs |
|---|---|---|
| search | S | Big-ANN 2023 sparse track: SPLADE on MS MARCO at 100k, 1M, and the full 8.84M, the track's exact top ten, 6,980 queries |

### Time series (`l4`)

| Operation | Status | Source, and what differs |
|---|---|---|
| newest reading | A | TSBS lastpoint returns the last reading of every host; here one host |
| one-hour range | A | TSBS single-groupby-1-1-1 uses five-minute buckets; here one-minute (measured, not a page column) |
| 12h aggregate | O | no TSBS query averages one metric over all hosts per hour; the nearest is cpu-max-all-8 |
| per-host hourly | S | TSBS double-groupby-1 (12 hours, one metric, per host per hour) |
| high usage | S | TSBS high-cpu-all (12 hours, `usage_user > 90`, every host), with a narrower projection |
| grouped, ordered, limited | A | TSBS groupby-orderby-limit uses minute buckets before a random end time; here hour buckets in a fixed window |

TSBS draws a random host and window for each query instance. The lane uses one fixed host and one fixed start ([l4_tsbs.py](https://github.com/humemai/mmdbbench/blob/freeze-2026-12-07/experiments/l4_tsbs.py)).

Missing: ingest concurrent with queries, cpu-max-all, the single-groupby variants with five metrics and eight hosts, recent windows, downsampling, gap filling, and correlation.

### Cross-model (`e2`)

| Operation | Status | Source, and what differs |
|---|---|---|
| transaction (vector, hop, record update) | O | a synthetic catalogue with 64 dimensions |
| retrieval | O | as above |
| graph-filtered search | O | as above |
| torn results under an injected failure | O | as above |

The nearest outside evidence is the framework read path: a vector top-k, then 1 to 3 hops. The lane has no tenant filter, no BM25 fusion, and no batched writes.

### Lifecycle and restart

Opening, the first query, a write, and closing, and a server's stop, restart, and first answer, are our own operational measurements. No outside workload source exists for them, and they are outside the question of representative queries. They stay as declared measurements of ours, and are not counted in the 46.

## The strongest case against

1. **There is nothing to weight with.** For documents, property graphs, vectors, and full text there is no measured production workload. Frequency weights would be invented, and "representative" would be a label on a design choice. It is more honest to say "standard" and stop there.
2. **A representative list is not a representative workload.** Redbench shows that replaying a fixed list misses repetition and caching. Gorilla and Monarch show concurrency and standing queries. MMDBBench runs one client, serially.
3. **Frequency weighting may measure the driver.** Weighting by frequency fills the benchmark with sub-millisecond queries, where a Python client's overhead dominates. The protocol already notes that client weight differs between engines.
4. **A new selection invites the critique it tries to avoid.** Audited suites already exist. Running TPC-H, LDBC SNB, YCSB, TSBS, Big-ANN, and BEIR unchanged needs no defence beyond their fair-use rules.
5. **It costs a great deal.** A specification and five idiomatic implementations per query, for about seven models, is large work for one maintainer. The 2026 lanes already took months.

These points argue for whole suites where they exist, and for the selection rule only where no suite exists. That is the recommendation below.

## What this changes

For the current plans:

- **The 26.12.1 landing and the `2026-11` instrument:** the rules stay, so the rows stay comparable. The page says shortfalls 1 to 4 under the tables they shape.
- **#118:** table-shaped data allows TPC-H's 22 queries and LDBC SNB's SQL and Cypher reference implementations on the same data. This document gives the rule for the query list.
- **[#105](https://github.com/humemai/mmdbbench/issues/105):** the per-turn operations of the frameworks give a derived agent-memory workload: tenant-filtered vector search, BM25 fusion, and read-before-write.
- **[#47](https://github.com/humemai/mmdbbench/issues/47):** the e2 operations are ours. A derived memory-turn workload could replace them or sit beside them.
- **The planned text and key-value lanes** (the #118 comment of 2026-11-22): BEIR queries with Lucene's task types and the hybrid search, and YCSB with one production mix.

Open decisions, each with a recommendation. All of them are the owner's to make.

| # | Decision | Recommendation |
|---|---|---|
| 1 | whole suites or a top N | whole suites where a specification and answer set exist; the ordered rule elsewhere |
| 2 | N and its allocation | the same N for every model, as an ordered list |
| 3 | weight by count or by runtime | allocate by count and reserve one slot per model for the expensive tail |
| 4 | a summary score | none, as today; coverage beside every table |
| 5 | the 2026 hand-written queries | keep them as a labelled continuity group outside the N |
| 6 | which frameworks define agent memory | mem0 and Graphiti at pinned commits, re-derived per release; Letta third |
| 7 | the form of pre-registration | a tagged release with a Zenodo DOI before the first run; *changed on 2026-12-24*: the state of `main` before the first timed row, and the release with the results ([decision](decisions.md#one-release-with-the-code-the-rules-and-the-results-2026-12-24)) |
| 8 | the conflict-of-interest statement | **decided 2026-11-30:** none (N7 dropped); the method disclosures stay |
| 9 | outside review | **dropped 2026-12-24:** the rules are frozen without waiting for one |
| 10 | neutral thresholds (cap rule, e2 recall target) | fixed numbers or all engines' medians in the next instrument; no change to `2026-11` |

The draft that applies decisions 1, 7, and 10 is [Pre-registration of the next instrument](preregistration-draft.md).

## Credibility flags

| Source | Flag | What rests on it |
|---|---|---|
| Redset | vendor-run; metadata without SQL text | relational weights (peer reviewed, data public) |
| Snowflake BI study | vendor-run, no data, internal date inconsistency | join and feature shares |
| TSBS | vendor-run, no paper, no rationale, dormant 2023 to 2026 | time-series query definitions |
| VectorDBBench | sponsored by Zilliz | modern vector case sizes |
| Mem0 and Zep papers | preprints, vendor-run, disputed scores | none of our numbers; context only |
| Sahu et al. | self-selected survey of 89 | graph stratum shares |
| FinBench | one production ratio | graph write share |
| LDBC SNB specification | technical report; v2 not yet audited | graph specifications |
| Framework operation tables | read from code; totals are inference; the code changes fast | the cross-model classes |
| Big-ANN 2023 streaming | caching bug fixed after the results; our runbook count not reconciled with the paper | streaming design |
| Redbench v2, DBTest 2026 | new, no independent reproduction | the "fixed list misses repetition" point |

Recommendations 1, 3, and 6 rest partly on flagged sources: TSBS and the LDBC specification (1), Redset (3), and the framework code (6).

## Searched for and not found

- A fleet-wide share of MongoDB `find`, `aggregate`, and `update`, or of `_id` reads against secondary-index reads.
- Any analysis of real Cypher or Gremlin query logs, or any Neo4j usage statistics.
- A measured hop distribution for GraphRAG or agent memory. We found only unverified blog figures.
- A production study of vector query logs (filter share, selectivity, insert and delete rates).
- A published production OLTP mix per transaction type.
- Pre-registration in database benchmarking. A TPC or LDBC specification works as one, because it fixes the queries, parameters, and answers before any system runs (inference).
- Statistics from Grafana, Prometheus, InfluxDB, or Timescale on the time ranges of real queries.
- Not read in full: the Snowset and Atikoglu papers, TPC-E's mix table, "TPC-H Analyzed", Elastic's Rally query mixes, and Cognee's ingest path.

## Published document and multi-model suites we do not use

Looked at on 2026-12-25, for the document and cross-model lanes. The queries of those two lanes are therefore our own, and the pages say so.

- [JSONBench](https://github.com/ClickHouse/JSONBench) (5 queries, now in [ClickBench](https://github.com/ClickHouse/ClickBench/tree/main/json)): its licence is CC BY-NC-SA 4.0, which does not allow commercial use, we found no stated licence for its data, and the only expected answers we found are PostgreSQL output at 1 million events.
- [M2Bench](https://github.com/snu-dbs/m2bench): its licence file says all rights reserved, and we found no expected answers.
- [UniBench](https://github.com/HY-UDBMS/UniBench): it has no licence, and we found no expected answers.
- [MAP-Bench](https://github.com/user-kk/MAP-Bench): it has no licence, and we found no expected answers.

## Appendix: sources

Citation counts are from OpenAlex unless marked SS (Semantic Scholar), read on 2026-11-30. OpenAlex counts run lower than Google Scholar's.

| Source | Venue, year | Reviewed | Citations | Data or code |
|---|---|---|---|---|
| Redset | PVLDB 2024 | yes | 98 | metadata, CC BY-NC 4.0 |
| Snowflake BI study | PVLDB 2025 | yes | not read | none |
| SQLShare | SIGMOD 2016 | yes | 95 | analysis code |
| Get Real | DBTest 2018 | workshop | 117 | none (Public BI Benchmark derived) |
| JOB | PVLDB 2015 | yes | 1,107 | queries |
| DSB | PVLDB 2021 | yes | 105 | MIT |
| Redbench v2 | PVLDB 2026 | yes | 5 | Apache-2.0 |
| Cloud analytics benchmarking | DBTest 2026 | workshop | new | none |
| Fair Benchmarking Considered Difficult | DBTest 2018 | workshop | 47 | checklist |
| Compressing SQL Workloads | SIGMOD 2002 | yes | 83 | none |
| SPEC CPU2006 redundancy | ISCA 2007 | yes | 161 | none |
| LDBC SNB specification 2.2.4 | arXiv, 2024 | no | not read | Apache-2.0 |
| SNB Interactive | SIGMOD 2015 | yes | 377 SS | Apache-2.0 |
| SNB BI | PVLDB 2022 | yes | 109 SS | Apache-2.0 |
| Graphalytics | PVLDB 2016 | yes | 172 SS | Apache-2.0 |
| FinBench | PVLDB 2025 | yes | 14 SS | Apache-2.0 |
| LSQB | GRADES-NDA 2021 | workshop | 41 SS | Apache-2.0 |
| Sahu et al. | VLDBJ 2020 | yes | 150 SS | survey |
| SPARQL logs | VLDBJ 2020 | yes | 296 SS | public logs |
| Wikidata logs | WWW 2019 | yes | 101 SS | public logs |
| YCSB | SoCC 2010 | yes | 4,609 | Apache-2.0 |
| Cherry et al. | SANER 2022 | yes | not read | appendix |
| Cao et al. | FAST 2020 | yes | not found | tools in RocksDB |
| Atikoglu et al. | SIGMETRICS 2012 | yes | 952 | none |
| Yang et al. | OSDI 2020 | yes | 241 | CC-BY-4.0 traces |
| TSM-Bench | PVLDB 2023 | yes | 54 | no licence detected |
| Gorilla | PVLDB 2015 | yes | 413 | none |
| Monarch | PVLDB 2020 | yes | 59 | none |
| ANN-Benchmarks | Inf. Systems 2020 | yes | 586 | MIT |
| Big-ANN 2023 results | arXiv, 2024 | proceedings | 82 | MIT |
| VIBE | JDMLR 2026, per authors | yes, per authors | not found | MIT |
| BigVectorBench | PVLDB 2025 | yes | 10 | MIT |
| BEIR | NeurIPS D&B 2021 | yes | 2,365 SS | Apache-2.0 |
| MS MARCO | arXiv, 2016 | no | 2,224 | dataset |
| LoCoMo | ACL 2024 | yes | 1,431 | no licence detected |
| LongMemEval | ICLR 2025 | yes | 1,080 | MIT |
| Mem0 paper | arXiv, 2025 | no | 1,405 | Apache-2.0 |
| Zep paper | arXiv, 2025 | no | 684 | zep-papers, no licence detected |

Repositories, read with `gh api` on 2026-11-30. Open counts include pull requests, except for the LDBC repositories, YCSB, and TSBS, where they count issues only.

| Repository | Licence | Last release | Last commit | Open | Contributors |
|---|---|---|---|---|---|
| amazon-science/redset | CC BY-NC 4.0 (data) | none | 2024-09-12 | 0 | 4 |
| DataManagementLab/Redbench | Apache-2.0 | none | 2025-11-19 | 0 | 1 |
| microsoft/dsb | MIT | none | 2024-11-08 | 1 | 5 |
| cmu-db/benchbase | not detected | none | 2025-12-13 | 101 | 84 |
| ldbc/ldbc_snb_docs | Apache-2.0 | v2.2.4, 2024-09-07 | 2026-04-06 | 8 | 8 |
| ldbc/ldbc_snb_interactive_v2_impls | Apache-2.0 | none | 2026-10-26 | 3 | 25 |
| ldbc/ldbc_snb_bi | Apache-2.0 | v1.0.3, 2022-12-18 | 2026-04-06 | 5 | 26 |
| ldbc/lsqb | Apache-2.0 | none | 2026-10-14 | 5 | 11 |
| ldbc/ldbc_graphalytics | Apache-2.0 | v1.10.0, 2023-04-12 | 2024-12-19 | 29 | 10 |
| ldbc/ldbc_finbench_transaction_impls | Apache-2.0 | tag 0.1.0 | 2026-11-11 | 3 | 8 |
| brianfrankcooper/YCSB | Apache-2.0 | 0.17.0, 2019-10-06 | 2026-10-20 | 271 | 211 |
| twitter/cache-trace | CC-BY-4.0 | none | 2020-11-10 | 4 | 1 |
| timescale/tsbs | MIT | none | 2026-11-17 | 75 | 46 |
| eXascaleInfolab/TSM-Bench | not detected | none | 2025-12-25 | 0 | 15 |
| erikbern/ann-benchmarks | MIT | none | 2026-07-10 | 131 | 113 |
| harsha-simhadri/big-ann-benchmarks | MIT | v0.4.0, 2026-03-31 | 2026-10-30 | 52 | 58 |
| zilliztech/VectorDBBench | MIT | v2.0.0, 2026-09-10 | 2026-11-30 | 158 | 120 |
| BenchCouncil/BigVectorBench | MIT | none | 2025-01-17 | 4 | 3 |
| beir-cellar/beir | Apache-2.0 | v2.2.0, 2025-06-04 | 2025-10-16 | 88 | 18 |
| quickwit-oss/search-benchmark-game | MIT | none | 2026-11-24 | 25 | 15 |
| mikemccand/luceneutil | Apache-2.0 | none | 2026-11-24 | 223 | 84 |
| xiaowu0162/LongMemEval | MIT | none | 2026-05-11 | 50 | 1 |
| HUST-AI-HYZ/MemoryAgentBench | MIT | none | 2025-09-25 | 7 | 3 |
| mem0ai/mem0 | Apache-2.0 | 2.2.1, 2026-09-25 | 2026-11-27 | 1,036 | 412 |
| getzep/graphiti | Apache-2.0 | v0.32.1 | 2026-11-27 | 586 | 66 |
| letta-ai/letta | Apache-2.0 | 0.16.8, 2026-05-14 | 2026-10-18 | 1 | 155 |
| langchain-ai/langmem | MIT | none | 2026-11-16 | 87 | 14 |
| topoteretes/cognee | Apache-2.0 | v1.6.11, 2026-11-26 | not read | 1,142 | 339 |
