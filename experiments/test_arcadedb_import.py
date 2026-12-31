"""_arcadedb_import: one import path for the `arcadedb` (26.11.1+) and `arcadedb_embedded` (older) packages.

The harness must run on the wheels the images carry today (`arcadedb_embedded`) and on the new ones (`arcadedb`, `arcadedb-jvm`), so
the order (new first, old as the fallback), the failure when neither exists, the native/jvm answer and the version lookup are pinned here.
Run: python -m pytest -q test_arcadedb_import.py
"""

import importlib.metadata
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _arcadedb_import as AI  # noqa: E402
import time_limits  # noqa: E402


def _fake(name, **attrs):
    m = types.ModuleType(name)
    m.create_database = lambda *a, **k: None
    m.DatabaseFactory = object
    for k, v in attrs.items():
        setattr(m, k, v)
    m.jvm = types.ModuleType(name + ".jvm")
    return m


@pytest.fixture
def reset(monkeypatch):
    monkeypatch.setattr(AI, "_loaded", None)

    def install(**mods):
        for n in ("arcadedb", "arcadedb.jvm", "arcadedb_embedded", "arcadedb_embedded.jvm"):
            monkeypatch.setitem(sys.modules, n, None)  # None in sys.modules makes the import raise ImportError
        for n, m in mods.items():
            monkeypatch.setitem(sys.modules, n, m)
            monkeypatch.setitem(sys.modules, n + ".jvm", m.jvm)

    return install


@pytest.mark.parametrize("opener", ["create_database", "open_database"])
def test_native_first_open_uses_the_registered_heap(reset, monkeypatch, opener):
    seen = []
    native = _fake("arcadedb", __backend__="native")
    setattr(native, opener, lambda **kwargs: seen.append(AI.effective_native_args()))
    reset(arcadedb=native)
    monkeypatch.setattr(AI, "_isolate_created", False)
    monkeypatch.setenv(
        AI.NATIVE_ENV,
        "-Xmx512m -Xms64m -Dlog=keep -XX:MaximumHeapSizePercent=75 -XX:MaxRAM=2g -Xmx2g -Darcadedb.txWalFlush=0 "
        "-Xmn4g -XX:MaxNewSize=4g -XX:MaximumYoungGenerationSizePercent=60",
    )
    kwargs = {"heap_size": "1g", "jvm_args": "-Darcadedb.txWalFlush=1"}
    getattr(AI.load(), opener)(jvm_kwargs=kwargs)
    # The independent durability check must still be able to see a conflicting property.
    assert seen == [f"-Dlog=keep -Darcadedb.txWalFlush=0 -Xmx1g {time_limits.ARCADE_OPTS}"]


def test_native_without_a_registered_maximum_preserves_the_environment():
    args = "-Xmx512m -Xms64m -Dlog=keep"
    assert AI.apply_native(environ={AI.NATIVE_ENV: args}) == args


def test_native_cpu_audit_applies_the_same_heap_before_open(reset, monkeypatch, tmp_path):
    import audit_cell_cores as audit

    seen = []

    def create(*a, **k):
        seen.append(AI.effective_native_args())
        return types.SimpleNamespace(command=lambda *a: None, insert_many=lambda *a, **k: None)

    reset(arcadedb=_fake("arcadedb", __backend__="native", create_database=create))
    monkeypatch.setattr(AI, "_isolate_created", False)
    monkeypatch.setenv(AI.NATIVE_ENV, "-Xms64m -Xmx512m")
    monkeypatch.setattr(importlib.metadata, "version", lambda dist: "test")
    monkeypatch.setattr(sys, "path", list(sys.path))
    out = {}
    env = dict(out=out, sys=sys, here=str(tmp_path), threads=lambda: 1, load4=lambda fn: None, range=lambda n: ())
    exec(audit.SCOPE_PROBES["arcadedb-native"], env)
    assert seen == [f"-Xmx{audit.HEAP} {time_limits.ARCADE_OPTS}"]
    assert out["native_heap_args"] == [f"-Xmx{audit.HEAP}"]


def test_new_name_wins_when_both_exist(reset):
    new, old = _fake("arcadedb", __backend__="jvm"), _fake("arcadedb_embedded")
    reset(arcadedb=new, arcadedb_embedded=old)
    assert AI.load() is new and AI.module_name() == "arcadedb"


def test_falls_back_to_the_old_package(reset):
    old = _fake("arcadedb_embedded")
    reset(arcadedb_embedded=old)
    assert AI.load() is old and AI.module_name() == "arcadedb_embedded"
    assert AI.backend() == "jvm"  # the old package has no __backend__ and is always the JVM build
    assert AI.jvm_module() is old.jvm


def test_loaded_backend_reads_none_until_the_package_is_loaded(reset):
    native = _fake("arcadedb", __backend__="native")
    reset(arcadedb=native)
    assert AI.loaded_backend() is None  # nothing imported by this harness yet: an explicit None on the row
    AI.load()
    assert AI.loaded_backend() == "native"


def test_a_namespace_directory_called_arcadedb_is_not_the_engine(reset):
    empty = types.ModuleType("arcadedb")  # what an empty `arcadedb/` directory on sys.path imports as
    empty.jvm = types.ModuleType("arcadedb.jvm")
    old = _fake("arcadedb_embedded")
    reset(arcadedb_embedded=old)
    sys.modules["arcadedb"] = empty
    assert AI.load() is old


def test_neither_installed_says_what_to_install(reset):
    reset()
    with pytest.raises(ImportError, match="arcadedb-jvm"):
        AI.load()


@pytest.mark.parametrize("backend", ["native", "jvm"])
def test_backend_is_what_the_new_package_says_it_runs(reset, backend):
    reset(arcadedb=_fake("arcadedb", __backend__=backend, _DISTRIBUTION_BACKEND="jvm"))
    assert AI.backend() == backend


def test_dist_version_tries_the_new_names_first_and_keeps_the_old_failure(monkeypatch):
    have = {"arcadedb-jvm": "26.11.1.dev0"}

    def version(dist):
        if dist in have:
            return have[dist]
        raise importlib.metadata.PackageNotFoundError(dist)

    monkeypatch.setattr(importlib.metadata, "version", version)
    assert AI.dist_version() == "26.11.1.dev0"
    have.clear()
    have["arcadedb-embedded"] = "26.10.2"
    assert AI.dist_version() == "26.10.2"
    have.clear()
    with pytest.raises(
        importlib.metadata.PackageNotFoundError
    ):  # callers format it as "unknown (PackageNotFoundError)"
        AI.dist_version()
