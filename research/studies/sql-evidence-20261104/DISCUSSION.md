We ran two small experiments on a question for after 26.11.1, not for this release: should ArcadeDB's SQL get a standard core (ANSI joins and a real catalog) next to Cypher? More and more databases are created and queried by AI agents (Databricks reported that [over 80% of the databases provisioned on Neon are created by AI agents](https://www.databricks.com/blog/databricks-neon)), and agents, like BI tools and drivers, speak standard SQL and Cypher. We wanted numbers on what that means for ArcadeDB, not opinions.

Everything is reproducible from one commit: [harness, pre-registered rules and scripts](https://github.com/humemai/arcadedb-embedded-python/tree/ce4ed5e9327f/benchmarks/experiments/sql-evidence). The rules were written before any run; nothing below was tuned after seeing results.

## 1. Which query languages LLMs write correctly

40 questions over a slice of the LDBC social network (SF1: 9,892 persons, 180,623 friendships, forums, tags and places), ten each of: one type, one join, several joins, and a graph pattern. Each question was asked in five languages, zero-shot, schema plus question, "answer with the query only". Claude Sonnet 5.5 and Claude Haiku 5.5, three samples each, 1,200 generations. Every generated query was executed and its result compared with a reference answer that was itself checked on every engine. ArcadeDB 26.10.2 (latest stable); DuckDB 1.5.6 stands in for an ANSI SQL engine.

Correct answers (95% Wilson interval):

| language | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|
| ANSI SQL (run on DuckDB) | 95.7% [90.4, 98.2] | 99.1% [95.3, 99.8] |
| Cypher (ArcadeDB) | 92.3% [86.0, 95.9] | 98.3% [94.0, 99.5] |
| ArcadeDB SQL (ArcadeDB) | 39.3% [30.9, 48.4] | 71.8% [63.0, 79.2] |
| ArcadeDB SQL with a one-page reference card | 56.4% [47.4, 65.1] | 92.3% [86.0, 95.9] |
| SQL/PGQ (DuckDB with DuckPGQ) | 32.5% [24.7, 41.4] | 19.7% [13.5, 27.8] |

Where ArcadeDB SQL loses its answers, by question group:

| ArcadeDB SQL | one type | one join | several joins | graph pattern |
|---|---|---|---|---|
| Sonnet 5.5 | 100.0% [88.6, 100.0] | 26.7% [14.2, 44.4] | 26.7% [14.2, 44.4] | 0.0% [0.0, 12.5] |
| Sonnet 5.5 with the card | 100.0% [88.6, 100.0] | 36.7% [21.9, 54.5] | 53.3% [36.1, 69.8] | 33.3% [18.6, 52.2] |
| Haiku 5.5 | 100.0% [88.6, 100.0] | 80.0% [62.7, 90.5] | 33.3% [19.2, 51.2] | 74.1% [55.3, 86.8] |
| Haiku 5.5 with the card | 100.0% [88.6, 100.0] | 100.0% [88.6, 100.0] | 90.0% [74.4, 96.5] | 77.8% [59.2, 89.4] |

The reference card answers the "agents can read the docs" objection only in part: it lifts Haiku from 71.8% to 92.3%, close to standard SQL, and Sonnet from 39.3% to 56.4%, and it has to be in every prompt.

An observation the rules did not score, but worth reporting: on languages it is unsure of, Sonnet stops following "query only" and answers with prose and several candidate queries, often saying it is not sure the syntax is valid. Answers that are not a single query: ANSI SQL 4/120, Cypher 7/120, ArcadeDB SQL 65/120, ArcadeDB SQL with the card 23/120, SQL/PGQ 59/120. Those count as failures (the extraction rule takes one query), which is largely why Sonnet scores below Haiku on ArcadeDB SQL; Haiku answers with a single query nearly always, right or wrong.

The standard SQL the models write is portable: of the 228 answers correct on DuckDB, 225/228 = 98.7% [96.2, 99.6] are also correct unchanged on PostgreSQL 18 and 219/228 = 96.1% [92.7, 97.9] on SQLite. So the result is about standard SQL, not about DuckDB's dialect.

## 2. What Postgres-wire tools can do today

Six common clients against the Postgres wire, each step a pass or fail. Each cell reads 26.10.2 / the 26.11.1 snapshot (which has the catalog fixes made after #10228):

| client | connect | list tables | list columns | SELECT | parameter | JOIN | GROUP BY |
|---|---|---|---|---|---|---|---|
| psql | yes / yes | **no** / yes | **no** / **no** | yes / yes | yes / yes | **no** / **no** | yes / yes |
| psycopg | yes / yes | **no** / **no** | yes / yes | yes / yes | yes / yes | **no** / **no** | yes / yes |
| sqlalchemy | yes / yes | yes / yes | yes / yes | **no** / **no** | yes / yes | **no** / **no** | **no** / **no** |
| pgjdbc | yes / yes | yes / yes | yes / yes | yes / yes | yes / yes | **no** / **no** | yes / yes |
| grafana | **no** / **no** | **no** / **no** | yes / yes | yes / yes | yes / yes | **no** / **no** | yes / yes |
| metabase | yes / yes | **no** / **no** | **no** / **no** | yes / yes | yes / yes | **no** / **no** | yes / yes |

What fails, from the server's errors: every JOIN ("mismatched input 'JOIN'"); the catalog queries psycopg, Grafana and Metabase send return no tables (psql's `\dt` works on the snapshot); SQLAlchemy's `LIMIT $1::INTEGER` is a parse error on 26.10.2 and its reflection query is refused on the snapshot ("This catalog query has a shape this server does not support"); Grafana's health check `-- ping` is rejected as an empty statement. The catalog emulation improves release by release, but every client sends its own catalog queries, and every client's JOIN fails.

## 3. What others do, and the counterpoints

- Document and multi-model databases keep a join: [Couchbase SQL++](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html), [CrateDB](https://cratedb.com/docs/crate/reference/en/latest/general/dql/joins.html), MongoDB's [`$lookup`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/), [ArangoDB AQL](https://docs.arango.ai/arangodb/stable/aql/examples-and-query-patterns/joins/), [SurrealQL](https://surrealdb.com/docs/surrealql/statements/select).
- Graph querying converges on Cypher-style patterns: Neo4j's [GQL conformance](https://neo4j.com/docs/cypher-manual/current/appendix/gql-conformance/), Oracle's [SQL/PGQ](https://blogs.oracle.com/database/property-graphs-in-oracle-database-23ai-the-sql-pgq-standard), [DuckPGQ](https://duckpgq.org/). Our numbers say SQL/PGQ is the hardest of the five for LLMs today, and DuckPGQ segfaulted on one correct reference query at this size.
- Counterpoints we take seriously: the guidance in #4472 is Cypher for traversals and SQL mainly for OrientDB users, and the data above agrees on the graph side. OrientDB decided against joins ([orientdb#7888](https://github.com/orientechnologies/orientdb/issues/7888)). We found no issue here that asks for JOIN directly; the demand shows up through tools (#10228, #6888) and agents.

## 4. A suggestion, for after 26.11.1

1. Keep Cypher as the graph language, moving toward GQL. Nothing to change there.
2. Add a standard core to ArcadeDB SQL for document types: `INNER` and `LEFT JOIN` on equality using indexes, standard casts (`::` and `CAST`), empty and comment-only statements, and catalog queries (`pg_catalog`, `information_schema`) answered by the engine over its schema instead of shape by shape. The existing dialect stays as it is.
3. Leave SQL/PGQ for later.

The 40 questions and the tool matrix could become acceptance tests: the matrix runs against a snapshot in a few minutes and shows which clients a change unblocks. We are happy to help: turn them into a CI job, test branches, or send PRs for parts of the core where that is useful to you.

Limits: one schema; Claude models only; DuckDB stands in for an ANSI core ArcadeDB does not have yet; the LLM figures use ArcadeDB 26.10.2.
