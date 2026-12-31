"""Lifecycle smoke checks on a shared store, including deliberately incorrect observations."""

from collections import Counter
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_lifecycle as life  # noqa: E402


@pytest.mark.parametrize("backend", life.VERSIONS)
@pytest.mark.parametrize("clients", life.driver.COUNTS)
def test_steady_state(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    result = life.pilot(backend, clients)
    assert result["ok"], result["errors"]
    assert result["connections"] == result["final_snapshots_verified"] == clients
    assert result["reopened_verified"]
    trace = result["trace"]
    ops = life.data.generate(life.data.params_of("smoke")).step_ops(2)
    assert len(trace) == result["successful"] == clients * len(ops)
    for position, op in enumerate(ops):
        group = [r for r in trace if r["key"] == op["n"]]
        assert {r["client"] for r in group} == set(range(clients))
        assert all(r["checkpoint_verified"] for r in group)
        assert Counter(r["action"] for r in group) == Counter({op["k"]: 1, "read": clients - 1})
        assert next(r["client"] for r in group if r["action"] != "read") == position % clients


@pytest.mark.parametrize("backend", life.VERSIONS)
def test_busy_wait_and_fixture_location(backend, monkeypatch):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    cls = life.ENGINES[backend]
    original = cls.rows
    checked = []

    def rows(self):
        assert Path(self.path).parent == Path("/tmp")
        assert self.cx.execute("PRAGMA busy_timeout").fetchone()[0] == life.driver.DEADLINE * 1000
        checked.append(self.path)
        yield from original(self)

    monkeypatch.setattr(cls, "rows", rows)
    result = life.pilot(backend, 1)
    assert result["ok"], result["errors"]
    assert checked and not Path(checked[0]).exists()


@pytest.mark.parametrize("backend", life.VERSIONS)
@pytest.mark.parametrize("clients", life.driver.COUNTS)
def test_all_writers(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    result = life.pilot(backend, clients, writers=True)
    assert result["ok"], result["errors"]
    assert result["mode"] == "writers" and result["reopened_verified"]
    assert result["connections"] == result["final_snapshots_verified"] == clients
    ops = life.data.generate(life.data.params_of("smoke")).step_ops(2)
    assert result["rounds"] * clients == result["successful"] == len(result["trace"]) == len(ops)
    calls = sorted(result["trace"], key=lambda r: r["key"])
    for pos, (op, call) in enumerate(zip(ops, calls, strict=True)):
        assert (call["key"], call["action"], call["client"]) == (op["n"], op["k"], pos % clients)
        assert call["checkpoint_verified"]
        if pos >= clients:
            last = (pos // clients) * clients
            assert max(x["end"] for x in calls[last - clients : last]) < call["start"]


def test_reject_writer_round_with_dependent_cases():
    schedule = life.data.generate(life.data.params_of("smoke", steps=2))
    first, second = schedule.step_ops(2)[:2]
    second.update(k="update", id=first["lo"], ver=1)
    with pytest.raises(ValueError, match="distinct case IDs"):
        life.writer_plan(schedule, 2)


def test_reject_partial_writer_round():
    schedule = life.data.generate(life.data.params_of("smoke", steps=2))
    schedule.ops.remove(schedule.step_ops(2)[-1])
    with pytest.raises(ValueError, match="complete writer rounds"):
        life.writer_plan(schedule, 4)


def test_wrong_point_read(monkeypatch):
    pytest.importorskip("sqlean")
    monkeypatch.setattr(life.ENGINES["sqlite"], "point_get", lambda self, i: ("unknown",))
    result = life.pilot("sqlite", 2)
    assert not result["ok"] and not result["reopened_verified"]
    assert any("unexpected point read" in e for e in result["errors"])


@pytest.mark.parametrize("writers", [False, True])
def test_missing_transfer_with_correct_total(monkeypatch, writers):
    pytest.importorskip("sqlean")
    cls = life.ENGINES["sqlite"]
    transfer = cls._transfer
    first = len(life.data.generate(life.data.params_of("smoke")).step_ops(1))

    def stop_after_setup(self):
        nonlocal first
        if first:
            first -= 1
            transfer(self)

    monkeypatch.setattr(cls, "_transfer", stop_after_setup)
    result = life.pilot("sqlite", 2, writers=writers)
    assert not result["ok"] and result["unfinished"]
    assert any("snapshot mismatch after round 0" in e for e in result["errors"])


@pytest.mark.parametrize("fail_open", [False, True])
def test_loss_on_reopen(monkeypatch, fail_open):
    pytest.importorskip("sqlean")
    cls = life.ENGINES["sqlite"]
    original = cls.open
    opens = 0

    def lose_ledger(self, create=False):
        nonlocal opens
        info = original(self, create=create)
        opens += 1
        if opens == 3:  # setup, one client, then a fresh connection
            if fail_open:
                raise RuntimeError("unavailable")
            self.cx.execute("DELETE FROM ledger")
        return info

    monkeypatch.setattr(cls, "open", lose_ledger)
    result = life.pilot("sqlite", 1)
    reason = "RuntimeError: unavailable" if fail_open else "ValueError: reopened snapshot mismatch"
    assert not result["ok"] and result["errors"] == [f"reopen check: {reason}"]
    assert result["trace"] and result["successful"] == result["planned"]
    assert not result["reopened_verified"]


def test_postgres_setup_and_failed_shutdown(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace

    import tpch_streams

    cls = life.ENGINES["postgresql"]
    statements = []

    @contextmanager
    def open_pg():
        statements.append([])
        yield SimpleNamespace(execute=statements[-1].append), len(statements)

    @contextmanager
    def server(*args):
        yield open_pg
        exc = RuntimeError("shutdown timed out")
        exc.add_note("server was killed")
        raise exc

    def open_engine(self, create):
        self.cx = self._connect()
        self.cx.execute("create" if create else "open")
        return {"settings": cls.expected_settings(life.DURABILITY)}

    def trial(connect, *args, **kwargs):
        with connect(create=True), connect():
            return {"ok": True, "errors": [], "successful": 1}

    monkeypatch.setattr(tpch_streams, "checked_postgres", server)
    monkeypatch.setattr(cls, "open", open_engine)
    monkeypatch.setattr(life, "trial", trial)
    cell = SimpleNamespace(memory_mib=2048)
    (row,) = life.postgres_pilot("postgresql", 1, cell=cell, mode="steady")
    assert statements == [["SET statement_timeout = 0", "create"], ["open"]]
    assert not row["ok"] and row["successful"] == 1
    assert row["errors"] == ["cleanup: shutdown timed out", "server was killed"]
