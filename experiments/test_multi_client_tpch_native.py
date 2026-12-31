"""The native TPC-H streams: real embedded SurrealDB on tiny tables, and failures that must stay failures."""

from contextlib import contextmanager, nullcontext
from itertools import count
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_tpch_native as native  # noqa: E402
import tpch_streams  # noqa: E402

tc = native.tc
QUERY = """SELECT IF n > 0 { s } ELSE { NULL } AS revenue FROM (SELECT math::sum(l_extendedprice * l_discount) AS s,
  count() AS n FROM lineitem WHERE l_shipdate >= pd'1994-01-01' AND l_shipdate < pd'1995-01-01' GROUP ALL)"""


def fake_cell(checks=None):
    return SimpleNamespace(
        cpu_window=nullcontext,
        check=(checks if checks is not None else []).append,
        memory_mib=2048,
        store_dir=None,
    )


def fake_suite(data, answer="6.00"):
    """One row per table and one template, so that the pinned stand-in is not needed."""
    data.mkdir()
    value = {"int": "1", "dec": "100.00", "text": "x", "date": "1994-02-01"}
    for name in tc.tpch.LOAD_ORDER:
        row = [value[kind] for _, kind in tc.tpch.TABLES[name]]
        if name == "lineitem":
            row[6] = "0.06"
        (data / f"{name}.tbl").write_text("|".join(row) + "|\n")
    return SimpleNamespace(
        data=data,
        counts=dict.fromkeys(tc.tpch.LOAD_ORDER, 1),
        bindings={(i, 6): (["sql"], [[answer]]) for i in range(4)},
        native=SimpleNamespace(request=lambda *_: QUERY),
        forms={6: "surrealql"},
        deadline_s=5,
        bundle="fake",
    )


@pytest.fixture
def embedded(monkeypatch):
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    monkeypatch.setattr(tpch_streams, "NUMBERS", (6,))
    # The class that `trial` builds, looked up now: another test module may have imported the lane again.
    engine = tc.engines.ENGINES[native.EMBEDDED]
    monkeypatch.setattr(engine, "_define_index", define_index)
    return engine


def define_index(engine, name, table, cols, unique):
    # The lane polls every two seconds, which would dominate three tiny stores.
    engine._retry(f"DEFINE INDEX {name} ON {table} FIELDS {', '.join(cols)}{' UNIQUE' if unique else ''}")


@pytest.mark.parametrize("clients", native.driver.COUNTS)
def test_embedded_clients(embedded, tmp_path, clients):
    checks = []
    suite = fake_suite(tmp_path / "data")
    row = native.trial(tmp_path / "store", native.EMBEDDED, suite, clients, fake_cell(checks))
    assert row["ok"], row["errors"]
    assert row["successful"] == row["planned"] == clients and row["connections"] == 1
    assert row["observer_verified"] and row["reopened_verified"] and "restart_verified" not in row
    assert row["final_snapshots_verified"] == clients and checks == [None]
    assert {name: rows for name, (rows, _) in row["state"].items()} == suite.counts


@pytest.mark.parametrize(
    "failure", ["wrong answer", "Transaction conflict: Operation failed. Try again.", "lost reply"]
)
def test_failure_is_kept_and_not_sent_again(embedded, tmp_path, monkeypatch, failure):
    calls = count()
    send = embedded.run_stream_query

    def query(engine, *args):
        # Both clients call at once. `next` gives exactly one of them the first number.
        first = next(calls) == 0
        rows = send(engine, *args)
        if not first:
            return rows
        if failure == "wrong answer":
            return [(1,)]
        raise TimeoutError(failure) if failure == "lost reply" else RuntimeError(failure)

    monkeypatch.setattr(embedded, "run_stream_query", query)
    row = native.trial(tmp_path / "store", native.EMBEDDED, fake_suite(tmp_path / "data"), 2, fake_cell())
    assert not row["ok"] and row["failed"] == 1 and row["successful"] == 1 and next(calls) == 2
    assert row["timeouts"] == (failure == "lost reply")
    assert row["observer_verified"] and row["reopened_verified"]


def test_a_changed_row_fails_the_trial(embedded, tmp_path, monkeypatch):
    send = embedded.run_stream_query

    def query(engine, *args):
        rows = send(engine, *args)
        engine.cx.query("UPDATE region SET r_name = 'y'").execute()
        return rows

    monkeypatch.setattr(embedded, "run_stream_query", query)
    row = native.trial(tmp_path / "store", native.EMBEDDED, fake_suite(tmp_path / "data"), 1, fake_cell())
    assert not row["ok"] and row["observer_verified"] is row["reopened_verified"] is False
    assert "stored rows changed" in row["errors"]


def test_a_failed_observer_scan_still_checks_the_reopened_store(embedded, tmp_path, monkeypatch):
    scan = native.digests
    scans = []

    def digests(engine):
        scans.append(1)
        # The first scan is before the streams. The second is the live observer.
        if len(scans) == 2:
            raise TimeoutError("no response")
        return scan(engine)

    monkeypatch.setattr(native, "digests", digests)
    row = native.trial(tmp_path / "store", native.EMBEDDED, fake_suite(tmp_path / "data"), 1, fake_cell())
    assert len(scans) == 3 and row["observer_verified"] is None and row["reopened_verified"] is True
    assert not row["ok"] and row["errors"] == ["observer: TimeoutError: no response"]


@pytest.mark.parametrize("fault", [None, "second server exit"])
def test_a_failed_shutdown_after_the_restart_is_not_a_verified_restart(tmp_path, monkeypatch, fault):
    """The servers need containers. This covers the verdict, not the server."""
    suite = SimpleNamespace(counts={"region": 1}, deadline_s=5, bundle="fake")
    ran = {"ok": True, "errors": [], "successful": 1, "planned": 1}
    monkeypatch.setattr(native.driver, "run_trial", lambda *_, **__: dict(ran, errors=[]))
    monkeypatch.setattr(native, "digests", lambda engine: {"region": (1, "x")})
    monkeypatch.setattr(tpch_streams, "report", lambda *_: [])

    @contextmanager
    def store(root, backend, suite, cell, *, create):
        yield lambda: nullcontext((SimpleNamespace(engine=None), None)), {}
        if fault and not create:
            raise RuntimeError("server exit 1")

    monkeypatch.setattr(native, "store", store)
    row = native.trial(tmp_path, native.ARANGO, suite, 1, fake_cell())
    assert row["reopened_verified"] is True
    assert row["ok"] is row["restart_verified"] is (fault is None), row["errors"]
