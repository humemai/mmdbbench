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


@pytest.mark.parametrize("clients", linked.driver.COUNTS)
def test_linked_changes(clients):
    pytest.importorskip("humemdb")
    rows = list(linked.pilot(clients, changes=True))
    assert [r["mode"] for r in rows] == (["disjoint", "rotate"] if clients > 1 else ["disjoint"])
    for row in rows:
        assert row["ok"] and row["reopened_verified"], row["errors"]
        assert row["connections"] == row["final_snapshots_verified"] == clients
        assert len(set(row["insert_ids"])) == 2 * clients
        turns = clients if row["mode"] == "rotate" else 1
        assert row["successful"] == row["planned"] == 5 * turns * clients
        streams = [[r for r in row["trace"] if r["client"] == c] for c in range(clients)]
        for c, stream in enumerate(streams):
            assert [r["key"] for r in stream] == [
                (c, op, t, i)
                for op, i in [("CM08", c), ("CM08", c + clients), ("CM06", c), ("CM09", c), ("CM09", c + clients)]
                for t in range(turns)
            ]
            actions = ["write" if turns == 1 or t == c else "read" for t in range(turns)]
            assert [r["action"] for r in stream] == actions * 5
            assert all(r["checkpoint_verified"] for r in stream)
        for pos in range(1, turns * 5):
            assert max(s[pos - 1]["end"] for s in streams) < min(s[pos]["start"] for s in streams)
        json.dumps(row)


def test_lost_linked_increment_fails_before_deletion(monkeypatch):
    pytest.importorskip("humemdb")

    def no_increment(self, row):
        return {"paper": [row["id"], *row["record"]], "refs": sorted(row["refs"])}

    monkeypatch.setattr(linked.ENGINE, "cm06", no_increment)
    (row,) = linked.pilot(1, changes=True)
    assert not row["ok"] and row["successful"] == 3 and row["unfinished"] == 2
    assert any("snapshot mismatch" in e for e in row["errors"])


def test_missing_validity_update_fails(monkeypatch):
    pytest.importorskip("humemdb")
    update = linked.ENGINE.cm06

    def forget_validity(self, row):
        value = update(self, row)
        self.exec("UPDATE records SET valid = 0 WHERE id = ?", [row["id"]])
        return value

    monkeypatch.setattr(linked.ENGINE, "cm06", forget_validity)
    (row,) = linked.pilot(1, changes=True)
    assert not row["ok"] and row["unfinished"] == 2
    assert any("snapshot mismatch" in e for e in row["errors"])


def test_dangling_incoming_edge_fails(monkeypatch):
    pytest.importorskip("humemdb")
    delete = linked.ENGINE.cm09

    def forget_incoming(self, row):
        links = self.query(f"SELECT src, dst FROM edges WHERE dst = {int(row['id'])}")
        value = delete(self, row)
        for link in links:
            self.exec("INSERT INTO edges VALUES (?, ?)", link)
        return value

    monkeypatch.setattr(linked.ENGINE, "cm09", forget_incoming)
    (row,) = linked.pilot(1, changes=True)
    assert not row["ok"] and row["unfinished"] == 1
    assert any("snapshot mismatch" in e for e in row["errors"])


def test_other_clients_check_their_unchanged_id(monkeypatch):
    pytest.importorskip("humemdb")
    monkeypatch.setattr(linked.ENGINE, "state_of", lambda self, ids: {})
    disjoint, rotating = linked.pilot(2, changes=True)
    assert disjoint["ok"]
    assert not rotating["ok"] and any("changed unrelated ID" in e for e in rotating["errors"])


@pytest.mark.parametrize("method", ["cm01", "cm03"])
def test_stale_index_result_after_reopen_fails(monkeypatch, method):
    pytest.importorskip("humemdb")
    call = linked.cells.call

    def stale(db, form, binding):
        result = call(db, form, binding)
        if form == method:
            result["seeds"][0] = linked.data.PROFILES[linked.PROFILE]["n"]
        return result

    monkeypatch.setattr(linked.cells, "call", stale)
    (row,) = linked.pilot(1, changes=True)
    assert row["successful"] == row["planned"] and not row["ok"]
    assert not row["reopened_verified"] and any("stale or invalid" in e for e in row["errors"])


@pytest.mark.parametrize("op", ["CM07", "CM10"])
@pytest.mark.parametrize("clients", linked.driver.COUNTS)
def test_linked_transactions(op, clients):
    pytest.importorskip("humemdb")
    (row,) = linked.pilot(clients, operation=op)
    assert row["ok"] and row["reopened_verified"], row["errors"]
    assert row["mode"] == op and row["connections"] == row["final_snapshots_verified"] == clients
    assert row["planned"] == row["successful"] == clients * (3 if op == "CM07" else 1)
    if op == "CM07":
        for c, obs in enumerate(row["observations"]):
            assert [v["binding"] for v in obs] == [(c + i) % 3 for i in range(3)]
            assert all(len(set(v["seeds"])) == 10 for v in obs)
            assert linked.effort.judge([v["recall"] for v in obs])[1] == row["mean_recall"][c]
    else:
        controls = []
        for (one,) in row["observations"]:
            assert one["rollbacks"] == 40 and one["torn"] == 0
            controls.append(one["control"])
        assert controls == [controls[0] + 41 * c for c in range(clients)]
    json.dumps(row)


def test_lost_cm07_increment_fails(monkeypatch):
    pytest.importorskip("humemdb")
    update = linked.ENGINE.cm07

    def lose_increment(self, binding):
        value = update(self, binding)
        self.exec("UPDATE records SET views=views-1 WHERE id=?", [value["seeds"][0]])
        return value

    monkeypatch.setattr(linked.ENGINE, "cm07", lose_increment)
    (row,) = linked.pilot(1, operation="CM07")
    assert not row["ok"] and not row["reopened_verified"]
    assert any("final snapshot mismatch" in e for e in row["errors"])


@pytest.mark.parametrize("fault", ["torn", "missing_control"])
def test_cm10_requires_both_rollback_and_control(monkeypatch, fault):
    pytest.importorskip("humemdb")
    run = linked.ENGINE.trial_atomicity

    def broken(self, n, start, dim):
        if fault == "missing_control":
            return 0
        run(self, n, start, dim)
        return 1

    monkeypatch.setattr(linked.ENGINE, "trial_atomicity", broken)
    (row,) = linked.pilot(1, operation="CM10")
    assert not row["ok"]
    if fault == "torn":
        assert row["reopened_verified"] and row["observations"][0][0]["torn"] == 1
    else:
        assert not row["reopened_verified"] and row["successful"] == 1
