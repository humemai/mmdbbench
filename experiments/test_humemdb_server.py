"""The HumemDB server setup (humemdb_server.py, humemai/mmdbbench#1102) against a real `humemdb serve`: the container and the budget checks are stood in for."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("", "table_lanes", "key_value_lane", "document_lanes"):
    sys.path.insert(0, os.path.join(HERE, d))

pytest.importorskip("humemdb")

import cell_budget  # noqa: E402
import client_runner  # noqa: E402
import humemdb_server  # noqa: E402
import key_value_engines as ke  # noqa: E402
import one_container  # noqa: E402


@pytest.fixture
def in_container(monkeypatch):
    monkeypatch.setattr(one_container, "inside", lambda: True)
    monkeypatch.setattr(cell_budget, "scoped_pair", lambda pid: {"server": pid})


def test_server_starts_only_in_the_test_container():
    with pytest.raises(RuntimeError, match="one container"):
        ke.ENGINES["humemdb_server"]().start_server("unused.db")


def test_one_server_for_the_engine_and_its_clients_and_it_stops_with_the_engine(in_container, tmp_path):
    eng = ke.ENGINES["humemdb_server"](durability="strict")
    eng.path = str(tmp_path / "t.db")
    first = eng.session()
    server = eng.server
    try:
        first.cx.execute("CREATE TABLE t (a INTEGER)")
        state = client_runner.picklable_state(eng)
        assert state["url"] == eng.url and "server" not in state  # a client process connects, and starts nothing
        fn, kwargs = eng.client_spec()
        other = fn(**kwargs)
        other.cx.execute("INSERT INTO t VALUES (1)")
        other.close()
        assert eng.server is server and first.cx.execute("SELECT count(*) FROM t").fetchall()[0][0] == 1
        with pytest.raises(RuntimeError, match="reads back"):
            ke.humemdb_server_session(eng.url, eng.token, "bounded")
    finally:
        first.close()
        eng.close()
    assert server.poll() == 0 and eng.server is None and eng.url is None  # a clean stop


def test_the_server_gets_the_limits_of_the_lanes():
    limits = dict(humemdb_server.LIMITS)
    assert limits["--time-limit"] == limits["--write-wait"] == humemdb_server.time_limits.QUERY_LIMIT_S
