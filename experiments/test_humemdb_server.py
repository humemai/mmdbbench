"""The HumemDB server setup (humemdb_server.py, humemai/mmdbbench#1102) against a real `humemdb serve`: the container and the budget checks are stood in for."""

import multiprocessing
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("", "table_lanes", "key_value_lane", "document_lanes"):
    sys.path.insert(0, os.path.join(HERE, d))

pytest.importorskip("humemdb")

import cell_budget  # noqa: E402
import client_runner  # noqa: E402
import document_cells as dc  # noqa: E402
import document_engines as de  # noqa: E402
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


def _start_and_wait(path, send):
    eng = ke.ENGINES["humemdb_server"]()
    eng.start_server(path)
    send.send(eng.server.pid)
    time.sleep(60)


def test_the_server_ends_with_a_killed_worker(in_container, tmp_path):
    ctx = multiprocessing.get_context("fork")
    receive, send = ctx.Pipe(duplex=False)
    worker = ctx.Process(target=_start_and_wait, args=(str(tmp_path / "t.db"), send))
    worker.start()
    send.close()  # a worker that ends before it sends closes the pipe, and `recv` raises
    try:
        assert receive.poll(humemdb_server.START_S), "the worker sent no server"
        server = receive.recv()
    finally:
        worker.kill()
        worker.join()
    deadline = time.time() + 10
    while _runs(server) and time.time() < deadline:
        time.sleep(0.05)
    assert not _runs(server)


def _runs(pid):
    try:
        with open(f"/proc/{pid}/stat") as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def test_a_whole_table_scan_goes_by_pages(in_container, tmp_path, monkeypatch):
    monkeypatch.setattr(ke.ServedSQLSession, "PAGE", 2)
    eng = ke.ENGINES["humemdb_server"]()
    eng.path = str(tmp_path / "t.db")
    session = eng.session()
    try:
        session.cx.execute(eng.TABLE_DDL)
        marks = ", ".join("?" * (1 + ke.data.FIELD_COUNT))
        keys = [f"user{i}" for i in range(5)]
        session.cx.executemany(
            f"INSERT INTO {ke.data.TABLE} VALUES ({marks})", [(k, *["v"] * ke.data.FIELD_COUNT) for k in keys]
        )
        assert [k for k, _ in session.all_rows()] == keys
    finally:
        session.close()
        eng.close()


def test_the_document_load_leaves_no_server(in_container, tmp_path):
    work = tmp_path / "data"
    dc.data.write_synthetic(str(work), 20, 5)
    eng = de.ENGINES["humemdb_server"]()
    assert eng.load(str(work), str(tmp_path / "store"))["rows"] == {"works": 20}
    assert eng.server is None and eng.url is None


def test_a_load_waits_longer_than_a_run():
    limits, run, load = humemdb_server.time_limits, humemdb_server.limits(False), humemdb_server.limits(True)
    assert dict(run)["--time-limit"] == dict(run)["--write-wait"] == limits.QUERY_LIMIT_S < limits.CLIENT_WAIT_S
    assert dict(load)["--time-limit"] == limits.INDEX_WAIT_S > limits.LOAD_CAP_S_BY_SIZE["large"]


def test_a_document_row_names_the_server_setting():
    eng = de.ENGINES["humemdb_server"]()
    eng.settings = lambda: {"journal_mode": "WAL", "synchronous": "NORMAL"}
    assert "humemdb serve --durability relaxed" in eng.durability_fields()["durability_setting"]
