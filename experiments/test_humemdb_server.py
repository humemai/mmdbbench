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
    except OSError:  # gone: no such file, or no such process between the open and the read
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


def _module(lane, name):
    sys.path.insert(0, os.path.join(HERE, lane))
    return pytest.importorskip(name)


def test_the_table_server_class_runs_transactions_and_reads_its_settings_back(in_container, tmp_path):
    import table_engines as tl
    import table_tpcc

    eng = tl.ENGINES["humemdb_server"]()
    eng.probe_open(str(tmp_path))
    try:
        eng.begin()
        eng.exec("INSERT INTO probe VALUES (1, 'a')")
        eng.rollback()
        eng.begin()
        eng.many("INSERT INTO probe VALUES (?, ?)", [(2, "b"), (3, "c")])
        eng.commit()
        assert [list(r) for r in eng.query("SELECT id FROM probe ORDER BY id")] == [[2], [3]]
        assert eng.settings_ok()[0] and "humemdb serve" in eng.version()
        assert "humemdb serve --durability" in eng.durability_fields()["durability_setting"]
    finally:
        eng.close()
    assert eng.server is None
    assert type(table_tpcc.dialect("humemdb_server")) is type(table_tpcc.dialect("humemdb"))
    assert tl.RULES["humemdb_server"] == tl.RULES["humemdb"]


def test_the_time_series_server_class_has_a_server_for_a_fresh_store(in_container, tmp_path):
    ts = _module("time_series_lane", "time_series_engines")
    eng = ts.ENGINES["humemdb_server"]()
    eng.fresh = True
    eng.open(None, str(tmp_path), True)
    try:
        assert eng.url and eng.settings_ok()[0]
    finally:
        eng.close()
    assert eng.server is None


@pytest.mark.parametrize("config", ["aligned", "vendor"])
def test_the_text_server_class_searches_over_http(in_container, tmp_path, config):
    text = _module("text_search_lane", "text_search_engines")
    eng = text.ENGINES["humemdb_server"](config=config)
    eng.fresh = True
    eng.open(None, str(tmp_path), True)
    try:
        server = eng.server
        eng.insert_batch([{"id": "d1", "share": 0, "title": "a title", "text": "quick brown fox"}])
        state = client_runner.picklable_state(eng)
        assert state["url"] == eng.url
        eng.client_close()
        eng.client_connect(True)
        if config == "vendor":
            eng._create_index()
        assert eng.q_term({"op": "or", "terms": ["fox"], "k": 10})["ids"] == ["d1"] and eng.server is server
    finally:
        eng.close()
    assert server.poll() == 0


def test_the_cross_model_server_class_asks_the_vector_index_over_http(in_container, tmp_path):
    cm = _module("cross_model_lane", "cross_model_engines")
    root = str(tmp_path / "data")
    cm.data.generate(root, "micro")
    eng = cm.ENGINES["humemdb_server"]()
    assert eng.load(root, str(tmp_path / "store"))
    assert eng.server is None and eng.url is None


def test_the_lifecycle_server_is_killed_and_restarts_with_what_it_acknowledged(in_container, tmp_path, monkeypatch):
    le = _module("lifecycle_lane", "lifecycle_engines")
    served = _module("lifecycle_lane", "lifecycle_served")
    cls = le.ENGINES["humemdb_server"]
    assert cls.IMAGE == humemdb_server.IMAGE
    box = served.ChildBox(cls, "strict", str(tmp_path / "store"))
    box.start()
    try:
        for k, v in box.env().items():
            monkeypatch.setenv(k, v)
        eng = cls(str(tmp_path / "store"), "strict", 1, 8)
        info = eng.open(True)
        assert info["settings"] == cls.expected_settings("strict") and "humemdb serve" in info["version"]
        eng.apply({"k": "insert"}, [(i, 1, "court", "j", "t", "2020-01-01") for i in range(1, 6)])
        pid = box.pid
        box.kill()
        assert not _runs(pid) and not box.running() and "Exited" in eng.server_failed()
        box.restart()
        assert box.pid != pid
        eng.open(False)
        eng.PAGE = 2
        assert [r[0] for r in eng.rows()] == [1, 2, 3, 4, 5] and eng.integrity()["status"] == "ok"
        with pytest.raises(
            Exception, match="VACUUM are refused"
        ):  # the refusal the row reports: when a release lifts it, run it
            eng.cx.execute("VACUUM")
        assert eng.FORMS["maintain"].startswith("cannot express")
        kill = _module("lifecycle_lane", "lifecycle_kill")
        sched = type("S", (), {"ops": [{"n": n, "k": k} for n, k in enumerate(("maintain", "insert", "checkpoint"))]})()
        points, short = kill.plan_kills(sched, 10, not_sent=cls.NOT_SENT)
        every, _ = kill.plan_kills(sched, 10)
        assert points == [p for p in every if p.window != "maintenance"] and short["maintenance"] == 2
        assert "humemdb serve --durability strict" in le.BY_KEY["humemdb_server"]["strict"]
        eng.apply({"k": "maintain"}, None)
        eng.apply({"k": "checkpoint"}, None)
        eng.close()
        box.stop()
    finally:
        box.remove()


def test_a_fresh_store_gets_the_long_limits_of_a_load():
    eng = ke.ENGINES["humemdb_server"]()
    assert not eng.long_limits
    eng.fresh = True
    assert eng.long_limits


def test_the_checks_of_a_whole_table_go_by_pages(in_container, tmp_path):
    text = _module("text_search_lane", "text_search_engines")
    ts = _module("time_series_lane", "time_series_engines")
    docs = [{"id": f"d{i}", "share": i, "title": "t", "text": f"word{i}"} for i in range(5)]
    eng = text.ENGINES["humemdb_server"](config="vendor")
    eng.fresh = True
    eng.open(None, str(tmp_path / "text"), True)
    try:
        eng.insert_batch(docs)
        whole = text.data.table_digest((d["id"], d["share"], "t\n" + d["text"]) for d in docs)
        eng.PAGE = 2
        assert eng.digest() == whole
    finally:
        eng.close()

    eng = ts.ENGINES["humemdb_server"]()
    eng.fresh = True
    eng.open(None, str(tmp_path / "ts"), True)
    try:
        eng.exec('CREATE TABLE m (hostname TEXT, "time" INTEGER, v REAL, PRIMARY KEY (hostname, "time")) WITHOUT ROWID')
        eng.many("INSERT INTO m VALUES (?, ?, ?)", [(h, t, 1.5) for h in ("a", "b") for t in range(3)])
        eng.schema = type("S", (), {"m": ["m"], "columns": lambda self, m: ["hostname", "time", "v"]})()
        eng.PAGE = 4
        paged = eng.state_digests()
        eng.PAGE = 100
        assert paged == eng.state_digests() and paged["m"]["rows"] == 6
        eng.exec('CREATE TABLE n ("time" INTEGER, v REAL)')  # a measurement without the host tag
        eng.many("INSERT INTO n VALUES (?, ?)", [(t % 2, 1.5) for t in range(6)])
        eng.schema = type("S", (), {"m": ["n"], "columns": lambda self, m: ["time", "v"]})()
        eng.PAGE = 4
        paged = eng.state_digests()
        eng.PAGE = 100
        assert paged == eng.state_digests() and paged["n"]["rows"] == 6
    finally:
        eng.close()


def test_the_vector_arm_answers_as_the_embedded_arm_does(in_container, tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    from vector_lane import cell, changes, engines, index_readback, scoped

    assert engines.HumemDBServer.container_image == humemdb_server.IMAGE
    monkeypatch.setattr(cell_budget, "scoped_pair", lambda pid: {"server": {"pid": pid}})
    rng = np.random.default_rng(1)
    base, queries = rng.random((600, 8), np.float32), rng.random((5, 8), np.float32)

    def run(arm, scope):
        monkeypatch.setenv("VECLANE_SERVER_DIR", str(tmp_path / f"server-{scope}"))
        metric = (
            "cosine" if scope else "l2"
        )  # the search within a scope ranks by cosine, and only such an index answers it
        eng = scoped.engine_class(arm, scope)(engines.Config(8, metric, 2, workdir=str(tmp_path / f"{arm}-{scope}")))
        eng.open()
        try:
            eng.load(base)
            eng.build_index()
            if eng.in_test_container:
                eng.restart_cold()
            row = {}
            cell.note_server(row, eng)
            first = dict(row)
            cell.set_breadth(row, eng, 40)
            if eng.in_test_container:  # the search list started another server, and the row names that one
                assert row["scoped_server"] == {"pid": eng.server.server.pid} != first["scoped_server"]
            if scope:
                eng.cond = int(eng.values(len(base))[0])
            found = [eng.search(q, 10) for q in queries]
            if scope:
                plan = eng.cx.execute(
                    "EXPLAIN QUERY PLAN SELECT id FROM vec WHERE tenant = ? ORDER BY vector_distance(embedding, ?, 'cosine') LIMIT 10",
                    (eng.cond, queries[0].tobytes()),
                ).fetchall()
                assert any("humemdb_vector_search" in step[3] for step in plan), plan  # the vector index answers
            after = None
            if not scope:  # the writes between searches are of the unfiltered cell
                writer = changes.FORMS[arm](eng)
                writer.prepare()
                writer.add(len(base), queries[0])
                after = eng.search(queries[0], 10)
                assert len(base) in after and eng.row_count() == len(base) + 1
            return found, after, index_readback.read(eng), eng.extra["humemdb_index_settings"]
        finally:
            eng.close()

    for scope in (None, "tenant"):
        assert run("humemdb_server", scope) == run("humemdb", scope)
