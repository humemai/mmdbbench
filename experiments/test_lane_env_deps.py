"""Every lane's `run_ab.sh` environment names the client packages of the engines the lane runs (humemai/mmdbbench issue of the text-load `psycopg` failure).

A claim starts `bash ./run_ab.sh` in `uv run --no-project --with ...`, which has only the packages in that `cli()` line. The text-search lane named `duckdb` only, and its PostgreSQL
engine failed at open with `ModuleNotFoundError: No module named 'psycopg'` after SQLite and DuckDB had loaded. For each lane this test reads the `cli()` line and the default engine
list (`*_BACKENDS`), and checks that every third-party module that an engine class of the registry imports (its own source and its base classes', function-level imports included) is declared.
It reads source only: no Docker, no engine, no client package needed.
"""
import ast
import inspect
import re
import shlex
import sys
import textwrap
from pathlib import Path

import pytest

import adapter_ci

HERE = Path(__file__).resolve().parent
STDLIB = set(sys.stdlib_module_names)
LOCAL = {f.stem for f in HERE.rglob("*.py")} | {d.name for d in HERE.iterdir() if d.is_dir()}
DIST = {"arango": "python-arango", "qdrant_client": "qdrant-client"}      # import name -> package, where they differ
IMPLIED = {"python-arango": {"requests"}}      # a package that installs another one the engines import

# Lanes whose default engine list names engines whose clients the `cli()` line does not declare yet. A claim of such a lane that runs one of them (REAL=...) fails the way the text lane did.
# The set per lane can only shrink: the test fails when an entry is no longer missing, so declare the package in run_ab.sh and delete it here.
PENDING = {
    "key_value": {"arango", "crate", "psycopg", "pymongo"},
    "time_series": {"arango", "crate", "numpy", "pymongo", "redis", "requests", "surrealdb"},
    "cross_model": {"arango", "ladybug", "neo4j", "psycopg", "pyarrow", "pymongo", "requests", "surrealdb"},
    "graph": {"arango", "ladybug", "neo4j", "psycopg", "pymongo", "requests", "surrealdb"},
    "lifecycle": {"arango", "chromadb", "crate", "ladybug", "lancedb", "neo4j", "psycopg", "pyarrow", "pymongo", "qdrant_client", "redis", "requests", "surrealdb"},
}


def lane_ids():
    return [k for k, v in adapter_ci.LANES.items() if v["cli"]]


def declared(script):
    line = re.search(r"^cli\(\) \{ uv run (.*?) python ", script, re.M).group(1)
    toks = shlex.split(line)
    have = {re.split(r"[=<>\[]", toks[i + 1])[0].lower().replace("_", "-") for i, t in enumerate(toks[:-1]) if t == "--with"}
    return have.union(*(IMPLIED.get(h, set()) for h in have))


def imported(cls):
    """Third-party top-level modules imported in the source of the class and of its bases."""
    found = set()
    for c in cls.__mro__:
        if c is object:
            continue
        try:
            tree = ast.parse(textwrap.dedent(inspect.getsource(c)))
        except (OSError, TypeError):
            continue
        for n in ast.walk(tree):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module else []
            found |= {x.split(".")[0] for x in names}
    return {m for m in found if m not in STDLIB and m not in LOCAL}


def missing(lane):
    cfg = adapter_ci.LANES[lane]
    script = (HERE / cfg["dir"] / "run_ab.sh").read_text(encoding="utf-8")
    have = declared(script)
    backends = re.search(r"^BACKENDS=\$\{\w+:-([^}]+)\}", script, re.M).group(1).split(",")
    engines = adapter_ci.registry(lane)
    need = {m for b in backends if b in engines for m in imported(engines[b])}
    return {m for m in need if DIST.get(m, m).replace("_", "-").lower() not in have}


@pytest.mark.parametrize("lane", lane_ids())
def test_run_ab_declares_the_clients_of_its_default_engines(lane):
    assert missing(lane) == PENDING.get(lane, set()), f"{lane}: run_ab.sh cli() lacks --with for these modules (or PENDING lists one that is declared now)"
