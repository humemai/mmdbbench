#!/usr/bin/env python3
"""The roster of the next small pass (humemai/mmdbbench#788, kit #794) as data, and what the code has for it.

    uv run --no-project --with numpy --with duckdb --with sqlean.py==3.54.1.0 --with humemdb==0.4.0 --with requests python -I experiments/small_pass.py table
    ... small_pass.py backends LANE        the comma list that a kit passes as `--backends` for LANE (every engine of the roster that has a class)
    ... small_pass.py cells                one line per lane x engine x version: its state, read from the registries of the lane kits and the adapter CI matrix

States of a cell of the roster:
  adapter+ci   the lane's registry has a class and `adapter_ci.py matrix` has a smoke job for it (the strict read-back, answers checked against the oracle)
  adapter      the lane's registry has a class, no smoke job names it
  missing      no class in the lane's registry: a kit that names it fails, so the kit leaves it out and the table says so
A class can still declare single cells `cannot express` (that is a declared outcome of a cell, shown on the page, read from the rows of the pass, never decided here).
"""

import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
LANE_DIRS = {
    "table": ("table_lanes", "table_engines"),
    "document": ("document_lanes", "document_engines"),
    "graph": ("graph_lanes", "graph_engines"),
    "key_value": ("key_value_lane", "key_value_engines"),
    "lifecycle": ("lifecycle_lane", "lifecycle_engines"),
    "text_search": ("text_search_lane", "text_search_engines"),
    "time_series": ("time_series_lane", "time_series_engines"),
    "cross_model": ("cross_model_lane", "cross_model_engines"),
    "vector": ("vector_lane", None),
}

# (engine name in the lane's registry, what it is). The four multi-model databases first (ArcadeDB in its four versions), then the references of the lane.
ARCADE = "ArcadeDB"
_STD = [
    ("arcadedb_embedded", f"{ARCADE} embedded JVM"),
    ("arcadedb_embedded_native", f"{ARCADE} embedded native"),
    ("arcadedb_server", f"{ARCADE} server JVM"),
    ("arcadedb_server_native", f"{ARCADE} server native"),
]
_KV_ARCADE = [
    ("arcadedb_jvm", f"{ARCADE} embedded JVM"),
    ("arcadedb", f"{ARCADE} embedded native"),
    ("arcadedb_server", f"{ARCADE} server JVM"),
    ("arcadedb_server_native", f"{ARCADE} server native"),
]
_VEC_ARCADE = [
    ("arcadedb_jvm", f"{ARCADE} embedded JVM"),
    ("arcadedb_native", f"{ARCADE} embedded native"),
    ("arcadedb_server", f"{ARCADE} server JVM"),
    ("arcadedb_server_native", f"{ARCADE} server native"),
]
ROSTER = {
    "table": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite", "SQLite (reference)"),
        ("postgresql", "PostgreSQL (reference)"),
        ("duckdb", "DuckDB (reference)"),
    ],
    "document": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite", "SQLite (reference)"),
        ("mongodb", "MongoDB (reference)"),
        ("postgresql", "PostgreSQL (reference)"),
    ],
    "graph": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("neo4j", "Neo4j (reference)"),
        ("ladybugdb", "LadybugDB (reference)"),
    ],
    "vector": _VEC_ARCADE
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite_vec1", "SQLite vec1 (reference)"),
        ("qdrant", "Qdrant (reference)"),
        ("pgvector", "PostgreSQL pgvector (reference)"),
    ],
    "text_search": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite", "SQLite FTS5 (reference)"),
        ("elasticsearch", "Elasticsearch (reference)"),
    ],
    "time_series": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite", "SQLite (reference)"),
        ("timescaledb", "TimescaleDB (reference)"),
    ],
    "key_value": _KV_ARCADE
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("sqlite", "SQLite (reference)"),
        ("redis", "Redis (reference)"),
    ],
    "cross_model": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("postgresql", "PostgreSQL with pgvector (reference)"),
        ("composed_qdrant_neo4j_sqlite", "Qdrant + Neo4j + SQLite (reference stack)"),
    ],
    "lifecycle": [
        ("arcadedb_embedded", f"{ARCADE} embedded JVM"),
        ("arcadedb_embedded_native", f"{ARCADE} embedded native"),
        ("arcadedb", f"{ARCADE} server JVM"),
        ("arcadedb_server_native", f"{ARCADE} server native"),
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_served", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("postgresql", "PostgreSQL (reference)"),
        ("sqlite", "SQLite (reference)"),
    ],
}
# what the lane CLI takes as `--backends` for an engine that the lane registry names differently from the roster (none today)
CLI_NAME = {}


def registry(lane):
    d, mod = LANE_DIRS[lane]
    for p in (HERE, os.path.join(HERE, d)):
        if p not in sys.path:
            sys.path.insert(0, p)
    if lane == "vector":
        return importlib.import_module("vector_lane.engines").ENGINES
    return importlib.import_module(mod).ENGINES


def ci_jobs():
    import adapter_ci

    out = {}
    for j in adapter_ci.build_matrix()[0]:
        out.setdefault(j["lane"], set()).update(j["backends"].split(","))
    return out


def cells():
    """[(lane, engine, what, state, klass)] for every lane x engine x version of the roster."""
    jobs = ci_jobs()
    rows = []
    for lane, engines in ROSTER.items():
        reg = registry(lane)
        for name, what in engines:
            cls = reg.get(name)
            if cls is None:
                rows.append((lane, name, what, "missing", ""))
                continue
            ci = name in jobs.get(lane, set())
            rows.append((lane, name, what, "adapter+ci" if ci else "adapter", getattr(cls, "klass", "")))
    return rows


def backends(lane):
    reg = registry(lane)
    return ",".join(CLI_NAME.get(n, n) for n, _ in ROSTER[lane] if n in reg)


def main(argv):
    if len(argv) >= 2 and argv[0] == "backends":
        print(backends(argv[1]))
        return 0
    rows = cells()
    if argv and argv[0] == "cells":
        for r in rows:
            print("\t".join(r))
        return 0
    print("| lane | engine name | what | state |")
    print("|---|---|---|---|")
    for lane, name, what, state, _ in rows:
        print(f"| {lane} | `{name}` | {what} | {state} |")
    missing = [r for r in rows if r[3] == "missing"]
    print(
        f"\n{len(rows)} cells of the roster, {len(missing)} without a class: "
        + ", ".join(f"{r[0]}/{r[1]}" for r in missing)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
