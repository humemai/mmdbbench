"""Validate linked reads, per-client recall, and the shared store after all clients disconnect."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_cross_model as linked  # noqa: E402

OPS = ["CM01", "CM02", "CM03", "CM04", "CM11", "CM12"]


@pytest.mark.parametrize("clients", linked.driver.COUNTS)
def test_clients(clients):
    pytest.importorskip("humemdb")
    (row,) = linked.pilot(clients)
    assert row["ok"], row["errors"]
    assert row["reopened_verified"] and row["answers_sha256"] and row["first_form_only"]
    assert row["lane"] == "cross_model" and row["cell"] == "linked" and row["mode"] == "read"
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["planned"] == row["attempted"] == row["successful"] == clients * 18
    assert 1 <= row["peak_in_flight"] <= clients
    assert row["binding_counts"] == dict.fromkeys(OPS, 3)
    assert row["recall_k"] == {op: 100 if op == "CM12" else 10 for op in OPS}
    keys = [(op, i) for op in OPS for i in range(3)]
    for c in range(clients):
        trace = [r["key"] for r in row["trace"] if r["client"] == c]
        assert trace == [(c, op, i) for op, i in keys[c:] + keys[:c]]
        for op in OPS:
            scores = row["recall_by_binding"][c][op]
            assert len(scores) == 3
            ok, mean, _, _ = linked.effort.judge(scores)
            assert ok and mean == row["mean_recall"][c][op]
    json.dumps(row)


def test_wrong_hop_fails(monkeypatch):
    pytest.importorskip("humemdb")
    call = linked.cells.call

    def corrupt(db, method, binding):
        value = call(db, method, binding)
        if method == "cm03":
            value["rows"].append([99999])
        return value

    monkeypatch.setattr(linked.cells, "call", corrupt)
    (row,) = linked.pilot(2)
    assert not row["ok"] and row["reopened_verified"]
    assert any("CM03 binding" in error for error in row["errors"])


def test_one_client_below_floor_fails_even_with_correct_rows(monkeypatch):
    pytest.importorskip("humemdb")
    grade = linked.cells.Grader.read

    def low_recall(self, op, i, value):
        ok, recall, note = grade(self, op, i, value)
        if op == "CM02" and self is first[0]:
            recall = 0.9
        return ok, recall, note

    first = []
    original = linked.Session.__init__

    def remember(self, db, grader, observations):
        first.append(grader)
        original(self, db, grader, observations)

    monkeypatch.setattr(linked.Session, "__init__", remember)
    monkeypatch.setattr(linked.cells.Grader, "read", low_recall)
    (row,) = linked.pilot(2)
    assert not row["ok"] and row["successful"] == row["planned"]
    assert sum(r["CM02"] < row["recall_floor"] for r in row["mean_recall"]) == 1
    assert any("CM02: mean recall" in e for e in row["errors"])


@pytest.mark.parametrize("table", ["records", "edges", "vectors"])
def test_missing_row_on_reopen_fails(monkeypatch, table):
    pytest.importorskip("humemdb")
    original = linked.Session.all_rows
    calls = 0

    def missing(self):
        nonlocal calls
        calls += 1
        for key, value in original(self):
            if calls != 3 or key[0] != table:
                yield key, value

    monkeypatch.setattr(linked.Session, "all_rows", missing)
    (row,) = linked.pilot(1)
    assert row["final_snapshots_verified"] == 1 and not row["reopened_verified"]
    assert not row["ok"] and "reopened snapshot mismatch" in row["errors"]


def test_incomplete_binding_set_fails():
    params = {op: [{}] * 3 for op in OPS}
    with pytest.raises(ValueError, match="CM11"):
        linked.read_plan(params, {**params, "CM11": []}, 2)
