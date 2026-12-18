"""The analytics options of the graph roster (humemai/mmdbbench#272): per engine, the structure that changes graph analytics, its arms, and what it needs.

Some engines build an analytics structure (a columnar or compressed view of the graph) and the result of an analytics query depends on whether it exists. The
lane therefore runs an engine that has such an option in two arms, `on` and `off`, as separate cells of the same engine, and prints the arm on the row
(`analytics_option`). An engine without an option has one arm, `default`. This file is the registration of that: what each engine's option is, and the five
things that decide whether the arms are fair (the registration of #272, point 2): how it is created, what it is by default, what keeping it current costs,
what memory it takes and whether the property columns are part of it.

A field that nobody has read from the vendor's documentation at the pinned version says `not read yet`, and the engine's row is not part of the registration
(PREREG section 3) until its adapter pull request has filled every field and cited the page it read. A field that the harness measures says what is measured and where it is written on the row. Nothing here is a result.
"""

ARMS_WITH_OPTION = ("on", "off")
ARM_DEFAULT = ("default",)
FIELDS = ("creation", "default", "keep_current", "memory", "property_columns")
NOT_READ = "not read yet"
NOT_MEASURED = "not measured yet"

# engine key (the registry keys of `graph_engines`) -> {"option": name or None, "arms": tuple, FIELDS..., "source": where the words come from}
OPTIONS = {
    "sqlite": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "none: tables and the indexes of `graph_engines.index_plan`",
        "default": "the row store of the engine",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": "this kit: a reference engine on plain tables, no graph option",
    },
    "duckdb": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "none: tables and the indexes of `graph_engines.index_plan`",
        "default": "the engine's own storage",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": "this kit: a reference engine on plain tables, no graph option; the DuckPGQ arm of the same engine is the roster row `duckdb_duckpgq`",
    },
    "humemdb": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "`CREATE NODE TABLE` and `CREATE REL TABLE`, HumemDB's own graph statements; it makes its traversal indexes from the schema (the SQL form `humemdb_sql` of 26.12 used the five plain tables and the indexes of `graph_engines.index_plan`)",
        "default": "the row store of the engine (SQLite storage)",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": 'read 2026-12-09: github.com/humemai/humemdb docs/mapping.md ("Tables as a graph": the mapping, the inferred mapping, `CREATE PROPERTY GRAPH`; no analytics structure) and docs/components.md; the SQL cells of this class run on tables like the SQLite reference',
    },
    "arcadedb_embedded": {
        "option": "Graph Analytical View",
        "arms": ARMS_WITH_OPTION,
        "creation": "`CREATE GRAPH ANALYTICAL VIEW <name> VERTEX TYPES (...) EDGE TYPES (...) PROPERTIES (...) EDGE PROPERTIES (...) UPDATE MODE OFF`; the engine reports READY when built",
        "default": "no view exists until the statement runs; the planner uses a view only when it covers every vertex and edge type a query reads",
        "keep_current": f"the 26.12 arm ran `UPDATE MODE OFF` (the view is not updated by writes); the cost under the other update modes: {NOT_MEASURED}",
        "memory": f"{NOT_MEASURED}; the build time is priced on the row as `gav_build_s`",
        "property_columns": "yes: the `PROPERTIES` and `EDGE PROPERTIES` clauses name the columns that are part of the view",
        "source": "experiments/l2_graph.py (`_gav_ddl`, `GAV_PROPERTIES`) and PAGE-SPEC section on the ablation (the harness that measured the 26.12 arms)",
    },
    "arcadedb_server": {
        "option": "Graph Analytical View",
        "arms": ARMS_WITH_OPTION,
        "creation": "as arcadedb_embedded, through the server's SQL endpoint",
        "default": "as arcadedb_embedded",
        "keep_current": "as arcadedb_embedded",
        "memory": "as arcadedb_embedded, in the server's heap",
        "property_columns": "as arcadedb_embedded",
        "source": "experiments/l2_graph.py (`ArcadeGraphServer`)",
    },
    "duckdb_duckpgq": {
        "option": "none documented: `CREATE PROPERTY GRAPH` defines a graph over existing tables",
        "arms": ARM_DEFAULT,
        "creation": "`CREATE PROPERTY GRAPH g VERTEX TABLES (...) EDGE TABLES (... SOURCE KEY (...) REFERENCES ... DESTINATION KEY (...) REFERENCES ...)`; it verifies that every edge key references an existing vertex row",
        "default": "no property graph exists until the statement runs; the `MATCH` is translated to joins at query time",
        "keep_current": "the edge-key check does not cover later changes (rows modified afterwards are not re-checked); whether any CSR structure is stored or rebuilt is not documented on the pages read (the extension page lists `create_csr_edge` and `create_csr_vertex` with no description)",
        "memory": f"not documented on the pages read; {NOT_MEASURED}",
        "property_columns": "not stated: the documented example defines the vertex and edge tables by name, without a column list",
        "source": "read 2026-12-08: github.com/cwida/duckpgq-extension (README: grammar through DuckDB's `GrammarExtension` API, the edge-key check, the query-time translation) and duckdb.org/community_extensions/extensions/duckpgq.html (the function list)",
    },
    "ladybugdb": {
        "option": "projected graph of the `algo` extension (`CALL PROJECT_GRAPH(...)`); the kit's cells are Cypher queries on the tables and use none",
        "arms": ARM_DEFAULT,
        "creation": "`CALL PROJECT_GRAPH('Graph', ['Person'], ['KNOWS'])`, naming node tables and relationship tables, with optional filter predicates; it is bound to one connection",
        "default": "no projected graph exists; the storage is columnar with compressed-sparse-row adjacency lists and join indices whether or not one is created",
        "keep_current": f"a projected graph is evaluated only when an algorithm is executed, so it reads the current data (the page implies it, it does not state it); {NOT_MEASURED}",
        "memory": "the engine does not materialize a projected graph in memory: the data is scanned from disk on the fly; what the algorithms themselves take is not stated",
        "property_columns": "not stated: filter predicates may name properties, the page does not say whether properties are carried in the projection",
        "source": "read 2026-12-08: docs.ladybugdb.com/extensions/algo (projected graphs) and docs.ladybugdb.com (columnar disk-based storage, CSR adjacency lists and join indices)",
    },
    "memgraph": {
        "option": "the storage mode (`IN_MEMORY_TRANSACTIONAL`, `IN_MEMORY_ANALYTICAL`, `ON_DISK_TRANSACTIONAL`) changes transaction handling, not the graph's layout; the `project()` subgraph of the query modules is built per query and the kit's cells are Cypher queries that use none",
        "arms": ARM_DEFAULT,
        "creation": "none to create; the mode is switched by `STORAGE MODE IN_MEMORY_ANALYTICAL;` at run time or by the `--storage-mode` start flag; switching to or from the on-disk mode needs an empty database",
        "default": '`IN_MEMORY_TRANSACTIONAL`: "By default, an empty instance will start using in-memory transactional storage mode"; the kit runs the default, which keeps the class `bounded` and `strict` meaningful',
        "keep_current": "not applicable: the mode is not a structure that goes stale; the analytical mode drops the deltas, the WAL and the periodic snapshots, so it has no atomicity rollback, no consistency guarantee and weaker isolation, which is why it is not an arm of a lane that checks durability and answers",
        "memory": 'the transactional mode keeps a delta object of 56 bytes (the page\'s figure per delta object; one write can create several, and a property delta also keeps the old value) until commit or garbage collection; the analytical mode creates none (the page: "up to 6 times faster import and less memory consumption")',
        "property_columns": 'not applicable for the mode; a `project()` subgraph is made from the paths a `MATCH` returns, "never written to the database" (the page), so nothing is kept to be current',
        "source": 'read 2026-12-08: memgraph.com/docs/advanced-algorithms/run-algorithms (`project()`: `MATCH p=... WITH project(p) AS subgraph CALL module.procedure(subgraph, ...)`, built inline, used only when passed to a procedure; otherwise "the query module will be executed on the whole graph") and memgraph.com/docs/fundamentals/storage-memory-usage (storage modes, the switch statement, the default, the ACID differences); the page is the current documentation, the pinned server is 3.14.0 (COMPARATORS.md). Decided here: a mode that gives up ACID is not an analytics option in the sense of #272, so one arm',
    },
    "neo4j": {
        "option": "the in-memory graph projection of the Graph Data Science (GDS) plugin (`CALL gds.graph.project(...)`); GDS is a plugin, not part of the database, and the kit's cells are Cypher queries on the stored graph and use none",
        "arms": ARM_DEFAULT,
        "creation": "`CALL gds.graph.project(graphName, nodeProjection, relationshipProjection, configuration)` for a native projection (a Cypher projection is the other form), kept in the graph catalog under a name; the plugin is bundled in the server distribution (`products/neo4j-graph-data-science-[version].jar`, copied to `plugins`, with `dbms.security.procedures.unrestricted=gds.*`, and `gds.*` added to `dbms.security.procedures.allowlist` when the server sets an allowlist) and for Docker is loaded with `NEO4J_PLUGINS='[\"graph-data-science\"]'`",
        "default": "no projection exists until the procedure runs, and the pinned image (`2026.10.2-community`) is a plain database: GDS `2026.10` matches Neo4j `2026.10.0` in the compatibility table; the manual says nothing about the stored graph without one",
        "keep_current": 'the manual names no refresh: a projected graph lives in memory "until the graph is dropped, the database from which it was projected is stopped or dropped, or the DBMS is stopped", and its updates are algorithm `mutate` results and catalog operations; whether a later change to the stored graph reaches an existing projection is not stated, so the kit treats it as a copy taken at projection time; the cost of projecting is returned as `projectMillis` by the procedure and is not measured by the kit yet',
        "memory": '"The graph algorithms library operates completely on the heap": the projection holds node ids, relationships (pairs of node ids, twice when `UNDIRECTED`) and property weights as doubles on the heap, so a server that projects needs a much larger heap than for transactional work (the page recommends about 90 percent of the main memory for purely analytical use); `gds.graph.project.estimate` returns `bytesMin` and `bytesMax` before the run; for a native projection the minimum page cache is roughly `8KB * 100 * readConcurrency` (the manual gives no such figure for a Cypher projection)',
        "property_columns": "yes, chosen: `nodeProperties` and `relationshipProperties` of the configuration name the properties loaded into the projection, and only the supported types load (node properties: 64-bit integers, 64-bit floats and lists of them; relationship properties: numeric scalars only, a list value is rejected; a property of another type is not projected); Community Edition of GDS limits the concurrency to 4 CPU cores",
        "source": "read 2026-12-09 from the manual's source, github.com/neo4j/graph-data-science (`doc/modules/ROOT/pages/`, the `master` branch on that day): `management-ops/graph-creation/graph-project.adoc` (syntax, configuration, lifecycle), `management-ops/graph-creation/index.adoc` (supported property types), `management-ops/index.adoc` (updates), `common-usage/memory-estimation.adoc`, `installation/System-requirements.adoc` (heap, page cache, concurrency), `installation/neo4j-server.adoc`, `installation/installation-docker.adoc`, `installation/supported-neo4j-versions.adoc`, `partials/introduction/enterprise-features.adoc` (editions)",
    },
    "arangodb": {
        "option": "none in the pinned 3.12 server: the Pregel graph processing system was removed in 3.12",
        "arms": ARM_DEFAULT,
        "creation": "not applicable: there is no analytics structure to create; the kit creates persistent indexes (`graph_engine_arangodb.index_plan`)",
        "default": "AQL graph traversals and path finding on the collections and the automatic edge index",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": 'read 2026-12-08: docs.arango.ai/arangodb/3.12/data-science/pregel/ ("no longer supported from v3.12 onward"; "AQL graph traversals and path finding algorithms are unaffected"; the page names no graph analytics engine); the pinned image is 3.12.14 (COMPARATORS.md)',
    },
    "postgresql_age": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "not applicable: there is no analytics structure to create; the kit creates the btree indexes of `graph_engine_postgresql_age.index_plan` on the label tables",
        "default": "the label tables (vertices `id, properties`; edges add `start_id, end_id`) read by `cypher()` through the PostgreSQL planner, with the primary key and edge-end btree indexes AGE creates",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": 'read 2026-12-08: age.apache.org/age-manual/master/intro/overview.html ("single storage that can handle both relational and graph model data"; no in-memory projection, materialized graph view or analytics structure is named); pinned AGE 1.8.0 (COMPARATORS.md)',
    },
    "surrealdb": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "not applicable: there is no analytics structure to create; the kit creates the indexes of `graph_engine_surrealdb.index_plan` on the RELATION tables",
        "default": "RELATION tables (graph edges are records) traversed with the arrows `->` and `<-` and the recursive path syntax, on the engine's own graph pointers",
        "keep_current": "not applicable",
        "memory": "not applicable",
        "property_columns": "not applicable",
        "source": 'read 2026-12-08: surrealdb.com/docs/surrealql/statements/relate ("edge tables behave like normal tables": updating, schema, indexes; no materialized graph view named) and surrealdb.com/docs/surrealql/datamodel/idioms (recursive paths, `+shortest`); the pages are the current documentation, the pinned server is v3.2.6 (COMPARATORS.md)',
    },
    "mongodb": {
        "option": None,
        "arms": ARM_DEFAULT,
        "creation": "not applicable: the page of `$graphLookup` names no materialized graph view or in-memory projection; the kit creates the indexes of `graph_engine_mongodb.index_plan` on the edge collections",
        "default": "an edge is a document of its own, walked by `$graphLookup` (`connectFromField` `dst`, `connectToField` `src`) and joined by `$lookup`; the page does not say whether `$graphLookup` uses an index",
        "keep_current": "not applicable",
        "memory": "not applicable as an option; a `$graphLookup` stage over 100 MB writes temporary files to disk, and returns an error when `allowDiskUse` is false; the adapter passes `allowDiskUse=True`, so it spills",
        "property_columns": "not applicable",
        "source": "read 2026-12-08: mongodb.com/docs/manual/reference/operator/aggregation/graphLookup/ (the memory rule, `maxDepth`, no mention of a graph view or projection; precomputing a graph would be the kit's own `$merge` or `$out`); the page is the current documentation, the pinned server is 9.0.8 (COMPARATORS.md)",
    },
}


def problems():
    """Every engine of the registry has an entry with an option name, its arms and the five fields; an engine with two arms names both."""
    out = []
    for k, o in OPTIONS.items():
        for f in ("option", "arms", "source") + FIELDS:
            if f not in o or (f != "option" and not o[f]):
                out.append(f"{k}: no {f}")
        if o.get("arms") not in (ARMS_WITH_OPTION, ARM_DEFAULT) and o.get("arms") != ("default",):
            out.append(f"{k}: arms {o.get('arms')!r}")
    return out


def arm_row(engine, arm=None):
    """What a row says about the option: `{"option", "arm"}`. An engine with two arms must be given the one it runs."""
    o = OPTIONS[engine]
    arms = o["arms"]
    if arm is None:
        arm = arms[0]
    if arm not in arms:
        raise ValueError(f"{engine} has the arms {arms}, not {arm!r}")
    return {"option": o["option"], "arm": arm}


def registered(o):
    """An engine's row is registered when no field and no source says `not read yet`."""
    return not any(NOT_READ in str(o[f]) for f in ("option", "source") + FIELDS)


def pending():
    """The engines whose row is not registered yet: their adapter pull request fills it before the engine's first timed row."""
    return [k for k, o in OPTIONS.items() if not registered(o)]


def markdown():
    """The registration table of PREREG-graph-lanes.md section 3 (generated, so the file and the code cannot differ): the registered rows only."""
    lines = [
        "| engine | option | arms | creation | default | keeping it current | memory | property columns |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for k, o in OPTIONS.items():
        if not registered(o):
            continue
        lines.append(
            f"| {k} | {o['option'] or 'none'} | {', '.join(o['arms'])} | " + " | ".join(o[f] for f in FIELDS) + " |"
        )
    return "\n".join(lines)
