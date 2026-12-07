# Best-practice sweep, 2026-10-04: notes behind QUESTIONS.md

HUNT-PLAN Tier 0, kind 2 (best-practice question sweep). Drafts only: nothing filed, nothing posted, mini untouched, no tracked file edited. Harness lines are at `main` HEAD `5a6db49afe` unless marked `repin-prep` (worktree `~/wt-repin`, HEAD `50ad034dae`). Engine source read at the campaign pin `417314c18` and newest main `ce107d0424` from this repository's mirror of upstream. Docs read at `ArcadeData/arcadedb-docs@c52695ba66d59a95d96596d9d4d50479952af52b` (fresh clone, 2026-10-04 04:07Z).

Permalink prefixes used below: DOCS = `https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/`, PIN = `https://github.com/ArcadeData/arcadedb/blob/417314c18da782620463bc7c09ac6bd34ac6fbda/`, MAIN = `https://github.com/ArcadeData/arcadedb/blob/ce107d04249988dc7c4482bc1de2f407b03ead49/`.

## 1. Two things about the triage the brief relied on

**The stock triage reads the September page, not the campaign pin.** `memo_bottlenecks.py --triage` reads `results/web_benchmarks.json`, the LIVE payload, whose every ArcadeDB row is `8d6af9475` (26.9.1-dev, instrument 2026-09). The HUNT-PLAN table and the brief's numbers (documents ingest 3.0x, graph point 2.9x, time-series aggregate p99 4.0x, dense ingest 1.7x) are that pin's. The `417314c18` rows are in `results/web_benchmarks_next.json` (the /next payload), which has no `l4` or `l3d` table yet. So drafts 1, 3, 4, and 5 quote `417314c18` from the /next payload, and draft 2 quotes `8d6af9475` and says so. Saved: `triage-stock-live-payload.txt` (stock output), `triage-by-scale-417314c18.txt`, `triage-by-scale-8d6af9475.txt`.

**The stock triage pools scales.** It compares ArcadeDB's best arm at any scale with comparators at any scale, so an SF1 ArcadeDB number can hide an SF10 gap. `triage_by_scale.py` (here, a scratch variant: same rule, comparators at the same scale only) puts the documents analytics at SF10 on top at `417314c18`: Q1 32.1x the median engine, cold first query 22.6x, Q6 20.9x, by month 5.8x, ship mode 5.6x, all last of six. Suggest giving `memo_bottlenecks.py` a `--payload` switch and a per-scale mode (not done here: tracked file).

## 2. Ranking rule

Gap = ArcadeDB's best arm against the median comparator at the same scale, from the published payloads above. A gap is discounted when a known fix already owns it (for example #8333 and #8523 on the SF10 analytics) or when the setting can only move a small part of it (an engine-side lever under a number dominated by our client). Memory gaps are definitional under a pinned heap (DECISIONS #114, #116 item 7), so they rank as "where the JVM question sits", not as weaknesses.

| rank | draft | gap it sits under | pin | why this rank |
|---|---|---|---|---|
| 1 | served protocol for openCypher | served point p50 1.23 ms vs median 0.15 (8.2x, SF1); insert 1.26 vs 0.23 (5.6x); update 5.9x; SF10 alike | 417314c18 | largest undischarged gap; our own e4 table says HTTP is about 1.3 ms of a one-row call; every other Cypher engine runs over its binary protocol |
| 2 | TIMESERIES `COMPACTION_INTERVAL`, `SHARDS` | 12h aggregate p99 45.3 ms vs median 11.3 (4.0x); p50 30.4 | 8d6af9475 | deterministic evidence the lever exists (fast-path blocks 0 to 16, same answer) |
| 3 | JVM heap share, `-Xms`, G1 or ZGC | peak memory 2.79 GiB vs 0.46 (6.0x, l2 SF1); 17.99 GiB (docs SF10); point p99 0.91 ms | 417314c18 | biggest numeric gaps but definitional; docs contradict each other; we override the image's deliberate GC |
| 4 | `maxPageRAM` | docs analytics SF10, last of six (Q1 32x, Q6 21x, ship mode 5.6x, by month 5.8x) | 417314c18 | largest gap of all, but mostly #8333 and #8523 (fixed for 26.10.1); linear SF1 to SF10 scaling and a laptop orientation (1.07x to 1.23x) say the cache is a small part; docs disagree three ways |
| 5 | `UNIQUE` vs `UNIQUE_HASH` | embedded point p50 0.49 ms vs 0.15 (3.2x, SF1) | 417314c18 | docs say hash for point lookups and our bindings guide agrees, but in Java the index lookup is about 15 us of the 485, so the lever is small |

## 3. Every candidate looked at

Outcome key: **Q1 to Q5** drafted; **asked** = already asked upstream and answered, do not re-ask; **docs** = the docs answer it, no question needed; **ours** = a harness or bindings matter, not an upstream question; **dropped** = reason given.

| # | setting or usage | harness today | docs and engine default | published gap (pin) | outcome |
|---|---|---|---|---|---|
| 1 | Served graph protocol (HTTP JSON per op) | `l2_graph.py:375-382` `_http` posts `/api/v1/{query,command}/bench`, `limit -1`; reads `:472-473`, writes `:475-476`; literals at the pin, `params` on repin-prep; Neo4j `:491`, Memgraph `:647` use the neo4j driver over BOLT | DOCS `how-to/connectivity/bolt.adoc#L7`, `#L14`; `how-to/connectivity/postgres.adoc#L82`; no page compares protocols for latency; #8332 answered bulk reads from Java only | served point 8.2x, insert 5.6x, update 5.9x at SF1; e4 one-row 1.20 / 2.54 / 2.73 ms (417314c18) | **Q1** |
| 2 | TIMESERIES DDL: `SHARDS 4`, no `COMPACTION_INTERVAL` | `l4_tsbs.py:368` (`TS_SHARDS` default 4), `:384-387` embedded, `:547-549` served; query `:457-462`, `:592-594` | DOCS `concepts/timeseries.adoc#L58-L60` (SHARDS "CPU count", interval "Splits sealed blocks at time-bucket boundaries for fast-path aggregation"); PIN `TimeSeriesTypeBuilder.java#L422-L423` (shards = asyncWorkerThreads = cores minus one), `TimeSeriesShard.java#L1036-L1049`, `TimeSeriesSealedStore.java#L1201-L1211` | 12h aggregate p99 4.0x, p50 2.8x (8d6af9475) | **Q2** |
| 3 | JVM: heap half the cap with `-Xms=-Xmx`, G1 on both arms | embedded `l1_tpc.py:957-972`, `l2_graph.py:151-159`, `bench_common.py:251-262`; served `runner.py:435-457` (`ARCADEDB_OPTS_MEMORY=-Xms{heap} -Xmx{heap}`, `ARCADEDB_OPTS_GC=` cleared, JAVA_OPTS compact headers); tiers `runner.py:56-73,144-147,221,284-285` | DOCS `how-to/operations/performance-tuning.adoc#L19` (Xmx at most 50%); `how-to/operations/docker.adoc#L181-L183` (MaxRAMPercentage=75, "nothing to tune"), `#L15-L18`; `how-to/operations/kubernetes.adoc#L255-L258` (G1 example); MAIN `package/src/main/docker/Dockerfile#L27` (ZGC), `#L33` (75%); MAIN `package/src/main/scripts/server.sh#L72-L77`; #6842 ("the GC selection the image deliberately makes") | l2 peak 6.0x (SF1), 7.2x served SF10; docs SF10 peak 6.8x; point p99 2.6x at SF1 (417314c18) | **Q3** |
| 4 | Page cache `maxPageRAM` left at default | not set anywhere (`grep maxPageRAM` over `benchmarks/experiments/*.py`: none) | PIN `GlobalConfiguration.java#L163-L187` (unset = maxMemory/4); DOCS `reference/settings.adoc#L393` (default 4096); `how-to/operations/performance-tuning.adoc#L15-L16`, `#L142` (`arcadedb.pageCacheSize`, a key absent from GlobalConfiguration at both SHAs); #3767 (RAM about the database size; `maxPageRAM=4196` for 4 GB); #3580 (auto default fixed in March) | docs_olap SF10 last of six on four queries (417314c18) | **Q4** |
| 5 | Id index type `UNIQUE` (LSM_TREE) for equality-only keys | `l2_graph.py:167,370`; `l1_tpc.py:988,991,995,1151,1154,1158`; point template `graph_common.py:92-93` | DOCS `how-to/operations/performance-tuning.adoc#L29-L30`; our own `bindings/python/docs/guide/core/queries.md:411,419` ("`email = ?`, `userId = ?`, `movieId = ?`: usually `UNIQUE_HASH`") | l2 point p50 3.2x (417314c18) | **Q5** |
| 6 | Strict durability class `txWalFlush=2` (fsync) | `bench_common.py:260-261` (embedded), `runner.py:1636-1640` (served); CAMPAIGN section 7 row 5 open | DOCS `concepts/transactions.adoc#L176-L178`: `1` "Safe against power loss. Recommended for production."; `2` "No additional recovery value over `1` ... Benchmarks show no measurable performance difference either."; PIN `engine/src/main/java/com/arcadedb/engine/WALFile.java#L496-L499` (1 = `force(false)`, 2 = `force(true)`); server production mode sets 1 (PIN `server/src/main/java/com/arcadedb/server/ArcadeDBServer.java#L397-L411`) | durability table strict column: ArcadeDB embedded 8.0 to 8.5 ms per write against SQLite 2.5 and PostgreSQL 2.8 to 3.5 (about 3x) (417314c18) | **docs**: the docs state 1 and 2 are the same guarantee, which is row 5's own condition for taking the value that matches SQLite's `synchronous=FULL` and PostgreSQL's fdatasync. Our action, the user's call (it moves only ArcadeDB). One code observation, not a best-practice question: a WAL file created by rotation at 64 MB (PIN `engine/src/main/java/com/arcadedb/engine/TransactionManager.java#L1220-L1226`, constructor `WALFile.java#L97-L103`) gets no directory fsync under either value, so 2 adds nothing there either |
| 7 | Embedded document ingest path and bucket count | October: sync `insert_many` 10k into one bucket (`l1_tpc.py:1030-1032`); repin-prep: `insert_many(parallel=True)`, `BUCKETS` = writers | #8478 answered 2026-09-28 (async `createRecord`, `BUCKETS` = k x (cores minus one), k 1 or 2, at `CREATE TYPE`; executor WAL flush matched to the class; indexes after the load); DOCS `how-to/operations/performance-tuning.adoc#L88-L90` agrees | docs ingest 4.7x at SF10 (417314c18) | **asked** (#8478); prepared, CAMPAIGN row 10 |
| 8 | Served document and vector loads (`sqlscript` literals) | `l1_tpc.py:1138-1183`; repin-prep `INSERT ... CONTENT :rows` | #8337 answered (CONTENT :rows or gRPC BulkInsert; batch 2k to 10k) | docs served ingest (417314c18) | **asked** (#8337); DECISIONS #116 item 4 |
| 9 | Graph bulk load (Java API per vertex, served `sqlscript`) | `l2_graph.py:188-212`, `:384-408`; repin-prep `graph_batch(use_wal=True)`, `/api/v1/batch?wal=true` | #8287 answered | l2 ingest (417314c18) | **asked** (#8287); DECISIONS #116 item 1 |
| 10 | Dense ingest and build (`INSERT` per vector, then `CREATE INDEX ... LSM_VECTOR`) | `l3d_dense.py:580-584`, `:697-700`; repin-prep `graph_batch` with Java float arrays | DECISIONS #116 item 3; build cache at the engine default (#52, #56); `graphBuildParallelism` default cores minus one (PIN `GlobalConfiguration.java` VECTOR_INDEX_GRAPH_BUILD_PARALLELISM), its description says raise it to all cores for a bulk import, at most about 9% on 12 cores; the halving was asked on #5577 and changed | dense deep10m ingest+index 2.8x, small 1.7x (8d6af9475) | **asked** (#5577, #116); dropped the parallelism nudge as too small to ask |
| 11 | Vector index parameters (`maxConnections`, `beamWidth`, `neighborOverflowFactor`, `addHierarchy`) | `l3d_dense.py:580-584` | matched by effect (FAIRNESS F7, DECISIONS #45) | dense recall and latency | **dropped**: settled; note PROTOCOL.md:183 still lists `addHierarchy: true` as disclosed NOWHERE |
| 12 | Bucket count for analytics scans | types at one bucket | #8260, #8523 answered by PR #8524 (a single bucket is split into page ranges across workers) | docs analytics (417314c18) | **asked**; CAMPAIGN row 10 |
| 13 | Range index on `l_shipdate` vs scan | `l1_tpc.py:1041` | #8333 answered by PR #8339 and #8602 (`queryIndexMaxSelectivity`, physical-order fetch) | Q1 and Q6 at SF10 (417314c18) | **asked**; re-decide per engine (CAMPAIGN rows 11 and 17) |
| 14 | Statement cache and bound values | literal ids at the pin | #8286 answered (PR #8677); DOCS `how-to/operations/performance-tuning.adoc#L70-L86` TIP on parameters | l2 point (417314c18) | **asked**; DECISIONS #116 item 2 |
| 15 | openCypher vs SQL for the same lookup | Cypher (DECISIONS #113) | #8132 (parity with parameters) | l2 point | **asked** |
| 16 | Served reads through `/command` (transaction) | l1_tpc served analytics | #8775 fixed by #8792 (`/query` has no transaction) | docs served analytics | **asked**; CAMPAIGN row 25 done on repin-prep |
| 17 | Served SQL over the Postgres wire | HTTP `requests` | #8332 answer (Postgres wire fastest for bulk reads from Java) | docs served OLTP | **asked**; DECISIONS #116 item 6 (measure on mini). Q1 covers the Cypher arm, which item 6 does not |
| 18 | Time-series compaction before timed queries | September rows settle 0 s; repin-prep polls `mutableSamples` to 0 (`l4_tsbs.py` repin-prep `:560-597`) | #8574, #8586 (`COMPACT TIMESERIES TYPE`); DOCS `concepts/timeseries.adoc#L119-L121` | newest reading (8d6af9475) | **asked**; DECISIONS #121 |
| 19 | Newest reading over HTTP: `GET /api/v1/ts/{db}/latest` vs SQL `ORDER BY ts DESC LIMIT 1` | `l4_tsbs.py:580` | DOCS `concepts/timeseries.adoc` (latest endpoint, around L503) | served native newest reading p50 10.4 ms uncompacted (8d6af9475); 1.6 to 2.7 ms once compacted (DECISIONS #121) | **dropped**: the uncompacted tail owned the gap and is fixed; what is left is HTTP overhead, which Q1's answer covers |
| 20 | Index build after the bulk load | `l1_tpc.py:1040-1041` | #8478 says indexes after the load; sorted index build already at the pin (PIN `engine/src/main/java/com/arcadedb/schema/SortedIndexBuildMetrics.java`) | docs `index s` 59.8 s at SF10 vs PostgreSQL 11.9 and MongoDB 66.6 (the stock median is meaningless: three engines build no index) | **dropped**: mid-pack among engines that build one. Side note: strict-class rows build it in 150 to 154 s against 59 s relaxed, which no published column reads |
| 21 | `arcadedb.profile=high-performance` | default profile | PIN `GlobalConfiguration.java` PROFILE (high-performance halves async workers, unbounds the vector caches) | dense build, async ingest | **dropped**: defaults first (PROTOCOL); a profile that moves only ArcadeDB is the "free for them, decisive for us" case; record the profile on rows (memory: record-the-config-profile) |
| 22 | Sparse index settings | INT8 settings adopted | earlier answers | l3s medium p99 5.8x (417314c18) | **excluded by the brief** (adopted); the medium-tier gap is worth a standing-gap hunt, not a question |
| 23 | Async executor knobs (`asyncWorkerThreads`, `asyncTxBatchSize`, back pressure, commitEvery) | `insert_many` defaults | inside the #8478 answer | docs ingest | **asked** |
| 24 | `queryMaxHeapElementsAllowedPerOp=5000000` on served arms | `runner.py:458` | escape hatch, PROTOCOL.md:184 | none (correctness of large top-N) | **dropped**: not a performance setting |
| 25 | Vector API module (`--add-modules jdk.incubator.vector`) for time-series SIMD | bindings `jvm.py:529-532`; upstream `server.sh` passes it | without it the engine logs "TimeSeries SIMD not available, using scalar fallback" (seen in our probe before the flag was added) | time-series aggregates | **dropped**: both launchers already pass it; verified |
| 26 | HTTP basic auth on every request | `requests.Session` auth | `arcadedb.server.securitySaltCacheSize` 64 (PIN GlobalConfiguration L1635-1636) caches the hashed password | served latency | **dropped**: cached after the first call |
| 27 | Python-side cost of `insert_many` (JSON dump and parse) | `l1_tpc.py:1019-1032` | ours | docs ingest | **ours**: the concurrent `perf-docs-ingest-20261004` hunt measures it (`py_split`: feed 97k rows/s, harness 46k) |
| 28 | Graph point warm-up and pass choice | five discarded warmups, first pass published | ours | l2 point | **ours**: the concurrent `perf-graph-point-20261004` hunt shows the first pass at 1.5 ms p50 and 0.43 ms after a prewarm in its Java lane mode |

## 4. Probe evidence (laptop, orientation only, never a published number)

Laptop cores 12 to 15 (low-power E cores, the coordinator's reassignment), `-m 4g`, one container at a time, databases on a real disk, Temurin 25 with compact object headers and the Vector API module. Jars `hunt-schema/lib-ce10`: build stamp `94c00264bb`, the PR #9157 head that main merge `ce107d0424` brings in. Timings below are E-core orientation and must not be quoted upstream; the block counters and plans are deterministic and are what the drafts cite. `probe/run.sh` mounts `data/` and `classes-<lib>/` beside itself, so copy `probe/` to a scratch directory on a real disk before running it; the copy kept here adds `--user` (the runs as made wrote root-owned files, since removed).

**Time series** (`probe/BestPracticeProbe.java ts <shards> <hours>`, outputs `probe/out/ts-s*-ci*-ce10-jdk25.txt`, answers `probe/out/ts-answers-ce10-jdk25.txt`): the lane's shape (100 hosts, 25,920 samples each at 10 s, time-major, `appendSamples` in 100,000-sample chunks, then `COMPACT TIMESERIES TYPE Point`). PROFILE of the 12-hour hourly average:

| DDL | sealed blocks per shard | AggMetrics blocks | q_global p50 / p99 (orientation) | q_last p50 |
|---|---|---|---|---|
| `SHARDS 4` (the lane) | 11, 11, 10, 10 | fast=0 slow=9 skipped=33 | 10.2 / 49.4 ms | 0.33 ms |
| `SHARDS 4 COMPACTION_INTERVAL 1 HOURS` | 25, 24, 22, 24 | fast=16 slow=0 skipped=79 | 1.16 / 8.6 ms | 0.36 ms |
| default shards (3 on this cpuset) | 14, 14, 13 | fast=0 slow=9 skipped=32 | 12.1 / 39.7 ms | 0.33 ms |
| default shards, 1 hour interval | 33, 32, 30 | fast=16 slow=0 skipped=79 | 1.06 / 9.1 ms | 0.35 ms |

Same 12 rows, identical answer hash `d2ed870c` with and without the interval. `SHARDS` changes nothing measurable here; the interval is the lever. Not run on `lib-oct` (the pin has no `COMPACT TIMESERIES TYPE`; the fast-path code itself is at the pin, PIN `TimeSeriesSealedStore.java#L1201-L1211`).

**Graph point lookup** (`BestPracticeProbe graph UNIQUE|UNIQUE_HASH`, `probe/out/graph-*.txt`): 10,000 persons; openCypher PROFILE plans `NodeIndexSeek(p:Person) [index=Person[id], ...]` for both index types. In-JVM bound-parameter lookups, third round p50 15.1 us (UNIQUE) against 12.1 us (UNIQUE_HASH), p99 25.6 against 24.3 us. Against the published 485 us this is why draft 5 ranks last.

**Page cache** (`pagecache/run.sh`, reusing `repros/shipdate-index/ShipdateIndexScale.java`, outputs `pagecache/out-ce10-4M-cache{256,1800}.txt`): 4,000,000 lineitem-shaped rows, heap 2,560 MB, `maxPageRAM` 256 against 1,800 MB, medians of 3:

| | Q1 index | Q6 index | Q1 scan | Q6 scan |
|---|---|---|---|---|
| 256 MB | 2,689 ms | 602 ms | 2,290 ms | 743 ms |
| 1,800 MB | 2,419 ms | 489 ms | 2,139 ms | 630 ms |
| ratio | 1.11x | 1.23x | 1.07x | 1.18x |

On a 26.10.1 build the cache is worth 1.07x to 1.23x on this shape, consistent with the linear SF1 to SF10 scaling on mini. Draft 4 therefore claims no speedup and asks for the intended configuration.

## 5. Docs defects found on the way (candidate docs issues, not drafted)

Checked against `GlobalConfiguration` at `417314c18` and `ce107d0424` (zero matches for each key at both):

1. DOCS `how-to/operations/performance-tuning.adoc#L16` and `#L142` name `arcadedb.pageCacheSize`; the setting is `arcadedb.maxPageRAM` (MB). L15 says its default is "dynamic based on available RAM"; it is a quarter of `-Xmx`.
2. Same page `#L114`, `#L117` name `arcadedb.pageSize`; the setting is `arcadedb.bucketDefaultPageSize`.
3. Same page `#L127` names `arcadedb.serverHttpIncomingConnections`; no such setting.
4. DOCS `reference/settings.adoc#L393` gives `maxPageRAM` default 4096; the effective default is a quarter of the heap (4096 is the compiled-in value that the unset path replaces).
5. DOCS `concepts/timeseries.adoc#L58` gives `SHARDS` default "CPU count"; the code uses `asyncWorkerThreads`, cores minus one.
6. DOCS `how-to/operations/kubernetes.adoc#L255` uses `-Darcadedb.tx.walFiles=2`; the key is `arcadedb.txWalFiles`.
7. Heap guidance disagrees: performance-tuning L19 (at most 50%) against docker.adoc L181-L183 and the image (75%).

Search the tracker and the docs repository before filing; lvca fixed the 2026-10-03 docs-hunt issues directly in `arcadedb-docs`. Items 1 and 4 are also stated inside draft 4, so filing them separately would duplicate it.

## 6. Our own follow-ups (no upstream question)

1. **PROTOCOL.md:187** calls `SHARDS 4` "resource fitting" ("Fixes the shard count instead of deriving it from the cpuset"); it is the opposite of fitting. Whatever Q2's answer, the row should say which.
2. **txWalFlush strict class** (candidate 6): the docs settle CAMPAIGN row 5's condition; put it to the user with the mini A/B row 5 already plans.
3. **Fairness of Q2's and Q4's answers**: `COMPACTION_INTERVAL` and `maxPageRAM` move only ArcadeDB. `COMPACTION_INTERVAL` precomputes per-hour statistics, closer to a materialized aggregate than to an index; the comparators run their own defaults (TimescaleDB chunks, QuestDB partitions). If adopted, it is the user's call and the page discloses it. `maxPageRAM` is resource fitting by PROTOCOL section 7's own definition (Neo4j's page cache and LadybugDB's buffer pool are fitted to the container), but the plain PostgreSQL documents arm keeps its image defaults, so the comparison needs stating.
4. **Q1's answer** would be parity, not an edge: every other Cypher engine on the table runs over its binary protocol. If BOLT is the answer, the served arm needs the plugin enabled in `runner.py` and an e4-style check that answers match HTTP.
5. **Best practices apply repo-wide**: our bindings guide recommends `UNIQUE_HASH` for exactly the lookups the harness indexes with `UNIQUE`. Either Q5's answer or a #112 measurement settles which one is wrong.
6. **Triage tooling**: per-scale and `--payload` modes for `memo_bottlenecks.py` (section 1).

## 7. Tracker search (2026-10-04, `gh search issues`, ArcadeData/arcadedb and arcadedb-docs)

No match for `pageCacheSize`, `UNIQUE_HASH point lookup`, or `Bolt latency`. Near misses, to rule out in each body: #3580 (maxPageRAM auto-default bug, fixed March 2026), #3767 (RAM sizing question; MaxRAMPercentage=75 and maxPageRAM advice, no heap or cache split), #6841 and #6842 (image heap and ZGC preserved; establishes ZGC as the image's deliberate choice), #8794 and #9081 (TIMESERIES block merging and DDL parsing, not the interval), #8332 (Postgres wire fastest for bulk Java reads), #8478, #8337, #8287, #8286, #8132, #8260, #8333, #8574, #8586, #5577 (the asked rows above).

## 8. Before filing any draft

Re-run `probe/run.sh` for drafts 2 and 5 on the newest main on both JDKs (25 with compact headers, 21) and keep the outputs beside these; re-read every permalinked line at its commit; read the last comment of each near-miss thread; one topic per issue; link the preview with its pin (CAMPAIGN 7c); no private paths, no hard wrap, no em or en dashes, serial comma.
