"""Small SQL streams exercise the real driver without distributing TPC-H queries or data."""

from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
import signal
import subprocess
import sys
from unittest.mock import Mock
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tpch_streams as streams  # noqa: E402


class Cell:
    def __init__(self):
        self.budgets = []

    def check(self, pid):
        self.budgets.append(pid)

    def cpu_window(self):
        return nullcontext({"usage_usec": 1})


def fixture(tmp_path, monkeypatch, wrong=False):
    counts = {name: 0 for name in streams.tc.tpch.LOAD_ORDER}
    for name in counts:
        (tmp_path / (name + ".tbl")).touch()
    queries, answers = [], []
    for i in range(4):
        sql, refs = [], []
        for n in streams.NUMBERS:
            value = i * 100 + n
            if n == 15:
                sql.append(
                    [f"create view revenue0 as select {value} as v", "select v from revenue0", "drop view revenue0"]
                )
            else:
                sql.append([f"select {value}"])
            refs.append([[str(value)]])
        queries.append(sql)
        answers.append(refs)
    if wrong:
        answers[1][16] = answers[0][16]
    bundle = dict(rows=counts, queries=queries, answers=answers)
    file = tmp_path / "refs.json"
    file.write_text(json.dumps(bundle))
    monkeypatch.setattr(streams, "DATA", streams.data_hash(tmp_path))
    monkeypatch.setattr(streams, "BUNDLE", streams.digest(bundle))
    return tmp_path, file


@pytest.mark.parametrize("wrong", [False, True])
def test_one_connection_and_correct_answers_per_stream(tmp_path, monkeypatch, wrong):
    cell = Cell()
    (row,) = streams.pilot("sqlite", 2, cell=cell, inputs=fixture(tmp_path, monkeypatch, wrong))
    assert cell.budgets == [None]
    assert row["connections"] == 2
    assert row["planned"] == 44
    assert len(row["queries"]) == 22
    assert row["ok"] is not wrong, row
    if wrong:
        assert row["successful"] == 38 and row["failed"] == 1 and row["unfinished"] == 5
        assert row["queries"][16]["clients"][1]["outcome"] == "error"
        assert row["queries"][17]["clients"][1]["outcome"] == "unfinished"
        assert "Q17 binding 1" in str(row["errors"])
    else:
        assert row["successful"] == 44 and row["final_snapshots_verified"] == 2
        assert all(q["reference_rows"] == [1, 1] for q in row["queries"])


def test_same_template_overlap_ignores_neighbors(tmp_path, monkeypatch):
    suite = streams.Suite(*fixture(tmp_path, monkeypatch), "sqlite")
    trace = [
        dict(key=key, start=start, end=end, late=False, outcome="success")
        for key, start, end in [((0, 1), 1, 3), ((1, 1), 2, 6), ((0, 2), 4, 5), ((1, 2), 7, 8)]
    ]
    report = streams.report(trace, 2, suite)
    assert [r["peak_in_flight"] for r in report[:3]] == [2, 1, 0]


def test_postgres_streams_check_server_counts_settings_and_exit(tmp_path, monkeypatch):
    suite = streams.Suite(*fixture(tmp_path, monkeypatch), "postgresql")
    assert suite.deadline_s == streams.table.driver.DEADLINE
    assert suite.forms[1] == "interval-precision"
    assert suite.forms[15] == "suite"
    assert "revenue3" in suite.bindings[3, 15][0][0]
    cell = Cell()
    cell.memory_mib = 2048
    with pytest.raises(ValueError, match="/data"):
        with suite.postgres_store(tmp_path, cell):
            pytest.fail("accepted unverified loader path")
    suite.data = Path("/data")
    cx = Mock()

    @contextmanager
    def server(root, errors, budget, *, memory_flags, check_connections):
        assert check_connections
        assert memory_flags == streams.tc.engines.pg_memory_flags(2)
        assert budget is cell

        def connect():
            return nullcontext((cx, 42))

        try:
            yield connect
        finally:
            errors.append("shutdown timed out")

    monkeypatch.setattr(streams.table.driver, "postgres_server", server)
    pg = streams.tc.engines.PostgresEngine
    monkeypatch.setattr(pg, "load_tables", lambda self, db: {})
    with pytest.raises(ValueError, match="load counts") as info:
        with suite.postgres_store(tmp_path, cell):
            pytest.fail("accepted the wrong table counts")
    assert info.value.__notes__ == ["shutdown timed out"]
    cx.execute.assert_called_once_with("SET statement_timeout = 0")
    monkeypatch.setattr(pg, "load_tables", lambda self, db: suite.counts)
    with pytest.raises(RuntimeError, match="shutdown timed out"):
        with suite.postgres_store(tmp_path, cell) as connect:
            monkeypatch.setattr(pg, "settings", lambda self: {})
            with pytest.raises(ValueError, match="settings"):
                with connect():
                    pytest.fail("accepted the wrong settings")
            monkeypatch.setattr(pg, "settings", pg.expected_settings)
            suite.bundle = streams.SF1_BUNDLE
            suite.deadline_s = streams.tc.core.CAP_S
            ms = suite.deadline_s * 1000
            for invalid in [None, (ms, "s"), (ms - 1, "ms")]:
                cx.execute.return_value.fetchone.return_value = invalid
                with pytest.raises(ValueError, match="statement_timeout"):
                    with connect():
                        pytest.fail("accepted an unverified timeout")
            cx.execute.return_value.fetchone.return_value = (ms, "ms")
            with connect() as (session, pid):
                assert session.engine.cx is cx and pid == 42
                monkeypatch.setattr(
                    session.engine, "query", lambda sql: [("revenue3",)] if "pg_views" in sql else [(0,)]
                )
                with pytest.raises(ValueError, match="Q15 view leaked"):
                    list(session.all_rows())


def test_reject_different_inputs_before_loading(tmp_path, monkeypatch):
    data, file = fixture(tmp_path, monkeypatch)
    encoded = file.read_bytes()
    file.write_bytes(encoded.replace(b"select 1", b"select 2"))
    with pytest.raises(ValueError, match="unexpected"):
        streams.Suite(data, file, "sqlite")
    file.write_bytes(encoded)
    (data / "orders.tbl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="unexpected"):
        streams.Suite(data, file, "sqlite")


def test_no_identical_query_substitutions(tmp_path, monkeypatch):
    monkeypatch.setattr(streams.subprocess, "check_output", lambda *a, **k: b"select 1;")
    with pytest.raises(ValueError, match="duplicate Q1"):
        streams.statements(tmp_path, tmp_path)


@pytest.mark.parametrize("sf1,scale", [(False, "0.01"), (True, "1")])
def test_scale_and_q18_parameters(tmp_path, monkeypatch, sf1, scale):
    def generate(cmd, **kwargs):
        assert cmd[:3] == ["./qgen", "-s", scale]
        return ("select '" + " ".join(cmd[3:]) + "';").encode()

    monkeypatch.setattr(streams.subprocess, "check_output", generate)
    queries = streams.statements(tmp_path, tmp_path, sf1=sf1)
    assert queries[0][17] == ["select '-d 18'"]
    assert queries[3][16] == ["select '-r 5 17'"]


@pytest.mark.parametrize("backend", ["postgresql", "duckdb", "sqlite", "humemdb", "humemdb_http"])
def test_sf1_streams_reject_crossed_inputs(tmp_path, monkeypatch, backend):
    data, small = fixture(tmp_path, monkeypatch)
    large = tmp_path / "sf1.json"
    bundle = json.loads(small.read_text())
    bundle["rows"]["region"] = 1
    bundle["answers"][2][15] = [["2"]] * 7
    large.write_text(json.dumps(bundle))
    monkeypatch.setattr(streams, "SF1_BUNDLE", streams.digest(bundle))
    table = data / "region.tbl"
    table.write_text("0|NORTH|test|\n")
    monkeypatch.setattr(streams, "SF1_DATA", streams.data_hash(data))

    def trial(backend, cell, initial, streams_, *, suite, trace):
        assert suite.deadline_s == streams.tc.core.CAP_S
        return {"ok": True}

    monkeypatch.setattr(streams.table, "checked_trial", trial)
    (report,) = streams.pilot(backend, 2, cell=Cell(), inputs=(data, large))
    assert report["bundle"] == streams.SF1_BUNDLE
    assert report["deadline_s"] == streams.tc.core.CAP_S
    if backend == "humemdb_http":
        assert report["http_row_limit"] == 8
    else:
        assert "http_row_limit" not in report
    with pytest.raises(ValueError, match="unexpected TPC-H"):
        streams.Suite(data, small, backend)
    table.write_bytes(b"")
    with pytest.raises(ValueError, match="unexpected TPC-H"):
        streams.Suite(data, large, backend)
    small_suite = streams.Suite(data, small, backend)
    assert small_suite.bundle == streams.BUNDLE and small_suite.row_limit is None


@pytest.mark.parametrize("sf1", [False, True])
def test_http_upload_survives_restart_without_an_embedded_load(tmp_path, monkeypatch, sf1):
    inputs = fixture(tmp_path, monkeypatch)
    data, refs = inputs
    (data / "region.tbl").write_text('0|NORTH|a, "quoted" comment|\n1|SOUTH| 007 |\n')
    bundle = json.loads(refs.read_text())
    bundle["rows"]["region"] = 2
    for sql, answer in zip(bundle["queries"], bundle["answers"], strict=True):
        sql[0] = ["SELECT r_comment FROM region WHERE r_regionkey=0"]
        answer[0] = [['a, "quoted" comment']]
        sql[1] = ["SELECT hex(r_comment) FROM region WHERE r_regionkey=1"]
        answer[1] = [[" 007 ".encode().hex().upper()]]
    refs.write_text(json.dumps(bundle))
    prefix = "SF1_" if sf1 else ""
    monkeypatch.setattr(streams, prefix + "DATA", streams.data_hash(data))
    monkeypatch.setattr(streams, prefix + "BUNDLE", streams.digest(bundle))
    import humemdb

    real_connect = humemdb.connect
    timeouts = []

    def connect(*args, **kwargs):
        timeouts.append(kwargs.get("timeout"))
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(humemdb, "connect", connect)
    server = Mock(wraps=streams.table.driver._http_server)
    monkeypatch.setattr(streams.table.driver, "_http_server", server)
    monkeypatch.setattr(streams.table.hdb, "BATCH", 1)
    monkeypatch.setattr(streams.table.hdb.HumemDBEngine, "load", lambda *a: pytest.fail("embedded load"))
    cell = Cell()
    (row,) = streams.pilot("humemdb_http", 2, cell=cell, inputs=inputs)
    assert row["ok"], row
    assert row["load_path"] == "http_import_file"
    assert row["successful"] == 44 and row["final_snapshots_verified"] == 2
    assert len(cell.budgets) == 2 and all(cell.budgets)
    limit = streams.tc.core.CAP_S if sf1 else streams.table.driver.DEADLINE
    load_limit = streams.tc.core.load_cap_s(size="small") if sf1 else None
    assert row.get("load_cap_s") == load_limit
    assert timeouts[0] == load_limit and set(timeouts[1:]) == {
        limit + streams.table.driver.CLIENT_WAIT - streams.table.driver.DEADLINE
    }
    assert [call.kwargs for call in server.call_args_list] == [
        {"time_limit": load_limit} if sf1 else {},
        {"time_limit": limit, "row_limit": 2} if sf1 else {},
    ]


def test_http_loader_uses_large_cap_only_for_setup(monkeypatch):
    import humemdb

    connect = Mock()
    server = Mock(return_value=nullcontext(("url", "token")))
    monkeypatch.setattr(humemdb, "connect", connect)
    monkeypatch.setattr(streams.table.driver, "_http_server", server)
    limit = streams.tc.core.load_cap_s(size="large")
    with streams.table.http_loader("store", None, limit):
        server.assert_called_once_with("store", None, time_limit=14400)
        connect.assert_called_once_with("url", token="token", timeout=14400)


@pytest.mark.parametrize("close_stderr", [False, True])
def test_load_guard_stops_blocked_driver(close_stderr):
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from multi_client_tpch import load_guard\nimport os, time\n"
            f"if {close_stderr}: os.close(2)\n"
            "with load_guard(0.1): time.sleep(10)",
        ],
        cwd=Path(__file__).resolve().parent,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == -signal.SIGKILL, result.stderr
    if not close_stderr:
        assert b"TPC-H load over cap" in result.stderr


def test_http_upload_rejects_an_incomplete_batch_and_removes_the_csv(tmp_path):
    (tmp_path / "region.tbl").write_text("0|NORTH|test|\n")
    engine = streams.table.hdb.HumemDBEngine()
    engine.cx = Mock()
    engine.cx.execute.return_value.fetchall.side_effect = [[("wal",)], [(1,)]]
    engine.cx.import_file.return_value.rows = 0
    with pytest.raises(ValueError, match="server import count"):
        streams.table.upload(engine, tmp_path, tmp_path, {"region": 1})
    assert not list(tmp_path.glob("*.csv"))


def test_sf1_q15_counts_the_whole_request_and_preserves_unfinished_work(tmp_path, monkeypatch):
    inputs = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(streams, "SF1_DATA", streams.DATA)
    monkeypatch.setattr(streams, "SF1_BUNDLE", streams.BUNDLE)
    # The first fourteen calls finish immediately. The three-statement Q15 returns late.
    clock = Mock()
    clock.monotonic.side_effect = [0] * 29 + [streams.tc.core.CAP_S + 1]
    monkeypatch.setattr(streams.table.driver, "time", clock)
    (row,) = streams.pilot("sqlite", 1, cell=Cell(), inputs=inputs)
    assert not row["ok"] and not row["errors"]
    assert row["late"] == 1 and row["successful"] == 14 and row["unfinished"] == 7
    assert row["queries"][14]["clients"] == [{"outcome": "deadline", "late": True}]
    assert all(query["clients"] == [{"outcome": "unfinished"}] for query in row["queries"][15:])
