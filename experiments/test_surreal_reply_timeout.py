"""A served SurrealDB query waits for the lane's cap, not the SDK's 30 s (#726).

On the graph lane a query over 30 s came back as a TransportTimeoutError instead of `over cap`, and the server went on running it. The
fix is one wait above the cap on every lane that has the shared cap, so the cap's own handler (which ends the qualify child and removes
its server container) always fires first. No server is needed: the SDK is replaced by a fake that records what it was asked for.

Run with `uv run --with pytest python -m pytest test_surreal_reply_timeout.py -q` from this directory.
"""

import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for sub in ("table_lanes", "graph_lanes", "document_lanes", "key_value_lane"):
    sys.path.insert(0, str(HERE / sub))

import pytest  # noqa: E402
import surreal_common  # noqa: E402


class _FakeSurreal:
    made = []

    def __init__(self, url, **kw):
        self.url, self.kw = url, kw
        _FakeSurreal.made.append(self)

    def signin(self, *_):
        pass

    def use(self, *_):
        pass


def _install_fake(monkeypatch):
    _FakeSurreal.made = []
    mod = types.ModuleType("surrealdb")
    mod.Surreal = _FakeSurreal
    monkeypatch.setitem(sys.modules, "surrealdb", mod)


def test_lane_client_waits_for_the_cap(monkeypatch):
    _install_fake(monkeypatch)
    surreal_common.served_client(url="ws://x/rpc", reply_timeout_s=surreal_common.REPLY_TIMEOUT_S)
    assert _FakeSurreal.made[-1].kw == {"timeout": surreal_common.REPLY_TIMEOUT_S}


def test_default_client_keeps_the_sdk_wait(monkeypatch):
    _install_fake(monkeypatch)
    surreal_common.served_client(url="ws://x/rpc")
    assert _FakeSurreal.made[-1].kw == {}


def test_a_reconnected_connection_keeps_the_wait(monkeypatch):
    _install_fake(monkeypatch)
    c = surreal_common.served_client(url="ws://x/rpc", reply_timeout_s=surreal_common.REPLY_TIMEOUT_S)
    c.reconnect()
    assert [m.kw for m in _FakeSurreal.made] == [{"timeout": surreal_common.REPLY_TIMEOUT_S}] * 2


def test_wait_is_above_cap_and_the_cap_handlers_grace():
    import graph_cells
    import table_core

    assert surreal_common.REPLY_TIMEOUT_S >= table_core.CAP_S + graph_cells.CAP_GRACE_S + 10
    assert surreal_common.REPLY_TIMEOUT_S < surreal_common.VERIFY_TIMEOUT_S


def test_every_lane_opens_its_server_with_the_wait():
    for rel in (
        "document_lanes/document_engine_surrealdb.py",
        "table_lanes/table_engine_surrealdb.py",
        "key_value_lane/key_value_engines.py",
        "vector_lane/engines.py",
    ):
        src = (HERE / rel).read_text()
        assert "reply_timeout_s=surreal_common.REPLY_TIMEOUT_S" in src, rel


def test_graph_and_time_series_servers_reuse_those_openers():
    import graph_engine_surrealdb as g

    assert g.GraphSurrealServer._start is not None
    import inspect

    assert "DocSurreal._start" in inspect.getsource(g.GraphSurrealServer._start)


# ---- session setup keeps its own bound; only measured queries get the long wait ------------------------------------


class _ScopedSurreal(_FakeSurreal):
    """Records the reply wait in force at each call, as the SDK's `timeout()` scope would set it."""

    log = []

    def __init__(self, url, **kw):
        super().__init__(url, **kw)
        self.scope = [kw.get("timeout", 30)]

    def timeout(self, seconds):
        import contextlib

        @contextlib.contextmanager
        def cm():
            self.scope.append(seconds)
            try:
                yield
            finally:
                self.scope.pop()

        return cm()

    def signin(self, *_):
        _ScopedSurreal.log.append(("signin", self.scope[-1]))

    def use(self, *_):
        _ScopedSurreal.log.append(("use", self.scope[-1]))

    def query(self, *_):
        _ScopedSurreal.log.append(("query", self.scope[-1]))


def test_setup_rpcs_wait_the_old_30_s_and_queries_the_long_wait(monkeypatch):
    _ScopedSurreal.log = []
    mod = types.ModuleType("surrealdb")
    mod.Surreal = _ScopedSurreal
    monkeypatch.setitem(sys.modules, "surrealdb", mod)
    c = surreal_common.served_client(url="ws://x/rpc", reply_timeout_s=surreal_common.REPLY_TIMEOUT_S)
    c._c.query("RETURN 1")
    assert _ScopedSurreal.log == [
        ("signin", surreal_common.SETUP_TIMEOUT_S),
        ("use", surreal_common.SETUP_TIMEOUT_S),
        ("query", surreal_common.REPLY_TIMEOUT_S),
    ]
    assert surreal_common.SETUP_TIMEOUT_S == 30


def test_a_reopened_session_also_sets_up_under_30_s(monkeypatch):
    _ScopedSurreal.log = []
    mod = types.ModuleType("surrealdb")
    mod.Surreal = _ScopedSurreal
    monkeypatch.setitem(sys.modules, "surrealdb", mod)
    c = surreal_common.served_client(url="ws://x/rpc", reply_timeout_s=surreal_common.REPLY_TIMEOUT_S)
    _ScopedSurreal.log.clear()
    c.reconnect()
    assert _ScopedSurreal.log == [
        ("signin", surreal_common.SETUP_TIMEOUT_S),
        ("use", surreal_common.SETUP_TIMEOUT_S),
    ]


# ---- the cap is enforced at the operation, whatever the client waits ------------------------------------------------


def _clock(monkeypatch, module, step):
    """A perf_counter that advances `step` seconds per call, so each operation looks `step` seconds long."""
    t = [0.0]

    def perf():
        t[0] += step
        return t[0]

    monkeypatch.setattr(module.time, "perf_counter", perf)


def test_check_op_rejects_a_reply_at_310_s_and_accepts_one_at_299_s():
    import pytest
    import table_cells

    table_cells.check_op(299)
    with pytest.raises(table_cells.OpOverCap):
        table_cells.check_op(310)


class _Clock:
    """A perf_counter the test moves by hand: an operation 'takes' the seconds it adds."""

    def __init__(self, monkeypatch):
        self.t = 0.0
        monkeypatch.setattr(time, "perf_counter", lambda: self.t)


def _op(clock, seconds, fail=False):
    def run(*_a, **_k):
        clock.t += seconds
        if fail:
            raise RuntimeError("TransportTimeoutError: no reply within 330s")
        return [(1,)]

    return run


def test_key_value_replay_does_not_accept_a_310_s_reply(monkeypatch):
    import array

    import key_value_cells as kv
    import key_value_data as data
    import pytest
    import table_cells

    clock = _Clock(monkeypatch)
    ops = [(0, data.READ, "k", 0, 0, -1)]
    lat = {k: array.array("d") for k in data.OP_NAMES.values()}
    with pytest.raises(table_cells.OpOverCap):
        kv.replay(ops, {"read": _op(clock, 310)}, bytearray(1), 1, lat, None)
    assert len(lat["read"]) == 0


@pytest.mark.parametrize("seconds,expected", [(310, "OpOverCap"), (10, "RuntimeError")])
def test_key_value_replay_failure_after_the_cap_is_over_cap(monkeypatch, seconds, expected):
    import array

    import key_value_cells as kv
    import key_value_data as data

    clock = _Clock(monkeypatch)
    ops = [(0, data.READ, "k", 0, 0, -1)]
    lat = {k: array.array("d") for k in data.OP_NAMES.values()}
    with pytest.raises(Exception) as e:
        kv.replay(ops, {"read": _op(clock, seconds, fail=True)}, bytearray(1), 1, lat, None)
    assert type(e.value).__name__ == expected


class _TableEng:
    ph = "?"
    klass = "in-process"

    def __init__(self, op):
        self.op = op

    def fetch(self, sql, params=None):
        if "WHERE o_orderkey" in sql:
            return self.op()
        return [(1, 1, 1)]

    # the point reads run through `client_runner`, here as one client that is a thread
    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        return self

    def client_close(self):
        pass

    def is_conflict(self, exc):
        return False


def _point_read(eng, monkeypatch):
    """The one-client point-read cell over a short window (`_Clock` moves perf_counter only, so each read takes the seconds it adds)."""
    import client_runner
    import table_cells

    monkeypatch.setenv(client_runner.RUN_ENV, "0.2")
    cell = {"workload": "point_read.1clients"}
    return table_cells.run_oltp(eng, cell, {"point_read": ([1], [2])}, {})


@pytest.mark.parametrize("seconds,expected", [(310, "OpOverCap"), (10, "RuntimeError")])
def test_table_oltp_failure_after_the_cap_is_over_cap(monkeypatch, seconds, expected):
    clock = _Clock(monkeypatch)
    eng = _TableEng(_op(clock, seconds, fail=True))
    with pytest.raises(Exception) as e:
        _point_read(eng, monkeypatch)
    # a client's failure that is not over the cap reaches the lane as a ClientError that names it
    assert (type(e.value).__name__ if expected == "OpOverCap" else str(e.value).split(":")[0]) == expected


def test_table_oltp_late_success_is_over_cap(monkeypatch):
    import table_cells

    clock = _Clock(monkeypatch)
    eng = _TableEng(_op(clock, 310))
    with pytest.raises(table_cells.OpOverCap):
        _point_read(eng, monkeypatch)


@pytest.mark.parametrize("seconds,expected", [(310, "OpOverCap"), (10, "RuntimeError")])
def test_table_refresh_transaction_failure_after_the_cap_is_over_cap(monkeypatch, seconds, expected):
    import table_cells

    clock = _Clock(monkeypatch)

    class Eng(_TableEng):
        def fetch(self, sql, params=None):
            return [(1, 1, 1)]

        def exec(self, *a):
            return _op(clock, seconds, fail=True)()

        def many(self, *a):
            pass

        def insert_sql(self, t):
            return t

        def adapt_row(self, t, r):
            return r

        def begin(self):
            pass

        def commit(self):
            pass

        def rollback(self):
            pass

    monkeypatch.setattr(table_cells, "transaction", lambda eng: __import__("contextlib").nullcontext())
    with pytest.raises(Exception) as e:
        table_cells.run_oltp(Eng(None), {"workload": "tpch_rf1"}, {"tpch_rf1": [({}, [])]}, {})
    assert type(e.value).__name__ == expected


@pytest.mark.parametrize("seconds,expected", [(310, "OpOverCap"), (10, "RuntimeError")])
def test_document_oltp_failure_after_the_cap_is_over_cap(monkeypatch, seconds, expected):
    import document_cells as dc

    clock = _Clock(monkeypatch)
    monkeypatch.setattr(dc, "ops_of", lambda *a: ([1], [2]))
    monkeypatch.setattr(dc, "invoke", lambda eng, form, a: _op(clock, seconds, fail=True)())

    class Eng:
        def count(self):
            return 0

    with pytest.raises(Exception) as e:
        dc.run_oltp(Eng(), {"workload": "D01"}, "f", {}, {}, None, "small", {})
    assert type(e.value).__name__ == expected


def test_a_client_over_cap_surfaces_as_over_cap_not_a_client_error():
    import queue

    import key_value_cells as kv
    import table_cells

    out = queue.Queue()

    def boom():
        raise table_cells.OpOverCap("one operation took 310 s, past the cap of 300 s")

    kv.client_main(0, {"warm": [], "timed": []}, boom, None, None, None, None, bytearray(1), 1, {}, False, out)
    t, payload = out.get()
    assert payload["over_cap"] is True


def test_the_envelope_turns_an_over_cap_op_into_the_over_cap_row():
    import table_cells

    rows = []

    class Eng:
        klass = "served"

        def open(self, *a):
            import pagecache

            pagecache.DROPS.not_applicable("a toy engine has no files")

        def version(self):
            return "v"

        def settings(self):
            return {}

        def settings_ok(self):
            return True, ""

        def declares_durability(self):
            return False

        def run_stats(self):
            return {}

        def close(self):
            pass

        def is_syntax_error(self, e):
            return False

    def body(row, on_cap):
        table_cells.check_op(310)

    cell = {"durability_class": "-"}
    table_cells.run_envelope(
        cell, Eng(), "s", "r", "0", lambda row, hard=False: rows.append((dict(row), hard)), False, body
    )
    assert rows[0][0]["outcome"] == "over cap" and rows[0][1] is True


def test_the_recorded_sample_is_the_checked_duration(monkeypatch):
    import table_cells

    clock = _Clock(monkeypatch)
    with table_cells.capped_op() as t:
        clock.t += 299.9
    assert t.seconds == pytest.approx(299.9)
    with pytest.raises(table_cells.OpOverCap):
        with table_cells.capped_op():
            clock.t += 300.1


def test_key_value_records_the_checked_duration(monkeypatch):
    import array

    import key_value_cells as kv
    import key_value_data as data

    clock = _Clock(monkeypatch)
    lat = {k: array.array("d") for k in data.OP_NAMES.values()}
    kv.replay([(0, data.READ, "k", 0, 0, -1)], {"read": _op(clock, 299.9)}, bytearray(1), 1, lat, None)
    assert list(lat["read"]) == [pytest.approx(299.9)]
    with pytest.raises(Exception) as e:
        kv.replay([(0, data.READ, "k", 0, 0, -1)], {"read": _op(clock, 300.1)}, bytearray(1), 1, lat, None)
    assert type(e.value).__name__ == "OpOverCap"


def test_table_and_document_record_the_checked_duration(monkeypatch):
    import document_cells as dc
    import table_cells

    clock = _Clock(monkeypatch)
    eng = _TableEng(_op(clock, 299.9))
    row = _point_read(eng, monkeypatch)
    assert row["metrics"]["median_ms"] == pytest.approx(299900.0)
    monkeypatch.setattr(dc, "ops_of", lambda *a: ([1], [2]))
    monkeypatch.setattr(dc, "invoke", lambda eng, form, a: _op(clock, 300.1)())

    class Eng:
        def count(self):
            return 0

    with pytest.raises(table_cells.OpOverCap):
        dc.run_oltp(Eng(), {"workload": "D01"}, "f", {}, {}, None, "small", {})
