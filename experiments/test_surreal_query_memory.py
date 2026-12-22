"""Every served SurrealDB gives its queries half of the cell's memory budget (surreal_common.query_memory_env), and no class starts a server without it."""

import os
import subprocess
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("", "table_lanes", "document_lanes"):
    sys.path.insert(0, os.path.join(HERE, d))

import surreal_common  # noqa: E402

STARTS = (
    "table_lanes/table_engine_surrealdb.py",
    "document_lanes/document_engine_surrealdb.py",
    "key_value_lane/key_value_engines.py",
    "lifecycle_lane/lifecycle_engines.py",
    "vector_lane/engines.py",
)


def test_half_of_the_budget():
    assert surreal_common.query_memory_env(24) == {"SURREAL_MEMORY_LIMIT": "12288MiB"}
    assert surreal_common.query_memory_args(1.5) == ["-e", "SURREAL_MEMORY_LIMIT=768MiB"]


def test_every_start_of_a_server_passes_it():
    found = []
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in ("durability_audit", "__pycache__", "results", "runs")]
        for f in files:
            p = os.path.relpath(os.path.join(root, f), HERE)
            if not f.endswith(".py") or f.startswith("test_") or p == "audit_cell_cores.py":  # the audit times nothing
                continue
            src = open(os.path.join(root, f)).read()
            n = src.count('"--no-banner"')
            if n:
                found.append(p)
                assert src.count("surreal_common.query_memory_") == n, p
    assert sorted(found) == sorted(STARTS)


@pytest.mark.parametrize("lane", ["table", "document"])
def test_the_start_of_the_server_has_it_before_the_image(lane, monkeypatch):
    if lane == "table":
        import table_engines  # noqa: F401 - the registry first: table_engine_surrealdb imports it and it imports table_engine_surrealdb back (a circular import when this file runs alone)
        import table_engine_surrealdb as m

        cls, image = m.SurrealEngine, m.SURREAL_IMAGE
    else:
        import document_engine_surrealdb as m

        cls, image = m.DocSurreal, m.IMAGE
    seen = []

    def run(args, **kw):
        seen.append(list(args))
        return types.SimpleNamespace(returncode=1, stdout="", stderr="stop here")

    monkeypatch.setattr(subprocess, "run", run)
    eng = types.SimpleNamespace(cpus="0-1", mem_gb=24, durability="bounded", SYNC_OPTION=cls.SYNC_OPTION, cname=None)
    with pytest.raises(RuntimeError, match="stop here"):
        cls._start(eng, "vol")
    args = seen[-1]
    assert args.index("SURREAL_MEMORY_LIMIT=12288MiB") < args.index(image)
