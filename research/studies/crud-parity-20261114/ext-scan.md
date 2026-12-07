# External scan: known performance weaknesses of ArcadeDB and its Python bindings

Date of scan: 2026-11-14. Current release: 26.11.1 (published 2026-11-04). Scope: read-only. Nothing was posted, starred, forked or opened. WebFetch kept one PDF (arXiv 2505.17498) in the session tool-results directory as a side effect; it was only read.

Method and honesty notes:

- "On our radar" was judged only from what I could see: the open and recent closed issues of ArcadeData/arcadedb (142 open, last 150 closed, 100 closed performance-labelled), ArcadeData/arcadedb-python (100 issues), the upstream discussions list, and the memory index. I could not see `.notes/` (DECISIONS.md, OPEN-ITEMS.md), so something marked "not on radar" may already be in your notes.
- The upstream tracker is saturated: of 25 open performance-labelled issues, 24 were filed by maintainers or by the same benchmark-and-measure style of account. The outside view (blogs, forums, papers, HN, Reddit, Stack Overflow) is very thin. No Hacker News, Reddit or Stack Overflow thread about ArcadeDB being slow turned up in any of 14 searches. Almost all public speed comparisons are vendor-published.
- ArcadeData/arcadedb-python has zero issues from outside authors (every issue is by tae898 or robfrank). Upstream, no outsider has reported a Python-binding speed problem. That is absence of evidence, not evidence of none: the wheels are new (26.11.1 on 2026-11-04).
- Outside users who did report speed problems got fast fixes from lvca (fixes in days). Most external complaints below are already closed on 26.11.1.

## Sources actually read (with date and quality)

| id | source | date | what | quality |
|---|---|---|---|---|
| S1 | https://github.com/ArcadeData/arcadedb/discussions/3614 | 2026-03-09, last reply 2026-03-21 | ArcadeDB vs Neo4j, Docker, 2 cores, 2 GB, Bolt, 10k Person, 5k Document with 1024-d, 50k edges. ArcadeDB faster on point lookups, 1-2 hop, shortest path. Neo4j faster: single edge insert 3.47 ms vs 23.61 ms (6.8x), vector cosine 14.5 ms vs 339.7 ms (23.5x, since re-run with queryNodes), aggregation (friend count top-N) 45.4 ms vs 203.6 ms (4.5x), string prefix 2.2x. No versions or hardware stated. | independent user, measurement, small data, versions missing |
| S2 | https://github.com/ArcadeData/arcadedb/issues/3613 | 2026-03-09 | same author, edge-create issue; closed same day by lvca: "last fix improved performance". No post-fix number posted. | measurement, no closure number |
| S3 | https://github.com/ArcadeData/arcadedb/discussions/9559 | 2026-10-09 to 2026-11 | 209M vertices, 2.26B edges via GraphImporter. Run on a 26.11.1-SNAPSHOT build succeeded (vertices ~2 h, edges ~2 h, update ~1.5 h). Last comment: building an index on `WORK_id` through Studio slowed from ~40k/s to ~4k/s, logs attached. Earlier runs: edge pass collapsed to ~1.4k/s (fixed by #10121 and #10187). | independent user, measurement with logs |
| S4 | https://github.com/ArcadeData/arcadedb/discussions/2005 | 2025-02-20 | `MATCH (v:EMBEDDING)-[:embb]->(t)` returning 7,692 vectors of 1024-d took 21 s in both Cypher and SQL MATCH; lvca guessed array serialization and page size. | independent user, measurement, old (version 25.x) |
| S5 | https://github.com/ArcadeData/arcadedb/issues/6640 | 2026-08-23 | `SELECT ... WHERE key IN (15,000 ids)` took ~40 s per batch (~400 items/s). Closed 2026-08-25. | independent user, measurement, fixed |
| S6 | https://github.com/ArcadeData/arcadedb/issues/5391 | 2026-07-23 | LSM_VECTOR unstable at 200-250k vectors x 768-d: the graph stopped absorbing new vectors, queries scanned a pending buffer linearly, GC thrash. Fixed in a day. | independent user, measurement, fixed |
| S7 | https://github.com/ArcadeData/arcadedb/issues/10543 | 2026-10-21 | 13.8M x 768 INT8 graph build collapsed after ~8M vectors (heap full, ~1 vector per 5 s). Fixed by #10550, in 26.11.1. | independent user, measurement, fixed |
| S8 | https://github.com/ArcadeData/arcadedb/issues/7840 | 2026-09-17 | 26.9.1 sqlscript 1.5 to 3x slower than 26.8.1 on many small statements (index key compare char by char). Fixed by #8130 in 26.10.1. | independent user, measurement, fixed |
| S9 | https://github.com/ArcadeData/arcadedb/issues/11501 | 2026-11-11 | SQL MATCH with `while:` or `maxDepth:` builds every path before the first row, so LIMIT and the heap limit do not bound it (OutOfMemory). Closed. The TRAVERSE sibling #10115 is still open. | independent user, measurement |
| S10 | https://arcadedb.com/benchmarks.html | published 2026-04-30, updated 2026-10-30 | Vendor dashboard (26.11.1-SNAPSHOT, MacBook M5 Pro): LDBC Graphalytics BFS on graph500-22 FalkorDB 0.05 s vs ArcadeDB 0.09 s (the only of six algorithms ArcadeDB did not win); LSQB Q2 Kuzu marginally faster. Page's own counters contradict its text ("5 of 6" vs "0/6"; "fastest on every benchmark"). Mixed embedded and Docker, ArcadeDB 128 MB page cache plus a persisted Graph Analytical View, others at defaults. | vendor, measurement, asymmetric settings |
| S11 | https://arcadedb.com/blog/graph-olap-engine-the-fastest-graph-analytics-with-zero-compromises/ | 2026 | same vendor harness (github.com/ArcadeData/ldbc_graphalytics_platforms_arcadedb), Kuzu cannot run 4 of 9 LSQB queries, Memgraph times out on 3. | vendor |
| S12 | https://github.com/ArcadeData/arcadedb/issues/11011 | 2026-10-30 | Vendor-run LDBC Graphalytics minimum-heap study: ArcadeDB needed more RAM than Neo4j on the smaller graph (633k vertices, 34M edges) although it was faster. Fixed in 26.11.1 (6M-edge view builds in 112 MB heap). | vendor, measurement, fixed |
| S13 | https://arxiv.org/abs/2505.17498 (PDF read pages 8-10) | May 2025 | rdf2pg paper, Rothamsted and Univ. Zaragoza, with Luca Garulli (Arcade Data) as a coauthor, so not independent. ArcadeDB 23.4.1 via Gremlin vs Neo4j 5.11 and Virtuoso 7.2 on 2M, 21M and 97M RDF-triple plant-biology data, 8 cores, 32 GB. Neo4j fastest in many query categories; Gremlin on ArcadeDB "often the slowest" and scaling worse; aggregations hardest; count queries varied a lot, which the authors attribute to Neo4j storing summary counts. | peer-reviewed-style, old version, Gremlin (not a supported path), coauthor conflict |
| S14 | https://github.com/ArcadeData/arcadedb/releases/tag/26.11.1 | 2026-11-04 | Release notes list own limits: PRODUCT recall depends on rerank settings, Redis wire pipelined throughput 0.8-0.9x of Redis on one connection, `arcadedb.fileSync=false` only for tests. | vendor, first-party |
| S15 | https://github.com/datastax/jvector/issues (#785, #771, #782, #746, #665, #621) | 2026-02 to 2026-11 | See rows V1-V4 below. #785 and #771 were filed by tae898; #782 by an Intel-side contributor (r-devulap); #746 by a Cassandra developer; #665 by lvca. | primary, measurement |
| S16 | https://github.com/ArcadeData/arcadedb/pull/2696 | opened 2025-10-23, merged 2025-11-05 | Our own bindings PR: description (outdated) says ~1-2 s JVM start and ~100-200 MB base memory, no benchmark. | ours, estimate only |
| S17 | https://github.com/rothamsted/graphdb-benchmarks | undated | README: ArcadeDB via Gremlin from GraphML; SQL test "preliminary"; no numbers in README, no version. | weak |
| S18 | LinkedIn post by Marek Martinkovic (sk.linkedin.com/in/marek-martinkovic-59b41060) | undated | search snippet says one engine was up to 9x faster on aggregations; snippet does not say which engine. Could not open it. | unverified, ignore |

Not found (searched, nothing): Hacker News, Reddit, Stack Overflow threads on ArcadeDB slowness; ArcadeDB in ANN-benchmarks, VectorDBBench, TSBS, the audited LDBC SNB Interactive tables; any independent paper comparing ArcadeDB with Neo4j, Memgraph and Kuzu together (arXiv 2609.01525 does not mention ArcadeDB).

## Weakness table

Columns: id | weakness | source and date | evidence | affects | owner of the fix | plausible on 26.11.1 | fix size and why | filed upstream

| id | weakness | source, date | evidence | affects | owner | still plausible on 26.11.1 | fix size | filed |
|---|---|---|---|---|---|---|---|---|
| W1 | Long `IN` lists are walked per row (quadratic): Cypher `WHERE key IN $ids` with an index seek, 16k ids 2.1 s vs 72 ms with UNWIND; SQL `CONTAINSANY/CONTAINSALL` with 1,000 params 19.9 s vs 258 ms for 10; earlier SQL `IN` of 15k ids ~40 s | S5 (2026-08-23, fixed then); open issues #11682, #11703 (2026-11-13), #10354 (external, 2026-10-19, IN scans type when an OPTIONAL MATCH is present) | measurement | engine, and bindings docs and examples (`IN :ids`, `IN $ids`, RID-cache lookups per batch in examples 05 and 13, batch size unchecked) | engine upstream; our docs and examples are ours | yes: #11682 and #11703 are open | glue: small (chunk the list or use UNWIND, one line in docs and examples, one test on `@rid IN :ids` at 1k and 16k). engine: medium (hash the list once per query) | #11682, #11703, #10354 |
| W2 | MERGE or MATCH of a relationship between two bound nodes walks the first-written node's whole edge list (500-row UNWIND MERGE from a 160k-degree node: 32 s vs 11 ms written from the other end) | #11699 (2026-11-13); external ask #7655 (UPSERT edge by key, 2026-09-16) | measurement | engine; our `new_edge`, `graph_batch` and Cypher MERGE advice | engine | yes, open | engine: medium (probe the lower-degree end, or use the edge-key index). glue workaround: small (docs: create from the low-degree end, or use graph_batch) | #11699, #11592 |
| W3 | TRAVERSE frontier not charged to the heap budget, visited set unbounded; SQL MATCH `while:`/`maxDepth:` built every path before first row (fixed) | S9 (#11501, 2026-11-11, fixed); #10115 (open) | measurement (OOM) | engine; a Python process embedding the JVM dies instead of timing out | engine | yes for TRAVERSE | medium (charge the frontier to `queryMaxHeapRAM`, as the MATCH fix did) | #10115 open, #11501 closed |
| W4 | Single relationship create through Cypher (MATCH, MATCH, CREATE) 6.8x slower than Neo4j on Bolt, 50k edges | S1, S2 (2026-03) | measurement, versions missing | engine (two index seeks plus edge write) and our one-row write path | engine and ours | unknown: no post-fix number; related open issues are #11699 and #11498 (8 writers on shared vertices ~3x slower than 1, closed 2026-11-11) | medium; first step is small: our #356 and #317 matrices already measure it, add the Neo4j-style MATCH-MATCH-CREATE shape | #3613 closed, #11699 open |
| W5 | Cypher aggregation (friend count, top-N) 4.5x slower than Neo4j | S1 (2026-03); lvca said it was optimized 2026-03-10, no number | measurement, old | engine | engine | unknown | small to measure (our #361 SQL vs Cypher per shape matrix), medium to fix | none found |
| W6 | Count queries vary widely; Neo4j answers from a stored count, ArcadeDB runs the count each time | S13 (2025, ArcadeDB 23.4.1, Gremlin) | opinion by authors, weak | engine (Cypher `count`) | engine | unknown: our `count_type` calls `countType` directly (core.py:1647); Cypher `MATCH (n:T) RETURN count(n)` unchecked; #11680 and #11594 show count push-down issues | small to check, small to medium to fix | #11680, #11594 (related) |
| W7 | LSM_VECTOR cannot insert incrementally: the graph is rebuilt in full, vectors not yet in the graph sit in a buffer every query scans linearly | S6 (2026-07-23, partly fixed), #5397 (open, 13 comments) | measurement | vector index (engine) | engine upstream | yes, open | large (tiered graphs) | #5397 |
| W8 | Index build on a populated type at 200M rows decays from ~40k/s to ~4k/s on a 26.11.1-SNAPSHOT build | S3 (last comment, 2026-11) | measurement with logs | engine (LSM index build) | engine | yes (single report, defaults, Docker server, Studio-triggered; #10334 and #10267 fixed the 6M-row case, this is 35x bigger) | large (merge and compaction design) | none for this scale; #10334 and #10267 closed, #5230 discussion |
| W9 | Returning many float vectors through a MATCH: 21 s for 7.7k x 1024-d | S4 (2025-02-20) | measurement, old | engine result serialization and our transport (#306, #312, #322 on Arrow and binary replies) | both | unknown: fixed-width ARRAY_OF_FLOATS landed in 26.11.1 (9 rows per page instead of 7) but this query shape was not re-measured | medium (our Arrow and binary path avoids JSON; engine side unknown) | none |
| W10 | Graph analytics: FalkorDB faster at BFS (0.05 vs 0.09 s), Kuzu marginally faster on LSQB Q2 | S10 (2026-10-30), vendor | measurement, vendor | engine (Graph Analytical View) | engine | yes, on the vendor's own page | medium, and irrelevant to the Python-embedded and vector lanes | none |
| W11 | jvector native (Highway) provider is slower than Panama at 128-d graph build (~25%) and has a synchronized lazy-promotion cost on per-node vectors (~15% native query latency) | jvector #771 (2026-10-22, tae898), #782 (2026-11-03, Intel contributor); PR #791 "Prefer Panama for small vectors" open | measurement | vector index (jvector) | upstream jvector | no on default: the engine sets `arcadedb.vectorIndex.nativeVectorization` default false (GlobalConfiguration, with VectorApiSupport); yes if a user turns it on. The setting is not in our docs or source | docs: small (one line in `guide/vectors.md`, one in `guide/performance.md`) | jvector #771 (ours), #782 |
| W12 | jvector scores a node's neighbours one at a time; Lucene's `bulkScore` is 2.0x cheaper per computation (1536-d, ef 50) | jvector #785 (2026-11-03, tae898) | measurement | vector index | upstream jvector | yes | medium (batched exact-score path) | jvector #785, ArcadeDB #11265 |
| W13 | jvector: holes in the ordinal space not reliably supported when writing graphs; markNodeDeleted repair is O(DELETION_LD); on-disk write fails above ~350M entries | jvector #746 (2026-10-12), #646 (2026-10-21), #621 (2026-02-12) | #746 measurement (Cassandra), others reports | vector index (relevance to ArcadeDB's delete and ordinal-map path unverified) | upstream jvector | unknown | unknown | none |
| W14 | Every cluster write waits for quorum, so a one-at-a-time ingest cannot go fast; answer is the `/api/v1/batch` or async path | discussion #4040 (2026-05-01), lvca reply | explanation by maintainer | server HA (not embedded) | docs | yes, by design | small (docs) | n/a |
| W15 | Embedded Python: JVM start ~1-2 s, ~100-200 MB base memory, a tiny database ~80 MiB over bare Python | S16 (our own PR text, 2025-10) and our #370, #313, #346 | estimate, then measured by us | bindings | ours | yes | medium (CDS archive, smaller default heap profile) | our #313, #346, #370 |
| W16 | Redis wire pipelined throughput 0.8-0.9x of Redis on one connection | S14 | vendor, first-party | server protocol | engine | yes | not ours | none |
| W17 | Older, fixed: sqlscript per-statement overhead (S8), vector graph build stall (S7), HNSW pending buffer scan (S6), minimum RAM for GAV (S12), InsertStream collapse after unary calls (#4197), time-series HTTP ingest ceiling (#3860) | various | measurements | engine | engine | no, fixed by 26.11.1 per the closing comments | n/a | closed |

## Ranking: top 10 by (probability real x how cheap the fix looks)

Scale: probability 0 to 1; cheapness small 3, medium 2, large 1. The score multiplies the two. W16 and W17 are not ranked (not ours, or fixed). W10 is ranked but flagged as off-lane.

| rank | id | weakness | p | cheapness | score | where the fix lives |
|---|---|---|---|---|---|---|
| 1 | W1 | long IN lists quadratic; check our docs and examples | 0.90 | 3 (glue) | 2.70 | OUR docs and examples, plus engine issues already open |
| 2 | W2 | MERGE of a relationship between bound nodes walks a supernode's edge list | 0.90 | 2 | 1.80 | engine (open #11699); our docs workaround |
| 3 | W3 | TRAVERSE frontier not budgeted (JVM OOM kills the Python process) | 0.70 | 2 | 1.40 | engine (open #10115) |
| 4 | W4 | single-edge create vs Neo4j | 0.50 | 2 | 1.00 | engine plus our one-row path (#317, #356) |
| 5 | W6 | Cypher counts without a count store | 0.30 | 3 | 0.90 | measure ours first (5 lines), then engine |
| 6 | W10 | BFS and LSQB Q2 behind FalkorDB and Kuzu | 0.90 | 1 | 0.90 | engine, off-lane |
| 7 | W5 | Cypher aggregation top-N vs Neo4j | 0.40 | 2 | 0.80 | engine; measure through our #361 |
| 8 | W7 | no incremental HNSW insert | 0.80 | 1 | 0.80 | engine (open #5397) |
| 9 | W11 | jvector native provider regressions if turned on | 0.25 | 3 | 0.75 | docs in OUR bindings; jvector upstream |
| 10 | W9 | many float vectors returned through a MATCH | 0.35 | 2 | 0.70 | both; our Arrow path (#306, #312) |

Ranks 5 to 8 are within 0.1 of each other and the probabilities are my judgement, so treat the order there as rough. Just below the cut: W8 (0.60), the unfiled 200M-row index build decay, which is the most credible new engine complaint but is a large fix.

## What is in OUR bindings code (we can fix without upstream)

1. W1: our docs recommend `IN :ids` and `IN $ids` and examples 05 and 13 resolve RIDs per batch with `IN :ids`; the batch size behind those lookups was not checked. Measure `WHERE @rid IN :ids` and Cypher `IN $ids` at 1k and 16k ids on 26.11.1 in both wheels; if quadratic, chunk or switch to UNWIND in the examples and add a sentence to `guide/performance.md`. Our glue code itself (`core.py`, `_params.py`) builds no IN lists; `count_type` uses `countType` directly.
2. W11: add `arcadedb.vectorIndex.nativeVectorization` (default off) to `guide/vectors.md` and `guide/performance.md`, with the two jvector issues as the reason it stays off. No grep hit for the setting in `bindings/python/docs` or `src`.
3. W2: docs workaround (create or MERGE a relationship from the low-degree end, or use graph_batch) until #11699 lands.
4. W4, W5, W6, W9: already inside our measurement matrices (#317, #356, #361, #306, #312). The new part is only the query shapes taken from S1: Neo4j-style MATCH-MATCH-CREATE on two indexed nodes, friend-count top-N, and a Cypher `count(n)` per label.
5. W15 is ours and already tracked.

## What needs engine work and an upstream issue (not yet filed as far as I could see)

- W8: index build on a populated type at 200M rows, 40k/s to 4k/s on 26.11.1-SNAPSHOT (S3). Needs a repro at, say, 50M rows (the 6M case was already fixed by #10334 and #10267), then an issue with the decay curve.
- W9 shape: a MATCH that returns thousands of 1024-d vectors (S4). Re-measure on 26.11.1 before filing; may already be fine.
- W5 and W6: only after our own measurement shows a gap.
- W13: only if a Java repro shows ArcadeDB's deleted-vector ordinal path hits jvector #746 or #646; unverified.

Already filed upstream and still open (no new issue needed): W1 (#11682, #11703, #10354), W2 (#11699), W3 (#10115), W7 (#5397), W12 (jvector #785).

## Sources I could not verify

- LinkedIn post (S18): could not open it; snippet does not name the faster engine. Ignore.
- S10 chart values: WebFetch could not read the chart data; only the text claims. The page contradicts itself on win counts.
- S13: Gremlin on ArcadeDB 23.4.1, coauthored by the ArcadeDB creator. Version is three years old and Gremlin is not a supported path for us. Use only as a hint for counts and aggregations.
- S1: no versions or hardware stated; the vector gap (23.5x) was withdrawn by the author after switching to queryNodes; the edge-insert and aggregation gaps have no post-fix number.
- S3: single reporter; indexes were not defined in the first run; the final index slowdown comes from a Studio-triggered build and one server log, not a controlled run.
- jvector #746, #646 and #621: no evidence that ArcadeDB's code path triggers them.
- Whether anything above was already in `.notes/` (DECISIONS.md, OPEN-ITEMS.md): not checked.
