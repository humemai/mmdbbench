# Built-in type or plain table

<!-- written by experiments/model_types.py; do not edit by hand -->

Every row of a results page of the next run says, in the column `stored as`, whether the database used a built-in type for the model or a plain table or collection ([the rule](https://github.com/humemai/mmdbbench/issues/788)). In an overview table, whose columns are the databases, it is the first row, `stored as`. Each cell starts with `built-in:` or `plain:` and then names what the adapter creates.

- **built-in type**: the database documents a type, a collection, a table, or an index that is made for the model of the test, and the test's data and queries go through it.
- **plain table or collection**: the data of the model sits in the database's general tables, collections, or documents, with general indexes. A general store that is also used for other models counts as plain, even where the vendor lists the model among its uses.

For the table model the built-in type is a relational table, so a document type or collection that holds rows counts as plain. The lifecycle lane has no model of its own: its records are flat rows, so it is read as the table model. The cross-model lane uses three models at once, so its label names the three parts one by one; its record is a flat row too, so it is read as the table model.

The label says how the data is stored. It says nothing about speed, and a plain table is not a defect.

| Lane | Database | stored as | Source |
|---|---|---|---|
| table | ArangoDB server | plain: a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| table | SurrealDB embedded, SurrealDB server | plain: a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| table | HumemDB embedded, HumemDB server | built-in: SQL tables | [docs](https://docs.humem.ai/humemdb/latest/data-models/#table) |
| table | SQLite | built-in: SQL tables | [docs](https://sqlite.org/lang_createtable.html) |
| table | PostgreSQL | built-in: SQL tables | [docs](https://www.postgresql.org/docs/current/sql-createtable.html) |
| table | DuckDB | built-in: SQL tables | [docs](https://duckdb.org/docs/current/sql/statements/create_table) |
| document | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in: a document type | [docs](https://docs.arcadedb.com/arcadedb/concepts/schema) |
| document | ArangoDB server | built-in: a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-models/) |
| document | SurrealDB embedded, SurrealDB server | built-in: a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| document | HumemDB embedded, HumemDB server | plain: a `TEXT` column of JSON with expression indexes | [docs](https://docs.humem.ai/humemdb/latest/data-models/#document) |
| document | SQLite | plain: a `TEXT` column of JSON with expression indexes | [docs](https://sqlite.org/json1.html) |
| document | MongoDB | built-in: a document collection | [docs](https://www.mongodb.com/docs/manual/core/document/) |
| document | PostgreSQL | built-in: a `jsonb` column | [docs](https://www.postgresql.org/docs/current/datatype-json.html) |
| graph | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native, ArcadeDB embedded JVM, no analytical view, ArcadeDB embedded native, no analytical view, ArcadeDB server JVM, no analytical view, ArcadeDB server native, no analytical view | built-in: vertex and edge types | [docs](https://docs.arcadedb.com/arcadedb/concepts/graphs) |
| graph | ArangoDB server | built-in: document and edge collections | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| graph | SurrealDB embedded, SurrealDB server | built-in: `TYPE RELATION` tables | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| graph | HumemDB embedded, HumemDB server | built-in: `CREATE NODE TABLE` and `CREATE REL TABLE`, or `CREATE PROPERTY GRAPH` over SQL tables (the LDBC SNB suites) | [docs](https://docs.humem.ai/humemdb/latest/data-models/#graph) |
| graph | Neo4j | built-in: nodes and relationships | [docs](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) |
| graph | LadybugDB | built-in: node and relationship tables | [docs](https://docs.ladybugdb.com/cypher/data-definition/create-table/) |
| vector | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in: an `LSM_VECTOR` index | [docs](https://docs.arcadedb.com/arcadedb/concepts/vector-search) |
| vector | ArangoDB server | built-in: a vector index | [docs](https://docs.arango.ai/arangodb/3.12/indexes-and-search/indexing/working-with-indexes/vector-indexes/) |
| vector | SurrealDB embedded, SurrealDB server | built-in: an `HNSW` index | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/indexes) |
| vector | HumemDB embedded, HumemDB server | built-in: `CREATE VECTOR INDEX` over a `BLOB` column | [docs](https://docs.humem.ai/humemdb/latest/data-models/#vector) |
| vector | SQLite vec1 | built-in: a `vec1` virtual table | [docs](https://sqlite.org/vec1.html) |
| vector | Qdrant | built-in: a collection with an HNSW index | [docs](https://qdrant.tech/documentation/manage-data/collections/) |
| vector | PostgreSQL pgvector | built-in: pgvector's `vector` type with an HNSW index | [docs](https://github.com/pgvector/pgvector) |
| text search | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in: a `FULL_TEXT` index | [docs](https://docs.arcadedb.com/arcadedb/how-to/data-modeling/full-text-index) |
| text search | ArangoDB server | built-in: an `arangosearch` view | [docs](https://docs.arango.ai/arangodb/3.12/indexes-and-search/arangosearch/) |
| text search | SurrealDB embedded, SurrealDB server | built-in: a `FULLTEXT` index | [docs](https://surrealdb.com/docs/learn/data-models/full-text-search/overview) |
| text search | HumemDB embedded, HumemDB server | built-in: an FTS5 full-text index | [docs](https://docs.humem.ai/humemdb/latest/data-models/#text-search) |
| text search | SQLite FTS5 | built-in: an FTS5 table | [docs](https://sqlite.org/fts5.html) |
| text search | Elasticsearch | built-in: an inverted index on text fields | [docs](https://www.elastic.co/docs/solutions/search/full-text) |
| time series | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in: a `TIMESERIES` type | [docs](https://docs.arcadedb.com/arcadedb/concepts/timeseries) |
| time series | ArangoDB server | plain: a document collection per measurement | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| time series | SurrealDB embedded, SurrealDB server | plain: a schemaless table per measurement | [docs](https://surrealdb.com/docs/learn/data-models/time-series/overview) |
| time series | HumemDB embedded, HumemDB server | plain: a plain table | [docs](https://docs.humem.ai/humemdb/latest/data-models/#time-series) |
| time series | SQLite | plain: a plain table | [docs](https://sqlite.org/lang_createtable.html) |
| time series | DuckDB | plain: a plain table | [docs](https://duckdb.org/docs/current/sql/statements/create_table) |
| time series | TimescaleDB | built-in: a hypertable | [docs](https://www.tigerdata.com/docs/learn/hypertables/understand-hypertables) |
| key value | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | plain: a document type with a unique index on the key | [docs](https://docs.arcadedb.com/arcadedb/concepts/multi-model) |
| key value | ArangoDB server | plain: a document collection, keyed by `_key` | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-models/) |
| key value | SurrealDB embedded, SurrealDB server | plain: a table read by record id | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| key value | HumemDB embedded, HumemDB server | plain: a plain table with a text primary key | [docs](https://docs.humem.ai/humemdb/latest/data-models/#key-value) |
| key value | SQLite | plain: a plain table with a text primary key | [docs](https://sqlite.org/lang_createtable.html) |
| key value | Redis | built-in: a hash per key, and one sorted set of the keys for range reads | [docs](https://redis.io/docs/latest/develop/data-types/hashes/) |
| cross model | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | record, plain: a vertex type with declared properties; graph, built-in: vertex and edge types; vector, built-in: an `LSM_VECTOR` index | [record](https://docs.arcadedb.com/arcadedb/concepts/graphs) [graph](https://docs.arcadedb.com/arcadedb/concepts/graphs) [vector](https://docs.arcadedb.com/arcadedb/concepts/vector-search) |
| cross model | ArangoDB server | record, plain: a document collection; graph, built-in: document and edge collections; vector, built-in: a vector index | [record](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) [graph](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) [vector](https://docs.arango.ai/arangodb/3.12/indexes-and-search/indexing/working-with-indexes/vector-indexes/) |
| cross model | SurrealDB embedded, SurrealDB server | record, plain: a table of records; graph, built-in: `TYPE RELATION` tables; vector, built-in: an `HNSW` index | [record](https://surrealdb.com/docs/reference/query-language/statements/define/table) [graph](https://surrealdb.com/docs/reference/query-language/statements/define/table) [vector](https://surrealdb.com/docs/reference/query-language/statements/define/indexes) |
| cross model | HumemDB embedded, HumemDB server | record, built-in: SQL tables; graph, plain: a join on a plain edge table; vector, built-in: `CREATE VECTOR INDEX` over a `BLOB` column | [record](https://docs.humem.ai/humemdb/latest/data-models/#table) [graph](https://docs.humem.ai/humemdb/latest/data-models/#graph) [vector](https://docs.humem.ai/humemdb/latest/data-models/#vector) |
| cross model | PostgreSQL with pgvector | record, built-in: SQL tables; graph, plain: a join on a plain edge table; vector, built-in: pgvector's `vector` type with an HNSW index | [record](https://www.postgresql.org/docs/current/sql-createtable.html) [graph](https://www.postgresql.org/docs/current/sql-createtable.html) [vector](https://github.com/pgvector/pgvector) |
| cross model | Qdrant + Neo4j + SQLite | record, built-in: SQL tables; graph, built-in: nodes and relationships; vector, built-in: a collection with an HNSW index | [record](https://sqlite.org/lang_createtable.html) [graph](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) [vector](https://qdrant.tech/documentation/manage-data/collections/) |
| lifecycle | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | plain: a document type with declared properties | [docs](https://docs.arcadedb.com/arcadedb/concepts/schema) |
| lifecycle | ArangoDB server | plain: a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| lifecycle | SurrealDB embedded, SurrealDB server | plain: a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| lifecycle | HumemDB embedded, HumemDB server | built-in: SQL tables | [docs](https://docs.humem.ai/humemdb/latest/data-models/#table) |
| lifecycle | PostgreSQL | built-in: SQL tables | [docs](https://www.postgresql.org/docs/current/sql-createtable.html) |
| lifecycle | SQLite | built-in: SQL tables | [docs](https://sqlite.org/lang_createtable.html) |
