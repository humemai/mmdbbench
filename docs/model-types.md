# Built-in type or plain table

<!-- written by experiments/model_types.py; do not edit by hand -->

Every row of a results page of the next run says, in the column `stored as`, whether the database used a built-in type for the model or a plain table or collection ([the rule](https://github.com/humemai/mmdbbench/issues/788)).

- **built-in type**: the database documents a type, a collection, a table, or an index that is made for the model of the test, and the test's data and queries go through it.
- **plain table or collection**: the data of the model sits in the database's general tables, collections, or documents, with general indexes. A general store that is also used for other models counts as plain, even where the vendor lists the model among its uses.

For the table model the built-in type is a relational table, so a document type or collection that holds rows counts as plain. The lifecycle lane has no model of its own: its records are flat rows, so it is read as the table model. The cross-model lane uses three models at once, so its label names the built-in and the plain parts.

The label says how the data is stored. It says nothing about speed, and a plain table is not a defect.

| Lane | Database | stored as | What the adapter creates | Source |
|---|---|---|---|---|
| table | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | plain table or collection | a document type with declared properties | [docs](https://docs.arcadedb.com/arcadedb/concepts/schema) |
| table | ArangoDB server | plain table or collection | a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| table | SurrealDB embedded, SurrealDB server | plain table or collection | a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| table | HumemDB embedded | built-in type | SQL tables | [docs](https://docs.humem.ai/humemdb/latest/data-models/#table) |
| table | SQLite | built-in type | SQL tables | [docs](https://sqlite.org/lang_createtable.html) |
| table | PostgreSQL | built-in type | SQL tables | [docs](https://www.postgresql.org/docs/current/sql-createtable.html) |
| table | DuckDB | built-in type | SQL tables | [docs](https://duckdb.org/docs/current/sql/statements/create_table) |
| document | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in type | a document type | [docs](https://docs.arcadedb.com/arcadedb/concepts/schema) |
| document | ArangoDB server | built-in type | a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-models/) |
| document | SurrealDB embedded, SurrealDB server | built-in type | a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| document | HumemDB embedded | plain table or collection | a `TEXT` column of JSON with expression indexes | [docs](https://docs.humem.ai/humemdb/latest/data-models/#document) |
| document | SQLite | plain table or collection | a `TEXT` column of JSON with expression indexes | [docs](https://sqlite.org/json1.html) |
| document | MongoDB | built-in type | a document collection | [docs](https://www.mongodb.com/docs/manual/core/document/) |
| document | PostgreSQL | built-in type | a `jsonb` column | [docs](https://www.postgresql.org/docs/current/datatype-json.html) |
| graph | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native, ArcadeDB embedded JVM, no analytical view | built-in type | vertex and edge types | [docs](https://docs.arcadedb.com/arcadedb/concepts/graphs) |
| graph | ArangoDB server | built-in type | document and edge collections | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| graph | SurrealDB embedded, SurrealDB server | built-in type | `TYPE RELATION` tables | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| graph | HumemDB embedded | built-in type | `CREATE NODE TABLE` and `CREATE REL TABLE` | [docs](https://docs.humem.ai/humemdb/latest/data-models/#graph) |
| graph | Neo4j | built-in type | nodes and relationships | [docs](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) |
| graph | LadybugDB | built-in type | node and relationship tables | [docs](https://docs.ladybugdb.com/cypher/data-definition/create-table/) |
| vector | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in type | an `LSM_VECTOR` index | [docs](https://docs.arcadedb.com/arcadedb/concepts/vector-search) |
| vector | ArangoDB server | built-in type | a vector index | [docs](https://docs.arango.ai/arangodb/3.12/indexes-and-search/indexing/working-with-indexes/vector-indexes/) |
| vector | SurrealDB embedded, SurrealDB server | built-in type | an `HNSW` index | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/indexes) |
| vector | HumemDB embedded | built-in type | `CREATE VECTOR INDEX` over a `BLOB` column | [docs](https://docs.humem.ai/humemdb/latest/data-models/#vector) |
| vector | SQLite vec1 | built-in type | a `vec1` virtual table | [docs](https://sqlite.org/vec1.html) |
| vector | Qdrant | built-in type | a collection with an HNSW index | [docs](https://qdrant.tech/documentation/manage-data/collections/) |
| vector | PostgreSQL pgvector | built-in type | pgvector's `vector` type with an HNSW index | [docs](https://github.com/pgvector/pgvector) |
| text search | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in type | a `FULL_TEXT` index | [docs](https://docs.arcadedb.com/arcadedb/how-to/data-modeling/full-text-index) |
| text search | ArangoDB server | built-in type | an `arangosearch` view | [docs](https://docs.arango.ai/arangodb/3.12/indexes-and-search/arangosearch/) |
| text search | SurrealDB embedded, SurrealDB server | built-in type | a `FULLTEXT` index | [docs](https://surrealdb.com/docs/learn/data-models/full-text-search/overview) |
| text search | HumemDB embedded | built-in type | an FTS5 full-text index | [docs](https://docs.humem.ai/humemdb/latest/data-models/#text-search) |
| text search | SQLite FTS5 | built-in type | an FTS5 table | [docs](https://sqlite.org/fts5.html) |
| text search | Elasticsearch | built-in type | an inverted index on text fields | [docs](https://www.elastic.co/docs/solutions/search/full-text) |
| time series | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in type | a `TIMESERIES` type | [docs](https://docs.arcadedb.com/arcadedb/concepts/timeseries) |
| time series | ArangoDB server | plain table or collection | a document collection per measurement | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| time series | SurrealDB embedded, SurrealDB server | plain table or collection | a schemaless table per measurement | [docs](https://surrealdb.com/docs/learn/data-models/time-series/overview) |
| time series | HumemDB embedded | plain table or collection | a plain table | [docs](https://docs.humem.ai/humemdb/latest/data-models/#time-series) |
| time series | SQLite | plain table or collection | a plain table | [docs](https://sqlite.org/lang_createtable.html) |
| time series | TimescaleDB | built-in type | a hypertable | [docs](https://www.tigerdata.com/docs/learn/hypertables/understand-hypertables) |
| key value | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | plain table or collection | a document type with a unique index on the key | [docs](https://docs.arcadedb.com/arcadedb/concepts/multi-model) |
| key value | ArangoDB server | plain table or collection | a document collection, keyed by `_key` | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-models/) |
| key value | SurrealDB embedded, SurrealDB server | plain table or collection | a table read by record id | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| key value | HumemDB embedded | plain table or collection | a plain table with a text primary key | [docs](https://docs.humem.ai/humemdb/latest/data-models/#key-value) |
| key value | SQLite | plain table or collection | a plain table with a text primary key | [docs](https://sqlite.org/lang_createtable.html) |
| key value | Redis | built-in type | a hash per key | [docs](https://redis.io/docs/latest/develop/data-types/hashes/) |
| cross model | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | built-in: record, graph, vector | record: a document type; graph: vertex and edge types; vector: an `LSM_VECTOR` index | [record](https://docs.arcadedb.com/arcadedb/concepts/schema) [graph](https://docs.arcadedb.com/arcadedb/concepts/graphs) [vector](https://docs.arcadedb.com/arcadedb/concepts/vector-search) |
| cross model | ArangoDB server | built-in: record, graph, vector | record: a document collection; graph: document and edge collections; vector: a vector index | [record](https://docs.arango.ai/arangodb/3.12/concepts/data-models/) [graph](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) [vector](https://docs.arango.ai/arangodb/3.12/indexes-and-search/indexing/working-with-indexes/vector-indexes/) |
| cross model | SurrealDB embedded, SurrealDB server | built-in: record, graph, vector | record: a table of records; graph: `TYPE RELATION` tables; vector: an `HNSW` index | [record](https://surrealdb.com/docs/reference/query-language/statements/define/table) [graph](https://surrealdb.com/docs/reference/query-language/statements/define/table) [vector](https://surrealdb.com/docs/reference/query-language/statements/define/indexes) |
| cross model | HumemDB embedded | built-in: record; plain: graph, vector | record: SQL tables; graph: a join on a plain edge table; vector: a distance function over a `BLOB` column, with no index | [record](https://docs.humem.ai/humemdb/latest/data-models/#table) [graph](https://docs.humem.ai/humemdb/latest/data-models/#graph) [vector](https://docs.humem.ai/humemdb/latest/data-models/#vector) |
| cross model | PostgreSQL with pgvector | built-in: record, vector; plain: graph | record: SQL tables; graph: a join on a plain edge table; vector: pgvector's `vector` type with an HNSW index | [record](https://www.postgresql.org/docs/current/sql-createtable.html) [graph](https://www.postgresql.org/docs/current/sql-createtable.html) [vector](https://github.com/pgvector/pgvector) |
| cross model | Qdrant + Neo4j + SQLite | built-in: record, graph, vector | record: SQL tables; graph: nodes and relationships; vector: a collection with an HNSW index | [record](https://sqlite.org/lang_createtable.html) [graph](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) [vector](https://qdrant.tech/documentation/manage-data/collections/) |
| lifecycle | ArcadeDB embedded JVM, ArcadeDB embedded native, ArcadeDB server JVM, ArcadeDB server native | plain table or collection | a document type with declared properties | [docs](https://docs.arcadedb.com/arcadedb/concepts/schema) |
| lifecycle | ArangoDB server | plain table or collection | a document collection | [docs](https://docs.arango.ai/arangodb/3.12/concepts/data-structure/collections/) |
| lifecycle | SurrealDB embedded, SurrealDB server | plain table or collection | a table of records | [docs](https://surrealdb.com/docs/reference/query-language/statements/define/table) |
| lifecycle | HumemDB embedded | built-in type | SQL tables | [docs](https://docs.humem.ai/humemdb/latest/data-models/#table) |
| lifecycle | PostgreSQL | built-in type | SQL tables | [docs](https://www.postgresql.org/docs/current/sql-createtable.html) |
| lifecycle | SQLite | built-in type | SQL tables | [docs](https://sqlite.org/lang_createtable.html) |
