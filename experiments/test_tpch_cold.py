"""Cold checks must go through the table executor and reject incomplete evidence."""

from argparse import Namespace
from contextlib import nullcontext
import io
import json
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_pilot as shared
import tpch_cold as cold


def valid():
    return dict(
        outcome="answered",
        valid=True,
        answer_ok=True,
        answer_cold_ok=True,
        digest_stable=True,
        settings_ok=True,
        cache_drop_outcome="dropped",
        cache_drop_pages_after=0,
        cache_drop_restart_done=True,
        cpu_source="shared_cgroup",
        cpu_window_s=0.1,
        mem_source="cgroup",
        mem_owned_mib=1,
        store_allocated_bytes=4096,
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"answer_ok": False},
        {"answer_cold_ok": False},
        {"outcome": "over cap"},
        {"cache_drop_pages_after": 1},
        {"cache_drop_restart_done": False},
        {"cache_drop_outcome": "failed"},
        {"cpu_source": "client"},
        {"cpu_window_s": None},
        {"mem_source": "rss"},
        {"mem_owned_mib": None},
        {"settings_ok": False},
        {"valid": False},
        {"close_error": "server"},
        {"store_allocated_bytes": 0},
    ],
)
def test_bad_cold_evidence(bad):
    assert cold.passed(valid())
    assert not cold.passed({**valid(), **bad})


def test_ties_use_the_executor_verdict_instead_of_the_order_sensitive_digest():
    rows = [["A", "1.00"], ["B", "1.00"]]
    ok, note = cold.tc.check_answer(rows[::-1], rows, 5, rows)
    assert ok and note == "order_tied"
    assert cold.tc.core.digest_rows(rows) != cold.tc.core.digest_rows(rows[::-1])
    assert cold.passed(dict(valid(), digest_stable=False))


def test_relay_requires_requested_number_and_cold_mode(monkeypatch, capsys):
    args = Namespace(backend="sqlite", clients=[1], tpch_streams=["t", "a"], cold_query=6)
    monkeypatch.setattr(shared, "verify", lambda *a: {})

    def run(number, mode):
        row = dict(backend="sqlite", clients=1, ok=True, query=number, mode=mode)
        child = Namespace(
            stdout=map(json.dumps, [{"driver": 1, "server": None}, row]), stdin=io.StringIO(), wait=lambda: 0
        )
        shared.relay(child, "a" * 64, args, "0-3")

    with pytest.raises(ValueError, match="cold query"):
        run(7, "tpch_cold")
    with pytest.raises(ValueError, match="trial"):
        run(6, "tpch")
    assert not capsys.readouterr().out
    run(6, "tpch_cold")
    assert json.loads(capsys.readouterr().out)["query"] == 6


def test_cold_query_requires_private_mount_and_one_client(monkeypatch, capsys):
    base = ["pilot", "humemdb_http", "--tpch-streams", "tables", "refs", "--cold-query", "1"]
    for extra in [["--clients", "1"], ["--store-parent", "ssd"], ["--store-parent", "ssd", "--clients", "2"]]:
        monkeypatch.setattr(sys, "argv", base + extra)
        with pytest.raises(SystemExit) as exc:
            shared.main()
        assert exc.value.code == 2 and "--cold-query needs" in capsys.readouterr().err


def test_first_binding_and_shared_meter(tmp_path, monkeypatch):
    suite = Namespace(
        bundle="checked",
        load_cap_s=3600,
        row_limit=None,
        counts={"t": 1},
        data="tables",
        forms={1: "suite"},
        bindings={(0, 1): (["select 1"], [["1"]])},
        first_queries=[["select 1"]],
    )
    cell = Mock(store_dir=tmp_path)
    loader = Mock()
    loader.load.return_value = {"rows": suite.counts}
    query = Mock()
    monkeypatch.setattr(cold.streams, "Suite", lambda *a: suite)
    monkeypatch.setattr(cold, "engine_for", Mock(side_effect=[loader, query]))
    monkeypatch.setattr(cold.memory_peak, "_cgroup_of", lambda *a: "/driver")

    def execute(desc, eng, store, run, forms, queries, ws, answers, refs, cpus, emit, *, shared_group):
        assert shared_group == "/driver" and eng is query and desc["workload"] == "q01"
        assert Path(store).is_dir() and forms["q01"]["form"] == "suite"
        assert queries[1]["stmts"] == ["select 1"]
        assert json.loads((Path(refs) / "q1.json").read_text()) == [["1"]]
        (Path(run) / "db").write_bytes(b"x" * 8192)
        return dict(valid(), cpu_s=1, metrics={"p99": 1})

    monkeypatch.setattr(cold.tc, "execute", execute)
    (row,) = cold.pilot("sqlite", 1, cell=cell, inputs=("a", "b"), number=1)
    cell.check.assert_called_once_with(None)
    assert row["ok"] and row["bundle"] == "checked" and not list(tmp_path.iterdir())
    assert "cpu_s" not in row["report"] and "metrics" not in row["report"]


@pytest.mark.parametrize("busy,wal", [(True, False), (False, True), (False, False)])
def test_http_checkpoint_before_copy(tmp_path, monkeypatch, busy, wal):
    hdb = pytest.importorskip("humemdb")
    engine = cold.HTTP(lambda pid: None)
    monkeypatch.setattr(cold.table.driver, "_http_server", lambda *a, **kw: nullcontext(("url", "token")))
    monkeypatch.setattr(hdb, "connect", lambda *a, **kw: Mock())
    checked = Mock()
    monkeypatch.setattr(cold.table, "upload", checked)
    monkeypatch.setattr(engine, "query", lambda sql: [[int(busy), 0, 0]])
    db = tmp_path / engine.FILE
    db.write_bytes(b"fixture")
    if wal:
        Path(str(db) + "-wal").write_bytes(b"uncheckpointed")
    with pytest.raises(RuntimeError, match="checkpoint") if busy or wal else nullcontext():
        engine.upload_store(Namespace(data="tables", counts={}, load_cap_s=3600), tmp_path)
    checked.assert_called_once()


@pytest.mark.parametrize("backend,limit", [("sqlite", None), ("humemdb_http", 18001), ("postgresql", None)])
def test_watchdog_emits_failed_query_before_stopping_driver(monkeypatch, capsys, backend, limit):
    def stop(rc):
        raise SystemExit(rc)

    monkeypatch.setattr(cold.os, "_exit", stop)
    shm = 1 << 30 if backend == "postgresql" else None
    emit = cold.watchdog(backend, 15, "checked", limit, shm_bytes=shm)
    emit({"outcome": "answered"})
    assert not capsys.readouterr().out
    report = {"outcome": "over cap", "cap_s": 300, "error": "over the cap"}
    with pytest.raises(SystemExit) as exc:
        emit(dict(report, metrics={}), hard=True)
    assert exc.value.code == 124
    row = json.loads(capsys.readouterr().out)
    if limit is not None:
        report["http_row_limit"] = limit
    if backend == "postgresql":
        assert row.pop("shm_bytes") == shm
    assert row == dict(
        backend=backend, clients=1, mode="tpch_cold", query=15, bundle="checked", ok=False, report=report
    )


@pytest.mark.parametrize(
    "failure", [cold.cell_budget.Rejected("CPU mask"), FileNotFoundError("gone"), ValueError("not live"), None]
)
def test_http_host_rejection_is_distinct_from_an_engine_error(tmp_path, monkeypatch, failure):
    import table_driver

    check = Mock(side_effect=failure)
    engine = cold.HTTP(check)
    closed = Mock()

    def open_store(*args):
        engine.check_budget(42)
        raise RuntimeError("database failed to open")

    monkeypatch.setattr(engine, "open", open_store)
    monkeypatch.setattr(engine, "close", closed)
    monkeypatch.setattr(cold.memory_peak, "METER", None)
    slot = str(tmp_path / "cap")
    monkeypatch.setenv(cold.tc.core.CAP_SLOT_ENV, slot)
    cell = dict(backend="humemdb_http", lane="table_olap", workload="q06", durability_class="-")
    row = cold.tc.run_envelope(
        cell, engine, None, None, "0", lambda *a, **kw: None, False, lambda *a: pytest.fail("query after failed open")
    )
    check.assert_called_once_with(42)
    closed.assert_called_once()
    assert row["outcome"] == "error" and "exec_t0" not in row
    if isinstance(failure, cold.cell_budget.Rejected):
        assert not row["valid"] and str(failure) in row["error"]
        assert table_driver.judge(row, {}) == cold.tc.core.sq.DRIVER_BUDGET
        assert not table_driver.breached_cap(dict(row, cgroup_peak_mib=64, cgroup_limit_mb=64))
        assert json.loads(Path(slot + ".partial").read_text())["invalid_reason"] == row["invalid_reason"]
    else:
        assert table_driver.judge(row, {}) == "errored"
        assert (str(failure) if failure else "database failed to open") in row["error"]


def test_scoped_http_checks_the_new_server_on_each_open(monkeypatch):
    seen = []
    engine = cold.HTTP(seen.append)
    budget = cold.cell_budget
    scope = budget.hostjob.DRIVER_SCOPE_ENV
    verify = Mock(return_value={"server": {"pid": 11}})
    monkeypatch.setattr(budget, "check_driver", verify)
    monkeypatch.delenv(scope, raising=False)
    engine.check_budget(10)
    verify.assert_not_called()
    monkeypatch.setenv(scope, "mmdb-test.scope")
    engine.check_budget(11)
    assert engine.server_member == {"pid": 11}
    verify.side_effect = budget.Rejected("outside")
    with pytest.raises(budget.Rejected):
        engine.check_budget(12)
    assert engine.server_member is None
    assert [call.kwargs["server_pid"] for call in verify.call_args_list] == [11, 12]
    assert seen == [10, 11, 12]


def test_verified_server_peak_is_included_once():
    import table_driver

    row = dict(engine_class="served", cgroup_peak_mib=700)
    assert table_driver.run_peak_mib(row) is None
    row["scoped_server"] = {"pid": 11}
    assert table_driver.run_peak_mib(row) == 700
    assert table_driver.run_peak_mib(dict(row, server_mem_peak_mib=600)) == 700
    assert table_driver.run_peak_mib(dict(row, cgroup_peak_mib=None)) is None


def test_query_service_uses_the_executor_cap(monkeypatch):
    hdb = pytest.importorskip("humemdb")
    server = Mock(return_value=nullcontext(("url", "token")))
    connect = Mock()
    monkeypatch.setattr(cold.table.driver, "_http_server", server)
    monkeypatch.setattr(cold.table, "check_wal", Mock())
    monkeypatch.setattr(hdb, "connect", connect)
    engine = cold.HTTP(Mock(), row_limit=18001)
    try:
        engine._connect("path")
        server.assert_called_once_with("path", engine.check_budget, time_limit=cold.tc.core.CAP_S, row_limit=18001)
        connect.assert_called_once_with("url", token="token", timeout=cold.tc.core.CAP_S)
    finally:
        engine.close()
