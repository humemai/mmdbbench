# MMDBBench coverage matrix, 2026-11-25

Private notes. Question (owner, 2026-11-25): by February 2027 there may be a new mini and ArcadeDB 27.2.1 may support PostgreSQL, so will MMDBBench be a legitimate comparison of tables, graphs, vectors and time series for all multi-model databases, both OLAP and OLTP?

Every number below is computed by `build_coverage.py` (next to this file) from `experiments/results/runs_paper.csv`, `experiments/results/web_benchmarks.json`, `experiments/roster_2611.json`, `experiments/PROTOCOL.md`, the output of `experiments/equivalence_check.py` on the frozen rows (`equivalence_check.out`) and, for the pending lanes only, `.notes/bench/SUBSET-RERUN-ESTIMATE.md`. Language and API per engine come from the `query_language` row field where the lane records it, otherwise from COMPARATORS.md and PAGE-SPEC.md (typed in the script, marked "no row field" below). Nothing was run on the mini; nothing was queued; no pin or row was changed.

## 1. Answer

Not yet, and the answer does not depend on the new mini or on 27.2.1. What stands today is narrower than the question: 708 frozen rows (2026-11 instrument, host `mini`, ArcadeDB 26.11.1) cover four lanes (`e2, l1tpc, l2, l3d`: tables, graphs, dense vectors, cross-model) at a small and a large size, three repetitions per cell, for five multi-model engines plus specialists. The page itself says "pending" for `e4, l3s, l4, lifecycle`, so time series, sparse vectors, lifecycle and the deployment lane have no landed row at this version. OLTP is single-client only and the tables lane has no join. A claim that fits the evidence is: "five multi-model engines and their specialist rivals, on one host, for the lanes that have rows, single client". It does not fit "all multi-model databases" or "OLTP and OLAP" yet.

## 2. View 1: data model and workload by engine

Notation per cell: `S` a finished row at the small size, `L` a finished row at the large size, `F` the single full-network size of graph analytics. `(c)` censored by the per-cell budget, `(e)` envelope failure (memory cap), `(f)` failed inside budget; `L+(f)` means at least one arm of that engine finished at L and another failed. `xN`: N columns declared not expressible (a declared absence). `-`: no arm of that engine on that table. `pending`: the payload's `pending_tables` says "still being measured at this version". `no lane`: no lane in the repository measures it. `spec only`: PAGE-SPEC describes a table but the payload has none.

| workload | ArcadeDB | ArangoDB | MongoDB | SurrealDB | PostgreSQL | DuckDB | SQLite | CrateDB | Redis | Neo4j | Memgraph | LadybugDB | Qdrant | sqlite-vec | composed stacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tables, OLTP (TPC-C new-order and payment, 4 single-record ops, on the TPC-H tables) | S L | S L | S L | S L(ce) | S L | S L | S L | S L x5 | S | - | - | - | - | - | - |
| Tables, OLAP (TPC-H Q1, Q6 and three line-item scans, no join) | S L | S L | S L(c) | S(c) L(c) | S L | S L | S L | S L | S | - | - | - | - | - | - |
| Documents as documents (nested JSON, document queries) | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane |
| Graph traversal OLTP (LDBC-derived reads and writes, persons and KNOWS) | S L | S L | S L | S L | S L | S(e) L(e) | - | - | - | S L | S L | S L | - | - | - |
| Graph analytics OLAP (5 own queries and LSQB nine, full SF1 network) | F | F | F | F(ce) | F | F | - | - | - | F | F | F | - | - | - |
| Dense vectors (SIFT 1M, DEEP 10M, recall at matched beam) | S L+(f) | S L | S L | S(c) | S L | S L | - | S(c) | S L | - | - | S L | S L | S L | - |
| Sparse vectors (Big-ANN SPLADE, 100k to 8.84M) | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| Full-text and hybrid text plus vector search | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane |
| Time series (TSBS, 100 and 1,000 hosts) | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| Cross-model transaction (vector hit, hop, document update) | S L | S L | S L | S L(c) | S L | S L | - | - | - | - | S L | S L | - | - | S L |
| Cross-model crash (what survives a kill) | S L | S L | S L | S L(c) | S L | S L | - | - | - | - | S L | S L | - | - | S L |
| Lifecycle (open, close, cold start, stale index, drop) | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| Server restart to first answer | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only | spec only |
| Deployment decomposition (e4: embedded vs served, Python cost) | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| Bulk import, export, backup and restore | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane | no lane |

The five multi-model engines only, with the number of other engines that have a row on the same table:

| workload | ArcadeDB | ArangoDB | MongoDB | SurrealDB | PostgreSQL | other engines |
|---|---|---|---|---|---|---|
| Tables OLTP | S L | S L | S L | S L(ce) | S L | 4 |
| Tables OLAP | S L | S L | S L(c) | S(c) L(c) | S L | 4 |
| Documents (nested) | no lane | no lane | no lane | no lane | no lane | no lane |
| Graph OLTP | S L | S L | S L | S L | S L | 4 |
| Graph OLAP | F | F | F | F(ce) | F | 4 |
| Dense vectors | S L+(f) | S L | S L | S(c) | S L | 6 |
| Sparse vectors | pending | pending | pending | pending | pending | pending |
| Full-text, hybrid | no lane | no lane | no lane | no lane | no lane | no lane |
| Time series | pending | pending | pending | pending | pending | pending |
| Cross-model tx | S L | S L | S L | S L(c) | S L | 4 |
| Cross-model crash | S L | S L | S L | S L(c) | S L | 4 |
| Lifecycle | pending | pending | pending | pending | pending | pending |
| Restart | spec only | spec only | spec only | spec only | spec only | spec only |
| Deployment (e4) | pending | pending | pending | pending | pending | pending |
| Import, backup | no lane | no lane | no lane | no lane | no lane | no lane |

How many of the seven workloads on the page (Tables OLTP, Tables OLAP, Graph OLTP, Graph OLAP, Dense, Cross-model, Cross-model crash) each multi-model engine has at least one finished row for:

| engine | workloads with at least one finished size (of 7) | workloads with none |
|---|---|---|
| ArcadeDB | 7 | none |
| ArangoDB | 7 | none |
| MongoDB | 7 | none |
| SurrealDB | 4 | docs_olap, l2olap, l3d |
| PostgreSQL | 7 | none |

### 2.1 Detail: size classes, version, language, durability class, repetitions

Size classes: small is `tpch1`, `sf1`, `e2`, `small`; large is `tpch10`, `sf10`, `e2_500k`, `deep10m`. Every row has instrument `2026-11` on host `mini`. Language is the row field `query_language` where the lane records it (lanes with that field: `l2`, 189 rows); every other cell is "no row field" and comes from COMPARATORS.md.

| table | engine | sizes (S/L) with rows | engine version(s) on the rows | language or API | durability classes | reps per cell |
|---|---|---|---|---|---|---|
| docs_oltp | ArcadeDB | S L | 26.11.1, server:26.11.1 | SQL (ArcadeDB SQL) | relaxed/strict | 3 |
| docs_oltp | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed/strict | 3 |
| docs_oltp | MongoDB | S L | mongodb 9.0.4 | native API (insert/update, transactions) | relaxed/strict | 3 |
| docs_oltp | SurrealDB | S L(ce) | surrealdb-embedded:2.3.10 (sdk 2.0.0), surrealdb-server:3.2.4+20260803.93ab219 | SurrealQL | relaxed/strict | 3 |
| docs_oltp | PostgreSQL | S L | PostgreSQL 18.6 | SQL | relaxed/strict | 3 |
| docs_oltp | DuckDB | S L | 1.5.6 | SQL | relaxed/strict | 3 |
| docs_oltp | SQLite | S L | sqlite 3.46.1 | SQL | relaxed/strict | 3 |
| docs_oltp | CrateDB | S L x5 | CrateDB 6.4.6 | SQL (no multi-statement tx) | relaxed/strict | 3 |
| docs_oltp | Redis | S | redis:8.10.2 | native API (JSON + FT) | relaxed/strict | 3 |
| docs_olap | ArcadeDB | S L | 26.11.1, server:26.11.1 | SQL (ArcadeDB SQL) | relaxed | 3 |
| docs_olap | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed | 3 |
| docs_olap | MongoDB | S L(c) | mongodb 9.0.4 | aggregation pipeline | relaxed | 3 |
| docs_olap | SurrealDB | S(c) L(c) |  | SurrealQL |  |  |
| docs_olap | PostgreSQL | S L | PostgreSQL 18.6 | SQL | relaxed | 3 |
| docs_olap | DuckDB | S L | 1.5.6 | SQL | relaxed | 3 |
| docs_olap | SQLite | S L | sqlite 3.46.1 | SQL | relaxed | 3 |
| docs_olap | CrateDB | S L | CrateDB 6.4.6 | SQL | relaxed | 3 |
| docs_olap | Redis | S | redis:8.10.2 | native API (JSON + FT.AGGREGATE) | relaxed | 3 |
| l2 | ArcadeDB | S L | 26.11.1, server:26.11.1 | openCypher / openCypher (HTTP) | relaxed/strict | 3 |
| l2 | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed/strict | 3 |
| l2 | MongoDB | S L | mongodb 9.0.4 | aggregation ($lookup chains) | relaxed/strict | 3 |
| l2 | SurrealDB | S L | surrealdb-embedded:2.3.10 (sdk 2.0.0), surrealdb-server:3.2.4+20260803.93ab219 | SurrealQL over WebSocket / SurrealQL, embedded | relaxed/strict | 3 |
| l2 | PostgreSQL | S L | PostgreSQL 18.6 + age:1.8.0 | Cypher via AGE | relaxed/strict | 3 |
| l2 | DuckDB | S(e) L(e) |  | SQL/PGQ (no finished row) |  |  |
| l2 | Neo4j | S L | neo4j:2026.10.0 | Cypher (Bolt) | relaxed/strict | 3 |
| l2 | Memgraph | S L | memgraph:3.14.0 | Cypher (Bolt) | relaxed/strict | 3 |
| l2 | LadybugDB | S L | ladybug:0.22.0 | Cypher, embedded | relaxed/strict | 3 |
| l2olap | ArcadeDB | F | 26.11.1, server:26.11.1 | openCypher / openCypher (HTTP) | relaxed | 3 |
| l2olap | ArangoDB | F | arangodb:3.12.12 | AQL | relaxed | 3 |
| l2olap | MongoDB | F | mongodb 9.0.4 | aggregation ($lookup chains) | relaxed | 3 |
| l2olap | SurrealDB | F(ce) |  | SurrealQL (no finished row) |  |  |
| l2olap | PostgreSQL | F | PostgreSQL 18.6 + age:1.8.0 | Cypher via AGE | relaxed | 3 |
| l2olap | DuckDB | F | duckdb:1.5.6 + duckpgq:61f5d082 | SQL/PGQ (GRAPH_TABLE ... MATCH) | relaxed | 3 |
| l2olap | Neo4j | F | neo4j:2026.10.0 | Cypher (Bolt) | relaxed | 3 |
| l2olap | Memgraph | F | memgraph:3.14.0 | Cypher (Bolt) | relaxed | 3 |
| l2olap | LadybugDB | F | ladybug:0.22.0 | Cypher, embedded | relaxed | 3 |
| l3d | ArcadeDB | S L+(f) | 26.11.1, server:26.11.1 | SQL (vector index), native API | relaxed | 3 |
| l3d | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed | 3 |
| l3d | MongoDB | S L | mongodb 9.0.4 + MongoDb Search Community Version 1.70.5 at localhost:27028 | aggregation ($vectorSearch) | relaxed | 3 |
| l3d | SurrealDB | S(c) |  | SurrealQL (KNN) |  |  |
| l3d | PostgreSQL | S L | pgvector:0.8.7 on PostgreSQL 18.6 | SQL (pgvector) | relaxed | 3 |
| l3d | DuckDB | S L | 1.5.6 | SQL (VSS) | relaxed | 3 |
| l3d | CrateDB | S(c) |  | SQL (knn_match) |  |  |
| l3d | Redis | S L | redis:8.10.2 | native API (FT.SEARCH) | relaxed | 3 |
| l3d | LadybugDB | S L | ladybug:0.22.0 | Cypher (vector ext.) | relaxed | 3 |
| l3d | Qdrant | S L | qdrant:1.20.0 | native API (REST) | relaxed | 3 |
| l3d | sqlite-vec | S L | 0.1.9 | SQL (exact scan) | relaxed | 3 |
| e2 | ArcadeDB | S L | 26.11.1, server:26.11.1 | SQL + Cypher in one tx | relaxed/strict | 3 |
| e2 | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed/strict | 3 |
| e2 | MongoDB | S L | mongodb 9.0.4 + MongoDb Search Community Version 1.70.5 at localhost:27028 | aggregation + native tx | relaxed/strict | 3 |
| e2 | SurrealDB | S L(c) | surrealdb-embedded:2.3.10 (sdk 2.0.0), surrealdb-server:3.2.4+20260803.93ab219 | SurrealQL | relaxed/strict | 3 |
| e2 | PostgreSQL | S L | PostgreSQL 18.6 + pgvector:0.8.7 + age:1.8.0 | SQL + Cypher via AGE | relaxed/strict | 3 |
| e2 | DuckDB | S L | duckdb:1.5.6 + vss:b833341 + duckpgq:61f5d082 | SQL + SQL/PGQ | relaxed/strict | 3 |
| e2 | Memgraph | S L | memgraph:3.14.0 | Cypher | relaxed/strict | 3 |
| e2 | LadybugDB | S L | ladybug:0.22.0 | Cypher | relaxed/strict | 3 |
| e2 | composed stacks | S L | qdrant:1.20.0+neo4j:2026.10.0, sqlite:3.46.1+lancedb:0.39.0+ladybug:0.22.0 | two clients, no shared tx | relaxed/strict | 3 |
| e2atom | ArcadeDB | S L | 26.11.1, server:26.11.1 | SQL + Cypher | relaxed | 3 |
| e2atom | ArangoDB | S L | arangodb:3.12.12 | AQL | relaxed | 3 |
| e2atom | MongoDB | S L | mongodb 9.0.4 + MongoDb Search Community Version 1.70.5 at localhost:27028 | aggregation + native tx | relaxed | 3 |
| e2atom | SurrealDB | S L(c) | surrealdb-embedded:2.3.10 (sdk 2.0.0), surrealdb-server:3.2.4+20260803.93ab219 | SurrealQL | relaxed | 3 |
| e2atom | PostgreSQL | S L | PostgreSQL 18.6 + pgvector:0.8.7 + age:1.8.0 | SQL + Cypher via AGE | relaxed | 3 |
| e2atom | DuckDB | S L | duckdb:1.5.6 + vss:b833341 + duckpgq:61f5d082 | SQL + SQL/PGQ | relaxed | 3 |
| e2atom | Memgraph | S L | memgraph:3.14.0 | Cypher | relaxed | 3 |
| e2atom | LadybugDB | S L | ladybug:0.22.0 | Cypher | relaxed | 3 |
| e2atom | composed stacks | S L | qdrant:1.20.0+neo4j:2026.10.0, sqlite:3.46.1+lancedb:0.39.0+ladybug:0.22.0 | two clients, no shared tx | relaxed | 3 |

### 2.2 Cells with an outcome instead of a number (18 entries, `{"envelope": 4, "censored": 13, "failed": 1}`)

| table | engine arm | size | outcome |
|---|---|---|---|
| docs_oltp | SurrealDB (embedded) | TPC-H SF10 (60.0M line items) | envelope |
| docs_oltp | SurrealDB (server) | TPC-H SF10 (60.0M line items) | censored |
| docs_olap | SurrealDB (embedded) | TPC-H SF1 (6.0M line items) | censored |
| docs_olap | SurrealDB (server) | TPC-H SF1 (6.0M line items) | censored |
| docs_olap | MongoDB | TPC-H SF10 (60.0M line items) | censored |
| docs_olap | SurrealDB (server) | TPC-H SF10 (60.0M line items) | censored |
| l2 | DuckPGQ | SF1 (10k people, 181k friendships) | envelope |
| l2 | DuckPGQ | SF10 (66k people, 1.9M friendships) | envelope |
| l2olap | SurrealDB (embedded) | SF1FULL (10k people, 181k friendships) | envelope |
| l2olap | SurrealDB (server) | SF1FULL (10k people, 181k friendships) | censored |
| l3d | CrateDB (fp32) | 1M vectors | censored |
| l3d | SurrealDB (embedded, fp32) | 1M vectors | censored |
| l3d | SurrealDB (server, fp32) | 1M vectors | censored |
| l3d | ArcadeDB (server, fp32, native build) | 9.99M vectors | failed |
| e2 | SurrealDB (embedded) | 500k products | censored |
| e2 | SurrealDB (server) | 500k products | censored |
| e2atom | SurrealDB (embedded) | 500k products | censored |
| e2atom | SurrealDB (server) | 500k products | censored |

### 2.3 Declared absences that are not "cannot express" (58 declared absences in all, by kind `{"not measured": 31, "censored": 13, "failed": 1, "envelope": 4, "unexpressible": 8, "withheld": 1}`)

| table | arm | kind | columns | reason (first 130 characters) |
|---|---|---|---|---|
| docs_olap | MongoDB | censored | 1 | MongoDB at TPC-H SF10 (60.0M line items): the analytics cell exceeded its 2 hour budget, the same budget every engine on this tabl |
| docs_olap | SurrealDB (embedded) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at TPC-H SF1 (6.0M line items): the analytics cell exceeded its 2.035 hour budget, the |
| docs_olap | SurrealDB (server) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at TPC-H SF1 (6.0M line items): the analytics cell exceeded its 2.035 hour budget, the |
| docs_olap | SurrealDB (server) | censored | 1 | SurrealDB (server) at TPC-H SF10 (60.0M line items): the analytics cell exceeded its 2 hour budget, the same budget every engine o |
| docs_oltp | ArcadeDB (server, image JVM defaults) | withheld | 1 | ArcadeDB (server, image JVM defaults) is not printed: it was not measured through the benchmark's own HTTP client, which every ser |
| docs_oltp | SurrealDB (embedded) | envelope | 1 | SurrealDB (embedded) at TPC-H SF10 (60.0M line items): the transaction cell reached the 32g memory envelope (peak 32,768 MiB) and  |
| docs_oltp | SurrealDB (server) | censored | 1 | SurrealDB (server) at TPC-H SF10 (60.0M line items): the transaction cell exceeded its 2 hour budget, the same budget every engine |
| e2 | SurrealDB (embedded) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at 500k products: the transaction cell exceeded its 0.5 hour budget, the same budget e |
| e2 | SurrealDB (server) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at 500k products: the transaction cell exceeded its 0.5 hour budget, the same budget e |
| e2atom | SurrealDB (embedded) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at 500k products: the atomicity cell exceeded its 0.5 hour budget, the same budget eve |
| e2atom | SurrealDB (server) | censored | 1 | SurrealDB (embedded) and SurrealDB (server) at 500k products: the atomicity cell exceeded its 0.5 hour budget, the same budget eve |
| l2 | DuckPGQ | envelope | 1 | DuckPGQ at SF1 (10k people, 181k friendships): the transaction cell reached the 8g memory envelope (peak 8,192 MiB) and the engine |
| l2 | DuckPGQ | envelope | 1 | DuckPGQ at SF10 (66k people, 1.9M friendships): the transaction cell reached the 24g memory envelope (peak 24,576 MiB) and the eng |
| l2olap | ArangoDB | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArangoDB | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, GAV, JVM build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, GAV, JVM build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, GAV, native build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, GAV, native build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, JVM build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, JVM build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, native build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (embedded, native build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, GAV, JVM build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, GAV, JVM build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, GAV, native build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, GAV, native build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, JVM build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, JVM build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, native build) | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | ArcadeDB (server, native build) | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | DuckPGQ | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | DuckPGQ | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | LadybugDB | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | LadybugDB | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | Memgraph | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | Memgraph | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | MongoDB | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | MongoDB | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | Neo4j | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | Neo4j | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | PostgreSQL + AGE | not measured | 1 | LSQB Q6 was not run at this size, for any engine. |
| l2olap | PostgreSQL + AGE | not measured | 1 | LSQB Q9 was not run at this size, for any engine. |
| l2olap | SurrealDB (embedded) | envelope | 1 | SurrealDB (embedded) at SF1FULL (10k people, 181k friendships): the analytics cell reached the 32g memory envelope (peak 32,768 Mi |
| l2olap | SurrealDB (server) | censored | 1 | SurrealDB (server) at SF1FULL (10k people, 181k friendships): the analytics cell exceeded its 2 hour budget, the same budget every |
| l3d | ArcadeDB (server, fp32, native build) | failed | 1 | ArcadeDB (server, fp32, native build) at 9.99M vectors: the search cell failed inside its budget and was not retried, so there is  |
| l3d | ArcadeDB (server, fp32, native build) | not measured | 1 | ArcadeDB (server, fp32, native build) was not measured at 9.99M vectors. |
| l3d | CrateDB (fp32) | censored | 1 | CrateDB (fp32), SurrealDB (embedded, fp32), and SurrealDB (server, fp32) at 1M vectors: the search cell exceeded its 0.5 hour budg |
| l3d | SurrealDB (embedded, fp32) | censored | 1 | CrateDB (fp32), SurrealDB (embedded, fp32), and SurrealDB (server, fp32) at 1M vectors: the search cell exceeded its 0.5 hour budg |
| l3d | SurrealDB (server, fp32) | censored | 1 | CrateDB (fp32), SurrealDB (embedded, fp32), and SurrealDB (server, fp32) at 1M vectors: the search cell exceeded its 0.5 hour budg |

### 2.4 Arms with an entry at one size and none at the other

| table | arm | has | no entry at |
|---|---|---|---|
| docs_oltp | Redis | S | L |
| docs_olap | Redis | S | L |
| docs_olap | SurrealDB (embedded) | S | L |
| l3d | CrateDB (fp32) | S | L |
| l3d | SurrealDB (embedded, fp32) | S | L |
| l3d | SurrealDB (server, fp32) | S | L |

The SurrealDB and CrateDB lines follow the cap rule (an arm censored at the small size is not run at the larger one). The Redis lines on both document tables have no declared outcome in the payload's `declared_absences` or `outcome` fields. The page may say it in prose, which I did not read; it is the one hole here that is not obviously declared.

### 2.5 Finished rows that carry a censored query

137 of 708 frozen rows carry at least one per-query censored flag (the row finished, one or more queries hit the per-query budget):

| table | engine | rows with at least one censored query |
|---|---|---|
| docs_olap | ArangoDB | 5 |
| docs_olap | ArcadeDB | 13 |
| docs_olap | CrateDB | 3 |
| docs_olap | MongoDB | 2 |
| docs_olap | PostgreSQL | 6 |
| docs_olap | SQLite | 3 |
| l2 | ArangoDB | 12 |
| l2 | ArcadeDB | 14 |
| l2 | MongoDB | 12 |
| l2 | PostgreSQL | 12 |
| l2 | SurrealDB | 24 |
| l2olap | ArangoDB | 3 |
| l2olap | ArcadeDB | 12 |
| l2olap | DuckDB | 3 |
| l2olap | LadybugDB | 1 |
| l2olap | Memgraph | 3 |
| l2olap | MongoDB | 3 |
| l2olap | Neo4j | 3 |
| l2olap | PostgreSQL | 3 |

### 2.6 Not on the page at all

Registered arms outside the 26.11.1 subset (`make_2611_stages.OUTSIDE`): neo4j_e2, falkordb, milvus, elasticsearch, chroma, lancedb, questdb. The roster of the pass has 221 cells in the lanes `{"e2": 72, "l1tpc": 66, "l2": 57, "l3d": 26}`; 35 cells are registered but outside (`{"e2": 6, "l2": 5, "l3d": 16, "l3s": 6, "l4": 2}`). 168 cells were dropped by profile (the quantized dense arms, reason `quantized-dense`). So the page has no Milvus, Elasticsearch, FalkorDB, QuestDB, TimescaleDB, Chroma or LanceDB arm of its own at this version.

## 3. View 2: OLTP-like and OLAP-like measures

Which measures exist per workload, read from the payload's column lists and the durability table (`present` when a column matches, `missing` when the measure applies and no column exists, `n/a` when the measure does not apply to that table, `pending` for the lanes without rows):

| measure | kind | Tables OLTP | Tables OLAP | Graph OLTP | Graph OLAP | Dense | Sparse | Time series | Cross-model |
|---|---|---|---|---|---|---|---|---|---|
| single-operation latency p50 | OLTP | present | n/a | present | n/a | present | pending | pending | present |
| tail latency p99 | OLTP | present | n/a | present | n/a | present | pending | pending | present |
| write latency at both durability classes | OLTP | present | n/a | present | n/a | missing | pending | pending | present |
| insert and delete into a built index (1M only, relaxed only) | OLTP | n/a | n/a | n/a | n/a | present | pending | pending | n/a |
| throughput, one client | OLTP | present | n/a | missing | n/a | present | pending | pending | missing |
| throughput under N concurrent clients | OLTP | missing | missing | missing | missing | missing | pending | pending | missing |
| mixed read and write on one dataset (HTAP) | both | missing | missing | missing | missing | missing | pending | pending | missing |
| whole-table or whole-graph scan and aggregate | OLAP | n/a | present | n/a | present | n/a | pending | pending | n/a |
| multi-hop analytic and pattern counts | OLAP | n/a | n/a | n/a | present | n/a | pending | pending | n/a |
| bulk load and index build rate | OLAP | present | present | present | present | present | pending | pending | present |
| concurrent analytic queries | OLAP | n/a | missing | n/a | missing | n/a | pending | pending | n/a |
| join across tables | OLAP | missing | missing | n/a | n/a | n/a | pending | pending | n/a |

Durability table (write latency at both classes), operations by engine family:

| operation (domain) | engine families with a both-class row |
|---|---|
| TPC-C new-order, one transaction (documents) | 8 (ArangoDB, ArcadeDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| TPC-C payment, one transaction (documents) | 8 (ArangoDB, ArcadeDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| one person and its edges deleted (graph) | 8 (ArangoDB, ArcadeDB, LadybugDB, Memgraph, MongoDB, Neo4j, PostgreSQL, SurrealDB) |
| one person and one edge inserted (graph) | 8 (ArangoDB, ArcadeDB, LadybugDB, Memgraph, MongoDB, Neo4j, PostgreSQL, SurrealDB) |
| one person's property updated (graph) | 8 (ArangoDB, ArcadeDB, LadybugDB, Memgraph, MongoDB, Neo4j, PostgreSQL, SurrealDB) |
| one record deleted (documents) | 9 (ArangoDB, ArcadeDB, CrateDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| one record inserted (documents) | 9 (ArangoDB, ArcadeDB, CrateDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| one record read (documents) -- the control: a read commits nothing | 9 (ArangoDB, ArcadeDB, CrateDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| one record updated (documents) | 9 (ArangoDB, ArcadeDB, CrateDB, DuckDB, MongoDB, PostgreSQL, Redis, SQLite, SurrealDB) |
| one transaction across three models (cross-model, 500k products) | 8 (ArangoDB, ArcadeDB, DuckDB, LadybugDB, Memgraph, MongoDB, PostgreSQL, composed stacks) |
| one transaction across three models (cross-model, 50k products) | 9 (ArangoDB, ArcadeDB, DuckDB, LadybugDB, Memgraph, MongoDB, PostgreSQL, SurrealDB, composed stacks) |

What this says. OLTP has single-operation latency, a tail percentile on one operation, and write latency at both durability classes for documents, graph and cross-model. It has no throughput under concurrent clients: PAGE-SPEC section 7 states it ("concurrency and load: our own harness is censored above about 4 clients by GIL queueing"), and `OLTP ops/s` is one client. It has no mixed workload. The dense lane times insert and delete into a built index at the 1M size only and at the relaxed class only. OLAP has scans and aggregates (no join, one table), LSQB's nine pattern counts at the single full-network size, and bulk-load rates everywhere. It has no concurrent analytic queries, no join workload, no graph algorithms (Graphalytics is declared out of scope in COMPARATORS.md), and no OLAP over data that is being written.

## 4. View 3: fairness checks the protocol claims, against the frozen rows

| claim (PROTOCOL / FAIRNESS) | what the 708 frozen rows show | exception or violation |
|---|---|---|
| Same data, same answers (F11, DECISIONS #88) | `equivalence_check.py` on `runs_paper.csv`: 0 failures, 58 groups checked and agreeing, 0 unchecked, 2 lanes declared checked by other means (dense by recall, cross-model crash by torn state) | 6 KNOWN disagreements, all `pgage_graph` graph write read-backs (apache/age#2587), published with a note |
| Same cpuset (F1) | `cpuset` values: `{"0-11": 708}` | none in the rows |
| Same memory envelope per lane and size (F3) | one effective cap per (lane, size) after normalising served rows to the server cap: 9 (lane, size) pairs, 0 with more than one cap (the map is in `computed.json`) | JVM heap differs by design: ArcadeDB `-Xmx` comes from the cell's memory budget (half the cap in most cells, two thirds at `deep10m`) with `-Xms` unset, others keep the vendor's initial heap (F3, F3d); heap per lane and size is in `computed.json` (`heap_by_lane_scale`) |
| Same durability class per table, both classes on every timed write (F10, #90) | write cells (documents, graph, cross-model): 34 of 34 arms carry both classes; relaxed-only write arms: none | engines with no knob (DuckDB, LadybugDB, Neo4j and arms built on them) run once and declare it; reads, search and bulk ingest are relaxed only by design; the strict class is a fixed device tax, so strict numbers converge |
| Stock settings, defaults first (PROTOCOL 7, #114 "no workaround flag, no tuning for ArcadeDB") | PROTOCOL section 7 lists 88 override rows, 29 of them naming ArcadeDB; by category `{"operating-point": 23, "escape hatch": 14, "resource fitting": 13, "settle step": 4, "disclosure": 3, "client path": 3, "vendor recommendation": 2, "correctness": 2}` | ArcadeDB rows that carry a non-stock setting field: `server_query_max_heap_elements` on 117 of 237 ArcadeDB rows, `server_http_body_max_bytes` on 72, `addHierarchy=true` on 15 (dense). They are disclosed and sanctioned in PROTOCOL 7 as escape hatch, transport limit or operating point. #114 says "no workaround flag and no tuning for ArcadeDB" for the final numbers; whether these three count as workaround flags is the owner's call, and today the two texts are only consistent if each is argued as sanctioned |
| Each engine in its best native language | `query_language` is recorded only on the graph lane (189 rows); every other lane does not record it per row | ArcadeDB graph runs openCypher although the engine has its own SQL (DECISIONS #113); MongoDB graph runs chained `$lookup`, never `$graphLookup` (PROTOCOL 7); PG+AGE runs Cypher through `cypher()` in SQL; DuckPGQ is the one SQL/PGQ arm and has no finished OLTP row; "best" is a decision of the harness authors, not a measurement |
| n and intervals | rep ids `{"1": 236, "2": 236, "3": 236}`, so every cell has exactly 3 repetitions (rep ids are only 1, 2, 3, so a cell with 6 or 12 rows holds two or four arms that share a backend key, for example the JVM and native builds); medians with min and max, no interval | p50 cells with n of 3 or more whose max over min exceeds 1.3: see table below; a ratio under about 1.3x is not decidable from three runs |
| Pinned artifacts | 435 served rows: {"digest": 300, "local build tag": 135} by `server_image_ref`; comparators by sha256 digest, ArcadeDB and the composed stacks by a locally built image tag (`arcadedb-c25, dbbench`), pinned by commit or by Dockerfile digests | ArcadeDB's two images: the native server reports commit 0f3bb2238c, every other build a3a5d1245, 68 changed lines, all version strings (disclosed in the page conditions) |
| Same host, same pass, compare within a pass | one host; rows span 2026-10-26 to 2026-11-15 (20 days); 2 excluded windows; pre-cell temperature gate: 708 rows record it, 0 above 70 C (max 70.0) | the host throttles under load and drifts between passes (PROTOCOL 2); old-mini rows are history from February 2027 |
| Warm queries disjoint from cold (PROTOCOL) | not checkable from rows | "knowingly violated for l3d" (PROTOCOL): the dense driver replays the test set after 20 untimed warmups drawn from it |
| Serial only (F2) | no partial-cpuset rows; `pgwire` twin rows: 0 | none |

Spread of the small-run medians (this is the n=3 weakness in numbers):

| table | p50 metrics with n=3 or more | with max/min above 1.3 | share |
|---|---|---|---|
| docs_oltp | 134 | 40 | 30% |
| docs_olap | 100 | 35 | 35% |
| l2 | 168 | 30 | 18% |
| l2olap | 180 | 9 | 5% |
| l3d | 132 | 27 | 20% |
| e2 | 78 | 13 | 17% |

## 5. Ranked gaps

Rank is by how much the gap weakens the sentence "MMDBBench is a credible comparison of tables, graphs, vectors and time series, OLTP and OLAP". Host time comes from the rows: the four landed lanes cost 28.7 h at the small size (44 arm-lane combinations; ArcadeDB arms alone 6.7 h, which is the #121 table) and 119.9 h at the large and full-network sizes (35.3 h for ArcadeDB), build plus the OLTP phase, three repetitions, a lower bound because the timed query phases are not in it.

| lane | size | arms | cell-runs | summed hours (build + OLTP phase, lower bound) |
|---|---|---|---|---|
| e2 | e2 | 12 | 108 | 2.2 |
| e2 | e2_500k | 10 | 90 | 3.7 |
| l1tpc | tpch1 | 12 | 102 | 7.6 |
| l1tpc | tpch10 | 9 | 78 | 28.0 |
| l2 | sf1 | 10 | 60 | 17.3 |
| l2 | sf10 | 10 | 60 | 58.7 |
| l2 | sf1full | 9 | 27 | 2.0 |
| l3d | deep10m | 10 | 30 | 27.5 |
| l3d | small | 10 | 30 | 1.6 |

| # | gap | kind | what it takes |
|---|---|---|---|
| 1 | Time series has no landed row at this version; sparse vectors, lifecycle, restart and the deployment lane have none either | missing workload (the page says "pending" for these) | First measurements, not a rerun: the October pass is retired by the instrument rule, so the comparators of these lanes need a 2026-11 pass too, and QuestDB, TimescaleDB, Elasticsearch and Milvus are outside the 26.11.1 subset. No 26.11.1 row prices it. Reference only: October pass 1 (superseded, one repetition, all sizes, `.notes` only) took l3s 23.4 h, l4 14.2 h, lifecycle 31.0 h, restart 19.2 h; three repetitions is the upper reading. #114 reruns them "as far as ready, small size only" |
| 2 | OLTP is single client; no throughput under concurrent clients, no mixed read and write, no concurrent analytic query | missing workload and weakness of the method (Python harness is GIL-censored above about 4 clients) | A non-Python load generator and a concurrency design (client counts, think time, steady state) before any run. Cost cannot be read from the rows; the existing OLTP phase is inside the 28.7 h. This is the gap that decides whether "OLTP" may be said at all |
| 3 | The tables lane has no join: TPC-H Q1, Q6 and three line-item scans over one table, and TPC-C on the same tables; "documents" are the same rows, with no nested-document workload | missing workload (#118) | Load all TPC-H tables, add join queries (multi-table TPC-H subset, a foreign-key TPC-C variant), keep the comparators that already speak SQL (PostgreSQL, DuckDB, SQLite, CrateDB). Reference cost of the current tables lane: see the `l1tpc` lines of the hours table (`tpch1`, `tpch10`) |
| 4 | Everything is on the old mini; the large size reruns in February 2027 on the new host and 2026 rows become labelled history, never compared with new-host rows | weakness of the method (host change) | The whole small pass again on the new host (#174 step 3) before the large pass; canary cells (#165) tie the hosts. At 26.11.1 cost: 28.7 h small, 119.9 h large and full-network, one cell at a time, so a serial large pass is at least the large figure before the query phases (#174 expects weeks) |
| 5 | Engine holes: SurrealDB (a multi-model engine) has a finished row for 4 of the seven workloads (ArcadeDB, ArangoDB, MongoDB and PostgreSQL: all seven); DuckPGQ no graph OLTP row; Redis no SF10 row with no declared outcome; one ArcadeDB arm failed at 9.99M (#99); 35 registered cells outside the subset | missing engine and missing size | Caps decided in advance for the large size (#174 step 4), so a censored cell is a pre-registered result; fix the #99 cell; declare the Redis hole; decide whether the specialists outside the subset return. Little extra host time, mostly the caps themselves |
| 6 | n=3 with min and max, no interval; 5% to 35% of p50 cells spread by more than 1.3x between runs | weakness of the method | n=5 on the headline cells gives 5/3 of the time: 47.8 h instead of 28.7 h for the four small lanes, 11.2 h instead of 6.7 h for the ArcadeDB arms. #164 and #165 plan n=5 for the pilot and the canaries only |
| 7 | Scale and shape limits: graph analytics at one size (10k people, full network), graph OLTP up to 66k people, dense vectors at 96 and 128 dimensions and k=10, fp32 only on the page, no filtered vector search except inside the cross-model lane | missing size and workload | Modern embedding dimensions (768 and up), a larger graph, int8 arms back (the 168 dropped cells), filtered search: new datasets and caps; host time unknown until the new host is qualified |
| 8 | Operations are not measured: import and export, backup and restore, replication, network, lifecycle and restart (pending or spec only) | missing workload | Lifecycle and restart specs exist and have arms; backup, restore, replication need new drivers. Needed only if the claim covers operations |
| 9 | No full-text or hybrid text workload; sparse vectors pending | missing workload | The sparse lane (pending) covers learned sparse retrieval; BM25 and hybrid would be new |
| 10 | Claim scope: "all multi-model databases" | weakness of the claim | Wording, not hours: "five multi-model engines (ArcadeDB, ArangoDB, MongoDB, SurrealDB, PostgreSQL with AGE and pgvector) and their specialist rivals". Engines not on the page, for example Couchbase and the commercial multi-model engines, are not covered; OrientDB (ancestor) and the cloud-only engines are excluded by decision (COMPARATORS.md, "Not added") |

## 6. The PostgreSQL question

What exists now. ArcadeDB has a PostgreSQL wire protocol plugin (a transport: psycopg talks to ArcadeDB's own SQL). The benchmark has a labelled sensitivity twin for it (CAMPAIGN.md section 7, row 6) and the frozen rows carry 0 of those twin rows (its mini run is still open). That is not PostgreSQL-flavoured SQL. The language (a separate `postgresql` language with joins, in the fork `humemai/arcadedb`, branch `feat/postgresql-prototype`) is a prototype whose upstream status is the maintainers' decision (discussion 11292), nothing is upstream, and owner rule since 2026-11-23: nothing upstream before numbers. Whether 27.2.1 contains it is therefore not something the benchmark can plan on.

What an arm would be, and the rule that decides it. #114 says final numbers use stock settings of the released engine. A fork build is not a released engine. So the first arm is a PREVIEW arm: a fork build pinned by commit and by image digest, labelled "preview, not a release" on its row and on the page, kept in its own block, never mixed into the rows of released engines in one comparison, never in the multi-model coverage table as a measured cell, and never described as ArcadeDB 27.2.1. If 27.2.1 (or a later stable) ships the language, the arm becomes a released arm with stock settings and sits beside "ArcadeDB (SQL)" as "ArcadeDB (PostgreSQL SQL)", the same engine and the same data in two languages, which is the point of #118. The row must record language, commit and digest like every other arm.

Which lanes it enters. First the tables lane of #118, where JOIN is the missing workload (gap 3) and where PostgreSQL 18.6, DuckDB, SQLite and CrateDB already speak SQL. Second, as a labelled sensitivity arm on graph OLTP, because the fork turns a join through an edge table into a traversal and the question "SQL join against Cypher on the same records" is answerable there. Third, optionally, the dense lane through the pgvector operators the fork already accepts. Not time series and not cross-model until a single transaction can span the languages. It cannot change gaps 1, 2 and 4: the PostgreSQL language arm does not give the page a time-series row, a concurrent client or a new host.

## 7. What is solid

- The four landed lanes have exactly three repetitions on every cell, one instrument, one host, one cpuset, one memory envelope per lane and size, and the repo's own equivalence gate passes on the frozen rows (zero failures, 58 groups agreeing, no unchecked group, six known and disclosed PG+AGE read-back disagreements).
- Both durability classes on every timed write of documents, graph and cross-model for 34 arms; the durability table shows what waiting for the disk costs.
- A failed or censored cell stays a printed outcome with its cap named (18 such entries), and absences are declared with a reason (58).
- Overrides are listed and disclosed (88 rows in PROTOCOL section 7), comparators are pinned by digest, and the rows carry engine commit, image reference and configuration fields.
- The ArcadeDB small-size cost is known from the rows: 6.7 h for the ArcadeDB arms, 28.7 h for all arms.

## 8. How this was made

`build_coverage.py` reads the files named at the top and writes `computed.json` and this file from `COVERAGE.template.md`. Run it with `uv run --no-project python -I build_coverage.py` in this directory. `equivalence_check.out` is the saved output of `python equivalence_check.py --rows results/runs_paper.csv` from `experiments/` at the commit that holds the frozen rows. The old-pass hours per lane (`lane_h`) come from a superseded October snapshot in `.notes` and are used only as an order of magnitude for the pending lanes.
