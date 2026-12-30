"""Check shared document analytics and reject incomplete answers and altered stores."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_document_reads as reads  # noqa: E402


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_clients(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else "humemdb")
    (row,) = reads.pilot(clients, backend)
    assert row["ok"], row
    assert row["backend"] == backend and row["generator_kind"] == "standin"
    assert row["lane"] == "document" and row["cell"] == "analytics" and row["mode"] == "read"
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["observed"] == row["expected"] == row["initial"] and row["reopened_verified"]
    assert row["initial"]["works"] == 300 and row["answers_sha256"]
    assert 1 <= row["peak_in_flight"] <= clients
    counts = {f"D{i:02d}": 1 if i in (12, 14, 17) else 3 for i in range(8, 20)}
    assert row["binding_counts"] == counts
    keys = [(qid, i) for qid, count in counts.items() for i in range(count)]
    assert row["planned"] == row["attempted"] == row["successful"] == clients * len(keys)
    for client in range(clients):
        assert [r["key"] for r in row["trace"] if r["client"] == client] == keys[client:] + keys[:client]
    json.dumps(row)


@pytest.mark.parametrize("target", ("D12", "D14", "D19"))
def test_wrong_aggregate_fails(monkeypatch, target):
    pytest.importorskip("sqlean")
    call = reads.cells.call

    def corrupt(engine, form, qid, binding):
        answer = call(engine, form, qid, binding)
        if qid != target:
            return answer
        return answer + 1 if qid == "D19" else answer[:-1]

    monkeypatch.setattr(reads.cells, "call", corrupt)
    (row,) = reads.pilot(2)
    assert not row["ok"] and row["failed"] == 2
    assert all(f"wrong answer for ('{target}'," in error for error in row["errors"])


def test_missing_constant_query_fails(tmp_path):
    reads.data.write_synthetic(tmp_path, 300, 100, seed=1)
    load = reads.data.files_of(tmp_path, "load")
    insert = reads.data.files_of(tmp_path, "insert")
    params, _ = reads.data.draw_params(load, insert, "smoke", log=lambda _: None)
    params["D17"] = params["expected"]["D17"] = []
    with pytest.raises(ValueError, match="D17"):
        reads.read_plan(params, 1)


def test_changed_document_fails_final_and_reopen(monkeypatch):
    pytest.importorskip("sqlean")
    snapshot = reads.driver.snapshot
    calls = 0

    def changed(session):
        nonlocal calls
        rows = snapshot(session)
        calls += 1
        if calls > 1:
            key = next(iter(rows))
            rows[key] += " "
        return rows

    monkeypatch.setattr(reads.driver, "snapshot", changed)
    (row,) = reads.pilot(1)
    assert row["successful"] == row["planned"]
    assert not row["ok"] and row["final_snapshots_verified"] == 0
    assert not row["reopened_verified"] and row["observed"] != row["initial"]
    assert "reopened snapshot mismatch" in row["errors"]


def test_preexisting_path_is_preserved(tmp_path):
    marker = tmp_path / "existing"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        reads.trial(tmp_path, "sqlite", 1)
    assert marker.read_text() == "keep"
