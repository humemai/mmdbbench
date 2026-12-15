"""A served SurrealDB query waits for the lane's cap, not the SDK's 30 s (#726).

On the graph lane a query over 30 s came back as a TransportTimeoutError instead of `over cap`, and the server went on running it. The
fix is one wait above the cap on every lane that has the shared cap, so the cap's own handler (which ends the qualify child and removes
its server container) always fires first. No server is needed: the SDK is replaced by a fake that records what it was asked for.

Run with `uv run --with pytest python -m pytest test_surreal_reply_timeout.py -q` from this directory.
"""

import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for sub in ("table_lanes", "graph_lanes", "document_lanes"):
    sys.path.insert(0, str(HERE / sub))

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
    ):
        src = (HERE / rel).read_text()
        assert "reply_timeout_s=surreal_common.REPLY_TIMEOUT_S" in src, rel


def test_graph_and_time_series_servers_reuse_those_openers():
    import graph_engine_surrealdb as g

    assert g.GraphSurrealServer._start is not None
    import inspect

    assert "DocSurreal._start" in inspect.getsource(g.GraphSurrealServer._start)
