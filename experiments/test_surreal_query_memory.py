"""Every SurrealDB, served (surreal_common.query_memory_env) or embedded (surreal_common.set_embedded_query_memory), gives its queries half of the cell's memory budget."""

import glob
import os
import re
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


EMBEDDED = (
    "table_lanes/table_engine_surrealdb.py",
    "document_lanes/document_engine_surrealdb.py",
    "graph_lanes/graph_engine_surrealdb.py",
    "key_value_lane/key_value_engines.py",
    "time_series_lane/time_series_engines.py",
    "vector_lane/engines.py",
    "cross_model_lane/cross_model_engines.py",
    "lifecycle_lane/lifecycle_engines.py",
)


def test_every_open_of_the_embedded_store_sets_it():
    """The text-search class opens through the table class. The scripts of the earlier campaign in this folder's top level are outside, as for the server."""
    found = []
    for f in glob.glob(os.path.join(HERE, "*", "*.py")):
        p = os.path.relpath(f, HERE)
        if os.path.basename(p).startswith("test_") or p.startswith("durability_audit"):  # the audit times nothing
            continue
        src = open(f).read()
        n = len(
            re.findall(r"self\._(?:opened_)?url = (?:surreal_common\.with_sync\(|self\._url\()", src)
        )  # where a store path is made to be opened
        if n:
            found.append(p)
            assert src.count("surreal_common.set_embedded_query_memory(") == n, p
    assert sorted(found) == sorted(EMBEDDED)


def test_the_setting_reaches_the_embedded_core(tmp_path):
    """A budget of 32 MiB refuses a query that gathers 40 MB; one of 1 GiB answers it. One process each: the core reads the variable once."""
    pytest.importorskip("surrealdb_embedded")
    script = """
import sys
import surreal_common
from surrealdb import Surreal

surreal_common.set_embedded_query_memory(float(sys.argv[1]))
with Surreal("mem://") as db:
    db.use("t", "t")
    db.query("INSERT INTO t $docs RETURN NONE", {"docs": [{"id": i} for i in range(400)]}).execute()
    try:
        db.query("RETURN { LET $j = (SELECT string::repeat('x', 100000) AS s FROM t); RETURN array::len($j); };").execute()
        print("answered")
    except Exception as e:
        print(e)
"""

    def run(gb):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SURREAL_")}
        env["PYTHONPATH"] = HERE
        return subprocess.run(
            [sys.executable, "-c", script, str(gb)], env=env, capture_output=True, text=True, timeout=120, check=True
        ).stdout

    assert "memory threshold" in run(1 / 32)
    assert "answered" in run(1)


def test_the_test_job_installs_the_embedded_package_the_adapter_jobs_pin():
    """Without the package the test above skips. `adapter_ci.py` holds the pin."""
    pins = set(re.findall(r"surrealdb\[embedded\]==[0-9.]+[0-9]", open(os.path.join(HERE, "adapter_ci.py")).read()))
    assert len(pins) == 1, pins
    workflow = open(os.path.join(HERE, "..", ".github", "workflows", "test-experiments.yml")).read()
    assert f"--with '{pins.pop()}' " in workflow
