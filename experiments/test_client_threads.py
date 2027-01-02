"""NumPy is imported before the client threads of an embedded database start: a package that imports it on first use takes a half imported NumPy from another
thread (`arcadedb` 26.12.1, "partially initialized module 'numpy' has no attribute 'asarray'"). And an embedded ArcadeDB row names the package installed."""

import importlib.metadata
import inspect
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "key_value_lane")]

import _arcadedb_import  # noqa: E402
import client_runner  # noqa: E402
import key_value_cells  # noqa: E402
import multi_client  # noqa: E402

PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import client_runner

class Session:
    def __init__(self):
        assert "numpy" in sys.modules, "a client thread started without NumPy"
    def op(self, x): return x
    def finish(self, a): return a
    def is_conflict(self, e): return False
    def close(self): pass

assert "numpy" not in sys.modules
client_runner.run((Session, {}), [(1,)], [(1,)], "threads", clients=2, run_s=0.05)
"""


def test_the_client_threads_start_with_numpy_imported():
    pytest.importorskip("numpy")
    got = subprocess.run([sys.executable, "-c", PROBE, HERE], capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr


@pytest.mark.parametrize("function", [client_runner.run, key_value_cells.run_clients, multi_client])
def test_every_runner_of_client_threads_imports_numpy_first(function):
    source = inspect.getsource(function)
    start = "ThreadPoolExecutor(max_workers=clients)" if function is multi_client else "threading.Thread("
    assert 0 <= source.find("import_numpy()") < source.find(start)


@pytest.mark.parametrize("installed", ["arcadedb", "arcadedb-jvm"])
def test_the_label_names_the_installed_package(monkeypatch, installed):
    def version(dist):
        if dist != installed:
            raise importlib.metadata.PackageNotFoundError(dist)
        return "26.12.1.post1"

    monkeypatch.setattr(importlib.metadata, "version", version)
    assert _arcadedb_import.dist_label() == f"{installed} 26.12.1.post1"


def test_no_engine_writes_a_package_name_into_its_version_by_hand():
    for name in (
        "graph_lanes/graph_engine_arcadedb.py",
        "time_series_lane/time_series_engines.py",
        "arcadedb_embedded.py",
        "table_lanes/openalex/oa_engines.py",
    ):
        with open(os.path.join(HERE, name)) as fh:
            source = fh.read()
        assert "self.ai.dist_label()" in source and "self.ai.dist_version()}" not in source, name
        assert '"arcadedb " + self.ai' not in source, name
