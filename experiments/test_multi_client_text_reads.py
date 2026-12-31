"""Verify shared aligned text searches, whole match sets, and store snapshots."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_text_reads as reads  # noqa: E402


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_clients(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else "humemdb")
    (row,) = reads.pilot(clients, backend)
    assert row["ok"], row
    assert row["backend"] == backend and row["generator_kind"] == "standin"
    assert row["lane"] == "text_search" and row["cell"] == "aligned" and row["mode"] == "read"
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["observed"] == row["expected"] == row["initial"] and row["reopened_verified"]
    assert row["initial"]["docs"] == 200 and row["answers_sha256"]
    assert 1 <= row["peak_in_flight"] <= clients
    counts = {"T01": 20, "T02": 12, "T03": 6, "T04": 6, "T05": 6, "T06": 6, "T07": 6}
    assert row["binding_counts"] == counts
    keys = [(qid, i) for qid, count in counts.items() for i in range(count)]
    assert row["planned"] == row["attempted"] == row["successful"] == clients * len(keys)
    for client in range(clients):
        assert [r["key"] for r in row["trace"] if r["client"] == client] == keys[client:] + keys[:client]
    json.dumps(row)


@pytest.mark.parametrize("form", ("q_or", "q_count", "q_filtered"))
def test_wrong_answer_fails(monkeypatch, form):
    pytest.importorskip("sqlean")
    engine = reads.ENGINES["sqlite"]
    original = getattr(engine, form)

    def corrupt(self, binding):
        result = original(self, binding)
        if form == "q_count":
            result["total"] += 1
        elif form == "q_or":
            result["ids"] = result["ids"][:-1]
        else:
            result["ids"][0] = "outside"
        return result

    monkeypatch.setattr(engine, form, corrupt)
    (row,) = reads.pilot(2)
    assert not row["ok"] and row["failed"] == 2
    assert all("wrong answer" in error for error in row["errors"])


def test_missing_match_outside_top_k_fails(monkeypatch):
    pytest.importorskip("sqlean")
    engine = reads.ENGINES["sqlite"]
    original = engine.match_all

    def incomplete(self, binding):
        ids = original(self, binding)
        if len(ids) > binding["k"]:
            ids.pop()
        return ids

    monkeypatch.setattr(engine, "match_all", incomplete)
    (row,) = reads.pilot(2)
    assert not row["ok"] and row["failed"] == 2
    assert all("wrong match set" in error for error in row["errors"])


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_disjoint_changes(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else "humemdb")
    rows = list(reads.pilot(clients, backend, changes=True))
    assert [row["mode"] for row in rows] == ["T09", "T10", "T11"]
    for row, delta in zip(rows, (clients, 0, -clients), strict=True):
        assert row["ok"] and row["reopened_verified"], row
        assert row["initial"]["docs"] + delta == row["observed"]["docs"]
        assert row["observed"] == row["expected"] != row["initial"]
        assert row["successful"] == row["connections"] == row["final_snapshots_verified"] == clients
        assert len({call["key"] for call in row["trace"]}) == clients


@pytest.mark.parametrize("mode", reads.WRITES)
def test_stale_matches_fail_with_correct_documents(tmp_path, monkeypatch, mode):
    pytest.importorskip("sqlean")
    engine = reads.ENGINES["sqlite"]
    original = engine.match_all
    before = {}

    def stale(self, binding):
        term = binding["terms"][0]
        return before.setdefault(term, original(self, binding))

    monkeypatch.setattr(engine, "match_all", stale)
    row = reads.trial(tmp_path / "data", "sqlite", 1, mode)
    assert row["successful"] == 1
    assert row["final_snapshots_verified"] == 0 and not row["ok"]
    assert row["reopened_verified"] is False
    assert all("wrong match set" in error for error in row["errors"])


def test_failed_write_skips_reopen(tmp_path, monkeypatch):
    pytest.importorskip("sqlean")

    def fail(self, doc):
        raise TimeoutError("no acknowledgment")

    monkeypatch.setattr(reads.ENGINES["sqlite"], "insert_one", fail)
    row = reads.trial(tmp_path / "data", "sqlite", 1, "T09")
    assert not row["ok"] and row["timeouts"] == 1
    assert row["reopened_verified"] is None and row["observed"] is None


def test_missing_binding_fails(tmp_path, monkeypatch):
    reads.data.write_synthetic(tmp_path)
    draw = reads.data.draw_bindings

    def incomplete(*args):
        bindings = draw(*args)
        bindings["T04"].pop()
        return bindings

    monkeypatch.setattr(reads.data, "draw_bindings", incomplete)
    with pytest.raises(ValueError, match="T04"):
        reads.read_plan(tmp_path / "nq", 1)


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
            share, contents = rows[key]
            rows[key] = (share, contents + " ")
        return rows

    monkeypatch.setattr(reads.driver, "snapshot", changed)
    (row,) = reads.pilot(1)
    assert row["successful"] == row["planned"]
    assert not row["ok"] and row["final_snapshots_verified"] == 0
    assert not row["reopened_verified"] and row["observed"] != row["initial"]
    assert "reopened snapshot mismatch" in row["errors"]


def test_missing_key_mapping_fails(tmp_path):
    pytest.importorskip("sqlean")
    import sqlean

    root = tmp_path / "data"
    root.mkdir()
    connect = reads.store(root, "sqlite", [("d1", 1, "title", "text")], {})
    cx = sqlean.connect(str(root / "store" / reads.ENGINES["sqlite"].FILE), isolation_level=None)
    try:
        cx.execute("DELETE FROM fts_ids WHERE rid = 1")
    finally:
        cx.close()
    with connect() as (session, _), pytest.raises(ValueError, match="FTS key index mismatch"):
        reads.driver.snapshot(session)


def test_preexisting_path_is_preserved(tmp_path):
    marker = tmp_path / "existing"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        reads.trial(tmp_path, "sqlite", 1)
    assert marker.read_text() == "keep"
