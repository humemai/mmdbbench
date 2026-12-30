"""Exercise the stand-in queries and verify that bad answers and writes fail."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_ts as ts  # noqa: E402


@pytest.mark.parametrize("backend", ts.VERSIONS)
@pytest.mark.parametrize("clients", ts.driver.COUNTS)
def test_clients(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else "humemdb")
    read, append = ts.pilot(clients, backend)
    for row in (read, append):
        assert row["ok"], row
        assert row["backend"] == backend and row["generator_kind"] == "standin"
        assert row["connections"] == row["final_snapshots_verified"] == clients
        assert row["planned"] == row["attempted"] == row["successful"]
        assert row["observed"] == row["expected"] and row["reopened_verified"]
        assert 1 <= row["peak_in_flight"] <= clients
        json.dumps(row)

    assert read["mode"] == "read" and read["profile"] == "smoke"
    assert read["initial"] == read["expected"] and read["answers_sha256"]
    keys = [(q, i) for q in ts.data.QUERY_IDS for i in range(1 if q == "lastpoint" else 2)]
    assert read["planned"] == clients * len(keys)
    assert append["mode"] == "append" and append["profile"] == "micro"
    assert append["planned"] == 12 and append["answers_sha256"] is None
    for name, table in append["initial"].items():
        assert append["expected"][name]["rows"] == table["rows"] + 12 * 8

    for client in range(clients):
        assert [r["key"] for r in read["trace"] if r["client"] == client] == keys[client:] + keys[:client]
        assert [r["key"] for r in append["trace"] if r["client"] == client] == list(range(client, 12, clients))


def test_incomplete_answer_fails(monkeypatch):
    pytest.importorskip("sqlean")
    call = ts.cells.call

    def truncate(engine, form, qid, binding):
        rows = call(engine, form, qid, binding)
        return rows[:-1] if qid == "lastpoint" else rows

    monkeypatch.setattr(ts.cells, "call", truncate)
    row = next(ts.pilot(2))
    assert not row["ok"] and row["failed"] == 2
    assert all("wrong answer" in error for error in row["errors"])


def test_missing_step_fails_snapshots(monkeypatch):
    pytest.importorskip("sqlean")
    update = ts.Session.update

    def skip(self, key, step):
        if key != 0:
            update(self, key, step)

    monkeypatch.setattr(ts.Session, "update", skip)
    _, row = ts.pilot(2)
    assert row["successful"] == row["planned"]
    assert not row["ok"] and row["final_snapshots_verified"] == 0
    assert not row["reopened_verified"] and "reopened snapshot mismatch" in row["errors"]


def test_preexisting_path_is_preserved(tmp_path):
    marker = tmp_path / "existing"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        ts.trial(tmp_path, "sqlite", "append", 1)
    assert marker.read_text() == "keep"


def test_stopped_append_skips_full_plan_check(tmp_path, monkeypatch):
    pytest.importorskip("sqlean")

    def fail(self, key, step):
        raise TimeoutError("busy writer")

    monkeypatch.setattr(ts.Session, "update", fail)
    row = ts.trial(tmp_path / "appends", "sqlite", "append", 1)
    assert not row["ok"] and row["unfinished"] > 0
    assert row["observed"] is None and row["reopened_verified"] is None
    assert len(row["errors"]) == 1 and "busy writer" in row["errors"][0]


def test_reopen_error_preserves_finished_trace(tmp_path, monkeypatch):
    pytest.importorskip("sqlean")
    run = ts.driver.run_trial

    def broken(session):
        raise OSError("unreadable store")

    def trial(*args, **kwargs):
        result = run(*args, **kwargs)
        monkeypatch.setattr(ts.driver, "snapshot", broken)
        return result

    monkeypatch.setattr(ts.driver, "run_trial", trial)
    row = ts.trial(tmp_path / "appends", "sqlite", "append", 1)
    assert not row["ok"] and row["reopened_verified"] is False
    assert len(row["trace"]) == row["successful"] == row["planned"]
    assert row["errors"] == ["reopen check: OSError: unreadable store"]
