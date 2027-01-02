#!/usr/bin/env python3
"""The roster of the next small pass (humemai/mmdbbench#788, kit #794) as data, and what the code has for it.

    uv run --no-project --with numpy==2.6.0 --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with humemdb==0.12.0 --with requests==2.34.2 python -I experiments/small_pass.py table
    ... small_pass.py backends LANE        the comma list that a kit passes as `--backends` for LANE (every engine of the roster that has a class)
    ... small_pass.py cells                one line per lane x engine x version: its state, read from the registries of the lane kits and the adapter CI matrix
    ... small_pass.py preflight LANE BACKENDS   exit 1 and one line per problem when an engine of the comma list has no class, reports itself unavailable (a client package that its import needs), lacks a wheel of its
                                           `EXTRA_DEPS`, or has its image missing; run it in the lane's own environment (`run_ab.sh` OUT=preflight) before the first load
    ... small_pass.py ready LANE BACKENDS       the comma list of the engines that have no problem (a smoke on a laptop runs these); the others are named on stderr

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
# the one exception to "every multi-model database on every model" (docs/decisions.md, 2026-12-26): {lane: (database, versions, reason)}. The page shows the lane's cells of the two
# versions of its main tables as `not measured`, with the reason under each table.
NOT_MEASURED_WORD = "not measured"
NOT_MEASURED = {
    "table": (
        ARCADE,
        _STD,
        "ArcadeDB is not measured on the table tests. Its SQL is used here for documents. It has no join between two tables that were not linked in "
        "advance, so 2 of the 22 TPC-H queries run as published and the other 20 would need links stored at load time and a rewrite by hand. The "
        "benchmark therefore shows no table result for ArcadeDB.",
    )
}
ROSTER = {
    "table": [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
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
        ("humemdb_server", "HumemDB server"),
        ("sqlite", "SQLite (reference)"),
        ("mongodb", "MongoDB (reference)"),
        ("postgresql", "PostgreSQL (reference)"),
    ],
    "graph": _STD
    # the second arm of the Graph Analytical View: every ArcadeDB build again without the view, for the analytics reads of the graph, LSQB, and SNB BI suites (#1346).
    # Writes have no such arm (the view does not follow them), and neither has SNB Interactive, whose root builds no view.
    + [
        ("arcadedb_embedded_nogav", f"{ARCADE} embedded JVM, no analytical view"),
        ("arcadedb_embedded_native_nogav", f"{ARCADE} embedded native, no analytical view"),
        ("arcadedb_server_nogav", f"{ARCADE} server JVM, no analytical view"),
        ("arcadedb_server_native_nogav", f"{ARCADE} server native, no analytical view"),
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
        ("neo4j", "Neo4j (reference)"),
        ("ladybugdb", "LadybugDB (reference)"),
    ],
    "vector": _VEC_ARCADE
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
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
        ("humemdb_server", "HumemDB server"),
        ("sqlite", "SQLite FTS5 (reference)"),
        ("elasticsearch", "Elasticsearch (reference)"),
    ],
    "time_series": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
        ("sqlite", "SQLite (reference)"),
        ("duckdb", "DuckDB (reference)"),
        ("timescaledb", "TimescaleDB (reference)"),
    ],
    "key_value": _KV_ARCADE
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
        ("sqlite", "SQLite (reference)"),
        ("redis", "Redis (reference)"),
    ],
    "cross_model": _STD
    + [
        ("arangodb", "ArangoDB server"),
        ("surrealdb_embedded", "SurrealDB embedded"),
        ("surrealdb_server", "SurrealDB server"),
        ("humemdb", "HumemDB embedded"),
        ("humemdb_server", "HumemDB server"),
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
        ("humemdb_server", "HumemDB server"),
        ("postgresql", "PostgreSQL (reference)"),
        ("sqlite", "SQLite (reference)"),
    ],
}
# Engines that joined the roster after the kit of run 26.12.1 (small-pass-20261227) was sealed (#1102, #1346): that run has no cell of theirs, the next one does.
AFTER_SEAL = (
    "humemdb_server",
    "arcadedb_embedded_native_nogav",
    "arcadedb_server_nogav",
    "arcadedb_server_native_nogav",
)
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


# The arm that runs on the native ArcadeDB wheel (`arcadedb`), which cannot share an environment with the JVM wheel (`arcadedb-jvm`, the same import name): it is loaded in the native environment (#815,
# the kit's `native-data` label). The key-value wrapper picks its wheel through KV_ARCADE_PACKAGE, so its default list holds both arms.
NATIVE_ARM = {"vector": "arcadedb_native", "key_value": None}


def driver_backends(lane):
    """The engines of the roster that the lane's `run_ab.sh` runs in its own (driver) environment: `backends(lane)` without the native embedded arm (with and without the view). This is the default list of every lane's `run_ab.sh`
    (test_lane_env_deps.py compares them), so a roster engine and the packages it needs cannot drift apart."""
    out = NATIVE_ARM.get(lane, "arcadedb_embedded_native")
    return ",".join(b for b in backends(lane).split(",") if b not in (out, f"{out}_nogav"))


WHEELS = (
    "arcadedb",
    "arcadedb-jvm",
)  # one import name: an environment holds one of them, the other arm runs in an environment of its own


def _installed(name):
    from importlib import metadata

    try:
        metadata.version(name)
        return True
    except metadata.PackageNotFoundError:
        return False


def problems(lane, names, either_wheel=False):
    """{engine: [problem, ...]} for the engines of `names` that cannot start in this environment (see `preflight` above). `either_wheel`: an ArcadeDB wheel is not a problem
    when the other wheel is installed (a list that names both embedded arms, as the key-value default does); `ready` is strict, so a smoke runs only the arm this environment has."""
    import re
    import subprocess
    from importlib import metadata

    reg = registry(lane)
    images = {}
    out = {}
    for b in names:
        cls = reg.get(b)
        if cls is None:
            out[b] = ["no class in the registry of the lane"]
            continue
        found = []
        reason = getattr(cls, "unavailable_reason", None)
        if callable(reason) and reason():
            found.append(str(reason()))
        for dep in getattr(cls, "EXTRA_DEPS", []):
            name = re.split(r"[=<>\[ ;]", dep)[0]
            try:
                metadata.version(name)
            except metadata.PackageNotFoundError:
                if either_wheel and name in WHEELS and any(_installed(w) for w in WHEELS):
                    continue
                found.append(f"package {name} is not installed")
        image = getattr(cls, "IMAGE", "")
        if image and isinstance(image, str):
            if image not in images:
                try:
                    images[image] = (
                        subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode == 0
                    )
                except OSError:
                    images[image] = (
                        False  # no docker executable: each engine with an image is a problem, the others are still checked
                    )
            if not images[image]:
                found.append(f"image {image} is missing or docker is not usable")
        if found:
            out[b] = found
    return out


def main(argv):
    if len(argv) == 3 and argv[0] in ("preflight", "ready"):
        names = [n for n in argv[2].split(",") if n]
        bad = problems(argv[1], names, either_wheel=argv[0] == "preflight")
        for b, found in bad.items():
            print(f"{argv[1]}/{b}: " + "; ".join(found), file=sys.stderr)
        if argv[0] == "ready":
            print(",".join(n for n in names if n not in bad))
            return 0
        print(f"preflight {argv[1]}: {len(names) - len(bad)} of {len(names)} engines ready")
        return 1 if bad else 0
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
