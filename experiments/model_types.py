#!/usr/bin/env python3
"""Whether a database used a built-in type for a model or a plain table or collection: the rule of humemai/mmdbbench#788, one label per database and lane.

The definition, and the source of every label, are on docs/model-types.md, which this file writes:

    uv run --no-project python experiments/model_types.py           writes docs/model-types.md
    uv run --no-project python experiments/model_types.py --check   exit 1 when the page is not what this file says

The labels are static: they describe what the lane's adapter creates, so an adapter that changes what it creates changes its label here.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import small_pass  # noqa: E402

DOC_PATH = os.path.join(HERE, "..", "docs", "model-types.md")
BUILT_IN, PLAIN = "built-in type", "plain table or collection"
COLUMN = "stored as"

_ARCADE = "https://docs.arcadedb.com/arcadedb/"
_ARANGO = "https://docs.arango.ai/arangodb/3.12/"
_SURREAL = "https://surrealdb.com/docs/"
_DEFINE = _SURREAL + "reference/query-language/statements/define/"
_HUMEM = "https://docs.humem.ai/humemdb/latest/data-models/#"
_SQLITE = "https://sqlite.org/"
_PG = "https://www.postgresql.org/docs/current/"

# (database, model) -> (built in, what the adapter creates, the vendor's page on it)
FACTS = {
    ("arcadedb", "table"): (False, "a document type with declared properties", _ARCADE + "concepts/schema"),
    ("arcadedb", "document"): (True, "a document type", _ARCADE + "concepts/schema"),
    ("arcadedb", "graph"): (True, "vertex and edge types", _ARCADE + "concepts/graphs"),
    ("arcadedb", "vector"): (True, "an `LSM_VECTOR` index", _ARCADE + "concepts/vector-search"),
    ("arcadedb", "text search"): (True, "a `FULL_TEXT` index", _ARCADE + "how-to/data-modeling/full-text-index"),
    ("arcadedb", "time series"): (True, "a `TIMESERIES` type", _ARCADE + "concepts/timeseries"),
    ("arcadedb", "key-value"): (
        False,
        "a document type with a unique index on the key",
        _ARCADE + "concepts/multi-model",
    ),
    ("arangodb", "table"): (False, "a document collection", _ARANGO + "concepts/data-structure/collections/"),
    ("arangodb", "document"): (True, "a document collection", _ARANGO + "concepts/data-models/"),
    ("arangodb", "graph"): (True, "document and edge collections", _ARANGO + "concepts/data-structure/collections/"),
    ("arangodb", "vector"): (
        True,
        "a vector index",
        _ARANGO + "indexes-and-search/indexing/working-with-indexes/vector-indexes/",
    ),
    ("arangodb", "text search"): (True, "an `arangosearch` view", _ARANGO + "indexes-and-search/arangosearch/"),
    ("arangodb", "time series"): (
        False,
        "a document collection per measurement",
        _ARANGO + "concepts/data-structure/collections/",
    ),
    ("arangodb", "key-value"): (False, "a document collection, keyed by `_key`", _ARANGO + "concepts/data-models/"),
    ("surrealdb", "table"): (False, "a table of records", _DEFINE + "table"),
    ("surrealdb", "document"): (True, "a table of records", _DEFINE + "table"),
    ("surrealdb", "graph"): (True, "`TYPE RELATION` tables", _DEFINE + "table"),
    ("surrealdb", "vector"): (True, "an `HNSW` index", _DEFINE + "indexes"),
    ("surrealdb", "text search"): (
        True,
        "a `FULLTEXT` index",
        _SURREAL + "learn/data-models/full-text-search/overview",
    ),
    ("surrealdb", "time series"): (
        False,
        "a schemaless table per measurement",
        _SURREAL + "learn/data-models/time-series/overview",
    ),
    ("surrealdb", "key-value"): (False, "a table read by record id", _DEFINE + "table"),
    ("humemdb", "table"): (True, "SQL tables", _HUMEM + "table"),
    ("humemdb", "document"): (False, "a `TEXT` column of JSON with expression indexes", _HUMEM + "document"),
    ("humemdb", "graph"): (
        True,
        "`CREATE NODE TABLE` and `CREATE REL TABLE`, or `CREATE PROPERTY GRAPH` over SQL tables (the LDBC SNB suites)",
        _HUMEM + "graph",
    ),
    ("humemdb", "vector"): (True, "`CREATE VECTOR INDEX` over a `BLOB` column", _HUMEM + "vector"),
    ("humemdb", "text search"): (True, "an FTS5 full-text index", _HUMEM + "text-search"),
    ("humemdb", "time series"): (False, "a plain table", _HUMEM + "time-series"),
    ("humemdb", "key-value"): (False, "a plain table with a text primary key", _HUMEM + "key-value"),
    ("sqlite", "table"): (True, "SQL tables", _SQLITE + "lang_createtable.html"),
    ("sqlite", "document"): (False, "a `TEXT` column of JSON with expression indexes", _SQLITE + "json1.html"),
    ("sqlite", "vector"): (True, "a `vec1` virtual table", _SQLITE + "vec1.html"),
    ("sqlite", "text search"): (True, "an FTS5 table", _SQLITE + "fts5.html"),
    ("sqlite", "time series"): (False, "a plain table", _SQLITE + "lang_createtable.html"),
    ("sqlite", "key-value"): (False, "a plain table with a text primary key", _SQLITE + "lang_createtable.html"),
    ("postgresql", "table"): (True, "SQL tables", _PG + "sql-createtable.html"),
    ("postgresql", "document"): (True, "a `jsonb` column", _PG + "datatype-json.html"),
    ("postgresql", "vector"): (
        True,
        "pgvector's `vector` type with an HNSW index",
        "https://github.com/pgvector/pgvector",
    ),
    ("duckdb", "table"): (True, "SQL tables", "https://duckdb.org/docs/current/sql/statements/create_table"),
    ("duckdb", "time series"): (False, "a plain table", "https://duckdb.org/docs/current/sql/statements/create_table"),
    ("mongodb", "document"): (True, "a document collection", "https://www.mongodb.com/docs/manual/core/document/"),
    ("neo4j", "graph"): (
        True,
        "nodes and relationships",
        "https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/",
    ),
    ("ladybugdb", "graph"): (
        True,
        "node and relationship tables",
        "https://docs.ladybugdb.com/cypher/data-definition/create-table/",
    ),
    ("qdrant", "vector"): (
        True,
        "a collection with an HNSW index",
        "https://qdrant.tech/documentation/manage-data/collections/",
    ),
    ("elasticsearch", "text search"): (
        True,
        "an inverted index on text fields",
        "https://www.elastic.co/docs/solutions/search/full-text",
    ),
    ("timescaledb", "time series"): (
        True,
        "a hypertable",
        "https://www.tigerdata.com/docs/learn/hypertables/understand-hypertables",
    ),
    ("redis", "key-value"): (
        True,
        "a hash per key, and one sorted set of the keys for range reads",
        "https://redis.io/docs/latest/develop/data-types/hashes/",
    ),
}

# lane of the roster -> the model its rows are about. The lifecycle lane has no model of its own: it holds flat records with fixed columns, so it is read as the table model.
LANE_MODEL = {
    "table": "table",
    "document": "document",
    "graph": "graph",
    "vector": "vector",
    "text_search": "text search",
    "time_series": "time series",
    "key_value": "key-value",
    "lifecycle": "table",
}

# The cross-model lane uses three models at once, so its label names them one by one: (record, graph, vector), each as (database, model) of FACTS or as its own fact.
# The record is a flat row with fixed columns, so it is read as the table model, as in the lifecycle lane.
_JOIN = (False, "a join on a plain edge table")
CROSS_MODEL = {
    # ArcadeDB keeps the record on a vertex type, not on the document type of the table lane (`CREATE VERTEX TYPE Paper`)
    "arcadedb": (
        (False, "a vertex type with declared properties", _ARCADE + "concepts/graphs"),
        ("arcadedb", "graph"),
        ("arcadedb", "vector"),
    ),
    "arangodb": (("arangodb", "table"), ("arangodb", "graph"), ("arangodb", "vector")),
    "surrealdb": (("surrealdb", "table"), ("surrealdb", "graph"), ("surrealdb", "vector")),
    "humemdb": (
        ("humemdb", "table"),
        (*_JOIN, _HUMEM + "graph"),
        ("humemdb", "vector"),
    ),
    "postgresql": (("postgresql", "table"), (*_JOIN, _PG + "sql-createtable.html"), ("postgresql", "vector")),
    # the reference stack: SQLite holds the record, Neo4j the graph, Qdrant the vector
    "composed_qdrant_neo4j_sqlite": (("sqlite", "table"), ("neo4j", "graph"), ("qdrant", "vector")),
}
PARTS = ("record", "graph", "vector")


def database_of(engine):
    """The database behind a registry name of the roster: `arcadedb_server_native` -> `arcadedb`, `pgvector` -> `postgresql`, `humemdb_server` -> `humemdb`."""
    if engine in CROSS_MODEL:
        return engine
    if engine == "pgvector":
        return "postgresql"
    for database in ("arcadedb", "surrealdb", "sqlite", "humemdb"):
        if engine.startswith(database):
            return database
    return engine


def facts(lane, engine):
    """[(part or None, built in, what, url)] of a database in a lane; a KeyError for a pair with no label."""
    database = database_of(engine)
    if lane != "cross_model":
        return [(None, *FACTS[(database, LANE_MODEL[lane])])]
    return [(part, *(FACTS[f] if len(f) == 2 else f)) for part, f in zip(PARTS, CROSS_MODEL[database])]


def label(lane, engine):
    """The words a row shows: `built-in` or `plain`, then what the adapter creates, so that neither word stands alone."""
    words = []
    for part, built, what, _ in facts(lane, engine):
        word = "built-in" if built else "plain"
        words.append(f"{part}, {word}: {what}" if part else f"{word}: {what}")
    return "; ".join(words)


HEAD = f"""# Built-in type or plain table

<!-- written by experiments/model_types.py; do not edit by hand -->

Every row of a results page of the next run says, in the column `{COLUMN}`, whether the database used a built-in type for the model or a plain table or collection ([the rule](https://github.com/humemai/mmdbbench/issues/788)). In an overview table, whose columns are the databases, it is the first row, `{COLUMN}`. Each cell starts with `built-in:` or `plain:` and then names what the adapter creates.

- **{BUILT_IN}**: the database documents a type, a collection, a table, or an index that is made for the model of the test, and the test's data and queries go through it.
- **{PLAIN}**: the data of the model sits in the database's general tables, collections, or documents, with general indexes. A general store that is also used for other models counts as plain, even where the vendor lists the model among its uses.

For the table model the built-in type is a relational table, so a document type or collection that holds rows counts as plain. The lifecycle lane has no model of its own: its records are flat rows, so it is read as the table model. The cross-model lane uses three models at once, so its label names the three parts one by one; its record is a flat row too, so it is read as the table model.

The label says how the data is stored. It says nothing about speed, and a plain table is not a defect.

| Lane | Database | {COLUMN} | Source |
|---|---|---|---|
"""


def render():
    lines = []
    for lane, engines in small_pass.ROSTER.items():
        seen = {}
        for engine, what in engines:
            name = what.replace(" (reference)", "").replace(" (reference stack)", "")
            seen.setdefault(database_of(engine), []).append((engine, name))
        for versions in seen.values():
            engine = versions[0][0]
            found = facts(lane, engine)
            links = " ".join(f"[{part or 'docs'}]({url})" for part, _, _, url in found)
            names = ", ".join(name for _, name in versions)
            lines.append(f"| {lane.replace('_', ' ')} | {names} | {label(lane, engine)} | {links} |")
    return HEAD + "\n".join(lines) + "\n"


def main(argv):
    text = render()
    if "--check" in argv:
        with open(DOC_PATH, encoding="utf-8") as fh:
            if fh.read() == text:
                return 0
        print(f"{DOC_PATH} is not what model_types.py says: run it without --check")
        return 1
    with open(DOC_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
