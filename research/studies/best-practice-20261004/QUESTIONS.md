# Best-practice questions for the ArcadeDB maintainers (drafts, 2026-10-04)

DRAFTS ONLY. Nothing here is filed or posted. Each draft is one upstream issue, strongest first, ranked by the published gap it sits under after discounting gaps a known 26.10.1 fix already owns (NOTES.md has the ranking, the candidates dropped, and every source). Before filing: re-read the thread search in NOTES.md, re-run the two probe outputs cited in drafts 2 and 5 on the newest main, and check every permalink at its commit.

Pins named in the drafts: the bench host measured ArcadeDB at `417314c18` for the preview page (https://humem.ai/projects/arcadedb/next) and at `8d6af9475` (26.9.1-dev) for the live page (https://humem.ai/projects/arcadedb). The October time-series rows are not published yet, so draft 2 quotes the live page. New observations in the drafts (a PROFILE counter, a plan) ran on newest main `ce107d0424` on a laptop and carry no timings.

---

## 1. Which served protocol should a Python client use for single-row openCypher reads and writes?

**Workload.** Our graph table (LDBC SNB persons and KNOWS at SF1 and SF10) times single-row openCypher reads and writes against ArcadeDB embedded and against ArcadeDB server in a separate container on the same host, driven from Python.

**What we run.** One HTTP request per operation through a `requests.Session` with basic auth. At the measured pin the values were literals in the text; from our next pin they are bound:

```
POST /api/v1/query/bench
{"language": "cypher", "limit": -1,
 "command": "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age",
 "params": {"id": 933}}

POST /api/v1/command/bench      (the insert, update, and delete, the same way)
{"language": "cypher", "command": "...", "params": {...}}
```

Neo4j and Memgraph on the same table run the same Cypher through the official `neo4j` Python driver over BOLT.

**Numbers** (bench host, ArcadeDB at `417314c18`, https://humem.ai/projects/arcadedb/next). At SF1 the served point lookup p50 is 1.23 ms, slower than seven of the eight other engines (only Neo4j is slower); the median engine answers in 0.15 ms (Memgraph, over BOLT) and our embedded arm on the same engine build in 0.49 ms. The served insert p50 is 1.26 ms against a median of 0.23 ms. SF10 reads the same (1.13 ms point, 1.32 ms insert). Our deployment table at the same pin puts HTTP at about 1.3 ms over the in-process call for a one-row result (1.20 ms in process, 2.54 ms through an in-process server's HTTP, and 2.73 ms from a separate container).

**Docs and defaults.** The BOLT page says the plugin "is certified against all five official Neo4j drivers (Java, JavaScript, Python, .NET, and Go)" and lists "Parameterized queries for security and performance" ([bolt.adoc L7](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/connectivity/bolt.adoc#L7), [L14](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/connectivity/bolt.adoc#L14)), and the Postgres page routes openCypher with a `{cypher}` prefix ([postgres.adoc L82](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/connectivity/postgres.adoc#L82)). We found no page that says which protocol a latency-sensitive client should pick. On #8332 you told us the Postgres wire is the fastest path for bulk reads from Java; this is the latency side, from Python, in Cypher.

**Question.** For single-row openCypher reads and writes from Python, which served path do you intend users to take for the lowest latency: HTTP `/api/v1/query` and `/command`, BOLT with the `neo4j` driver, or the Postgres wire with `{cypher}`?

---

## 2. TIMESERIES: is `COMPACTION_INTERVAL` the intended declaration for an hourly aggregate, with `SHARDS` left at its default?

**Workload.** TSBS cpu-only reduced to one tag (`host`, 100 hosts) and three fields: 2.59M samples at 10 s over 72 hours, bulk-loaded, then three timed queries: a 12-hour hourly average across all hosts, the newest reading of one host, and a one-hour per-minute max for one host.

**What we run.**

```sql
CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING)
  FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) SHARDS 4
-- embedded: db.async().appendSamples("Point", ts, host, uu, us, ui), 100,000-sample chunks
-- server:   POST /api/v1/ts/bench/write?precision=s (line protocol), 100,000-line chunks
-- next pin: wait until schema:types reports no mutableSamples before the first timed query

SELECT ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point
WHERE ts >= 1767225600000 AND ts < 1767268800000 GROUP BY h ORDER BY h
```

**Numbers** (bench host, ArcadeDB 26.9.1-dev at `8d6af9475`, https://humem.ai/projects/arcadedb). The 12-hour aggregate p99 is 45.3 ms on the embedded native arm (p50 30.4 ms), fourth of six engines behind QuestDB (4.3 ms), DuckDB (7.9 ms), and MongoDB (11.3 ms), and 4.0x the median engine.

**Docs and defaults.** The options table says `SHARDS` defaults to "CPU count" and `COMPACTION_INTERVAL` "Splits sealed blocks at time-bucket boundaries for fast-path aggregation" ([timeseries.adoc L58-L60](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/concepts/timeseries.adoc#L58-L60)). In the code the shard default is `asyncWorkerThreads`, cores minus one ([TimeSeriesTypeBuilder L422-L423](https://github.com/ArcadeData/arcadedb/blob/417314c18da782620463bc7c09ac6bd34ac6fbda/engine/src/main/java/com/arcadedb/schema/TimeSeriesTypeBuilder.java#L422-L423)), compaction cuts blocks at bucket boundaries only when the interval is set ([TimeSeriesShard L1036-L1049](https://github.com/ArcadeData/arcadedb/blob/417314c18da782620463bc7c09ac6bd34ac6fbda/engine/src/main/java/com/arcadedb/engine/timeseries/TimeSeriesShard.java#L1036-L1049)), and a block answers from its statistics only when it lies inside one query bucket ([TimeSeriesSealedStore L1201-L1211](https://github.com/ArcadeData/arcadedb/blob/417314c18da782620463bc7c09ac6bd34ac6fbda/engine/src/main/java/com/arcadedb/engine/timeseries/TimeSeriesSealedStore.java#L1201-L1211)). PROFILE of the query above on our corpus shape after `COMPACT TIMESERIES TYPE Point` (newest main `ce107d0424`, block counters only): without an interval `blocks: fast=0 slow=9 skipped=33`; with `COMPACTION_INTERVAL 1 HOURS` `blocks: fast=16 slow=0 skipped=79`, and the same 12 rows. We fixed `SHARDS 4` early on and never revisited it.

**Question.** For a type that is bulk-loaded once and then aggregated in hourly buckets, while the same workload also asks for one host's newest reading and one-minute buckets, is `COMPACTION_INTERVAL 1 HOURS` with `SHARDS` left at its default the declaration you intend, or does it cost those two queries or the ingest something we should weigh?

---

## 3. JVM settings for ArcadeDB in a fixed container: half the cap pinned with `-Xms` on G1, or the image's 75% with ZGC?

**Workload.** Every engine on a table gets the same container memory cap. For the JVM engines we pin the heap per tier, and the page reports peak memory with the heap printed beside it.

**What we run.**

```
# embedded (our Python bindings start the JVM; JDK 25, so the collector is the default, G1)
-Xms{heap} -Xmx{heap} -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector

# server (same jars, JDK 25)
ARCADEDB_OPTS_MEMORY="-Xms{heap} -Xmx{heap}"
ARCADEDB_OPTS_GC=""     # clears the image's ZGC so both deployments run one collector

# {heap} is half the cap: 4g of 8g (graph SF1), 12g of 24g (graph SF10), 16g of 32g (documents SF10)
```

**Numbers** (bench host, ArcadeDB at `417314c18`, https://humem.ai/projects/arcadedb/next). Peak memory on the graph table at SF1 is 2.79 GiB on the embedded arm (4g heap), more than every engine except Neo4j and 6.0x the median engine; on the documents table at SF10 it is 17.99 GiB (16g heap). The embedded point lookup p99 is 0.91 ms against a p50 of 0.49 ms. We read these memory cells as mostly what the heap setting makes them, which is why we ask before changing anything.

**Docs and defaults.** The tuning page says "Set `Xmx` to no more than 50% of available RAM" ([performance-tuning.adoc L19](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/performance-tuning.adoc#L19)). The Docker page says "The image sizes the JVM heap as a share of the container's memory limit (`-XX:MaxRAMPercentage=75`), so in most cases there is nothing to tune" ([docker.adoc L181-L183](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/docker.adoc#L181-L183)), and the image sets `ARCADEDB_OPTS_GC="-XX:+UseZGC -XX:+ZGenerational"` ([Dockerfile L27](https://github.com/ArcadeData/arcadedb/blob/ce107d04249988dc7c4482bc1de2f407b03ead49/package/src/main/docker/Dockerfile#L27)), the collector #6842 calls the one "the image deliberately makes". The Kubernetes example passes `-XX:+UseG1GC` ([kubernetes.adoc L255-L258](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/kubernetes.adoc#L255-L258)), and `server.sh` notes that pinning `-Xms` to `-Xmx` leaves G1 with "no pressure to collect young-gen garbage" ([server.sh L72-L77](https://github.com/ArcadeData/arcadedb/blob/ce107d04249988dc7c4482bc1de2f407b03ead49/package/src/main/scripts/server.sh#L72-L77)).

**Question.** Inside a fixed container cap, which JVM configuration do you consider ArcadeDB's intended one, embedded and served: a heap of half the cap pinned with `-Xms` on G1 (what we run), or the image's `MaxRAMPercentage=75` with generational ZGC and no `-Xms`?

---

## 4. `maxPageRAM`: what page cache do you intend when the database is larger than a quarter of the heap?

**Workload.** TPC-H SF10 `LineItem` (60M documents, 6.84 GiB on disk) in one database, then five analytic queries (Q1, Q6, and three full `GROUP BY` scans), each repeated.

**What we run.** No page cache setting on either arm, so `arcadedb.maxPageRAM` takes its computed default: 4,096 MB under the 16g heap at SF10 (2,048 MB under the 8g heap at SF1, where the database is 0.67 GiB).

**Numbers** (bench host, ArcadeDB at `417314c18`, https://humem.ai/projects/arcadedb/next). At SF10 ArcadeDB is last of six engines on Q1, Q6, ship mode, and by month; ship mode, a plain scan, takes 41.9 s against a median of 7.5 s. Most of this belongs to the index plan (#8333) and to single-threaded scans at this build (#8523), both fixed for 26.10.1, and the scans grow linearly from SF1 (database inside the cache) to SF10 (database 1.7x the cache), so we do not claim the cache explains the gap. We ask because it is the one memory setting we leave at its default, while several of the other engines size their cache from the container's memory, by their own default or by our fitting.

**Docs and defaults.** When unset, the default is `Runtime.getRuntime().maxMemory() / 4` ([GlobalConfiguration L163-L187](https://github.com/ArcadeData/arcadedb/blob/417314c18da782620463bc7c09ac6bd34ac6fbda/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L163-L187)). The settings reference lists `maxPageRAM` with default `4096` ([settings.adoc L393](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/reference/settings.adoc#L393)). The tuning page shows `arcadedb.pageCacheSize=1073741824` under "Page cache size (default: dynamic based on available RAM)" and says "Increase `arcadedb.pageCacheSize` if cache hit rate is low" ([performance-tuning.adoc L15-L16](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/performance-tuning.adoc#L15-L16), [L142](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/performance-tuning.adoc#L142)); we cannot find that key in `GlobalConfiguration` at `417314c18` or on main, and assume it means `maxPageRAM`. #3580 (closed) made the default automatic, a quarter of the heap; this asks what share you intend when the database is larger than that. On #3767 the advice was RAM about the size of the database and `-Darcadedb.maxPageRAM=4196` for a 4 GB cache, which says how much memory but not how to split it between the cache and the rest of the heap.

**Question.** For a dedicated embedded or server process whose database is larger than a quarter of its heap, what `maxPageRAM` do you intend: the default quarter of the heap, or a larger share up to the database size when the heap allows?

---

## 5. `UNIQUE` or `UNIQUE_HASH` for an id that is only looked up by equality?

**Workload.** The graph table's point lookup and single-record writes address a person by its LDBC id, and the documents table's TPC-C-style operations address a part, an order, and a CRUD record by key; no query ranges over or orders by these keys.

**What we run.**

```sql
CREATE INDEX ON Person (id) UNIQUE          -- graph, both arms
CREATE INDEX ON Part (p_partkey) UNIQUE     -- documents
CREATE INDEX ON OrderNew (okey) UNIQUE
CREATE INDEX ON Crud (ckey) UNIQUE

MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age
MATCH (q:Person) WHERE q.id = $new_id DETACH DELETE q
SELECT ckey, pkey, qty FROM Crud WHERE ckey = :c
DELETE FROM Crud WHERE ckey = :c
```

**Numbers** (bench host, ArcadeDB at `417314c18`, https://humem.ai/projects/arcadedb/next). The embedded point lookup p50 is 0.49 ms at SF1, slower than six of the eight other engines and 3.2x the median engine (0.15 ms). We expect most of that to lie elsewhere (the literal parsing fixed on #8286 for 26.10.1, and our own Python client), so this asks only about the index.

**Docs and defaults.** `UNIQUE` creates an LSM_TREE index. The tuning page's index table gives LSM-Tree "Slower point lookups than Hash" and Hash "Point lookups (`WHERE key = value`)" with "No range queries, slower writes" ([performance-tuning.adoc L29-L30](https://github.com/ArcadeData/arcadedb-docs/blob/c52695ba66d59a95d96596d9d4d50479952af52b/src/main/asciidoc/how-to/operations/performance-tuning.adoc#L29-L30)). An openCypher PROFILE on newest main `ce107d0424` plans `NodeIndexSeek(p:Person) [index=Person[id]]` with either index type, so Cypher can use the hash index here.

**Question.** For a unique id that is only ever read, updated, and deleted by equality, from SQL and from openCypher, do you intend `UNIQUE_HASH`, or is there a reason (write cost, compaction, or how deletes behave) to keep `LSM_TREE` for this access pattern?
