# Pre-registration: the graph lanes (graph OLTP and graph OLAP), small size, solo and parallel

Status: written before the first timed row of the kit and before any engine adapter beyond the two reference engines. Refs #330 (the adapters of the roster), #272 (the analytics options), #118 (design, section 3.5 of `docs/next-design.md`, and 3.0 for the durability class and the load path), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study.

Rows of this study are never pooled with rows of another study.

## 1. Question

For each cell of the graph lanes on the small size: what is its figure when it runs alone, does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass, and, for an engine that has an analytics option, what is the figure with the option on and off (section 3)? Engines are compared inside a lane and only in the lane. Graph OLTP and graph OLAP are never ranked against each other.

## 2. Data

- Two lanes, one set of data files. The registered data are the pre-generated LDBC SNB Interactive v1 and BI files and the LSQB files of `datasets/manifest.json`, pinned by file name and checksum (#340). The loader that reads them into the five tables of `graph_data` is the next step of the lane and is not in the first cut of the kit. Until it is, the kit runs on a STAND-IN: `make-synth` writes a social graph of the same table shape from a seed (`inputs.json` says `kind: standin`), and no row of it is a result.
- A data root has `load/` (five CSV files: `person`, `knows` with both directions of a friendship, `message`, `tag`, `has_tag`) and `inputs.json`: the bytes and SHA-256 of every file, the generator record and the row count of every table. `check-data` compares the files with it before anything runs.
- The LDBC Fair Use Policy applies to every figure of both lanes: the page of each lane carries the sentence "This is not an LDBC Benchmark", and no figure is called an LDBC benchmark result.
- Parameters are drawn by `prepare` by one seeded program (seed 20261208) from the loaded data, and the expected answer of every binding is computed by the oracle (`graph_data.Graph`) in Python from the files: breadth-first search and counting on dictionaries, never an engine. The suites' own substitution parameters replace the seeded draw when the pinned files are loaded.
- The small size only in this study. The large size waits for the new host (design section 7).

## 3. Engines, analytics options and settings

The roster of the design (section 6.1): ArangoDB, ArcadeDB (embedded and server), DuckDB with DuckPGQ, LadybugDB, Memgraph, MongoDB, Neo4j, PostgreSQL with AGE, SurrealDB (embedded and server). SQLite and DuckDB on plain tables are the reference engines of the oracle check. Neo4j and Memgraph run in containers pinned by digest over Bolt with one openCypher text (`graph_engine_bolt.py`: graph model, `UNWIND` bulk load, memory budget, forms of G03); ArangoDB (container, AQL), LadybugDB (embedded, Cypher) and DuckDB with DuckPGQ (embedded, SQL/PGQ) have classes too (`graph_engine_arangodb.py`, `graph_engine_embedded.py`); ArcadeDB has a class in both forms (`graph_engine_arcadedb.py`: the embedded engine through `arcadedb-jvm` and the server in the key-value lane's pinned image; vertex types Person, Message and Tag and edge types KNOWS, HAS_CREATOR and HAS_TAG with UNIQUE indexes on `id`, bulk load through the engine's `GraphBatch` loader embedded and `POST /api/v1/batch` served, every cell in openCypher, `txWalFlush` set at process start and read back from `schema:database` after a reopen); SurrealDB has two (`graph_engine_surrealdb.py`: embedded, the Python SDK's SurrealKV store, and server, the pinned container with RocksDB), one SurrealQL text per cell on RELATION tables, `INSERT ... $rows` and `INSERT RELATION` as the bulk path, and G03 as the engine's recursive `+shortest` path with a client-driven breadth-first search (`bfs`, a `rewrite`) where that syntax does not parse (the embedded core 2.3.10); PostgreSQL with AGE has one (`graph_engine_postgresql_age.py`: the served image `dbbench:pg-age` built from `Dockerfile.pgage`, `COPY` into AGE's label tables as the bulk path, every cell as one openCypher text through `cypher()`, G03 as the bounded variable-length pattern under a `statement_timeout` with a client-driven `bfs` as the `rewrite`, `synchronous_commit` set at the start of the container and read back); every other engine of the roster is a stub that says `not run` until its adapter lands. Each engine runs at its pinned version (`COMPARATORS.md`); the memory budget of the cell, in the vendor's proportion, is the same rule for every engine.

MongoDB runs as the table lanes' pinned `mongod` 9.0.8 container (standalone) on five collections (`person`, `message`, `tag`, `knows`, `has_tag`), loaded by `mongoimport`, with `person(id)` unique, `knows(src, dst)`, `message(creator)` and `has_tag(message)` built after the load. The one form is `mql`, an aggregation per cell: a hop is a `$match` on `knows`, a variable-length reach is `$graphLookup` over `knows` (`maxDepth`, `depthField`), the joins are `$lookup`. G03 is the smallest depth at which `$graphLookup` reaches the target (the stage has no path form). `$graphLookup` keeps its result in memory under the 100 MB limit of an aggregation stage and cannot spill to disk, so a reach that is too large ends the cell as an `error` with the server's message.

**Analytics options (#272).** Some engines build an analytics structure that changes the result of graph analytics a lot. An engine that has one runs both arms, `on` and `off`, as separate cells; the row says which in `analytics_option` (`option` and `arm`). Whether the arms are fair is decided by five things: how the structure is created, what it is by default, what keeping it current costs, what memory it takes, and whether property columns are part of it. The cost of building it is on the row of the arm that builds it. The table below is generated from `graph_options.py` (`graph_cli.py options` prints it, and a test checks that this table and the code are the same text). It holds the engines whose five fields have been read from the harness or the vendor's documentation. The other engines of the roster are registered by their adapter pull request, which adds the row with the page it read before the engine's first timed row; until then the engine is a stub and has no timed row.

| engine | option | arms | creation | default | keeping it current | memory | property columns |
|---|---|---|---|---|---|---|---|
| sqlite | none | default | none: tables and the indexes of `graph_engines.index_plan` | the row store of the engine | not applicable | not applicable | not applicable |
| duckdb | none | default | none: tables and the indexes of `graph_engines.index_plan` | the engine's own storage | not applicable | not applicable | not applicable |
| arcadedb_embedded | Graph Analytical View | on, off | `CREATE GRAPH ANALYTICAL VIEW <name> VERTEX TYPES (...) EDGE TYPES (...) PROPERTIES (...) EDGE PROPERTIES (...) UPDATE MODE OFF`; the engine reports READY when built | no view exists until the statement runs; the planner uses a view only when it covers every vertex and edge type a query reads | the 26.12 arm ran `UPDATE MODE OFF` (the view is not updated by writes); the cost under the other update modes: not measured yet | not measured yet; the build time is priced on the row as `gav_build_s` | yes: the `PROPERTIES` and `EDGE PROPERTIES` clauses name the columns that are part of the view |
| arcadedb_server | Graph Analytical View | on, off | as arcadedb_embedded, through the server's SQL endpoint | as arcadedb_embedded | as arcadedb_embedded | as arcadedb_embedded, in the server's heap | as arcadedb_embedded |
| duckdb_duckpgq | none documented: `CREATE PROPERTY GRAPH` defines a graph over existing tables | default | `CREATE PROPERTY GRAPH g VERTEX TABLES (...) EDGE TABLES (... SOURCE KEY (...) REFERENCES ... DESTINATION KEY (...) REFERENCES ...)`; it verifies that every edge key references an existing vertex row | no property graph exists until the statement runs; the `MATCH` is translated to joins at query time | the edge-key check does not cover later changes (rows modified afterwards are not re-checked); whether any CSR structure is stored or rebuilt is not documented on the pages read (the extension page lists `create_csr_edge` and `create_csr_vertex` with no description) | not documented on the pages read; not measured yet | not stated: the documented example defines the vertex and edge tables by name, without a column list |
| ladybugdb | projected graph of the `algo` extension (`CALL PROJECT_GRAPH(...)`); the kit's cells are Cypher queries on the tables and use none | default | `CALL PROJECT_GRAPH('Graph', ['Person'], ['KNOWS'])`, naming node tables and relationship tables, with optional filter predicates; it is bound to one connection | no projected graph exists; the storage is columnar with compressed-sparse-row adjacency lists and join indices whether or not one is created | a projected graph is evaluated only when an algorithm is executed, so it reads the current data (the page implies it, it does not state it); not measured yet | the engine does not materialize a projected graph in memory: the data is scanned from disk on the fly; what the algorithms themselves take is not stated | not stated: filter predicates may name properties, the page does not say whether properties are carried in the projection |
| arangodb | none in the pinned 3.12 server: the Pregel graph processing system was removed in 3.12 | default | not applicable: there is no analytics structure to create; the kit creates persistent indexes (`graph_engine_arangodb.index_plan`) | AQL graph traversals and path finding on the collections and the automatic edge index | not applicable | not applicable | not applicable |
| postgresql_age | none | default | not applicable: there is no analytics structure to create; the kit creates the btree indexes of `graph_engine_postgresql_age.index_plan` on the label tables | the label tables (vertices `id, properties`; edges add `start_id, end_id`) read by `cypher()` through the PostgreSQL planner, with the primary key and edge-end btree indexes AGE creates | not applicable | not applicable | not applicable |
| surrealdb | none | default | not applicable: there is no analytics structure to create; the kit creates the indexes of `graph_engine_surrealdb.index_plan` on the RELATION tables | RELATION tables (graph edges are records) traversed with the arrows `->` and `<-` and the recursive path syntax, on the engine's own graph pointers | not applicable | not applicable | not applicable |

The result wanted by #272 is a gap list per engine from the measured rows (which query shapes a columnar engine still wins, with each option on and off), shared with each engine's maintainers before publication (the rule of #118), and then one issue per gap with a small repro.

## 4. Forms and outcomes

A cell has one SQL form for the SQL engines (`sql`, text in `graph_cli.py print-queries`), and a native form for a graph engine in its own language (openCypher, AQL, the vendor's language). The first form that answers right wins (`answered`), a later one is a `rewrite`, and a language that cannot state the cell is `cannot express` with the reason from the vendor's documentation. A wrong answer is `wrong`, never a fast time. An engine that has no class yet is `not run` with the reason `stub`.

## 5. Cells

All answers are integers and compared exactly in the stated order. The `suite` column is the suite shape that the cell stands for once the pinned LDBC files are loaded; none of these cells is an LDBC or LSQB query.

| id | lane | name | logical definition | suite shape | evidence |
|---|---|---|---|---|---|
| G01 | graph_oltp | friends of a person | one person and its neighbours (1 hop): friend and friendship date, newest first, then id | Interactive v1 IS3 | survey (neighbour lookup), measured (read share) |
| G02 | graph_oltp | named persons within 3 hops | the persons within 3 hops of a person with a given first name: id and distance, nearest first, then id, 20 at most | Interactive v1 IC1 | designed |
| G03 | graph_oltp | shortest path length | the length of the shortest path between two persons over friendships, searched to 8 hops, -1 when there is none | Interactive v1 IC13 | survey |
| G04 | graph_oltp | reachable within 4 hops | how many persons are reachable from a person within 4 hops, the person excluded (a bounded variable-length pattern) | none; IC1 is the nearest (design 8.2, question 5) | survey, designed |
| G05 | graph_oltp | messages of the friends | the 10 friends of a person with the most messages: friend and message count, most first, then id | Interactive v1 IC3 to IC9 (aggregation over neighbours) | designed |
| G06 | graph_olap | triangles | the number of triangles of the friendship graph (each counted once) | LSQB Q1 to Q9 (a cyclic pattern) | survey, designed |
| G07 | graph_olap | two-hop paths | the number of paths a-b-c over friendships with a different from c (a chain pattern) | LSQB Q1 to Q9 (a chain pattern) | survey, designed |
| G08 | graph_olap | tag co-occurrence | the 10 pairs of tags that occur together on the most messages: tag, tag, messages, most first, then the tags | BI (aggregation over a pattern) | designed |
| G09 | graph_olap | messages per city | per city: the persons that live there and the messages they wrote, by city | BI (aggregation over the whole graph) | designed |

Registered and not yet in the kit: the insert operations of Interactive v1 (INS1 to INS8, graph OLTP, class `bounded`, with the `strict` check cell solo and n=3 beside their `bounded` twin), and the suite queries themselves on the pinned files (IC, IS and INS ids of Interactive v1, BI1 to BI20 in 28 variants and LSQB Q1 to Q9, design section 3.5). Graph OLTP times no delete (Interactive v1 has none).

## 6. What one run measures

One cold execution of every binding (answers checked, median printed as `cold_ms`), then 3 timed executions of every binding; the figure is the median over all timed executions, as the table lanes' OLAP run. The cap of one execution is the shared 300 s. A cell that does not finish is `over cap` and stays on the page as a censored column.

## 7. Solo pass

Every cell of every engine, alone on the solo cpus, by the shared driver (`table_driver`), the same number of runs per side as the table lanes (graph OLTP is the OLTP lane of the schedule). Graph OLTP also reports throughput at registered client counts in the next step of the lane; the counts are fixed with design question 2 (8.2) and are not part of this file until then.

## 8. Parallel pass

The shared two-slot parallel pass at n=5 with its A/A control, unchanged from the table lanes (`table_core.build_schedule`, `table_analyze.verdicts`), over these cells. The page shows both passes side by side with a verdict per cell.

## 9. Answers (design 3.5, "Answers")

The suites' published expected answers where they exist (LSQB Q1 to Q9 at SF1); otherwise the answers cross-checked across engines, and the oracle of this kit on the stand-in. Everything an engine returns is checked before it is timed. The oracle and the SQL forms agree on every cell on the stand-in (the adapter smoke).

## 10. Not claimed

No engine is the reference of the lane. No figure of this kit is a published result until the pinned data are loaded and the adapter of the engine has passed the qualification. The analytics option of an engine is not claimed to be fair until its five columns are filled. Nothing here says that engines are equal in durability.

## 11. Decisions of the harness author, to confirm before the freeze

- The nine cells are shapes of the design's eight classes, not suite queries; the suite queries replace them when the loader of the pinned files is written. The names and ids `G01` to `G09` may then change (the cells that stay carry their suite id).
- The shortest-path cell searches to 8 hops and answers -1 beyond it, for every engine alike (the stand-in is small); the cap is a decision to confirm for the pinned data.
- The two arms of an option are separate cells of the same engine, not one cell with a switch, so that each has its own load and its own build time.
