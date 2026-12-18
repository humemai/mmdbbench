"""Every DuckDB cell is told the cores of its cell (FAIRNESS F6, issue #754): `threads` in the connect config equals the size of the affinity mask,
and the run disclosure records it. DuckDB sizes its pool from the host, not from the cpuset. A fake `duckdb` module stands in, so the test needs no package."""

import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("", "table_lanes", "key_value_lane", "time_series_lane", "text_search_lane", "lifecycle_lane"):
    p = os.path.join(HERE, sub) if sub else HERE
    if p not in sys.path:
        sys.path.insert(0, p)

import hostjob  # noqa: E402
import key_value_engines as ke  # noqa: E402
import table_engines as tl  # noqa: E402


class FakeCx:
    def __init__(self, config):
        self.config = config

    def execute(self, sql, *a):
        threads = str(self.config.get("threads", 20))  # 20: the host's count, what DuckDB uses when not told
        return types.SimpleNamespace(fetchone=lambda: (threads if "current_setting('threads')" in sql else 0,))

    def close(self):
        pass


@pytest.fixture
def fake_duckdb(monkeypatch):
    calls = []

    def connect(path=":memory:", read_only=False, config=None):
        calls.append(dict(config or {}))
        return FakeCx(config or {})

    mod = types.SimpleNamespace(connect=connect, __version__="0", TransactionException=Exception)
    monkeypatch.setitem(sys.modules, "duckdb", mod)
    return calls


@pytest.mark.parametrize("cores", [{0, 1}, {0, 1, 2, 3, 4, 5}, {7}])
def test_cell_cores_is_the_affinity_count_not_the_host_count(monkeypatch, cores):
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: cores)
    monkeypatch.setattr(os, "cpu_count", lambda: 20)
    assert hostjob.cell_cores() == len(cores)


def test_duckdb_connect_config_carries_threads_equal_to_the_affinity_count(monkeypatch, fake_duckdb):
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1})
    e = ke.KVDuckDB(cpus="0-1", mem_gb=2)
    cfg = e.duckdb_config()
    assert cfg["threads"] == 2 and cfg["memory_limit"] == e.duckdb_memory_limit()


def test_kv_client_session_gets_threads_and_the_disclosure_row_records_it(monkeypatch, fake_duckdb, tmp_path):
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1})
    e = ke.KVDuckDBThreads(cpus="0-1", mem_gb=2)
    (tmp_path / "usertable.duckdb").write_bytes(b"")  # a read-only open now copies the store file into the run dir (T6)
    e.open(str(tmp_path), str(tmp_path / "run"), False)
    fn, kw = e.client_spec()
    assert fn is ke.duckdb_session and kw["threads"] == 2
    fn(**kw)
    assert fake_duckdb[-1]["threads"] == 2
    e.cx = FakeCx(fake_duckdb[-1])
    assert e.settings()["threads"] == "2"  # read back from the engine, onto every row


def test_every_duckdb_engine_connects_through_duckdb_config():
    import re

    bad = []
    for root, _, files in os.walk(HERE):
        if "/repros" in root or "/results" in root:
            continue
        for f in files:
            if f.endswith(".py") and not f.startswith("test_"):
                src = open(os.path.join(root, f)).read()
                if re.search(r'config=\{"memory_limit": self\.duckdb_memory_limit\(\)\}', src):
                    bad.append(os.path.join(root, f))
    assert not bad, f"a DuckDB connect with a memory limit but no threads: {bad}"


def test_lifecycle_duckdb_connect_and_disclosure_carry_threads(monkeypatch, fake_duckdb, tmp_path):
    import lifecycle_engines as le

    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1, 2})
    e = le.DuckDBLife.__new__(le.DuckDBLife)
    e.path = str(tmp_path)
    got = e.open(create=False)
    assert fake_duckdb[-1]["threads"] == 3
    assert got["settings"]["threads"] == 3


def test_tl_exports_the_one_helper():
    assert tl.cell_cores is hostjob.cell_cores


def test_cores_of_counts_a_cpu_list():
    assert [hostjob.cores_of(x) for x in ("0-1", "0-3,8", "14,15", "7", 3)] == [2, 5, 2, 1, 1]


def test_the_cell_scope_carries_a_cpu_quota_of_the_cells_cores():
    import shared_queue as sq

    assert "CPUQuota=200%" in sq.cgroup_prefix(1024, "x", "0-1")
    assert "CPUQuota=600%" in sq.cgroup_prefix(1024, "x", "0-5")
    assert not any(a.startswith("CPUQuota") for a in sq.cgroup_prefix(1024, "x"))


def test_cell_fields_name_the_cores_and_the_quota():
    import hostjob

    assert hostjob.cell_fields("10-11") == {"cell_cores": 2, "cell_cpu_quota_pct": 200}
    assert hostjob.cell_fields("0-3,8") == {"cell_cores": 5, "cell_cpu_quota_pct": 500}


def test_emit_with_cell_fields_adds_them_to_every_row_and_keeps_the_rest():
    import hostjob

    got = []
    emit = hostjob.emit_with_cell_fields(lambda row, hard=False: got.append((dict(row), hard)), "4-7")
    emit({"backend": "x"}, hard=True)
    emit({"backend": "y", "cell_cores": 9})
    assert got[0] == ({"backend": "x", "cell_cores": 4, "cell_cpu_quota_pct": 400}, True)
    assert got[1][0]["cell_cores"] == 9 and got[1][0]["cell_cpu_quota_pct"] == 400


def test_every_lane_execute_stamps_its_rows_with_the_cell_cores():
    import pathlib

    root = pathlib.Path(__file__).parent
    for f in (
        "table_lanes/table_cells.py",
        "graph_lanes/graph_cells.py",
        "time_series_lane/time_series_cells.py",
        "text_search_lane/text_search_cells.py",
        "key_value_lane/key_value_cells.py",
        "document_lanes/document_cells.py",
        "cross_model_lane/cross_model_cells.py",
    ):
        assert "emit=hostjob.emit_with_cell_fields(emit,None)" in "".join((root / f).read_text().split()), f


def test_run_envelope_stamps_the_partial_row_with_the_childs_own_affinity(monkeypatch):
    """The over-cap row the driver completes comes from the published partial row: it carries the child's cores, not the claim's (mmdbbench#754)."""
    import table_cells as tc

    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1})
    seen = []
    monkeypatch.setattr(tc.core, "publish_cap_row", lambda row: seen.append(dict(row)))

    class Eng:
        klass = "k"

        def open(self, *a):
            pass

        def version(self):
            return "1"

        def settings(self):
            return {}

        def settings_ok(self):
            return True, ""

        def declares_durability(self):
            return False

        def close(self):
            pass

        def is_syntax_error(self, e):
            return False

    cell = {"durability_class": "-", "backend": "x"}
    try:
        tc.run_envelope(cell, Eng(), None, "/tmp", "0-11", lambda *a, **k: None, False, lambda row, on_cap: None)
    except Exception:  # the rest of the envelope is not under test
        pass
    assert seen and seen[0]["cell_cores"] == 2 and seen[0]["cell_cpu_quota_pct"] == 200  # not the claim's 12 / 1200


def test_lifecycle_execute_wraps_emit_with_the_cell_fields():
    import pathlib

    src = "".join((pathlib.Path(__file__).parent / "lifecycle_lane/lifecycle_cells.py").read_text().split())
    assert "emit=hostjob.emit_with_cell_fields(emit,None)" in src


def test_arango_vector_pools_follow_n_cpus_when_unpinned(monkeypatch):
    from vector_lane import engines as ve

    got = {}

    def fake_start(cfg, image, ports, args=None, command=None):
        got["command"] = command
        raise RuntimeError("stop")

    monkeypatch.setattr(ve, "start_container", fake_start)
    arango = types.ModuleType("arango")
    arango.ArangoClient = object
    monkeypatch.setitem(sys.modules, "arango", arango)
    for cpuset, cores in ((None, 32), ("0-3", 4)):
        eng = ve.ArangoDB.__new__(ve.ArangoDB)
        eng.cfg = ve.Config(8, "cosine", 32, cpuset=cpuset)
        with pytest.raises(RuntimeError):
            eng.open()
        c = got["command"]
        assert c[c.index("--server.maximal-threads") + 1] == str(max(32, 2 * cores))
        assert c[c.index("--server.io-threads") + 1] == str(max(1, cores // 4))
