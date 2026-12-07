# Desk research: ANSI SQL core with JOINs for ArcadeDB (evidence for and against)

Collected 2026-11-04 with WebSearch/WebFetch and read-only `gh`. Every number is as stated by the linked source. Items marked (unverified) came only from a search summary and were not opened. Nothing was posted anywhere.

Method note: `gh search issues` matches words in the body, so "join" returns many HA "join a cluster" hits. Counts below are counts of relevant items I read, not search totals.

## Q1. User demand

### ArcadeDB docs (primary statement of the position)

- SQL intro page: "relationships are represented by LINKS instead of JOINs." and "For this reason, the typical JOIN syntax of relational databases is not supported." https://docs.arcadedb.com/arcadedb/reference/sql/sql-introduction
- Same page: "ArcadeDB does not support the HAVING keyword, but with a nested query it's easy to obtain the same result." and "While the ArcadeDB SQL syntax is very similar to SQL-92, commands are similar but different."
- Only one type can be the query target; several types are combined with variables and `expand` (same page, outside the "SQL Differences" section).
- The "SQL Differences" section is a mapping to PostgreSQL: `CREATE TABLE` -> `CREATE TYPE`, `ADD COLUMN` -> `CREATE PROPERTY`, `information_schema.tables` -> `schema:types` (same page).

### ArcadeDB issues and discussions

- I found no ArcadeDB issue or discussion in which an end user asks for SQL JOIN or ANSI SQL as a feature. Searches: "join", "joins", "inner join", "LEFT JOIN", "ANSI SQL", "SQL JOIN", "standard SQL", "SQL compatibility" in issues and discussions (GraphQL `search(type:DISCUSSION)`). All JOIN hits are HA cluster-join, openCypher "pair-join/anti-join" push-downs, or the Postgres catalog emulation. This is weak evidence of low explicit demand, with the caveat that people who need joins may simply not adopt the product (selection bias) and Discord/Slack were not searched.
- Maintainer position, Discussion #4472 (2026-06-04), IBM evaluators comparing ArcadeDB to Neo4j ask which language to use and say "Getting devs to learn yet another sql might be challenging". lvca (founder) answers: "Right now the top 2 query languages are SQL and Cypher. If you are going to do traversals, I'd suggest to go with Cypher ... I suggest SQL only if you're coming from OrientDB or it you really hate Cypher syntax :-)". https://github.com/ArcadeData/arcadedb/discussions/4472 . This is both demand evidence (an enterprise evaluator worried about a proprietary SQL dialect) and the maintainer's current stance (SQL is the legacy/OrientDB path).
- Dialect friction reported by users, all fixed quickly by maintainers (lvca answered each the same or next day):
  - #1159 (2023-07-08) "Can't connect to ArcadeDB using DBeaver": DBeaver sends catalog queries the dialect cannot parse. https://github.com/ArcadeData/arcadedb/issues/1159
  - #1478 (2024-02-25) "connecting by sql client (dbeaver and datagrip) not possible", same syntax-error class. https://github.com/ArcadeData/arcadedb/issues/1478
  - #4116 (2026-05-06) "error on python sqlalchemy". https://github.com/ArcadeData/arcadedb/issues/4116 (body only skimmed)
  - #3971 (2026-04-23) "Postgres Protocol Plugin does not return schema for empty query results" (pyspark over JDBC); robfrank: "We can work on compatibility with spark/pyspark." https://github.com/ArcadeData/arcadedb/issues/3971
  - #2091 (2025-03-25) "[Postgres driver] sending 5 queries = error". https://github.com/ArcadeData/arcadedb/issues/2091 (title only)
- Standard-SQL semantics bugs we filed (author tae898 or ruispereira; I cannot tell from the API whether ruispereira/rspereiratech are our accounts, parent should check). Maintainers fixed each within 0 to 2 days, i.e. they accept standard conformance as a bug class:
  - #4591 "NULL IN / NOT IN semantics inverted vs SQL standard", fixed same day. https://github.com/ArcadeData/arcadedb/issues/4591
  - #8979 comparison with null is false, not unknown; fixed in #8981 (26.10.1): "Comparing with a missing or null value is now 'unknown', as in standard SQL". https://github.com/ArcadeData/arcadedb/issues/8979
  - #8889 `COUNT(DISTINCT expr)` was a syntax error; fixed in #8894. https://github.com/ArcadeData/arcadedb/issues/8889
  - #10194 `UPDATE SET` column swap, explicit NULL stores default; fixed in #10347 (26.11.1). https://github.com/ArcadeData/arcadedb/issues/10194
- openCypher side: #8584 (2026-09-28) planner had no value join between disconnected patterns; fixed in #8590 (26.10.1): `a.x = b.y` now uses `IndexNestedLoopJoin` or `ValueHashJoin`. https://github.com/ArcadeData/arcadedb/issues/8584 . So a value join is now expressible in Cypher with a hash join, which weakens "users need SQL for value joins" (see Against).

### OrientDB lineage (orientechnologies/orientdb)

- #7888 "Implement Join in OrientDb." (2017-11-16, 15 comments, closed). Maintainer luigidellaquila: "doing joins on random fields is not actually what a graph database does, I doubt we will ever implement it...", offers a `MATCH` with `$matched`/`$currentMatch` workaround "but please consider that it will be extremely inefficient and memory consuming", and recommends replacing the join with an edge. https://github.com/orientechnologies/orientdb/issues/7888
- #9925 "Joining documents" (2023-02-17): user wants users plus roles; answer `select expand(role) from user` (link navigation). https://github.com/orientechnologies/orientdb/issues/9925
- Other titles found, not read: #46 "New command to create links starting from JOINs" (2012), #8877 "Problem with Filtering" (2019), #3401 "using parent 'out' data in query" (2015), #5426 "Class aliases in SELECTs" (2015). Count: 2 read in full, 4 more with join-adjacent titles; search over "join" returned about 45 hits, mostly clustering (Hazelcast node join).
- OrientDB docs state the same position: relationships are LINKS not JOINs, and one class as target (via web search summary of https://orientdb.dev/docs/3.0.x/sql/SQL-Introduction.html , page not opened).

### StackOverflow

- Not accessible: WebSearch with `allowed_domains` refused stackoverflow.com, WebFetch of stackoverflow.com and api.stackexchange.com refused. No count of `arcadedb`/`orientdb` join questions. See Gaps.

## Q2. Postgres-wire users and the catalog fixes

- Discussion #6888 (2026-08-29), adbcBridge author singhpratech ran 46 databases through ADBC with psqlodbc 16. ArcadeDB 26.9: read path passes on Linux/macOS arm64/Windows x64; `SQLColumns` answers zero rows and `SQLTables(SQL_ALL_TABLE_TYPES)` errors; "no `CREATE TABLE` at all", so `adbc_ingest` DDL has nowhere to go. 2026-09-05 follow-up: the Apache Arrow native PostgreSQL ADBC driver 1.12.0 "stops at connect with `Expected 5 or 6 columns from type resolver pg_type query but got 0`". https://github.com/ArcadeData/arcadedb/discussions/6888
- #10228 (ours, 2026-10-17): five catalog query shapes psql and psqlodbc send: parenthesised join in FROM, join to `pg_am`, `OPERATOR(pg_catalog.=)`, `UNION` over literals, `count(*)` over a catalog relation. Fixed in #10242 (merged 2026-10-18, ships 26.11.1). lvca: "That emulation did not understand some of the query shapes psql 17 and psqlodbc send". https://github.com/ArcadeData/arcadedb/issues/10228
- Class of the follow-ups: all are defects in the pg_catalog emulation's hand-written join handling ("one-row-per-entity" model in `PostgresCatalog.resolveNested`/`project`), i.e. the engine has no general join, so the catalog emulator reimplements pieces of one.
  - #10593 (2026-10-22): LEFT JOIN of a catalog relation to a second alias of itself always answered NULL. Fixed in #10841: each alias binds its own rows. https://github.com/ArcadeData/arcadedb/issues/10593
  - #10839 (2026-10-28, robfrank): FROM entries of different relations with no join condition did not multiply rows (`select count(*) from pg_class a, pg_namespace b` gave 3, PostgreSQL 6). Fixed partly in #10959: cross joins that read no column now return the product. https://github.com/ArcadeData/arcadedb/issues/10839 . Follow-up #10958 covers "reads a column of an unjoined FROM entry". https://github.com/ArcadeData/arcadedb/issues/10958
  - #10873 (2026-10-28): `pg_class.reltype` was 0, so `pg_class JOIN pg_type ON t.oid = c.reltype` matched nothing. Fixed in #10902. https://github.com/ArcadeData/arcadedb/issues/10873
  - #10882 (2026-10-28, robfrank): the pg_type element self-join recogniser matched raw query text, so a string literal could hijack a user query. Fixed in #10913. https://github.com/ArcadeData/arcadedb/issues/10882 . Related: #10695 (a statement whose text contains "pg_catalog" was never executed and an INSERT answered "INSERT 0 0"). https://github.com/ArcadeData/arcadedb/issues/10695
  - Also: #10495 (JDBC type lookups answered by an empty shim), #7224 (pg_type joined to pg_namespace gave a fabricated all-NULL row, broke JDBC DatabaseMetaData), #6473 (type fallback does not resolve through aliases or multi-table FROM). https://github.com/ArcadeData/arcadedb/issues/10495 , https://github.com/ArcadeData/arcadedb/issues/7224 , https://github.com/ArcadeData/arcadedb/issues/6473
- Tools seen (from issues, not a usage survey): psql 17, psqlodbc 16/18, DBeaver 23.3.4, DataGrip 2023.3.4, Postgres JDBC driver (pyspark), Arrow ADBC postgresql driver 1.12.0, SQLAlchemy 2.0.49, Golang pq, Elixir Postgrex (#1815). Searches for Metabase, Tableau, Superset, Grafana-over-postgres found no issues.
- Reading: every one of these tools generates SQL with JOINs (catalog introspection). The emulation approach scales per tool shape; it does not scale to a BI tool that joins user tables. That is the strongest "for" argument from our own data. No evidence found that anyone joins user tables over the wire (no such report).

## Q3. How other multi-model and document databases do it

| System | What the docs say | Link |
|---|---|---|
| Couchbase SQL++ | Three join types over JSON: ANSI JOIN, lookup JOIN, index JOIN. ANSI JOIN is recommended: "standard-compliant" and joins arbitrary document fields; the other two are called legacy syntaxes. License not on the page (server is source-available under BSL, unverified). | https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html |
| CrateDB | CROSS, INNER, LEFT, RIGHT, FULL joins; nested loop default, block hash join for equi-joins; "CrateDB does not reorder joins involving more than 2 tables." Page does not mention the Postgres wire (CrateDB speaks it, per its other docs, not opened). Apache 2.0 (from memory, unverified). | https://cratedb.com/docs/crate/reference/en/latest/general/dql/joins.html |
| MongoDB | `$lookup` is a left outer join to another collection in the same database; "If a supporting index on the `foreignField` does not exist, a `$lookup` operation that performs an equality match with a single join likely has poor performance." Sharded `from` allowed since 5.1. SSPL. | https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/ |
| ArangoDB AQL | Joins are nested `FOR` plus `FILTER`; "Unlike in SQL, there is no special `JOIN` keyword." Does not claim SQL compatibility. | https://docs.arango.ai/arangodb/stable/aql/examples-and-query-patterns/joins/ |
| SurrealDB | SurrealQL has no JOIN keyword: traverse "without needing to use JOINs" via record links, `->` graph traversal and `FETCH`; "SurrealQL has no UNION or UNION ALL keyword". Does not claim SQL compatibility. (BSL, unverified.) | https://surrealdb.com/docs/surrealql/statements/select |
| Oracle | Oracle Database 23ai added SQL/PGQ (SQL:2023 Part 16, `GRAPH_TABLE` in FROM; graphs are views over tables), claimed first commercial implementation; PGQL continues. Proprietary. Found via web search summary of Oracle blogs, not a formal announcement. | https://blogs.oracle.com/database/property-graphs-in-oracle-database-23ai-the-sql-pgq-standard |
| Neo4j | Conformance page (Neo4j 2026.06, ISO/IEC 39075:2024): Cypher supports most mandatory GQL features; "a few mandatory GQL features not yet in Cypher that Neo4j is actively working towards implementing"; Cypher has extras with no GQL equivalent. 2024-04-26 blog: "Neo4j has decided to organically evolve the Cypher language toward GQL compliance." and "will not offer a separate alternative query language to Cypher". Blog says nothing about SQL/PGQ. | https://neo4j.com/docs/cypher-manual/current/appendix/gql-conformance/ , https://neo4j.com/blog/cypher-gql-world/ |
| DuckDB DuckPGQ | Community extension for SQL/PGQ (`CREATE PROPERTY GRAPH`, `GRAPH_TABLE`), MIT license, "currently a research project and still a work in progress". | https://duckpgq.org/ , https://github.com/cwida/duckpgq-extension |

Pattern: the document stores that dropped SQL syntax (ArangoDB, SurrealDB, MongoDB) still ship join capability in their own syntax; the ones targeting SQL users (Couchbase, CrateDB) ship ANSI JOIN. Nobody in this list ships a dialect that has neither.

## Q4. LLM evidence

All figures as stated by the source; model and date given where the source gives them.

- Spider 1.0: top test execution accuracy 91.2% (MiniSeek, 2023-11-02); leaderboard closed: "We will no longer accept submissions for Spider 1.0 evaluations or update its leaderboard." (news 2024-02-05). https://yale-lily.github.io/spider
- BIRD: top test EX 83.40% (AskData, AT&T, dated 2026-09-26); next 82.95% (GrainSQL, 2026-09-07); human row 92.96% EX ("Data Engineers + DB Students"; the page does not label dev or test). https://bird-bench.github.io/
- Spider 2.0 (arXiv 2411.07763, v2 2025-03-17): "based on o1-preview, our code agent framework successfully solves only 21.3% of the tasks, compared with 91.2% on Spider 1.0 and 73.0% on BIRD." https://arxiv.org/abs/2411.07763 . Reading: SQL benchmarks are saturated on clean schemas and hard on enterprise schemas.
- Text2Cypher (arXiv 2412.10064, Ozsoy et al., Neo4j, 2024-12-13): 44,387 instances; fine-tuning improves Google-BLEU and Exact Match over baselines; text gives deltas only (GPT-4o: about +0.18 Google-BLEU, +0.01 Exact Match; Llama-3.1-8B-it about +0.14 and +0.11), absolute numbers only in a figure I could not read. Caveats the authors list: train/test overlap risk, one earlier fine-tune had seen about 14.4% of the test set, only 51.12% of the test set (2,471 instances) has a database for execution checks. https://arxiv.org/abs/2412.10064 , https://arxiv.org/html/2412.10064 . Dataset on Hugging Face: Apache-2.0, 10K to 100K rows (card not fully readable). https://huggingface.co/datasets/neo4j/text2cypher-2025v1
- Text2GraphQuery-Bench (arXiv 2602.11745, v1 2026-02-12, v2 2026-08-05; authors include Oskar van Rest of Oracle): 267,276 (question, graph query) pairs, 34 databases, "the first benchmark covering all mainstream declarative property graph query languages". Stated: zero-shot GQL and SQL/PGQ grammar scores are "far below Cypher", few-shot largely recovers them; "unfamiliarity - rather than model capacity - is the primary barrier"; "fine-tuning an 8B model reaches or exceeds zero-shot large models". A search summary of v1 quoted "zero-shot execution accuracy stays below 3% for ISO-GQL without dialect exposure" and a SQLite-to-Cypher accuracy drop; I did not find those in the v2 abstract (unverified). https://arxiv.org/abs/2602.11745
- SM3-Text-to-Query (arXiv 2411.05521, NeurIPS 2024 D&B, 2024-11-08): 40K pairs over SQL, MQL, Cypher, SPARQL on Synthea/SNOMED data. A secondary write-up says SQL reached about 40% zero-shot with schema in larger models and SPARQL and to a lesser extent Cypher and MQL needed few-shot examples (unverified, from search summary). https://arxiv.org/abs/2411.05521
- TypeDB blog (vendor-authored, 2026-09-17), 39 scored questions on Reactome, 3 runs each, Claude Sonnet 5 and DeepSeek V4 Pro, first attempt, no resources: SQL 62.4% / 56.4%, Cypher 58.1% / 61.5%, TypeQL 24.8% / 0.0%. With skill plus examples: SQL 82.1% / 77.8%, Cypher 74.4% / 83.8%. The post says the dataset "favours Cypher and SQL"; the Cypher skill targeted Cypher 25 which the Neo4j 5.26 server rejects (Sonnet Cypher with skill only: 1.7%). Small and vendor-run, so indicative only. https://typedb.com/blog/benchmarking-llm-query-generation-across-sql-cypher-and-typeql
- AQL, SurrealQL, OrientDB SQL: I found no published LLM-generation benchmark for any of them. SQL/PGQ: only the Text2GraphQuery-Bench item above.
- Reading: SQL has the most benchmark evidence and the strongest zero-shot behaviour; Cypher is close with examples; SQL/PGQ and GQL are measurably worse zero-shot; a proprietary dialect has no evidence at all and would be a few-shot-only target. This supports "SQL core plus Cypher" and cautions against making SQL/PGQ or GQL the primary graph surface now.

## Against the proposal (found, not hand-waved)

1. The maintainer's stated position is that Cypher is the primary language and SQL is "only if you're coming from OrientDB" (Discussion #4472, lvca). A SQL-with-JOIN effort goes against the founder's current direction and OrientDB's long-standing line ("I doubt we will ever implement it", OrientDB #7888). Expect "use links/Cypher" as the first answer.
2. No ArcadeDB user asked for JOIN or ANSI SQL in anything I could search (0 relevant issues or discussions). The demand evidence is indirect: tool compatibility over the Postgres wire, which maintainers are already closing by emulating the catalog, one shape at a time. A cheaper path (extend catalog emulation) may satisfy the visible demand.
3. Cypher in ArcadeDB now has a value hash join and index nested-loop join (#8584, fixed 2026-09-29), and standard-SQL semantic bugs are being fixed in the existing dialect within days (#8979, #4591, #8889, #10194). Both reduce the gap a new SQL core would fill.
4. A second query engine (planner, optimizer, join ordering) is a large cost; CrateDB itself documents "does not reorder joins involving more than 2 tables" after years of work. Join performance on JSON/links data is also a known sore spot (MongoDB `$lookup` warning).
5. LLM evidence does not favour a new dialect over Cypher: Cypher scores are comparable to SQL in the one head-to-head found (vendor, small), and Text2GraphQuery-Bench says familiarity drives accuracy; an ArcadeDB-specific SQL would have no such familiarity, which an ANSI core would restore only if it is genuinely standard.
6. Schema mismatch: ArcadeDB has no `CREATE TABLE` (#6888 comment), so ADBC `adbc_ingest` and ORMs fail regardless of JOIN support. A SQL core means DDL work too, not just JOIN.

## Gaps (could not find or verify)

- StackOverflow: all access refused (WebSearch domain filter, WebFetch, Stack Exchange API). No count of `arcadedb`/`orientdb` questions about joins.
- Discord and Slack channels of ArcadeData (where DBeaver requests were first raised per #1159) not searchable here.
- No usage telemetry: how many users use the Postgres wire, or which tools join user tables. Metabase, Tableau, Superset searches returned nothing relevant.
- #4116, #2091 bodies only skimmed; #1815 (Elixir) not read.
- Text2Cypher paper absolute scores are in an unreadable figure; Neo4j dataset card truncated.
- Text2GraphQuery-Bench execution-accuracy numbers per language not read (abstract page only; HTML v2 at https://arxiv.org/html/2602.11745v2 not opened). Needs a read before quoting any percentage.
- Licenses for Couchbase, CrateDB, SurrealDB, MongoDB are not on the doc pages I opened; the notes above marked "unverified" come from memory.
- Neo4j: the list of unsupported mandatory GQL features was not read.
- Oracle: no formal 23ai announcement page opened; only blog summaries.
- ArcadeDB Cypher GQL conformance status: not checked.
- Whether ruispereira/rspereiratech are our accounts: not determinable from the API.
